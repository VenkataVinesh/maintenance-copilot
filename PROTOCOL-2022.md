# Second test: 2022 data nobody here has tuned on

Written on 24 December 2026, **before any detector was run on this data and before anyone looked at its sensor curves**. Only the column names, the first row, the dates and the failure table were read. The git history shows the order.

The [first test](PROTOCOL.md) left one promising result: the oil temperature rule noticed 4 of 4 leaks in 2020, late rather than early. Anything found on data you have already seen may be an accident. This test asks whether the same procedure does it again.

**It is not blind.** The failure dates and other people's results are public.

## Data

[MetroPT](https://zenodo.org/records/6854240), Zenodo, CC BY 4.0, file `dataset_train.csv`: a compressor on a metro train in Porto, January to June 2022. The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC9747912/) lists the failures. We do not know whether it is the same machine as in 2020.

| Failure | Start | End | Kind |
|---|---|---|---|
| G1 | 2022-02-28 21:53 | 2022-03-01 02:00 | air leak |
| G2 | 2022-03-23 14:54 | 2022-03-23 15:24 | air leak |
| G3 | 2022-05-30 12:00 | 2022-06-02 06:18 | oil leak |

| Use | From | Up to, not including |
|---|---|---|
| Learn normal behaviour | start of data | 2022-02-01 |
| Choose alarm levels | 2022-02-01 | 2022-02-21 |
| Test | 2022-02-21 | end of data |

These dates come from the calendar and the failure table only.

## Rules

Everything else is the same as in PROTOCOL.md, with no change to any detector: minute averages, invalid minutes, smoothing, alarm budget, episodes, scores, delay and both luck checks. Each alarm level is chosen again from the 2022 period above, because another machine or season can run hotter. So this tests the procedure, not the number 75.9.

## What counts as confirmed

Decided now, for the oil rule only. All three must hold:

1. It notices at least 2 of the 3 failures.
2. Fewer than 50 of 1,000 random slides notice as many.
3. At most 1 false alarm episode per seven days watched.

If one fails, the 2020 result was **not confirmed**, and we say so in the README. The other detectors are reported but cannot be promoted by this test.

The test is run once. If a bug in the code forces a second run, both results stay in the repository with the reason.
