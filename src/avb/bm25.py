import re
from dataclasses import dataclass

import snowballstemmer
from rank_bm25 import BM25Okapi

from avb.chunk import Chunk, context_text
from avb.sources import Source


@dataclass
class Bm25Index:
    bm25: BM25Okapi
    chunk_ids: list[int]
    insurers: list[str]
    products: list[str]


_STEMMER = snowballstemmer.stemmer("german")

# Whole clause and section numbers as extra tokens, so an exact number gets
# a rare token (high IDF) in addition to its common parts.
_CLAUSE = re.compile(r"[a-z]+\d*-\d+(?:\.\d+)*")  # GDV style: a1-6.9.2, a4-6.27
_DOTTED = re.compile(r"\d+(?:\.\d+)+")  # 6.9.2, 4.2.1, 3.1, 1.000, 01.01.2026


def tokenize(text: str) -> list[str]:
    text = text.lower()
    words: list[str] = re.findall(r"\w+", text)
    return _STEMMER.stemWords(words) + _CLAUSE.findall(text) + _DOTTED.findall(text)


def build_index(items: list[tuple[int, Chunk, Source]]) -> Bm25Index:
    tokenized_texts: list[list[str]] = []
    chunk_ids: list[int] = []
    insurers: list[str] = []
    products: list[str] = []

    for chunk_id, chunk, source in items:
        tokenized_texts.append(tokenize(context_text(chunk, source)))
        chunk_ids.append(chunk_id)
        insurers.append(source.insurer)
        products.append(source.product)

    if not tokenized_texts:
        raise ValueError("no chunks to index. run avb ingest first")

    return Bm25Index(
        bm25=BM25Okapi(tokenized_texts),
        chunk_ids=chunk_ids,
        insurers=insurers,
        products=products,
    )


def search_bm25(
    index: Bm25Index,
    question: str,
    k: int = 50,
    insurer: str | None = None,
    product: str | None = None,
) -> list[int]:
    scores = index.bm25.get_scores(tokenize(question))
    positions = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    results: list[int] = []
    for position in positions:
        if scores[position] <= 0:
            break
        if insurer and index.insurers[position] != insurer:
            continue
        if product and index.products[position] != product:
            continue
        results.append(index.chunk_ids[position])

    return results[:k]
