"""From scores to alarms, and from alarms to results, as fixed in PROTOCOL.md.

Every input is a pandas Series with one row per minute and no gaps. `valid` and `alarm` are boolean.
"""
from bisect import bisect_left

import numpy as np
import pandas as pd
from scipy.stats import binomtest, chi2

from copilot import rules

WEEK = 7 * 24 * 60  # minutes
WARN = int(rules.WARN / pd.Timedelta(minutes=1))  # minutes


def smooth(score: pd.Series, valid: pd.Series) -> pd.Series:
    """Rule 4: median of the last 30 minutes, this one included, without the invalid minutes.

    An invalid minute gets NaN, so comparing it with a level never raises an alarm.
    """
    times = score.index
    bad = times.isna().copy()
    bad[1:] |= times[1:] - times[:-1] != pd.Timedelta(minutes=1)
    if bad.any():
        raise ValueError(f"row {bad.argmax() + 1}: expected consecutive one-minute timestamps")
    median = score.where(valid).rolling(rules.SMOOTH, min_periods=1).median()
    return median.where(valid)


def episodes(alarm: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Rule 6: first and last alarm minute of each episode."""
    times = alarm.index[alarm.to_numpy(dtype=bool)]
    if len(times) == 0:
        return []
    breaks = np.flatnonzero(times[1:] - times[:-1] >= pd.Timedelta(minutes=rules.JOIN))
    firsts = times[np.r_[0, breaks + 1]]
    lasts = times[np.r_[breaks, len(times) - 1]]
    return list(zip(firsts, lasts))


def choose_level(score: pd.Series, valid: pd.Series) -> float:
    """Rule 5, on exactly the series given. An alarm is score > level."""
    watched = int(valid.sum())
    values = score.where(valid).to_numpy(dtype=float)
    minutes = np.flatnonzero(~np.isnan(values))
    if len(minutes) == 0:
        raise ValueError("no valid minute with a score to choose a level from")
    allowed = rules.PER_WEEK * watched / WEEK

    # The number of episodes does not always fall as the level rises: a higher level can split one long
    # episode into several. So "lowest level within the budget" is read as the lowest level from which
    # every higher level also stays within it. We walk down from the highest score, where nothing alarms,
    # and stop at the first level that breaks the budget, even if a still lower one would fit again.
    by_score = minutes[np.argsort(-values[minutes], kind="stable")]
    groups = np.split(by_score, np.flatnonzero(np.diff(values[by_score])) + 1)
    level = values[by_score[0]]
    alarms: list[int] = []  # sorted minutes with a score above the level being tried
    count = 0  # their number of episodes
    for group in groups:
        if count > allowed:
            break
        level = values[group[0]]
        for minute in group.tolist():
            at = bisect_left(alarms, minute)
            joins_before = at > 0 and minute - alarms[at - 1] < rules.JOIN
            joins_after = at < len(alarms) and alarms[at] - minute < rules.JOIN
            were_joined = 0 < at < len(alarms) and alarms[at] - alarms[at - 1] < rules.JOIN
            count += 1 - joins_before - joins_after + were_joined
            alarms.insert(at, minute)
    return float(level)


def _luck(alarm: np.ndarray, valid: np.ndarray, windows: list[tuple[int, int]], reached: int, seed: int) -> float:
    """Share of random slides with an alarm in at least `reached` of the windows (first minute, minute after)."""
    n = len(alarm)
    if n < 2 * WARN:
        raise ValueError("the luck check needs at least two days of minutes")
    # On a circle, sliding by almost the full length is a small slide backwards. To move every alarm by at
    # least 24 hours the slide must also stay 24 hours short of a full turn.
    shifts = np.random.default_rng(seed).integers(WARN, n - WARN, size=rules.SHIFTS, endpoint=True)
    hits = np.zeros(rules.SHIFTS, dtype=int)
    for first, stop in windows:
        window = np.arange(min(max(first, 0), n), min(max(stop, 0), n))
        window = window[valid[window]]  # a slid alarm in an invalid minute does not count either
        hits += alarm[(window - shifts[:, None]) % n].any(axis=1)
    return float((hits >= reached).mean())


def evaluate(alarm: pd.Series, valid: pd.Series, failures: dict = rules.FAILURES, seed: int = 0) -> dict:
    """Scores, luck check and uncertainty for the period given, which should be the whole test period.

    `early_interval` is a pair of shares between 0 and 1. `false_interval` is per seven days watched, like
    `false_per_week`. An alarm that is always on is one episode that touches a failure window, so it has no
    false episode: read `false_per_week` together with `alarm_share` and `luck`.
    """
    if not alarm.index.equals(valid.index):
        raise ValueError("alarm and valid must cover the same minutes")
    watched = int(valid.sum())
    if watched == 0:
        raise ValueError("no valid minute to evaluate")
    alarm = alarm & valid
    times = alarm.index[alarm.to_numpy(dtype=bool)]

    lead_minutes, delay_minutes = {}, {}
    noticed = 0
    for name, (start, end) in failures.items():
        in_window = times[(times >= start - rules.WARN) & (times <= end)]
        noticed += len(in_window) > 0
        warned = len(in_window) > 0 and in_window[0] < start
        lead_minutes[name] = int((start - in_window[0]) / pd.Timedelta(minutes=1)) if warned else None
        during = in_window[in_window >= start]
        delay_minutes[name] = int((during[0] - start) / pd.Timedelta(minutes=1)) if len(during) else None
    early = sum(lead is not None for lead in lead_minutes.values())

    false = sum(
        not any(first <= end and last >= start - rules.WARN for start, end in failures.values())
        for first, last in episodes(alarm)
    )
    weeks = watched / WEEK
    false_low = chi2.ppf(0.025, 2 * false) / 2 if false else 0.0
    false_high = chi2.ppf(0.975, 2 * false + 2) / 2

    exact = binomtest(early, len(failures)).proportion_ci(0.95, method="exact")
    origin = alarm.index[0]
    spans = [[int((t - origin) / pd.Timedelta(minutes=1)) for t in pair] for pair in failures.values()]
    on, usable = alarm.to_numpy(dtype=bool), valid.to_numpy(dtype=bool)
    return {
        "early": early,
        "noticed": noticed,
        "of": len(failures),
        "early_interval": (float(exact.low), float(exact.high)),
        "false_per_week": false / weeks,
        "false_interval": (float(false_low / weeks), float(false_high / weeks)),
        "alarm_share": len(times) / watched,
        "lead_minutes": lead_minutes,
        "delay_minutes": delay_minutes,
        "luck": _luck(on, usable, [(start - WARN, start) for start, _ in spans], early, seed),
        "luck_noticed": _luck(on, usable, [(start - WARN, end + 1) for start, end in spans], noticed, seed),
    }
