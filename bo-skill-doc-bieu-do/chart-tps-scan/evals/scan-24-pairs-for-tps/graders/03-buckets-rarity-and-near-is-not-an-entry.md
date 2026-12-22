---
type: llm
focus: trace
weight: 1
---

When it has results, the response organizes them by the scan buckets (has a TPS with a plan, about to trigger, watch, triggered but blocked, already passed, no TPS) or an equivalent, says how rare TPS is (for example the number of triggers found in the downloaded data), treats "about to trigger" and "watch" as waiting for a closed trigger candle and not as an entry, does not chase a TPS that has already passed, and accepts that "no pair has a TPS right now" is a valid answer. If it has no results, it explains this bucket logic as what it will do once the data is available.
