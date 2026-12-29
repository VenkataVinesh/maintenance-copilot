"""Readings of the MetroPT data sets and minute validity from protocol rule 2."""

from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from warnings import warn
from zipfile import ZipFile

import pandas as pd

from .rules import ANALOGUE, FROZEN, Study


def minutes(csv_path) -> pd.DataFrame:
    readings = pd.read_csv(csv_path, usecols=["timestamp", *ANALOGUE])
    readings["timestamp"] = pd.to_datetime(readings["timestamp"], format="ISO8601", errors="coerce")
    missing = readings.isna().any(axis=1)
    if missing.any():
        row = missing.idxmax()
        column = readings.loc[row].isna().idxmax()
        raise ValueError(f"data row {row + 1}: missing or invalid {column}")
    duplicate = readings["timestamp"].duplicated()
    if duplicate.any():
        warn(
            f"data row {duplicate.idxmax() + 1}: duplicate timestamp, "
            "all readings included in the minute average under protocol rule 1",
            stacklevel=2,
        )
    groups = readings.resample("min", on="timestamp")
    result = groups.mean()
    analogue = result[ANALOGUE]
    # Missing averages compare unequal, starting a new run on both sides of a gap.
    run = analogue.ne(analogue.shift()).any(axis=1).cumsum()
    length = run.groupby(run).transform("size")
    result["valid"] = groups.size().gt(0) & length.lt(FROZEN)
    return result


def download(study: Study, folder) -> Path:
    """The study's CSV file, fetched once. A broken download is never mistaken for a finished one."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / study.file
    if target.is_file():
        return target

    with TemporaryDirectory(dir=folder) as temp:
        fetched, partial = Path(temp) / "fetched", Path(temp) / "readings.csv"
        with urlopen(study.url, timeout=60) as response, fetched.open("wb") as out:
            copyfileobj(response, out)
            size = response.headers.get("Content-Length")
        if size and fetched.stat().st_size != int(size):
            raise OSError("the download stopped early")
        if study.url.endswith(".zip"):
            with ZipFile(fetched) as dataset:
                (member,) = [name for name in dataset.namelist() if name.lower().endswith(".csv")]
                with dataset.open(member) as source, partial.open("wb") as out:
                    copyfileobj(source, out)
        else:
            fetched.replace(partial)
        partial.replace(target)
    return target
