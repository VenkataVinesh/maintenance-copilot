import numpy as np
import pandas as pd
import pytest

from copilot import rules
from copilot.score import choose_level, episodes, evaluate, smooth

T0 = pd.Timestamp("2020-01-01")
DAY = 1440
N = 28 * DAY  # four weeks
A = 9 * DAY  # start of failure A; its warning window opens at 8 * DAY
B = 19 * DAY
HALF_DAY = 720


def at(minute):
    return T0 + pd.Timedelta(minutes=minute)


FAILURES = {"A": (at(A), at(A + HALF_DAY)), "B": (at(B), at(B + HALF_DAY))}


def series(values):
    return pd.Series(values, index=pd.date_range(T0, periods=len(values), freq="min"))


def flags(n, *on):
    values = np.zeros(n, dtype=bool)
    values[list(on)] = True
    return series(values)


def all_valid(n=N):
    return series(np.ones(n, dtype=bool))


def run(*on, valid=None):
    return evaluate(flags(N, *on), all_valid() if valid is None else valid, FAILURES)


# smooth


def test_smooth_uses_the_last_30_minutes():
    result = smooth(series(np.arange(40.0)), all_valid(40))
    assert result.iloc[0] == 0
    assert result.iloc[2] == 1  # 0, 1, 2
    assert result.iloc[29] == 14.5  # 0..29
    assert result.iloc[39] == 24.5  # 10..39


def test_smooth_leaves_out_invalid_minutes():
    result = smooth(series([1.0, 1000.0, 3.0, 8.0]), series([True, False, True, True]))
    assert result.iloc[0] == 1
    assert np.isnan(result.iloc[1])
    assert result.iloc[2] == 2  # 1, 3
    assert result.iloc[3] == 3  # 1, 3, 8


# episodes


def test_episodes_join_below_60_minutes():
    # 0 and 59 are 59 apart: one episode. 59 and 119 are 60 apart: a new one.
    assert episodes(flags(200, 0, 59, 119)) == [(at(0), at(59)), (at(119), at(119))]


def test_episodes_without_alarm():
    assert episodes(flags(200)) == []


# choose_level


def peaks():
    """A plateau of 2 with three peaks 80 minutes apart, on a quiet 14 days: two episodes allowed.

    Level 7: none. Level 6: one episode. Level 5: two. Level 2: three. Level 0: the plateau, one again.
    """
    values = np.zeros(14 * DAY)
    values[:201] = 2
    values[[10, 90, 170]] = [5, 6, 7]
    return series(values)


def test_level_is_not_fooled_when_a_lower_one_fits_again():
    score = peaks()
    assert [len(episodes(score > level)) for level in (7, 6, 5, 2, 0)] == [0, 1, 2, 3, 1]
    assert choose_level(score, all_valid(14 * DAY)) == 5


def test_level_counts_only_watched_time_and_valid_scores():
    score, valid = peaks(), all_valid(14 * DAY)
    score.iloc[5000], valid.iloc[5000] = 100, False
    # One minute short of 14 days: only one episode fits, and the 100 is no score to choose from.
    assert choose_level(score, valid) == 6


def test_level_takes_equal_scores_together():
    score = peaks()
    score.iloc[[10, 90, 170]] = 5  # level 5: none, level 2: three at once
    assert choose_level(score, all_valid(14 * DAY)) == 5


def test_level_matches_trying_every_level():
    rng = np.random.default_rng(1)
    for _ in range(5):
        n = 21 * DAY
        score = series(np.round(np.cumsum(rng.normal(size=n)) / 10))
        valid = series(rng.random(n) > 0.1)
        allowed = valid.sum() / (7 * DAY)
        expected = None
        for level in sorted(score[valid].unique(), reverse=True):
            if len(episodes((score > level) & valid)) > allowed:
                break
            expected = level
        assert choose_level(score, valid) == expected


def test_level_needs_a_valid_minute():
    with pytest.raises(ValueError):
        choose_level(series([1.0, 2.0]), series([False, False]))


# evaluate


def test_always_on():
    result = run(*range(N))
    assert (result["early"], result["noticed"], result["of"]) == (2, 2, 2)
    assert result["early_interval"] == pytest.approx((0.025**0.5, 1))
    assert result["false_per_week"] == 0  # one episode, and it touches a window
    assert result["alarm_share"] == 1
    assert result["lead_minutes"] == {"A": DAY, "B": DAY}
    assert result["luck"] == 1  # sliding changes nothing


def test_never_fires():
    result = run()
    assert (result["early"], result["noticed"], result["of"]) == (0, 0, 2)
    assert result["early_interval"] == pytest.approx((0, 1 - 0.025**0.5))
    assert result["false_per_week"] == 0
    assert result["false_interval"] == pytest.approx((0, -np.log(0.025) / 4))  # four weeks
    assert result["alarm_share"] == 0
    assert result["lead_minutes"] == {"A": None, "B": None}
    assert result["luck"] == 1


def test_episode_reaching_into_a_window_is_not_false():
    opens = A - DAY
    result = run(opens - 30, opens + 20)  # 50 minutes apart: one episode
    assert result["false_per_week"] == 0
    assert result["early"] == 1
    assert result["lead_minutes"] == {"A": DAY - 20, "B": None}  # the minute before the window is no warning


def test_episode_ending_just_before_a_window_is_false():
    result = run(A - DAY - 1)
    assert result["false_per_week"] == 0.25  # one in four weeks
    assert result["noticed"] == 0


def test_false_episodes_and_their_interval():
    result = run(100, 130, 5000)  # two episodes in four weeks
    assert result["false_per_week"] == 0.5
    # Exact Poisson interval for a count of 2, from printed tables: 0.2422 to 7.2247.
    assert result["false_interval"] == pytest.approx((0.2422 / 4, 7.2247 / 4), abs=1e-4)
    assert result["alarm_share"] == 3 / N


def test_edges_of_early_and_noticed():
    last_minute_before = run(A - 1)
    assert (last_minute_before["early"], last_minute_before["lead_minutes"]["A"]) == (1, 1)
    for minute in (A, A + HALF_DAY):  # first and last minute of the failure
        result = run(minute)
        assert (result["early"], result["noticed"], result["false_per_week"]) == (0, 1, 0)
        assert result["lead_minutes"]["A"] is None
    after = run(A + HALF_DAY + 1)
    assert (after["noticed"], after["false_per_week"]) == (0, 0.25)


def test_alarm_in_an_invalid_minute_is_ignored():
    valid = all_valid()
    valid.iloc[A - 100] = False
    valid.iloc[: 7 * DAY] = False
    valid.iloc[-1] = True
    result = run(A - 100, 50, valid=valid)
    assert (result["early"], result["noticed"], result["alarm_share"]) == (0, 0, 0)
    assert result["false_per_week"] == 0
    # Lead time starts at the first valid alarm minute; only watched time is in the denominators.
    result = run(A - 100, A - 40, 8 * DAY - 200, valid=valid)
    watched = 21 * DAY - 1
    assert result["lead_minutes"]["A"] == 40
    assert result["alarm_share"] == 2 / watched
    assert result["false_per_week"] == pytest.approx(7 * DAY / watched)


def test_interval_for_three_of_four():
    failures = {str(day): (at(day * DAY), at(day * DAY + 60)) for day in (5, 10, 15, 20)}
    alarm = flags(N, *(day * DAY - 10 for day in (5, 10, 15)))
    result = evaluate(alarm, all_valid(), failures)
    assert (result["early"], result["of"]) == (3, 4)
    assert result["early_interval"] == pytest.approx((0.1941, 0.9937), abs=1e-4)  # printed tables


def test_luck_by_hand():
    one = {"A": FAILURES["A"]}
    # One alarm minute in the only window: any slide of 24 hours or more, either way, takes it out.
    assert evaluate(flags(N, A - 700), all_valid(), one)["luck"] == 0
    # An alarm every 12 hours has two minutes in every window, wherever it slides.
    assert evaluate(flags(N, *range(0, N, HALF_DAY)), all_valid(), one)["luck"] == 1


def test_luck_matches_sliding_one_by_one():
    rng = np.random.default_rng(2)
    valid = series(rng.random(N) > 0.3)
    alarm = flags(N, A - 300, B - 300, *rng.integers(0, N, size=25))
    result = evaluate(alarm, valid, FAILURES, seed=3)
    shifts = np.random.default_rng(3).integers(DAY, N - DAY, size=rules.SHIFTS, endpoint=True)
    as_good = 0
    for shift in shifts:
        slid = np.roll((alarm & valid).to_numpy(), shift) & valid.to_numpy()
        as_good += sum(slid[start - DAY : start].any() for start in (A, B)) >= result["early"]
    assert result["early"] > 0
    assert 0 < result["luck"] < 1
    assert result["luck"] == as_good / rules.SHIFTS


def test_real_failures_are_the_default():
    index = pd.date_range(rules.TEST_FROM, "2020-08-31 23:59", freq="min")
    valid = pd.Series(True, index=index)
    alarm = pd.Series(False, index=index)
    alarm[pd.Timestamp("2020-06-05 08:00")] = True
    result = evaluate(alarm, valid)
    assert (result["early"], result["noticed"], result["of"]) == (1, 1, 4)
    assert result["lead_minutes"] == {"F1": None, "F2": None, "F3": 120, "F4": None}


def test_evaluate_rejects_bad_input():
    with pytest.raises(ValueError):
        evaluate(flags(N), all_valid(N - 1), FAILURES)
    with pytest.raises(ValueError):
        evaluate(flags(N), flags(N), FAILURES)


# no later minutes


def test_nothing_uses_later_minutes():
    rng = np.random.default_rng(4)
    n, chosen = 21 * DAY, 14 * DAY  # the level is chosen on the first 14 days
    score = series(np.cumsum(rng.normal(size=n)))
    valid = series(rng.random(n) > 0.1)

    def alarms(score, valid):
        smoothed = smooth(score, valid)
        level = choose_level(smoothed.iloc[:chosen], valid.iloc[:chosen])
        return smoothed, level, smoothed > level

    smoothed, level, alarm = alarms(score, valid)
    for now in (chosen, chosen + 1, chosen + 777, n - 1):
        other_score, other_valid = score.copy(), valid.copy()
        other_score.iloc[now:] = 1e6
        other_valid.iloc[now:] = ~valid.iloc[now:]
        other_smoothed, other_level, other_alarm = alarms(other_score, other_valid)
        pd.testing.assert_series_equal(other_smoothed.iloc[:now], smoothed.iloc[:now])
        assert other_level == level
        pd.testing.assert_series_equal(other_alarm.iloc[:now], alarm.iloc[:now])


def test_later_alarms_do_not_move_earlier_episodes():
    alarm = flags(1000, 10, 40, 300, 330, 700)
    until_300 = episodes(alarm.iloc[:301])
    assert until_300 == [(at(10), at(40)), (at(300), at(300))]
    # Later minutes can only lengthen the last episode or add new ones.
    assert episodes(alarm) == [(at(10), at(40)), (at(300), at(330)), (at(700), at(700))]


def test_delay_and_luck_for_noticed_failures():
    index = pd.date_range("2020-01-01", periods=20 * 24 * 60, freq="min")
    valid = pd.Series(True, index=index)
    start, end = pd.Timestamp("2020-01-10 00:00"), pd.Timestamp("2020-01-10 05:00")
    failures = {"late": (start, end), "missed": (pd.Timestamp("2020-01-15"), pd.Timestamp("2020-01-15 01:00"))}
    alarm = pd.Series(False, index=index)
    alarm[start + pd.Timedelta(minutes=90)] = True
    result = evaluate(alarm, valid, failures)
    assert (result["early"], result["noticed"]) == (0, 1)
    assert result["delay_minutes"] == {"late": 90, "missed": None}
    # Slides move at least 24 h either way, so they reach 25 h of "missed" and 1.5 h of "late" out of 432 h: 6%.
    assert 0.04 < result["luck_noticed"] < 0.085

    alarm[start - pd.Timedelta(minutes=5): start] = True
    assert evaluate(alarm, valid, failures)["delay_minutes"]["late"] == 0


@pytest.mark.parametrize("minute", [0, 1, 120])
def test_synthetic_smooth_rejects_broken_minute_sequence(minute):
    score = pd.Series([10.0, 10.0, 0.0], index=[at(0), at(1), at(minute)])
    with pytest.raises(ValueError, match="row 3"):
        smooth(score, pd.Series(True, index=score.index))
