# HAR Request Latency

Analyze an authorized browser HAR export. The JSON needs `log.entries`: each entry needs nonnegative `time` and a `timings` object in milliseconds. Phase names are HAR's `blocked`, `dns`, `connect`, `send`, `wait`, `receive`, and `ssl`. Missing fields and HAR's `-1` sentinel are omitted from phase percentiles. There is a 4 MB input limit.

Uses nearest-rank p50 and p95 for request and available phase measurements. The representative p95 and ten slowest records are identified by one-based entry number only. SSL is nested in connect timing in HAR and is excluded from selecting the largest phase. Timing alone does not prove a causal bottleneck, particularly with parallel requests or cached requests.

Submit a sanitized HAR if possible. HAR exports can contain tokens or private URLs. This tool does not inspect or return URL paths or queries, headers, cookies, request bodies, response bodies, or user identifiers; it consumes timing fields only. It cannot remove private data before upload, and the host's retention policy is distinct from this analyzer. No outbound requests. Original implementation inspired by [WireShrimp (Devpost)](https://devpost.com/software/wireshrimp). Tests: `python -m unittest discover -s projects/networking/har-latency -v`.
