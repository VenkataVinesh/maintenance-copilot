"""Check the compressor collection against the original PDF pages."""

from collections import Counter
from pathlib import Path

from copilot.search import Index, answer, load

DOCUMENTS = Path(__file__).resolve().parents[1] / "documents"


def test_every_document_loads() -> None:
    counts = Counter(page.document for page in load(DOCUMENTS))
    for path in DOCUMENTS.glob("*.txt"):
        assert counts[path.name] > 10, path.name


def test_compressor_quotes() -> None:
    index = Index(load(DOCUMENTS))
    cases = [
        (
            "unscrew tank relief valve cross fitting",
            "tm-5-4310-378-14.txt",
            101,
            "(2) Unscrew tank relief valve from cross fitting on top of air tank.",
        ),
        (
            "automatic blowdown valve fails normally",
            "tm-5-4310-452-14.txt",
            31,
            ("Usually,\nthis valve will only be used if the automatic blowdown valve fails "
             "to operate\nnormally."),
        ),
        (
            "intercoolers consecutive stages",
            "mo-206.txt",
            12,
            ("Intercoolers are used between consecutive\nstages of multistage compressors "
             "to remove the heat of compression."),
        ),
    ]
    for question, document, page, quote in cases:
        assert answer(index, question)["answer"][0] == {
            "document": document,
            "page": page,
            "quote": quote,
        }
