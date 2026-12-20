import base64
import binascii
import json

MAX_INPUT = 4_000_000

def input_text(payload):
    if not isinstance(payload, dict):
        raise ValueError("Provide a text input or one uploaded file.")
    raw, files = payload.get("text", ""), payload.get("files", [])
    if not isinstance(raw, str) or not isinstance(files, list) or len(files) > 1:
        raise ValueError("Provide UTF-8 text or one uploaded file.")
    if files:
        if raw.strip():
            raise ValueError("Provide either pasted text or one file, not both.")
        item = files[0]
        if not isinstance(item, dict) or not isinstance(item.get("base64"), str):
            raise ValueError("Expected a base64-encoded file.")
        data = item["base64"]
        if len(data) > ((MAX_INPUT + 2) // 3) * 4:
            raise ValueError("Input exceeds the 4 MB limit.")
        try:
            raw = base64.b64decode(data, validate=True).decode("utf-8-sig")
        except (UnicodeError, ValueError, binascii.Error) as exc:
            raise ValueError("File must contain valid UTF-8 text.") from exc
    try:
        if len(raw) > MAX_INPUT or len(raw.encode("utf-8")) > MAX_INPUT:
            raise ValueError("Input exceeds the 4 MB limit.")
    except UnicodeError as exc:
        raise ValueError("Input must contain valid UTF-8 text.") from exc
    if not raw.strip():
        raise ValueError("Provide input data before running the tool.")
    return raw.lstrip("\ufeff")

def read_json(text):
    try:
        return json.loads(text)
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ValueError("Invalid JSON input.") from exc

from collections import defaultdict
import math

INFO = {
    "title": "HAR Request Latency",
    "description": "Review browser timing percentiles without returning identifiers or captured request content.",
    "input_help": "Upload an exported HAR JSON file from your own workflow. Only timing fields are analyzed.",
    "source": "https://devpost.com/software/wireshrimp",
}

PHASES = ("blocked", "dns", "connect", "send", "wait", "receive", "ssl")

def metric(value, allow_missing):
    if type(value) not in (int, float) or not -1 <= value <= 86400000 or not math.isfinite(value):
        raise ValueError("Timing values must be finite milliseconds in the valid range.")
    if value < 0:
        if allow_missing and value == -1:
            return None
        raise ValueError("Use -1 only for unavailable HAR phase timings.")
    return value

def percentile(values, fraction):
    return sorted(values)[math.ceil(len(values) * fraction) - 1]

def summarize(values):
    if not values:
        return {"samples": 0, "p50_ms": None, "p95_ms": None}
    return {"samples": len(values), "p50_ms": percentile(values, .50),
            "p95_ms": percentile(values, .95)}

def run(payload):
    doc = read_json(input_text(payload))
    log = doc.get("log") if isinstance(doc, dict) else None
    rows = log.get("entries") if isinstance(log, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= 20_000:
        raise ValueError("Provide a HAR with 1 to 20,000 log.entries.")
    totals, phases, candidates = [], defaultdict(list), []
    for index, entry in enumerate(rows, 1):
        if not isinstance(entry, dict) or not isinstance(entry.get("timings"), dict):
            raise ValueError(f"Entry {index}: missing HAR timings object.")
        try:
            duration = metric(entry.get("time"), False)
            known = {}
            for name in PHASES:
                ms = metric(entry["timings"].get(name, -1), True)
                if ms is not None:
                    phases[name].append(ms)
                    known[name] = ms
        except ValueError as exc:
            raise ValueError(f"Entry {index}: {exc}") from exc
        totals.append(duration)
        dominant = max((p for p in PHASES if p in known and p != "ssl"),
                       key=known.get, default=None)
        candidates.append({"entry": index, "time_ms": duration,
                           "largest_phase": dominant,
                           "largest_phase_ms": known.get(dominant)})
    aggregate = summarize(totals)
    p95_trace = next(row for row in candidates if row["time_ms"] == aggregate["p95_ms"])
    return {"requests": aggregate, "phases": {p: summarize(phases[p]) for p in PHASES},
            "representative_p95": p95_trace,
            "slowest": sorted(candidates, key=lambda item: (-item["time_ms"], item["entry"]))[:10],
            "note": "SSL is reported separately and is not double-counted as a phase bottleneck."}
