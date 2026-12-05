import os

import psycopg
import pytest

from avb.chunk import Chunk
from avb.sources import Source
from avb.store import connect, create_schema, replace_file

SOURCE = Source("PVG", "haft", "2024")
CHUNKS = [Chunk("test text", 1, None), Chunk("test text2", 2, "§1 Auto")]
VECTORS = [[0.1] * 1024, [0.2] * 1024]
FILE = "test_store.pdf"


@pytest.fixture
def conn():
    dsn = os.environ.get("DATABASE_URL")
    if dsn is None:
        pytest.skip("DATABASE_URL not set")
    try:
        connection = connect(dsn)
    except psycopg.OperationalError:
        pytest.skip("database not reachable")
    create_schema(connection)
    yield connection  # the test receives this as its `conn` parameter
    connection.execute("DELETE FROM chunks WHERE file = %s", [FILE])
    connection.close()


def count_rows(conn: psycopg.Connection) -> int:
    row = conn.execute("SELECT count(*) FROM chunks WHERE file = %s", [FILE]).fetchone()
    assert row is not None
    return row[0]


def test_create_schema_twice_does_not_raise(conn):
    create_schema(conn)


def test_replace_file_inserts_chunks(conn):
    replace_file(conn, SOURCE, FILE, CHUNKS, VECTORS)
    assert count_rows(conn) == 2


def test_replace_file_twice_replaces_instead_of_duplicating(conn):
    replace_file(conn, SOURCE, FILE, CHUNKS, VECTORS)
    replace_file(conn, SOURCE, FILE, CHUNKS, VECTORS)
    assert count_rows(conn) == 2


def test_replace_file_stores_original_text_and_null_clause(conn):
    replace_file(conn, SOURCE, FILE, CHUNKS, VECTORS)
    row = conn.execute(
        "SELECT text, clause FROM chunks WHERE file = %s AND page = 1", [FILE]
    ).fetchone()
    assert row == ("test text", None)
