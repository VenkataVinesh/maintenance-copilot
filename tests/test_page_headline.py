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
        numbers = [WORDS[word] for word in re.findall(r"\w+", text.lower()) if word in WORDS]
        assert numbers == [FIRST["early"], FIRST["of"], FIRST["noticed"]]
        assert re.search(r"early.*noticed.*failed.*2022", text), "early warning must come first, the failed test last"


def test_failed_confirmation_matches_2022_results():
    noticed, slides, false = _limits()
    held = [
        SECOND["noticed"] >= noticed,
        round(SECOND["luck_noticed"] * rules.SHIFTS) < slides,
        SECOND["false_per_week"] <= false,
    ]
    assert held == [False, False, True]


def test_early_warning_lead_matches_2020_results():
    intro, = _find(r"</h1>\s*<p>(.*?)</p>", PAGE)
    hours, = _find(r"(\d+) hours", intro)
    assert int(hours) == rules.WARN.total_seconds() / 3600
    lead = _find(r"(\d+) h (\d+) min", intro)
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
    big, = _find(r"<b>(.*?)</b>", cards)
    assert re.findall(r"\br\.(\w+)", big) == ["early", "of"]
    assert re.findall(r"\br\.(\w+)", cards) == [
        "early", "of", "luck", "noticed", "of", "luck_noticed", "false_per_week",
    ]
