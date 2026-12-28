"""Minute averages from synthetic motor current readings."""

import pandas as pd
import pytest

from copilot import data


def load(frame, tmp_path):
    path = tmp_path / "readings.csv"
    frame.to_csv(path, index=False)
    return data.minutes(path)


def test_minute_averages(tmp_path):
    seconds = [58, 59, 60, 90, *range(180, 240)]
    frame = pd.DataFrame(0, index=seconds, columns=data.ANALOGUE)
    frame["timestamp"] = pd.Timestamp("2020-01-01") + pd.to_timedelta(seconds, unit="s")
    frame["Motor_current"] = [2, 4, 8, 12] + [7] * 10 + [0] * 50

    result = load(frame, tmp_path)
    expected = pd.date_range("2020-01-01", periods=4, freq="min")
    assert result.index.equals(expected)
    current = result["Motor_current"]
    assert current.iloc[0] == 3
    assert current.iloc[1] == 10
    assert pd.isna(current.iloc[2])
    assert not result.valid.iloc[2]
    assert current.iloc[3] == pytest.approx(70 / 60)

    frame.loc[60, "Motor_current"] = 16
    changed = load(frame, tmp_path)
    assert changed.loc[expected[1], "Motor_current"] == 14
    pd.testing.assert_frame_equal(
        changed[data.ANALOGUE].drop(expected[1]),
        result[data.ANALOGUE].drop(expected[1]),
    )
