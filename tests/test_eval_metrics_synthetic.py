"""Synthetic alarm timelines with one fully watched week."""

import pandas as pd
import pytest

from copilot import rules
from copilot.score import episodes, evaluate

WEEK = pd.date_range("2020-01-01", periods=7 * 1440, freq="min")
VALID = pd.Series(True, index=WEEK)
FAILURES = {"A": (WEEK[4320], WEEK[4440])}


def alarms(*minutes):
    return pd.Series(WEEK.isin(WEEK[list(minutes)]), index=WEEK)


@pytest.mark.parametrize(
    "minute, early, noticed, lead, delay, false",
    [
        (2879, 0, 0, None, None, 1),
        (2880, 1, 1, 1440, None, 0),
        (4319, 1, 1, 1, None, 0),
        (4320, 0, 1, None, 0, 0),
        (4350, 0, 1, None, 30, 0),
        (4440, 0, 1, None, 120, 0),
        (4441, 0, 0, None, None, 1),
    ],
)
def test_warning_and_failure_edges(minute, early, noticed, lead, delay, false):
    result = evaluate(alarms(minute), VALID, FAILURES)
    assert (result["early"], result["noticed"], result["of"]) == (early, noticed, 1)
    assert result["lead_minutes"] == {"A": lead}
    assert result["delay_minutes"] == {"A": delay}
    assert result["false_per_week"] == false


def test_repeated_alarms_count_one_failure_and_use_first_hits():
    alarm = alarms(10, 69, 129, 2870, 2890, 4300, 4330, 4340, 4420)
    assert episodes(alarm) == [
        (WEEK[10], WEEK[69]),
        (WEEK[129], WEEK[129]),
        (WEEK[2870], WEEK[2890]),
        (WEEK[4300], WEEK[4340]),
        (WEEK[4420], WEEK[4420]),
    ]
    result = evaluate(alarm, VALID, FAILURES)
    assert (result["early"], result["noticed"], result["of"]) == (1, 1, 1)
    assert result["lead_minutes"] == {"A": 1430}
    assert result["delay_minutes"] == {"A": 10}
    assert result["false_per_week"] == 2
    assert result["alarm_share"] == 9 / 10080


def test_no_alarms():
    alarm = alarms()
    assert episodes(alarm) == []
    result = evaluate(alarm, VALID, FAILURES)
    assert (result["early"], result["noticed"], result["of"]) == (0, 0, 1)
    assert result["lead_minutes"] == {"A": None}
    assert result["delay_minutes"] == {"A": None}
    assert result["alarm_share"] == 0
    assert result["false_per_week"] == 0
    assert (result["luck"], result["luck_noticed"]) == (1, 1)


def test_no_failures_makes_every_episode_false():
    result = evaluate(alarms(10, 69, 129), VALID, {})
    assert (result["early"], result["noticed"], result["of"]) == (0, 0, 0)
    assert result["lead_minutes"] == {}
    assert result["delay_minutes"] == {}
    assert result["false_per_week"] == 2
    assert (result["luck"], result["luck_noticed"]) == (1, 1)


def test_fixed_seed_luck(monkeypatch):
    monkeypatch.setattr(rules, "SHIFTS", 8)
    # Seed 42 shifts by 2082, 7013, 6153, 4600, 4558, 7622, 2058, 6461.
    # Only 900 + 2082 and 900 + 2058 reach [2880, 4320).
    # Minute 4000 always slides past 4440 or wraps before 2880.
    for _ in range(2):
        result = evaluate(alarms(900, 4000), VALID, FAILURES, seed=42)
        assert result["early"] == 1
        assert result["luck"] == 2 / 8
        assert result["luck_noticed"] == 2 / 8
