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
import re

INFO = {
    "title": "OTLP Trace Waterfall",
    "description": "Inspect OpenTelemetry trace exports for latency attribution, missing parents, errors, and clock-boundary issues.",
    "input_help": "Upload or paste OTLP JSON {resourceSpans:[...]} or OpenTelemetry JSON Lines file export. Sanitize span names before sharing.",
    "source": "https://devpost.com/software/lighthouse-llm-observability",
    "example": "otlp-export.json",
}


def batches(raw):
    try:
        value = read_document(raw)
    except ValueError:
        for line in rows(raw.splitlines(), "JSON Lines"):
            if line.strip():
                yield obj(read_document(line), "OTLP JSON Lines entry")
    else:
        if isinstance(value, list):
            yield from (obj(i, "OTLP batch") for i in rows(value, "OTLP batches"))
        else:
            yield obj(value, "OTLP batch")


def identity(value, label, digits):
    value = string(value, label, digits)
    if not re.fullmatch(r"[0-9A-Fa-f]{%d}" % digits, value) or not int(value, 16):
        raise ValueError(f"{label} must be a nonzero {digits}-digit hexadecimal ID")
    return value.lower()


def service_name(resource):
    for attr in rows(resource.get("attributes", []), "Resource attributes"):
        attr = obj(attr, "Resource attribute")
        if attr.get("key") == "service.name":
            value = obj(attr.get("value"), "Service attribute").get("stringValue")
            if value:
                return string(value, "service.name", 256)
    return "unknown-service"


def union_length(intervals):
    last = total = 0
    for left, right in sorted(intervals):
        if right > last:
            total += right - max(left, last)
            last = right
    return total


def tree(trace_id, seen):
    origin = min(v[2] for v in seen.values())
    end = max(v[3] for v in seen.values())
    by_parent = defaultdict(list)
    roots, orphans = [], []
    for sid, (parent, _, _, _, _, _) in seen.items():
        if not parent:
            roots.append(sid)
        elif parent not in seen:
            roots.append(sid)
            orphans.append(sid)
        else:
            by_parent[parent].append(sid)
    order = lambda sid: (seen[sid][2], sid)
    stack = [(i, 0) for i in reversed(sorted(roots, key=order))]
    report, walked, outside = [], set(), []
    self_by_service = defaultdict(int)
    while stack:
        sid, depth = stack.pop()
        walked.add(sid)
        parent, name, start, stop, service, is_error = seen[sid]
        children = sorted(by_parent[sid], key=order)
        intervals = []
        for child in children:
            cstart, cstop = seen[child][2:4]
            if cstart < start or cstop > stop:
                outside.append(child)
            left, right = max(start, cstart), min(stop, cstop)
            if left < right:
                intervals.append((left, right))
        own = stop - start - union_length(intervals)
        self_by_service[service] += own
        report.append({"span_id": sid, "parent_span_id": parent, "service": service,
                       "name": name, "depth": depth, "offset_ms": (start-origin)/1e6,
                       "duration_ms": (stop-start)/1e6, "self_ms": own/1e6, "error": is_error,
                       "left_percent": 100*(start-origin)/max(1,end-origin),
                       "width_percent": 100*(stop-start)/max(1,end-origin)})
        stack.extend((child, depth + 1) for child in reversed(children))
    if len(walked) != len(seen):
        raise ValueError("Trace parent references contain a cycle")
    return {"trace_id": trace_id, "elapsed_ms": (end-origin)/1e6, "spans": report,
            "orphan_span_ids": sorted(orphans), "child_outside_parent_span_ids": sorted(outside),
            "self_ms_by_service": {k: v/1e6 for k,v in sorted(self_by_service.items())},
            "error_spans": sum(s["error"] for s in report)}


def run(payload):
    sources, _ = inputs(payload)
    traces = defaultdict(dict)
    duplicates = count = 0
    for _, raw in sources:
        for document in batches(raw):
            for item in rows(document.get("resourceSpans"), "resourceSpans"):
                group = obj(item, "ResourceSpans entry")
                service = service_name(obj(group.get("resource", {}), "Resource"))
                for span_group in rows(group.get("scopeSpans", []), "scopeSpans"):
                    for rawspan in rows(obj(span_group, "ScopeSpans entry").get("spans", []), "spans"):
                        count += 1
                        if count > MAX_ROWS:
                            raise ValueError(f"Use up to {MAX_ROWS} total spans")
                        span = obj(rawspan, "Span")
                        tid = identity(span.get("traceId"), "traceId", 32)
                        sid = identity(span.get("spanId"), "spanId", 16)
                        parent = span.get("parentSpanId")
                        if parent in (None, ""):
                            parent = None
                        else:
                            parent = identity(parent, "parentSpanId", 16)
                        start = integer(span.get("startTimeUnixNano"), "Span start", 0, 2**64-1)
                        stop = integer(span.get("endTimeUnixNano"), "Span end", start, 2**64-1)
                        name = string(span.get("name"), "Span name", 256)
                        status = obj(span.get("status", {}), "Status")
                        err = status.get("code") == 2
                        value = (parent, name, start, stop, service, err)
                        if sid in traces[tid]:
                            if traces[tid][sid] != value:
                                raise ValueError("Conflicting span replay for the same trace/span IDs")
                            duplicates += 1
                        traces[tid][sid] = value
    if not traces:
        raise ValueError("No spans found")
    return {"observed_spans": count, "duplicate_spans": duplicates,
            "traces": [tree(tid, spans) for tid, spans in sorted(traces.items())]}


if __name__ == "__main__":
    cli()
