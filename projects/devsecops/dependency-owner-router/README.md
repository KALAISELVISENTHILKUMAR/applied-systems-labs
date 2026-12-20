# Dependency Owner Router

Upload an npm package-lock.json v2/v3 and a services.json mapping (or paste that mapping). Trace an imported package name to the closest observed dependency paths. Development and peer dependencies are included; unresolved edges are reported. The root package path is the empty string; workspace package paths use the exact lockfile key.

Original implementation inspired by [the Devpost submission](https://devpost.com/software/code-canary).

Run tests from this folder with `python -m unittest discover -v`. Python 3.11+; install PyYAML for YAML import where offered (JSON is always supported).
