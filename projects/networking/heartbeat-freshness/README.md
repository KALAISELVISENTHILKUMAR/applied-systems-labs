# Heartbeat Freshness

Submit an authorized JSON heartbeat export to calculate whether a service last reported recently. Each sample in `heartbeats` has `service` and `timestamp` (ISO 8601 with explicit timezone). Optional `expected_services` lists services that can be absent from the log. Optional `prior_states` maps names to `unknown`, `fresh`, `stale`, or `down`.

The evaluation uses current UTC by default. Set `options.now` for repeatable review. Other options: `stale_seconds` (120), `down_seconds` (300), `recover_seconds` (defaults to stale threshold; reduced values require a fresher signal before restoring a stale service), and `future_tolerance_seconds` (2). Stale/down thresholds are inclusive. Future samples outside tolerance are ignored; a missing or ignored-only service is unknown. Recent observations supersede older samples independently of input ordering.

This reports telemetry age, not an assertion of application health, and does not send probes. No persistent state is kept in this evaluator. Use only authorized data. Original implementation inspired by [FlameNet (Devpost)](https://devpost.com/software/flamenet). Tests: `python -m unittest discover -s projects/networking/heartbeat-freshness -v`.
