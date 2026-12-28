"""Check the first screen of the page template against the committed JSON results."""
import json
import re
from pathlib import Path

from copilot import rules

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "copilot" / "page.html").read_text(encoding="utf-8")
FIRST = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))["detectors"]["oil"]
SECOND = json.loads((ROOT / "results" / "results-2022.json").read_text(encoding="utf-8"))["detectors"]["oil"]
WORDS = {"no": 0, "none": 0, "one": 1, "two": 2, "three": 3, "four": 4}


def _find(pattern: str, text: str) -> tuple[str, ...]:
    match = re.search(pattern, text)
    assert match, f"{pattern!r} not found"
    return match.groups()


def _slides(share: float) -> str:
    return f"{round(share * rules.SHIFTS):,} of {rules.SHIFTS:,}"


def _limits() -> tuple[int, int, float]:
    protocol = (ROOT / "PROTOCOL-2022.md").read_text(encoding="utf-8")
    noticed, of = _find(r"notices at least (\d+) of the (\d+) failures", protocol)
    slides, shifts = _find(r"Fewer than (\d+) of ([\d,]+) random slides", protocol)
    false, = _find(r"At most (\d+) false alarm episode per seven days", protocol)
    assert (int(of), shifts) == (SECOND["of"], f"{rules.SHIFTS:,}")
    return int(noticed), int(slides), float(false)


def test_headline_and_description_match_2020_results():
    headline, = _find(r"<h1>(.*?)</h1>", PAGE)
    description, = _find(r'<meta name="description" content="(.*?)">', PAGE)
    for text in (headline, description):
        noticed, = _find(r"noticed all (\w+) leaks", text)
        early, = _find(r"warned early for (\w+)", text)
        assert WORDS[noticed] == FIRST["noticed"] == FIRST["of"]
        assert WORDS[early] == FIRST["early"]


def test_failed_confirmation_matches_2022_results():
    noticed, slides, false = _limits()
    assert "failed its 2022 test" in PAGE and "failed its 2022 confirmation test" in PAGE
    held = [
        SECOND["noticed"] >= noticed,
        round(SECOND["luck_noticed"] * rules.SHIFTS) < slides,
        SECOND["false_per_week"] <= false,
    ]
    assert held == [False, False, True]


def test_early_warning_lead_matches_2020_results():
    hours, = _find(r"alarm in the (\d+) hours before a failure starts", PAGE)
    assert int(hours) == rules.WARN.total_seconds() / 3600
    lead = _find(r"one early warning in 2020 came (\d+) h (\d+) min before", PAGE)
    leads = [minutes for minutes in FIRST["lead_minutes"].values() if minutes is not None]
    assert leads == [int(lead[0]) * 60 + int(lead[1])]


def test_confirmation_paragraph_matches_2022_results():
    text, = _find(r'<p id="moral">(.*?)</p>', PAGE)
    noticed, slides, false = _limits()
    assert re.findall(r"\d[\d,.]*\d|\d", text) == [
        "2022", str(noticed), str(SECOND["of"]), str(slides), f"{rules.SHIFTS:,}", f"{false:g}",
        str(SECOND["noticed"]), str(SECOND["of"]), *_slides(SECOND["luck_noticed"]).split(" of "),
        f"{SECOND['false_per_week']:.2f}", "2020",
    ]


def test_cards_lead_with_early_warning_from_the_results():
    cards, = _find(r"\$\('pair'\)\.innerHTML=(.*)", PAGE)
    assert "<b>${r.early} of ${r.of}</b>failures warned about early<small>${slides(r.luck)} random" in cards
    assert "Noticed, early or late: ${r.noticed} of ${r.of}. ${slides(r.luck_noticed)} random" in cards
    assert "False alarms per week: ${r.false_per_week.toFixed(2)}." in cards
