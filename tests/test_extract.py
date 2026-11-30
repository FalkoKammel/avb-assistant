from pathlib import Path

import pytest

from avb.extract import extract_pages

TEST_PDF = Path(__file__).parent / "data" / "avb_beispiel.pdf"


@pytest.fixture
def pages():
    return extract_pages(TEST_PDF)


def test_has_2_pages(pages):
    assert len(pages) == 2


def test_starts_with_page_number_one(pages):
    page_one = pages[0]
    assert page_one.number == 1


def test_has_correct_text(pages):
    page_one = pages[0]
    page_two = pages[1]
    assert "§ 3 Einbruchdiebstahl" in page_two.text
    assert "§ 3" not in page_one.text


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract_pages(tmp_path / "not_existing.pdf")
