import pandas as pd

from copilot.score import choose_level, episodes


def test_choose_level_rejects_a_low_level_that_merges_episodes():
    # One synthetic week of valid minutes allows one episode.
    index = pd.date_range("2020-01-01", periods=7 * 24 * 60, freq="min")
    valid = pd.Series(True, index=index)
    score = pd.Series(0.0, index=index)
    score.iloc[:121] = 1
    score.iloc[0] = 3
    score.iloc[120] = 2

    # Level 0 merges minutes 0 through 120 into one continuous episode.
    # Level 1 leaves two peaks 120 minutes apart, hence two episodes.
    # Level 2 leaves only minute 0. Level 3 leaves no alarms.
    assert [len(episodes(score > level)) for level in range(4)] == [1, 2, 1, 0]

    # Level 0 fits on its own, but level 1 exceeds the budget.
    assert choose_level(score, valid) == 2
