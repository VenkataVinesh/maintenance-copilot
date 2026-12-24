"""Tests for copilot.search."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from copilot.search import Hit, Index, Page, answer, load


def test_page_is_frozen_dataclass() -> None:
    page = Page(document="manual.txt", number=1, text="Check oil level.")
    with pytest.raises(FrozenInstanceError):
        page.number = 2  # type: ignore[misc]


def test_load_page_numbers_after_blank_pages(tmp_path: Path) -> None:
    (tmp_path / "compressor.txt").write_text(
        "Page one talks about oil.\f\f   \n\t \fPage four covers air leaks.\f",
        encoding="utf-8",
    )
    (tmp_path / "notes.md").write_text("Ignored markdown file.", encoding="utf-8")

    pages = load(tmp_path)

    assert pages == [
        Page(document="compressor.txt", number=1, text="Page one talks about oil."),
        Page(document="compressor.txt", number=4, text="Page four covers air leaks."),
    ]


def test_load_leading_blank_page_keeps_number(tmp_path: Path) -> None:
    (tmp_path / "guide.txt").write_text("\fSecond page has valve steps.", encoding="utf-8")

    pages = load(tmp_path)

    assert pages == [Page(document="guide.txt", number=2, text="Second page has valve steps.")]


def test_load_empty_folder(tmp_path: Path) -> None:
    pages = load(tmp_path)
    assert pages == []

    index = Index(pages)
    assert index.find("oil temperature") == []
    assert answer(index, "oil temperature") == {"answer": []}


def test_bm25_ranking_and_stable_order() -> None:
    pages = [
        Page("b.txt", 1, "Drain condensate from the receiver tank daily."),
        Page("a.txt", 1, "High oil temperature signals a blocked cooler. Check oil cooler fins."),
        Page("c.txt", 1, "Inspect the belt tension every month."),
        Page("a.txt", 2, "Oil viscosity depends on ambient temperature."),
    ]
    index = Index(pages)

    hits = index.find("blocked oil cooler temperature", limit=3)

    assert [(h.page.document, h.page.number) for h in hits] == [
        ("a.txt", 1),
        ("a.txt", 2),
    ]
    assert hits[0].score > hits[1].score
    for hit in hits:
        assert isinstance(hit, Hit)
        assert hit.quote in hit.page.text


def test_bm25_length_normalization_prefers_concise_page() -> None:
    filler = " ".join(["routine inspection checklist item"] * 40)
    pages = [
        Page("long.txt", 1, f"{filler}. Air leak detected at intake valve."),
        Page("short.txt", 1, "Air leak detected at intake valve."),
    ]
    index = Index(pages)

    hits = index.find("air leak intake valve")

    assert [h.page.document for h in hits] == ["short.txt", "long.txt"]
    assert hits[0].score > hits[1].score


def test_bm25_stable_tie_breaking_order() -> None:
    text = "Replace the intake filter when pressure drops."
    pages = [
        Page("z.txt", 2, text),
        Page("a.txt", 3, text),
        Page("a.txt", 1, text),
    ]
    index = Index(pages)

    first_run = index.find("intake filter pressure", limit=3)
    second_run = index.find("intake filter pressure", limit=3)

    assert [(h.page.document, h.page.number) for h in first_run] == [
        ("a.txt", 1),
        ("a.txt", 3),
        ("z.txt", 2),
    ]
    assert first_run == second_run


def test_exact_quote_over_line_breaks() -> None:
    page = Page(
        document="manual.txt",
        number=5,
        text=(
            "OIL SYSTEM\n\n"
            "Inspect the cooler daily.\n"
            "High oil temperature often signals\n"
            "a blocked cooler or an air leak at 8.5 bar.\n"
            "Record readings in the logbook."
        ),
    )
    index = Index([page])

    hits = index.find("high oil temperature air leak")

    assert len(hits) == 1
    expected_quote = (
        "High oil temperature often signals\n"
        "a blocked cooler or an air leak at 8.5 bar."
    )
    assert hits[0].quote == expected_quote
    assert hits[0].quote in page.text

    result = answer(index, "high oil temperature air leak")
    assert result == {
        "answer": [
            {
                "quote": expected_quote,
                "document": "manual.txt",
                "page": 5,
            }
        ]
    }


def test_exact_quote_over_crlf_line_breaks() -> None:
    page = Page(
        document="win.txt",
        number=2,
        text="Check motor current.\r\nReplace worn discharge\r\nvalve plates immediately.",
    )
    index = Index([page])

    hits = index.find("worn discharge valve plates")

    assert len(hits) == 1
    assert hits[0].quote == "Replace worn discharge\r\nvalve plates immediately."
    assert hits[0].quote in page.text


def test_unanswerable_question_returns_empty_answer() -> None:
    pages = [
        Page("manual.txt", 1, "Check oil level before starting the compressor."),
        Page("manual.txt", 2, "Clean the intake filter. Inspect the exhaust pipe."),
    ]
    index = Index(pages)

    # Completely unrelated topic.
    assert index.find("calibrate satellite antenna") == []
    assert answer(index, "calibrate satellite antenna") == {"answer": []}

    # Only one non-stop word matches, below least=2.
    assert len(index.find("compressor bluetooth firmware")) == 1
    assert answer(index, "compressor bluetooth firmware", least=2) == {"answer": []}

    # Two question words exist on the page, but in separate sentences, so no quote has both.
    assert len(index.find("intake exhaust")) == 1
    assert answer(index, "intake exhaust", least=2) == {"answer": []}


def test_stop_words_only_question() -> None:
    pages = [
        Page("manual.txt", 1, "What is the reason for this? It is in the manual."),
        Page("manual.txt", 2, "Check oil pressure and air leak alarms."),
    ]
    index = Index(pages)

    assert index.find("What is the and or of to?") == []
    assert answer(index, "How do we do this?") == {"answer": []}
    assert index.find("   ???  ") == []
    assert answer(index, "") == {"answer": []}


def test_quote_ignores_stop_words_when_selecting_sentence() -> None:
    page = Page(
        document="manual.txt",
        number=1,
        text=(
            "What is the purpose of this guide and how does it work? "
            "Rising oil temperature precedes an air leak."
        ),
    )
    index = Index([page])

    hits = index.find("What is the cause of this oil leak?")

    assert len(hits) == 1
    assert hits[0].quote == "Rising oil temperature precedes an air leak."
    assert hits[0].quote in page.text
    assert answer(index, "What is the cause of this oil leak?") == {
        "answer": [
            {
                "quote": "Rising oil temperature precedes an air leak.",
                "document": "manual.txt",
                "page": 1,
            }
        ]
    }


def test_end_to_end_load_index_answer(tmp_path: Path) -> None:
    (tmp_path / "ops.txt").write_text(
        "Intro cover page.\f\fMotor duty cycle rises\nwhen an air leak starts.",
        encoding="utf-8",
    )
    index = Index(load(tmp_path))

    res = answer(index, "Why does motor duty cycle rise during an air leak?")

    assert res == {
        "answer": [
            {
                "quote": "Motor duty cycle rises\nwhen an air leak starts.",
                "document": "ops.txt",
                "page": 3,
            }
        ]
    }


def test_distinct_question_words_and_limit() -> None:
    pages = [
        Page("p1.txt", 1, "Oil cools the oil pump and oil seal."),
        Page("p2.txt", 1, "Oil filter replacement schedule."),
        Page("p3.txt", 1, "Oil level inspection gauge."),
        Page("p4.txt", 1, "Oil temperature alarm threshold."),
    ]
    index = Index(pages)

    assert len(index.find("oil", limit=2)) == 2
    assert index.find("oil", limit=0) == []
    # Repeated occurrences of "oil" count as only one distinct word (< least=2).
    assert answer(index, "oil oil", least=2) == {"answer": []}
    assert answer(index, "oil pressure", least=2) == {"answer": []}


def test_pages_with_only_stop_words_do_not_error() -> None:
    index = Index([Page("stops.txt", 1, "The and or of to is it.")])
    assert index.find("oil leak") == []
    assert answer(index, "oil leak") == {"answer": []}

