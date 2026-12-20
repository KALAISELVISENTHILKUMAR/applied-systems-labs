import base64
import binascii
import json
from pathlib import PurePosixPath


def uploads(payload, limit=4*1024*1024):
    files = {}
    for row in payload.get("files", []):
        try:
            name = PurePosixPath(row["name"]).name
            data = row["base64"]
            if not name or len(data) > 4 * (limit // 3 + 1):
                raise ValueError("Upload is unnamed or too large.")
            content = base64.b64decode(data, validate=True)
        except (KeyError, TypeError, binascii.Error) as e:
            raise ValueError("Invalid uploaded file.") from e
        if len(content) > limit or name in files:
            raise ValueError("Upload is too large or duplicates another filename.")
        files[name] = content
    return files


def document(value):
    try:
        return json.loads(value)
    except (ValueError, TypeError, RecursionError) as e:
        raise ValueError("Input contains invalid JSON.") from e


def obj(value, description):
    if not isinstance(value, dict):
        raise ValueError(f"{description} must be an object.")
    return value

from collections import deque

INFO = {
    "title": "Dependency Owner Router",
    "description": "Trace an npm dependency to affected services and code owners in an imported package lock.",
    "input_help": 'Upload package-lock.json (npm v2/v3) and services.json, or paste the service mapping as JSON. Example: {"component":"lodash","services":{"web":{"path":"","owner":"Frontend"}}}.',
    "source": "https://devpost.com/software/code-canary",
}


def package_name(path, record):
    return record.get("name") or path.rsplit("node_modules/", 1)[-1]


def resolve(packages, source, dep):
    # Walk from nearest enclosing npm installation to higher ancestors.
    from pathlib import PurePosixPath
    path = PurePosixPath(source or ".")
    for base in (path, *path.parents):
        candidate = str(base / "node_modules" / dep)
        if candidate in packages:
            return candidate
    return None


def run(payload):
    files = uploads(payload)
    if "package-lock.json" not in files:
        raise ValueError("Upload an npm package-lock.json.")
    lock = obj(document(files["package-lock.json"]), "Package lock")
    if lock.get("lockfileVersion") not in (2, 3):
        raise ValueError("Only npm lockfile versions 2 and 3 are supported.")
    manifest = obj(document(files.get("services.json", payload.get("text", ""))), "Service mapping")
    packages = obj(lock.get("packages"), "Lockfile packages")
    if len(packages) > 12000:
        raise ValueError("The lockfile exceeds 12,000 packages.")
    component = (payload.get("options", {}).get("component") or manifest.get("component"))
    if not isinstance(component, str) or not component.strip():
        raise ValueError("Specify the npm package name to trace.")
    component = component.strip()
    services = obj(manifest.get("services"), "services")
    reverse, unresolved, links = {}, 0, 0
    targets = []
    for path, record in packages.items():
        record = obj(record, f"Package {path}")
        if path and package_name(path, record) == component:
            targets.append(path)
        if record.get("link"):
            linked = record.get("resolved")
            if isinstance(linked, str) and linked in packages:
                reverse.setdefault(linked, set()).add(path)
                links += 1
            else:
                unresolved += 1
        names = set()
        for field in ("dependencies", "optionalDependencies", "peerDependencies", "devDependencies"):
            names.update(obj(record.get(field, {}), f"{field} of {path}"))
        for name in names:
            dep_path = resolve(packages, path, name)
            if dep_path is None:
                unresolved += 1
            else:
                reverse.setdefault(dep_path, set()).add(path)
    queue = deque(sorted(targets))
    next_node = {path: None for path in targets}
    while queue:
        node = queue.popleft()
        for previous in sorted(reverse.get(node, ())):
            if previous not in next_node:
                next_node[previous] = node
                queue.append(previous)
    affected = []
    for name, item in sorted(services.items()):
        item = obj(item, f"Service {name}")
        path = item.get("path")
        if not isinstance(path, str) or path not in packages:
            raise ValueError(f"Service {name} points to an unknown npm package path.")
        chain = []
        if path in next_node:
            cursor = path
            while cursor is not None:
                chain.append(cursor or "(lockfile root)")
                cursor = next_node[cursor]
            affected.append({"service": name, "owner": item.get("owner"),
                             "status": "route" if item.get("owner") else "unassigned",
                             "package_paths": chain})
    return {"component": component, "matching_installations": sorted(targets),
            "affected": affected, "unresolved_edges": unresolved, "workspace_links": links,
            "note": "Shortest observed paths; development and peer dependencies included. An unresolved edge is not evidence of absence."}
