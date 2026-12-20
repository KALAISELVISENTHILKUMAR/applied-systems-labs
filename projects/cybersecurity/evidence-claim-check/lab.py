import base64
import binascii
import csv
import io
import json
import math

MAX_INPUT = 4 * 1024 * 1024

def input_text(payload, *, limit=MAX_INPUT):
    text, files = payload["text"], payload["files"]
    if not isinstance(text, str) or not isinstance(files, list):
        raise ValueError("Provide text or one UTF-8 file.")
    if text.strip() and files or len(files) > 1:
        raise ValueError("Provide either pasted text or one file, not both.")
    if files:
        entry = files[0]
        try:
            encoded = entry["base64"]
            if not isinstance(encoded, str) or len(encoded) > 4 * ((limit + 2) // 3):
                raise ValueError("Input file is too large or invalid.")
            raw = base64.b64decode(encoded, validate=True)
            if len(raw) > limit:
                raise ValueError("Input file is too large.")
            text = raw.decode("utf-8-sig")
        except (KeyError, TypeError, binascii.Error, UnicodeDecodeError):
            raise ValueError("Use a valid UTF-8 file.") from None
    if not text.strip():
        raise ValueError("Input is empty.")
    if len(text.encode("utf-8")) > limit:
        raise ValueError("Input is too large (4 MiB maximum).")
    return text.lstrip("\ufeff")


def parse_json(text, label="input"):
    def strict_object(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError("duplicate object key")
            obj[key] = value
        return obj
    def reject_constant(value):
        raise ValueError("non-finite number")
    def finite_float(value):
        out = float(value)
        if not math.isfinite(out):
            raise ValueError("non-finite number")
        return out
    try:
        return json.loads(text, object_pairs_hook=strict_object, parse_constant=reject_constant, parse_float=finite_float)
    except (ValueError, RecursionError):
        raise ValueError(f"Invalid JSON in {label}; use unique keys and finite numbers.") from None


def record_list(data, label, *, max_rows=10000):
    if not isinstance(data, list) or len(data) > max_rows or any(not isinstance(row, dict) for row in data):
        raise ValueError(f"Provide up to {max_rows} objects for {label}.")
    return data


def require_options(payload):
    options = payload["options"]
    if not isinstance(options, dict):
        raise ValueError("Options must be a JSON object.")
    return options


def json_lines(text):
    rows = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if line.strip():
            rows.append(parse_json(line, f"line {line_no}"))
            if len(rows) > 10000:
                raise ValueError("Use at most 10,000 input records.")
    return record_list(rows, "JSONL")


def parse_csv(text):
    try:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        headers = next(reader, [])
        if not headers or any(not key.strip() for key in headers) or len(set(headers)) != len(headers):
            raise ValueError("CSV needs unique nonempty column names.")
        rows = []
        for line in reader:
            if not line:
                continue
            if len(line) != len(headers):
                raise ValueError(f"CSV row near line {reader.line_num} does not match the header width.")
            rows.append(dict(zip(headers, line)))
            if len(rows) > 10000:
                raise ValueError("Use at most 10,000 CSV rows.")
        return headers, rows
    except csv.Error:
        raise ValueError("Invalid CSV; check field quotes, delimiters, and maximum cell size.") from None

import re

INFO = {
    "title": "Evidence Claim Validator",
    "description": "Join structured claims to source records and check typed assertions without exposing source field values.",
    "input_help": "Input JSON containing records and claims. Or set options.format to csv, provide records as CSV, and put claims in options.claims. options.key_field defaults to id. Each claim needs claim_id, row_id, path (JSON Pointer), and equals (or op exists). Optional options.csv_types maps CSV field names to integer, number, boolean or null.",
    "source": "https://devpost.com/software/proofsift",
}

MISSING = object()
BAD_ESCAPE = re.compile(r"~(?![01])")
INDEX = re.compile(r"0|[1-9][0-9]*")


def pointer(path):
    if not isinstance(path, str) or not path.startswith("/") or len(path) > 1000:
        raise ValueError("Claim path must be a JSON Pointer beginning with / (max 1,000 characters).")
    if BAD_ESCAPE.search(path):
        raise ValueError("Claim paths use ~0 for ~ and ~1 for /.")
    return [part.replace("~1", "/").replace("~0", "~") for part in path[1:].split("/")]


def locate(value, parts):
    for part in parts:
        if isinstance(value, dict):
            value = value.get(part, MISSING)
        elif isinstance(value, list) and len(part) <= 10 and INDEX.fullmatch(part) and int(part) < len(value):
            value = value[int(part)]
        else:
            return MISSING
    return value


def typed_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(typed_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(typed_equal(a[k], b[k]) for k in a)
    return a == b


def cast_csv(rows, columns, casts, key_field):
    allowed = {"integer": int, "number": float, "boolean": bool, "null": type(None)}
    if not isinstance(casts, dict) or any(
        k == key_field or k not in columns or not isinstance(v, str) or v not in allowed
        for k, v in casts.items()
    ):
        raise ValueError("csv_types must map existing non-key columns to integer, number, boolean or null.")
    for idx, row in enumerate(rows, 2):
        for key, mode in casts.items():
            value = row[key]
            if mode == "boolean" and value in ("true", "false"):
                row[key] = value == "true"
            elif mode == "null" and value in ("", "null"):
                row[key] = None
            elif mode in ("integer", "number"):
                try:
                    if not value.strip():
                        raise ValueError
                    parsed = allowed[mode](value)
                    if mode == "number" and not math.isfinite(parsed):
                        raise ValueError
                    row[key] = parsed
                except ValueError:
                    raise ValueError(f"CSV data row {idx - 1} has an incompatible typed value.") from None
            else:
                raise ValueError(f"CSV data row {idx - 1} has an incompatible typed value.")


def valid_id(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 200


def run(payload):
    options = require_options(payload)
    raw = input_text(payload)
    mode, key_field = options.get("format", "json"), options.get("key_field", "id")
    if not valid_id(key_field):
        raise ValueError("key_field must be a nonempty source field name.")
    if mode == "csv":
        columns, records = parse_csv(raw)
        if key_field not in columns:
            raise ValueError("CSV key field is missing from the header.")
        cast_csv(records, columns, options.get("csv_types", {}), key_field)
        claims = record_list(options.get("claims"), "options.claims")
    elif mode == "json":
        data = parse_json(raw)
        if not isinstance(data, dict):
            raise ValueError("JSON input must contain records and claims arrays.")
        records = record_list(data.get("records"), "records")
        claims = record_list(data.get("claims"), "claims")
    else:
        raise ValueError("format must be json or csv.")
    lookup = {}
    for idx, row in enumerate(records, 1):
        key = row.get(key_field)
        if not valid_id(key):
            raise ValueError(f"Evidence record {idx} needs a nonempty string key.")
        if key in lookup:
            raise ValueError(f"Duplicate source key at evidence record {idx}.")
        lookup[key] = idx, row
    summary = {status: 0 for status in ("supported", "contradicted", "missing_row", "missing_path")}
    seen, results = set(), []
    for idx, claim in enumerate(claims, 1):
        cid, key, path = claim.get("claim_id"), claim.get("row_id"), claim.get("path")
        op = claim.get("op", "equals")
        if not valid_id(cid) or not valid_id(key) or cid in seen:
            raise ValueError(f"Claim {idx} must have a unique claim_id and a nonempty row_id.")
        if op not in ("equals", "exists") or (op == "equals" and "equals" not in claim):
            raise ValueError(f"Claim {idx} must use op equals with a value, or op exists.")
        seen.add(cid)
        parts = pointer(path)
        source_index, source = lookup.get(key, (None, None))
        observed = locate(source, parts)
        if source_index is None:
            status = "missing_row"
        elif observed is MISSING:
            status = "missing_path"
        elif op == "exists":
            status = "supported"
        else:
            status = "supported" if typed_equal(observed, claim["equals"]) else "contradicted"
        summary[status] += 1
        results.append({"claim_id": cid, "row_id": key, "source_record": source_index,
                        "path": path, "op": op, "status": status,
                        "observed_type": None if observed is MISSING else type(observed).__name__})
    return {"source_record_count": len(records), "summary": summary, "claims": results}
