# Maintenance Copilot

Early warnings for an industrial air compressor, with answers that point to the page they came from.

> **Status: being built. There are no results yet.** The [test rules](PROTOCOL.md) were written first.

1. **Warn**: watch compressor sensors and raise an alarm before a reported air leak. Real public data: [MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset) (CC BY 4.0).
2. **Explain**: find the maintenance pages that match the alarm, quote them, and say "not found" when they do not hold the answer.

What it will not claim: four failures of one kind on one machine cannot prove that a detector works elsewhere, and there is no public manual for this exact compressor, so guidance is general.
