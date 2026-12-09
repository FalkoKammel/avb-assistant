from dataclasses import dataclass
from typing import Literal, LiteralString

import psycopg
from pgvector import Vector

from avb.bm25 import Bm25Index, search_bm25

CANDIDATES = 50

Mode = Literal["vector", "bm25", "hybrid"]


@dataclass
class Hit:
    id: int
    distance: float
    insurer: str
    product: str
    file: str
    page: int
    clause: str | None
    text: str

    def preview(self, n: int = 60) -> str:
        text = self.text.replace("\n", " ")
        return text[:n] + "..." if len(text) > n else text


def search(
    conn: psycopg.Connection,
    query_vector: list[float],
    k: int = 5,
    insurer: str | None = None,
    product: str | None = None,
) -> list[Hit]:
    parts: list[LiteralString] = []
    params: list = [Vector(query_vector)]
    if insurer:
        parts.append("insurer = %s")
        params.append(insurer)
    if product:
        parts.append("product = %s")
        params.append(product)
    params.append(k)

    where: LiteralString = ""
    if parts:
        where = "WHERE " + " AND ".join(parts)

    # `where` only contains fixed SQL from this function; values go through params
    rows = conn.execute(
        f"""
        SELECT id, embedding <=> %s AS distance, insurer, product, file, page, clause, text
        FROM chunks
        {where}
        ORDER BY distance
        LIMIT %s
        """,
        params,
    ).fetchall()

    hits: list[Hit] = []
    for row in rows:
        hits.append(Hit(*row))
    return hits


def fetch_hits(
    conn: psycopg.Connection, chunk_ids: list[int], query_vector: list[float]
) -> list[Hit]:
    rows = conn.execute(
        """
        SELECT id, embedding <=> %s AS distance, insurer, product, file, page, clause, text
        FROM chunks
        WHERE id = ANY(%s)
        """,
        [Vector(query_vector), chunk_ids],
    ).fetchall()
    hits: dict[int, Hit] = {}
    for row in rows:
        hits[row[0]] = Hit(*row)
    return [hits[chunk_id] for chunk_id in chunk_ids]


def hybrid_search(
    conn: psycopg.Connection,
    index: Bm25Index,
    question: str,
    query_vector: list[float],
    k: int = 5,
    insurer: str | None = None,
    product: str | None = None,
) -> list[Hit]:
    vector_ids = [
        hit.id for hit in search(conn, query_vector, CANDIDATES, insurer, product)
    ]
    bm25_ids = search_bm25(index, question, CANDIDATES, insurer, product)
    fused_ids = rrf([vector_ids, bm25_ids])[:k]
    return fetch_hits(conn, fused_ids, query_vector)


def rrf(rankings: list[list[int]], k: int = 60) -> list[int]:
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (k + rank)
    return sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)


def retrieve(
    conn: psycopg.Connection,
    index: Bm25Index | None,
    question: str,
    query_vector: list[float],
    mode: Mode,
    k: int = 5,
    insurer: str | None = None,
    product: str | None = None,
) -> list[Hit]:
    if mode == "vector":
        return search(conn, query_vector, k, insurer, product)
    if index is None:
        raise ValueError(f"mode {mode!r} needs a BM25 index")
    if mode == "bm25":
        chunk_ids = search_bm25(index, question, k, insurer, product)
        return fetch_hits(conn, chunk_ids, query_vector)
    return hybrid_search(conn, index, question, query_vector, k, insurer, product)
