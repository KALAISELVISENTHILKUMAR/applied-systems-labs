import base64
import unittest
from lab import run


def upload(name, data):
    return {"name": name, "base64": base64.b64encode(data).decode("ascii")}

import io
import wave


class WavLabTests(unittest.TestCase):
    def test_real_pcm_wav_writer(self):
        with io.BytesIO() as buf:
            with wave.open(buf, "wb") as wav:
                wav.setparams((2, 2, 8000, 0, "NONE", "not compressed"))
                wav.writeframes(b"\0" * 3200)
            data = buf.getvalue()
        result = run({"files": [upload("music.wav", data + b"tail")]})
        self.assertEqual(result["audio"]["channels"], 2)
        self.assertEqual(result["sample_frames"], 800)
        self.assertEqual(result["duration_seconds"], 0.1)
        self.assertEqual(len(result["warnings"]), 1)

    def test_reject_invalid_content(self):
        with self.assertRaises(ValueError):
            run({"files": [upload("bad.wav", b"invalid")]})
        with self.assertRaises(ValueError):
            run({"files": [{"name": "bad", "base64": "@="}]})
