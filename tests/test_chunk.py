from pathlib import Path

import pytest

from avb.chunk import chunk_by_clause, make_chunks, read_paragraphs

DATA = Path(__file__).parent / "data"


@pytest.fixture
def paragraphs():
    return read_paragraphs(DATA / "avb_beispiel.txt")


def test_read_paragraphs_sample_has_9(paragraphs):
    assert len(paragraphs) == 9


def test_read_paragraphs_empty_file(tmp_path):
    p = tmp_path / "leer.txt"
    p.write_text("")
    assert read_paragraphs(p) == []


def test_read_paragraphs_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_paragraphs(tmp_path / "not_existing.txt")


def test_chunk_by_clause_sample_has_6(paragraphs):
    chunks = chunk_by_clause(paragraphs)
    assert len(chunks) == 6
    assert chunks[0].clause is None


def test_chunk_by_clause_no_empty_chunk_when_starting_with_heading():
    chunks = chunk_by_clause(["§3: Test Paragraph", "§4: Another Test Paragraph"])
    assert all(chunk.text for chunk in chunks)


def test_make_chunks_inherits_clause(paragraphs):
    chunks = make_chunks(paragraphs)
    third_chunk = chunks[2]
    assert not third_chunk.text.startswith("§")
    assert third_chunk.clause == "§ 1 Versicherte Sachen"
