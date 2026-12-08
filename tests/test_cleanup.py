from avb.cleanup import (
    merge_hyphenated,
    remove_control_chars,
    remove_repeated,
    remove_soft_hyphens,
    remove_table_of_contents,
)
from avb.extract import Block

# --- remove_repeated ---

# "HR n" on 3 different pages: all three are removed, the 2 normal blocks stay
REPEATED_ON_3_PAGES = [
    Block("Versichert ist der gesamte Hausrat.", 4, "text"),
    Block("HR 4", 4, "text"),
    Block("HR 5", 5, "text"),
    Block("Die Entschädigung ist begrenzt.", 5, "text"),
    Block("HR 6", 6, "text"),
]

# same pattern on only 2 pages: below the threshold, nothing is removed
REPEATED_ON_2_PAGES = [
    Block("HR 4", 4, "text"),
    Block("HR 5", 5, "text"),
    Block("Versichert ist der gesamte Hausrat.", 5, "text"),
]

# 3 times, but all on the same page: pages are counted, not occurrences -> nothing removed
REPEATED_ON_SAME_PAGE = [
    Block("HR 4", 4, "text"),
    Block("HR 5", 4, "text"),
    Block("HR 6", 4, "text"),
]

# short and repeated, but no digit: stays (could be a real label)
REPEATED_WITHOUT_DIGIT = [
    Block("Beispiel:", 3, "text"),
    Block("Beispiel:", 7, "text"),
    Block("Beispiel:", 9, "text"),
]

# a heading that repeats is not touched (only text blocks are candidates)
REPEATED_HEADING = [
    Block("§ 1 Versicherte Sachen", 2, "heading"),
    Block("§ 1 Versicherte Sachen", 3, "heading"),
    Block("§ 1 Versicherte Sachen", 4, "heading"),
]

# real case: "HR n" sits on page n - 1 (constant offset 1), anywhere on the page -> removed
HEADER_WITH_PAGE_OFFSET = [
    Block("Versichert ist der Hausrat.", 3, "text"),
    Block("HR 4", 3, "text"),
    Block("Noch mehr Text.", 3, "text"),
    Block("HR 5", 4, "text"),
    Block("Die Entschädigung ist begrenzt.", 4, "text"),
    Block("Der Vertrag endet.", 5, "text"),
    Block("HR 6", 5, "text"),
]

# real case from phv_haftpflichtkasse: same pattern on 3 pages, numbers unrelated to the page -> kept
REPEATED_EXCLUSIONS = [
    Block("A1-6.22 findet keine Anwendung.", 29, "text"),
    Block("A1-2.3 findet keine Anwendung.", 30, "text"),
    Block("A1-2.3 findet keine Anwendung.", 32, "text"),
]


def test_removes_repeated_on_3_pages():
    assert remove_repeated(REPEATED_ON_3_PAGES) == [
        Block("Versichert ist der gesamte Hausrat.", 4, "text"),
        Block("Die Entschädigung ist begrenzt.", 5, "text"),
    ]


def test_nothing_removed_on_2_pages():
    assert remove_repeated(REPEATED_ON_2_PAGES) == REPEATED_ON_2_PAGES


def test_nothing_removed_on_same_page():
    assert remove_repeated(REPEATED_ON_SAME_PAGE) == REPEATED_ON_SAME_PAGE


def test_nothing_removed_without_number():
    assert remove_repeated(REPEATED_WITHOUT_DIGIT) == REPEATED_WITHOUT_DIGIT


def test_headings_not_removed():
    assert remove_repeated(REPEATED_HEADING) == REPEATED_HEADING


def test_header_with_page_offset_removed():
    assert remove_repeated(HEADER_WITH_PAGE_OFFSET) == [
        Block("Versichert ist der Hausrat.", 3, "text"),
        Block("Noch mehr Text.", 3, "text"),
        Block("Die Entschädigung ist begrenzt.", 4, "text"),
        Block("Der Vertrag endet.", 5, "text"),
    ]


def test_repeated_exclusions_kept():
    assert remove_repeated(REPEATED_EXCLUSIONS) == REPEATED_EXCLUSIONS


# --- merge_hyphenated ---

# lowercase continuation: hyphen dropped -> one block "Bei einer Gefahr für die Wohnung", page 15
HYPHENATION = [
    Block("Bei einer Ge-", 15, "text"),
    Block("fahr für die Wohnung", 16, "text"),
]

# uppercase continuation: hyphen kept -> "Allgemeine Hausrat-Versicherungsbedingungen gelten", page 14
COMPOUND = [
    Block("Allgemeine Hausrat-", 14, "text"),
    Block("Versicherungsbedingungen gelten", 14, "text"),
]

# hyphen for a shared word part inside a block: unchanged, still 1 block
SHARED_WORD_PART = [
    Block("Haus- und Wohnungsschlüssel sind versichert.", 17, "text"),
]

# continues with "und": shared word part, hyphen kept plus a space -> 1 block
ENDS_WITH_SHARED_PART = [
    Block("Versichert sind Haus-", 17, "text"),
    Block("und Wohnungsschlüssel.", 17, "text"),
]

# heading ending with a hyphen: never merged -> 2 blocks
HEADING_WITH_HYPHEN = [
    Block("§ 7 Außen-", 18, "heading"),
    Block("versicherung gilt weltweit.", 18, "text"),
]

# three blocks in a row: both breaks are joined -> 1 block "Die Wassersanierer kommen.", page 20
CHAIN = [
    Block("Die Wasser-", 20, "text"),
    Block("sanie-", 20, "text"),
    Block("rer kommen.", 21, "text"),
]

# last block ends with a hyphen, nothing follows: unchanged, no crash
TRAILING_HYPHEN = [
    Block("Versichert ist der gesamte Hausrat.", 22, "text"),
    Block("Weitere Ausschlüsse siehe Ab-", 22, "text"),
]


def test_drops_hyphen_on_lowercase_continuation():
    assert merge_hyphenated(HYPHENATION) == [
        Block("Bei einer Gefahr für die Wohnung", 15, "text")
    ]


def test_keeps_hyphen_on_uppercase_continuation():
    assert merge_hyphenated(COMPOUND) == [
        Block("Allgemeine Hausrat-Versicherungsbedingungen gelten", 14, "text")
    ]


def test_unchanged_for_shared_word_inside_one_block():
    assert merge_hyphenated(SHARED_WORD_PART) == SHARED_WORD_PART


def test_merges_connection_words_correctly():
    assert merge_hyphenated(ENDS_WITH_SHARED_PART) == [
        Block("Versichert sind Haus- und Wohnungsschlüssel.", 17, "text")
    ]


def test_headings_are_not_merged():
    assert merge_hyphenated(HEADING_WITH_HYPHEN) == HEADING_WITH_HYPHEN


def test_merges_three_blocks_correctly():
    assert merge_hyphenated(CHAIN) == [Block("Die Wassersanierer kommen.", 20, "text")]


def test_trailing_hyphen_without_successor_unchanged():
    assert merge_hyphenated(TRAILING_HYPHEN) == TRAILING_HYPHEN


def test_empty_list():
    assert merge_hyphenated([]) == []


# --- remove_control_chars ---


def test_control_char_at_end_removed():
    assert remove_control_chars([Block("Herren, \x08", 1, "text")]) == [
        Block("Herren,", 1, "text")
    ]


def test_control_char_between_words_becomes_space():
    assert remove_control_chars([Block("VVaG\x08 Bundesanstalt", 11, "text")]) == [
        Block("VVaG Bundesanstalt", 11, "text")
    ]


def test_block_with_only_control_chars_dropped():
    assert (
        remove_control_chars([Block("\x08", 3, "text"), Block("\x07 ", 3, "text")])
        == []
    )


def test_text_without_control_chars_unchanged():
    blocks = [
        Block("§ 1 Versicherte Sachen", 2, "heading"),
        Block("Versichert ist der Hausrat.\nZeile zwei.", 2, "text"),
    ]
    assert remove_control_chars(blocks) == blocks


# --- remove_table_of_contents ---


def test_toc_removed_until_next_heading():
    blocks = [
        Block("Inhaltsverzeichnis", 14, "heading"),
        Block("§1 Versicherte Gefahren", 14, "text"),
        Block("15", 14, "text"),
        Block("§2 Brand", 14, "text"),
        Block("A. Allgemeine Hausrat-Versicherungsbedingungen", 15, "heading"),
        Block("§1 Versicherte Gefahren und Schäden", 15, "heading"),
        Block("Versichert sind ...", 15, "text"),
    ]
    assert remove_table_of_contents(blocks) == blocks[4:]


def test_heading_before_toc_kept():
    blocks = [
        Block("VIII Allgemeine Hausrat-Versicherungsbedingungen", 14, "heading"),
        Block("Inhalt", 14, "heading"),
        Block("§1 Brand 15", 14, "text"),
        Block("§1 Brand", 15, "heading"),
    ]
    assert remove_table_of_contents(blocks) == [blocks[0], blocks[3]]


def test_without_toc_unchanged():
    blocks = [
        Block("§ 1 Versicherte Sachen", 2, "heading"),
        Block("Inhalt und Umfang des Versicherungsschutzes", 2, "text"),
    ]
    assert remove_table_of_contents(blocks) == blocks


def test_removes_soft_hyphen_and_following_space():
    blocks = [Block("ausdrücklich verein\xad bart", 80, "text")]
    assert remove_soft_hyphens(blocks)[0].text == "ausdrücklich vereinbart"


def test_removes_soft_hyphen_without_space():
    blocks = [Block("verein\xadbart", 80, "text")]
    assert remove_soft_hyphens(blocks)[0].text == "vereinbart"


def test_removes_soft_hyphen_before_line_break():
    blocks = [Block("verein\xad\nbart", 80, "text")]
    assert remove_soft_hyphens(blocks)[0].text == "vereinbart"


def test_keeps_normal_hyphen_and_page_and_kind():
    blocks = [Block("Hausrat-Versicherung", 3, "heading")]
    assert remove_soft_hyphens(blocks) == [Block("Hausrat-Versicherung", 3, "heading")]
