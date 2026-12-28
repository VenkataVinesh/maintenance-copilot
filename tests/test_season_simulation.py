import pandas as pd

from copilot.score import WEEK, choose_level, smooth
from copilot.season_simulation import ASSUMED_NOISE_SD_C, RISES_C, simulate, temperatures


def test_seed_repeats_every_alarm():
    for sd in ASSUMED_NOISE_SD_C:
        first = simulate(7, sd)
        second = simulate(7, sd)
        for rise in RISES_C:
            pd.testing.assert_series_equal(first[rise], second[rise])


def test_zero_rise_matches_unshifted_signal():
    for sd in ASSUMED_NOISE_SD_C:
        oil = temperatures(3, sd)
        valid = pd.Series(True, index=oil.index)
        score = smooth(oil, valid)
        level = choose_level(score.iloc[:WEEK], valid.iloc[:WEEK])
        expected = score.iloc[WEEK:] > level
        pd.testing.assert_series_equal(simulate(3, sd)[0], expected)


def test_time_in_alarm_increases_with_rise():
    for sd in ASSUMED_NOISE_SD_C:
        alarms = simulate(7, sd)
        shares = [alarms[rise].mean() for rise in sorted(RISES_C)]
        assert shares == sorted(shares)
        assert alarms[4].mean() > alarms[0].mean()
