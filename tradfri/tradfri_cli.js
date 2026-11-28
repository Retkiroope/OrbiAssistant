// Small local bridge between Jarvis (Python) and the IKEA TRÅDFRI gateway (pure JS CoAP + DTLS).
// Commands:
//   node tradfri_cli.js discover
//   node tradfri_cli.js pair <ip> <security_code>
//   node tradfri_cli.js list <ip> <identity> <psk>
//   node tradfri_cli.js set <ip> <identity> <psk> <target_or_all> <on|off|toggle> [brightness_0_100]

const { TradfriClient, discoverGateway, AccessoryTypes } = require("node-tradfri-client");

function out(obj, code = 0) {
  process.stdout.write(JSON.stringify(obj) + "\n");
  process.exit(code);
}

async function loadAll(client) {
  const devices = new Map();
  const groups = new Map();
  client.on("device updated", (d) => devices.set(d.instanceId, d));
  client.on("group updated", (g) => groups.set(g.instanceId, g));
  await client.observeDevices();
  await client.observeGroupsAndScenes();
  await new Promise((r) => setTimeout(r, 600));
  return { devices: [...devices.values()], groups: [...groups.values()] };
}

function summarize(devices, groups) {
  const lights = [];
  for (const d of devices) {
    if (d.type === AccessoryTypes.lightbulb && d.lightList && d.lightList.length) {
      const l = d.lightList[0];
      lights.push({
        id: d.instanceId,
        name: d.name,
        type: "light",
        alive: !!d.alive,
        on: !!l.onOff,
        brightness: typeof l.dimmer === "number" ? Math.round(l.dimmer) : null,
      });
    } else if (d.type === AccessoryTypes.plug && d.plugList && d.plugList.length) {
      const p = d.plugList[0];
      lights.push({
        id: d.instanceId,
        name: d.name,
        type: "plug",
        alive: !!d.alive,
        on: !!p.onOff,
        brightness: null,
      });
    }
  }
  const rooms = groups.map((g) => ({
    id: g.instanceId,
    name: g.name,
    type: "group",
    on: !!g.onOff,
    brightness: typeof g.dimmer === "number" ? Math.round(g.dimmer) : null,
    deviceIds: g.deviceIDs || [],
  }));
  return { lights, groups: rooms };
}

async function main() {
  const [cmd, ...args] = process.argv.slice(2);
  if (!cmd) return out({ ok: false, error: "missing command" }, 1);

  if (cmd === "discover") {
    const res = await Promise.race([
      discoverGateway(true),
      new Promise((r) => setTimeout(() => r(null), 6000)),
    ]);
    if (!res) return out({ ok: false, error: "No IKEA TRÅDFRI gateway found on this network" }, 1);
    const host = (res.addresses && res.addresses[0]) || res.host || "";
    return out({ ok: true, host, name: res.name || "", addresses: res.addresses || [] });
  }

  if (cmd === "pair") {
    const [ip, code] = args;
    if (!ip || !code) return out({ ok: false, error: "usage: pair <ip> <security_code>" }, 1);
    const client = new TradfriClient(ip);
    try {
      const { identity, psk } = await client.authenticate(code.trim());
      client.destroy();
      return out({ ok: true, ip, identity, psk });
    } catch (e) {
      client.destroy();
      return out({ ok: false, error: String(e && e.message ? e.message : e) }, 1);
    }
  }

  if (cmd === "list") {
    const [ip, identity, psk] = args;
    if (!ip || !identity || !psk) return out({ ok: false, error: "usage: list <ip> <identity> <psk>" }, 1);
    const client = new TradfriClient(ip);
    try {
      await client.connect(identity, psk);
      const { devices, groups } = await loadAll(client);
      const data = summarize(devices, groups);
      client.destroy();
      return out({ ok: true, ...data });
    } catch (e) {
      client.destroy();
      return out({ ok: false, error: String(e && e.message ? e.message : e) }, 1);
    }
  }

  if (cmd === "set") {
    const [ip, identity, psk, targetRaw, actionRaw, brightRaw] = args;
    if (!ip || !identity || !psk || !targetRaw || !actionRaw) {
      return out({ ok: false, error: "usage: set <ip> <identity> <psk> <target|all> <on|off|toggle> [brightness]" }, 1);
    }
    const target = targetRaw.trim().toLowerCase();
    const action = actionRaw.trim().toLowerCase();
    const bright = brightRaw !== undefined && brightRaw !== "" ? Math.max(0, Math.min(100, Number(brightRaw))) : null;

    const client = new TradfriClient(ip);
    try {
      await client.connect(identity, psk);
      const { devices, groups } = await loadAll(client);
      const changed = [];

      const isAll = target === "all" || target === "kaikki" || target === "*";
      const byId = target.startsWith("id:") ? Number(target.slice(3)) : null;
      // Match lights/plugs first
      const matchedDevices = devices.filter((d) => {
        if (d.type !== AccessoryTypes.lightbulb && d.type !== AccessoryTypes.plug) return false;
        if (byId !== null) return d.instanceId === byId;
        if (isAll) return true;
        return (d.name || "").toLowerCase().includes(target);
      });

      for (const d of matchedDevices) {
        if (d.type === AccessoryTypes.lightbulb && d.lightList && d.lightList.length) {
          const cur = !!d.lightList[0].onOff;
          const onOff = action === "toggle" ? !cur : action === "on";
          const op = { onOff };
          if (bright !== null && !Number.isNaN(bright)) {
            op.dimmer = bright;
            if (bright > 0) op.onOff = true;
          }
          await client.operateLight(d, op);
          changed.push({ name: d.name, on: op.onOff, brightness: op.dimmer ?? null });
        } else if (d.type === AccessoryTypes.plug && d.plugList && d.plugList.length) {
          const cur = !!d.plugList[0].onOff;
          const onOff = action === "toggle" ? !cur : action === "on";
          await client.operatePlug(d, { onOff });
          changed.push({ name: d.name, on: onOff, brightness: null });
        }
      }

      // If no individual light matched, try matching a room/group name
      if (!changed.length && !isAll) {
        const matchedGroups = groups.filter((g) =>
          byId !== null ? g.instanceId === byId : (g.name || "").toLowerCase().includes(target));
        for (const g of matchedGroups) {
          const onOff = action === "toggle" ? !g.onOff : action === "on";
          const op = { onOff };
          if (bright !== null && !Number.isNaN(bright)) {
            op.dimmer = bright;
            if (bright > 0) op.onOff = true;
          }
          await client.operateGroup(g, op);
          changed.push({ name: g.name + " (room)", on: op.onOff, brightness: op.dimmer ?? null });
        }
      }

      await new Promise((r) => setTimeout(r, 250));
      client.destroy();
      if (!changed.length) {
        return out({ ok: false, error: `No IKEA lamp or room matching '${targetRaw}' found` }, 1);
      }
      return out({ ok: true, changed });
    } catch (e) {
      client.destroy();
      return out({ ok: false, error: String(e && e.message ? e.message : e) }, 1);
    }
  }

  return out({ ok: false, error: `unknown command: ${cmd}` }, 1);
}

main().catch((e) => out({ ok: false, error: String(e && e.message ? e.message : e) }, 1));
