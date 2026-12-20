import argparse
import json
import struct
from pathlib import Path

LIMIT = 65536
HEADER = struct.Struct("<4sBH")
V1 = struct.Struct("<HB")
V2 = struct.Struct("<HBI")


def read_bundle(data: bytes) -> dict:
    if len(data) > LIMIT or len(data) < HEADER.size:
        raise ValueError("invalid fixture size")
    magic, version, count = HEADER.unpack_from(data)
    if magic != b"FXPK":
        raise ValueError("not a sample bundle")
    if version not in (1, 2):
        raise ValueError("unsupported sample bundle version")
    record = V1 if version == 1 else V2
    if len(data) != HEADER.size + count * record.size:
        raise ValueError("declared record count does not match the input")
    records = []
    seen = set()
    for offset in range(HEADER.size, len(data), record.size):
        ident, status, *rest = record.unpack_from(data, offset)
        if ident in seen or status not in (0, 1, 2):
            raise ValueError("duplicate record ID or invalid status")
        seen.add(ident)
        entry = dict(id=ident, state=("queued", "running", "done")[status], offset=offset)
        if version == 2:
            entry["sample_ms"] = rest[0]
        records.append(entry)
    return dict(format="FXPK", version=version, records=records)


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
    "title": "Versioned Fixture Reader",
    "description": "Inspect, migrate, and compare real files implementing the documented FXPK v1 and v2 layouts.",
    "input_help": "Upload an FXPK file. Optional second file compares records by ID. Use options.target_version and options.fill_sample_ms for a migration.",
    "source": "https://devpost.com/software/arkive-4vji36"
}

def run(payload):
    files, options = payload.get("files", []), payload.get("options", {})
    if not isinstance(files, list) or not 1 <= len(files) <= 2 or not isinstance(options, dict):
        raise ValueError("Upload one FXPK file, or two to compare.")
    primary = read_bundle(file_bytes(files, 0, LIMIT))
    records = primary["records"]
    out = dict(format="FXPK", version=primary["version"], record_count=len(records),
               records=records[:500], omitted_records=max(0, len(records) - 500))
    if len(files) == 2:
        secondary = read_bundle(file_bytes(files, 1, LIMIT))
        a = {x["id"]: x for x in records}
        b = {x["id"]: x for x in secondary["records"]}
        differences = []
        for ident in sorted(a.keys() | b.keys()):
            if ident not in a:
                differences.append(dict(id=ident, kind="added"))
            elif ident not in b:
                differences.append(dict(id=ident, kind="removed"))
            else:
                changed = [k for k in ("state", "sample_ms") if a[ident].get(k) != b[ident].get(k)]
                if changed:
                    differences.append(dict(id=ident, kind="changed", fields=changed))
        out.update(comparison_version=secondary["version"], difference_count=len(differences),
                   differences=differences[:500], omitted_differences=max(0, len(differences) - 500))
    target = options.get("target_version")
    if target is not None:
        if type(target) is not int or target not in (1, 2):
            raise ValueError("target_version must be 1 or 2.")
        fill = options.get("fill_sample_ms")
        if target == 2 and primary["version"] == 1 and (
            type(fill) is not int or not 0 <= fill <= 0xFFFFFFFF
        ):
            raise ValueError("Migrating v1 to v2 requires explicit fill_sample_ms (uint32).")
        layout = V1 if target == 1 else V2
        if HEADER.size + layout.size * len(records) > LIMIT:
            raise ValueError("Migrated file would exceed the supported size.")
        status = {"queued": 0, "running": 1, "done": 2}
        output = bytearray(HEADER.pack(b"FXPK", target, len(records)))
        for row in records:
            fields = (row["id"], status[row["state"]])
            output.extend(layout.pack(*fields) if target == 1
                          else layout.pack(*fields, row.get("sample_ms", fill)))
        out["migration"] = dict(target_version=target, record_count=len(records),
                                base64=base64.b64encode(output).decode("ascii"),
                                dropped_sample_ms=(len(records) if target == 1 and primary["version"] == 2 else 0))
    return out
