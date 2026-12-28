"""Synthetic timelines with a one-minute minimum slide."""

import numpy as np
import pytest

from copilot import rules, score
from copilot.luck_sensitivity import valid_minute_luck


@pytest.fixture(autouse=True)
def small_slides(monkeypatch):
    monkeypatch.setattr(score, "WARN", 1)
    monkeypatch.setattr(rules, "SHIFTS", 8)


ALARM = np.array([1, 1, 0, 0, 1, 0, 0, 0], dtype=bool)
VALID = np.array([1, 0, 1, 1, 1, 0, 1, 1], dtype=bool)


def test_every_slide_preserves_two_watched_alarm_minutes():
    # Seed 42 draws four of the five allowed shifts. Each minute has its own window.
    windows = [(i, i + 1) for i in range(len(ALARM))]
    assert valid_minute_luck(ALARM, VALID, windows, 2, 42) == 1
    assert valid_minute_luck(ALARM, VALID, windows, 3, 42) == 0


def test_fixed_seed_repeats():
    # Watched alarms at ranks 0 and 3. Only shift 5 misses both ranks 0 and 1
    # among the draws 1, 4, 4, 3, 3, 5, 1, 4.
    for _ in range(2):
        assert valid_minute_luck(ALARM, VALID, [(0, 3)], 1, 42) == 7 / 8


def test_all_valid_matches_published_slides():
    alarm = np.array([1, 0, 0, 1, 0, 0], dtype=bool)
    valid = np.ones(6, dtype=bool)
    windows = [(0, 2)]
    expected = score._luck(alarm, valid, windows, 1, 42)
    assert expected == 7 / 8
    assert valid_minute_luck(alarm, valid, windows, 1, 42) == expected
