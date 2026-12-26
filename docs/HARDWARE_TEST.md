# Hardware-Abnahme v0.2

Alle folgenden Schritte sind bewusst manuell, nicht automatisch ausgeführt. Start mit lokaler Loopback-Prüfung, danach lokaler Echo-Server. Mit neutralem Testwort sprechen, keine persönlichen Informationen. Nicht für Dauerbetrieb oder Hi-Fi-/Messgeräte-Zertifizierung vorgesehen.

## Installation

Raspberry Pi OS Lite auf einer separaten microSD vorbereiten. Im Pi über eigenes WLAN/LAN anmelden (keine Zugangsdaten veröffentlichen). Ein bereits vorhandener OS-Datenträger wird nicht überschrieben; vorher sichern.

```bash
sudo apt update
sudo apt install git python3 alsa-utils
git clone https://github.com/SaschaSch1984/nest84-voice-satellite.git
cd nest84-voice-satellite
python3 --version                 # mindestens 3.10
python3 satellite.py --version    # 0.2.0
python3 satellite.py selftest
python3 satellite.py doctor
```

Wähle die tatsächlich angezeigten ALSA-Karten. Bevorzugt `plughw:CARD=<ID>,DEV=<N>` statt fester Kartenindices; bei gleicher ID für mehrere Geräte Nummern prüfen. Bei stummen Aufnahmen `alsamixer` prüfen (Capture/Unmute). Keine vermeintlich passenden Kartennummern aus diesem Beispiel übernehmen.

## 1. Lokaler Audio-Loopback ohne Netzwerk

```bash
python3 satellite.py hardware-test --seconds 5 --volume-percent 10 --report hardware-test-local.json
```

Bei Bedarf `--capture` und `--playback` ergänzen. Eingabe `TEST` bestätigt genau eine Aufnahme. Sprache wird temporär aufgezeichnet, unverändert für Messung genutzt und leiser wiedergegeben; ohne `--url` wird **keine Netzwerk-Anfrage** gestellt. Die Antwort "y" bedeutet nur, dass der Bediener die Aufnahme deutlich hörte. Der JSON-Bericht speichert Aggregate, nicht WAV, Text, Token oder Hostname. Berichte werden nicht überschrieben; zuerst prüfen, dann ggf. anonymisiert teilen.

- Bei digitaler Stille: Gerät/Verbindung und Mikrofonpegel prüfen.
- Sehr leise RMS < -45 dBFS: grobe Orientierung, nicht als universeller Grenzwert.
- Clipping: Aufnahmeverstärkung/Abstand korrigieren.
- Unbekannt oder nicht hörbar: Test endet mit Fehlerstatus (keine Freigabe). Auch nach einem hörbaren Test ist Qualität nicht automatisch bestätigt.
- Notiere praktische Sprachverständlichkeit in 0,3 m / 1 m / 2 m Abstand. Keine Fernfeld-Fähigkeit behaupten, solange nicht getestet.
- Bei MAX98357A-Ausgang ist möglicherweise kein Hardwaremixer vorhanden; `--volume-percent` ist Software-Amplitudenbegrenzung, kein garantierter Schalldruck.

## 2. Netzwerk-Echo (freiwillig)

Auf einem eigenen Linux-Testserver:

```bash
python3 satellite.py server --mode echo
```

Auf dem Pi in Terminal 1 mit dem eigenen SSH-Account:

```bash
ssh -N -o ExitOnForwardFailure=yes -L 8080:127.0.0.1:8080 user@your-server
```

Auf dem Pi in Terminal 2:

```bash
python3 satellite.py hardware-test --url http://127.0.0.1:8080 --seconds 5 --volume-percent 10 --report hardware-test-echo.json
```

Dieser Modus überträgt die **bewusst bestätigte** Aufnahme. Der Test fordert bitidentische Rückgabe durch den Echo-Server, misst die Rundlaufzeit, spielt die Antwort ab und fragt nach Hörbarkeit. Nicht für den AI-Modus verwenden. SSH verschlüsselt den Transport; optionalen Token wie in README beschrieben lokal setzen. Keine persönlichen IPs oder Schlüssel in Berichten.

## 3. Strom, Temperatur und Dauer

- Beginne mit offenem, sicher fixiertem Aufbau. Kontrolliere Versorgung und Verbindungen vor Einschalten.
- Nutze bei vorhandenem `vcgencmd` die Ausgabe von `vcgencmd get_throttled` und `vcgencmd measure_temp` (Board-/OS-spezifisch).
- Fünf manuelle Aufnahme-/Playback-Durchläufe; prüfe Aussetzer, Unterspannungshinweise, ungewöhnliche Erwärmung und WLAN-Verbindungsqualität.
- Nach einem bestandenen offenen Test erneut im Gehäuse testen; Belüftung und passende Montage erforderlich.
- Wiederhole nach Reboot, um die richtige ALSA-Auswahl zu bestätigen.

## 4. Ergebnis je Testgerät (Vorlage)

| Feld | Messwert |
|---|---|
| Pi-Modell / OS / Python | offen |
| USB-Mikrofon / Ausgabe / Variante | offen |
| Lautstärke / Position | offen |
| 0,3 / 1 / 2 m Verständlichkeit | offen |
| Pegel / Clipping / Echo ms (JSON) | offen |
| Power / Temperatur / fünf Durchläufe | offen |
| Gehäuse / Abstand / Kabel | offen |
| Ergebnis / Abweichungen | nicht getestet |

GitHub CI prüft nur synthetische WAV-Daten, Transport, Berechnung, Bestätigung und Abläufe mit gemockten Geräten. Das ersetzt keine echte Mikrofon-/Lautsprecher-Abnahme und prüft nicht die Option Whisper/Ollama/TTS.
