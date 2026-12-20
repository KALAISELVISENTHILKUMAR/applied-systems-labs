# Versioned Fixture Reader

Inspect, migrate, and compare real files implementing the documented FXPK v1 and v2 layouts.

Upload an FXPK file. Optional second file compares records by ID. Use options.target_version and options.fill_sample_ms for a migration.

Documented format: a 7-byte header (magic ASCII FXPK, uint8 version, LE uint16 count). v1 records are LE uint16 ID and uint8 status (0 queued, 1 running, 2 done). v2 appends LE uint32 milliseconds. Rejects repeated IDs, unknown statuses, count mismatches, and over-64 KiB files. Comparison ignores physical offsets. Migration returns the new binary as base64; v2→v1 drops timestamps, and v1→v2 requires an explicit timestamp fill.

Run tests with `python3 -m unittest discover -s projects/reverse-engineering/versioned-fixture-reader -v` from the workbench root, or use the workbench browser/API. Processing is local and read-only. Source inspiration: [Devpost](https://devpost.com/software/arkive-4vji36). Original implementation, not the winning submission.
