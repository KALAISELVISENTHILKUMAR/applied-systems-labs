# Incident Export Redactor

Paste/upload UTF-8 JSON, JSONL or CSV. Choose fields in options, e.g.:

```json
{"format":"json","fields":["operator_email","internal_note"],"mode":"delete","case_sensitive":false}
```

JSON/JSONL matching recursively processes object keys, including objects inside arrays. If a parent field matches, its whole value is masked/deleted; nested names inside it are not double counted. Case-insensitive matching is the default. CSV matching is against exact header names after case folding. CSV downloads prefix formula-like headers and cells with an apostrophe to reduce spreadsheet execution risk; an apostrophe is therefore an intentional change to those values. This tool returns a usable downloadable text artifact and counts per selected field. It does not store source data, autodetect secrets, or sanitize unselected fields. Treat outputs and input as sensitive; inspect the result before sharing.

## Test and integrate

From this folder, run `python -m unittest discover -v` (standard-library Python 3.11+). `lab.py` exports `INFO` and `run(payload)`, with payload keys `text`, `files` (single UTF-8 file as validated Base64), and `options`. Maximum uploaded/pasted input is 4 MiB; parsers cap at 10,000 records per array or file. The plug-in does not write files or contact a network.

Inspired by [LeakLens (Golden Project, 1st Place)](https://devpost.com/software/leaklens-q1fev4); no original source code or assets copied.
