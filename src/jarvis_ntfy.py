#!/usr/bin/env python3
"""Answers to JARVIS notifications: a few fixed commands from ntfy. No AI, everything else is ignored.

Notifications from JARVIS always have a title, messages typed by hand do not. That way JARVIS never answers itself.
"""
import json, os, re, sqlite3, subprocess, time, urllib.request

NTFY = "http://127.0.0.1:8180/"
PROXY = "http://127.0.0.1:11435"
DB = "/var/lib/jarvis/metrics.db"
VON_JARVIS = "/var/lib/jarvis/pc_shutdown_by_jarvis"        # so the watchdog does not report the shutdown as a crash
PC_SSH = ["ssh", "-i", "/root/.ssh/n8n_wol_key_rsa", "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "user@192.168.1.100"]
TITEL = "JARVIS Antwort"
HILFE = "Ich verstehe: «Status», «PC an», «PC aus» und «Hilfe»."
ALT = 120                                                    # do not execute older commands
BEFEHLE = {"ki fertig": "ki_fertig", "ki pause": "ki_pause", "status": "status", "läuft alles": "status", "hilfe": "hilfe", "help": "hilfe",
           "pc an": "an", "pc ein": "an", "pc start": "an", "pc starten": "an", "pc einschalten": "an", "pc wecken": "an",
           "pc aus": "aus", "pc ausschalten": "aus", "pc herunterfahren": "aus", "pc aus ja": "aus_ja"}


def log(*a):
    print(time.strftime("%F %T"), *a, flush=True)


def befehl(m, jetzt=None):
    """Read the command from an ntfy message, otherwise None."""
    if m.get("event") != "message" or m.get("title") or (jetzt or time.time()) - m.get("time", 0) > ALT:
        return None
    t = " ".join(re.sub(r"[^\wäöü ]", " ", m.get("message", "").lower()).split())
    if t in BEFEHLE:
        return BEFEHLE[t]
    return "hilfe" if re.match(r"(pc|jarvis)\b", t) and len(t) <= 60 else None


def _json(pfad, post=False):
    return json.load(urllib.request.urlopen(urllib.request.Request(PROXY + pfad, method="POST" if post else "GET"), timeout=25))


def am_pc():
    """Who is at the PC right now? Name, '' for nobody, None if unknown. Disconnected users in the background do not count."""
    try:
        r = subprocess.run(PC_SSH + ["quser"], capture_output=True, timeout=15)
        z = r.stdout.decode("cp850", "ignore").splitlines()
        if not z:
            return None if r.returncode == 255 else ""
        for l in z[1:]:
            if re.search(r"\b(console|konsole|aktiv|active)\b", l, re.I):
                return l.strip(" >").split()[0]
        return ""
    except Exception:
        return None


def warte(an, sekunden):
    ende = time.time() + sekunden
    while time.time() < ende:
        p = _json("/api/pc")
        if (p["online"] if an else not p["host"]):
            return True
        time.sleep(3)
    return False


def pc_an():
    if _json("/api/pc")["host"]:
        return "Der PC ist schon an."
    if not _json("/api/pc/wake", True).get("ok"):
        return "Das Wecken hat nicht geklappt."
    return "Der PC ist an." if warte(True, 120) else "Ich habe den PC geweckt, er antwortet aber noch nicht."


def pc_aus(sicher=False):
    if not _json("/api/pc")["host"]:
        return "Der PC ist schon aus."
    if not sicher:
        wer = am_pc()
        if wer is None:
            return "Ich sehe nicht, ob jemand am PC ist, darum bleibt er an. Trotzdem ausschalten: «PC aus ja»"
        if wer:
            return f"Am PC ist gerade {wer} angemeldet" + ", darum bleibt er an. Trotzdem ausschalten: «PC aus ja»"
    open(VON_JARVIS, "w").close()
    if not _json("/api/pc/shutdown", True).get("ok"):
        return "Das Herunterfahren hat nicht geklappt."
    return "Der PC ist aus." if warte(False, 120) else "Der PC fährt herunter, ist aber noch nicht aus."


def status():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
    try:
        t, j = con.execute("SELECT t, json_extract(j,'$.status') FROM m WHERE json_extract(j,'$.status') IS NOT NULL ORDER BY t DESC LIMIT 1").fetchone()
    finally:
        con.close()
    d = json.loads(j); z = d["zahlen"]
    s = [b["name"] + ": " + b["wert"] for b in d["bereiche"] if b["stufe"] != "ok"] or ["Alles läuft."]
    if time.time() - t > 600:
        s.insert(0, "Achtung, der Wächter hat seit über 10 Minuten nichts gemessen.")
    s.append("Desktop-PC " + next((b["wert"] for b in d["bereiche"] if b["id"] == "pc"), "unbekannt"))
    r = subprocess.run(["qm", "list"], capture_output=True, text=True, timeout=20).stdout
    vms = [l.split()[1] for l in r.splitlines()[1:] if " running " in l]
    s.append("VMs an: " + ", ".join(vms) if vms else "VMs aus")
    s.append(f"Server {z['temp']:.0f} °C, {z['frei_gb']:.0f} GB frei")
    return "\n".join(s)


def ki(was):
    a = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11441/ampel/" + was, method="POST"), timeout=15))
    if not a.get("ok"):
        return "Es läuft gerade kein Spiel, da gibt es nichts umzuschalten."
    return "Gut, der Auftrag wird noch fertig gemacht." if was == "fertig" else "Pausiert. Nach dem Spiel geht es weiter."


TUN = {"ki_fertig": lambda: ki("fertig"), "ki_pause": lambda: ki("pause"), "status": status, "hilfe": lambda: HILFE, "an": pc_an, "aus": pc_aus, "aus_ja": lambda: pc_aus(True)}


def antworte(topic, text):
    urllib.request.urlopen(urllib.request.Request(NTFY + topic, text.encode(), {"Title": TITEL, "Priority": "3"}), timeout=10).read()


def main():
    topic, zuletzt = open("/root/.jarvis_ntfy_topic").read().strip(), str(int(time.time()))
    log("hoert zu")
    while True:
        try:
            with urllib.request.urlopen(f"{NTFY}{topic}/json?since={zuletzt}", timeout=120) as r:   # ntfy sends a keepalive every 45 s
                for z in r:
                    m = json.loads(z)
                    if m.get("event") == "message":
                        zuletzt = m["id"]
                    b = befehl(m)
                    if not b:
                        continue
                    log("Befehl", b)
                    try:
                        a = TUN[b]()
                    except Exception as e:
                        log("FEHLER", repr(e)[:200]); a = "Das hat gerade nicht geklappt."
                    antworte(topic, a); log("Antwort", a.replace("\n", " | "))
        except Exception as e:
            log("Verbindung weg", repr(e)[:120]); time.sleep(5)


if __name__ == "__main__":
    main()
