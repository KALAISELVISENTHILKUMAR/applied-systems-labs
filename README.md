# Systems Workbench

A local-first suite of 20 systems engineering applications. Process actual files and telemetry exports from a browser, run a project through the local HTTP API, or submit an explicitly chosen file whenever it changes. Each project links to an award-winning Devpost precedent; the implementations are original and AI-assisted. The original teams earned the awards.

## Start on your computer

Requirements: **Python 3.11 or newer**, including its SQLite module, and a current browser. Run from an extracted copy of the repository.

**Windows** (PowerShell):

```powershell
py -3 server.py
```

**macOS or Linux**:

```sh
python3 server.py
```

Open the `http://127.0.0.1:8765/` address the server prints if the browser does not open automatically. If the port is in use, run with `--port 0` to select a free port. Use `--app har-latency` to launch straight into a specific project. To enable native GitHub Actions and Kubernetes YAML input, install the optional dependency with `python -m pip install -r requirements-yaml.txt`; JSON input is available without installing it.

## Work with actual data

1. Select an application. Open **Input format and advanced options** to see its supported inputs and settings.
2. Paste the data or select your local files. The workbench runs on your machine and never uploads your files. If you activate **Save report**, results are saved on this device; do not opt in for highly sensitive output.
3. Export the result as JSON, or use **Download artifact** on tools that emit a transformed file. When a project rejects input, correct the format before relying on a result.

**Live updates:** for a tool accepting a single file, run the watcher on an export you already control:

```sh
python input_watch.py har-latency path/to/your-export.har
```

This reruns the chosen analysis after a stable file change. The Activity feed updates immediately after the run commits. Use `--save` only if you want to reopen its report from Activity, or `--once` for one submission. It watches only the file you name, not your entire computer, and does not collect data by scanning networks. Keep the server running in another terminal. See [local API](docs/API.md) for non-browser use.

## Practical paths through the suite

- **Page loads feel slow:** load a HAR into HAR Latency and compare DNS, connection, waiting, and download time. The tool avoids displaying URL query strings and request or response bodies.
- **A release job failed:** import a build ZIP to compare against the required artifact contract without extracting it, then audit the workflow's declared permissions.
- **Cloud events arrived out of order:** run the S3 event reconciler on an authorized event export and inspect duplicate and sequencing evidence. Use the queue replay planner to produce a reviewed replay manifest; it does not send anything to AWS.
- **You need a clean handoff:** mask or delete explicitly named fields in an incident export, inspect the generated file, and review what remains before sharing it.

## Project index


### Defensive cybersecurity

- [Alert SLA Auditor](projects/cybersecurity/alert-ack-sla/README.md): Audit acknowledgement time, open queue age, and right-censored alert SLAs.
- [Detection Data Contract Monitor](projects/cybersecurity/detection-input-health/README.md): Measure field completeness and validity by source, and compare quality with a baseline.
- [Evidence Claim Validator](projects/cybersecurity/evidence-claim-check/README.md): Join structured claims to source records and check typed assertions without exposing source field values.
- [Incident Export Redactor](projects/cybersecurity/incident-export-redactor/README.md): Remove or mask selected fields from local JSON, JSONL, and CSV incident exports.

### Reverse engineering and interoperability

- [Framed Stream Decoder](projects/reverse-engineering/framed-stream-decoder/README.md): Inspect compatibility of real file dumps from your own documented two-byte-length protocol.
- [JSON to CSV Round-Trip Audit](projects/reverse-engineering/json-csv-roundtrip/README.md): Audit the export of real JSON records into CSV, with actionable differences by row and column.
- [Versioned Fixture Reader](projects/reverse-engineering/versioned-fixture-reader/README.md): Inspect, migrate, and compare real files implementing the documented FXPK v1 and v2 layouts.
- [WAV Chunk Inspector](projects/reverse-engineering/wav-chunk-inspector/README.md): Inspect a real WAV file: inspect byte offsets, PCM properties, duration and structural warnings.

### DevSecOps

- [Build Artifact Contract](projects/devsecops/build-artifact-contract/README.md): Validate expected CI evidence against a real ZIP central directory without extracting or reading its contents.
- [Dependency Owner Router](projects/devsecops/dependency-owner-router/README.md): Trace an npm dependency to affected services and code owners in an imported package lock.
- [Workflow Scope Gate](projects/devsecops/workflow-scope-gate/README.md): Review explicit GitHub Actions token permissions against per-job maximums, without running workflows.
- [Workload Drain Review](projects/devsecops/workload-drain-review/README.md): Audit real Kubernetes workload manifests for probe and termination-drain gaps without contacting a cluster.

### Networking

- [Flow Observation Review](projects/networking/flow-observer/README.md): Aggregate recorded flow or firewall traffic by link and event minute.
- [HAR Request Latency](projects/networking/har-latency/README.md): Review browser timing percentiles without returning identifiers or captured request content.
- [Heartbeat Freshness](projects/networking/heartbeat-freshness/README.md): Identify late, missing or recovered telemetry using real heartbeat timestamps.
- [Maintenance Route Failover](projects/networking/route-redundancy/README.md): Compare inventory-based paths before and during planned outages.

### Cloud computing

- [Collector Freshness and Lag](projects/cloud-computing/collector-freshness/README.md): Compare expected collector heartbeats with observed ingestion timestamps using exported operational data.
- [OTLP Trace Waterfall](projects/cloud-computing/otlp-waterfall/README.md): Inspect OpenTelemetry trace exports for latency attribution, missing parents, errors, and clock-boundary issues.
- [Queue Retry and Replay Planner](projects/cloud-computing/queue-replay-planner/README.md): Turn exported queue jobs and failure history into a rate-limited, reviewable replay manifest.
- [S3 Event Reconciler](projects/cloud-computing/s3-event-reconciler/README.md): Find retries, out-of-order deliveries and conflicting changes in exported S3 notifications.

## Verification and limits

Run `python verify.py` for all project and HTTP tests. [Cross-platform CI](.github/workflows/verify.yml) is configured for Python 3.11 and 3.12 on Windows, macOS, and Linux. Configuration is not evidence that all six runs have passed.

The server listens on IPv4 loopback only, with no external accounts, network discovery, deployment permissions, or cloud billing. It reads only the inputs you select. This is a single-user workbench, not a multi-user cloud service. Save reports only if you're comfortable keeping them in the local SQLite database; input bodies are not stored. The application retains recent run metadata and up to 30 opt-in reports. The SQLite file is in `~/.systems-workbench/` unless you supply `--data`. Do not expose the port to the network.
