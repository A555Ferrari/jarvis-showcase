"""JARVIS German voice ("Stimme 3", run 2) on NeuTTS Nano German (q8 GGUF), CPU only.

Usage:  python jarvis_sag.py "Text" [-o out.wav] [--still]
Without -o the result is played with afplay (macOS).

How it works:
- Zero-shot voice cloning from ref.wav + its exact transcript ref.txt.
  ref.wav is synthetic (see ../README.md), not a recording of a real person.
- English tech words are respelled via aussprache.tsv, numbers are written out (num2words).
- Long texts get truncated by the model, so the text is generated sentence by sentence.
- Every run is random: each sentence gets up to 4 takes, the take whose pitch is closest
  to the fixed voice (~187 Hz) wins. This keeps the voice stable across sentences.
"""
import sys, os, re, time, argparse, subprocess, tempfile
import numpy as np, soundfile as sf, librosa, torch

D = os.path.dirname(os.path.abspath(__file__))
SR = 24000
TARGET_HZ = 187

ap = argparse.ArgumentParser()
ap.add_argument("text")
ap.add_argument("-o")
ap.add_argument("--still", action="store_true", help="no status output")
a = ap.parse_args()

from neutts import NeuTTS
tts = NeuTTS(backbone_repo="neuphonic/neutts-nano-german-q8-gguf", backbone_device="cpu",
             codec_repo="neuphonic/neucodec", codec_device="cpu")

# Encode the reference once and cache it
cp = os.path.join(D, "ref_codes.pt")
if os.path.exists(cp):
    codes = torch.load(cp)
else:
    codes = tts.encode_reference(os.path.join(D, "ref.wav"))
    torch.save(codes, cp)
REF = open(os.path.join(D, "ref.txt"), encoding="utf-8").read().strip()


def pronounce(t):
    """Respell tech words from aussprache.tsv and write out numbers (if num2words is installed)."""
    for line in open(os.path.join(D, "aussprache.tsv"), encoding="utf-8"):
        if line.startswith("#") or "\t" not in line:
            continue
        word, spoken = line.rstrip("\n").split("\t", 1)
        t = re.sub(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", spoken, t, flags=re.I)
    try:
        from num2words import num2words
        t = re.sub(r"\d+([.,]\d+)?",
                   lambda m: num2words(float(m.group().replace(",", ".")) if m.group(1) else int(m.group()), lang="de"), t)
    except ImportError:
        pass
    return t


def median_hz(w):
    f, _, _ = librosa.pyin(librosa.resample(w, orig_sr=SR, target_sr=16000), fmin=70, fmax=400, sr=16000)
    f = f[~np.isnan(f)]
    return np.median(f) if len(f) > 5 else 0


text = pronounce(a.text)
sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
t0 = time.time()
out = []
for s in sentences:
    best = None
    for _ in range(4):
        w = tts.infer(s, codes, REF)
        if len(w) < SR * 0.35:          # empty or broken take
            continue
        w, _ = librosa.effects.trim(w, top_db=35)
        if len(w) < SR * 0.3:
            continue
        d = abs(median_hz(w) - TARGET_HZ)
        if best is None or d < best[0]:
            best = (d, w)
        if d < 8:                        # close enough, stop early
            break
    if best:
        out += [best[1], np.zeros(int(SR * 0.3), np.float32)]

y = np.concatenate(out) if out else np.zeros(SR // 2, np.float32)
f = a.o or tempfile.mktemp(suffix=".wav")
sf.write(f, y, SR)
if not a.still:
    print(f"{len(sentences)} sentences, {len(y)/SR:.1f}s audio, {time.time()-t0:.1f}s compute -> {f}", file=sys.stderr)
if not a.o:
    subprocess.run(["afplay", f])
sys.stdout.flush(); sys.stderr.flush()
os._exit(0)   # llama_cpp raises a harmless TypeError on normal interpreter shutdown
