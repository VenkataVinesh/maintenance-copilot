from io import BytesIO
from zipfile import BadZipFile, ZipFile

import pandas as pd
import pytest

from copilot import data, rules


def readings(count):
    frame = pd.DataFrame(1, index=range(count), columns=data.ANALOGUE)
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
    assert result[data.ANALOGUE].iloc[30].isna().all()


def test_frozen_minute_means(tmp_path):
    frame = readings(119)
    frame.loc[59:, "TP3"] = 2
    frame["COMP"] = frame.index % 2  # not an analogue sensor, so it does not count
    extra = frame.iloc[[59]].copy()
    extra["timestamp"] += pd.Timedelta(seconds=15)
    extra["TP3"] = 3
    frame.loc[59, "TP3"] = 1
    result = load(pd.concat([frame, extra]), tmp_path)
    # Only the 60th equal minute is invalid: at the 59 before it, nobody could know.
    assert result.valid.tolist() == [True] * 118 + [False]


def test_unsorted_duplicates(tmp_path):
    frame = readings(3)
    frame.loc[2, "timestamp"] = frame.loc[0, "timestamp"]
    frame.loc[2, data.ANALOGUE] = 4
    result = load(frame, tmp_path)
    assert list(result.columns) == [*data.ANALOGUE, "valid"]
    assert result[data.ANALOGUE].values.tolist() == [[2.5] * 7, [1] * 7]
    assert result.valid.dtype == bool


@pytest.mark.parametrize("column", ["timestamp", "TP2", "Motor_current"])
def test_missing_column(tmp_path, column):
    with pytest.raises(ValueError, match=column):
        load(readings(1).drop(columns=column), tmp_path)


class Response(BytesIO):
    def __init__(self, content, size=None):
        super().__init__(content)
        self.headers = {"Content-Length": str(len(content) if size is None else size)}


def test_download_of_a_plain_file_must_be_complete(tmp_path, monkeypatch):
    responses = iter([Response(b"read", size=8), Response(b"readings")])
    monkeypatch.setattr(data, "urlopen", lambda *args, **kwargs: next(responses))
    with pytest.raises(OSError, match="stopped early"):
        data.download(rules.STUDIES["2022"], tmp_path)
    assert not list(tmp_path.iterdir())
    assert data.download(rules.STUDIES["2022"], tmp_path).read_bytes() == b"readings"


def test_download(tmp_path, monkeypatch):
    folder = tmp_path / "data"
    archive = BytesIO()
    with ZipFile(archive, "w") as dataset:
        dataset.writestr("../outside.csv", b"readings")
        dataset.writestr("ignore.txt", b"other")
    responses = iter([Response(b"broken"), Response(archive.getvalue())])
    monkeypatch.setattr(data, "urlopen", lambda *args, **kwargs: next(responses))
    with pytest.raises(BadZipFile):
        data.download(rules.STUDIES["2020"], folder)
    assert not list(folder.iterdir())
    path = data.download(rules.STUDIES["2020"], folder)
    assert list(folder.iterdir()) == [path]
    assert not (tmp_path / "outside.csv").exists()
    assert path.read_bytes() == b"readings"
    assert data.download(rules.STUDIES["2020"], folder) == path
