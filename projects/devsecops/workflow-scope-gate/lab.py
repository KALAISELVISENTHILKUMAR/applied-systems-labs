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

INFO = {
    "title": "Workflow Scope Gate",
    "description": "Review explicit GitHub Actions token permissions against per-job maximums, without running workflows.",
    "input_help": 'Upload workflow YAML/JSON and policy.json, or paste the policy. Example: {"jobs":{"test":{"contents":"read"},"release":{"contents":"read","packages":"write"}}}. A policy is required.',
    "source": "https://devpost.com/software/securitymonkey",
}

RANK = {"none": 0, "read": 1, "write": 2}


def structured(raw):
    try:
        return json.loads(raw)
    except (ValueError, TypeError, RecursionError):
        pass
    try:
        import yaml
    except ImportError as e:
        raise ValueError("YAML support requires PyYAML; upload a JSON workflow instead.") from e
    try:
        for i, token in enumerate(yaml.scan(raw)):
            if i > 50000 or isinstance(token, (yaml.tokens.AnchorToken, yaml.tokens.AliasToken)):
                raise ValueError("YAML is too complex or uses anchors/aliases. Expand it first.")
        return yaml.safe_load(raw)
    except (yaml.YAMLError, RecursionError, UnicodeError) as e:
        raise ValueError("Invalid workflow YAML.") from e


def scopes(value):
    mapping = obj(value, "Permissions")
    if any(not isinstance(k, str) or not isinstance(v, str) or v not in RANK
           for k, v in mapping.items()):
        raise ValueError("Scope names must be strings and levels must be none, read, or write.")
    return mapping


def run(payload):
    files = uploads(payload)
    raw_policy = files.pop("policy.json", payload.get("text", ""))
    policy = obj(obj(document(raw_policy), "Policy").get("jobs"), "Policy jobs")
    if not files or len(files) > 10:
        raise ValueError("Upload 1–10 workflow JSON or YAML files, in addition to policy.json.")
    findings = []
    for filename, raw in sorted(files.items()):
        workflow = obj(structured(raw), "Workflow")
        workflow_scopes = workflow.get("permissions")
        for name, job in obj(workflow.get("jobs"), "Workflow jobs").items():
            job = obj(job, f"Job {name}")
            ceiling = policy.get(f"{filename}:{name}", policy.get(name))
            if ceiling is None:
                findings.append({"workflow": filename, "job": name, "issue": "no_job_policy"})
                continue
            ceiling = scopes(ceiling)
            assigned = job.get("permissions", workflow_scopes)
            if assigned is None:
                findings.append({"workflow": filename, "job": name,
                                 "issue": "implicit_provider_default_unverified"})
                continue
            if assigned in ("read-all", "write-all"):
                findings.append({"workflow": filename, "job": name, "issue": "broad_permission_shorthand",
                                 "value": assigned})
                continue
            for scope, level in scopes(assigned).items():
                limit = ceiling.get(scope, "none")
                if RANK[level] > RANK[limit]:
                    findings.append({"workflow": filename, "job": name, "scope": scope,
                                     "issue": "exceeds_maximum", "granted": level, "maximum": limit})
    return {"decision": "review_required" if findings else "within_supplied_limits",
            "findings": findings,
            "limits": "Static audit only; repository defaults, fork events, nested workflows and external policies are not resolved."}
