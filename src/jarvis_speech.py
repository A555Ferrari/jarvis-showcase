#!/usr/bin/env python3
"""JARVIS speech service (21.12.2026)
One place for speech in and out, used by Hermes and by the voice proxy.
  POST /stt  body = audio file (any format) -> text
             desktop PC awake: large-v3-turbo through jarvis-stt-tunnel, otherwise Whisper base here.
  POST /tts  body = text (?lang=de|en|auto) -> WAV
             en: Piper Jenny (same settings as voice_proxy), de: NeuTTS nano german, reference voice see voice/de.
  GET  /health
Listens only on 127.0.0.1 and the Docker bridge, not on Tailscale/LAN.
"""
import io, os, re, subprocess, tempfile, threading, time, wave
os.environ.setdefault("HF_HOME", "/opt/jarvis/neutts/hf")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import httpx, numpy as np, soundfile as sf
from fastapi import FastAPI, Request, Response, HTTPException
from faster_whisper import WhisperModel

PC_STT_URL = "http://127.0.0.1:18765/transcribe"
PIPER_BIN = "/opt/jarvis/piper/piper/piper"
PIPER_EN = "/opt/jarvis/piper/en_GB-jenny_dioco-medium.onnx"
DE_REF = "/opt/jarvis/neutts/ref/ref_3.wav"
DE_REF_TEXT = "Guten Morgen. Alle Systeme sind online, und ich bin bereit, dir bei allen Aufgaben zu helfen."
JARVIS_FIX = re.compile(r"\b(charles|jervis|javis|chavis|jarwis|garvis|dscharvis|dschavis|gervis)\b", re.I)

app = FastAPI(title="JARVIS Speech")
whisper = WhisperModel("/opt/jarvis/neutts/whisper-base", device="cpu", compute_type="int8")
_tts_lock = threading.Lock()
_neutts = None
_de_codes = None

def log(*a): print("[speech]", *a, flush=True)

def to_wav16k(data: bytes) -> str:
    src = tempfile.NamedTemporaryFile(delete=False, suffix=".in"); src.write(data); src.close()
    dst = src.name + ".wav"
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src.name, "-ac", "1", "-ar", "16000", dst], capture_output=True)
    os.unlink(src.name)
    if r.returncode != 0: raise HTTPException(400, "Audio nicht lesbar")
    return dst

def spiel_laeuft():
    """GPU traffic light (30.12.): no speech recognition on the graphics card while gaming."""
    try: return not httpx.get("http://127.0.0.1:11441/ampel", timeout=0.5).json()["darf"]
    except Exception: return False

def stt_pc(path):
    if spiel_laeuft(): return None
    try:
        with open(path, "rb") as f:
            r = httpx.post(PC_STT_URL, content=f.read(), timeout=httpx.Timeout(60.0, connect=0.5))
        if r.status_code == 200:
            d = r.json(); log(f"STT PC lang={d.get('lang')} {d.get('seconds')}s"); return d["text"]
    except httpx.ConnectError: pass
    except Exception as e: log("STT PC Fehler", repr(e))
    return None

def stt_local(path):
    _, info = whisper.transcribe(path, language=None, beam_size=1)
    p = dict(info.all_language_probs or [])
    lang = "en" if p.get("en", 0) > 1.5 * p.get("de", 0) else "de"
    segs, _ = whisper.transcribe(path, language=lang, beam_size=5, hotwords="Jarvis",
                                 condition_on_previous_text=False, vad_filter=True)
    log(f"STT Laptop lang={lang}")
    return " ".join(s.text.strip() for s in segs).strip()

@app.post("/stt")
async def stt(req: Request):
    path = to_wav16k(await req.body())
    try:
        text = stt_pc(path)
        if text is None: text = stt_local(path)
    finally: os.unlink(path)
    return Response(JARVIS_FIX.sub("Jarvis", text), media_type="text/plain; charset=utf-8")

DE_W = set("der die das und ich ist nicht ein eine mit für fuer auf sie wie was du wir sind haben kann soll muss bitte danke ja nein aber oder wenn dann noch schon nur auch sehr hier jetzt heute".split())
EN_W = set("the and is are you to of in that it this for with on at be have has was will can not but or if here now today please thanks yes no i your hello what how my".split())
def detect(t):
    low = t.lower(); de = sum(low.count(c) for c in "äöüß") * 2; en = 0
    for w in re.findall(r"[a-zäöüß]+", low):
        de += w in DE_W; en += w in EN_W
    return "en" if en > de else "de"

def clean(t):
    t = re.sub(r"[*_`#>|\[\]]", "", t); t = re.sub(r"https?://\S+", "", t)
    return re.sub(r"\s+", " ", t).strip()

def wav_bytes(samples, sr):
    b = io.BytesIO(); sf.write(b, samples, sr, format="WAV", subtype="PCM_16"); return b.getvalue()

def tts_en(text):
    r = subprocess.run([PIPER_BIN, "--model", PIPER_EN, "--length_scale", "1.05", "--noise_scale", "0.35",
                        "--noise_w", "0.5", "--output-raw"], input=text.encode(), capture_output=True)
    if r.returncode: raise HTTPException(500, "Piper-Fehler")
    b = io.BytesIO()
    with wave.open(b, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(r.stdout)
    return b.getvalue()

def neutts():
    global _neutts, _de_codes
    if _neutts is None:
        from neutts import NeuTTS
        import glob, llama_cpp
        gguf = glob.glob("/opt/jarvis/neutts/hf/hub/models--neuphonic--neutts-nano-german-q8-gguf/snapshots/*/*.gguf")[0]
        # offline: local GGUF file instead of asking Hugging Face
        llama_cpp.Llama.from_pretrained = classmethod(lambda cls, repo_id=None, filename=None, **kw: cls(model_path=gguf, **kw))
        t0 = time.time()
        _neutts = NeuTTS(backbone_repo="neuphonic/neutts-nano-german-q8-gguf", backbone_device="cpu",
                         codec_repo="neuphonic/neucodec", codec_device="cpu")
        _de_codes = _neutts.encode_reference(DE_REF)
        log(f"NeuTTS geladen in {time.time()-t0:.1f}s")
    return _neutts

def tts_de(text):
    import librosa
    m = neutts(); out = []
    sents = [s for s in re.split(r"(?<=[.!?;:])\s+", text) if s.strip()]
    for s in sents:
        while len(s) > 220:  # split long sentences at a comma, NeuTTS likes short pieces
            cut = s.rfind(",", 0, 220); cut = cut if cut > 40 else 220
            out.append(s[:cut + 1]); s = s[cut + 1:].strip()
        out.append(s)
    audio = []
    for s in out:
        for _ in range(3):
            w = m.infer(s, _de_codes, DE_REF_TEXT)
            if len(w) > 24000 * 0.4: break
        w, _ = librosa.effects.trim(w, top_db=35)
        audio += [w, np.zeros(int(24000 * 0.25), dtype=w.dtype)]
    return wav_bytes(np.concatenate(audio), 24000)

@app.post("/tts")
async def tts(req: Request, lang: str = "auto"):
    text = clean((await req.body()).decode("utf-8", "replace"))[:5000]
    if not text: raise HTTPException(400, "kein Text")
    lang = detect(text) if lang == "auto" else lang
    t0 = time.time()
    with _tts_lock:
        data = tts_en(text) if lang == "en" else tts_de(text)
    log(f"TTS {lang} {len(text)} Zeichen in {time.time()-t0:.1f}s")
    return Response(data, media_type="audio/wav")

@app.get("/health")
def health():
    pc = False
    try: pc = httpx.get("http://127.0.0.1:18765/health", timeout=0.5).status_code == 200
    except Exception: pass
    return {"status": "ok", "stt_pc": pc, "neutts_loaded": _neutts is not None}

if __name__ == "__main__":
    import uvicorn, asyncio
    threading.Thread(target=neutts, daemon=True).start()   # preload
    async def main():
        cfgs = [uvicorn.Config(app, host=h, port=8771, log_level="warning") for h in ("127.0.0.1", "172.30.0.1")]
        await asyncio.gather(*(uvicorn.Server(c).serve() for c in cfgs))
    asyncio.run(main())
