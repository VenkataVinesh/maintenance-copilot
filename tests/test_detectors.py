import numpy as np
import pandas as pd
import pytest

from copilot.detectors import DETECTORS
from copilot.rules import ANALOGUE


@pytest.fixture
def minutes():
    index = pd.date_range("2020-02-01", periods=80, freq="min")
    signal = np.tile(np.linspace(-0.5, 0.5, 10), 8)
    frame = pd.DataFrame({name: signal.copy() for name in ANALOGUE}, index=index)
    frame["valid"] = True
    frame.loc[index[4], "valid"] = False
    frame.loc[index[5], ANALOGUE] = np.nan
    frame.loc[index[5], "valid"] = False
    learn = pd.Series(index < index[10], index=index)
    return frame, learn


@pytest.mark.parametrize("name", ["oil", "duty", "pca", "forest"])
def test_scores(minutes, name):
    frame, learn = minutes
    detector = DETECTORS[name]
    original = detector(frame, learn)
    assert original.index.equals(frame.index)
    assert original.isna().equals(~frame["valid"])
    pd.testing.assert_series_equal(original, detector(frame, learn), check_exact=True)

    changed = frame.copy()
    changed.loc[frame.index[4], ANALOGUE] = 1000.0
    changed.loc[frame.index[38], ANALOGUE] = 100.0
    changed.loc[frame.index[38], "TP2"] = -100.0
    scores = detector(changed, learn)
    assert scores.iloc[38] > original.iloc[38]
    pd.testing.assert_series_equal(scores.iloc[:38], original.iloc[:38])
    after = 68 if name == "duty" else 39
    pd.testing.assert_series_equal(scores.iloc[after:], original.iloc[after:])

    changed = frame.copy()
    changed.loc[frame.index[8], ANALOGUE] = 500.0
    pd.testing.assert_series_equal(original.iloc[:8], detector(changed, learn).iloc[:8])


def test_duty_counts_valid_minutes_in_trailing_window(minutes):
    frame, learn = minutes
    frame["Motor_current"] = 1.0
    frame.loc[frame.index[[0, 4, 29]], "Motor_current"] = 1.01
    scores = DETECTORS["duty"](frame, learn)
    assert scores.iloc[0] == 1
    assert scores.iloc[29] == pytest.approx(2 / 28)
    assert scores.iloc[30] == pytest.approx(1 / 28)
    assert scores.iloc[59] == 0
