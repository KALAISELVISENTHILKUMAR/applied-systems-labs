# Workflow Scope Gate

Upload GitHub Actions workflow YAML or JSON and paste or upload policy.json with a jobs mapping of names to explicit scope ceilings. Use filename:job_name keys for per-file overrides. Missing policy or implicit account defaults require review. This tool reads definitions but neither runs workflows nor resolves hosted account settings.

Original implementation inspired by [the Devpost submission](https://devpost.com/software/securitymonkey).

Run tests from this folder with `python -m unittest discover -v`. Python 3.11+; install PyYAML for YAML import where offered (JSON is always supported).
