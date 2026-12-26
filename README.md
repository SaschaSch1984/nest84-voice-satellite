# NEST84 Voice Satellite

**Make an old Raspberry Pi your own privacy-first voice terminal.**

A small open-source DIY project from NEST84 for reusing Raspberry Pi hardware instead of buying another proprietary smart speaker. The satellite records speech only after a deliberate user action and sends it to a self-hosted voice server. No cloud account is required for the local backend.

**Status: v0.1.0 — early software prototype, looking for hardware testers.** The echo transport and validation tests pass in a Linux software environment. Real Pi/audio hardware, the optional AI pipeline and 3D-printed enclosure are not yet validated. No wake-word detection or always-on microphone is implemented.

## Architecture

```text
USB microphone -> Raspberry Pi (ALSA / Python)
                     |
                WAV over HTTP(S) or SSH tunnel
                     |
                     v
               Linux voice server
               |              |
          Echo test       faster-whisper -> Ollama -> eSpeak NG
               |              |
               +---- WAV -----+
                     |
                 Pi speaker
```

## Quick start (echo mode)

Requirements: Python 3.10+ and Linux. For recording/playback on the Pi: USB microphone, speaker (e.g. USB audio or analog output where available), Raspberry Pi OS with ALSA utilities. Pi 2/4 are intended targets; Pi 1 is experimental. Use a powered speaker or USB audio device, not a passive speaker connected directly to GPIO.

```bash
git clone https://github.com/SaschaSch1984/nest84-voice-satellite.git
cd nest84-voice-satellite
python3 satellite.py selftest
python3 satellite.py doctor
```

On the device with the microphone:

```bash
sudo apt install alsa-utils
arecord -l
aplay -l
```

Open two terminals on one Linux machine for the simplest hardware test.

```bash
# Terminal 1
python3 satellite.py server --mode echo

# Terminal 2
python3 satellite.py client --seconds 5
```

Press Enter to record for five seconds. The returned WAV is played back; type q to exit. If ALSA cannot choose your hardware, use `--capture plughw:1,0 --playback plughw:2,0` with the actual card/device IDs from ALSA. These IDs are examples, not assumptions.

### Separate Pi and server (recommended)

Keep the server bound to localhost (default). On the Pi, use an SSH account you control to tunnel to the server:

```bash
ssh -N -L 8080:127.0.0.1:8080 user@your-server
```

In a second Pi terminal, run `python3 satellite.py client` as above. The recording traverses the encrypted SSH tunnel. If the server requires authentication, set the same `NEST84_VOICE_TOKEN` environment variable on client and server using a locally generated secret; never commit it. The default server has no external listener. Remote HTTP is deliberately blocked in the client unless explicitly enabled for a trusted isolated network.

### Optional offline AI backend

Use a more capable x86-64 Linux server for transcription and the LLM; the Pi only records and plays audio. Install Ollama separately and download/select an appropriate **existing** model. Install the speech dependencies in a dedicated virtual environment:

```bash
sudo apt install python3-venv espeak-ng
python3 -m venv .venv
source .venv/bin/activate
pip install faster-whisper
# One-time model download, explicit user action:
python -c 'from faster_whisper import WhisperModel; WhisperModel("base", device="cpu", compute_type="int8")'
ollama list
python3 satellite.py server --mode assistant --model YOUR_INSTALLED_MODEL --language de
```

Then run the same client. The server uses its cached Whisper model (no automatic downloads), sends recognized text to the configured Ollama endpoint, and returns a synthesized WAV. German (de) and English (en) are currently supported. The model cannot execute commands or control smart-home equipment. This optional integration is implemented but has not been tested end-to-end with a live model in this development environment.

## Features and roadmap

- [x] Manual, bounded microphone capture and playback via ALSA.
- [x] HTTP WAV echo server; token authentication and input validation.
- [x] Offline self-test: valid/malformed/truncated WAV, URL checks, HTTP echo and authentication.
- [x] Optional faster-whisper / Ollama / eSpeak NG adapter (needs integration testing).
- [ ] Hardware tests on Pi 2 and Pi 4; measure latency and idle RAM.
- [ ] GPIO push button, physical microphone mute and status LED.
- [ ] Printable hexagonal enclosure with editable CAD and parts list.
- [ ] Optional local wake-word with clear recording indicator.
- [ ] Better speech voices, adapter interface and multi-room identity.
- [ ] NEST84 integration via an opt-in documented API.

## Privacy and security

The microphone opens only when Enter is pressed; there is no background listening. Temporary WAV files are removed after the request, but this is not secure disk erasure. The software does not intentionally retain recordings or log their contents. OS, proxy and model services can have separate logging policies. Use local models for offline inference. Do not expose the prototype HTTP service directly to the Internet; use an authenticated SSH tunnel, VPN or appropriately secured HTTPS reverse proxy. The bare HTTP transport does not encrypt data or tokens. The single-threaded server intentionally handles one request at a time; it is not production-hardened.

## Contributing

Issues and pull requests with reproducible steps are welcome. Before opening a bug, run `python3 satellite.py selftest`. Include Pi model, OS version, microphone/speaker type, software version, the command and sanitized error output. Please do not share recordings, private URLs, tokens or personal identifiers. Hardware results are particularly helpful. Changes should keep the core echo mode free of model dependencies.

This repository began in December 2026 as a new prototype. We do not yet have evidence of broad adoption or an established contributor community. Releases and hardware validation will be documented as they actually happen.

## Deutsch

NEST84 Voice Satellite ist ein offenes DIY-Projekt für einen günstigen Sprachsatelliten aus einem vorhandenen Raspberry Pi, einem Mikrofon und einem Lautsprecher. Die Aufnahme erfolgt zunächst bewusst per Eingabetaste. Ein eigener Linux-Server übernimmt optional Spracherkennung, lokale KI und Sprachausgabe. Die erste Version bietet einen Echo-Test; echte Hardware- und Modelltests sowie ein druckbares Gehäuse sind die nächsten Schritte.

## License

MIT. Third-party dependencies and models retain their own licenses. See [LICENSE](LICENSE).

## Development tracking

See [ROADMAP.md](ROADMAP.md) for milestones and [GitHub Actions](https://github.com/SaschaSch1984/nest84-voice-satellite/actions) for automated checks. Hardware validation remains separate from offline testing.
