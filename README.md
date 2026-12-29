# Maintenance Copilot

**An alarm for a train's air compressor that noticed 4 of 4 failures, and then 1 of 3 on new data.** This project shows how we found that out, with rules and code you can reuse.

| Oil temperature alarm | 2020 data | 2022 data, same procedure |
|---|---|---|
| Failures noticed | 4 of 4 | **1 of 3** |
| Random alarm patterns that did as well | 0 of 1,000 | **387 of 1,000** |
| Failures warned about early (in the 24 hours before) | 1 of 4 | 1 of 3 |
| False alarms per week | 0.32 | 0.85 |

Before the second test we wrote down [what would count as confirmed](PROTOCOL-2022.md#what-counts-as-confirmed). Two of the three conditions failed, so the first result is **not confirmed**.

![Oil temperature in 2020 and 2022 with failures and alarms](docs/results.png)

## Why this is worth your time

Many projects on this kind of data show one good score from one data set. Ours would have looked excellent too, if we had stopped in 2020. What you can take from here:

- **Rules written before the run**, with the git history as proof of the order: [2020](PROTOCOL.md), [2022](PROTOCOL-2022.md).
- **A luck check.** It slides the alarms to 1,000 random times and counts how often chance does as well.
- **Time in alarm and false alarms next to every hit**, so an alarm that never stops cannot look good.
- **Bad results stay in.** Every detector is in the tables, also the ones that found nothing.

## Architecture

```mermaid
flowchart LR
    accTitle: How Maintenance Copilot is built
    accDescr: Public sensor data becomes minute averages. Four detectors score them. The scoring step turns scores into alarms and checks them against failures and against luck. Results go to tables and a web page. Separately, public manuals go into a search that quotes exact sentences.
    subgraph W["Warn"]
        A[("Sensor data<br>2020 and 2022")] --> B["data.py<br>minute averages,<br>invalid minutes"]
        B --> C["detectors.py<br>oil, duty, PCA, forest"]
        C --> D["score.py<br>alarm level, episodes,<br>luck check"]
        R["rules.py<br>fixed numbers"] --> B & C & D
        D --> E["report.py, page.py<br>tables and web page"]
    end
    subgraph X["Explain"]
        F[("Public manuals")] --> G["search.py<br>exact quote, document, page"]
    end
```

The two halves are separate on purpose: a person reads the alarm and asks the question. [How it works](docs/HOW-IT-WORKS.md) explains each step in plain words.

## Install and use

You need Python 3.11 or newer. In a copy of this repository:

```sh
python3 -m venv .venv
.venv/bin/pip install -e .        # Windows: .venv\Scripts\pip install -e .
```

| I want to | Command |
|---|---|
| Ask the manuals | `.venv/bin/copilot ask documents "How do I find an air leak?"` |
| Repeat the 2020 test (208 MB of data) | `.venv/bin/copilot test` |
| Repeat the 2022 test (1.6 GB of data) | `.venv/bin/copilot test --year 2022` |
| Draw the web page | `.venv/bin/copilot page` |

The data is downloaded to `data/` the first time. The tests write to `results/`, the page to `site/index.html`. The page is one file that works without a server.

An answer from the manuals is always an exact sentence with its document and page:

```
"In many instances when the water pressure is
greater than the air pressure, the first indication of a leak is the sudden
increase of moisture at the separator or receiver."
  mo-206.txt, page 71
```

If nothing matches, it says "Not found in these documents." It writes no text of its own. It compares words, not meaning, so it can miss a page or quote one that does not answer you. To use your own manuals, put `.txt` files made with `pdftotext manual.pdf` in a folder.

## Score your own alarms

Try the made-up readings and failure in `examples/`:

```sh
.venv/bin/copilot score examples/made-up-alarms.csv examples/made-up-failures.csv
```

Supply at least two days of consecutive minutes in time order. In `time,alarm`, use 1 for an alarm, 0 for no alarm and an empty field for an invalid reading. Keep the row even when the reading is invalid. In `name,start,end`, give each failure a unique name and keep both endpoints within the readings. Use ISO timestamps. Times without an offset count as UTC.

The JSON counts failures warned about in the previous 24 hours (`early`) and those with an alarm from that window through the end of the failure (`noticed`). `delay_minutes` measures time from the start to the first alarm during each failure, or `null` if none occurred. Read `false_per_week` alongside `alarm_share`, the fraction of valid minutes in alarm. `luck` and `luck_noticed` show how often randomly shifting the alarms matched or beat each count. Few failures prove little.

## All results

| Detector | 2020 noticed | 2020 early | 2022 noticed | 2022 early |
|---|---|---|---|---|
| Oil temperature | 4 of 4 | 1 of 4 | 1 of 3 | 1 of 3 |
| Isolation forest | 3 of 4 | 0 of 4 | 2 of 3 | 1 of 3 |
| PCA | 0 of 4 | 0 of 4 | 1 of 3 | 0 of 3 |
| Motor duty | 0 of 4 | 0 of 4 | 0 of 3 | 0 of 3 |

Intervals, delays, false alarms and luck checks are in [results for 2020](results/RESULTS.md) and [results for 2022](results/RESULTS-2022.md). In 2022 the isolation forest raised about three false alarms per week, and 351 of 1,000 random patterns noticed as many failures.

## Limits

- **Seven failures in total**, from one metro operator. We do not know whether both years are the same machine.
- **Not blind.** The failure dates and other people's results were public before we started.
- For 2020, the delay and the luck check for "noticed" were added after we saw the results. PROTOCOL.md says so. For 2022 they were fixed in advance.
- **The check for frozen sensors looks ahead.** It marks a whole frozen stretch as invalid once it reaches 60 minutes, so a few scores use later readings. The effect on the results has not been measured yet.
- **The alarm level rule in the code is stricter than the written one.** It also requires every higher level to stay within the alarm budget. The code had this before the first published results, but PROTOCOL.md does not say it.
- The luck check can lose alarms that land on invalid minutes, which can make a real result look a little better than chance.
- One of the 2022 failures is an oil leak, a different kind of fault. The oil rule missed it, and it also missed one of the two air leaks.
- **The motor duty rule could never raise an alarm.** The level chosen for it was the highest value it can reach. A better rule may exist, but it would need new data to test it.
- There is no public manual for this exact compressor, so the documents give general guidance only.
- This is a study, not a safety system. Do not use it to decide whether a machine is safe.

## Sources

- Data: [MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset) (2020) and [MetroPT](https://zenodo.org/records/6854240) (2022), both CC BY 4.0.
- Failures and sensors: [The MetroPT dataset for predictive maintenance](https://pmc.ncbi.nlm.nih.gov/articles/PMC9747912/), Scientific Data, 2022.
- Manuals: three public-release documents of the US Army and Navy. [SOURCES.md](documents/SOURCES.md) quotes the release statement of each.
