import argparse
import json
import struct
from pathlib import Path

LIMIT = 1_048_576


def inspect_wav(data: bytes) -> list[dict]:
    if len(data) > LIMIT:
        raise ValueError("fixture exceeds one MiB")
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("expected a RIFF/WAVE header")
    if struct.unpack_from("<I", data, 4)[0] + 8 != len(data):
        raise ValueError("RIFF size does not match input")
    chunks = []
    offset = 12
    while offset < len(data):
        if len(chunks) >= 10000:
            raise ValueError("The WAV container contains more than 10,000 chunks.")
        if len(data) - offset < 8:
            raise ValueError("incomplete chunk header")
        tag, size = struct.unpack_from("<4sI", data, offset)
        start = offset + 8
        end = start + size
        next_offset = end + (size & 1)
        if next_offset > len(data):
            raise ValueError("chunk data or its padding is incomplete")
        item = dict(tag=tag.decode("ascii", errors="replace"), header_offset=offset,
                    data_offset=start, size=size, pad_bytes=size & 1)
        if tag == b"fmt ":
            if size < 16:
                raise ValueError("fmt chunk is smaller than its common header")
            codec, channels, hz, rate, alignment, bits = struct.unpack_from("<HHIIHH", data, start)
            item["audio"] = dict(codec=codec, channels=channels, sample_hz=hz,
                                 bytes_per_second=rate, frame_alignment=alignment, bits_per_sample=bits)
        chunks.append(item)
        offset = next_offset
    return chunks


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
    "title": "WAV Chunk Inspector",
    "description": "Inspect a real WAV file: inspect byte offsets, PCM properties, duration and structural warnings.",
    "input_help": "Upload one RIFF/WAVE file (up to 8 MiB). It is not played or uploaded elsewhere.",
    "source": "https://devpost.com/software/hex-ascii-viewer"
}

# Increase the shared inspector's bound for real short recordings.
LIMIT = 8 * 1024 * 1024


def run(payload):
    files = payload.get("files", [])
    if not isinstance(files, list) or len(files) != 1:
        raise ValueError("Upload exactly one RIFF/WAVE file.")
    data = file_bytes(files, 0, LIMIT)
    warnings = []
    if len(data) >= 12 and data[:4] == b"RIFF":
        declared = struct.unpack_from("<I", data, 4)[0] + 8
        if 12 <= declared < len(data):
            warnings.append(f"{len(data) - declared} byte(s) follow the RIFF container.")
            data = data[:declared]
    chunks = inspect_wav(data)
    fmt = [x["audio"] for x in chunks if "audio" in x]
    samples = [x for x in chunks if x["tag"] == "data"]
    if len(fmt) > 1:
        warnings.append("Multiple format chunks; the first describes the audio in this report.")
    if not fmt or not samples:
        warnings.append("Expected both format and data chunks.")
    audio = fmt[0] if fmt else None
    sample_bytes = sum(x["size"] for x in samples)
    duration = None
    sample_frames = None
    if audio and samples:
        if audio["codec"] not in (1, 3):
            warnings.append("Duration is only calculated for conventional PCM and IEEE float.")
        else:
            rate = audio["sample_hz"]
            align = audio["frame_alignment"]
            bits = audio["bits_per_sample"]
            channels = audio["channels"]
            if not rate or not align or not channels or bits % 8 or align != channels * (bits // 8):
                warnings.append("Invalid sample rate, channels, or frame alignment; duration unavailable.")
            else:
                if audio["bytes_per_second"] != align * rate:
                    warnings.append("Header byte rate disagrees with sample rate and frame alignment.")
                if any(x["size"] % align for x in samples):
                    warnings.append("At least one data chunk ends in a partial sample frame.")
                sample_frames = sum(x["size"] // align for x in samples)
                duration = round(sample_frames / rate, 9)
    return dict(audio=audio, sample_bytes=sample_bytes, sample_frames=sample_frames,
                duration_seconds=duration, chunk_count=len(chunks),
                chunks=chunks[:500], chunks_omitted=max(0, len(chunks) - 500), warnings=warnings)
