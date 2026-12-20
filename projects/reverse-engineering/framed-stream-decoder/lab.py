import argparse
import json
from collections.abc import Iterable

MAX_FRAME = 1024
MAX_STREAM = 65536


def encode(payload: bytes) -> bytes:
    if not 1 <= len(payload) <= MAX_FRAME:
        raise ValueError("invalid fixture frame length")
    return len(payload).to_bytes(2, "big") + payload


def decode_chunks(chunks: Iterable[bytes]) -> list[bytes]:
    buffer = bytearray()
    frames = []
    total = 0
    for chunk in chunks:
        total += len(chunk)
        if total > MAX_STREAM:
            raise ValueError("fixture stream exceeds size limit")
        buffer.extend(chunk)
        cursor = 0
        while len(buffer) - cursor >= 2:
            size = int.from_bytes(buffer[cursor:cursor + 2], "big")
            if not 1 <= size <= MAX_FRAME:
                raise ValueError("invalid fixture frame length")
            stop = cursor + 2 + size
            if stop > len(buffer):
                break
            frames.append(bytes(buffer[cursor + 2:stop]))
            cursor = stop
        if cursor:
            del buffer[:cursor]
    if buffer:
        raise ValueError("stream ended with an incomplete frame")
    return frames


import base64
import binascii


def file_bytes(files, index, limit):
    try:
        encoded = files[index]["base64"]
    except (KeyError, IndexError, TypeError):
        raise ValueError("A file upload with base64 content is required.") from None
    if not isinstance(encoded, str) or len(encoded) > 4 * ((limit + 2) // 3):
        raise ValueError("File exceeds the supported size or encoding.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Invalid file encoding.") from None
    if len(data) > limit:
        raise ValueError("File exceeds the supported size.")
    return data


INFO = {
    "title": "Framed Stream Decoder",
    "description": "Inspect compatibility of real file dumps from your own documented two-byte-length protocol.",
    "input_help": "Upload one raw binary stream file (64 KiB max). This is not a PCAP parser. Optional options.chunk_size simulates different file-read boundaries.",
    "source": "https://devpost.com/software/custom-tcp-protocol"
}

def run(payload):
    files = payload.get("files", [])
    if not isinstance(files, list) or len(files) != 1:
        raise ValueError("Upload exactly one raw framed stream.")
    data = file_bytes(files, 0, MAX_STREAM)
    if not data:
        raise ValueError("The framed stream is empty.")
    options = payload.get("options", {})
    if not isinstance(options, dict):
        raise ValueError("options must be an object.")
    chunk_size = options.get("chunk_size", 4096)
    if type(chunk_size) is not int or not 1 <= chunk_size <= MAX_STREAM:
        raise ValueError("chunk_size must be an integer from 1 to 65536.")
    cursor = 0
    out = []
    total = 0
    while cursor < len(data):
        if len(data) - cursor < 2:
            raise ValueError(f"Incomplete two-byte frame header at byte {cursor}.")
        length = int.from_bytes(data[cursor:cursor + 2], "big")
        if not 1 <= length <= MAX_FRAME:
            raise ValueError(f"Invalid frame length {length} at byte {cursor}; expected 1–1024.")
        stop = cursor + 2 + length
        if stop > len(data):
            raise ValueError(f"Truncated frame at byte {cursor}: expected {length} payload bytes.")
        if len(out) < 500:
            out.append(dict(index=total, offset=cursor, payload_offset=cursor + 2,
                            payload_bytes=length, crosses_read_boundary=cursor // chunk_size != (stop - 1) // chunk_size))
        total += 1
        cursor = stop
    return dict(compatible=True, stream_bytes=len(data), frame_count=total,
                omitted_frames=max(0, total - len(out)), frames=out, chunk_size=chunk_size)
