# Framed Stream Decoder

Inspect compatibility of real file dumps from your own documented two-byte-length protocol.

Upload one raw binary stream file (64 KiB max). This is not a PCAP parser. Optional options.chunk_size simulates different file-read boundaries.

Each contiguous record is a big-endian unsigned 16-bit length in 1–1024, followed by that many bytes. Example raw bytes: `00 02 68 69 00 01 21`. This tool never connects to a service or prints uploaded payload contents. Simulated read boundaries illustrate splitting independently of transport.

Run tests with `python3 -m unittest discover -s projects/reverse-engineering/framed-stream-decoder -v` from the workbench root, or use the workbench browser/API. Processing is local and read-only. Source inspiration: [Devpost](https://devpost.com/software/custom-tcp-protocol). Original implementation, not the winning submission.
