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

from datetime import datetime, timezone
import math

INFO = {
    "title": "Heartbeat Freshness",
    "description": "Identify late, missing or recovered telemetry using real heartbeat timestamps.",
    "input_help": "JSON object: heartbeats array of {service,timestamp}; optional expected_services and prior_states. Use ISO-8601 timestamps with offsets.",
    "source": "https://devpost.com/software/flamenet",
}

def instant(value):
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError("Timestamps must be ISO-8601 strings with a timezone.")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.utcoffset() is not None:
            return result.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        pass
    raise ValueError("Timestamps must be ISO-8601 strings with a timezone.")

def service(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 128
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("Invalid service label.")
    return value.strip()

def threshold(opts, key, default):
    value = opts.get(key, default)
    if (type(value) not in (int, float) or not 0 <= value <= 31_536_000
            or not math.isfinite(value)):
        raise ValueError("Thresholds must be finite numbers between zero and one year.")
    return value

def run(payload):
    doc = read_json(input_text(payload))
    if not isinstance(doc, dict) or not isinstance(doc.get("heartbeats"), list):
        raise ValueError("Provide a JSON object containing a heartbeats array.")
    opts = payload.get("options") or {}
    if not isinstance(opts, dict):
        raise ValueError("Options must be an object.")
    as_of = instant(opts["now"]) if "now" in opts else datetime.now(timezone.utc)
    stale = threshold(opts, "stale_seconds", 120)
    down = threshold(opts, "down_seconds", 300)
    recover = threshold(opts, "recover_seconds", stale)
    tolerance = threshold(opts, "future_tolerance_seconds", 2)
    if not 0 < stale < down or recover > stale:
        raise ValueError("Set 0 < stale_seconds < down_seconds and recover_seconds <= stale_seconds.")
    expected = doc.get("expected_services", [])
    previous = doc.get("prior_states", {})
    if (not isinstance(expected, list) or not isinstance(previous, dict)
            or max(len(expected), len(previous), len(doc["heartbeats"])) > 10_000):
        raise ValueError("Expected array/object inputs with at most 10,000 entries each.")
    services = {service(name) for name in expected}
    past = {}
    latest = {}
    ignored = 0
    for name, state in previous.items():
        name = service(name)
        if state not in ("unknown", "fresh", "stale", "down"):
            raise ValueError("Unknown prior state.")
        past[name] = state
    services.update(past)
    for row in doc["heartbeats"]:
        if not isinstance(row, dict):
            raise ValueError("Each heartbeat must be an object.")
        name, at = service(row.get("service")), instant(row.get("timestamp"))
        services.add(name)
        if (at - as_of).total_seconds() > tolerance:
            ignored += 1
        elif name not in latest or latest[name] < at:
            latest[name] = at
    if not services:
        raise ValueError("Include at least one heartbeat or expected service.")
    out = []
    for name in sorted(services):
        at, previous_state = latest.get(name), past.get(name, "unknown")
        age = max(0.0, (as_of - at).total_seconds()) if at is not None else None
        if age is None:
            state = "unknown"
        elif age >= down:
            state = "down"
        elif age >= stale or (previous_state in {"stale", "down"} and age > recover):
            state = "stale"
        else:
            state = "fresh"
        out.append({"service": name, "age_seconds": age,
                    "last_seen_utc": at.isoformat() if at else None,
                    "previous_state": previous_state, "state": state,
                    "changed": state != previous_state})
    return {"as_of_utc": as_of.isoformat(), "ignored_future_heartbeats": ignored, "services": out}
