from io import BytesIO
from zipfile import BadZipFile, ZipFile

import pandas as pd
import pytest

from copilot import data


def readings(count):
    frame = pd.DataFrame(1, index=range(count), columns=data.SENSORS)
    frame["timestamp"] = pd.date_range("2020-01-01", periods=count, freq="min")
    return frame


def load(frame, tmp_path):
    path = tmp_path / "test.csv"
    frame.to_csv(path)
    return data.minutes(path)


def test_gap_breaks_freeze(tmp_path):
    frame = readings(61)
    result = load(frame.drop(30), tmp_path)
    assert result.index.equals(pd.DatetimeIndex(frame.timestamp))
    assert result.valid.tolist() == [True] * 30 + [False] + [True] * 30
    assert result[data.SENSORS].iloc[30].isna().all()


def test_frozen_minute_means(tmp_path):
    frame = readings(119)
    frame.loc[59:, "TP3"] = 2
    frame["COMP"] = frame.index % 2
    extra = frame.iloc[[59]].copy()
    extra["timestamp"] += pd.Timedelta(seconds=15)
    extra["TP3"] = 3
    frame.loc[59, "TP3"] = 1
    result = load(pd.concat([frame, extra]), tmp_path)
    assert result.valid.tolist() == [True] * 59 + [False] * 60


def test_unsorted_duplicates(tmp_path):
    frame = readings(3)
    frame.loc[2, "timestamp"] = frame.loc[0, "timestamp"]
    frame.loc[2, data.SENSORS] = 4
    result = load(frame, tmp_path)
    assert list(result.columns) == [*data.SENSORS, "valid"]
    assert result[data.SENSORS].values.tolist() == [[2.5] * 15, [1] * 15]
    assert result.valid.dtype == bool


@pytest.mark.parametrize("column", ["timestamp", "TP2", "DV_eletric"])
def test_missing_column(tmp_path, column):
    with pytest.raises(ValueError, match=column):
        load(readings(1).drop(columns=column), tmp_path)


def test_download(tmp_path, monkeypatch):
    folder = tmp_path / "data"
    archive = BytesIO()
    with ZipFile(archive, "w") as dataset:
        dataset.writestr("../outside.csv", b"readings")
        dataset.writestr("ignore.txt", b"other")
    responses = iter([BytesIO(b"broken"), BytesIO(archive.getvalue())])
    monkeypatch.setattr(data, "urlopen", lambda *args, **kwargs: next(responses))
    with pytest.raises(BadZipFile):
        data.download(folder)
    assert not list(folder.iterdir())
    path = data.download(folder)
    assert list(folder.iterdir()) == [path]
    assert not (tmp_path / "outside.csv").exists()
    assert path.read_bytes() == b"readings"
    assert data.download(folder) == path
