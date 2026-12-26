# Voice Satellite roadmap
## Prototype baseline
- [x] Manual bounded ALSA capture/playback, local HTTP echo and optional token.
- [x] Offline validation and echo self-test.
- [x] Optional local speech/LLM synthesis adapter (live integration not verified).

## v0.2 hardware-test software
- [x] Explicit single local or remote echo hardware-test workflow.
- [x] Aggregate levels/clipping, playback attenuation, round-trip metrics and manual audibility report.
- [x] USB and soldered I²S-output hardware designs, BOM, wiring and physical test checklist.
- [x] Software regression tests (mocked recording/playback; no physical device).

## Next hardware milestone
- [ ] Record real Pi 4 / Pi 2 / Zero 2 W microphone and speaker compatibility, I²S setup, power, temperature and latency.
- [ ] Verify echo and authenticated SSH-tunnel mode across two devices.
- [ ] Test the offline Whisper/Ollama/eSpeak integration on a local server.

## Later
- [ ] Design and print a ventilated enclosure with physical push-to-talk.
- [ ] Document service setup, microphone indicator and explicit opt-in controls.
- [ ] Consider local wake-word detection only as a separate privacy-reviewed enhancement.

No automatic recording or cloud dependency by default. Share only anonymized device information and test results.
