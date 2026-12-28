"""Synthetic signals checking delay and gap behaviour of the 30-minute median in copilot.score.smooth."""

import pandas as pd

from copilot.score import smooth

T0 = pd.Timestamp("2020-01-01")


def series(values: list[float]) -> pd.Series:
    return pd.Series(values, index=pd.date_range(T0, periods=len(values), freq="min"), dtype=float)


def all_valid(n: int) -> pd.Series:
    return pd.Series(True, index=pd.date_range(T0, periods=n, freq="min"))


def test_clean_step_delays_median_by_about_15_minutes():
    # Synthetic step: 30 steady minutes at 0.0 (indices 0..29), then 30 minutes at 10.0 (indices 30..59).
    result = smooth(series([0.0] * 30 + [10.0] * 30), all_valid(60))

    # A 30-minute trailing window holds 30 valid values, so the median is the mean of the 15th and 16th
    # sorted values. Up through minute 43 (window 14..43), there are at least 16 zeros and at most 14 tens,
    # so both middle values are 0.0.
    assert (result.iloc[:44] == 0.0).all()

    # At minute 44 (14 minutes after the step starts, window 15..44), there are 15 zeros and 15 tens.
    # The 15th sorted value is 0.0 and the 16th is 10.0, giving (0.0 + 10.0) / 2 = 5.0.
    assert result.iloc[44] == 5.0

    # At minute 45 (15 minutes after the step starts, window 16..45), there are 14 zeros and 16 tens.
    # Both middle values are 10.0, so the median reaches 10.0 and stays at 10.0 through minute 59.
    assert (result.iloc[45:] == 10.0).all()


def test_one_minute_spike_in_steady_data_is_removed():
    # Synthetic steady signal: 61 valid minutes at 0.0 with a single spike to 100.0 at minute 30.
    values = [0.0] * 61
    values[30] = 100.0
    result = smooth(series(values), all_valid(61))

    # Minutes 0..29 and minute 60 see only 0.0. Minutes 30..59 each have 29 zeros and 1 hundred in the
    # 30-minute window, so the 15th and 16th sorted values are both 0.0 and the spike is removed completely.
    assert (result == 0.0).all()


def test_spike_in_first_minute_after_gap_known_weakness():
    # Known weakness of current smooth(): min_periods=1 lets the median rest on a single valid minute after
    # a gap of 29 or more invalid minutes, so a one-minute spike passes straight through.
    # Synthetic signal: minutes 0..29 valid at 0.0, minutes 30..58 invalid (29-minute gap, raw score 0.0),
    # minute 59 valid at 100.0, minutes 60..64 valid at 0.0.
    values = [0.0] * 65
    values[59] = 100.0
    valid = all_valid(65)
    valid.iloc[30:59] = False
    result = smooth(series(values), valid)

    # Minutes 0..29 see only valid zeros, so the median is 0.0.
    assert (result.iloc[:30] == 0.0).all()
    # Invalid gap minutes 30..58 are masked to NaN.
    assert result.iloc[30:59].isna().all()
    # At minute 59, window 30..59 holds 29 invalid minutes and only 1 valid value (100.0), so the median
    # rests on that single minute and returns 100.0.
    assert result.iloc[59] == 100.0
    # At minute 60, window 31..60 holds 2 valid values (100.0 and 0.0), so the median is (0.0 + 100.0) / 2 = 50.0.
    assert result.iloc[60] == 50.0
    # At minute 61, window 32..61 holds 3 valid values (100.0, 0.0, 0.0), so the median returns to 0.0 and
    # stays 0.0 as more valid zeros arrive at minutes 62..64.
    assert (result.iloc[61:] == 0.0).all()


def test_28_minute_gap_still_reaches_pre_gap_baseline():
    # Synthetic signal with a 28-minute gap (one minute shorter than the single-minute cutoff for a 30-minute
    # window): minutes 0..29 valid at 0.0, minutes 30..57 invalid, minute 58 valid at 100.0, 59..63 valid at 0.0.
    values = [0.0] * 64
    values[58] = 100.0
    valid = all_valid(64)
    valid.iloc[30:58] = False
    result = smooth(series(values), valid)

    # At minute 58, window 29..58 still includes valid minute 29 (0.0) alongside minute 58 (100.0), so the
    # median averages those 2 values to 50.0 instead of resting on 100.0.
    assert result.iloc[58] == 50.0
    # At minute 59, window 30..59 drops minute 29 and adds minute 59 (0.0), leaving 2 valid values (100.0, 0.0)
    # and a median of 50.0.
    assert result.iloc[59] == 50.0
    # At minute 60, window 31..60 holds 3 valid values (100.0, 0.0, 0.0), so the median returns to 0.0.
    assert (result.iloc[60:] == 0.0).all()
