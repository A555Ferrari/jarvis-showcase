# JARVIS: mein privater KI-Assistent auf eigener Hardware

**Deutsch** | [English](README.en.md)

Ich bin Informatiker-Lernender im 2. Lehrjahr (EFZ, Fachrichtung Plattformentwicklung) in der Schweiz. JARVIS ist mein Freizeitprojekt seit Juli 2026: ein Sprach- und Chat-Assistent, der komplett auf meiner eigenen Hardware läuft und im Alltag wirklich Dinge erledigt.

![JARVIS in Aktion](docs/demo.gif)

*Echte JARVIS-Oberfläche in rund 70 Sekunden: Würfeln, Franken umrechnen, Tic-Tac-Toe, ein Word-Dokument vom Desktop-PC und das Monitoring. Während der Desktop-PC startet, läuft das Video im Zeitraffer. Im Video ist noch das alte Monitoring zu sehen. Die Chat-Titel in der Seitenleiste sind erfundene Beispiele. [Video in voller Qualität (MP4)](docs/demo.mp4)*

**Selbst ausprobieren:** [Interaktive Demo im Browser](https://a555ferrari.github.io/jarvis-showcase/demo/) (geskriptet, ohne echtes Modell) · [Monitoring-Demo](https://a555ferrari.github.io/jarvis-showcase/demo/monitoring.html) (erfundene Messwerte)

---

## Auf einen Blick

| | |
|---|---|
| **Was** | Persönlicher KI-Assistent mit Sprache und Text, über 45 Werkzeugen, kleinen Spielen und proaktiven Hinweisen |
| **Hardware** | Ein alter Laptop als Server (läuft 24/7, nur CPU) und mein Desktop-PC als Rechenknoten bei Bedarf |
| **Modelle** | granite4:3b auf dem Laptop, gemma4:26b auf dem Desktop-PC, beide lokal über Ollama |
| **Zeitraum** | seit Juli 2026, laufend im Einsatz |
| **Zugriff** | nur über mein privates Netz (Tailscale), auf Handy, Laptop und PC gleich |
| **Rollen** | Konzept, Architektur, Einrichtung, Tests und Entscheidungen: ich. Programmier-Partner: Claude (Anthropic), siehe [Wie das Projekt entstanden ist](#wie-das-projekt-entstanden-ist) |

## Ziel

Ich wollte einen Assistenten wie JARVIS aus Iron Man, aber echt und privat: einen, dem ich Kalender, Mails und Notizen anvertrauen kann, ohne dass die Daten bei einer Cloud landen. Und einen, der nicht nur plaudert, sondern handelt: Erinnerungen setzen, Termine eintragen, den PC starten, Dateien erstellen.

Ausserdem wollte ich lernen, wie man so ein System von Grund auf aufbaut: Server, Dienste, Netzwerk, KI-Modelle, Sicherheit.

## Das Problem

1. **Cloud-Assistenten sehen alles.** Siri, Alexa oder ChatGPT schicken meine Daten an fremde Server.
2. **Grosse KI-Modelle brauchen eine starke Grafikkarte.** Die habe ich nur im Desktop-PC, und den will ich nicht 24 Stunden laufen lassen (Strom, Lärm).
3. **Kleine Modelle erfinden Dinge.** Sie behaupten zum Beispiel „Erinnerung gesetzt“, ohne es wirklich getan zu haben.

## Meine Lösung

**Kleines Modell entscheidet, grosses Modell rechnet nur bei Bedarf:**

```
   Anfrage
      |
      v
+-------------------+        braucht mehr?     +------------------------+
|  Laptop (24/7)    |  -- ja -->  Wake-on-LAN   |  Desktop-PC (on-demand)|
|  kleines Modell   | ------------------------> |  grosses Modell (GPU)  |
|  Router + Tools   |  <-- Antwort ------------ |                        |
+-------------------+                           +------------------------+
      |                                          danach Auto-Shutdown
   Antwort (direkt, wenn das kleine Modell reicht)
```

- Der stromsparende Laptop läuft immer und beantwortet einfache Fragen selbst.
- Braucht eine Anfrage mehr Leistung oder Werkzeuge, weckt JARVIS den Desktop-PC per Wake-on-LAN und sagt das auch an.
- Ist der PC fertig, fährt er wieder herunter. Läuft er zu lange, erinnert mich JARVIS daran.
- Spiele haben Vorrang: Läuft auf dem PC ein Spiel, sperrt die **GPU-Ampel** die grossen Modelle. JARVIS antwortet dann mit dem kleinen Modell oder sagt, dass gerade gespielt wird.
- Gegen erfundene Erfolgsmeldungen gibt es den **Wahrheits-Wächter**: Er prüft jede Antwort, ob eine als erledigt gemeldete Aktion wirklich durch einen Werkzeugaufruf belegt ist. Wenn nicht, wird die Antwort korrigiert.

## Was JARVIS kann

| Bereich | Funktionen |
|---|---|
| **Gespräch** | Sprache und Text in einer Web-Oberfläche, Antworten werden Satz für Satz vorgelesen, Privat-Chat ohne Speicherung |
| **Alltag** | Erinnerungen und Timer (auch wiederkehrend, mit Schlummern), Einkaufsliste, Notizen, Kalender, Mails lesen, Kontakte |
| **Wissen** | Websuche, Webseiten und Dokumente lesen und zusammenfassen, eigene Wissensbasis mit Suche, Gedächtnis über alte Gespräche, Recherche-Modus |
| **Erstellen** | Word-, Excel-, PowerPoint- und PDF-Dateien erstellen und ändern, Bilder erzeugen, Python-Code in einer Sandbox ausführen |
| **Kleine Helfer** | Exakter Rechner, Einheiten und Währungen umrechnen (Tageskurs der EZB), echter Zufall (Würfel, Münze, Zahl, Auswahl), sichere Passwörter und PINs, QR-Codes für Links, Text und WLAN |
| **Spiele** | Zahlenraten, Galgenmännchen, Tic-Tac-Toe (leicht bis unschlagbar) und Schere-Stein-Papier, die Spiellogik läuft im Code |
| **System** | Desktop-PC wecken und ausschalten, auch mit einer kurzen Nachricht über ntfy («PC an», «PC aus», «Status»), Monitoring mit 14 Tagen Verlauf, Ping und Portscan im eigenen Netz (Security-Lab) |
| **Von selbst** | Morgenbriefing (Wetter, Termine, Mails), Push-Meldungen bei Problemen mit Diensten, Speicher oder Festplatte und wenn die grossen Modelle auf dem PC nicht mehr starten, Hinweis vor frühen Terminen |

## Drei Agenten, eine Wissensbasis

| Agent | Aufgabe |
|---|---|
| **JARVIS** | Der Butler (dieses Projekt): erinnern, planen, später auch das Licht |
| **Hermes** | Der Arbeitskollege: bekommt ein Ziel und Zeit dafür. Läuft auf dem Server und als Desktop-App am PC |
| **Claude** | Für schwierige Arbeiten, die sicher funktionieren müssen |

![Pyramide: Brain und Obsidian als Basis, darauf die drei Agenten, oben die Werkzeuge](docs/wissensbasis.svg)

Früher musste ich jedem Agenten alles neu erklären. Jetzt haben alle dasselbe Wissen, und wenn ich wechsle, macht der nächste weiter.

- **Brain:** kurze Fakten für die Agenten, in einer SQLite-Datenbank mit Volltext- und Vektorsuche. Neue Einträge gelten erst als bestätigt, wenn ich sie bestätige.
- **Obsidian:** ganze Dokumente, die auch ich lese.

Wie das genau funktioniert, steht in meinem [Homelab-Repo](https://github.com/A555Ferrari/homelab/blob/main/docs/wissensbasis.md). Am PC braucht Hermes für Terminal-Befehle meine Freigabe.

## So sieht es aus

Die Bilder zeigen die echte Oberfläche, Chat-Titel und Messwerte sind erfunden. Der Startbildschirm:

![JARVIS Oberfläche](docs/screenshot-ui.png)

Ein Privat-Chat mit einer Beispielfrage:

![JARVIS Privat-Chat](docs/screenshot-chat.png)

*Echter Privat-Chat. Dieser Chat wird nirgends gespeichert.*

Der kleine Roboter über dem Eingabefeld ist Funke. Er schläft, denkt mit und warnt, wenn auf dem Server etwas nicht stimmt.

![JARVIS Monitoring](docs/screenshot-monitoring.png)

*Die Monitoring-Seite, hier mit erfundenen Werten: zuerst die Antwort auf «läuft alles?», dann zehn Bereiche und der Verlauf über 14 Tage. Der Server ist ein Laptop, darum meldet JARVIS auch, wenn er auf Akku läuft (Stromausfall).*

![Monitoring am Handy, links alles in Ordnung, rechts mit einer Störung](docs/screenshot-monitoring-handy.png)

*Am Handy ist die Seite kurz. Farbe gibt es nur bei Problemen, und die rutschen nach oben. Zum Ausprobieren: [Monitoring-Demo](https://a555ferrari.github.io/jarvis-showcase/demo/monitoring.html).*

### Interaktive Demo

Öffne [`demo/index.html`](demo/index.html) im Browser, ein Server ist nicht nötig. Die Demo zeigt die JARVIS-Oberfläche und **mögliche Gespräche**, durch die du dich klicken kannst:

- Erinnerung setzen und verschieben
- PC wecken, mit Ansage
- PC ausschalten, mit Sicherheitsrückfrage
- Portscan im eigenen Netz, nur mit Erlaubnisliste
- Wahrheits-Wächter korrigiert eine erfundene Erfolgsmeldung

Zu jedem Schritt erklärt ein Panel, welche Lösung dahintersteckt und wo sie im Code liegt. Die Gespräche sind vorbereitet, hinter der Demo läuft kein echtes Modell.

## Verwendete Technik

| Bereich | Werkzeuge |
|---|---|
| **Programmierung** | Python (FastAPI, asyncio), HTML/CSS/JavaScript |
| **KI-Modelle** | Ollama mit granite4:3b und gemma4:26b, nomic-embed-text für die Suche |
| **Sprache** | Whisper (Spracherkennung), Piper mit der Stimme «Jenny» (Englisch), NeuTTS Nano German mit eigener synthetischer Referenzstimme (Deutsch), siehe [`voice/`](voice/README.de.md) |
| **Bilder** | ComfyUI auf dem Desktop-PC |
| **Server** | Debian, systemd-Dienste, Docker (Sandbox), SQLite |
| **Netzwerk** | Tailscale (privater Zugriff), Wake-on-LAN, SSH, nginx |
| **Anbindungen** | iCloud (Kalender, Mail, Kontakte), ntfy (Push aufs Handy), Siri-Kurzbefehl |
| **Entwicklung** | Git und GitHub, Claude Code |

## Wie das Projekt entstanden ist

JARVIS ist mein Projekt: Idee, Ziel und alle wichtigen Entscheidungen kommen von mir. Beim Programmieren hatte ich einen starken Partner, **Claude** (Anthropic), vor allem Claude Code. Gearbeitet habe ich wie ein Projektleiter mit einem Entwickler im Team: Ich sage, was gebaut wird und warum, prüfe das Ergebnis und entscheide, ob es so bleibt.

**Mein Teil**
- **Idee und Konzept:** ein Assistent, der lokal läuft, wirklich Dinge erledigt und meine Daten nicht in eine Cloud schickt.
- **Architektur:** Laptop als stromsparender Dauer-Server, Desktop-PC nur bei Bedarf per Wake-on-LAN, Zugriff nur über mein privates Netz (Tailscale).
- **Hardware und Netzwerk:** Server, Desktop-PC mit Ollama, Wake-on-LAN und Tailscale auf allen meinen Geräten eingerichtet.
- **Regeln und Grenzen:** Ich lege fest, was JARVIS darf. Zum Beispiel bleibt mein Schul-Mailkonto draussen, der Privat-Chat speichert nichts, das Sicherheitslabor läuft nur zusammen mit mir, und die Filterregeln der Bildgenerierung bearbeite nur ich selbst.
- **Testen im Alltag:** Ich benutze JARVIS jeden Tag auf Handy, Laptop und PC, finde Fehler, beschreibe sie genau und prüfe die Lösung am echten System.
- **Freigabe:** Nichts geht ohne mein Okay live oder an die Öffentlichkeit.

**Claudes Teil**
- Den grössten Teil des Codes schreiben, Fehler suchen und Tests bauen.
- Lösungswege vorschlagen und erklären, damit ich verstehe, wie alles zusammenhängt, und selbst entscheiden kann.

Die Commits, an denen Claude mitgearbeitet hat, sind im Git-Verlauf als Co-Autor gekennzeichnet. Ich finde es wichtig, das offen zu zeigen.

**Was ich dabei gelernt habe:** einen Linux-Server betreiben (systemd, Docker, nginx), Netzwerkthemen wie Wake-on-LAN und VPN, wie Sprachmodelle Werkzeuge aufrufen und wo man ihnen nicht trauen darf, und wie man ein grösseres Projekt plant, Anforderungen klar formuliert, testet und dokumentiert. Dazu kommt etwas, das in der IT immer wichtiger wird: mit KI so zusammenarbeiten, dass am Ende ein System entsteht, das man selbst versteht und verantwortet.

## Herausforderungen und was ich gelernt habe

| Problem | Lösung |
|---|---|
| Das Modell behauptet „erledigt“, ohne das Werkzeug aufzurufen | Wahrheits-Wächter prüft jede Erfolgsmeldung. Kritische Rückfragen (z. B. „PC wirklich ausschalten?“) sind fest im Code, nicht dem Modell überlassen |
| PC antwortet nicht auf Ping, obwohl er läuft | Windows blockt Ping. Der Status wird über den Ollama-Port geprüft |
| Ohne Werkzeuge rät das kleine Modell | JARVIS weckt den PC, sobald Werkzeuge nötig sind, und sagt es offen |
| Leere Antworten, wenn das grosse Modell ausfällt | Fehler werden sichtbar gemeldet statt verschluckt |
| Der PC war an, aber Ollama startete keine Modelle mehr, und ich merkte es erst Tage später | Eine Probe prüft bei jedem Start des PCs, ob wirklich ein Modell antwortet |
| Ein grosses Modell belegte beim Gamen die Grafikkarte | GPU-Ampel: Läuft ein Spiel, kommt keine Anfrage durch. Laufende Aufträge fragen nach und pausieren nach einer Minute |
| Gemma 4 lieferte Fehler und leere Antworten | Denk-Modus („Think“) abgeschaltet |
| Fremde Texte (Mails, Webseiten) könnten JARVIS Befehle unterschieben | Fremder Text wird für das Modell als „nur Daten, keine Anweisung“ markiert |
| Ein Sprachmodell rechnet ungenau und „würfelt“ nicht wirklich | Rechnen, Zufall, Passwörter und Spiele laufen im Code. Eindeutige Kurzbefehle wie „würfle“ oder „17*23“ beantwortet JARVIS sofort ohne Modell, auch wenn der Desktop-PC aus ist |
| Erzeugte Passwörter landeten im Gesprächsverlauf | Sie werden vor dem Speichern automatisch durch „[nicht gespeichert]“ ersetzt |

Jede Änderung wird am echten System getestet und mit Regressionstests abgesichert.

## Sicherheit und Datenschutz

- **Lokal:** Modelle, Spracherkennung und Sprachausgabe laufen auf eigener Hardware. Erinnerungen, Gedächtnis und Wissensbasis liegen in lokalen Datenbanken.
- **Ins Internet geht nur, was nötig ist:** Websuche, Wetter, News, iCloud.
- **Privat-Chat:** nichts wird gespeichert, kein Zugriff auf Mail, Kalender, Kontakte, Notizen oder Server.
- **Bestätigung vor riskanten Aktionen:** PC ausschalten, Termine löschen, Portscan.
- **Erzeugte Passwörter und PINs** werden nicht im Gesprächsverlauf gespeichert.
- **Security-Lab nur im eigenen Netz:** Erlaubnisliste, keine Internet-Ziele, keine Angriffe, alles wird geloggt.
- **Code des Modells läuft in einer Sandbox:** Docker ohne Netz, schreibgeschützt, ohne Rechte, mit Speicher- und Zeitlimit.
- **Zugangsdaten** liegen geschützt auf dem Server, nie im Code, Log oder Chat. In diesem Repo sind Geräte-Adressen Platzhalter, Vorlage: [`.env.example`](.env.example).

## Bekannte Grenzen

- Ohne Desktop-PC antwortet nur das kleine Modell mit weniger Werkzeugen. Das Aufwecken kann mehrere Minuten dauern.
- Die GPU-Ampel ist mit einem Ersatzprogramm geprüft, mit einem echten Spiel noch nicht.
- Der Wahrheits-Wächter erkennt bekannte Muster, nicht jede Form einer erfundenen Antwort.
- Die Markierung „nur Daten“ für fremde Texte ist ein Hinweis an das Modell, keine harte Sperre.
- Das Repo ist eine Projektvorstellung, kein Installationspaket: Pfade und Geräte sind auf mein Setup zugeschnitten. Das Brain selbst ist nicht dabei, ohne es läuft JARVIS trotzdem.
- Ein Nutzer, keine Benutzerverwaltung. Der Schutz ist das private Netz.

## Wie es weitergeht

- **Smart Home:** JARVIS soll das Licht in meinem Zimmer steuern, später möglichst viel mehr. Dafür kommt Home Assistant auf eigene Hardware (z. B. einen Raspberry Pi), getrennt vom JARVIS-Server.
- **Strengere Sperre für fremde Inhalte:** Nachdem JARVIS eine Mail oder Webseite gelesen hat, darf er in derselben Runde keine Aktionen mehr ausführen.
- **Messbare Qualität:** feste Testfragen pro Modell, Ergebnisse als Tabelle hier in der Doku.
- **Sprache:** ein Aktivierungswort („Wake-Word“).
- **Desktop Integration:** Eigenes Terminal mit Live-Monitoring und Input-Möglichkeit zur direkten Kommunikation mit Jarvis.
- **Agenten-Zugriff begrenzen:** Private Notizen werden weiter synchronisiert, sollen aber für keinen Agenten lesbar sein.

Schon umgesetzt und deshalb nicht mehr auf der Liste: kleine Werkzeuge (QR-Codes, Zufallszahlen, Passwörter, Einheiten umrechnen), Spiele und das Monitoring, die GPU-Ampel, Hermes am PC mit Claude Code, eigenem Browser-Profil und Not-Aus, ein separater Hermes-Agent neben Jarvis, ein geräteübergreifendes gemeinsames Gedächtnis ("Brain") für Claude, Jarvis und Hermes samt Obsidian-Vault, ein lokaler, verschlüsselter Passwort-Safe für alle eigenen Geräte, Pi-hole als Werbeblocker, sowie neue Stimmen für Englisch und Deutsch, die beide auf dem Server laufen ([Hörproben](voice/README.md)).

## Projektstruktur

| Ordner / Datei | Inhalt |
|---|---|
| `src/routing_proxy.py` | Herzstück: Router kleines/grosses Modell, Wake-on-LAN, Werkzeuge ausführen |
| `src/jarvis_agent.py` | Agent-Schleife und Werkzeug-Beschreibungen |
| `src/truth_guard.py` | Wahrheits-Wächter, eigenständig mit Demo |
| `src/voice_proxy.py` | Sprache: Whisper, Modell, Piper |
| `voice/` | Stimmen: englische Piper-Einstellungen, deutsche NeuTTS-Stimme mit Ausspracheliste, Hörproben |
| `src/jarvis_watch.py` | Wache und Morgenbriefing |
| `src/jarvis_tools_small.py` | Kleine Helfer: Rechnen, Zufall, Passwort, QR-Code, Umrechnen (mit und ohne Modell) |
| `src/jarvis_games.py` | Spiele mit Zustand pro Gespräch |
| `src/jarvis_metrics.py` | Monitoring: Messpunkte, Verlauf, Bericht |
| `src/jarvis_status.py` | Monitoring: «läuft alles?» in zehn Bereichen |
| `src/jarvis_modell.py` | Prüft, ob auf dem Desktop-PC wirklich Modelle starten |
| `src/jarvis_ntfy.py` | Feste Befehle über ntfy, ohne KI |
| `src/jarvis_speech.py` | Sprach-Dienst: Erkennung und beide Stimmen, für JARVIS und Hermes |
| `src/gpu_ampel.py` | GPU-Ampel: Spiele haben Vorrang vor der KI |
| `src/jarvis_*.py` | weitere Werkzeuge (Kalender, Mail, Wissensbasis, Dateien, Bilder, Security-Lab …) |
| `ui/` | Web-Oberfläche, Monitoring-Seite und Funke (`buddy.js`) |
| `demo/` | interaktive Demo und Monitoring-Demo |
| `systemd/` | Dienst-Definitionen |
| `docs/` | [Architektur](docs/ARCHITEKTUR.md) und Screenshots |

## Ähnliche Projekte

Die Idee kommt von J.A.R.V.I.S. aus den Iron-Man-Filmen: ein Assistent, mit dem man einfach redet und der dann Dinge erledigt. Erst später habe ich mir andere Projekte mit demselben Namen angesehen und daraus Ideen für die Doku übernommen (nur Ideen, kein Code): [isair/jarvis](https://github.com/isair/jarvis), [open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis), [ethanplusai/jarvis](https://github.com/ethanplusai/jarvis), [Priler/jarvis](https://github.com/Priler/jarvis), [sukeesh/Jarvis](https://github.com/sukeesh/Jarvis).

Was meines anders macht: die Verbindung zum Alltag (Kalender, Mail, Erinnerungen), das stromsparende Zusammenspiel von Laptop und Desktop-PC und der Wahrheits-Wächter.

## Fragen?

Ich freue mich über Fragen, Feedback und Ideen. Am einfachsten über ein [Issue](../../issues) hier im Repo.

---

## Lizenz

MIT, siehe / see [`LICENSE`](LICENSE).
