"""One web page that shows what the alarms did on the real data."""
import json
from pathlib import Path

import pandas as pd

from copilot import data, rules
from copilot.score import episodes, smooth

TEMPLATE = Path(__file__).with_name("page.html")
AROUND = pd.Timedelta(hours=36)


def _numbers(series: pd.Series, digits: int = 1) -> list[float | None]:
    return [None if pd.isna(value) else round(float(value), digits) for value in series]


def view(frame: pd.DataFrame, study: rules.Study, results: dict) -> dict:
    """What the page draws for one study: the oil rule, hour by hour, and a closer look at each failure."""
    level = results["detectors"]["oil"]["level"]
    oil = smooth(frame["Oil_temperature"], frame["valid"])
    test = oil[oil.index >= study.test_from]
    hourly = oil.resample("h").max()  # the highest value, so that no alarm is hidden
    closer = {}
    for name, (start, end) in study.failures.items():
        part = frame.loc[start - AROUND : end + AROUND].where(frame["valid"])
        few = part[["Oil_temperature", "Motor_current", "Reservoirs"]].resample("10min").mean()
        closer[name] = {
            "from": few.index[0].isoformat(),
            **{column: _numbers(few[column], 2) for column in few},
            "smooth": _numbers(oil.loc[few.index[0] : end + AROUND].resample("10min").max()),
        }
    return {
        "from": hourly.index[0].isoformat(),
        "oil": _numbers(hourly),
        "level": level,
        "choose_from": study.choose_from.isoformat(),
        "test_from": study.test_from.isoformat(),
        "failures": {name: [start.isoformat(), end.isoformat()] for name, (start, end) in study.failures.items()},
        "alarms": [[first.isoformat(), last.isoformat()] for first, last in episodes(test > level)],
        "detectors": results["detectors"],
        "closer": closer,
    }


def write(data_folder: Path, results_folder: Path, target: Path) -> None:
    views = {}
    for year, study in rules.STUDIES.items():
        name = "results" if year == "2020" else f"results-{year}"
        results = json.loads((results_folder / f"{name}.json").read_text(encoding="utf-8"))
        views[year] = view(data.minutes(data.download(study, data_folder)), study, results)
    text = json.dumps(views, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(TEMPLATE.read_text(encoding="utf-8").replace("/*DATA*/null", text), encoding="utf-8")
