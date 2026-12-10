import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from avb.chunk import Chunk
from avb.sources import Source


def connect(dsn: str) -> psycopg.Connection:
    conn = psycopg.connect(dsn, autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


def create_schema(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chunks (
            id bigserial PRIMARY KEY,
            insurer text NOT NULL,
            product text NOT NULL,
            version text NOT NULL,
            file text NOT NULL,
            page int NOT NULL,
            clause text,
            text text NOT NULL,
            embedding vector(1024) NOT NULL
        )
        """
    )


def replace_file(
    conn: psycopg.Connection,
    source: Source,
    file: str,
    chunks: list[Chunk],
    vectors: list[list[float]],
) -> None:
    with conn.transaction():
        conn.execute("DELETE FROM chunks WHERE file = %s", [file])
        for chunk, vector in zip(chunks, vectors, strict=True):
            conn.execute(
                """
                INSERT INTO chunks
                    (insurer, product, version, file, page, clause, text, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    source.insurer,
                    source.product,
                    source.version,
                    file,
                    chunk.page,
                    chunk.clause,
                    chunk.text,
                    Vector(vector),
                ],
            )


def load_chunks(conn: psycopg.Connection) -> list[tuple[int, Chunk, Source]]:
    rows = conn.execute(
        "SELECT id, insurer, product, version, page, clause, text FROM chunks ORDER BY id"
    ).fetchall()
    return [
        (chunk_id, Chunk(text, page, clause), Source(insurer, product, version))
        for chunk_id, insurer, product, version, page, clause, text in rows
    ]


def chunk_start_pages(conn: psycopg.Connection) -> set[tuple[str, int]]:
    rows = conn.execute("SELECT DISTINCT file, page FROM chunks")
    return set(rows)
