from avb.answer import Citation, parse_answer, verify_quote
from avb.retrieve import Hit

CHUNK = "Für Fahrräder und Fahrradanhänger erstreckt sich der\nVersicherungsschutz auch auf Diebstahl."

# Letter-spaced text as Docling extracts it (phv_haftpflichtkasse p.17)
SPACED_CHUNK = (
    "aufgrund\ng e s e t z l i c h e r H a f t p f l i c h t b e s t i m m u n g e n "
    "p r i v a t r e c h t l i c h e n I n h a l t s"
)


# ---verify_quote---


def test_line_break_in_chunk_matches_space_in_quote():
    assert verify_quote("erstreckt sich der Versicherungsschutz", CHUNK) is True


def test_multiple_spaces_and_tabs_are_ignored():
    chunk = "erstreckt sich  der\n\tVersicherungsschutz"
    assert verify_quote("erstreckt  sich der   Versicherungsschutz", chunk) is True


def test_letter_spaced_text_matches_normal_quote():
    quote = "aufgrund gesetzlicher Haftpflichtbestimmungen privatrechtlichen Inhalts"
    assert verify_quote(quote, SPACED_CHUNK) is True


def test_changed_word_in_letter_spaced_text_is_not_verified():
    assert (
        verify_quote("aufgrund gesetzliche Haftpflichtbestimmungen", SPACED_CHUNK)
        is False
    )


def test_verifies_quote():
    assert verify_quote("Für Fahrräder und Fahrradanhänger", CHUNK) is True


def test_does_not_verify_wrong_quote():
    assert verify_quote("Für Autos und Fahrradanhänger", CHUNK) is False


def test_does_not_verify_empty_quote():
    assert verify_quote("", CHUNK) is False
    assert verify_quote("   ", CHUNK) is False
    assert verify_quote(" \n\t ", CHUNK) is False


def test_quote_with_invented_ending_is_not_verified():
    assert verify_quote(CHUNK + " und mehr", CHUNK) is False


# ---parse_answer---

HITS = [
    Hit(1, 0.4, "VHV", "hausrat", "hausrat_vhv.pdf", 80, None, CHUNK),
    Hit(2, 0.5, "VPV", "hausrat", "hausrat_vpv.pdf", 31, None, "Anderer Text."),
]


def tool_input(*citations: dict) -> dict:
    return {"answer": "Ja.", "not_in_documents": False, "citations": list(citations)}


def first_citation(source: int, quote: str) -> Citation:
    answer = parse_answer(tool_input({"source": source, "quote": quote}), HITS)
    return answer.citations[0]


def test_parse_answer_with_verified_quote():
    citation = first_citation(1, "Für Fahrräder und Fahrradanhänger")
    assert citation.hit is HITS[0]
    assert citation.verified is True


def test_invented_quote_is_not_verified():
    citation = first_citation(1, "Fahrräder sind immer versichert")
    assert citation.hit is HITS[0]
    assert citation.verified is False


def test_unknown_source_has_no_hit():
    citation = first_citation(7, "Anderer Text.")
    assert citation.hit is None
    assert citation.verified is False


def test_not_in_documents_returns_no_citations():
    answer = parse_answer(
        {"answer": "Steht nicht drin.", "not_in_documents": True, "citations": []}, HITS
    )
    assert answer.citations == []
    assert answer.not_in_documents is True


def test_keeps_answer_text_unchanged():
    answer = parse_answer(tool_input(), HITS)
    assert answer.text == "Ja."


def test_source_zero_does_not_pick_last_hit():
    citation = first_citation(0, "Anderer Text.")
    assert citation.hit is None
    assert citation.verified is False
