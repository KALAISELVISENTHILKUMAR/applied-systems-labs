# Maintenance Route Failover

Run maintenance planning against an authorized user-supplied inventory. Required JSON keys: `links`, covering undirected direct links as two-element string arrays; `start` and `end`, naming devices. Optionally supply `offline_nodes` and `offline_links`. The input does not accept URLs or connection instructions. Labels are returned so the operator can recognize the result.

The engine compares baseline and maintenance routes using deterministic minimum-hop search. It also removes each link on the selected maintenance path in isolation and finds a replacement route or reports disconnection under those assumptions. A link outside that selected path cannot disconnect the selected path if it fails on its own. Multiple failures, directed links, weighted policy, routing convergence, and physical shared-risk paths are not modeled. Use real inventory for your own environment, not a scan. Limits: 500 devices and 3,000 unique links.

Original implementation inspired by [FreeMesh (Devpost)](https://devpost.com/software/freemesh). Tests: `python -m unittest discover -s projects/networking/route-redundancy -v`.
