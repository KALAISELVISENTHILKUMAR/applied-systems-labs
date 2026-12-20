import base64
import binascii
import json

MAX_BYTES = 2_000_000
MAX_ROWS = 2500


def inputs(payload):
    if not isinstance(payload, dict):
        raise ValueError("Expected an input object")
    sources = []
    text = payload.get("text", "")
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Pasted text must be UTF-8 and no larger than 2 MB")
    if text.strip():
        sources.append(("pasted", text))
    files = payload.get("files", [])
    if not isinstance(files, list) or len(files) > 8:
        raise ValueError("Upload up to 8 files")
    total = len(text.encode("utf-8"))
    for item in files:
        if not isinstance(item, dict):
            raise ValueError("Invalid upload")
        name, data = item.get("name"), item.get("base64")
        if not isinstance(name, str) or len(name) > 255 or not isinstance(data, str) or len(data) > 2_666_668:
            raise ValueError("Invalid or oversized upload (2 MB per file)")
        try:
            raw = base64.b64decode(data, validate=True)
            total += len(raw)
            if len(raw) > MAX_BYTES or total > 4_000_000:
                raise ValueError("Uploads exceed 4 MB total or 2 MB per file")
            sources.append((name, raw.decode("utf-8-sig")))
        except (binascii.Error, UnicodeError) as error:
            raise ValueError("Uploads must be base64-encoded UTF-8 text") from error
    if not sources:
        raise ValueError("Paste input or upload at least one file")
    options = payload.get("options", {})
    if not isinstance(options, dict):
        raise ValueError("Expected an options object")
    return sources, options


def read_document(text):
    try:
        return json.loads(text)
    except (ValueError, RecursionError) as error:
        raise ValueError("Input does not contain valid JSON") from error


def obj(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def rows(value, label):
    if not isinstance(value, list) or len(value) > MAX_ROWS:
        raise ValueError(f"{label} must contain at most {MAX_ROWS} records")
    return value


def string(value, label, maximum=160):
    if not isinstance(value, str) or not value or len(value) > maximum:
        raise ValueError(f"{label} must be a nonempty string up to {maximum} characters")
    return value


def integer(value, label, low, high):
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) < 24:
        value = int(value)
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer from {low} to {high}")
    return value


def cli():
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=INFO["description"])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--options", default="{}", help="JSON options object")
    args = parser.parse_args()
    uploads = []
    for path in args.files:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            parser.error("Each input file must be no larger than 2 MB")
        uploads.append({"name": path.name, "base64": base64.b64encode(raw).decode("ascii")})
    try:
        result = run({"files": uploads, "options": read_document(args.options)})
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, allow_nan=False))

from collections import defaultdict
import csv
from datetime import datetime, timezone
from io import StringIO
import time

INFO = {
    "title": "Collector Freshness and Lag",
    "description": "Compare expected collector heartbeats with observed ingestion timestamps using exported operational data.",
    "input_help": "CSV: collector,kind,source_time,observed_time. JSON: event rows or OTLP resourceLogs with a service.instance.id and log timestamps. Use expected_collectors in options to check absent collectors.",
    "source": "https://devpost.com/software/skinnova",
    "example": "collector-events.csv",
}


def timestamp(value, label):
    if type(value) is int or isinstance(value, str) and value.isascii() and value.isdecimal():
        return integer(value, label, 0, 4_102_444_800) * 1_000_000_000
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError(f"{label}: use epoch seconds or ISO 8601 with timezone")
    try:
        moment = datetime.fromisoformat(value)
        if moment.tzinfo is None:
            raise ValueError
        elapsed = moment.astimezone(timezone.utc) - datetime(1970, 1, 1, tzinfo=timezone.utc)
        result = ((elapsed.days * 86400 + elapsed.seconds) * 1_000_000 + elapsed.microseconds) * 1000
    except (ValueError, OverflowError) as error:
        raise ValueError(f"{label}: use epoch seconds or ISO 8601 with timezone") from error
    if not 0 <= result <= 4_102_444_800_000_000_000:
        raise ValueError(f"{label} is outside the supported time range")
    return result


def attributes(value):
    for raw in rows(value, "Attributes"):
        entry = obj(raw, "Attribute")
        key = entry.get("key")
        item = obj(entry.get("value", {}), "Attribute value")
        if isinstance(key, str) and "stringValue" in item:
            yield key, item["stringValue"]


def iter_otlp(root):
    for group in rows(root["resourceLogs"], "resourceLogs"):
        group = obj(group, "ResourceLogs entry")
        resource = obj(group.get("resource", {}), "Resource")
        tags = dict(attributes(resource.get("attributes", [])))
        collector = string(tags.get("service.instance.id") or tags.get("host.name"),
                           "service.instance.id or host.name", 256)
        for scope in rows(group.get("scopeLogs", []), "scopeLogs"):
            for raw in rows(obj(scope, "ScopeLogs entry").get("logRecords", []), "logRecords"):
                record = obj(raw, "OTLP log record")
                tags = dict(attributes(record.get("attributes", [])))
                kind = tags.get("event.name", record.get("eventName", "sample"))
                kind = "heartbeat" if kind == "collector.heartbeat" else "sample"
                source = integer(record.get("timeUnixNano"), "OTLP event time", 1, 2**64-1)
                observed = record.get("observedTimeUnixNano")
                if observed not in (None, "", "0", 0):
                    observed = integer(observed, "OTLP observed time", 1, 2**64-1)
                else:
                    observed = None
                yield collector, kind, source, observed


def iter_rows(raw):
    if raw.lstrip().startswith(("{", "[")):
        value = read_document(raw)
        if isinstance(value, dict) and "resourceLogs" in value:
            yield from iter_otlp(value)
            return
        sequence = rows(value.get("events") if isinstance(value, dict) else value, "Events")
    else:
        try:
            reader = csv.DictReader(StringIO(raw), strict=True)
            names = reader.fieldnames or []
            if not {"collector", "kind", "source_time", "observed_time"} <= set(names) or len(names) != len(set(names)):
                raise ValueError("CSV headers: collector,kind,source_time,observed_time")
            sequence = rows(list(reader), "CSV events")
        except csv.Error as error:
            raise ValueError("Malformed CSV") from error
    for entry in sequence:
        row = obj(entry, "Event row")
        collector = string(row.get("collector"), "Collector", 256)
        kind = row.get("kind")
        if kind not in ("heartbeat", "sample"):
            raise ValueError("Kind must be heartbeat or sample")
        start = timestamp(row.get("source_time"), "Source time")
        value = row.get("observed_time")
        observed = None if value in (None, "") else timestamp(value, "Observed time")
        yield collector, kind, start, observed


def run(payload):
    sources, options = inputs(payload)
    now = timestamp(options.get("as_of", int(time.time())), "As of")
    max_age = integer(options.get("heartbeat_max_age_s", 120), "Heartbeat max age", 1, 86400)
    lag_limit = integer(options.get("lag_limit_s", 30), "Lag threshold", 1, 86400)
    lookback = integer(options.get("sample_lookback_s", 900), "Sample lookback", 1, 604800)
    configured = options.get("expected_collectors", [])
    if isinstance(configured, str):
        configured = [x.strip() for x in configured.split(",") if x.strip()]
    if not isinstance(configured, list) or len(configured) > 200:
        raise ValueError("Use at most 200 expected collectors")
    known = {string(x, "Expected collector", 256) for x in configured}
    data = defaultdict(lambda: {"heartbeat": None, "lags": [], "unknown_lag": 0})
    total = future = clock_issues = 0
    for _, raw in sources:
        for collector, kind, start, observed in iter_rows(raw):
            total += 1
            if total > MAX_ROWS:
                raise ValueError(f"Use at most {MAX_ROWS} rows")
            known.add(collector)
            if len(known) > 200:
                raise ValueError("Use at most 200 collectors")
            if start > now or observed is not None and observed > now:
                future += 1
                continue
            if observed is not None and observed < start:
                clock_issues += 1
                continue
            cell = data[collector]
            if kind == "heartbeat":
                anchor = cell["heartbeat"]
                cell["heartbeat"] = start if anchor is None else max(anchor, start)
            elif now - start <= lookback * 10**9:
                if observed is None:
                    cell["unknown_lag"] += 1
                else:
                    cell["lags"].append((observed - start) / 1e9)
    findings = []
    for ident in sorted(known):
        cell = data[ident]
        age = (now - cell["heartbeat"]) / 1e9 if cell["heartbeat"] is not None else None
        state = "missing" if age is None else "fresh" if age <= max_age else "stale"
        lags = cell["lags"]
        lag_state = "no-observed-samples" if not lags else "late" if max(lags) >= lag_limit else "on-time"
        findings.append({"collector": ident, "heartbeat": state, "heartbeat_age_s": age,
                         "ingestion": lag_state, "max_lag_s": max(lags, default=None),
                         "observed_samples": len(lags), "samples_without_observed_time": cell["unknown_lag"]})
    return {"rows": total, "as_of_epoch_s": now / 1e9, "excluded_after_as_of": future,
            "excluded_clock_inconsistency": clock_issues, "collectors": findings}


if __name__ == "__main__":
    cli()
