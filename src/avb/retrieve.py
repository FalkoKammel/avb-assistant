from dataclasses import dataclass
from typing import LiteralString

import psycopg
from pgvector import Vector


@dataclass
class Hit:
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
        SELECT embedding <=> %s AS distance, insurer, product, file, page, clause, text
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
