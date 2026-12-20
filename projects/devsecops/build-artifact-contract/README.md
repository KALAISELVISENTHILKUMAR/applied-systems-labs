# Build Artifact Contract

Upload ZIPs containing CI evidence and paste a JSON contract of required exact paths. Use a file-to-minimum-byte mapping when more than presence is required. ZIP entries are never extracted or decompressed. A passing directory listing does not validate artifact contents or declared metadata.

Original implementation inspired by [the Devpost submission](https://devpost.com/software/mapletrace).

Run tests from this folder with `python -m unittest discover -v`. Python 3.11+; install PyYAML for YAML import where offered (JSON is always supported).
