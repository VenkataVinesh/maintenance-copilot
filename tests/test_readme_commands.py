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

# Names in the README that a fresh copy of the repository does not contain, and why.
NOT_IN_REPOSITORY = {
    "data": "`copilot test` creates this folder and downloads the sensor data into it",
    "manual.pdf": "stands for a manual the reader brings",
}
# Setup lines that the copilot parser cannot check, so they must stay exactly like this.
SETUP = {
    "python3 -m venv .venv": "creates the .venv folder that the other commands start from",
    ".venv/bin/pip install -e .": "installs the copilot command from pyproject.toml",
}
# The README names modules and manuals without their folder.
FOLDERS = (ROOT, ROOT / "copilot", ROOT / "documents")


class Parsed(Exception):
    """Carries the parsed arguments out of cli.main before any command starts."""


def _stop_after_parsing(parser, args=None, namespace=None):
    raise Parsed(PARSE_ARGS(parser, args, namespace))


def _path_problem(name, folders=(ROOT,)):
    name = name.rstrip("/")
    if name in NOT_IN_REPOSITORY or any((folder / name).exists() for folder in folders):
        return []
    return [f"no such file or folder: {name}"]


def _command_problems(command):
    try:
        words = shlex.split(command, comments=True)
    except ValueError as error:
        return [f"{error}: {command}"]
    if not words or " ".join(words) in SETUP:
        return []
    if words[0] not in ("copilot", ".venv/bin/copilot"):
        return [f"unknown command: {command}"]
    stderr = io.StringIO()
    try:
        with (mock.patch.object(argparse.ArgumentParser, "parse_args", _stop_after_parsing),
              contextlib.redirect_stderr(stderr)):
            cli.main(words[1:])
    except Parsed as parsed:
        paths = [value for value in vars(parsed.args[0]).values() if isinstance(value, Path)]
        return [problem for path in paths for problem in _path_problem(str(path))]
    except SystemExit:
        return [f"{command}: {stderr.getvalue().splitlines()[-1]}"]
    raise AssertionError("cli.main no longer calls parse_args, so this test cannot stop it")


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


def problems(readme):
    found = []
    fence = None
    for number, line in enumerate(readme.splitlines(), 1):
        if line.startswith("```"):
            fence = line[3:].strip() if fence is None else None
            continue
        spans = re.findall(r"`([^`]+)`", line) if fence is None else []
        # Most commands are in a table, not in a shell block.
        commands = [span for span in spans if re.search(r"/bin/|(^|/)copilot$", span.split()[0])]
        if fence in ("sh", "bash", "shell", "console"):
            commands = [line]

        text = re.sub(r"https?://[^\s)]+", "", line)
        links = re.findall(r"\]\(([^)\s]+)\)", text)
        text = re.sub(r"\]\([^)]*\)", "]", text)
        names = re.findall(r"(?<![\w./-])[\w-][\w./-]*\.[a-z]{2,}\b", text)
        names += [span for span in spans if span.endswith("/")]

        line_problems = [p for command in commands for p in _command_problems(command)]
        line_problems += [p for target in links for p in _link_problems(target)]
        line_problems += [p for name in names for p in _path_problem(name, FOLDERS)]
        found += [f"README.md:{number}: {problem}" for problem in line_problems]
    return found


def test_readme_commands_links_and_paths():
    found = problems(README)
    assert not found, "\n" + "\n".join(found)


def test_install_provides_the_command_checked_here():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["scripts"] == {"copilot": "copilot.cli:main"}


@pytest.mark.parametrize("name", NOT_IN_REPOSITORY)
def test_listed_exceptions_are_still_in_the_readme(name):
    assert re.search(rf"`[^`]*\b{re.escape(name)}\b[^`]*`", README), f"{name} is no longer needed in the list"


@pytest.mark.parametrize(("right", "wrong", "message"), [
    ("--year 2022", "--yeer 2022", "unrecognized arguments: --yeer"),
    ("--year 2022", "--year 2023", "invalid choice: '2023'"),
    ("copilot page`", "copilot pages`", "invalid choice: 'pages'"),
    ("bin/copilot page", "bin/copilots page", "unknown command: .venv/bin/copilots page"),
    ("ask documents", "ask manuals", "no such file or folder: manuals"),
    ("pip install -e .  ", "pip install -e app  ", "unknown command: .venv/bin/pip install -e app"),
    ("(docs/HOW-IT-WORKS.md)", "(docs/HOW.md)", "broken link: docs/HOW.md"),
    ("(docs/results.png)", "(docs/result.png)", "broken link: docs/result.png"),
    ("#what-counts-as-confirmed", "#confirmed", "no such heading: PROTOCOL-2022.md#confirmed"),
    ("`results/`", "`result/`", "no such file or folder: result"),
    ("site/index.html", "site/home.html", "no such file or folder: site/home.html"),
    ("score.py", "scores.py", "no such file or folder: scores.py"),
])
def test_a_wrong_name_is_reported_with_its_line(right, wrong, message):
    assert README.count(right) == 1
    number = README[:README.index(right)].count("\n") + 1
    found = problems(README.replace(right, wrong))
    assert len(found) == 1, found
    assert found[0].startswith(f"README.md:{number}: ") and message in found[0]
