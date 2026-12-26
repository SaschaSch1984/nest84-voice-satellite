# Hardware v0.2 – USB Edition und Löt-Bastel-Edition
**Stand:** Entwurf und Software-Tests, keine eigene Pi-/Audio-Hardware-Prüfung. Referenzteile sind nach Herstellerangaben ausgewählt; sie sind keine Einkaufspflicht.

## Gemeinsames Grundprinzip

Ein Pi pro Raum nimmt nach ausdrücklicher Bedienung Sprache auf und spielt die Antwort ab. Die rechenintensive Verarbeitung gehört später auf einen lokalen Linux-Server (Whisper, Ollama, TTS). In v0.2 wird zuerst ein lokaler Audiotest und dann der Echo-Transport getestet. Kein stets aktives Mikrofon, kein GPIO-Taster, keine automatische Smart-Home-Steuerung.

| Board | Stromversorgung (Herstellerempfehlung) | Netzwerk | Zielstatus |
|---|---|---|---|
| Pi 4 Model B (85 × 56 mm) | 5 V / 3 A USB-C | WLAN, LAN | erster Prototyp |
| Pi 2 Model B | 5 V / 2,5 A Micro-USB | LAN oder kompatibler USB-WLAN-Adapter | zweiter Testkandidat |
| Pi Zero 2 W (65 × 30 mm) | 5 V / 2,5 A Micro-USB | 2,4 GHz WLAN, ein Micro-USB-OTG-Datenport | kompakter Testkandidat |
| Pi 1 | boardabhängig, siehe Hersteller | modellabhängig | experimentell, Python 3.10+ erforderlich |

Quelle: [Raspberry Pi – Getting started](https://www.raspberrypi.com/documentation/computers/getting-started.html), [Classic SBCs](https://www.raspberrypi.com/documentation/computers/sbcs.html), [Zero models](https://www.raspberrypi.com/documentation/computers/zero.html). Die Netzteilempfehlung gilt für den Pi, nicht für beliebig viele Zusatzverbraucher. USB-Strombudget und Spannungsstabilität bei lautem Ton überprüfen. Nur geeignete USB-Netzteile verwenden; keine Netzspannungsarbeiten.

## A – USB Edition (ohne Löten)

| Menge | Bauteil | Referenz / notwendige Eigenschaft |
|---:|---|---|
| 1 | Pi 4 oder Pi 2 | vorhandenes Board |
| 1 | microSD | 16 GB oder größer, Raspberry Pi OS Lite mit Python ≥3.10 |
| 1 | Netzteil | passend zum Board, siehe oben |
| 1 | Mini USB-Mikrofon | [Adafruit 3367](https://www.adafruit.com/product/3367), 22,2 × 18,3 × 7 mm; Linux/ALSA kompatibles USB-Audio |
| 1 | Mini USB-Aktivlautsprecher | [Adafruit 3369](https://www.adafruit.com/product/3369), 84 × 43 × 32 mm; USB-Daten UND -Strom, kein reiner USB-Stromstecker/kein passiver Speaker |
| 1 | kurze USB-A-Verlängerung (optional) | Mikrofon nahe einer Gehäuseöffnung platzieren |
| 1 | WLAN-Adapter (nur wenn nötig) | Linux-kompatibel; Pi 2 hat kein integriertes WLAN |
| 1 | belüftetes Gehäuse / Halter | erst nach Größen- und Temperaturtest konstruieren |

Der Zero 2 W benötigt bei zwei USB-Geräten einen geeigneten USB-OTG-Hub (bei Bedarf separat versorgt, ohne Rückspeisung). Die USB-Edition ist deshalb zunächst für den vorhandenen Pi 4 sinnvoller.

```text
5 V USB-Netzteil ──> Pi
                     ├── USB Audio IN  ── Mini-Mikrofon
                     ├── USB Audio OUT ── USB-Aktivlautsprecher
                     └── WLAN/LAN ─────── lokaler Server (SSH-Tunnel)
```

Keine GPIO- oder I2S-Konfiguration erforderlich. Lautsprecher zunächst leise betreiben. Bei Unterspannung/USB-Aussetzern Stromversorgung und USB-Last prüfen, nicht einfach die Versorgungsspannung erhöhen.

## B – Löt-Bastel-Edition (Mini / I²S-Ausgang)

Die bewusst kleine erste Bastelvariante behält ein Mini-USB-Mikrofon als robusten Aufnahmeweg, lötet aber den digitalen Audioverstärker und den passiven Lautsprecher selbst. Damit benötigt der Zero 2 W nur einen USB-Datenanschluss. Ein zusätzliches I²S-Mikrofon am selben Bus wird erst nach gezielter ALSA-/Device-Tree-Validierung integriert: zwei unabhängige Audio-Overlays lassen sich nicht blind kombinieren.

| Menge | Bauteil | Referenz / Anforderung |
|---:|---|---|
| 1 | Pi Zero 2 W (alternativ Pi 4/2 zum Test) | Zero 2 W mit 40-poliger Stiftleiste, ggf. selbst löten |
| 1 | Netzteil + microSD | passend zum Board, siehe Tabelle |
| 1 | USB Mini-Mikrofon | Adafruit 3367 oder gleichwertig |
| 1 | Micro-USB-OTG-Hostadapter | beim Zero, am Datenport; nicht am Power-Port |
| 1 | I²S-Mono-Verstärker | [Adafruit MAX98357A #3006](https://www.adafruit.com/product/3006), ca. 19,4 × 17,8 × 3 mm ohne Anschlussüberstand |
| 1 | passiver Breitbandlautsprecher | 8 Ω, mindestens 2 W Nennbelastbarkeit, ca. 36–40 mm Außendurchmesser; kein Aktivlautsprecher |
| 1 Satz | isolierte Litzen + Schrumpfschlauch / Stiftleisten | kurze I²S-Signalleitungen, Zugentlastung; sauber verlöten |
| 1 | nichtleitende Trägerplatte + M2.5-Montagematerial | keine Leiterplatte auf Metall oder lose Schrauben legen |
| 1 | belüftetes Gehäuse | mechanische Zielmaße, keine freigegebene STL |

### Anschlussplan (40-poliger Pi, MAX98357A-Monomodul)

**Nur vollständig spannungsfrei verdrahten**: Pi herunterfahren, USB-Netzteil und alle anderen Versorgungen abziehen. Pin 1 anhand Board-Markierung identifizieren. Nicht mit fremder 5-V-Quelle in den GPIO-Header einspeisen. Modul aus dem Pi-5-V-Rail versorgen, wenn die Leistungsreserve reicht; bei Aussetzern den Aufbau stoppen und Power-Budget klären. Der MAX98357A benötigt bei 5 V je nach Lautstärke zusätzliche Stromreserve. Die folgenden BCM-GPIO-Nummern sind nicht die physischen Pin-Nummern.

| Pi physisch | Pi Signal | MAX98357A |
|---:|---|---|
| 2 | 5 V (vom Pi versorgt) | VIN |
| 6 | GND | GND |
| 12 | BCM GPIO18 / PCM_CLK | BCLK |
| 35 | BCM GPIO19 / PCM_FS | LRC / LRCLK |
| 40 | BCM GPIO21 / PCM_DOUT | DIN |

- Modul-Standardkonfiguration für GAIN und SD verwenden (beim Referenzboard unbeschaltet); abweichende Breakouts anhand ihres Datenblatts prüfen.
- Lautsprecher ausschließlich an SPK+ und SPK− des Verstärkers. **Keinen** Lautsprecheranschluss mit Masse/5 V/anderen GPIOs verbinden. Keine Kopfhörer und keinen weiteren Verstärker an den Brückenausgang.
- GPIO-Logik bleibt 3,3 V, niemals 5 V auf Signalpins. VIN des Referenzverstärkers und Logikpins sind verschiedene Anschlüsse.
- Für die Abnahme erst Sichtkontrolle und Kurzschlusscheck, dann Strom einschalten. Tiefe Software-Lautstärke (z. B. 10–25 %) wählen; leise starten und nur bei stabilem Betrieb erhöhen.
- Der Pi bleibt am vorgesehenen USB-Netzteil. Verwende keine unisolierten Adapter, offene Netzspannung oder selbstgebauten Netzteile.

```text
      Pi (40-pin)                      MAX98357A             8 Ω / ≥2 W
      5 V  physical 2  ─────────────── VIN                   Lautsprecher
      GND  physical 6  ─────────────── GND
      GPIO18 pin 12    ─────────────── BCLK                 + ── SPK+
      GPIO19 pin 35    ─────────────── LRC                  - ── SPK-
      GPIO21 pin 40    ─────────────── DIN
      USB host         ─────────────── Mini USB microphone
```

Quellen: [MAX98357A Wiring](https://learn.adafruit.com/adafruit-max98357-i2s-class-d-mono-amp/raspberry-pi-wiring), [Pinouts](https://learn.adafruit.com/adafruit-max98357-i2s-class-d-mono-amp/pinouts), [Pi GPIO](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio).

### I²S-Ausgabe konfigurieren (nur Bastel-Edition)

An einem separaten Test-Pi mit Raspberry Pi OS; zuerst die offizielle [Setup-Anleitung](https://learn.adafruit.com/adafruit-max98357-i2s-class-d-mono-amp/raspberry-pi-usage) mit OS-Version abgleichen. Keine fremden Installationsskripte ausführen.

1. Sicherung von `/boot/firmware/config.txt` erstellen (ältere OS-Versionen: `/boot/config.txt`). Prüfen, ob das Overlay in der installierten Firmware vorhanden ist, z. B. via `dtoverlay -h max98357a`. Wenn nicht vorhanden oder unbekannte I²S-Konfiguration: stoppen.
2. Als einzelne Änderung in der für dieses Board aktiven Konfigurationssektion (i.d.R. `[all]`) `dtoverlay=max98357a` ergänzen. Konflikte mit vorhandenen Audio-Overlays prüfen; keine fremden Werte pauschal löschen. Das Herstellerbeispiel deaktiviert bei Bedarf das analoge Standard-Audio. USB-Aufnahme separat belassen.
3. Neustarten; mit `python3 satellite.py doctor` und `aplay -l` / `arecord -l` die tatsächlichen Karten ermitteln.
4. Mit der tatsächlichen Gerätebezeichnung auswählen, z. B. `--capture 'plughw:CARD=MIC,DEV=0' --playback 'plughw:CARD=AMP,DEV=0'`. MIC/AMP sind **Platzhalter**, keine garantierten ALSA-Namen. Erst `--volume-percent 10` wählen. Wenn nötig Originalkonfiguration wiederherstellen und neu starten.

Treiber/Overlay, Mikrofon und Verstärker wurden im NEST84-Projekt noch nicht physisch getestet. Kein Kompatibilitätsversprechen für beliebige Module oder OS-Versionen.

## Mechanik und mehrere Räume

Geplant: schwarz-goldener PETG-Puck mit Mikrofonöffnung oben/seitlich, getrenntem Lautsprecherauslass vorne, Lüftung, Zugentlastung, lösbarem Deckel und Platz für spätere Taste/Status-LED. Netzteil extern. Kein Display, kein Akku, keine Lüfterpflicht pauschal unterstellen. Erst Pegel, Versorgung und Temperatur im offenen Aufbau testen.

- A / Pi 4: grober Ziel-Bauraum **115 × 95 × 75 mm** (inkl. Pi und Referenzlautsprecher, ohne Stecküberstände).
- B / Zero 2 W: grober Ziel-Bauraum **85 × 85 × 55 mm** (inkl. Lautsprecher und Verstärker, ohne Stecküberstände).
- Maße sind Designziele, nicht geprüfte Passform. Kabelbögen, USB-Adapter, Header, Mikrofonöffnungen, Standoffs und reale Lautsprechermaße bestimmen das finale Gehäuse. Keine ungeprüfte STL oder Bohrschablone freigegeben.

Ein zentraler Server kann mehrere Clients bedienen, aber v0.2 verarbeitet Server-Anfragen nacheinander. Keine unterbrechungsfreie Sprachsteuerung, Parallelität oder Raumzuweisung behaupten. Zunächst jeden Client einzeln über seinen eigenen lokalen SSH-Tunnel testen. Keine offenen Portfreigaben ins Internet.

Maschinenlesbare Stückliste: [hardware/bom.csv](../hardware/bom.csv).
