"""Check published result figures in documentation against the committed JSON results."""
import json
import re
from pathlib import Path

import pytest

from copilot import rules

ROOT = Path(__file__).resolve().parents[1]
RESULTS = {
    "2020": json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8")),
    "2022": json.loads((ROOT / "results" / "results-2022.json").read_text(encoding="utf-8")),
}
WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
DISPLAY_NAMES = {
    "Oil temperature": "oil",
    "Isolation forest": "forest",
    "PCA": "pca",
    "Motor duty": "duty",
}
PERIOD_LABELS = {
    "Learn normal behaviour": "learn",
    "Choose alarm levels": "choose",
    "Test": "test",
}


def _strip_emphasis(text: str) -> str:
    return text.strip().strip("*`").strip()


def _parse_table(text: str, first_header: str) -> tuple[list[str], dict[str, list[str]]]:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line.startswith("|"):
            continue
        headers = [_strip_emphasis(cell) for cell in line.strip().strip("|").split("|")]
        if headers[0] != first_header:
            continue
        rows = {}
        for row_line in lines[i + 2 :]:
            if not row_line.startswith("|"):
                break
            cells = [_strip_emphasis(cell) for cell in row_line.strip().strip("|").split("|")]
            rows[cells[0]] = cells[1:]
        return headers[1:], rows
    raise AssertionError(f"table starting with {first_header!r} not found")


def _section(text: str, heading: str) -> str:
    pattern = rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)"
    match = re.search(pattern, text, flags=re.MULTILINE | re.DOTALL)
    assert match, f"section {heading!r} not found"
    return match.group(1)


def _slides(share: float) -> str:
    return f"{round(share * rules.SHIFTS):,} of {rules.SHIFTS:,}"


def _percent(share: float) -> str:
    return "under 0.01%" if 0 < share < 0.0001 else f"{share:.2%}"


def _span(minutes: int | None) -> str:
    return "none" if minutes is None else f"{minutes // 60} h {minutes % 60:02} min"


def test_readme_oil_summary_table():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    _, rows = _parse_table(readme, "Oil temperature alarm")
    oil = {year: data["detectors"]["oil"] for year, data in RESULTS.items()}

    assert rows["Failures noticed"] == [f"{oil[y]['noticed']} of {oil[y]['of']}" for y in ("2020", "2022")]
    assert rows["Random alarm patterns that did as well"] == [
        _slides(oil[y]["luck_noticed"]) for y in ("2020", "2022")
    ]
    assert rows["Failures warned about early (in the 24 hours before)"] == [
        f"{oil[y]['early']} of {oil[y]['of']}" for y in ("2020", "2022")
    ]
    assert rows["False alarms per week"] == [f"{oil[y]['false_per_week']:.2f}" for y in ("2020", "2022")]


def test_readme_all_results_table():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    _, rows = _parse_table(_section(readme, "All results"), "Detector")
    assert set(rows) == set(DISPLAY_NAMES)

    for label, key in DISPLAY_NAMES.items():
        r2020 = RESULTS["2020"]["detectors"][key]
        r2022 = RESULTS["2022"]["detectors"][key]
        assert rows[label] == [
            f"{r2020['noticed']} of {r2020['of']}",
            f"{r2020['early']} of {r2020['of']}",
            f"{r2022['noticed']} of {r2022['of']}",
            f"{r2022['early']} of {r2022['of']}",
        ]


def test_readme_prose_results():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    oil_2020 = RESULTS["2020"]["detectors"]["oil"]
    oil_2022 = RESULTS["2022"]["detectors"]["oil"]
    forest_2022 = RESULTS["2022"]["detectors"]["forest"]

    lead = re.search(r"noticed (\d+ of \d+) failures, and then (\d+ of \d+) on new data", readme)
    assert lead, "headline noticed counts not found in README.md"
    assert lead.groups() == (
        f"{oil_2020['noticed']} of {oil_2020['of']}",
        f"{oil_2022['noticed']} of {oil_2022['of']}",
    )

    confirmed = re.search(r"(\w+) of the three conditions failed", readme)
    assert confirmed, "confirmation count not found in README.md"
    failed_conditions = sum([
        oil_2022["noticed"] < 2,
        round(oil_2022["luck_noticed"] * rules.SHIFTS) >= 50,
        oil_2022["false_per_week"] > rules.PER_WEEK,
    ])
    assert WORDS[confirmed.group(1).lower()] == failed_conditions

    forest = re.search(
        r"isolation forest raised about (\w+) false alarms per week, and ([\d,]+ of [\d,]+) random patterns",
        readme,
    )
    assert forest, "2022 isolation forest summary not found in README.md"
    assert WORDS[forest.group(1).lower()] == round(forest_2022["false_per_week"])
    assert forest.group(2) == _slides(forest_2022["luck_noticed"])

    total = re.search(r"\*\*(\w+) failures in total\*\*", readme)
    assert total, "total failures count not found in README.md"
    assert WORDS[total.group(1).lower()] == oil_2020["of"] + oil_2022["of"]


@pytest.mark.parametrize(
    ("year", "report_name"),
    [("2020", "RESULTS.md"), ("2022", "RESULTS-2022.md")],
)
def test_saved_markdown_reports_match_json(year: str, report_name: str):
    text = (ROOT / "results" / report_name).read_text(encoding="utf-8")
    data = RESULTS[year]
    detectors = data["detectors"]

    detectors_section = _section(text, "Detectors")
    _, detector_rows = _parse_table(detectors_section, "Detector")
    assert list(detector_rows) == list(detectors)
    for name, result in detectors.items():
        early_lo, early_hi = result["early_interval"]
        false_lo, false_hi = result["false_interval"]
        assert detector_rows[name] == [
            f"{result['early']} of {result['of']} ({early_lo:.0%} to {early_hi:.0%})",
            f"{result['noticed']} of {result['of']}",
            f"{result['false_per_week']:.2f} ({false_lo:.2f} to {false_hi:.2f})",
            _percent(result["alarm_share"]),
            _slides(result["luck"]),
            _slides(result["luck_noticed"]),
        ]
        bullet = re.search(rf"^- `{re.escape(name)}` warned early for (\d+ of \d+) failures\.(.+)$",
                           detectors_section, flags=re.MULTILINE)
        assert bullet and bullet.group(1) == f"{result['early']} of {result['of']}"
        if result["early"] > 0:
            slides = re.search(r"([\d,]+ of [\d,]+) slides did at least as well", bullet.group(2))
            assert slides and slides.group(1) == _slides(result["luck"])

    for heading, field in (("Lead time", "lead_minutes"), ("Delay", "delay_minutes")):
        failures, rows = _parse_table(_section(text, heading), "Detector")
        for name, result in detectors.items():
            assert failures == list(result[field])
            assert rows[name] == [_span(result[field][failure]) for failure in failures]

    invalid_lines = dict(re.findall(r"^- ([^:]+): (.+)$", _section(text, "Invalid time"), flags=re.MULTILINE))
    for label, key in PERIOD_LABELS.items():
        assert invalid_lines[label] == _percent(data["invalid_share"][key])

    level_lines = dict(re.findall(r"^- `([^`]+)`: (.+)$", _section(text, "Alarm levels"), flags=re.MULTILINE))
    for name, result in detectors.items():
        assert level_lines[name] == f"{result['level']:.6g}"

    sha = re.search(r"SHA-256: `([0-9a-f]+)`", _section(text, "Data file"))
    assert sha and sha.group(1) == data["data_sha256"]


def test_how_it_works_published_results():
    text = (ROOT / "docs" / "HOW-IT-WORKS.md").read_text(encoding="utf-8")
    match = re.search(r"noticed (\d+ of \d+) failures in 2020 and (\d+ of \d+) in 2022", text)
    assert match, "oil noticed counts not found in docs/HOW-IT-WORKS.md"
    oil_2020 = RESULTS["2020"]["detectors"]["oil"]
    oil_2022 = RESULTS["2022"]["detectors"]["oil"]
    assert match.groups() == (
        f"{oil_2020['noticed']} of {oil_2020['of']}",
        f"{oil_2022['noticed']} of {oil_2022['of']}",
    )


def test_protocol_2022_cites_2020_results():
    text = (ROOT / "PROTOCOL-2022.md").read_text(encoding="utf-8")
    oil_2020 = RESULTS["2020"]["detectors"]["oil"]

    noticed = re.search(r"oil temperature rule noticed (\d+ of \d+) leaks in 2020", text)
    assert noticed and noticed.group(1) == f"{oil_2020['noticed']} of {oil_2020['of']}"

    level = re.search(r"not the number ([0-9.]+)\.", text)
    assert level and level.group(1) == f"{oil_2020['level']:.1f}"


def test_site_embedded_results_match_json():
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    views = json.loads(html.split("const D=")[1].split(";\n")[0])
    for year, data in RESULTS.items():
        assert views[year]["detectors"] == data["detectors"]
        assert views[year]["level"] == data["detectors"]["oil"]["level"]
