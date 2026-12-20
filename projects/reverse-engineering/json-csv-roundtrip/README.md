# JSON to CSV Round-Trip Audit

Audit the export of real JSON records into CSV, with actionable differences by row and column.

Paste a JSON array of flat records, or upload a .json file. Optionally upload the CSV produced by the tool you are auditing.

Diffs match data rows by position, and canonical CSV cells encode scalar values as text. Null, absent fields, and empty strings become ambiguous. Reordering rows is flagged, not interpreted as a change to a particular identity. At most 1 MiB per upload, 1000 rows and 100 distinct columns.

Run tests with `python3 -m unittest discover -s projects/reverse-engineering/json-csv-roundtrip -v` from the workbench root, or use the workbench browser/API. Processing is local and read-only. Source inspiration: [Devpost](https://devpost.com/software/convertfs). Original implementation, not the winning submission.
