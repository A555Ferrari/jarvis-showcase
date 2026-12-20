"""JARVIS English voice: Piper with en_GB-jenny_dioco-medium, plus a light clean-up chain.

Usage:  python jarvis_say_en.py "Text" -o out.mp3   (needs piper-tts and ffmpeg)

Settings chosen by ear (Dec 2026):
- length_scale 1.05: slightly slower, calm butler pace
- noise_scale 0.35 / noise_w 0.5: less hiss and wobble than Piper's defaults
- ffmpeg: denoise, cut rumble and the top end, gentle compression, loudness -16 LUFS
"""
import argparse, os, subprocess, tempfile, wave
from piper import PiperVoice, SynthesisConfig

MODEL = os.environ.get("JARVIS_PIPER_EN", "/opt/jarvis/piper/en_GB-jenny_dioco-medium.onnx")
CFG = SynthesisConfig(length_scale=1.05, noise_scale=0.35, noise_w_scale=0.5, sentence_silence=0.25)
FX = ("afftdn=nr=12:nf=-45,highpass=f=90,lowpass=f=9500,"
      "acompressor=threshold=-20dB:ratio=2:attack=5:release=60,loudnorm=I=-16:TP=-2")

ap = argparse.ArgumentParser()
ap.add_argument("text")
ap.add_argument("-o", required=True)
a = ap.parse_args()

voice = PiperVoice.load(MODEL)
raw = tempfile.mktemp(suffix=".wav")
with wave.open(raw, "wb") as w:
    voice.synthesize_wav(a.text, w, syn_config=CFG)
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af", FX, a.o], check=True)
os.remove(raw)
