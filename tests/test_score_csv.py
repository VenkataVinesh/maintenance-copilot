import json
from pathlib import Path

import pandas as pd
import pytest

from copilot import cli, score


def test_score_matches_study(capsys):
    examples = Path(__file__).parents[1] / "examples"
    cli.main(["score", str(examples / "made-up-alarms.csv"), str(examples / "made-up-failures.csv")])
    minutes = pd.date_range("2020-01-01", periods=2880, freq="min")
    alarm = pd.Series(False, index=minutes)
    alarm.iloc[[10, 2460, 2523]] = True
    valid = pd.Series(True, index=minutes)
    valid.iloc[15] = False
    expected = score.evaluate(alarm, valid, {"Made-up leak": (minutes[2520], minutes[2530])})
    assert json.loads(capsys.readouterr().out) == json.loads(json.dumps(expected))


@pytest.mark.parametrize("change, message", [
    (("alarm", "value"), "missing columns"),
    (("name", "label"), "missing columns"),
    (("00:01,1", "00:00,1"), "repeats"),
    (("00:00,0", "00:02,0"), "order"),
    (("00:01,1", "00:02,1"), "gaps"),
    (("00:01\n", "00:02\n"), "outside"),
    (("00:00,2020", "00:02,2020"), "before"),
    (("00:01,1", "00:01,2"), "0, 1 or empty"),
])
def test_bad_input(tmp_path, capsys, change, message):
    alarms = tmp_path / "alarms.csv"
    failures = tmp_path / "failures.csv"
    alarms.write_text("time,alarm\n2020-01-01 00:00,0\n2020-01-01 00:01,1\n".replace(*change))
    failures.write_text("name,start,end\nleak,2020-01-01 00:00,2020-01-01 00:01\n".replace(*change))
    with pytest.raises(SystemExit) as error:
        cli.main(["score", str(alarms), str(failures)])
    assert error.value.code != 0
    output = capsys.readouterr()
    assert not output.out
    assert message in output.err
    assert len(output.err.splitlines()) == 1
