import base64
import unittest
from lab import run


def upload(name, data):
    return {"name": name, "base64": base64.b64encode(data).decode("ascii")}

from lab import encode


class FramingLabTests(unittest.TestCase):
    def test_real_capture_dump(self):
        blob = encode(b"hello") + encode(bytes(range(10)))
        result = run({"files": [upload("recording.bin", blob)], "options": {"chunk_size": 6}})
        self.assertEqual(result["frame_count"], 2)
        self.assertEqual(result["frames"][1]["offset"], 7)
        self.assertTrue(result["frames"][0]["crosses_read_boundary"])

    def test_truncation_has_offset(self):
        with self.assertRaisesRegex(ValueError, "byte 3"):
            run({"files": [upload("recording.bin", b"\0\x01x\0")]})

    def test_wrong_length_has_offset(self):
        with self.assertRaisesRegex(ValueError, "1025"):
            run({"files": [upload("recording.bin", b"\x04\x01")]})
