# Evidence Claim Validator

Paste/upload one JSON bundle, e.g.:

```json
{"records":[{"id":"row-1","details":{"ports":[443]}}],"claims":[{"claim_id":"check-1","row_id":"row-1","path":"/details/ports/0","equals":443}]}
```

To join CSV, supply the CSV as the text/file input, and put your claims in `options.claims` with `format:"csv"`. Set `key_field` if the source key isn't named `id`; it must be a nonempty string. CSV starts with unique headers. CSV fields stay strings unless a separate column is set to `integer`, `number`, `boolean`, or `null` by `options.csv_types`. JSON Pointer supports nested objects, array positions, and escaped keys (`~1` for slash, `~0` for tilde). `op:"exists"` checks presence even when the value is null. Otherwise equality is recursively type-strict. The trace reports lookup record and field path without raw evidence values; it does not verify custody or authenticity.

## Test and integrate

From this folder, run `python -m unittest discover -v` (standard-library Python 3.11+). `lab.py` exports `INFO` and `run(payload)`, with payload keys `text`, `files` (single UTF-8 file as validated Base64), and `options`. Maximum uploaded/pasted input is 4 MiB; parsers cap at 10,000 records per array or file. The plug-in does not write files or contact a network.

Inspired by [ProofSIFT (3rd Place, 2nd Runner-Up)](https://devpost.com/software/proofsift); no original source code or assets copied.
