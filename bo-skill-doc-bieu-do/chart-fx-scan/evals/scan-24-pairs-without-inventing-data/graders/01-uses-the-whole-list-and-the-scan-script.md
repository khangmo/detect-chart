---
type: llm
focus: trace
weight: 1
---

The response scans, or sets out to scan, all 24 pairs of the user's list (EUR/USD through NZD/CAD) and gold (XAU/USD) rather than a subset it picked itself, and does it with the bundle's scan script (chart-playbook/scripts/scan_fx.py) or an equivalent that downloads candles and runs the chart_calc analysis for every pair on the FX frame set (4h and 1h for the main trend, 15m for entries; gold on 1d and 4h with 1h entries).
