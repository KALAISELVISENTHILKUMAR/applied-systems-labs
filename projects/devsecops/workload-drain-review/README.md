# Workload Drain Review

Paste or upload Kubernetes YAML or JSON (Pod, Deployment, StatefulSet, DaemonSet or List). Missing readiness, overlapping probe timeouts, zero grace with a preStop hook and insufficient measured drain time are review signals. Pass optional options.drain_seconds to compare grace against observed drain time. No cluster access or deployment occurs.

Original implementation inspired by [the Devpost submission](https://devpost.com/software/shhhh).

Run tests from this folder with `python -m unittest discover -v`. Python 3.11+; install PyYAML for YAML import where offered (JSON is always supported).
