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

import io
import zipfile

INFO = {
    "title": "Build Artifact Contract",
    "description": "Validate expected CI evidence against a real ZIP central directory without extracting or reading its contents.",
    "input_help": 'Upload build ZIP file(s) and paste a JSON contract such as {"required":["logs/build.log","reports/junit.xml"]}. Optionally set minimum sizes with {"required":{"reports/junit.xml":12}}.',
    "source": "https://devpost.com/software/mapletrace",
}


def safe_name(path):
    if (not isinstance(path, str) or not path or "\\" in path or "\x00" in path or
            ":" in path or any(p in ("", ".", "..") for p in path.split("/"))):
        raise ValueError("Archive and contract paths must be safe relative POSIX filenames.")
    return path


def run(payload):
    files = uploads(payload, limit=16*1024*1024)
    contract = obj(document(files.pop("contract.json", payload.get("text", ""))), "Contract")
    expected = contract.get("required")
    if isinstance(expected, list):
        expected = {safe_name(name): 1 for name in expected}
    expected = obj(expected, "Required files")
    if not expected or len(expected) > 1000:
        raise ValueError("Specify 1–1,000 required paths.")
    for path, minimum in expected.items():
        safe_name(path)
        if type(minimum) is not int or minimum < 0:
            raise ValueError("Minimum file sizes must be nonnegative integers.")
    if not files or len(files) > 5:
        raise ValueError("Upload 1–5 build ZIP files.")
    archives = []
    for name, blob in sorted(files.items()):
        listing = {}
        try:
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                entries = z.infolist()
                if len(entries) > 10000:
                    raise ValueError("Archive exceeds 10,000 entries.")
                for entry in entries:
                    if entry.is_dir():
                        safe_name(entry.orig_filename.rstrip("/"))
                        continue
                    path = safe_name(entry.orig_filename)
                    if path in listing:
                        raise ValueError("Archive has duplicate paths.")
                    symlink = (entry.external_attr >> 16) & 0o170000 == 0o120000
                    listing[path] = (entry.file_size, bool(entry.flag_bits & 1), symlink)
        except (zipfile.BadZipFile, UnicodeError) as e:
            raise ValueError(f"{name} is not a valid ZIP archive.") from e
        checks = []
        for path, minimum in sorted(expected.items()):
            item = listing.get(path)
            if item is None:
                status, size = "missing", None
            else:
                size, encrypted, symlink = item
                status = ("symlink" if symlink else "encrypted" if encrypted else
                          "too_small" if size < minimum else "listed")
            checks.append({"path": path, "minimum_bytes": minimum, "listed_bytes": size, "status": status})
        passed = sum(row["status"] == "listed" for row in checks)
        archives.append({"name": name, "entries": len(listing), "required": len(checks),
                         "satisfied": passed, "coverage_percent": round(100*passed/len(checks), 1),
                         "checks": checks})
    return {"archives": archives,
            "limitations": "Directory metadata only. The tool neither decompresses entries nor verifies their contents or declared sizes."}
