# How it works

For a student who must explain this project in an interview. The exact rules are in [PROTOCOL.md](../PROTOCOL.md). If this page and the rules differ, the rules win.

The project has two parts. **Warn** turns sensor readings into alarms. **Explain** finds pages in maintenance documents. They are separate: an alarm does not ask a question by itself, a person does.

## From reading to alarm in ten steps

1. **Read.** Load the sensor readings of one air compressor: pressures, oil temperature, motor current and some on/off signals.
2. **Average.** Turn the readings into one row per minute.
3. **Mark bad minutes.** A minute is invalid if it has no reading, or if all analogue sensors have stayed exactly the same for 60 minutes, this one included. The published results come from older code that also marked the first 59 minutes of such a stretch.
4. **Split by time.** For 2020, February is for learning, 1 March to 10 April is for choosing alarm levels, and the rest is for the test. The [2022 test](../PROTOCOL-2022.md) has its own dates and changes nothing else.
5. **Learn normal.** `pca` and `forest` learn from the first period only. `oil` and `duty` do not learn anything.
6. **Score.** Each detector gives each valid minute a number. Higher means less normal. It uses only that minute and earlier ones.
7. **Smooth.** Take the median of the last 30 minutes, so that one odd minute does not raise an alarm.
8. **Choose the level.** In the second period, find the lowest level that gives at most one alarm episode per seven days watched. Then never change it.
9. **Raise alarms.** In the test period, a minute is in alarm when its smoothed score is above the level.
10. **Group.** Alarm minutes less than 60 minutes apart are one episode. Episodes are compared with the four reported failures.

```mermaid
flowchart TD
    accTitle: From sensor reading to result
    accDescr: Readings become minute averages and bad minutes are marked. The minutes are split into three periods. The first teaches the detectors what is normal, the second sets the alarm level, and the third is the test. Scores above the level become alarms, which are compared with the failures and checked for luck.
    A[Sensor readings] --> B[One-minute averages]
    B --> C[Mark invalid minutes]
    C --> D{Split by time}
    D -->|before 1 March| E[Learn normal behaviour]
    D -->|1 March to 10 April| F[Score and smooth]
    D -->|from 11 April| G[Score and smooth]
    E --> F
    E --> G
    F --> H[Choose alarm level]
    H --> I[Alarm if score is above level]
    G --> I
    I --> J[Group into episodes]
    J --> K[Compare with four failures]
    I --> L[Luck check]
    K --> M[Results]
    L --> M
```

## Why there is a luck check

A detector that is in alarm very often will also be in alarm before a failure. That is chance, not skill.

So we keep the pattern of alarms but move it in time. We slide the whole pattern around in a circle, 1,000 times, by random amounts of at least 24 hours. Each time we count how many failures it would have warned about early.

If many slides do at least as well as the real alarms, the real timing has shown nothing. If few do, chance is a weaker explanation. With so few failures it is still not proof: the 2020 result looked excellent on this check and did not repeat in 2022. A detector with no early warning always gets 1,000 of 1,000, because every slide is at least as good as zero.

## Five likely interview questions

**1. How well does it work?**
The oil rule noticed 4 of 4 failures in 2020 and 1 of 3 in 2022, with the same procedure. So we do not claim that it works. Read the counts together with the false alarms and the luck check in `results/`. With four failures the interval is wide: even 4 of 4 has a 95% interval from about 40% to 100%.

**2. Was this a blind test?**
No. The failure dates are public, and we had read other people's results on this data. What we did was write the rules first, choose the alarm levels on an earlier period, and never tune on the test period. The git history shows the order.

**3. Why not simply report accuracy?**
Almost all minutes are normal, so a detector that never raises an alarm would have high accuracy and be useless. We count failures warned early, false alarms per week and time in alarm. They must be read together: one alarm that never stops can touch every failure and count no false episode.

**4. Would it work on another compressor?**
We do not know, and the 2022 test gives reason to doubt it. We could not find out whether both years are the same machine. Another machine would need its own normal period, its own alarm level and its own test.

**5. Could it run live as it is?**
Not exactly. The code reads one finished file, not a live stream. Scores and alarms use no later minutes: `tests/test_no_future.py` changes every later reading of a simulated series and checks that nothing before moves. An earlier version of the check for frozen sensors did look ahead, and the published results come from that version. Live, you only know that a stretch is 60 minutes long after 60 minutes, so its first 59 minutes can still raise an alarm.

## What the `ask` command does

It ranks pages by the words they share with the question (a method called BM25) and prints an exact sentence with its document and page. The sentence must share at least two different words with the question, not counting words like "the". If none does, it prints "Not found in these documents."

It does not understand meaning. It can miss a page that uses other words, and it can quote a sentence that shares words but does not answer the question. It writes no text of its own.
