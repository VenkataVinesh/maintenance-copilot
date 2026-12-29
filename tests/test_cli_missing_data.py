"""Check offline CLI errors and record missing filenames in download errors."""

import pytest

from copilot import cli, data, page, report, rules


class MissingFilename(AssertionError):
    pass


TEST_ERROR = "copilot: could not get the data: no network in tests\n"
PAGE_ERROR = "copilot: no network in tests\nRun `copilot test` for both years first.\n"


def missing_csv(command, year, error):
    filename = rules.STUDIES[year].file
    mark = pytest.mark.xfail(strict=True, raises=MissingFilename,
                             reason=f"Missing filename {filename} in stderr {error!r}")
    return pytest.param(command, filename, year, error, marks=mark, id=f"{command[0]}-{year}-csv")


@pytest.mark.parametrize(("argv", "missing", "year", "known_error"), [
    missing_csv(["test"], "2020", TEST_ERROR),
    missing_csv(["test", "--year", "2022"], "2022", TEST_ERROR),
    (["page"], "results/results.json", "2020", None),
    (["page"], "results/results-2022.json", "2022", None),
    missing_csv(["page"], "2020", PAGE_ERROR),
    missing_csv(["page"], "2022", PAGE_ERROR),
    (["ask", "documents", "air leak"], "no such folder: documents", None, None),
    (["ask", ".", "air leak"], "no .txt documents with text in .", None, None),
])
def test_missing_input(argv, missing, year, known_error, tmp_path, monkeypatch, capsys):
    def offline(url, **kwargs):
        assert url == rules.STUDIES[year].url
        raise OSError("no network in tests")

    def unexpected_run(*args, **kwargs):
        pytest.fail("evaluation started without data")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(data, "urlopen", offline)
    monkeypatch.setattr(report, "run", unexpected_run)

    if argv == ["page"]:
        # Synthetic inputs let page reach the missing file without processing real data.
        if year == "2022" or known_error:
            cli.RESULTS.mkdir()
            (cli.RESULTS / "results.json").write_text("{}")
        if year == "2022":
            (tmp_path / "data").mkdir()
            (tmp_path / "data" / rules.STUDIES["2020"].file).touch()
            monkeypatch.setattr(data, "minutes", lambda path: None)
            monkeypatch.setattr(page, "view", lambda *args: {})
            if known_error:
                (cli.RESULTS / "results-2022.json").write_text("{}")

    def files():
        return {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}

    before = files()
    with pytest.raises(SystemExit) as stop:
        cli.main(argv)

    output = capsys.readouterr()
    assert isinstance(stop.value.code, int) and stop.value.code != 0
    assert output.out == ""
    assert "Traceback" not in output.err
    assert files() == before
    if known_error and output.err == known_error:
        raise MissingFilename(missing)
    assert missing in output.err
