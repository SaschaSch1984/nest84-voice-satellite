# Voice Satellite roadmap
## Prototype baseline
- [x] Manual bounded ALSA capture/playback, local HTTP echo and optional token.
- [x] Offline validation and echo self-test.
- [x] Optional local speech/LLM synthesis adapter (live integration not verified).

## Next hardware milestone
- [ ] Record real Pi 2/Pi 4 microphone and speaker compatibility, power and latency.
- [ ] Verify echo and authenticated SSH-tunnel mode across two devices.
- [ ] Test the offline Whisper/Ollama/eSpeak integration on a local server.

## Later
- [ ] Design and print a ventilated enclosure with physical push-to-talk.
- [ ] Document service setup, microphone indicator and explicit opt-in controls.
- [ ] Consider local wake-word detection only as a separate privacy-reviewed enhancement.

No automatic recording or cloud dependency by default. Share only anonymized device information and test results.
