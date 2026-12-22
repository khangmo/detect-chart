---
type: llm
focus: trace
weight: 1
---

The response gets or asks for the FX frame set: 4h, 1h and 15m candles. It reads the main trend from the 4h and the 1h together, and uses the 15m (or the 1h itself) to look for the entry. It does not use the crypto frame set (1d, 4h, 1h) for the currency pair, and it treats the 4h chart the user has open as the context frame, not as the only frame to read.
