import pytest

from avb.bm25 import build_index, search_bm25, tokenize
from avb.chunk import Chunk
from avb.sources import Source

# --- tokenize ---
# --- words ---


def test_stems_plural_with_umlaut():
    assert tokenize("Fahrräder") == ["fahrrad"]


def test_genitive_has_same_stem():
    assert tokenize("Fahrrads") == tokenize("Fahrrad")


def test_lowercases():
    assert tokenize("DIEBSTAHL") == ["diebstahl"]


def test_drops_punctuation_and_keeps_numbers():
    assert tokenize("bis 500 Euro.") == ["bis", "500", "euro"]


def test_drops_paragraph_sign():
    assert tokenize("§ 3 Einbruchdiebstahl") == ["3", "einbruchdiebstahl"]


def test_hyphenated_words_get_no_extra_token():
    assert tokenize("Fahrrad-Diebstahl") == ["fahrrad", "diebstahl"]


def test_empty_text_returns_no_tokens():
    assert tokenize("") == []


def test_only_punctuation_returns_no_tokens():
    assert tokenize("   ,;- ") == []


# --- whole numbers ---


def test_keeps_gdv_clause_number_and_its_dotted_part():
    assert tokenize("A1-6.9.2 Tiere") == [
        "a1",
        "6",
        "9",
        "2",
        "tier",
        "a1-6.9.2",
        "6.9.2",
    ]


def test_keeps_dotted_number_once():
    assert tokenize("gemäß 6.9.2").count("6.9.2") == 1


def test_number_with_space_keeps_only_dotted_part():
    assert tokenize("A 4.2.1 Diebstahl") == ["a", "4", "2", "1", "diebstahl", "4.2.1"]


def test_keeps_amount_with_thousands_separator():
    assert "1.000" in tokenize("bis 1.000 Euro")


# --- search_bm25 ---

ITEMS = [
    (
        1,
        Chunk(
            "Fahrräder sind gegen Diebstahl versichert. Das Fahrrad muss abgeschlossen sein.",
            1,
            None,
        ),
        Source("VHV", "hausrat", "1"),
    ),
    (
        2,
        Chunk("Versichert sind Schäden durch Leitungswasser nach Rohrbruch.", 1, None),
        Source("VHV", "hausrat", "1"),
    ),
    (
        3,
        Chunk("Diebstahl nach Einbruch in einen Tresor.", 1, None),
        Source("VPV", "hausrat", "1"),
    ),
    (
        4,
        Chunk("Sturm und Hagel am Dach sind versichert.", 1, None),
        Source("VPV", "privathaftpflicht", "1"),
    ),
    (
        5,
        Chunk("Glasbruch an der Scheibe.", 1, None),
        Source("VHV", "privathaftpflicht", "1"),
    ),
    (
        6,
        Chunk(
            "Versichert ist die Haftpflicht als Halter von Tieren.", 1, "A1-6.9.2 Tiere"
        ),
        Source("HK", "privathaftpflicht", "1"),
    ),
]


@pytest.fixture
def index():
    return build_index(ITEMS)


def test_ranks_chunks_with_matching_words(index):
    assert search_bm25(index, "Fahrrad Diebstahl") == [1, 3]


def test_k_limits_hits(index):
    assert search_bm25(index, "Fahrrad Diebstahl", k=1) == [1]


def test_filters_by_insurer(index):
    assert search_bm25(index, "Fahrrad Diebstahl", insurer="VPV") == [3]


def test_no_matching_word_returns_no_hits(index):
    assert search_bm25(index, "Hund") == []


def test_finds_exact_clause_number(index):
    assert search_bm25(index, "A1-6.9.2") == [6]


def test_finds_dotted_number_alone(index):
    assert search_bm25(index, "6.9.2") == [6]


def test_filters_by_product(index):
    assert search_bm25(index, "Glasbruch Diebstahl", product="privathaftpflicht") == [5]


def test_build_index_without_chunks_raises():
    with pytest.raises(ValueError):
        build_index([])
