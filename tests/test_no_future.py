"""No score or alarm may use a later reading. All readings here are simulated, none come from MetroPT.

The real steps run from raw readings to alarms: minute averages, invalid minutes, scaling, scores, smoothing
and the alarm level. Then every reading after a cut-off minute changes, and nothing up to it may move.
"""
from dataclasses import replace
from io import StringIO

import numpy as np
import pandas as pd
import pytest

from copilot import data, report, rules
from copilot.detectors import DETECTORS

MINUTE = pd.Timedelta(minutes=1)
STUDY = replace(
    rules.STUDIES["2020"],
    choose_from=pd.Timestamp("2020-01-02"),
    test_from=pd.Timestamp("2020-01-04"),
    failures={"simulated": (pd.Timestamp("2020-01-04 08:00"), pd.Timestamp("2020-01-04 09:00"))},
)
FAULT = slice("2020-01-04 06:00", "2020-01-04 07:59")
GAP = slice("2020-01-04 12:00", "2020-01-04 12:44")  # no readings
STUCK = slice("2020-01-04 16:00", "2020-01-04 17:29")  # every sensor repeats one value for 90 minutes
CUT_OFFS = {
    "while choosing the level": "2020-01-03 09:17",
    "inside the fault": "2020-01-04 06:50",
    "inside a data gap": "2020-01-04 12:20",
    "inside a stuck stretch": "2020-01-04 16:40",
    "ordinary minute": "2020-01-04 20:05",
}


def simulate(seed=0):
    """A reading every 20 seconds for four days. The motor runs 10 minutes in every 30."""
    index = pd.date_range("2020-01-01", "2020-01-04 23:59:40", freq="20s", name="timestamp")
    rng = np.random.default_rng(seed)
    minute = (index - index[0]) // MINUTE
    load = pd.Series(minute % 30 < 10, index=index).astype(float)
    load[FAULT] = 1.0
    readings = pd.DataFrame({name: 8 + load * (i + 1) / 4 for i, name in enumerate(rules.ANALOGUE)}, index=index)
    readings["Motor_current"] = 4 * load
    readings["Oil_temperature"] = 60 + 3 * np.sin(2 * np.pi * minute / 1440)
    readings += rng.normal(0, 0.05, readings.shape)
    readings.loc[FAULT] += 3
    readings.loc[FAULT, "Oil_temperature"] += 12
    readings.loc[STUCK] = readings.loc[STUCK].iloc[0].to_numpy()
    return readings.drop(readings.loc[GAP].index)


def outcome(readings, detectors=DETECTORS):
    """What `report.run` computes for each detector on its way to the results."""
    frame = data.minutes(StringIO(readings.to_csv()))
    seen = {"score": [], "smoothed": [], "alarm": []}

    def smooth(score, valid):
        seen["score"].append(score)
        seen["smoothed"].append(real_smooth(score, valid))
        return seen["smoothed"][-1]

    def evaluate(alarm, *rest):
        seen["alarm"].append(alarm.reindex(frame.index, fill_value=False))
        return {}

    real_smooth = report.smooth
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(report, "DETECTORS", detectors)
        patch.setattr(report, "smooth", smooth)
        patch.setattr(report, "evaluate", evaluate)
        report.run(frame, STUDY)
    return {
        name: pd.DataFrame({"valid": frame["valid"], **{key: parts[i] for key, parts in seen.items()}})
        for i, name in enumerate(detectors)
    }


def change_after(readings, cut_off, how):
    """Change every reading after the cut-off minute, which itself is complete."""
    changed = readings.copy()
    later = changed.index >= cut_off + MINUTE
    if how == "other values":
        changed.loc[later] = changed.loc[later] * -3 + 500
    else:
        changed.loc[later] = changed.loc[~later].iloc[-1].to_numpy() + 1  # stuck from here on
    return changed


def moved(before, after, cut_off):
    """Names of the detectors with any difference up to and including the cut-off."""
    return [name for name in before if not before[name].loc[:cut_off].equals(after[name].loc[:cut_off])]


@pytest.fixture(scope="module")
def readings():
    return simulate()


@pytest.fixture(scope="module")
def original(readings):
    return outcome(readings)


def test_the_simulated_series_has_what_the_cut_offs_need(original):
    for name, result in original.items():
        alarms = result.index[result["alarm"]]
        assert len(alarms), name
        assert pd.Timestamp(FAULT.start) <= alarms[0] <= pd.Timestamp(FAULT.stop), name
        assert not result.loc[GAP, "valid"].any()
        assert not result.loc[STUCK, "valid"].iloc[-1]


@pytest.mark.parametrize("how", ["other values", "stuck"])
@pytest.mark.parametrize("cut_off", CUT_OFFS.values(), ids=CUT_OFFS)
def test_later_readings_change_nothing_before(readings, original, cut_off, how):
    cut_off = pd.Timestamp(cut_off)
    after = outcome(change_after(readings, cut_off, how))
    assert moved(original, after, cut_off) == []
    assert moved(original, after, original["oil"].index[-1]) == list(DETECTORS)  # the change did reach them


@pytest.mark.parametrize("name", DETECTORS)
def test_later_readings_change_nothing_just_before_an_alarm(readings, original, name):
    cut_off = original[name]["alarm"].idxmax() - MINUTE
    after = outcome(change_after(readings, cut_off, "other values"), {name: DETECTORS[name]})
    assert moved({name: original[name]}, after, cut_off) == []


def centred(frame, learn):
    """Wrong on purpose: the average reaches 15 minutes ahead."""
    return frame["Oil_temperature"].rolling(31, center=True, min_periods=1).mean().where(frame["valid"])


def test_the_check_catches_a_centred_window(readings):
    detectors = {"oil": DETECTORS["oil"], "centred": centred}
    before = outcome(readings, detectors)
    cut_off = before["centred"]["alarm"].idxmax() - MINUTE
    after = outcome(change_after(readings, cut_off, "other values"), detectors)
    assert moved(before, after, cut_off) == ["centred"]
