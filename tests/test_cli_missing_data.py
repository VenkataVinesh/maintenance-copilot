"""Run each command in an empty folder with downloads disabled."""

import pytest

from copilot import cli, data, report, rules


class MissingFilename(AssertionError):
    pass


OFFLINE_ERROR = "copilot: could not get the data: no network in tests\n"
unnamed_csv = pytest.mark.xfail(strict=True, raises=MissingFilename, reason=OFFLINE_ERROR)


@pytest.mark.parametrize(("argv", "missing"), [
    pytest.param(["test"], rules.STUDIES["2020"].file, marks=unnamed_csv),
    pytest.param(["test", "--year", "2022"], rules.STUDIES["2022"].file, marks=unnamed_csv),
    (["page"], "results/results.json"),
    (["ask", "documents", "air leak"], "no such folder: documents"),
    (["ask", ".", "air leak"], "no .txt documents with text in ."),
])
def test_missing_input(argv, missing, tmp_path, monkeypatch, capsys):
    def offline(*args, **kwargs):
        raise OSError("no network in tests")

    def unexpected_run(*args, **kwargs):
        pytest.fail("evaluation started without data")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(data, "urlopen", offline)
    monkeypatch.setattr(report, "run", unexpected_run)

    with pytest.raises(SystemExit) as stop:
        cli.main(argv)

    output = capsys.readouterr()
    assert isinstance(stop.value.code, int) and stop.value.code != 0
    assert output.out == ""
    assert "Traceback" not in output.err
    assert not [path for path in tmp_path.rglob("*") if path.is_file()]
    if argv[0] == "test" and output.err == OFFLINE_ERROR:
        raise MissingFilename(missing)
    assert missing in output.err
