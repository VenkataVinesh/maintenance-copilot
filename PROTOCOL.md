# Test rules, written before any result

Written on 24 December 2026, before any detector in this repository was run on the data. The git history shows the order.

**This is not a blind test.** The failure dates are public, and we had read other people's results on this data. So the rules below are fixed in advance and nothing is tuned on the test period.

## Data

[MetroPT-3](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset), UCI, CC BY 4.0: sensors of one air compressor on a metro train in Porto, February to August 2020.

| Failure | Start | End |
|---|---|---|
| F1 | 2020-04-18 00:00 | 2020-04-18 23:59 |
| F2 | 2020-05-29 23:30 | 2020-05-30 06:00 |
| F3 | 2020-06-05 10:00 | 2020-06-07 14:30 |
| F4 | 2020-07-15 14:30 | 2020-07-15 19:00 |

All four are air leaks. F1 is a whole calendar day, so its exact start is unknown and its lead time means little.

## Periods

| Use | From | Up to, not including |
|---|---|---|
| Learn normal behaviour | start of data | 2020-03-01 |
| Choose alarm levels | 2020-03-01 | 2020-04-11 |
| Test | 2020-04-11 | end of data |

No failure is reported before the test period. We cannot prove there was none.

## From readings to alarms

1. Readings become one-minute averages.
2. A minute is **invalid** if it has no reading, or lies in a stretch of 60 minutes or more in which every analogue sensor stays exactly the same. Invalid minutes raise no alarm and do not count as time watched.
3. Each detector gives every minute a score, using only that minute and earlier ones.
4. The score is smoothed with the median of the last 30 minutes.
5. The alarm level is the lowest one that gives **at most one alarm episode per seven days watched** in the "choose alarm levels" period. It never changes afterwards.
6. Alarm minutes less than 60 minutes apart are one **episode**.

## Scores

- **Main: failures warned early, out of 4.** At least one alarm minute in the 24 hours before the start.
- Failures noticed, out of 4: at least one alarm minute from 24 hours before the start to the end.
- False alarm episodes per seven days watched: episodes in the test period that touch no window from 24 hours before a start to the end of that failure.
- Share of watched test time spent in alarm.
- Lead time for each failure: from the first alarm minute in the 24-hour window to the start. Listed one by one, never averaged.

## Luck check

Slide the whole alarm sequence of the test period around in a circle by 1,000 random amounts of at least 24 hours (seed 0), and count how often it still warns early for as many failures or more. A detector that is often as good after sliding has shown nothing.

## Uncertainty

Four failures from one machine. Counts are printed as "3 of 4" with the exact 95% interval, never as a bare percentage. False alarms get an exact Poisson interval.

## Detectors

Simple ones first. A larger model is only kept if it beats them under these rules.

1. `oil`: oil temperature.
2. `duty`: share of the last 30 minutes in which the motor ran.
3. `pca`: error after rebuilding the analogue sensors from the main components that explain 90% of the variance.
4. `forest`: isolation forest, 200 trees, seed 0.

All results are reported, also bad ones. Any later change to these rules is added below with its date and reason, and old results stay.

## Changes

**24 December 2026, after the first results were seen.** Two extra measurements, because "noticed" was hard to judge without them. No detector, period, alarm level or earlier score changed.

- Delay for each noticed failure: from its reported start to the first alarm minute at or after that start. An alarm that was already on at the start gives 0.
- Luck check for "noticed": how often the slid alarms notice as many failures or more.

**28 December 2026, after the results were seen.** This entry narrows the wording of rule 5 to match the code. Choose the lowest observed score at which the episode count stays within budget both at that level and at every higher level. A low level can merge separate alarms into one long episode. Raising the level can then split it into enough episodes to exceed the budget. Commit `962781f` already applied this rule before the results were published. No alarm level or result changed.
