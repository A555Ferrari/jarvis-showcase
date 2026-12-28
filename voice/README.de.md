# Die Stimmen von JARVIS

[English](README.md) | **Deutsch**

Stand: **seit 20. Dezember 2026 im Einsatz** (nach mehreren Hörrunden nach Gehör ausgesucht). Zum Anhören: [englische Probe](../docs/voice/sample_en.mp3) · [deutsche Probe](../docs/voice/sample_de.mp3)

| | Englisch | Deutsch |
|---|---|---|
| **Programm** | [Piper](https://github.com/rhasspy/piper), Stimme `en_GB-jenny_dioco-medium` | [NeuTTS Nano German](https://huggingface.co/neuphonic/neutts-nano-german-q8-gguf) (q8 GGUF), Stimme aus einer Referenz |
| **Läuft auf** | jarvis-server (CPU) | jarvis-server (CPU) seit 21. Dezember 2026, etwa 1,3 s pro Sekunde Ton |
| **Skript** | [`en/jarvis_say_en.py`](en/jarvis_say_en.py) | [`de/jarvis_sag.py`](de/jarvis_sag.py) |
| **Einstellung** | etwas langsamer (1.05), weniger Rauschen (0.35 / 0.5), danach entrauscht und Lautstärke angeglichen | Satz für Satz, der beste von 4 Versuchen nach Tonhöhe, Ausspracheliste |

## Woher die Stimmen kommen

Es wird keine echte Person geklont und auch kein Schauspieler. JARVIS übernimmt den *Stil* des Assistenten aus dem Film (ruhig, knapp, höflich, etwas trocken), nicht die Stimme von jemandem.

- **Englisch:** die Stimme Jenny aus dem Piper-Projekt, trainiert mit dem [Jenny-Datensatz](https://github.com/dioco-group/jenny-tts-dataset) von Dioco. Namensnennung: *Jenny (Dioco)*.
- **Deutsch:** [`de/ref.wav`](de/ref.wav) ist künstlich. NeuTTS hat sie aus der englischen Piper-Ausgabe von Jenny erzeugt, und dieses deutsche Ergebnis ist jetzt die feste Referenz. Auch die deutsche Stimme geht also auf Jenny (Dioco) zurück und nicht auf die Aufnahme einer Person.

## Probleme und Lösungen

| Problem | Lösung |
|---|---|
| Kokoro (Deutsch) klang wie ein Kind, auch tiefer gestellt | Gewechselt auf NeuTTS mit eigener künstlicher Referenz |
| NeuTTS lässt in langen Texten Sätze aus | Satz für Satz erzeugen |
| Jeder Satz klang wie eine andere Stimme | Eine feste Referenz, und der Versuch, der am nächsten bei 187 Hz liegt |
| Eine NeuTTS-Ausgabe als neue Referenz klang nach Roboter | Immer von der ursprünglichen Referenz ausgehen (keine Kopie der Kopie) |
| Englische Fachwörter («Update», «Tailscale») klangen falsch | Andere Schreibweise in [`de/aussprache.tsv`](de/aussprache.tsv), geprüft mit Whisper |
| Die englische Stimme rauschte | Weniger Rauschen in Piper und Entrauschen mit ffmpeg, etwa 10 dB weniger in den Pausen |

## Bekannte Grenzen

- Deutsch: Ein einzelnes «Bot» klingt noch wie «Boot», darum sagt JARVIS «Trading-Bot». Kurze Wörter wie «Plus» werden manchmal verschluckt. Jeder Durchlauf klingt etwas anders.
- Englisch: Die neuen Piper-Einstellungen laufen seit 21. Dezember 2026 auf dem Server (`src/voice_proxy.py`). Das Nachbearbeiten mit ffmpeg gibt es nur im eigenständigen Skript.
- Die deutsche Stimme ist am 21. Dezember 2026 auf den Server gezogen. Der Code für diesen Dienst ist noch nicht in diesem Repo.

## Benutzen

**Deutsch sprechen lassen:** `python voice/de/jarvis_sag.py "Guten Morgen, Ivan." -o gruss.wav`

**Neues Fachwort:** eine Zeile in `de/aussprache.tsv`, z. B. `Docker<TAB>Docker`.
