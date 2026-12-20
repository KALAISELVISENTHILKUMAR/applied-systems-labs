# OTLP Trace Waterfall

Analyze a sanitized OTLP JSON or OpenTelemetry File Exporter JSON Lines trace export, including multiple resource groups and traces. For each span, the output provides waterfall coordinates, parent, service, duration, start offset, and status. Self-time subtracts the union of immediate child intervals. Parallel sibling time may sum to more than wall-clock time.

```sh
python lab.py otlp-export.json
python -m unittest discover -v
```

Orphans are surfaced as trace roots, not discarded. Child timings outside a parent are reported and clipped only for self-time attribution. This is an analysis of the observed span data, not a causal critical path. It does not ingest OTLP protobuf/HTTP or send data to an observability service. The bundled fixture is redacted, OTLP-shaped input, not required to use the app.

Inspiration: [Storytopia LLM Observability](https://devpost.com/software/lighthouse-llm-observability). Format references: [OTLP specification](https://opentelemetry.io/docs/specs/otlp/), [OpenTelemetry File Exporter](https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/).
