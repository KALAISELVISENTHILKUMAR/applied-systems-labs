# WAV Chunk Inspector

Inspect a real WAV file: inspect byte offsets, PCM properties, duration and structural warnings.

Upload one RIFF/WAVE file (up to 8 MiB). It is not played or uploaded elsewhere.

Ordinary uncompressed RIFF WAV and IEEE float are supported. Extensible WAV, compressed codecs, RF64, and Big-endian RIFX are not decoded. Partial frame and trailing metadata warnings explain excluded bytes. Only the first 500 chunks are returned.

Run tests with `python3 -m unittest discover -s projects/reverse-engineering/wav-chunk-inspector -v` from the workbench root, or use the workbench browser/API. Processing is local and read-only. Source inspiration: [Devpost](https://devpost.com/software/hex-ascii-viewer). Original implementation, not the winning submission.
