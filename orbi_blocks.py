"""orbi_blocks.py — Verified OrbiTools block catalog for the Block-Based Quick Bar Builder.

Every block in this catalog emits a syntax guaranteed to work offline via fast_commands.py,
home_fast.py, or orbi_combos.py. Common blocks appear directly on the Quick Bar Builder surface;
additional verified tools live under "More OrbiTools" and can be pinned to the main builder
via cfg["pinned_quick_blocks"].
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class BlockSpec:
    id: str
    kind: str               # "param" | "action"
    category: str           # "Media", "Apps & Web", "Volume", "Lights", "Timers", "Windows", "System", "Utilities", "Orbi"
    label: str              # e.g. "+ Open <app>" or "+ Mute"
    short_label: str        # e.g. "Open" or "Mute"
    description: str
    command_template: str   # e.g. "open {value}" or "mute"
    common: bool = False    # shown on the main builder surface by default
    param_title: str = ""
    param_placeholder: str = ""
    presets: tuple[str, ...] = field(default_factory=tuple)
    param_type: str = "text"  # "text" | "percent" | "seconds" | "choice"


@dataclass
class BlockStep:
    block_id: str
    label: str
    command: str
    param: str = ""


# --------------------------------------------------------------------------- Verified Catalog
ORBITOOLS_BLOCKS: tuple[BlockSpec, ...] = (
    # ==================== CUSTOMIZABLE (PARAMETERIZED) — COMMON ====================
    BlockSpec(
        id="open_app",
        kind="param",
        category="Apps & Web",
        label="+ Open <app>",
        short_label="Open",
        description="Launch any installed app or custom app alias.",
        command_template="open {value}",
        common=True,
        param_title="Open app",
        param_placeholder="e.g. Spotify, Chrome, Discord, VS Code",
        presets=("Spotify", "Chrome", "Discord", "Steam", "VS Code", "Notepad", "Calculator", "File Explorer", "Settings", "Terminal"),
    ),
    BlockSpec(
        id="close_app",
        kind="param",
        category="Apps & Web",
        label="+ Close <app>",
        short_label="Close",
        description="Close a running application by name.",
        command_template="close {value}",
        common=True,
        param_title="Close app",
        param_placeholder="e.g. Spotify, Chrome, Discord, Notepad",
        presets=("Spotify", "Chrome", "Discord", "Steam", "Notepad", "Calculator", "VLC"),
    ),
    BlockSpec(
        id="volume_set",
        kind="param",
        category="Volume",
        label="+ Volume <%>",
        short_label="Volume",
        description="Set Windows master volume to an exact percentage (0–100).",
        command_template="volume {value}%",
        common=True,
        param_title="Set volume (%)",
        param_placeholder="0–100",
        presets=("0", "15", "30", "50", "70", "85", "100"),
        param_type="percent",
    ),
    BlockSpec(
        id="lights_action",
        kind="param",
        category="Lights",
        label="+ Lights <action>",
        short_label="Lights",
        description="Control IKEA TRÅDFRI smart lights (on/off, brightness, warmth).",
        command_template="{value}",
        common=True,
        param_title="Smart lights action",
        param_placeholder="e.g. toggle lights, lights 50%",
        presets=("toggle lights", "lights on", "lights off", "lights 20%", "lights 50%", "lights 100%", "lights warm", "lights cool"),
        param_type="choice",
    ),
    BlockSpec(
        id="timer_set",
        kind="param",
        category="Timers",
        label="+ Timer <time>",
        short_label="Timer",
        description="Start a local countdown timer with alert popup.",
        command_template="timer {value}",
        common=True,
        param_title="Start timer",
        param_placeholder="e.g. 5m, 15m, 1h 30m",
        presets=("1m", "3m", "5m", "10m", "15m", "25m", "30m", "1h"),
    ),
    BlockSpec(
        id="wait_sec",
        kind="param",
        category="Timers",
        label="+ Wait <sec>",
        short_label="Wait",
        description="Pause between steps in a multi-step combo (e.g. after opening an app).",
        command_template="wait {value}s",
        common=True,
        param_title="Wait between steps (seconds)",
        param_placeholder="e.g. 1, 2, 3, 5",
        presets=("0.5", "1", "2", "3", "5", "10"),
        param_type="seconds",
    ),
    BlockSpec(
        id="youtube_search",
        kind="param",
        category="Apps & Web",
        label="+ YouTube <search>",
        short_label="YouTube",
        description="Open a YouTube search in your browser.",
        command_template="youtube {value}",
        common=True,
        param_title="YouTube search",
        param_placeholder="e.g. lofi beats, chill jazz",
        presets=("lofi beats", "focus music", "synthwave mix"),
    ),
    BlockSpec(
        id="google_search",
        kind="param",
        category="Apps & Web",
        label="+ Google <search>",
        short_label="Google",
        description="Open a Google search in your browser.",
        command_template="google {value}",
        common=True,
        param_title="Google search",
        param_placeholder="Search query...",
        presets=("weather today", "news"),
    ),
    BlockSpec(
        id="remember_note",
        kind="param",
        category="Utilities",
        label="+ Remember <note>",
        short_label="Remember",
        description="Save a quick offline note to Orbi memory.",
        command_template="remember {value}",
        common=True,
        param_title="Save note",
        param_placeholder="Something for Orbi to remember...",
        presets=(),
    ),

    # ==================== CUSTOMIZABLE — MORE ORBITOOLS ====================
    BlockSpec(
        id="open_folder",
        kind="param",
        category="Apps & Web",
        label="+ Folder <name>",
        short_label="Folder",
        description="Open a system folder in File Explorer.",
        command_template="open {value} folder",
        common=False,
        param_title="Open folder",
        param_placeholder="Downloads, Desktop, Documents...",
        presets=("downloads", "desktop", "documents", "pictures", "music", "videos"),
        param_type="choice",
    ),
    BlockSpec(
        id="open_website",
        kind="param",
        category="Apps & Web",
        label="+ Website <url>",
        short_label="Website",
        description="Open any website domain directly in your default browser.",
        command_template="open {value}",
        common=False,
        param_title="Open website",
        param_placeholder="e.g. github.com, youtube.com",
        presets=("youtube.com", "github.com", "gmail.com", "reddit.com", "twitch.tv"),
    ),
    BlockSpec(
        id="window_min",
        kind="param",
        category="Windows",
        label="+ Minimize <app>",
        short_label="Minimize",
        description="Minimize a specific application window.",
        command_template="minimize {value}",
        common=False,
        param_title="Minimize window",
        param_placeholder="e.g. Chrome, Discord, Spotify",
        presets=("Chrome", "Discord", "Spotify", "Steam", "VS Code"),
    ),
    BlockSpec(
        id="window_max",
        kind="param",
        category="Windows",
        label="+ Maximize <app>",
        short_label="Maximize",
        description="Maximize a specific application window.",
        command_template="maximize {value}",
        common=False,
        param_title="Maximize window",
        param_placeholder="e.g. Chrome, VS Code, Spotify",
        presets=("Chrome", "VS Code", "Spotify", "Discord"),
    ),
    BlockSpec(
        id="window_focus",
        kind="param",
        category="Windows",
        label="+ Focus <app>",
        short_label="Focus",
        description="Bring an open application window to the foreground.",
        command_template="focus {value}",
        common=False,
        param_title="Focus window",
        param_placeholder="e.g. Spotify, Discord, Chrome",
        presets=("Spotify", "Discord", "Chrome", "VS Code", "Steam"),
    ),
    BlockSpec(
        id="vol_up_by",
        kind="param",
        category="Volume",
        label="+ Vol +<N>%",
        short_label="Vol +",
        description="Increase volume by a custom percentage step.",
        command_template="volume up {value}",
        common=False,
        param_title="Volume up step (%)",
        param_placeholder="5, 10, 15, 20",
        presets=("5", "10", "15", "20", "25"),
        param_type="percent",
    ),
    BlockSpec(
        id="vol_down_by",
        kind="param",
        category="Volume",
        label="+ Vol −<N>%",
        short_label="Vol −",
        description="Decrease volume by a custom percentage step.",
        command_template="volume down {value}",
        common=False,
        param_title="Volume down step (%)",
        param_placeholder="5, 10, 15, 20",
        presets=("5", "10", "15", "20", "25"),
        param_type="percent",
    ),
    BlockSpec(
        id="roll_dice",
        kind="param",
        category="Utilities",
        label="+ Roll <dice>",
        short_label="Roll",
        description="Roll any tabletop dice expression (d6, d20, 2d6, d100).",
        command_template="roll {value}",
        common=False,
        param_title="Roll dice",
        param_placeholder="e.g. d6, d20, 2d6",
        presets=("d6", "d20", "2d6", "d100"),
    ),
    BlockSpec(
        id="orbi_panel",
        kind="param",
        category="Orbi",
        label="+ Orbi <panel>",
        short_label="Orbi panel",
        description="Open one of Orbi's built-in side panels instantly.",
        command_template="{value}",
        common=False,
        param_title="Open Orbi panel",
        param_placeholder="open orbi settings",
        presets=("open orbi settings", "open chats", "open usage", "open home"),
        param_type="choice",
    ),

    # ==================== ONE-TAP INSTANT ACTIONS — COMMON ====================
    BlockSpec(
        id="mute",
        kind="action",
        category="Volume",
        label="+ Mute",
        short_label="Mute",
        description="Mute Windows system audio.",
        command_template="mute",
        common=True,
    ),
    BlockSpec(
        id="unmute",
        kind="action",
        category="Volume",
        label="+ Unmute",
        short_label="Unmute",
        description="Unmute Windows system audio.",
        command_template="unmute",
        common=True,
    ),
    BlockSpec(
        id="vol_up",
        kind="action",
        category="Volume",
        label="+ Vol +10",
        short_label="Vol +10",
        description="Raise system volume by 10%.",
        command_template="volume up 10",
        common=True,
    ),
    BlockSpec(
        id="vol_down",
        kind="action",
        category="Volume",
        label="+ Vol −10",
        short_label="Vol −10",
        description="Lower system volume by 10%.",
        command_template="volume down 10",
        common=True,
    ),
    BlockSpec(
        id="play_pause",
        kind="action",
        category="Media",
        label="+ Play/Pause",
        short_label="Play/Pause",
        description="Toggle media playback (Spotify, YouTube, VLC).",
        command_template="play pause",
        common=True,
    ),
    BlockSpec(
        id="next_song",
        kind="action",
        category="Media",
        label="+ Next song",
        short_label="Next song",
        description="Skip to the next media track.",
        command_template="next song",
        common=True,
    ),
    BlockSpec(
        id="lights_toggle",
        kind="action",
        category="Lights",
        label="+ Lights toggle",
        short_label="Lights toggle",
        description="Toggle your IKEA smart lights on or off.",
        command_template="toggle lights",
        common=True,
    ),
    BlockSpec(
        id="time_now",
        kind="action",
        category="Utilities",
        label="+ Time",
        short_label="Time",
        description="Report the current local date and time.",
        command_template="what time is it",
        common=True,
    ),
    BlockSpec(
        id="pc_status",
        kind="action",
        category="System",
        label="+ PC status",
        short_label="PC status",
        description="Show CPU, RAM, disk, and battery status.",
        command_template="system status",
        common=True,
    ),

    # ==================== ONE-TAP INSTANT ACTIONS — MORE ORBITOOLS ====================
    BlockSpec(
        id="prev_song",
        kind="action",
        category="Media",
        label="+ Prev song",
        short_label="Prev song",
        description="Go back to the previous media track.",
        command_template="previous song",
        common=False,
    ),
    BlockSpec(
        id="stop_music",
        kind="action",
        category="Media",
        label="+ Stop media",
        short_label="Stop media",
        description="Stop active media playback.",
        command_template="stop music",
        common=False,
    ),
    BlockSpec(
        id="lights_on",
        kind="action",
        category="Lights",
        label="+ Lights on",
        short_label="Lights on",
        description="Turn IKEA smart lights on.",
        command_template="lights on",
        common=False,
    ),
    BlockSpec(
        id="lights_off",
        kind="action",
        category="Lights",
        label="+ Lights off",
        short_label="Lights off",
        description="Turn IKEA smart lights off.",
        command_template="lights off",
        common=False,
    ),
    BlockSpec(
        id="lights_dim",
        kind="action",
        category="Lights",
        label="+ Lights 30%",
        short_label="Lights 30%",
        description="Dim IKEA smart lights to 30%.",
        command_template="lights 30%",
        common=False,
    ),
    BlockSpec(
        id="lights_bright",
        kind="action",
        category="Lights",
        label="+ Lights 100%",
        short_label="Lights 100%",
        description="Set IKEA smart lights to 100% brightness.",
        command_template="lights 100%",
        common=False,
    ),
    BlockSpec(
        id="screenshot",
        kind="action",
        category="System",
        label="+ Screenshot",
        short_label="Screenshot",
        description="Capture a screenshot of your desktop.",
        command_template="screenshot",
        common=False,
    ),
    BlockSpec(
        id="show_desktop",
        kind="action",
        category="Windows",
        label="+ Show desktop",
        short_label="Show desktop",
        description="Minimize all open windows to reveal the desktop.",
        command_template="show desktop",
        common=False,
    ),
    BlockSpec(
        id="lock_pc",
        kind="action",
        category="System",
        label="+ Lock PC",
        short_label="Lock PC",
        description="Lock your Windows session immediately.",
        command_template="lock pc",
        common=False,
    ),
    BlockSpec(
        id="sleep_pc",
        kind="action",
        category="System",
        label="+ Sleep PC",
        short_label="Sleep PC",
        description="Put the PC to sleep (asks confirmation).",
        command_template="sleep pc",
        common=False,
    ),
    BlockSpec(
        id="empty_bin",
        kind="action",
        category="System",
        label="+ Empty bin",
        short_label="Empty bin",
        description="Empty the Windows Recycle Bin.",
        command_template="empty recycle bin",
        common=False,
    ),
    BlockSpec(
        id="local_ip",
        kind="action",
        category="System",
        label="+ Local IP",
        short_label="Local IP",
        description="Show this computer's local LAN IP address.",
        command_template="local ip",
        common=False,
    ),
    BlockSpec(
        id="read_clipboard",
        kind="action",
        category="Utilities",
        label="+ Clipboard",
        short_label="Clipboard",
        description="Read what is currently copied to your clipboard.",
        command_template="read clipboard",
        common=False,
    ),
    BlockSpec(
        id="clear_clipboard",
        kind="action",
        category="Utilities",
        label="+ Clear clip",
        short_label="Clear clip",
        description="Clear the Windows clipboard.",
        command_template="clear clipboard",
        common=False,
    ),
    BlockSpec(
        id="show_notes",
        kind="action",
        category="Utilities",
        label="+ Show notes",
        short_label="Show notes",
        description="List all saved Orbi notes.",
        command_template="show notes",
        common=False,
    ),
    BlockSpec(
        id="active_timers",
        kind="action",
        category="Timers",
        label="+ Check timers",
        short_label="Check timers",
        description="Check remaining time on active timers.",
        command_template="active timers",
        common=False,
    ),
    BlockSpec(
        id="cancel_timers",
        kind="action",
        category="Timers",
        label="+ Cancel timers",
        short_label="Cancel timers",
        description="Cancel all running timers.",
        command_template="cancel timers",
        common=False,
    ),
    BlockSpec(
        id="flip_coin",
        kind="action",
        category="Utilities",
        label="+ Flip coin",
        short_label="Flip coin",
        description="Flip a coin (Heads or Tails).",
        command_template="flip coin",
        common=False,
    ),
    BlockSpec(
        id="mute_orbi",
        kind="action",
        category="Orbi",
        label="+ Mute Orbi",
        short_label="Mute Orbi",
        description="Mute Orbi's spoken voice replies.",
        command_template="mute orbi",
        common=False,
    ),
    BlockSpec(
        id="unmute_orbi",
        kind="action",
        category="Orbi",
        label="+ Unmute Orbi",
        short_label="Unmute Orbi",
        description="Unmute Orbi's spoken voice replies.",
        command_template="unmute orbi",
        common=False,
    ),
    BlockSpec(
        id="pin_orbi",
        kind="action",
        category="Orbi",
        label="+ Pin Orbi",
        short_label="Pin Orbi",
        description="Pin Orbi's window on top of other windows.",
        command_template="pin orbi",
        common=False,
    ),
    BlockSpec(
        id="unpin_orbi",
        kind="action",
        category="Orbi",
        label="+ Unpin Orbi",
        short_label="Unpin Orbi",
        description="Unpin Orbi's always-on-top window flag.",
        command_template="unpin orbi",
        common=False,
    ),
)

BLOCKS_BY_ID: dict[str, BlockSpec] = {b.id: b for b in ORBITOOLS_BLOCKS}
CATEGORY_ORDER: tuple[str, ...] = (
    "Apps & Web",
    "Volume",
    "Media",
    "Lights",
    "Timers",
    "Windows",
    "System",
    "Utilities",
    "Orbi",
)


def pinned_block_ids(cfg: dict | None) -> list[str]:
    """Return valid user-pinned extra block IDs from config."""
    raw = (cfg or {}).get("pinned_quick_blocks") or []
    out: list[str] = []
    for bid in raw:
        if isinstance(bid, str) and bid in BLOCKS_BY_ID and bid not in out:
            out.append(bid)
    return out


def toggle_pinned_block(cfg: dict, block_id: str) -> bool:
    """Pin or unpin an extra OrbiTool block onto the main Quick Bar Builder. Returns new pinned state."""
    if block_id not in BLOCKS_BY_ID:
        return False
    cur = pinned_block_ids(cfg)
    if block_id in cur:
        cur.remove(block_id)
        cfg["pinned_quick_blocks"] = cur
        return False
    cur.append(block_id)
    cfg["pinned_quick_blocks"] = cur
    return True


def main_blocks(cfg: dict | None = None) -> tuple[list[BlockSpec], list[BlockSpec]]:
    """Return (param_blocks, action_blocks) to render directly on the main builder surface."""
    pinned = set(pinned_block_ids(cfg))
    params: list[BlockSpec] = []
    actions: list[BlockSpec] = []
    for b in ORBITOOLS_BLOCKS:
        if b.common or b.id in pinned:
            if b.kind == "param":
                params.append(b)
            else:
                actions.append(b)
    return params, actions


def more_blocks(cfg: dict | None = None) -> list[BlockSpec]:
    """All non-default blocks shown in the 'More OrbiTools' catalog."""
    return [b for b in ORBITOOLS_BLOCKS if not b.common]


def more_blocks_by_category(cfg: dict | None = None) -> dict[str, list[BlockSpec]]:
    """Non-default blocks grouped by category in a predictable order."""
    grouped: dict[str, list[BlockSpec]] = {}
    for cat in CATEGORY_ORDER:
        items = [b for b in ORBITOOLS_BLOCKS if not b.common and b.category == cat]
        if items:
            grouped[cat] = items
    return grouped


def presets_for_block(spec: BlockSpec, cfg: dict | None = None) -> list[str]:
    """Return preset suggestions for a param block, augmented with user's custom app_aliases / website_aliases."""
    out = list(spec.presets)
    if not cfg:
        return out
    if spec.id in ("open_app", "close_app", "window_min", "window_max", "window_focus"):
        for alias in (cfg.get("app_aliases") or {}).keys():
            clean = str(alias).strip()
            if clean and clean.lower() not in {x.lower() for x in out}:
                out.insert(0, clean)
    elif spec.id == "open_website":
        for alias in (cfg.get("website_aliases") or {}).keys():
            clean = str(alias).strip()
            if clean and clean.lower() not in {x.lower() for x in out}:
                out.insert(0, clean)
    return out


def make_step(spec: BlockSpec, raw_value: str = "") -> BlockStep | None:
    """Build a verified BlockStep from a BlockSpec and optional parameter value."""
    if spec.kind == "action":
        return BlockStep(block_id=spec.id, label=spec.short_label, command=spec.command_template)

    val = " ".join(str(raw_value or "").strip().split())
    if not val:
        return None
    if spec.param_type == "percent":
        m = re.search(r"\d+", val)
        if not m:
            return None
        num = max(0, min(100, int(m.group(0))))
        val = str(num)
    elif spec.param_type == "seconds":
        m = re.search(r"\d+(?:[.,]\d+)?", val)
        if not m:
            return None
        num_f = max(0.2, min(60.0, float(m.group(0).replace(",", "."))))
        val = str(int(num_f)) if abs(num_f - round(num_f)) < 1e-6 else f"{num_f:.1f}"

    cmd = spec.command_template.format(value=val)
    if spec.id == "lights_action":
        lbl = val[:1].upper() + val[1:]
    elif spec.id == "orbi_panel":
        lbl = val.replace("open ", "").title()
    elif spec.id == "volume_set":
        lbl = f"Volume {val}%"
    elif spec.id == "wait_sec":
        lbl = f"Wait {val}s"
    elif spec.id == "vol_up_by":
        lbl = f"Vol +{val}%"
    elif spec.id == "vol_down_by":
        lbl = f"Vol −{val}%"
    else:
        lbl = f"{spec.short_label} {val}"
    return BlockStep(block_id=spec.id, label=lbl, command=cmd, param=val)


def chain_to_command(steps: list[BlockStep]) -> str:
    """Serialize a list of BlockSteps into an executable orbi_combos command string."""
    parts = [s.command.strip() for s in steps if s and s.command.strip()]
    return " and ".join(parts)


# Exact one-tap lookup for reverse-parsing existing Quick Bar items
_ACTION_BY_CMD: dict[str, BlockSpec] = {
    b.command_template.lower(): b for b in ORBITOOLS_BLOCKS if b.kind == "action"
}
# Friendly aliases that map cleanly to canonical action blocks
_ACTION_ALIASES: dict[str, str] = {
    "play": "play_pause",
    "pause": "play_pause",
    "play/pause": "play_pause",
    "play pause": "play_pause",
    "volume up": "vol_up",
    "volume down": "vol_down",
    "next": "next_song",
    "previous": "prev_song",
    "prev song": "prev_song",
    "time": "time_now",
    "what time": "time_now",
    "battery": "pc_status",
    "pc status": "pc_status",
    "lights toggle": "lights_toggle",
    "clipboard": "read_clipboard",
    "timers": "active_timers",
}


def parse_single_step(segment: str) -> BlockStep:
    """Parse one command segment back into a structured BlockStep (falls back to 'custom')."""
    raw = " ".join(str(segment or "").strip().split())
    low = raw.lower().rstrip(".!?")
    if not raw:
        return BlockStep("custom", "", "")

    if low in _ACTION_BY_CMD:
        spec = _ACTION_BY_CMD[low]
        return BlockStep(spec.id, spec.short_label, spec.command_template)
    if low in _ACTION_ALIASES:
        spec = BLOCKS_BY_ID[_ACTION_ALIASES[low]]
        return BlockStep(spec.id, spec.short_label, spec.command_template)

    # Wait / delay
    m = re.fullmatch(r"(?:wait|sleep|pause|delay)\s+(\d+(?:[.,]\d+)?)\s*(?:s|sec|secs|seconds?)?", low)
    if m:
        step = make_step(BLOCKS_BY_ID["wait_sec"], m.group(1))
        if step:
            return step

    # Volume exact / step
    m = re.fullmatch(r"volume\s+up\s+(\d{1,3})\s*%?", low)
    if m:
        if m.group(1) == "10":
            return BlockStep("vol_up", "Vol +10", "volume up 10")
        step = make_step(BLOCKS_BY_ID["vol_up_by"], m.group(1))
        if step:
            return step
    m = re.fullmatch(r"volume\s+down\s+(\d{1,3})\s*%?", low)
    if m:
        if m.group(1) == "10":
            return BlockStep("vol_down", "Vol −10", "volume down 10")
        step = make_step(BLOCKS_BY_ID["vol_down_by"], m.group(1))
        if step:
            return step
    m = re.fullmatch(r"(?:set\s+)?volume(?:\s+to)?\s+(\d{1,3})\s*%?", low)
    if m:
        step = make_step(BLOCKS_BY_ID["volume_set"], m.group(1))
        if step:
            return step

    # Lights parameterized
    if re.fullmatch(r"(?:toggle\s+lights|lights\s+(?:on|off|warm|cool|\d{1,3}%?))", low):
        step = make_step(BLOCKS_BY_ID["lights_action"], low)
        if step:
            return step

    # Timer
    m = re.fullmatch(r"(?:set\s+)?timer(?:\s+for)?\s+(.+)", low)
    if m:
        step = make_step(BLOCKS_BY_ID["timer_set"], m.group(1))
        if step:
            return step

    # Orbi panels
    if low in ("open orbi settings", "open chats", "open usage", "open home"):
        step = make_step(BLOCKS_BY_ID["orbi_panel"], low)
        if step:
            return step

    # Folder
    m = re.fullmatch(r"open\s+(.+?)\s+folder", low)
    if m:
        step = make_step(BLOCKS_BY_ID["open_folder"], m.group(1))
        if step:
            return step

    # Open website vs app
    m = re.fullmatch(r"open\s+(.+)", raw, re.I)
    if m:
        tgt = m.group(1).strip()
        if "." in tgt and " " not in tgt:
            step = make_step(BLOCKS_BY_ID["open_website"], tgt)
        else:
            step = make_step(BLOCKS_BY_ID["open_app"], tgt)
        if step:
            return step

    # Close / window ops / searches / remember / roll
    for prefix_re, bid in (
        (r"close\s+(.+)", "close_app"),
        (r"minimi[sz]e\s+(.+)", "window_min"),
        (r"maximi[sz]e\s+(.+)", "window_max"),
        (r"focus\s+(.+)", "window_focus"),
        (r"youtube\s+(.+)", "youtube_search"),
        (r"google\s+(.+)", "google_search"),
        (r"remember\s+(.+)", "remember_note"),
        (r"roll\s+(.+)", "roll_dice"),
    ):
        m = re.fullmatch(prefix_re, raw, re.I)
        if m:
            step = make_step(BLOCKS_BY_ID[bid], m.group(1))
            if step:
                return step

    return BlockStep(block_id="custom", label=raw, command=raw)


def parse_command_to_chain(command: str) -> list[BlockStep]:
    """Split an existing combo command into ordered BlockSteps for visual editing."""
    raw = " ".join(str(command or "").strip().split())
    if not raw:
        return []
    try:
        import orbi_combos
        parts = orbi_combos.split_combo(raw)
    except Exception:
        parts = [p.strip() for p in re.split(r"\s*(?:->|;|,\s*then\s+|\band\s+then\b|\bthen\b|\band\b)\s*", raw, flags=re.I) if p.strip()]
    if not parts:
        parts = [raw]
    return [parse_single_step(p) for p in parts if p.strip()]


def preview_chain_info(command: str, cfg: dict | None = None) -> dict:
    """Return {'steps': list[str], 'offline': bool} for live Quick Bar Builder preview."""
    raw = " ".join(str(command or "").strip().split())
    if not raw:
        return {"steps": [], "offline": False}
    import orbi_combos
    parts = orbi_combos.split_combo(raw) or [raw]
    labels = orbi_combos.preview_steps(raw)
    # Every block-generated command is verified offline; check both orbi_combos and block parser
    parsed = parse_command_to_chain(raw)
    all_known_blocks = bool(parsed) and all(s.block_id != "custom" for s in parsed)
    offline = all_known_blocks or orbi_combos.is_all_local_steps(parts, cfg)
    return {"steps": labels, "offline": bool(offline)}
