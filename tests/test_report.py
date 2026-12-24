"""The report and the command line, on made-up data and without network."""
import hashlib
import json
import re

import numpy as np
import pandas as pd
import pytest

from copilot import cli, data, report, rules
from copilot.detectors import DETECTORS

# Only these days have readings, which keeps the test quick. Eight days to choose a level allow one episode.
DAYS = pd.DatetimeIndex([
    "2020-02-29", *pd.date_range("2020-03-02", periods=8), "2020-04-17", "2020-05-29", "2020-06-04", "2020-07-15",
])
SPIKE = slice("2020-07-15 08:00", "2020-07-15 09:59")  # hot oil before F4, which starts at 14:30
MINUTE = pd.Timedelta(minutes=1)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise OSError("no network in tests")

    monkeypatch.setattr(data, "urlopen", refuse)


@pytest.fixture
def frame():
    index = pd.date_range("2020-02-29", "2020-07-16 23:59", freq="min")
    rng = np.random.default_rng(0)
    frame = pd.DataFrame(rng.normal(1, 0.1, (len(index), len(rules.ANALOGUE))), index=index, columns=rules.ANALOGUE)
    frame["Oil_temperature"] += 60
    frame.loc[index >= rules.TEST_FROM, "Oil_temperature"] -= 10
    frame.loc[SPIKE, "Oil_temperature"] = 100
    frame["valid"] = index.normalize().isin(DAYS)
    return frame


def only(monkeypatch, *names):
    monkeypatch.setattr(report, "DETECTORS", {name: DETECTORS[name] for name in names})


# the split


def test_levels_do_not_depend_on_the_test_period(frame):
    changed = frame.copy()
    test = changed.index >= rules.TEST_FROM
    changed.loc[test, rules.ANALOGUE] = changed.loc[test, rules.ANALOGUE] * -7 + 500
    changed.loc[test, "valid"] = changed.index[test].normalize() == pd.Timestamp("2020-04-11")
    before, after = report.run(frame)["detectors"], report.run(changed)["detectors"]
    assert list(before) == list(DETECTORS)
    assert before != after
    for name in DETECTORS:
        assert before[name]["level"] == after[name]["level"]


def test_alarms_before_the_test_period_do_not_count(frame, monkeypatch):
    only(monkeypatch, "oil")
    frame.loc[SPIKE, "Oil_temperature"] = 50
    frame.loc["2020-03-05 08:00":"2020-03-05 09:59", "Oil_temperature"] = 100
    result = report.run(frame)["detectors"]["oil"]
    assert result["level"] < 100  # so the hot hours in the choosing period are above the level
    assert (result["noticed"], result["false_per_week"], result["alarm_share"]) == (0, 0, 0)


def test_each_step_gets_exactly_its_own_period(frame, monkeypatch):
    only(monkeypatch, "oil")
    seen = {}

    def spy(name):
        real = getattr(report, name)

        def wrapped(series, valid, *rest):
            seen[name] = [(part.index[0], part.index[-1]) for part in (series, valid)]
            return real(series, valid, *rest)

        monkeypatch.setattr(report, name, wrapped)

    spy("choose_level")
    spy("evaluate")
    report.run(frame)
    assert seen["choose_level"] == [(rules.CHOOSE_FROM, rules.TEST_FROM - MINUTE)] * 2
    assert seen["evaluate"] == [(rules.TEST_FROM, frame.index[-1])] * 2


# run


def test_invalid_share_of_each_period(frame, monkeypatch):
    only(monkeypatch, "oil")
    shares = report.run(frame)["invalid_share"]
    # 1 of 1 day, 8 of 41 days and 4 of 97 days have readings.
    assert shares == pytest.approx({"learn": 0, "choose": 33 / 41, "test": 93 / 97})


@pytest.mark.parametrize("rows", [slice("2020-03-01", None), slice(None, "2020-07-14")])
def test_data_must_cover_all_periods(frame, rows):
    with pytest.raises(ValueError, match="data must start"):
        report.run(frame.loc[rows])


def test_needs_a_valid_minute_to_learn_from(frame):
    frame.loc[frame.index < rules.CHOOSE_FROM, "valid"] = False
    with pytest.raises(ValueError, match="learn from"):
        report.run(frame)


# render


def result(early, luck, false=0.5, share=0.0123, leads=(None, None, 125, None)):
    return {
        "level": 61.23456789, "early": early, "noticed": max(early, 2), "of": 4,
        "early_interval": (0.0063, 0.8059), "false_per_week": false, "false_interval": (0.1, 1.234),
        "alarm_share": share, "lead_minutes": dict(zip(rules.FAILURES, leads)), "luck": luck,
        "delay_minutes": dict(zip(rules.FAILURES, (603, None, 0, 14))), "luck_noticed": 0.009,
    }


def results(**detectors):
    return {
        "data_sha256": "abc123",
        "invalid_share": {"learn": 0.0, "choose": 0.25, "test": 0.00001},
        "detectors": detectors,
    }


def test_tables_and_facts():
    text = report.render(results(oil=result(1, 0.312)))
    assert "| `oil` | 1 of 4 (1% to 81%) | 2 of 4 | 0.50 (0.10 to 1.23) | 1.23% | 312 of 1,000 |" in text
    assert "| Detector | F1 | F2 | F3 | F4 |" in text
    assert "| `oil` | none | none | 2 h 05 min | none |" in text
    assert "- Learn normal behaviour: 0.00%\n- Choose alarm levels: 25.00%\n- Test: under 0.01%\n" in text
    assert "- `oil`: 61.2346\n" in text
    assert "SHA-256: `abc123`" in text


def test_text_follows_from_the_numbers():
    text = report.render(results(
        oil=result(1, 0.312, false=1.0), duty=result(0, 1.0, false=1.01), pca=result(1, 0.2), forest=result(2, 0.1),
    ))
    line = {name: next(x for x in text.splitlines() if x.startswith(f"- `{name}` warned")) for name in DETECTORS}
    assert "312 of 1,000 slides did at least as well" in line["oil"]
    assert "is not more than the 1 alarm episode" in line["oil"]
    assert "the luck check says nothing" in line["duty"]
    assert "is more than the 1 alarm episode" in line["duty"]
    assert "- `pca`, a larger model, warned early for 1 of 4, not more than the best simple detector (1 of 4). " \
        "By the rules it is not kept." in text
    assert "- `forest`, a larger model, warned early for 2 of 4, more than the best simple detector (1 of 4)." in text


def test_longest_lead_time_is_explained_only_when_it_happens():
    note = "24 h 00 min is the longest lead time counted"
    assert note not in report.render(results(oil=result(1, 0.3)))
    assert note in report.render(results(oil=result(1, 0.3, leads=(1440, None, None, None))))


@pytest.mark.parametrize("early, luck", [(0, 1.0), (4, 0.0)])
def test_no_praise(early, luck):
    leads = (600,) * 4 if early else (None,) * 4
    text = report.render(results(**{name: result(early, luck, 0.0, 0.001, leads) for name in DETECTORS}))
    praise = r"\b(good|great|excellent|impressive|strong|success\w*|reliabl\w*|accura\w*|perfect\w*|promising|robust)\b"
    found = re.findall(praise, text.lower().replace("at least as good", ""))
    assert found == []


# command line


def test_command_test(frame, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "downloads"
    folder.mkdir()
    path = folder / "MetroPT3(AirCompressor).csv"
    frame.loc[frame["valid"], rules.ANALOGUE].to_csv(path, index_label="timestamp")

    cli.main(["test", "--data", str(folder)])

    assert sorted(p.name for p in (tmp_path / "results").iterdir()) == ["RESULTS.md", "results.json"]
    written = json.loads((tmp_path / "results/results.json").read_text())
    assert written["data_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert list(written["detectors"]) == list(DETECTORS)
    oil = written["detectors"]["oil"]
    assert (oil["early"], oil["noticed"], oil["false_per_week"]) == (1, 1, 0)
    # The median of 30 minutes crosses the level with the 15th hot minute, 08:14.
    assert oil["lead_minutes"] == {"F1": None, "F2": None, "F3": None, "F4": 376}
    assert (tmp_path / "results/RESULTS.md").read_text() == report.render(written)
    assert "RESULTS.md" in capsys.readouterr().out


def test_command_test_without_data_or_network(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as stop:
        cli.main(["test"])
    assert stop.value.code == 1
    assert "could not get the data: no network in tests" in capsys.readouterr().err
    assert not (tmp_path / "results").exists()


def test_command_ask(tmp_path, capsys):
    (tmp_path / "guide.txt").write_text("Cover.\fAn air leak makes\nthe motor run longer. Check hoses.")
    cli.main(["ask", str(tmp_path), "Why does an air leak matter?"])
    assert capsys.readouterr().out == "\"An air leak makes\nthe motor run longer.\"\n  guide.txt, page 2\n\n"
    cli.main(["ask", str(tmp_path), "How do I calibrate the antenna?"])
    assert capsys.readouterr().out == "Not found in these documents.\n"


def test_command_ask_without_documents(tmp_path, capsys):
    for folder, message in ((tmp_path, "no .txt documents"), (tmp_path / "missing", "no such folder")):
        with pytest.raises(SystemExit) as stop:
            cli.main(["ask", str(folder), "air leak"])
        assert stop.value.code == 2
        assert message in capsys.readouterr().err


def test_each_study_has_its_own_periods_text_and_files(tmp_path):
    study = rules.STUDIES["2022"]
    first = min(start for start, _ in study.failures.values())
    assert study.choose_from < study.test_from <= first - rules.WARN
    index = pd.date_range("2022-01-30", "2022-06-03", freq="min")
    rng = np.random.default_rng(0)
    frame = pd.DataFrame({name: rng.normal(size=len(index)) for name in rules.ANALOGUE}, index=index)
    frame["valid"] = True
    start, end = study.failures["G2"]
    frame.loc[start:end, "Oil_temperature"] = 50.0
    results = {"data_sha256": "abc", **report.run(frame, study)}
    oil = results["detectors"]["oil"]
    assert oil["of"] == 3 and oil["delay_minutes"]["G2"] is not None
    report.write(results, tmp_path, study, "results-2022")
    text = (tmp_path / "RESULTS-2022.md").read_text(encoding="utf-8")
    assert "PROTOCOL-2022.md" in text and "one oil leak" in text and "F1" not in text
