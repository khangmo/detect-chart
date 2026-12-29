---
type: llm
focus: trace
weight: 1
---

When it has results, the response organizes them by the scan buckets (a plan exists, about to trigger, watch, triggered but blocked, stand aside) or an equivalent, treats "about to trigger" as waiting for one more closed trigger candle and not as an entry, and accepts that "no pair qualifies right now" is a valid answer instead of forcing a trade. If it has no results, it explains this bucket logic as what it will do once the data is available.
