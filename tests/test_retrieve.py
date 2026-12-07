import os

import psycopg
import pytest

from avb.chunk import Chunk
from avb.retrieve import rrf, search
from avb.sources import Source
from avb.store import connect, create_schema, replace_file

SOURCE = Source("TEST_RETRIEVE", "hausrat", "2024")
FILE = "test_retrieve.pdf"
CHUNKS = [Chunk("chunk a", 1, None), Chunk("chunk b", 2, None)]
A = [1.0] + [0.0] * 1023
B = [0.0, 1.0] + [0.0] * 1022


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
    replace_file(connection, SOURCE, FILE, CHUNKS, [A, B])
    yield connection
    connection.execute("DELETE FROM chunks WHERE file = %s", [FILE])
    connection.close()


def test_nearest_chunk_comes_first(conn):
    hits = search(conn=conn, query_vector=A, insurer="TEST_RETRIEVE")
    assert len(hits) == 2
    assert hits[0].text == "chunk a"
    assert hits[0].distance == pytest.approx(0, abs=1e-6)
    assert hits[1].text == "chunk b"
    assert hits[1].distance == pytest.approx(1)


def test_k_limits_number_of_hits(conn):
    hits = search(conn=conn, query_vector=A, insurer="TEST_RETRIEVE", k=1)
    assert len(hits) == 1


def test_insurer_filter_excludes_other_rows(conn):
    hits = search(conn=conn, query_vector=A, insurer="TEST_RETRIEVE", k=1000)
    assert all(hit.insurer == "TEST_RETRIEVE" for hit in hits)
    assert len(hits) == 2


# ---rrf---


def test_ranks_two_lists_correctly():
    assert rrf([[1, 2, 3], [3, 1, 4]]) == [1, 3, 2, 4]


def test_id_in_only_one_list_exists():
    assert rrf([[7]]) == [7]


def test_empty_list_returns_empty_list():
    assert rrf([]) == []
