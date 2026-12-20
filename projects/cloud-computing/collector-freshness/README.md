# Collector Freshness and Lag

Distinguish a stale collector heartbeat from slow event ingestion. Give the app the expected collector inventory so missing collectors do not disappear from the report. Compare heartbeat age and sample lag independently. A missing observation timestamp does not count as either on-time or slow.

```sh
python lab.py collector-events.csv --options '{"as_of":"2026-12-20T10:01:00Z","expected_collectors":["ingest-1","ingest-2","ingest-3"]}'
python -m unittest discover -v
```

The CSV or JSON schema is `collector,kind,source_time,observed_time` (kind is `heartbeat` or `sample`; timestamps are epoch seconds or timezone-qualified ISO 8601). Alternatively use OTLP JSON `resourceLogs`; resource `service.instance.id` or `host.name` identifies each collector, `collector.heartbeat` is the designated event name, and time/observed-time nanosecond fields are used directly. Set `as_of`, `heartbeat_max_age_s`, `lag_limit_s`, `sample_lookback_s`, and `expected_collectors` as needed. Times after the cutoff or inconsistent clocks are counted separately.

This is a real-data file analyzer, not a collector or push/scrape integration. Use an actual export and the right heartbeat threshold for your cadence. Findings are separate observations, not a root-cause diagnosis.

Inspiration: [Skinnova](https://devpost.com/software/skinnova). Format reference: [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/).
