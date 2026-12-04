from avb.chunk import Chunk, check_numbering, chunk_blocks, context_text, make_chunks
from avb.extract import Block
from avb.sources import Source

# --- chunk_blocks ---

# two sections, text joined with "\n", clause = heading
TWO_SECTIONS = [
    Block("§1 Versicherte Sachen", 15, "heading"),
    Block("Versichert ist der Hausrat.", 15, "text"),
    Block("Dazu gehören Möbel.", 15, "text"),
    Block("§2 Brand", 16, "heading"),
    Block("Versichert ist Brand.", 16, "text"),
]


def test_joins_two_sections_with_clause_heading():
    assert chunk_blocks(TWO_SECTIONS) == [
        Chunk(
            "Versichert ist der Hausrat.\nDazu gehören Möbel.",
            15,
            "§1 Versicherte Sachen",
        ),
        Chunk("Versichert ist Brand.", 16, "§2 Brand"),
    ]


# text before the first heading: clause None
TEXT_BEFORE_FIRST_HEADING = [
    Block("Sehr geehrte Kundin, sehr geehrter Kunde,", 1, "text"),
    Block("§1 Versicherte Sachen", 2, "heading"),
    Block("Versichert ist der Hausrat.", 2, "text"),
]


def test_clause_to_be_none_for_text_before_first_heading():
    assert chunk_blocks(TEXT_BEFORE_FIRST_HEADING) == [
        Chunk("Sehr geehrte Kundin, sehr geehrter Kunde,", 1, None),
        Chunk("Versichert ist der Hausrat.", 2, "§1 Versicherte Sachen"),
    ]


# consecutive headings are combined with " > "
CONSECUTIVE_HEADINGS = [
    Block("§3 Einbruchdiebstahl", 15, "heading"),
    Block("2. Einbruchdiebstahl", 15, "heading"),
    Block("Ein Einbruch liegt vor, wenn ...", 15, "text"),
]


def test_combines_consecutive_headings():
    assert chunk_blocks(CONSECUTIVE_HEADINGS) == [
        Chunk(
            "Ein Einbruch liegt vor, wenn ...",
            15,
            "§3 Einbruchdiebstahl > 2. Einbruchdiebstahl",
        )
    ]


# page = page of the first text block, not of the heading
TEXT_STARTS_ON_NEXT_PAGE = [
    Block("§4 Leitungswasser", 16, "heading"),
    Block("Wasser aus Rohren.", 17, "text"),
    Block("Auch aus Heizungen.", 18, "text"),
]


def test_takes_page_of_first_text_block():
    assert chunk_blocks(TEXT_STARTS_ON_NEXT_PAGE) == [
        Chunk("Wasser aus Rohren.\nAuch aus Heizungen.", 17, "§4 Leitungswasser")
    ]


# heading without text (also at the very end): no chunk
HEADING_WITHOUT_TEXT_AT_END = [
    Block("§5 Sturm", 18, "heading"),
    Block("Sturm ist Wind ab Stärke 8.", 18, "text"),
    Block("§6 Hagel", 19, "heading"),
]


def test_heading_without_text_at_end_no_chunk():
    assert chunk_blocks(HEADING_WITHOUT_TEXT_AT_END) == [
        Chunk("Sturm ist Wind ab Stärke 8.", 18, "§5 Sturm")
    ]


def test_empty_block_list_returns_empty_chunk_list():
    assert chunk_blocks([]) == []


# --- make_chunks ---

# three blocks of 10 characters, max_chars=25: two fit, the third starts a new chunk
SPLIT_BLOCKS = [
    Block("aaaaaaaaaa", 20, "text"),
    Block("bbbbbbbbbb", 20, "text"),
    Block("cccccccccc", 21, "text"),
]


def test_splits_third_block_into_separate_chunk():
    assert make_chunks(SPLIT_BLOCKS, "§7 Glas", 25) == [
        Chunk("aaaaaaaaaa\nbbbbbbbbbb", 20, "§7 Glas"),
        Chunk("cccccccccc", 21, "§7 Glas"),
    ]


# a single block longer than max_chars: stays one chunk, no empty chunk before it
LONG_BLOCK = [
    Block("x" * 50, 22, "text"),
    Block("kurz", 22, "text"),
]


def test_single_long_block_stays_one_chunk():
    assert make_chunks(LONG_BLOCK, None, 30) == [
        Chunk("x" * 50, 22, None),
        Chunk("kurz", 22, None),
    ]


# everything fits: one chunk
FITS = [
    Block("kurz", 23, "text"),
    Block("auch kurz", 23, "text"),
]


def test_combines_blocks_into_one_chunk():
    assert make_chunks(FITS, "§8", 1500) == [Chunk("kurz\nauch kurz", 23, "§8")]


# --- check_numbering ---

CONSECUTIVE_PARAGRAPH_HEADINGS = [
    Block("§1", 20, "heading"),
    Block("§2", 20, "heading"),
    Block("§3", 21, "heading"),
]


def test_no_warning_on_consecutive_headings():
    assert check_numbering(CONSECUTIVE_PARAGRAPH_HEADINGS) == []


MISSING_HEADING = [
    Block("§23", 20, "heading"),
    Block("§25", 22, "heading"),
]


def test_warning_for_missing_heading():
    assert check_numbering(MISSING_HEADING) == ["§23 → §25 (p. 22)"]


RESETTING_HEADINGS = [
    Block("§1", 20, "heading"),
    Block("§2", 20, "heading"),
    Block("§3", 21, "heading"),
    Block("§1", 20, "heading"),
    Block("§2", 20, "heading"),
]


def test_no_warning_on_resetting_headings():
    assert check_numbering(RESETTING_HEADINGS) == []


DIFFERENTLY_FORMATTED_HEADINGS = [
    Block("§1", 20, "heading"),
    Block("§ 2", 20, "heading"),
]


def test_no_warning_on_differently_formatted_headings():
    assert check_numbering(DIFFERENTLY_FORMATTED_HEADINGS) == []


DIFFERENT_HEADINGS = [
    Block("§1", 20, "heading"),
    Block("Was ist versichert?", 21, "heading"),
    Block("5. Einbruchdiebstahl", 20, "heading"),
    Block("§ 2", 20, "heading"),
]


def test_no_warnings_on_different_headings_in_between():
    assert check_numbering(DIFFERENT_HEADINGS) == []


def test_empty_block_list_returns_empty_warnings_list():
    assert check_numbering([]) == []


# ---context_text---

CHUNK = Chunk(
    text="Fahrräder sind bis 500 Euro versichert.",
    page=3,
    clause="§ 3 Einbruchdiebstahl",
)
CHUNK_WITHOUT_CLAUSE = Chunk(
    text="Fahrräder sind bis 500 Euro versichert.", page=3, clause=None
)
SOURCE = Source("VHV", "hausrat", "2024")


def test_context_text_with_clause():
    assert (
        context_text(CHUNK, SOURCE)
        == "VHV | hausrat | § 3 Einbruchdiebstahl\n\nFahrräder sind bis 500 Euro versichert."
    )


def test_context_text_without_clause():
    assert (
        context_text(CHUNK_WITHOUT_CLAUSE, SOURCE)
        == "VHV | hausrat\n\nFahrräder sind bis 500 Euro versichert."
    )


def test_chunk_unchanged():
    context_text(CHUNK, SOURCE)
    assert CHUNK.text == "Fahrräder sind bis 500 Euro versichert."
