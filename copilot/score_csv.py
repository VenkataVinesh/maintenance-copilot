"""Read minute alarms and failure windows for the study scorer."""
from pathlib import Path

import pandas as pd

from copilot import score


def _read(path: Path, columns: list[str]) -> pd.DataFrame:
    try:
        rows = pd.read_csv(path, dtype=str, na_filter=False, skip_blank_lines=False)
    except pd.errors.EmptyDataError:
        rows = pd.DataFrame()
    missing = [column for column in columns if column not in rows]
    if missing:
        raise ValueError(f"{path} is missing columns: {', '.join(missing)}")
    if rows.empty:
        raise ValueError(f"{path} needs at least one data row")
    return rows


def _times(column: pd.Series) -> pd.Series:
    times = pd.to_datetime(column, format="ISO8601", utc=True, errors="coerce")
    if times.isna().any():
        raise ValueError(f"each {column.name} must be an ISO timestamp")
    return times


def evaluate(alarms: Path, failures: Path) -> dict:
    readings = _read(alarms, ["time", "alarm"])
    times = _times(readings["time"])
    if not times.is_monotonic_increasing or not times.is_unique:
        raise ValueError("alarm times must be in increasing order without repeats")
    if not times.diff().iloc[1:].eq(pd.Timedelta(minutes=1)).all():
        raise ValueError("alarm times must be one minute apart without gaps")
    readings.index = times
    values = readings["alarm"]
    if not values.isin(["0", "1", ""]).all():
        raise ValueError("each alarm must be 0, 1 or empty")

    events = _read(failures, ["name", "start", "end"])
    names = events["name"]
    if names.str.strip().eq("").any() or not names.is_unique:
        raise ValueError("each failure needs a distinct nonempty name")
    starts, ends = _times(events["start"]), _times(events["end"])
    if (ends < starts).any():
        raise ValueError("a failure ends before its start")
    if (starts < times.iloc[0]).any() or (ends > times.iloc[-1]).any():
        raise ValueError("a failure falls outside the alarm data")
    windows = dict(zip(names, zip(starts, ends)))
    return score.evaluate(values.eq("1"), values.ne(""), windows)
