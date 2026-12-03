"""Scratch check: does Cohere Embed v4 match English questions to German AVB chunks?

Loads real chunks from the local (gitignored) data/ directory at runtime,
so no AVB text ends up in the repository.

Run from the repo root (needs AWS credentials and the cache in data/converted/):
    uv run python spikes/cross_lingual_check.py
"""

import math
from pathlib import Path

from avb.chunk import Chunk, chunk_blocks
from avb.cleanup import (
    merge_hyphenated,
    remove_control_chars,
    remove_repeated,
    remove_table_of_contents,
)
from avb.embed import embed_texts
from avb.extract import convert, to_blocks

DATA_DIR = Path("data")
PDF = DATA_DIR / "hausrat_haftpflichtkasse.pdf"

QUESTIONS = [
    "Is bicycle theft covered?",
    "Ist Fahrraddiebstahl versichert?",
]

# lowercase keyword the chunk text must contain -> label
# "fahrr" matches Fahrrad, Fahrrads and Fahrräder
TARGETS = {
    "fahrr": "theft",
    "leitungswasser": "water",
}


def load_chunks(pdf: Path) -> list[Chunk]:
    doc = convert(pdf, DATA_DIR / "converted")
    blocks = to_blocks(doc)
    blocks = remove_control_chars(blocks)
    blocks = remove_table_of_contents(blocks)
    blocks = remove_repeated(blocks)
    blocks = merge_hyphenated(blocks)
    return chunk_blocks(blocks)


def first_chunk_with(chunks: list[Chunk], keyword: str) -> Chunk:
    # prefer a chunk whose heading names the topic; overview lists mention everything
    for chunk in chunks:
        if chunk.clause and keyword in chunk.clause.lower():
            return chunk
    for chunk in chunks:
        if keyword in chunk.text.lower():
            return chunk
    raise RuntimeError(f"no chunk contains {keyword!r}")


def cos_dist(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return 1 - dot / (math.hypot(*a) * math.hypot(*b))


def main() -> None:
    chunks = load_chunks(PDF)
    picked = {
        label: first_chunk_with(chunks, keyword) for keyword, label in TARGETS.items()
    }

    if len({id(chunk) for chunk in picked.values()}) < len(picked):
        raise RuntimeError("several labels picked the same chunk; use other keywords")

    for label, chunk in picked.items():
        print(f"{label}: p.{chunk.page} {chunk.clause} | {chunk.preview()}")
    print()

    doc_texts = [chunk.text for chunk in picked.values()]
    doc_vectors = embed_texts(doc_texts, "search_document")
    query_vectors = embed_texts(QUESTIONS, "search_query")

    for question, q in zip(QUESTIONS, query_vectors, strict=True):
        distances = "  ".join(
            f"{label}: {cos_dist(q, d):.3f}"
            for label, d in zip(picked, doc_vectors, strict=True)
        )
        print(f"{question:<35} {distances}")


if __name__ == "__main__":
    main()
