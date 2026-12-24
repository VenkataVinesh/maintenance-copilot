# Results

Written by `copilot test` under the [test rules](../PROTOCOL.md). Do not edit by hand.

Four failures of one kind on one machine. This was not a blind test: the failure dates are public.

## Detectors

| Detector | Warned early (95% interval) | Noticed | False alarms per week (95% interval) | Time in alarm | Luck, warned early | Luck, noticed |
| --- | --- | --- | --- | --- | --- | --- |
| `oil` | 1 of 4 (1% to 81%) | 4 of 4 | 0.32 (0.10 to 0.74) | 1.23% | 250 of 1,000 | 0 of 1,000 |
| `duty` | 0 of 4 (0% to 60%) | 0 of 4 | 0.00 (0.00 to 0.23) | 0.00% | 1,000 of 1,000 | 1,000 of 1,000 |
| `pca` | 0 of 4 (0% to 60%) | 0 of 4 | 0.32 (0.10 to 0.74) | under 0.01% | 1,000 of 1,000 | 1,000 of 1,000 |
| `forest` | 0 of 4 (0% to 60%) | 3 of 4 | 0.76 (0.39 to 1.33) | 4.00% | 1,000 of 1,000 | 9 of 1,000 |

A week is seven days of valid minutes. A long alarm that touches a failure window is not counted as false, so read false alarms together with time in alarm. The more random slides are at least as good, the less the result shows. Luck counts the random slides that did at least as well.

- `oil` warned early for 1 of 4 failures. After sliding its alarms at random, 250 of 1,000 slides did at least as well. Its false alarm rate in the test period is not more than the 1 alarm episode per week allowed when the level was chosen.
- `duty` warned early for 0 of 4 failures. With no early warning the luck check says nothing: every slide is at least as good. Its false alarm rate in the test period is not more than the 1 alarm episode per week allowed when the level was chosen.
- `pca` warned early for 0 of 4 failures. With no early warning the luck check says nothing: every slide is at least as good. Its false alarm rate in the test period is not more than the 1 alarm episode per week allowed when the level was chosen.
- `forest` warned early for 0 of 4 failures. With no early warning the luck check says nothing: every slide is at least as good. Its false alarm rate in the test period is not more than the 1 alarm episode per week allowed when the level was chosen.
- `pca`, a larger model, warned early for 0 of 4, not more than the best simple detector (1 of 4). By the rules it is not kept.
- `forest`, a larger model, warned early for 0 of 4, not more than the best simple detector (1 of 4). By the rules it is not kept.

## Lead time

From the first alarm minute in the 24 hours before the failure to its reported start. "none" means no early warning.

| Detector | F1 | F2 | F3 | F4 |
| --- | --- | --- | --- | --- |
| `oil` | none | none | none | 1 h 39 min |
| `duty` | none | none | none | none |
| `pca` | none | none | none | none |
| `forest` | none | none | none | none |

F1 is reported as a whole calendar day, so its lead time and delay mean little.

## Delay

From the reported start to the first alarm minute after it. "none" means no alarm during the failure.

| Detector | F1 | F2 | F3 | F4 |
| --- | --- | --- | --- | --- |
| `oil` | 10 h 03 min | 2 h 46 min | 0 h 33 min | 0 h 00 min |
| `duty` | none | none | none | none |
| `pca` | none | none | none | none |
| `forest` | 0 h 23 min | 0 h 34 min | 0 h 14 min | none |

## Invalid time

Share of minutes with no reading or with frozen sensors.

- Learn normal behaviour: 14.93%
- Choose alarm levels: 15.74%
- Test: 22.70%

## Alarm levels

Chosen in the "choose alarm levels" period only. An alarm is a smoothed score above the level. Each detector has its own scale, so levels cannot be compared.

- `oil`: 75.8896
- `duty`: 1
- `pca`: 10.4944
- `forest`: 0.731125

## Data file

SHA-256: `db30ccb4ea402e3c8bf2c99db06e288d4f2a772f6928f9dbe26a920d69793e24`
