# Maintenance Copilot

Early warnings for an industrial air compressor, with answers that point to the page they came from.

> **Status: being built. There are no results yet.** The [test rules](PROTOCOL.md) were written first.

1. **Warn**: watch compressor sensors and raise an alarm before a reported air leak. Real public data: [MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset) (CC BY 4.0).
2. **Explain**: find the maintenance pages that match the alarm, quote them, and say "not found" when they do not hold the answer.

What it will not claim: four failures of one kind on one machine cannot prove that a detector works elsewhere, and there is no public manual for this exact compressor, so guidance is general.

## Install and use

You need Python 3.11 or newer. In a copy of this repository:

```sh
python3 -m venv .venv
.venv/bin/pip install -e .
```

Run every detector under the test rules:

```sh
.venv/bin/copilot test
```

This downloads the data to `data/` if it is not there yet (`--data FOLDER` uses another folder). It writes `results/results.json` and `results/RESULTS.md` in the current folder and replaces older ones.

Ask your own maintenance documents:

```sh
.venv/bin/copilot ask FOLDER "Why does the motor run longer during an air leak?"
```

`FOLDER` must hold `.txt` files, with a form feed character between pages. `pdftotext manual.pdf` makes such a file from a PDF that contains text. The answer is exact quotes with document and page, or "Not found in these documents."

[How it works](docs/HOW-IT-WORKS.md) explains the steps in plain words.
