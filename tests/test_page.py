import json

import numpy as np
import pandas as pd

from copilot import data, page, report, rules


def test_page_holds_both_studies(tmp_path, monkeypatch):
    frames = {}
    for year, study in rules.STUDIES.items():
        days = [study.choose_from - pd.Timedelta(days=1), max(end for _, end in study.failures.values())]
        index = pd.date_range(*days, freq="min")
        frame = pd.DataFrame({name: np.sin(np.arange(len(index)) / 50) for name in rules.ANALOGUE}, index=index)
        frame["valid"] = True
        start = study.failures[list(study.failures)[1]][0]
        frame.loc[start : start + pd.Timedelta(hours=2), "Oil_temperature"] = 9.0
        frame.iloc[5000:6000, frame.columns.get_loc("valid")] = False
        frames[study.file] = frame
        monkeypatch.setattr(report, "DETECTORS", {"oil": report.DETECTORS["oil"]})
        name = "results" if year == "2020" else f"results-{year}"
        report.write({"data_sha256": "x", **report.run(frame, study)}, tmp_path, study, name)
    monkeypatch.setattr(data, "download", lambda study, folder: study.file)
    monkeypatch.setattr(data, "minutes", frames.get)

    page.write(tmp_path, tmp_path, tmp_path / "site" / "index.html")
    text = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    views = json.loads(text.split("const D=")[1].split(";\n")[0])
    assert list(views) == ["2020", "2022"] and "/*DATA*/" not in text
    for year, study in rules.STUDIES.items():
        name = list(study.failures)[1]
        assert views[year]["detectors"]["oil"]["delay_minutes"][name] is not None
        assert any(first <= study.failures[name][1].isoformat() and last >= study.failures[name][0].isoformat()
                   for first, last in views[year]["alarms"])
        assert None in views[year]["oil"] and max(v for v in views[year]["oil"] if v) == 9.0
        assert set(views[year]["closer"]) == set(study.failures)
