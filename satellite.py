#!/usr/bin/env python3
"""NEST84 Voice Satellite v0.2.0: manual capture, local relay, hardware diagnostics and optional AI."""
import argparse
import array
import math
import platform
import sys
import time
import hmac
import io
import json
import os
import shutil
import subprocess
import threading
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

VERSION = "0.2.0"
MAX_AUDIO = 4_000_000
MAX_SECONDS = 15
TOKEN_ENV = "NEST84_VOICE_TOKEN"
LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def validate_wav(data, recording=False):
    """Reject malformed/oversized PCM WAV input before decoding."""
    if not 44 <= len(data) <= MAX_AUDIO:
        raise ValueError("Invalid WAV size")
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            channels, width, rate, frames = (
                wav.getnchannels(), wav.getsampwidth(),
                wav.getframerate(), wav.getnframes()
            )
            if channels not in (1, 2) or width != 2 or not 8000 <= rate <= 48000:
                raise ValueError("Expected 16-bit PCM WAV")
            if recording and (channels, rate) != (1, 16000):
                raise ValueError("Expected mono, 16 kHz microphone audio")
            limit = MAX_SECONDS if recording else 90
            if not 0 < frames <= rate * limit:
                raise ValueError("Audio duration out of range")
            if len(wav.readframes(frames)) != frames * channels * width:
                raise ValueError("Incomplete WAV data")
    except (wave.Error, EOFError, OverflowError) as exc:
        raise ValueError("Malformed WAV") from exc
    return data


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, data, content_type, token="", limit=MAX_AUDIO):
    headers = {"Content-Type": content_type}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=120) as response:
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise ValueError("Response exceeds size limit")
    return payload


def voice_url(url, allow_insecure=False):
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise ValueError("Use an http(s) URL without embedded credentials")
    if p.path not in ("", "/") or p.query or p.fragment:
        raise ValueError("Supply the server origin, not a path")
    if p.scheme == "http" and p.hostname not in LOOPBACK and not allow_insecure:
        raise ValueError("Use HTTPS, SSH tunneling, or explicitly opt in to trusted LAN HTTP")
    return url.rstrip("/") + "/voice"


def echo_backend(audio):
    return audio


def assistant_backend(args):
    """Initialize local, already-installed STT model only when requested."""
    from faster_whisper import WhisperModel
    if not shutil.which("espeak-ng"):
        raise ValueError("Install espeak-ng on the server")
    if not args.model:
        raise ValueError("--model must name an installed Ollama model")
    model = WhisperModel(args.whisper_model, device="cpu", compute_type="int8",
                         cpu_threads=args.cpu_threads, local_files_only=True)
    ollama = args.ollama_url.rstrip("/") + "/api/chat"

    def respond(audio):
        with tempfile.TemporaryDirectory(prefix="nest84-voice-") as directory:
            source = Path(directory) / "input.wav"
            target = Path(directory) / "output.wav"
            source.write_bytes(audio)
            segments, _ = model.transcribe(str(source), language=args.language,
                                           beam_size=1, vad_filter=True)
            question = " ".join(s.text.strip() for s in segments).strip()
            if question:
                body = {"model": args.model, "stream": False,
                        "messages": [
                            {"role": "system", "content": "Answer briefly in the user's language. You are a voice assistant without tools."},
                            {"role": "user", "content": question[:4000]}],
                        "options": {"num_predict": 128}, "keep_alive": 0}
                payload = request(ollama, json.dumps(body).encode(), "application/json",
                                  limit=256_000)
                answer = json.loads(payload)["message"]["content"].strip()
            else:
                answer = "Keine Sprache erkannt." if args.language == "de" else "No speech detected."
            answer = (answer or "No response.")[:1000]
            subprocess.run(["espeak-ng", "-v", args.language, "-w", str(target), "--stdin"],
                           input=answer.encode(), check=True, timeout=30,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return validate_wav(target.read_bytes())
    return respond


def make_handler(backend, token):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, fmt, *args):
            pass  # Do not log request content, tokens or client addresses.

        def reply(self, status, content, content_type="text/plain"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if self.path == "/health":
                self.reply(200, b'{"status":"ok"}', "application/json")
            else:
                self.reply(404, b"Not found")

        def do_POST(self):
            if self.path != "/voice":
                self.reply(404, b"Not found")
                return
            supplied = self.headers.get("Authorization", "").encode()
            if token and not hmac.compare_digest(supplied, ("Bearer " + token).encode()):
                self.reply(401, b"Unauthorized")
                return
            if self.headers.get_content_type() != "audio/wav":
                self.reply(415, b"Expected audio/wav")
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 44 <= size <= MAX_AUDIO:
                    self.reply(413, b"Invalid audio length")
                    return
                audio = self.rfile.read(size)
                if len(audio) != size:
                    raise ValueError("Incomplete body")
                validate_wav(audio, recording=True)
            except (ValueError, OSError):
                self.reply(400, b"Invalid audio")
                return
            try:
                response = validate_wav(backend(audio))
            except Exception:
                self.reply(502, b"Voice backend failed; check server configuration")
                return
            self.reply(200, response, "audio/wav")
    return Handler


def serve(args):
    token = os.environ.get(TOKEN_ENV, "")
    if args.bind not in LOOPBACK and not token:
        raise ValueError(f"{TOKEN_ENV} is mandatory for non-loopback binding")
    if args.bind not in LOOPBACK:
        print("Warning: HTTP is unencrypted; use a VPN or HTTPS reverse proxy.")
    backend = echo_backend if args.mode == "echo" else assistant_backend(args)
    with HTTPServer((args.bind, args.port), make_handler(backend, token)) as server:
        print(f"NEST84 {VERSION} | {args.mode} | {args.bind}:{args.port}", flush=True)
        server.serve_forever()


def validate_duration(seconds):
    if not 1 <= seconds <= MAX_SECONDS:
        raise ValueError(f"Recording duration must be 1-{MAX_SECONDS} seconds")


def record_wav(target, capture, seconds):
    """Only callers that have obtained explicit user confirmation may invoke this."""
    validate_duration(seconds)
    subprocess.run(["arecord", "-q", "-D", capture, "-t", "wav",
                    "-f", "S16_LE", "-c", "1", "-r", "16000",
                    "-d", str(seconds), str(target)],
                   check=True, timeout=seconds + 10)
    with target.open("rb") as source:
        return validate_wav(source.read(MAX_AUDIO + 1), recording=True)


def validate_volume(percent):
    if not 1 <= percent <= 100:
        raise ValueError("Playback volume must be 1-100 percent")


def attenuate_wav(data, percent):
    """Apply software attenuation, including to I2S amps without mixer controls."""
    validate_volume(percent)
    validate_wav(data)
    if percent == 100:
        return data
    with wave.open(io.BytesIO(data), "rb") as wav:
        params = wav.getparams()
        samples = array.array("h")
        samples.frombytes(wav.readframes(wav.getnframes()))
    if sys.byteorder != "little":
        samples.byteswap()
    for i, sample in enumerate(samples):
        samples[i] = round(sample * percent / 100)
    if sys.byteorder != "little":
        samples.byteswap()
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams(params)
        wav.writeframes(samples.tobytes())
    return validate_wav(output.getvalue())


def play_wav(target, data, playback, volume_percent):
    target.write_bytes(attenuate_wav(data, volume_percent))
    subprocess.run(["aplay", "-q", "-D", playback, str(target)],
                   check=True, timeout=100)


def client_destination(args):
    url = voice_url(args.url, args.allow_insecure_lan)
    token = os.environ.get(TOKEN_ENV, "")
    if urllib.parse.urlsplit(args.url).hostname not in LOOPBACK and not token:
        raise ValueError(f"Set {TOKEN_ENV} for a remote server")
    return url, token


def client(args):
    url, token = client_destination(args)
    validate_duration(args.seconds)
    validate_volume(args.volume_percent)
    while True:
        action = input("Enter = record, q = quit: ").strip().lower()
        if action == "q":
            return
        if action:
            print("Press Enter to confirm a recording, or q to quit.")
            continue
        with tempfile.TemporaryDirectory(prefix="nest84-mic-") as directory:
            source = Path(directory) / "input.wav"
            target = Path(directory) / "reply.wav"
            print(f"Recording for {args.seconds}s...", flush=True)
            audio = record_wav(source, args.capture, args.seconds)
            print("Processing...", flush=True)
            before = time.monotonic()
            reply = request(url, audio, "audio/wav", token)
            print(f"Playing response (server round trip: {time.monotonic() - before:.2f}s)...", flush=True)
            play_wav(target, reply, args.playback, args.volume_percent)
        if args.once:
            return


def audio_metrics(data):
    """Read aggregate PCM metrics, not speech, and keep no sample in the report."""
    validate_wav(data, recording=True)
    with wave.open(io.BytesIO(data), "rb") as wav:
        rate, frames = wav.getframerate(), wav.getnframes()
        samples = array.array("h")
        samples.frombytes(wav.readframes(frames))
    if sys.byteorder != "little":
        samples.byteswap()
    peak = max(abs(n) for n in samples)
    rms = math.sqrt(sum(n * n for n in samples) / len(samples))
    def dbfs(level):
        return round(20 * math.log10(level / 32768), 1) if level else None
    clipped = sum(1 for n in samples if abs(n) >= 32767)
    return {
        "sample_rate_hz": rate,
        "duration_seconds": round(frames / rate, 3),
        "peak_dbfs": dbfs(peak),
        "rms_dbfs": dbfs(rms),
        "clipped_fraction": round(clipped / len(samples), 6),
        "silent": peak == 0,
    }


def hardware_report(metrics, capture_ms, echo_ms, playback_ms, heard, volume_percent):
    return {
        "version": VERSION,
        "metrics": metrics,
        "capture_ms": capture_ms,
        "echo_round_trip_ms": echo_ms,
        "playback_ms": playback_ms,
        "playback_volume_percent": volume_percent,
        "audible_by_operator": heard,
        "mode": "local-loopback" if echo_ms is None else "remote-echo",
        "platform": platform.system(),
        "machine": platform.machine(),
    }


def hardware_test(args):
    """Single deliberate test; use local loopback by default, not a network."""
    validate_duration(args.seconds)
    validate_volume(args.volume_percent)
    if not shutil.which("arecord") or not shutil.which("aplay"):
        raise ValueError("Install alsa-utils before running a hardware test")
    destination = client_destination(args) if args.url else None
    if args.report and Path(args.report).exists():
        raise ValueError("Choose a new report filename (existing reports are never overwritten)")
    print("Set speaker volume LOW first. Speak a short, non-personal test phrase.")
    print("Recording is temporary; the JSON report contains metrics only.")
    if destination:
        print("REMOTE ECHO: this recording will be sent to your configured server.")
        print("Use an echo server you control, preferably through an SSH tunnel.")
    else:
        print("LOCAL LOOPBACK: no audio will be sent over the network.")
    if input("Type TEST to confirm one microphone recording, anything else cancels: ").strip() != "TEST":
        print("Cancelled. Microphone was not opened.")
        return 0
    with tempfile.TemporaryDirectory(prefix="nest84-hardware-") as directory:
        source, target = Path(directory) / "input.wav", Path(directory) / "reply.wav"
        print(f"Recording for {args.seconds}s...", flush=True)
        started = time.monotonic()
        audio = record_wav(source, args.capture, args.seconds)
        capture_ms = round((time.monotonic() - started) * 1000)
        metrics = audio_metrics(audio)
        reply, echo_ms = audio, None
        if destination:
            print("Checking echo round trip...", flush=True)
            started = time.monotonic()
            reply = validate_wav(request(destination[0], audio, "audio/wav", destination[1]))
            echo_ms = round((time.monotonic() - started) * 1000)
            if reply != audio:
                raise ValueError("Server response differs from the recording; use echo mode")
        print("Playing test recording...", flush=True)
        started = time.monotonic()
        play_wav(target, reply, args.playback, args.volume_percent)
        playback_ms = round((time.monotonic() - started) * 1000)
    answer = input("Was the recording clearly audible? [y/n/unknown]: ").strip().lower()
    heard = True if answer in {"y", "yes", "j", "ja"} else False if answer in {"n", "no", "nein"} else None
    report = hardware_report(metrics, capture_ms, echo_ms, playback_ms, heard, args.volume_percent)
    print(json.dumps(report, indent=2))
    if metrics["silent"]:
        print("Warning: digital silence. Check microphone selection and gain.")
    elif metrics["rms_dbfs"] is not None and metrics["rms_dbfs"] < -45:
        print("Hint: quiet signal. Check capture volume and speak closer.")
    if metrics["clipped_fraction"] > 0.001:
        print("Warning: clipping. Lower capture gain or increase distance.")
    if args.report:
        with Path(args.report).open("x", encoding="utf-8") as file:
            json.dump(report, file, indent=2)
            file.write("\n")
        print(f"Report written to {args.report}; review before sharing it.")
    return 0 if heard is True and not metrics["silent"] else 1


def doctor():
    print(f"NEST84 Voice Satellite {VERSION} | Python {platform.python_version()} | {platform.machine()}")
    model = Path("/proc/device-tree/model")
    if model.is_file():
        try:
            print("Board:", model.read_bytes().rstrip(b"\x00").decode("utf-8", errors="replace"))
        except OSError:
            pass
    for tool in ("arecord", "aplay", "espeak-ng", "ollama"):
        print(f"{tool}: {shutil.which(tool) or 'not installed'}")
    for tool, title in (("arecord", "Capture"), ("aplay", "Playback")):
        print(f"\n{title} devices:", flush=True)
        if shutil.which(tool):
            result = subprocess.run([tool, "-l"], timeout=10)
            if result.returncode:
                print(f"{tool} did not list a hardware device")
        else:
            print("Install alsa-utils (Debian/Raspberry Pi OS).")
    print("Doctor does not open the microphone or contact a server.")


def selftest():
    """No microphone, models or internet required."""
    sample = io.BytesIO()
    with wave.open(sample, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        w.writeframes(b"\x00\x00" * 1600)
    audio = sample.getvalue()

    class Checks(unittest.TestCase):
        def test_valid(self):
            self.assertEqual(validate_wav(audio, True), audio)

        def test_invalid(self):
            with self.assertRaises(ValueError):
                validate_wav(b"wrong audio")

        def test_incomplete(self):
            with self.assertRaises(ValueError):
                validate_wav(audio[:-40])

        def test_url(self):
            self.assertEqual(voice_url("http://127.0.0.1:8080"), "http://127.0.0.1:8080/voice")
            with self.assertRaises(ValueError):
                voice_url("http://example.test")
            with self.assertRaises(ValueError):
                voice_url("https://user:pass@example.test")

        def test_http_echo_and_auth(self):
            server = HTTPServer(("127.0.0.1", 0), make_handler(echo_backend, "test-token"))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{server.server_port}/voice"
            try:
                self.assertEqual(request(url, audio, "audio/wav", "test-token"), audio)
                for data, mime, token, status in [
                    (audio, "audio/wav", "", 401),
                    (audio, "text/plain", "test-token", 415),
                    (b"x" * 100, "audio/wav", "test-token", 400),
                ]:
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        request(url, data, mime, token)
                    self.assertEqual(error.exception.code, status)
                    error.exception.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    return 0 if result.wasSuccessful() else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    commands.add_parser("selftest")
    hardware = commands.add_parser("hardware-test", help="explicit local or echo-server microphone/speaker test")
    hardware.add_argument("--capture", default="default")
    hardware.add_argument("--playback", default="default")
    hardware.add_argument("--seconds", type=int, default=5)
    hardware.add_argument("--volume-percent", type=int, default=25)
    hardware.add_argument("--url", help="optional echo server origin (local loopback is the default)")
    hardware.add_argument("--allow-insecure-lan", action="store_true")
    hardware.add_argument("--report", help="optional new JSON report filename (no audio)")
    server = commands.add_parser("server")
    server.add_argument("--bind", default="127.0.0.1")
    server.add_argument("--port", type=int, default=8080)
    server.add_argument("--mode", choices=("echo", "assistant"), default="echo")
    server.add_argument("--whisper-model", default="base")
    server.add_argument("--model")
    server.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    server.add_argument("--language", choices=("de", "en"), default="de")
    server.add_argument("--cpu-threads", type=int, default=2)
    mic = commands.add_parser("client")
    mic.add_argument("--url", default="http://127.0.0.1:8080")
    mic.add_argument("--seconds", type=int, default=5)
    mic.add_argument("--volume-percent", type=int, default=50)
    mic.add_argument("--capture", default="default")
    mic.add_argument("--playback", default="default")
    mic.add_argument("--once", action="store_true")
    mic.add_argument("--allow-insecure-lan", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "doctor":
            doctor()
        elif args.command == "hardware-test":
            return hardware_test(args)
        elif args.command == "selftest":
            return selftest()
        elif args.command == "server":
            serve(args)
        elif args.command == "client":
            client(args)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
    except (ValueError, OSError, ImportError, subprocess.SubprocessError) as error:
        print(f"Error: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
