"""MetroPT-3 readings and minute validity from protocol rule 2."""

from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

import pandas as pd

from .rules import ANALOGUE, FROZEN

URL = "https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip"
SENSORS = ANALOGUE + [
    "COMP", "DV_eletric", "Towers", "MPG", "LPS", "Pressure_switch", "Oil_level", "Caudal_impulses",
]


def minutes(csv_path) -> pd.DataFrame:
    readings = pd.read_csv(csv_path, usecols=["timestamp", *SENSORS])
    readings["timestamp"] = pd.to_datetime(readings["timestamp"], format="ISO8601")
    groups = readings.resample("min", on="timestamp")
    result = groups.mean()
    analogue = result[ANALOGUE]
    # Missing averages compare unequal, starting a new run on both sides of a gap.
    run = analogue.ne(analogue.shift()).any(axis=1).cumsum()
    length = run.groupby(run).transform("size")
    result["valid"] = groups.size().gt(0) & length.lt(FROZEN)
    return result


def download(folder) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "MetroPT3(AirCompressor).csv"
    if target.is_file() and not target.is_symlink():
        return target

    with TemporaryDirectory(dir=folder) as temp:
        archive = Path(temp) / "dataset.zip"
        partial = Path(temp) / "readings.csv"
        with urlopen(URL, timeout=60) as response, archive.open("wb") as out:
            copyfileobj(response, out)
        with ZipFile(archive) as dataset:
            (member,) = [name for name in dataset.namelist() if name.lower().endswith(".csv")]
            with dataset.open(member) as source, partial.open("wb") as out:
                copyfileobj(source, out)
        partial.replace(target)
    return target
