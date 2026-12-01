from collections import Counter
from pathlib import Path

import pytest
from docling_core.types.doc.document import DoclingDocument

from avb.extract import Block, convert, to_blocks

DATA = Path(__file__).parent / "data"
TEST_PDF = DATA / "avb_beispiel.pdf"
TEST_JSON = DATA / "avb_beispiel.json"


@pytest.fixture
def blocks() -> list[Block]:
    doc = DoclingDocument.load_from_json(TEST_JSON)
    return to_blocks(doc)


def test_counts_headings_and_text(blocks):
    assert Counter(b.kind for b in blocks) == {"heading": 4, "text": 3}


def test_heading_on_correct_page(blocks):
    block = next(b for b in blocks if b.text == "§ 3 Einbruchdiebstahl")
    assert block.kind == "heading"
    assert block.page == 2


def test_page_header_and_footer_removed(blocks):
    for block in blocks:
        assert "Muster-AVB" not in block.text
        assert "Seite" not in block.text


def test_only_known_kinds(blocks):
    assert all(block.kind in ("heading", "table", "text") for block in blocks)


def test_convert_writes_cache(tmp_path):
    pytest.importorskip("docling")
    doc = convert(TEST_PDF, tmp_path)
    blocks = to_blocks(doc)
    target = tmp_path / "avb_beispiel.json"
    assert target.exists()
    assert sum(b.kind == "heading" for b in blocks) == 4
