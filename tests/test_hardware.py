"""Hardware-independent regression tests. No real microphone, speaker or AI."""
import argparse
import io
import json
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import satellite as sat


def pcm(samples):
    output = io.BytesIO()
    with wave.open(output, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        w.writeframes(struct.pack("<" + "h" * len(samples), *samples))
    return output.getvalue()


class AudioMetricsTest(unittest.TestCase):
    def test_silence(self):
        result = sat.audio_metrics(pcm([0] * 1600))
        self.assertTrue(result["silent"])
        self.assertIsNone(result["rms_dbfs"])
        self.assertEqual(result["duration_seconds"], 0.1)

    def test_clipping(self):
        result = sat.audio_metrics(pcm([32767, -32768, 0, 0]))
        self.assertEqual(result["peak_dbfs"], 0.0)
        self.assertEqual(result["clipped_fraction"], 0.5)

    def test_attenuation(self):
        data = pcm([1000, -1000, 0])
        with wave.open(io.BytesIO(sat.attenuate_wav(data, 25)), "rb") as w:
            self.assertEqual(w.getframerate(), 16000)
            self.assertEqual(struct.unpack("<hhh", w.readframes(3)), (250, -250, 0))
        self.assertEqual(sat.attenuate_wav(data, 100), data)
        for volume in (0, 101, -5):
            with self.assertRaises(ValueError):
                sat.attenuate_wav(data, volume)


class HardwareTest(unittest.TestCase):
    def opts(self, **kw):
        base = dict(seconds=1, capture="default", playback="default",
                    volume_percent=25, url=None, allow_insecure_lan=False, report=None)
        return argparse.Namespace(**(base | kw))

    @patch("satellite.shutil.which", return_value="/usr/bin/mock")
    @patch("satellite.record_wav")
    @patch("satellite.play_wav")
    @patch("builtins.input", return_value="no")
    def test_cancel_never_opens_audio(self, ask, play, record, which):
        self.assertEqual(sat.hardware_test(self.opts()), 0)
        record.assert_not_called()
        play.assert_not_called()

    @patch("satellite.shutil.which", return_value="/usr/bin/mock")
    @patch("satellite.request")
    @patch("satellite.play_wav")
    @patch("satellite.record_wav", return_value=pcm([1000] * 1600))
    @patch("builtins.input", side_effect=["TEST", "yes"])
    def test_local_report_no_network(self, ask, record, play, request, which):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.json"
            self.assertEqual(sat.hardware_test(self.opts(report=str(report))), 0)
            data = json.loads(report.read_text())
            self.assertTrue(data["audible_by_operator"])
            self.assertEqual(data["mode"], "local-loopback")
            self.assertIsNone(data["echo_round_trip_ms"])
            self.assertEqual(data["playback_volume_percent"], 25)
            self.assertNotIn("url", data)
            self.assertNotIn("token", data)
            self.assertNotIn("audio", data)
            request.assert_not_called()
            self.assertEqual(play.call_args.args[-1], 25)
            self.assertFalse(record.call_args.args[0].parent.exists())

    @patch("satellite.shutil.which", return_value="/usr/bin/mock")
    @patch("satellite.request", return_value=pcm([2000] * 1600))
    @patch("satellite.play_wav")
    @patch("satellite.record_wav", return_value=pcm([1000] * 1600))
    @patch("builtins.input", return_value="TEST")
    def test_wrong_remote_response_not_played(self, ask, record, play, request, which):
        with self.assertRaisesRegex(ValueError, "echo mode"):
            sat.hardware_test(self.opts(url="http://127.0.0.1:8080"))
        play.assert_not_called()

    @patch("satellite.shutil.which", return_value="/usr/bin/mock")
    @patch("satellite.record_wav")
    def test_report_not_overwritten(self, record, which):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.json"
            report.write_text("existing")
            with self.assertRaisesRegex(ValueError, "never overwritten"):
                sat.hardware_test(self.opts(report=str(report)))
            self.assertEqual(report.read_text(), "existing")
            record.assert_not_called()


if __name__ == "__main__":
    unittest.main()
