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

from collections import deque

INFO = {
    "title": "Maintenance Route Failover",
    "description": "Compare inventory-based paths before and during planned outages.",
    "input_help": "JSON object: links (array of endpoint pairs), start, end; optional offline_nodes and offline_links.",
    "source": "https://devpost.com/software/freemesh",
}

def device(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 128
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("Use short, printable device names.")
    return value.strip()

def pairs(rows, limit):
    if not isinstance(rows, list) or len(rows) > limit:
        raise ValueError(f"Expected an array of at most {limit} two-device links.")
    edges = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("Each link must contain two device names.")
        a, b = map(device, row)
        if a == b:
            raise ValueError("A link must join two different devices.")
        edges.add(tuple(sorted((a, b))))
    return edges

def path(graph, start, end, down_nodes, down_links):
    if start in down_nodes or end in down_nodes:
        return None
    parent = {start: None}
    seen = deque([start])
    while seen:
        node = seen.popleft()
        if node == end:
            chain = []
            while node is not None:
                chain.append(node)
                node = parent[node]
            return chain[::-1]
        for next_node in graph[node]:
            if (next_node not in parent and next_node not in down_nodes
                    and tuple(sorted((node, next_node))) not in down_links):
                parent[next_node] = node
                seen.append(next_node)
    return None

def run(payload):
    doc = read_json(input_text(payload))
    if not isinstance(doc, dict):
        raise ValueError("Expected a JSON topology document.")
    edges = pairs(doc.get("links"), 3_000)
    start, end = device(doc.get("start")), device(doc.get("end"))
    if start == end:
        raise ValueError("start and end must be different devices.")
    graph = {}
    for a, b in sorted(edges):
        graph.setdefault(a, []).append(b)
        graph.setdefault(b, []).append(a)
    graph = {name: sorted(neighbors) for name, neighbors in graph.items()}
    if start not in graph or end not in graph:
        raise ValueError("Both endpoint devices must appear in the link inventory.")
    if len(graph) > 500:
        raise ValueError("At most 500 devices are supported per assessment.")
    offline = doc.get("offline_nodes", [])
    if not isinstance(offline, list) or len(offline) > 500:
        raise ValueError("offline_nodes must be an array of up to 500 devices.")
    offline_nodes = {device(item) for item in offline}
    offline_links = pairs(doc.get("offline_links", []), 3_000)
    if not offline_nodes <= graph.keys() or not offline_links <= edges:
        raise ValueError("All planned outages must match inventory devices or links.")
    baseline = path(graph, start, end, set(), set())
    maintenance = path(graph, start, end, offline_nodes, offline_links)
    outcomes = []
    if maintenance is not None:
        for a, b in zip(maintenance, maintenance[1:]):
            link = tuple(sorted((a, b)))
            alternative = path(graph, start, end, offline_nodes, offline_links | {link})
            outcomes.append({"failed_link": list(link),
                             "alternate_path": alternative,
                             "disconnected": alternative is None})
    return {"devices": len(graph), "links": len(edges), "baseline_path": baseline,
            "maintenance_path": maintenance, "single_link_checks": outcomes,
            "status": ("baseline_disconnected" if baseline is None
                       else "maintenance_disconnected" if maintenance is None
                       else "rerouted" if baseline != maintenance else "unchanged"),
            "survives_any_one_active_link_failure": (all(not item["disconnected"] for item in outcomes)
                                                      if maintenance is not None else None)}
