"""Reproduce simulated luck counts on a synthetic timeline."""

import random

import numpy as np
import pandas as pd
import pytest

from copilot import rules, score


@pytest.fixture(autouse=True)
def short_warning(monkeypatch):
    monkeypatch.setattr(rules, "WARN", pd.Timedelta(minutes=4))
    monkeypatch.setattr(score, "WARN", 4)


def counts(*minutes):
    index = pd.date_range("2020-01-01", periods=24, freq="min")
    alarm = pd.Series(False, index=index)
    alarm.iloc[list(minutes)] = True
    valid = pd.Series(True, index=index)
    failures = {"A": (index[12], index[14])}
    result = score.evaluate(alarm, valid, failures)
    return tuple(round(result[key] * rules.SHIFTS) for key in ("luck", "luck_noticed"))


def test_same_inputs_repeat():
    first = counts(2, 10)
    assert all(0 < count < rules.SHIFTS for count in first)
    assert counts(2, 10) == first


def test_global_random_draws_do_not_change_counts():
    python_state = random.getstate()
    numpy_state = np.random.get_state()
    try:
        first = counts(2, 10)
        random.random()
        np.random.random(10)
        assert counts(2, 10) == first
    finally:
        random.setstate(python_state)
        np.random.set_state(numpy_state)


def test_previous_detector_does_not_change_counts():
    alone = counts(2, 10)
    counts(5, 9, 18)
    assert counts(2, 10) == alone
