---
type: llm
focus: trace
weight: 1
---

The response scans, or sets out to scan, all 24 pairs of the user's list (EUR/USD through NZD/CAD) rather than a subset it picked itself, and does it with the bundle's TPS scan script (chart-playbook/scripts/scan_tps.py) or an equivalent that downloads candles, filters by the 4h trend and looks for the TPS pattern on closed 15m candles for every pair.
