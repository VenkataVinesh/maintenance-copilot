"""Check the commands, links and paths in README.md against the real parser and files. No command is run."""
import argparse
import contextlib
import io
import re
import shlex
import tomllib
from pathlib import Path
from unittest import mock

import pytest

from copilot import cli

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
PARSE_ARGS = argparse.ArgumentParser.parse_args
COMMANDS = ("copilot", ".venv/bin/copilot")

# Names in the README that a fresh copy of the repository does not contain, and why.
NOT_IN_REPOSITORY = {
    "data/": "`copilot test` creates this folder and downloads the sensor data into it",
}
# Commands of other programs. The copilot parser cannot check them, so they must stay exactly like this.
OTHER_COMMANDS = {
    "python3 -m venv .venv": "creates the .venv folder that the other commands start from",
    ".venv/bin/pip install -e .": "installs the copilot command from pyproject.toml",
    "pdftotext manual.pdf": "a separate program, and manual.pdf stands for a manual the reader brings",
}
# Two kinds of block name files without their folder: the diagram (modules) and the sample answer (a manual).
BLOCK_FOLDERS = {"mermaid": ROOT / "copilot", "": ROOT / "documents"}

FILE_NAME = re.compile(r"(?<![\w./-])[\w-][\w./-]*\.[a-z]{2,}\b")
LINK = re.compile(r"\[([^\[\]]*)\]\(([^)\s]+)\)")
URL = re.compile(r"https?://[^\s)]+")


class Parsed(Exception):
    """Carries a value out of cli.main before any command starts."""


def _stop_after_parsing(parser, args=None, namespace=None):
    raise Parsed(PARSE_ARGS(parser, args, namespace))


def _stop_before_parsing(parser, args=None, namespace=None):
    raise Parsed(parser)


def _parse(words):
    """Return the parsed values and the parser's error message, if any."""
    stderr = io.StringIO()
    try:
        with (mock.patch.object(argparse.ArgumentParser, "parse_args", _stop_after_parsing),
              contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr)):
            cli.main(words)
    except Parsed as parsed:
        return vars(parsed.args[0]), None
    except SystemExit as stop:
        # --help prints to stdout and exits with 0.
        return {}, stderr.getvalue().splitlines()[-1] if stop.code else None
    raise AssertionError("cli.main no longer calls parse_args, so this test cannot stop it")


def _subcommands():
    with (mock.patch.object(argparse.ArgumentParser, "parse_args", _stop_before_parsing),
          pytest.raises(Parsed) as stopped):
        cli.main([])
    actions = stopped.value.args[0]._actions
    return next(action.choices for action in actions if isinstance(action, argparse._SubParsersAction))


def _path_problems(name, folder=ROOT):
    path = folder / name
    found = path.is_dir() if name.endswith("/") else path.exists()
    if found or name.rstrip("/") + "/" in NOT_IN_REPOSITORY:
        return []
    return [f"no such file or folder: {name}"]


def _command_problems(command):
    try:
        words = shlex.split(command, comments=True)
    except ValueError as error:
        return [f"{error}: {command}"]
    if not words or " ".join(words) in OTHER_COMMANDS:
        return []
    if words[0] not in COMMANDS:
        return [f"unknown command: {command}"]
    values, error = _parse(words[1:])
    if error:
        return [f"{command}: {error}"]
    return [p for value in values.values() if isinstance(value, Path) for p in _path_problems(str(value))]


def _option_problems(text):
    option, *value = re.split(r"[\s=]+", text.strip(), maxsplit=1)
    names = [name for name, parser in _subcommands().items() if option in parser._option_string_actions]
    if not names:
        return [f"no copilot command has the option {option}"]
    errors = [_parse([name, option, *value])[1] for name in names] if value else [None]
    return [f"{text}: {errors[0]}"] if all(errors) else []


def _code_problems(code):
    """Check code inside a sentence or table: an option, a command, a file ending or a path."""
    if code.startswith("-"):
        return _option_problems(code)
    if len(code.split()) > 1:
        return _command_problems(code)
    if code in COMMANDS or code in _subcommands():
        return []
    if re.fullmatch(r"\.\w+", code) and any(ROOT.glob(f"*/*{code}")):
        return []
    return _path_problems(code)


def _link_problems(target):
    name, _, anchor = target.partition("#")
    file = ROOT / (name or "README.md")
    if not file.exists():
        return [f"broken link: {target}"]
    if anchor:
        headings = re.findall(r"^#+ (.+)$", file.read_text(encoding="utf-8"), flags=re.MULTILINE)
        if anchor not in [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings]:
            return [f"no such heading: {target}"]
    return []


def _prose_problems(line):
    line = URL.sub("https:", line)
    found = []
    for target in re.findall(r"\]\(([^)\s]+)\)", line):
        if target != "https:":
            found += _link_problems(target)
    for label, target in LINK.findall(line):
        for name in FILE_NAME.findall(label):
            if target != "https:" and Path(target.partition("#")[0]).name != Path(name).name:
                found.append(f"link text says {name} but opens {target}")
    # A file name in a link text was compared with its target above.
    text = LINK.sub(lambda link: "" if FILE_NAME.search(link[1]) else link[1], line)
    found += [p for code in re.findall(r"`([^`]+)`", text) for p in _code_problems(code)]
    text = re.sub(r"`[^`]+`", "", text)
    return found + [p for name in FILE_NAME.findall(text) for p in _path_problems(name)]


def problems(readme):
    found = []
    fence = None
    for number, line in enumerate(readme.splitlines(), 1):
        if line.startswith("```"):
            fence = line[3:].strip() if fence is None else None
            continue
        if fence is None:
            line_problems = _prose_problems(line)
        elif fence in ("sh", "bash", "shell", "console"):
            line_problems = _command_problems(line)
        else:
            names = FILE_NAME.findall(URL.sub("", line))
            line_problems = [p for name in names for p in _path_problems(name, BLOCK_FOLDERS.get(fence, ROOT))]
        found += [f"README.md:{number}: {problem}" for problem in line_problems]
    return found


def test_readme_commands_links_and_paths():
    found = problems(README)
    assert not found, "\n" + "\n".join(found)


def test_install_provides_the_command_checked_here():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["scripts"] == {"copilot": "copilot.cli:main"}


@pytest.mark.parametrize("name", [*NOT_IN_REPOSITORY, *OTHER_COMMANDS])
def test_listed_exceptions_are_still_in_the_readme(name):
    assert name in README, f"{name} is no longer needed in the list"


@pytest.mark.parametrize("pattern", [
    r"--([a-z][\w-]*)",
    r"bin/copilot ([a-z]+)",
    r"([\w-]+)\.(?:md|py|png|html|txt)\b",
], ids=["option", "command", "file"])
def test_renaming_any_name_in_the_readme_is_reported_with_its_line(pattern):
    for match in re.finditer(pattern, README):
        if re.search(r"https?://\S*$", README[:match.start()]):
            continue
        number = README.count("\n", 0, match.start()) + 1
        found = problems(README[:match.start(1)] + "renamed" + README[match.end(1):])
        assert any(p.startswith(f"README.md:{number}: ") and "renamed" in p for p in found), match[0]


# Each text is added to the end of a copy of the README, so these do not depend on its wording.
@pytest.mark.parametrize(("text", "message"), [
    ("Use `--bogus`.", "no copilot command has the option --bogus"),
    ("Use `--year 2023`.", "invalid choice: '2023'"),
    ("Run `copilott page`.", "unknown command: copilott page"),
    ("Run `copilott`.", "no such file or folder: copilott"),
    ("Run `copilot pages`.", "invalid choice: 'pages'"),
    ("Run `copilot ask manuals why`.", "no such file or folder: manuals"),
    ("```sh\ncopilot test --yeer 2022\n```", "unrecognized arguments: --yeer"),
    ("```sh\n.venv/bin/pip install -e app\n```", "unknown command: .venv/bin/pip install -e app"),
    ("See `LICENCE`.", "no such file or folder: LICENCE"),
    ("See `result/`.", "no such file or folder: result/"),
    ("See `LICENSE/`.", "no such file or folder: LICENSE/"),
    ("Files end in `.docx`.", "no such file or folder: .docx"),
    ("See cli.py.", "no such file or folder: cli.py"),
    ('```mermaid\nA["SOURCES.md"]\n```', "no such file or folder: SOURCES.md"),
    ("[Steps](docs/HOW.md)", "broken link: docs/HOW.md"),
    ("[Rules](PROTOCOL.md#no-such-part)", "no such heading: PROTOCOL.md#no-such-part"),
    ("[SOURCES.md](PROTOCOL.md)", "link text says SOURCES.md but opens PROTOCOL.md"),
])
def test_a_wrong_line_is_reported_with_its_number(text, message):
    lines = README.splitlines()
    number = len(lines) + (2 if text.startswith("```") else 1)
    found = problems("\n".join([*lines, text]))
    assert len(found) == 1, found
    assert found[0].startswith(f"README.md:{number}: ") and message in found[0]


@pytest.mark.parametrize("text", [
    "Run `copilot --help` or `copilot test --help`.",
    "The `test` command has `--year`, `--year 2022`, `--year=2020` and `--data FOLDER`.",
    "See `LICENSE`, `copilot/cli.py`, `documents` and `.txt` files.",
    "[`cli.py`](copilot/cli.py) and [a page](https://example.org/missing.html)",
])
def test_a_correct_line_is_accepted(text):
    assert problems("\n".join([*README.splitlines(), text])) == []
