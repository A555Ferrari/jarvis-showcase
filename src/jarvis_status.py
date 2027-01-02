#!/usr/bin/env python3
"""Overall picture for the monitoring page and Funke (27.12.2026), without AI.

The watchdog (jarvis_watch.py) calls it every minute. Result: 10 areas with a level ok / warn / bad, a short value and
details. The page reads it from the newest measuring point (metrics.db) under "status".
Funke reads vtest/status.json in the web UI folder.

A problem only counts after 3 checks in a row and is gone after 2 clean ones.
Push notifications are still sent only by jarvis_watch.py with its own rules.
"""
import glob, json, os, re, socket, sqlite3, subprocess, time, urllib.error, urllib.request

DB = "/var/lib/jarvis/metrics.db"
STATE = "/var/lib/jarvis/status_state.json"
FUNKE = "/root/jarvis-ui/vtest/status.json"
NETZ_STAND, NETZ_LOG = "/var/lib/jarvis-netz.stand", "/var/log/jarvis-netz.log"
BK = "/root/backups"
TS = "100.64.0.10"
UNITS = ["jarvis-ampel", "jarvis-home", "jarvis-ntfy", "jarvis-proxy", "jarvis-voice", "jarvis-speech", "jarvis-shortcut", "ollama", "docker", "tailscaled", "jarvis-stt-tunnel",
         "hermes-bridge", "hermes-ui-api", "security-lab-mcp", "jarvis-brain-http", "jarvis-brain-inbox", "jarvis-hermes-log",
         "containers-backup", "vaultwarden-backup", "jarvis-autosave", "jarvis-vault-import", "jarvis-netz"]
AN, AB = 3, 2                       # checks until "problem" / until "resolved"
TEMP_HEISS, TEMP_N = 90, 5          # from 5 hot readings within 30 minutes
PC_LANGE_H = 2
RANG = {"ok": 0, "warn": 1, "bad": 2}
WTAG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def zeit(t):
    if not t:
        return "nie"
    a, b = time.localtime(t), time.localtime()
    tage = (time.mktime(b[:3] + (12, 0, 0, 0, 0, -1)) - time.mktime(a[:3] + (12, 0, 0, 0, 0, -1))) / 86400
    tag = "heute" if tage < .5 else "gestern" if tage < 1.5 else WTAG[a.tm_wday] if tage < 6.5 else f"{a.tm_mday}.{a.tm_mon}."
    return f"{tag} {a.tm_hour:02d}:{a.tm_min:02d}"


def dauer(s):
    m = int(s // 60)
    if m < 60:
        return f"{m} Min."
    if m < 2880:
        return f"{m // 60} Std."
    return f"{m // 1440} Tagen"


def _units():
    r = subprocess.run(["systemctl", "show", "--timestamp=unix", "-p", "Id,ActiveState,Result,ExecMainExitTimestamp"] + UNITS,
                       capture_output=True, text=True, timeout=15)
    out = {}
    for blk in r.stdout.split("\n\n"):
        kv = dict(l.split("=", 1) for l in blk.splitlines() if "=" in l)
        if kv.get("Id"):
            ts = kv.get("ExecMainExitTimestamp", "").lstrip("@")
            out[kv["Id"].rsplit(".", 1)[0]] = {"a": kv.get("ActiveState"), "r": kv.get("Result"), "t": int(ts) if ts.isdigit() else 0}
    return out


def _ctr():
    r = subprocess.run(["docker", "ps", "--format", "{{.Names}}|{{.Status}}"], capture_output=True, text=True, timeout=10)
    return dict(l.split("|", 1) for l in r.stdout.splitlines() if "|" in l)


def _http(url):
    """True if the service answers (302/401/404 also means it is alive)."""
    try:
        urllib.request.urlopen(url, timeout=5).read(200)
        return True
    except urllib.error.HTTPError as e:
        return e.code < 500
    except Exception:
        return False


def _dns(server):
    """A real DNS question to Pi-hole (example.com A)."""
    q = b"\x4a\x56\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x07example\x03com\x00\x00\x01\x00\x01"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(4)
        try:
            s.sendto(q, (server, 53))
            a = s.recv(512)
            return a[:2] == q[:2] and (a[3] & 15) == 0
        except OSError:
            return False


def _neu(muster):
    f = glob.glob(f"{BK}/{muster}")
    return max((os.path.getmtime(x) for x in f), default=0)


def _hist():
    """Temperatures of the last 30 minutes."""
    con = sqlite3.connect(DB, timeout=10)
    try:
        return [t for (t,) in con.execute("SELECT json_extract(j,'$.temp') FROM m WHERE t >= ?", (time.time() - 1800,)) if t is not None]
    finally:
        con.close()


def _modell():
    """Result of the last probe by jarvis_modell.py."""
    try:
        return json.load(open("/var/lib/jarvis/modell.json"))
    except Exception:
        return {}


def _naechstes_backup():
    """Next scheduled run, for the start page."""
    r = subprocess.run(["systemctl", "show", "containers-backup.timer", "vaultwarden-backup.timer", "-p", "NextElapseUSecRealtime"],
                       capture_output=True, text=True, timeout=10)
    z = [time.mktime(time.strptime(x, "%Y-%m-%d %H:%M:%S")) for x in re.findall(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", r.stdout)]
    return int(min(z)) if z else None


class Bereich:
    def __init__(self, id_, name):
        self.id, self.name, self.wert, self.z = id_, name, "läuft", []

    def add(self, label, value, stufe="ok", kurz=None, satz=None):
        self.z.append({"l": label, "v": value, "s": stufe, "k": kurz or value, "satz": satz or f"{self.name}: {label} {value}."})

    def dienst(self, u, unit, label, stufe="bad"):
        a = (u.get(unit) or {}).get("a", "unbekannt")
        if a == "active":
            self.add(label, "läuft")
        else:
            self.add(label, "läuft nicht", stufe, f"{label} läuft nicht", f"{self.name}: {label} läuft nicht.")

    def container(self, c, name, label, stufe="bad", ruht=False):
        st = c.get(name)
        if st and "unhealthy" not in st and "Restarting" not in st:
            self.add(label, "läuft")
        elif ruht:
            self.add(label, "kurz gestoppt fürs Backup")
        else:
            self.add(label, "läuft nicht" if not st else "gestört", stufe, f"{label} {'läuft nicht' if not st else 'gestört'}",
                     f"{self.name}: {label} {'läuft nicht' if not st else 'ist gestört'}.")

    def antwort(self, ok, label, stufe="bad"):
        self.add(label, "antwortet" if ok else "antwortet nicht", "ok" if ok else stufe, f"{label} antwortet nicht",
                 f"{self.name}: {label} antwortet nicht.")

    def lauf(self, u, unit, label, max_h, stufe="warn"):
        x = u.get(unit) or {}
        if x.get("a") == "activating":
            return self.add(label, "läuft gerade")
        if x.get("r") not in ("success", None):
            self.add(label, f"Fehler {zeit(x.get('t'))}", stufe, f"{label} fehlgeschlagen", f"{label} ist fehlgeschlagen ({zeit(x.get('t'))}).")
        elif x.get("t") and time.time() - x["t"] > max_h * 3600:
            self.add(label, f"zuletzt {zeit(x['t'])}", stufe, f"{label} überfällig", f"{label} lief zuletzt {zeit(x['t'])}.")
        else:
            self.add(label, zeit(x.get("t")) if x.get("t") else "seit dem Start noch nicht gelaufen")


def _bereiche(d, pc_since=0):
    u, c, now = _units(), _ctr(), time.time()
    sichert = (u.get("containers-backup") or {}).get("a") in ("activating", "active")
    B = []

    b = Bereich("jarvis", "JARVIS"); B.append(b)
    b.antwort(d.get("proxy_ms") is not None, "Chat")
    b.antwort(d.get("voice_ms") is not None, "Sprache")
    b.antwort(d.get("ollama_ms") is not None, "KI-Modell auf dem Laptop")
    b.dienst(u, "jarvis-speech", "Sprachausgabe", "warn")
    b.dienst(u, "jarvis-shortcut", "Kurzbefehle", "warn")
    b.container(c, "jarvis-ui", "Web-Oberfläche")
    b.dienst(u, "jarvis-home", "Startseite", "warn")
    b.dienst(u, "jarvis-ntfy", "Befehle per ntfy", "warn")
    b.container(c, "ntfy", "Push-Meldungen", "warn")
    b.container(c, "open-webui", "Open WebUI", "warn", sichert)
    b.container(c, "searxng", "Websuche", "warn", sichert)
    b.container(c, "n8n", "n8n", "warn", sichert)

    b = Bereich("hermes", "Hermes"); B.append(b)
    b.container(c, "hermes", "Agent")
    b.antwort(_http(f"http://{TS}:9119/"), "Dashboard", "warn")
    b.dienst(u, "hermes-bridge", "Verbindung zum Desktop-PC", "warn")
    b.dienst(u, "hermes-ui-api", "Eigene Oberfläche", "warn")
    b.container(c, "security-lab-kali", "Security-Lab", "warn")
    b.dienst(u, "security-lab-mcp", "Security-Lab-Anschluss", "warn")

    b = Bereich("brain", "Brain"); B.append(b)
    b.antwort(_http("http://172.30.0.1:8770/"), "Gedächtnis")
    b.lauf(u, "jarvis-brain-inbox", "Eingang vom Handy", 1)
    b.lauf(u, "jarvis-hermes-log", "Hermes-Protokoll", 1)

    b = Bereich("server", "Server"); B.append(b)
    b.wert = "läuft seit " + dauer((d.get("uptime_h") or 0) * 3600)
    t = _hist() or [d.get("temp") or 0]
    heiss = sum(1 for x in t if x >= TEMP_HEISS)
    if d.get("temp") is not None:
        if heiss >= TEMP_N:
            b.add("Temperatur", f"{d['temp']:.0f} °C, zuletzt bis {max(t):.0f} °C", "warn", f"zu heiss, bis {max(t):.0f} °C",
                  f"Der Server wird zu heiss: bis {max(t):.0f} °C in der letzten halben Stunde.")
        else:
            b.add("Temperatur", f"{d['temp']:.0f} °C, zuletzt bis {max(t):.0f} °C")
    f, p = d.get("disk_free_gb") or 0, d.get("disk") or 0
    s = "bad" if p >= 92 else "warn" if p >= 80 else "ok"
    b.add("Speicher", f"{f:.0f} GB frei, {p:.0f} % voll", s, f"nur noch {f:.0f} GB frei", f"Der Speicher wird knapp: nur noch {f:.0f} GB frei.")
    r = d.get("ram") or 0
    b.add("Arbeitsspeicher", f"{r:.0f} % belegt", "bad" if r >= 95 else "warn" if r >= 88 else "ok", f"Arbeitsspeicher {r:.0f} % voll",
          f"Der Arbeitsspeicher ist zu {r:.0f} % voll.")
    if d.get("ac") is not None:
        b.add("Strom", "Netz" if d["ac"] else f"Akku, {d.get('bat')} %", "ok" if d["ac"] else "bad", f"läuft auf Akku ({d.get('bat')} %)",
              f"Der Server läuft auf Akku ({d.get('bat')} %). Netzteil oder Strom weg?")
    try:    # local-lvm holds the disks of the VMs
        x = float(subprocess.run(["lvs", "--noheadings", "-o", "data_percent", "pve/data"], capture_output=True, text=True, timeout=10).stdout)
        b.add("Platz für VMs", f"{x:.0f} % voll", "warn" if x >= 85 else "ok", f"VM-Platz {x:.0f} % voll", f"Der Platz für VMs ist zu {x:.0f} % voll.")
    except Exception:
        pass
    b.dienst(u, "docker", "Docker")
    b.dienst(u, "tailscaled", "Tailscale")

    b = Bereich("pc", "Desktop-PC"); B.append(b)
    an = now - pc_since if d.get("pc") and pc_since else 0
    b.wert = "unbekannt" if d.get("pc") is None else "aus" if not d["pc"] else "an" + (f" seit {dauer(an)}" if an >= 60 else "")
    b.add("Zustand", b.wert)
    if d.get("pc") and an > 600:
        b.dienst(u, "jarvis-stt-tunnel", "Verbindung für Sprache und Bilder", "warn")

    b.dienst(u, "jarvis-ampel", "GPU-Ampel")
    if d.get("pc"):
        try:
            a = json.load(open("/var/lib/jarvis/ampel.json"))
            if not a.get("pc_meldet") and an > 600:
                b.add("Spiel-Erkennung", "meldet sich nicht", "warn", "Spiel-Erkennung meldet sich nicht", "Ich sehe nicht, ob auf dem PC ein Spiel läuft.")
            else:
                b.add("Grafikkarte", f"Spiel läuft ({a['spiel']})" if a["farbe"] == "spielt" else f"{a['wer'] or 'KI'} arbeitet" if a["farbe"] == "arbeitet" else "frei")
        except Exception:
            pass

    m = _modell()
    if m.get("stumm", 0) >= 8:
        b.add("Grosse Modelle", "Ollama antwortet nicht", "warn", "Ollama antwortet nicht", "Der Desktop-PC ist an, aber Ollama antwortet dort nicht.")
    elif m.get("ok") is False:
        b.add("Grosse Modelle", f"starten nicht, geprüft {zeit(m['t'])}", "warn", "grosse Modelle starten nicht", "Die grossen Modelle auf dem Desktop-PC starten nicht.")
    elif m.get("ok"):
        b.add("Grosse Modelle", f"starten, geprüft {zeit(m['t'])}")

    b = Bereich("backups", "Backups"); B.append(b)
    zeiten = []
    for label, muster in (("JARVIS-Daten", "jarvis-data/history-*.db"), ("Brain", "jarvis-data/brain-*.db"), ("Hermes", "jarvis-data/hermes-*.tgz"),
                          ("Vaultwarden", "vaultwarden/*.tgz"), ("Open WebUI", "containers/open-webui-*.tgz"), ("n8n", "containers/n8n-*.tgz"),
                          ("Websuche", "containers/searxng-*.tgz")):
        z = _neu(muster); zeiten.append(z); alt = (now - z) / 3600
        b.add(label, zeit(z), "bad" if alt > 54 else "warn" if alt > 30 else "ok", f"{label} zuletzt {zeit(z)}", f"Backup fehlt: {label}, zuletzt {zeit(z)}.")
    b.wert = zeit(min(zeiten))
    b.lauf(u, "containers-backup", "Nachtlauf Daten", 30)
    b.lauf(u, "vaultwarden-backup", "Nachtlauf Vaultwarden", 30)
    try:
        z = [l for l in open("/var/log/jarvis-autosave.log", errors="replace") if re.search(r"OK: gepusht|FEHLER|ABBRUCH", l)]
        kaputt = bool(z) and "OK: gepusht" not in z[-1]
    except OSError:
        kaputt = False
    if kaputt:
        b.add("GitHub", "letzter Lauf fehlgeschlagen", "warn", "GitHub fehlgeschlagen", "Die GitHub-Sicherung ist fehlgeschlagen.")
    else:
        b.lauf(u, "jarvis-autosave", "GitHub", 30)

    b = Bereich("internet", "Internet"); B.append(b)
    try:
        weg = open(NETZ_STAND).read().split()
    except OSError:
        weg = []
    try:
        log = [l.strip() for l in open(NETZ_LOG, errors="replace") if l.strip()]
    except OSError:
        log = []
    ts = lambda l: time.mktime(time.strptime(l[:19], "%Y-%m-%d %H:%M:%S"))
    ok = [l for l in log if "WIEDER OK" in l]
    b.wert = f"stabil seit {zeit(ts(ok[-1]))}" if ok else "stabil"
    for k, label, s in (("router", "Router", "bad"), ("internet", "Internet", "bad"), ("dns", "Namensauflösung", "warn"), ("github", "GitHub", "warn")):
        b.antwort(k not in weg, label, s)
    n = sum(1 for l in ok if now - ts(l) < 7 * 86400)
    b.add("Ausfälle in 7 Tagen", str(n))
    b.lauf(u, "jarvis-netz", "Letzte Prüfung", 1)

    b = Bereich("vault", "Vault und Passwörter"); B.append(b)
    b.container(c, "vaultwarden", "Passwort-Tresor")
    b.antwort(_http("http://127.0.0.1:8222/alive"), "Tresor-Zugang")
    b.antwort(_http(f"http://{TS}:5005/"), "Vault-Sync")
    b.lauf(u, "jarvis-vault-import", "Vault-Import in Open WebUI", 30)
    try:
        r = subprocess.run(["journalctl", "-u", "jarvis-vault-import", "-n", "12", "-o", "cat", "--no-pager"], capture_output=True, text=True, timeout=10)
        f = re.findall(r"fehlgeschlagen: (\d+)", r.stdout)
        if f:
            b.add("Import-Fehler", f[-1], "warn" if int(f[-1]) else "ok", f"{f[-1]} Notizen nicht importiert", f"Beim Vault-Import sind {f[-1]} Notizen fehlgeschlagen.")
    except Exception:
        pass

    b = Bereich("pihole", "Pi-hole"); B.append(b)
    b.container(c, "pihole", "Container")
    b.antwort(_dns(TS), "Namensabfrage")

    b = Bereich("lego", "LEGO-Server"); B.append(b)
    b.container(c, "redroid", "Android", "warn")
    b.container(c, "ws-scrcpy", "Bildübertragung", "warn")
    spiel = subprocess.run(["pgrep", "-f", "lego.bricksmore"], capture_output=True).returncode == 0
    b.add("Spiel", "läuft" if spiel else "nicht gestartet")
    if not spiel:
        b.wert = "bereit"
    return B


def _state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {"n": {}, "aktiv": {}, "weg": {}, "ereignisse": []}


def _write(pfad, daten):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    tmp = pfad + ".tmp"
    with open(tmp, "w") as f:
        json.dump(daten, f, ensure_ascii=False)
    os.chmod(tmp, 0o644)
    os.replace(tmp, pfad)


def status(d, pc_since=0, test=False):
    """Check the areas, debounce, return the picture. test=True: write nothing, show problems at once."""
    now, st = int(time.time()), _state()
    B, akt, n, weg = _bereiche(d, pc_since), st["aktiv"], {}, {}
    out, probleme, gesehen = [], [], set()
    for b in B:
        stufe, kurz = "ok", None
        for z in b.z:
            key = f"{b.id}:{z['l']}"
            gesehen.add(key)
            if z["s"] != "ok":
                n[key] = st["n"].get(key, 0) + 1
                if test or key in akt or n[key] >= AN:
                    if key not in akt:
                        akt[key] = {"seit": now}
                        st["ereignisse"].append({"t": now, "s": z["s"], "text": z["satz"]})
                    akt[key].update(stufe=z["s"], kurz=z["k"], satz=z["satz"])
                else:
                    z["s"] = "ok"
            elif key in akt:
                weg[key] = st["weg"].get(key, 0) + 1
                if weg[key] >= AB:
                    st["ereignisse"].append({"t": now, "s": "ok", "text": akt[key]["satz"].rstrip(".") + " (behoben)"})
                    del akt[key], weg[key]
                else:
                    z["s"] = akt[key]["stufe"]
            if key in akt and RANG[akt[key]["stufe"]] > RANG[stufe]:
                stufe, kurz = akt[key]["stufe"], akt[key]["kurz"]
        out.append({"id": b.id, "name": b.name, "stufe": stufe, "wert": kurz or b.wert,
                    "details": [[z["l"], z["v"], z["s"]] for z in b.z],
                    "seit": min((v["seit"] for k, v in akt.items() if k.startswith(b.id + ":")), default=None)})
    for k in [k for k in akt if k not in gesehen]:      # the check no longer exists (e.g. PC off)
        del akt[k]
    probleme = [{"key": k, "stufe": v["stufe"], "satz": v["satz"], "seit": v["seit"]} for k, v in akt.items()]
    probleme.sort(key=lambda p: -RANG[p["stufe"]])
    st.update(n=n, weg=weg, aktiv=akt, ereignisse=st["ereignisse"][-60:])
    k = sum(1 for a in out if a["stufe"] != "ok")
    stufe = max((a["stufe"] for a in out), key=lambda s: RANG[s])
    satz = "Alles läuft" if not k else ("1 Problem" if k == 1 else f"{k} Probleme") if stufe == "bad" else ("1 Hinweis" if k == 1 else f"{k} Hinweise")
    r = {"t": now, "stufe": stufe, "satz": satz, "zahlen": {"temp": d.get("temp"), "frei_gb": d.get("disk_free_gb"), "ram": d.get("ram")},
         "naechstes_backup": _naechstes_backup(), "bereiche": out, "ereignisse": st["ereignisse"][-15:][::-1]}
    if not test:
        _write(STATE, st)
        lange = pc_since if d.get("pc") and pc_since and now - pc_since >= PC_LANGE_H * 3600 else 0
        _write(FUNKE, {"t": now, "stufe": stufe, "probleme": probleme, "pc_seit": int(lange)})
    return r


def lage_speichern(d, pc_since=0):
    """Called by the watchdog after every reading: attach the picture to the newest one, remove it from the previous one (space)."""
    r = status(d, pc_since)
    con = sqlite3.connect(DB, timeout=10)
    try:
        con.execute("UPDATE m SET j=json_remove(j,'$.status') WHERE t=(SELECT max(t) FROM m WHERE t<?)", (d["t"],))
        con.execute("UPDATE m SET j=json_set(j,'$.status',json(?)) WHERE t=?", (json.dumps(r, ensure_ascii=False), d["t"]))
        con.commit()
    finally:
        con.close()
    return r
