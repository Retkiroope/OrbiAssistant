"""Diagnose Antigravity in Jarvis: run one real answer with full logging. Writes antigravity\\diag_out.txt.
Run: python antigravity\\diag.py   (from the jarvis folder). Safe: asks agy for the time (no apps opened)."""
import json, os, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)
OUT = open(os.path.join(HERE, "antigravity", "diag_out.txt"), "w", encoding="utf-8")
T0 = time.time()
def log(*a):
    OUT.write(f"[{time.time()-T0:7.2f}] " + " ".join(str(x) for x in a) + "\n"); OUT.flush()

import core, jarvis_mcp, brain_antigravity as ag
cfg = core.load_config()
log("agy:", ag.find_agy(cfg), "model:", cfg.get("antigravity_model"))
orig_handle = jarvis_mcp.handle
def handle(msg):
    log("MCP <-", json.dumps(msg)[:300])
    r = orig_handle(msg)
    log("MCP ->", json.dumps(r)[:300])
    return r
jarvis_mcp.handle = handle
orig_get = jarvis_mcp._Handler.do_GET
def do_get(self):
    log("MCP GET", self.path, dict(self.headers))
    return orig_get(self)
jarvis_mcp._Handler.do_GET = do_get

real_popen = subprocess.Popen
class LogPopen(real_popen):
    def __init__(self, cmd, **kw):
        cmd = list(cmd) + ["--log-file", os.path.join(HERE, "antigravity", "diag_agy.log")]
        log("CMD", json.dumps(cmd)[:1500])
        super().__init__(cmd, **kw)
        lines = []
        src = self.stdout
        class Tee:
            def __iter__(s):
                for line in src:
                    log("OUT", line.rstrip()[:800])
                    yield line
        self.stdout = Tee()
        errsrc = self.stderr
        class ETee:
            def __iter__(s):
                for line in errsrc:
                    log("ERR", line.rstrip()[:800])
                    yield line
        self.stderr = ETee()
ag.subprocess.Popen = LogPopen
ag.STALL = 90
ag.TIMEOUT = 150
b = ag.AntigravityBrain(cfg)
b.on_tool = lambda n: log("on_tool", n)
for q in sys.argv[1:] or ["What time is it right now? Use the get_datetime tool."]:
    try:
        log("ASK", q)
        log("REPLY", b.respond(q, spoken=False))
    except Exception as e:
        log("ERROR", type(e).__name__, e)
log("done")
