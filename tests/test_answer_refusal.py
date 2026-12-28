"""A quote that covers only a small part of the question is not an answer to it."""

from pathlib import Path

import pytest

from copilot.search import Index, Page, answer, load

DOCUMENTS = Path(__file__).resolve().parents[1] / "documents"


@pytest.fixture(scope="module")
def manuals():
    return Index(load(DOCUMENTS))


def cited(index, question):
    return [(item["document"], item["page"]) for item in answer(index, question)["answer"]]


@pytest.mark.parametrize("question", [
    "Why did the isolation forest trigger an oil temperature alarm?",
    "Does the MetroPT-3 oil pressure sensor TP2 need recalibration?",
])
def test_refuses_questions_the_manuals_do_not_cover(manuals, question):
    assert manuals.find(question)  # pages share words with the question, so the refusal is a choice
    assert cited(manuals, question) == []


def test_engine_start_step_is_not_cited_for_bypassing_a_safety_valve(manuals):
    page = ("tm-5-4310-452-14.txt", 55)  # "Simultaneously push SAFETY CIRCUIT BYPASS (7) and START (6) buttons."
    assert page not in cited(manuals, "Can I bypass the air compressor safety valve?")


@pytest.mark.parametrize(("question", "page"), [
    ("How do I find an air leak?", ("mo-206.txt", 71)),
    ("unscrew tank relief valve cross fitting", ("tm-5-4310-378-14.txt", 101)),
    ("automatic blowdown valve fails normally", ("tm-5-4310-452-14.txt", 31)),
])
def test_still_answers_questions_the_manuals_cover(manuals, question, page):
    assert page in cited(manuals, question)


def test_half_of_the_question_words_are_enough_and_fewer_are_not():
    index = Index([Page("synthetic.txt", 1, "Check the oil pressure gauge daily.")])
    assert cited(index, "oil pressure sensor recalibration") == [("synthetic.txt", 1)]
    assert cited(index, "oil pressure sensor recalibration interval") == []
