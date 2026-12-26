# Changelog

## 0.2.0 – hardware-test software preview

- New manual `hardware-test` local loopback / explicit echo-server diagnostic.
- Metrics-only JSON: audio duration, RMS/peak dBFS, clipping, capture/playback timing, optional echo round-trip and operator audibility.
- Software attenuation (25% default for hardware tests, 50% client; no hardcoded mixer/card index).
- `doctor` lists actual ALSA capture and playback devices without opening the microphone.
- Hardware guide: USB and soldered MAX98357A I²S output, BOM, size targets and acceptance steps.
- Regression tests for synthetic audio, explicit microphone consent, local no-network workflow, report safety and invalid echo reply.
- Not a physical hardware release; no live AI integration test, tested enclosure or always-on microphone.
