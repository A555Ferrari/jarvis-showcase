#!/usr/bin/env python3
"""GPU traffic light: a gate in front of Ollama on the desktop PC (30.12.2026).

All model requests from JARVIS and Hermes pass through here (127.0.0.1:11441 -> PC:11434).
While a game runs on the PC, no new request gets through (HTTP 423). If a job was already running when the game
started, the light asks by push and pauses after 60 s without an answer. Then the graphics memory is cleared.
How it detects a game: gpu_ampel_pc.ps1 runs over SSH on the PC, nothing is installed there.

  GET  /ampel          state
  POST /ampel/fertig   finish the running job despite the game
  POST /ampel/pause    pause immediately
"""
import asyncio, base64, json, os, sys, time, urllib.request

PC = os.environ.get("AMPEL_PC", "http://192.168.1.100:11434")
PORT = int(os.environ.get("AMPEL_PORT", "11441"))
STAND = os.environ.get("AMPEL_STAND", "/var/lib/jarvis/ampel.json")
PS1 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gpu_ampel_pc.ps1")
PC_SSH = ["ssh", "-i", "/root/.ssh/n8n_wol_key_rsa", "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
          "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3", "user@192.168.1.100"]
NTFY = "http://127.0.0.1:8180/"
NTFY_KNOPF = "https://SERVER.TAILNET.ts.net:8444/"
FRAGE_S = 60      # wait this long for an answer
RUHE_S = 90       # gap between two steps of a job that still counts as "working"
FERTIG_S = 180    # after "finish": this long without a request and the job counts as done
ENDE_S = 45       # the game must be gone for this long (restart, map change)
WEG_S = 120       # without news from the PC the state counts as unknown
RECHNET = ("api/chat", "api/generate", "api/embed", "api/embeddings", "v1/chat/completions", "v1/completions",
           "v1/embeddings", "v1/responses", "v1/messages")


def log(*a):
    print(time.strftime("%F %T"), *a, flush=True)


class Ampel:
    """State only, no network. modus: normal | frage (ask) | fertig (finish) | pause"""

    def __init__(self, uhr=time.time):
        self.uhr = uhr
        self.modus, self.spiel, self.spiel_seit, self.ende_ab, self.frage_ab = "normal", None, 0, None, 0
        self.gemeldet, self.letzte, self.letzter_wer = 0, 0, ""
        self.aktiv, self._n = {}, 0

    # jobs
    def arbeitet(self):
        return bool(self.aktiv) or self.uhr() - self.letzte < RUHE_S

    def darf(self):
        return self.modus != "pause"

    def beginne(self, wer, modell=""):
        self._n += 1
        self.aktiv[self._n] = (wer, modell, self.uhr())
        self.letzte, self.letzter_wer = self.uhr(), wer
        return self._n

    def beende(self, nr):
        if self.aktiv.pop(nr, None):
            self.letzte = self.uhr()

    # reports from the PC and timeouts; returns an event or None
    def melde(self, spiel):
        t = self.uhr()
        self.gemeldet = t
        if spiel:
            self.ende_ab = None
            if self.spiel:
                self.spiel = spiel
                return None
            self.spiel, self.spiel_seit = spiel, t
            if self.arbeitet():
                self.modus, self.frage_ab = "frage", t
                return "frage"
            self.modus = "pause"
            return "pause"
        if self.spiel:
            if self.ende_ab is None:
                self.ende_ab = t
            if t - self.ende_ab >= ENDE_S:
                return self._frei()
        return None

    def _frei(self):
        self.modus, self.spiel, self.ende_ab = "normal", None, None
        return "frei"

    def tick(self):
        t = self.uhr()
        if self.spiel and t - self.gemeldet > WEG_S:
            return self._frei()
        if self.modus == "frage" and t - self.frage_ab >= FRAGE_S:
            self.modus = "pause"
            return "pause"
        if self.modus == "fertig" and not self.aktiv and t - self.letzte >= FERTIG_S:
            self.modus = "pause"
            return "pause"
        return None

    def fertig(self):
        if not self.spiel:
            return False
        self.modus, self.letzte = "fertig", self.uhr()
        return True

    def pause(self):
        if not self.spiel:
            return False
        self.modus = "pause"
        return True

    def bild(self):
        t = self.uhr()
        farbe = "spielt" if self.spiel else "arbeitet" if self.arbeitet() else "frei"
        return {"farbe": farbe, "darf": self.darf(), "modus": self.modus, "spiel": self.spiel,
                "spiel_seit": int(self.spiel_seit) if self.spiel else 0,
                "wer": self.letzter_wer if self.arbeitet() else "", "aktiv": len(self.aktiv),
                "pc_meldet": t - self.gemeldet < WEG_S, "t": int(t)}


def push(titel, text, knoepfe=()):
    try:
        topic = open("/root/.jarvis_ntfy_topic").read().strip()
        k = {"Title": titel, "Priority": "4" if knoepfe else "2", "Tags": "video_game"}
        if knoepfe:
            k["Actions"] = "; ".join(f"http, {n}, {NTFY_KNOPF}{topic}, method=POST, body={b}, clear=true" for n, b in knoepfe)
        urllib.request.urlopen(urllib.request.Request(NTFY + topic, text.encode(), k), timeout=10).read()
    except Exception as e:
        log("push FEHLER", repr(e)[:120])


def baue(ampel, pc=PC, melden=push, stand=STAND):
    import httpx
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse, StreamingResponse
    app = FastAPI()
    client = httpx.AsyncClient(timeout=httpx.Timeout(None, connect=3.0))
    app.state.leeren = False

    def merke():
        try:
            tmp = stand + ".tmp"
            with open(tmp, "w") as f:
                json.dump(ampel.bild(), f, ensure_ascii=False)
            os.replace(tmp, stand)
        except Exception as e:
            log("Stand FEHLER", repr(e)[:120])

    async def leere():
        """Unload the models as soon as no step is running any more."""
        if not app.state.leeren or ampel.aktiv or ampel.darf():
            return
        app.state.leeren = False
        try:
            for m in (await client.get(pc + "/api/ps", timeout=5)).json().get("models", []):
                r = await client.post(pc + "/api/generate", json={"model": m["name"], "keep_alive": 0}, timeout=30)
                log("Grafikspeicher geleert:", m["name"], r.status_code)
        except Exception as e:
            log("Leeren FEHLER", repr(e)[:120])

    async def ereignis(e):
        if not e:
            return
        log("Ampel:", e, ampel.spiel or "")
        if e == "frage":
            await asyncio.to_thread(melden, "Desktop-PC", f"{ampel.letzter_wer or 'Die KI'} arbeitet noch auf dem PC. Ohne Antwort pausiere ich in einer Minute.",
                                    (("Fertig machen", "KI fertig"), ("Pausieren", "KI pause")))
        if e == "pause":
            app.state.leeren = True
        merke()

    async def takt():
        while True:
            try:
                await ereignis(ampel.tick())
                if ampel.modus == "normal":
                    app.state.leeren = False
                await leere()
                merke()
            except Exception as e:
                log("Takt FEHLER", repr(e)[:160])
            await asyncio.sleep(app.state.takt)

    app.state.takt, app.state.ereignis, app.state.lauf = 3, ereignis, takt

    @app.get("/ampel")
    async def zustand():
        return ampel.bild()

    @app.post("/ampel/{was}")
    async def schalte(was: str):
        if was not in ("fertig", "pause"):
            return JSONResponse({"ok": False}, status_code=404)
        ok = getattr(ampel, was)()
        if ok and was == "pause":
            await ereignis("pause")
        merke()
        return {"ok": ok, **ampel.bild()}

    @app.api_route("/{pfad:path}", methods=["GET", "POST", "HEAD"])
    async def durch(pfad: str, request: Request):
        wer = "Unbekannt"
        if pfad.startswith("als/") and pfad.count("/") >= 2:      # /als/Hermes/v1/...: the sender is part of the address
            _, wer, pfad = pfad.split("/", 2)
        rechnet = request.method == "POST" and pfad in RECHNET
        if rechnet and not ampel.darf():
            return JSONResponse({"error": f"Ampel: Auf dem Desktop-PC läuft gerade ein Spiel ({ampel.spiel})."}, status_code=423)
        body = await request.body()
        nr = None
        if rechnet:
            try:
                modell = str(json.loads(body).get("model", ""))
            except Exception:
                modell = ""
            nr = ampel.beginne(wer[:30], modell)
        kopf = {k: v for k, v in request.headers.items() if k.lower() in ("content-type", "accept")}
        try:
            antwort = await client.send(client.build_request(request.method, f"{pc}/{pfad}", content=body, headers=kopf,
                                                             params=request.query_params), stream=True)
        except Exception as e:
            ampel.beende(nr)
            return JSONResponse({"error": f"Desktop-PC nicht erreichbar ({type(e).__name__})"}, status_code=502)
        except BaseException:
            ampel.beende(nr)
            raise

        async def gen():
            try:
                async for stueck in antwort.aiter_raw():
                    yield stueck
            finally:
                ampel.beende(nr)
                await antwort.aclose()

        weiter = {k: v for k, v in antwort.headers.items() if k.lower() == "content-encoding"}
        return StreamingResponse(gen(), status_code=antwort.status_code, headers=weiter, media_type=antwort.headers.get("content-type"))

    return app


async def lausche(ampel, ereignis):
    """Keeps an SSH line to the PC open that delivers the name of the running game every 8 s ("-" = none)."""
    befehl = "powershell -NoProfile -EncodedCommand " + base64.b64encode(open(PS1, encoding="utf-8").read().encode("utf-16-le")).decode()
    verbunden = False
    while True:
        p = None
        try:
            p = await asyncio.create_subprocess_exec(*PC_SSH, befehl, stdin=asyncio.subprocess.DEVNULL,
                                                     stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
            while True:
                z = await asyncio.wait_for(p.stdout.readline(), 60)
                if not z:
                    break
                t = z.decode("utf-8", "ignore").strip()
                if not t.startswith("SPIEL "):
                    continue
                if not verbunden:
                    verbunden = True
                    log("PC meldet sich")
                name = t[6:].strip()
                await ereignis(ampel.melde(None if name == "-" else name[:60]))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log("Leitung zum PC:", repr(e)[:120])
        finally:
            if p and p.returncode is None:
                p.kill()
                await p.wait()
        if verbunden:
            verbunden = False
            log("PC meldet sich nicht mehr")
        await asyncio.sleep(20)


async def main():
    import uvicorn
    ampel = Ampel()
    app = baue(ampel)
    asyncio.create_task(app.state.lauf())
    asyncio.create_task(lausche(ampel, app.state.ereignis))
    log("Ampel bereit auf", PORT)
    await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning", timeout_graceful_shutdown=3)).serve()


if __name__ == "__main__":
    asyncio.run(main())
