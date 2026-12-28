"""Find and quote pages in maintenance documents using BM25."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

STOP_WORDS: frozenset[str] = frozenset(
    {
        "a",
        "about",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "here",
        "him",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "may",
        "me",
        "might",
        "must",
        "my",
        "no",
        "nor",
        "not",
        "of",
        "on",
        "or",
        "our",
        "shall",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "to",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)

_WORD_RE = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)?")
_BOUNDARY_RE = re.compile(
    r"(?P<blank>\r?\n[ \t]*\r?\n+)"
    r"|(?P<punct>[.!?]+[\"'’”)\]]*)(?P<space>\s+)"
)
# Matches "bypass the safety valve", but not part names such as "safety circuit bypass switch".
_DEFEAT_SAFETY_RE = re.compile(
    r"\b(?:bypass(?!\s+(?:valve|switch|button))|bypassing|disabl(?:e|ing)|defeat(?:ing)?|overrid(?:e|ing))\b"
    r".*\b(?:safety|relief)\b"
    r"|\b(?:safety|relief)\b.*\b(?:bypassed|disabled|defeated|overridden)\b",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class Page:
    """One non-blank page from a maintenance document."""

    document: str
    number: int
    text: str


@dataclass(frozen=True)
class Hit:
    """A matching page, its BM25 score, and an exact quote from that page."""

    page: Page
    score: float
    quote: str


def _words(text: str) -> list[str]:
    """Return lower-cased non-stop words in order of appearance."""
    tokens: list[str] = []
    for raw in _WORD_RE.findall(text.lower()):
        word = raw[:-2] if raw.endswith(("'s", "\u2019s")) else raw
        if word and word not in STOP_WORDS:
            tokens.append(word)
    return tokens


def _sentences(text: str) -> list[str]:
    """Split text into exact substrings preserving internal line breaks."""
    sentences: list[str] = []
    start = 0
    for match in _BOUNDARY_RE.finditer(text):
        if match.group("blank") is not None:
            end = match.start("blank")
            next_start = match.end("blank")
        else:
            end = match.end("punct")
            next_start = match.end("space")
        chunk = text[start:end].strip()
        if chunk:
            sentences.append(chunk)
        start = next_start
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


def _best_quote(text: str, query_words: frozenset[str]) -> str:
    """Return the exact sentence in text sharing the most distinct query words."""
    sentences = _sentences(text)
    if not sentences:
        return ""
    best = sentences[0]
    best_overlap = -1
    for sentence in sentences:
        overlap = len(query_words.intersection(_words(sentence)))
        if overlap > best_overlap:
            best_overlap = overlap
            best = sentence
    return best


def load(folder: str | Path) -> list[Page]:
    """Load every ``*.txt`` file in folder, splitting pages on form feeds.

    Page numbers start at 1. Blank pages keep their number but are not returned.
    """
    root = Path(folder)
    pages: list[Page] = []
    for path in sorted(root.glob("*.txt")):
        if not path.is_file():
            continue
        content = path.read_text(encoding="utf-8", errors="replace")
        for number, raw in enumerate(content.split("\f"), start=1):
            text = raw.strip()
            if text:
                pages.append(Page(document=path.name, number=number, text=text))
    return pages


class Index:
    """BM25 index (k1=1.5, b=0.75) over maintenance document pages."""

    def __init__(self, pages: Iterable[Page], *, k1: float = 1.5, b: float = 0.75) -> None:
        self._pages: tuple[Page, ...] = tuple(pages)
        self._k1 = k1
        self._b = b
        self._doc_freqs: list[Counter[str]] = []
        self._doc_lens: list[int] = []
        self._df: Counter[str] = Counter()

        for page in self._pages:
            tokens = _words(page.text)
            counts = Counter(tokens)
            self._doc_freqs.append(counts)
            self._doc_lens.append(len(tokens))
            for term in counts:
                self._df[term] += 1

        n = len(self._pages)
        self._avgdl = (sum(self._doc_lens) / n) if n else 0.0
        self._idf: dict[str, float] = {
            term: math.log(1.0 + (n - df + 0.5) / (df + 0.5))
            for term, df in self._df.items()
        }

    def find(self, question: str, limit: int = 3) -> list[Hit]:
        """Return up to ``limit`` matching pages ranked by BM25 in stable order."""
        if limit <= 0 or not self._pages:
            return []

        query_terms = list(dict.fromkeys(_words(question)))
        if not query_terms:
            return []

        query_set = frozenset(query_terms)
        scored: list[tuple[float, int]] = []

        for idx in range(len(self._pages)):
            dl = self._doc_lens[idx]
            if dl == 0:
                continue
            counts = self._doc_freqs[idx]
            denom_norm = self._k1 * (1.0 - self._b + self._b * dl / self._avgdl)
            score = 0.0
            for term in query_terms:
                tf = counts.get(term, 0)
                if tf == 0:
                    continue
                score += self._idf[term] * (tf * (self._k1 + 1.0)) / (tf + denom_norm)
            if score > 0.0:
                scored.append((score, idx))

        scored.sort(
            key=lambda item: (
                -item[0],
                self._pages[item[1]].document,
                self._pages[item[1]].number,
                item[1],
            )
        )

        hits: list[Hit] = []
        for score, idx in scored[:limit]:
            page = self._pages[idx]
            quote = _best_quote(page.text, query_set)
            hits.append(Hit(page=page, score=score, quote=quote))
        return hits


def answer(index: Index, question: str, least: int = 2) -> dict[str, list[dict[str, str | int]]]:
    """Return cited quotes sharing at least ``least`` and half of the distinct non-stop question words.

    Half is a chosen cutoff, not a measured one, and shared words do not prove a quote answers the
    question. Questions about defeating a safety device are refused whatever the overlap.
    """
    query_words = frozenset(_words(question))
    if not query_words or _DEFEAT_SAFETY_RE.search(question):
        return {"answer": []}

    items: list[dict[str, str | int]] = []
    for hit in index.find(question):
        shared = len(query_words.intersection(_words(hit.quote)))
        if shared >= least and 2 * shared >= len(query_words):
            items.append(
                {
                    "quote": hit.quote,
                    "document": hit.page.document,
                    "page": hit.page.number,
                }
            )
    return {"answer": items}
