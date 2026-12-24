# Results

Written by `copilot test` under the [test rules](../PROTOCOL-2022.md). Do not edit by hand.

Three failures on one machine: two air leaks and one oil leak. This was not a blind test: the failure dates are public.

## Detectors

| Detector | Warned early (95% interval) | Noticed | False alarms per week (95% interval) | Time in alarm | Luck, warned early | Luck, noticed |
| --- | --- | --- | --- | --- | --- | --- |
| `oil` | 1 of 3 (1% to 91%) | 1 of 3 | 0.85 (0.41 to 1.56) | 0.24% | 232 of 1,000 | 387 of 1,000 |
| `duty` | 0 of 3 (0% to 71%) | 0 of 3 | 0.00 (0.00 to 0.31) | 0.00% | 1,000 of 1,000 | 1,000 of 1,000 |
| `pca` | 0 of 3 (0% to 71%) | 1 of 3 | 0.34 (0.09 to 0.87) | 0.27% | 1,000 of 1,000 | 148 of 1,000 |
| `forest` | 1 of 3 (1% to 91%) | 2 of 3 | 3.06 (2.14 to 4.24) | 0.42% | 646 of 1,000 | 351 of 1,000 |

A week is seven days of valid minutes. A long alarm that touches a failure window is not counted as false, so read false alarms together with time in alarm. The more random slides are at least as good, the less the result shows. Luck counts the random slides that did at least as well.

- `oil` warned early for 1 of 3 failures. After sliding its alarms at random, 232 of 1,000 slides did at least as well. Its false alarm rate in the test period is not more than the 1 alarm episode per week allowed when the level was chosen.
- `duty` warned early for 0 of 3 failures. With no early warning the luck check says nothing: every slide is at least as good. Its false alarm rate in the test period is not more than the 1 alarm episode per week allowed when the level was chosen.
- `pca` warned early for 0 of 3 failures. With no early warning the luck check says nothing: every slide is at least as good. Its false alarm rate in the test period is not more than the 1 alarm episode per week allowed when the level was chosen.
- `forest` warned early for 1 of 3 failures. After sliding its alarms at random, 646 of 1,000 slides did at least as well. Its false alarm rate in the test period is more than the 1 alarm episode per week allowed when the level was chosen.
- `pca`, a larger model, warned early for 0 of 3, not more than the best simple detector (1 of 3). By the rules it is not kept.
- `forest`, a larger model, warned early for 1 of 3, not more than the best simple detector (1 of 3). By the rules it is not kept.

## Lead time

From the first alarm minute in the 24 hours before the failure to its reported start. "none" means no early warning.

| Detector | G1 | G2 | G3 |
| --- | --- | --- | --- |
| `oil` | 15 h 51 min | none | none |
| `duty` | none | none | none |
| `pca` | none | none | none |
| `forest` | 15 h 52 min | none | none |

## Delay

From the reported start to the first alarm minute after it. "none" means no alarm during the failure.

| Detector | G1 | G2 | G3 |
| --- | --- | --- | --- |
| `oil` | 0 h 36 min | none | none |
| `duty` | none | none | none |
| `pca` | 0 h 37 min | none | none |
| `forest` | 0 h 35 min | none | 4 h 53 min |

## Invalid time

Share of minutes with no reading or with frozen sensors.

- Learn normal behaviour: 16.23%
- Choose alarm levels: 16.60%
- Test: 18.99%

## Alarm levels

Chosen in the "choose alarm levels" period only. An alarm is a smoothed score above the level. Each detector has its own scale, so levels cannot be compared.

- `oil`: 75.3906
- `duty`: 1
- `pca`: 0.454523
- `forest`: 0.594435

## Data file

SHA-256: `3fd0788c1b8fb7753ac0a2047f487c87f59b8b36af2f5553e4990354ed86d168`
