"""Offline checks against the stored text and source records, without the original PDFs."""

import re
from pathlib import Path

import pytest

from copilot.search import Index, Page, answer, load

DOCUMENTS = Path(__file__).resolve().parents[1] / "documents"
NAVY = "mo-206.txt"
ARMY = "tm-5-4310-378-14.txt"
MARINE = "tm-5-4310-452-14.txt"
COUNTS = {NAVY: (116, 116), ARMY: (179, 165), MARINE: (405, 404)}
RELEASE = "Approved for public release; distribution is unlimited."
BANNER = "The text layer omits the banner."


def check_pages(folder, counts, loaded):
    assert {p.name for p in folder.glob("*.txt")} == set(counts), "manual list"
    expected = []
    for name in sorted(counts):
        text = (folder / name).read_text(encoding="utf-8")
        assert "\ufffd" not in text, "replacement character"
        assert not text.endswith("\f"), "trailing separator"
        raw = text.split("\f")
        pages = [Page(name, n, s.strip()) for n, s in enumerate(raw, 1) if s.strip()]
        assert (len(raw), len(pages)) == counts[name], f"page counts for {name}"
        expected.extend(pages)
    assert loaded == expected, "loaded pages differ from raw slots"


def test_stored_manuals_have_intact_form_feed_pages():
    check_pages(DOCUMENTS, COUNTS, load(DOCUMENTS))


def check_source(records, heading, pdf, pages, number, statement):
    sections = [s for s in records.split("\n## ") if s.partition("\n")[0] == heading]
    assert len(sections) == 1, "source heading"
    section = " ".join(sections[0].split())
    assert re.search(r"\]\(https://[^\s)]+/" + re.escape(pdf) + r"\)", section), "PDF link"
    assert re.search(r"PDF SHA-256 `[a-f0-9]{64}`", section), "PDF hash"
    assert f"PDF page {number} reads “{statement}”" in section, "release record"
    if statement == "APPROVED FOR PUBLIC RELEASE":
        assert BANNER in section, "missing banner explanation"
    else:
        assert statement in pages[number], "release text"
        last = pages[max(pages)]
        assert "Liberated Manuals" in last and "Feel free to share" in last, "sharing note"


def test_every_stored_manual_has_source_and_sharing_proof():
    records = (DOCUMENTS / "SOURCES.md").read_text(encoding="utf-8")
    manuals = {name: {} for name in COUNTS}
    for page in load(DOCUMENTS):
        manuals[page.document][page.number] = page.text
    check_source(records, "NAVFAC MO-206", "mo206.pdf", manuals[NAVY], 1, "APPROVED FOR PUBLIC RELEASE")
    check_source(
        records,
        "TM 5-4310-378-14",
        "TM-5-4310-378-14.pdf",
        manuals[ARMY],
        15,
        "DISTRIBUTION STATEMENT A: " + RELEASE,
    )
    check_source(
        records,
        "TM 5-4310-452-14 / Marine Corps TM 08917A-14",
        "TM-5-4310-452-14.pdf",
        manuals[MARINE],
        1,
        RELEASE,
    )


def check_citation(pages, document, page, quote=None):
    assert (document, page) in pages, "unknown document or page"
    if quote is not None:
        assert quote.strip() and quote in pages[document, page], "unsupported quote"


def test_page_numbers_match_documented_source_anchors():
    pages = {(p.document, p.number): p.text for p in load(DOCUMENTS)}
    for citation in [
        (NAVY, 1, "NAVFAC MO-206"),
        (ARMY, 1, "TM 5-4310-378-14"),
        (MARINE, 1, "TM 5-4310-452-14"),
        (NAVY, 12, "Intercoolers are used between consecutive"),
        (ARMY, 101, "Unscrew tank relief valve from cross fitting"),
        (MARINE, 31, "automatic blowdown valve fails"),
        (ARMY, 179, "Liberated Manuals"),
        (MARINE, 405, "Liberated Manuals"),
    ]:
        check_citation(pages, *citation)
    assert [n for doc, n in pages if doc == MARINE and n >= 401] == [401, 403, 404, 405]


def test_answers_stay_within_stored_page_bounds_and_abstain_out_of_scope():
    loaded = load(DOCUMENTS)
    pages = {(p.document, p.number): p.text for p in loaded}
    index = Index(loaded)
    for question in [
        "unscrew tank relief valve cross fitting",
        "automatic blowdown valve fails normally",
        "intercoolers consecutive stages",
    ]:
        citations = answer(index, question)["answer"]
        assert citations
        for item in citations:
            assert isinstance(item["quote"], str)
            check_citation(pages, item["document"], item["page"], item["quote"])
    for question in [
        "quantum entanglement superconducting qubit",
        "compressor bluetooth firmware",
        "the and of",
    ]:
        assert answer(index, question) == {"answer": []}


def test_reject_citation_to_missing_document_or_page():
    pages = {(p.document, p.number): p.text for p in load(DOCUMENTS)}
    check_citation(pages, MARINE, 31)
    for doc, n in [("mo-209.txt", 1), (NAVY, 0), (NAVY, -1), (NAVY, 117), (ARMY, 180), (MARINE, 402)]:
        with pytest.raises(AssertionError, match="unknown document or page"):
            check_citation(pages, doc, n)
    with pytest.raises(AssertionError, match="unsupported quote"):
        check_citation(pages, MARINE, 31, "Synthetic quotation about a purple balloon.")


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("Cover\ufffd\f \fBody", "replacement character"),
        ("Cover\fBody\f", "trailing separator"),
        ("Cover\fBody", "page counts"),
        ("Cover\fExtra\fBody", "page counts"),
        ("Body\f \fCover", "loaded pages differ"),
    ],
)
def test_broken_synthetic_manual(tmp_path, text, error):
    path = tmp_path / "sample.txt"
    path.write_text("Cover\f \fBody", encoding="utf-8")
    loaded = load(tmp_path)
    counts = {path.name: (3, 2)}
    check_pages(tmp_path, counts, loaded)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(AssertionError, match=error):
        check_pages(tmp_path, counts, loaded)


@pytest.mark.parametrize(
    ("old", "error"),
    [
        ("## Sample", "source heading"),
        ("https://", "PDF link"),
        ("a" * 64, "PDF hash"),
        ("PDF page 1", "release record"),
        (BANNER, "missing banner explanation"),
        ("Feel free to share", "sharing note"),
        (RELEASE, "release text"),
    ],
)
def test_broken_synthetic_source(old, error):
    statement = "APPROVED FOR PUBLIC RELEASE" if old == BANNER else RELEASE
    records = (
        "\n## Sample\n[Sample](https://example.org/sample.pdf)\n"
        f"PDF SHA-256 `{'a' * 64}`\nPDF page 1 reads “{statement}”\n{BANNER}"
    )
    pages = {1: statement, 2: "Liberated Manuals Feel free to share"}
    check_source(records, "Sample", "sample.pdf", pages, 1, statement)
    if old in (RELEASE, "Feel free to share"):
        pages = {n: text.replace(old, "") for n, text in pages.items()}
    else:
        records = records.replace(old, "")
    with pytest.raises(AssertionError, match=error):
        check_source(records, "Sample", "sample.pdf", pages, 1, statement)


def test_missing_or_unreadable_synthetic_manual(tmp_path):
    counts = {"sample.txt": (1, 1)}
    with pytest.raises(AssertionError, match="manual list"):
        check_pages(tmp_path, counts, [])
    (tmp_path / "sample.txt").write_bytes(b"Cover\xff")
    with pytest.raises(UnicodeDecodeError):
        check_pages(tmp_path, counts, load(tmp_path))


def test_broken_synthetic_citations(tmp_path):
    name = "sample.txt"
    (tmp_path / name).write_text("Cover\f \fBody", encoding="utf-8")
    pages = {(p.document, p.number): p.text for p in load(tmp_path)}
    check_citation(pages, name, 3, "Body")
    for doc, n in [("missing.txt", 1), (name, -1), (name, 0), (name, 2), (name, 4)]:
        with pytest.raises(AssertionError, match="unknown document or page"):
            check_citation(pages, doc, n)
    with pytest.raises(AssertionError, match="unsupported quote"):
        check_citation(pages, name, 1, "Body")
