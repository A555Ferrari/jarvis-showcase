#!/usr/bin/env python3
"""Does Ollama on the desktop PC really start models? Only checked while the PC is on anyway; it is never woken up.

If a model is loaded, Ollama obviously works and nothing happens. Otherwise the probe loads the small embedding model
on the CPU (no graphics card, does not disturb a game) and unloads it right away.
A failure stays until a probe succeeds again, even if the PC is switched off in between.
"""
import json, os, threading, time, urllib.error, urllib.request

PC = "http://192.168.1.100:11434"
STAND = "/var/lib/jarvis/modell.json"
PROBE = "qwen3-embedding:4b"
WARTEN = 180            # seconds after booting
ABSTAND = 3 * 3600      # when everything was fine
NOCHMAL = 300           # after a failure
_lauf = threading.Lock()


def stand():
    try:
        return json.load(open(STAND))
    except Exception:
        return {"ok": None, "t": 0, "grund": "", "stumm": 0}


def _merke(s):
    tmp = STAND + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, ensure_ascii=False)
    os.replace(tmp, STAND)


def probe():
    """(True, "") works, (False, reason) broken, (None, reason) cannot tell."""
    try:
        if json.load(urllib.request.urlopen(PC + "/api/ps", timeout=8)).get("models"):
            return True, "Modell ist geladen"
        q = json.dumps({"model": PROBE, "input": "Test", "keep_alive": 0, "options": {"num_gpu": 0}}).encode()
        a = json.load(urllib.request.urlopen(urllib.request.Request(PC + "/api/embed", q, {"Content-Type": "application/json"}), timeout=120))
        return (True, "") if a.get("embeddings") else (False, "leere Antwort")
    except urllib.error.HTTPError as e:
        g = e.read().decode("utf-8", "ignore")[:200]
        return (None, g) if e.code == 404 else (False, g)      # 404: probe model deleted, says nothing about Ollama
    except Exception as e:
        return None, repr(e)[:120]


def _arbeite():
    if not _lauf.acquire(blocking=False):
        return
    try:
        ok, grund = probe()
        s = stand()
        if ok is None:
            s["naechste"] = time.time() + NOCHMAL
        else:
            s.update(ok=ok, t=time.time(), grund=grund, naechste=time.time() + (ABSTAND if ok else NOCHMAL))
        _merke(s)
        print(time.strftime("%F %T"), "Modell-Probe", ok, grund[:120], flush=True)
    finally:
        _lauf.release()


def pruefe(online, host, seit, jetzt=None):
    """Called by the watchdog every minute: starts a probe if needed and returns the problem as text or None."""
    jetzt = jetzt or time.time()
    s = stand()
    if online and seit and jetzt - seit >= WARTEN:
        if s.get("start") != seit:                             # the PC was started again: check afresh
            s.update(start=seit, naechste=0); _merke(s)
        if jetzt >= s.get("naechste", 0):
            threading.Thread(target=_arbeite, daemon=True).start()
    stumm = s.get("stumm", 0) + 1 if host and not online else 0   # PC on, but Ollama does not answer at all
    if stumm != s.get("stumm", 0) and not _lauf.locked():
        s = stand(); s["stumm"] = stumm; _merke(s)
    if stumm >= 8:
        return "Der Desktop-PC ist an, aber Ollama antwortet dort nicht. Die grossen Modelle gehen nicht"
    if s.get("ok") is False:
        return "Die grossen Modelle auf dem Desktop-PC starten nicht (Ollama defekt)"
    return None
