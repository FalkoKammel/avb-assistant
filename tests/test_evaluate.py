from avb.evaluate import (
    Expected,
    Question,
    QuestionType,
    expected_without_chunk,
    is_hit,
    load_questions,
)
from avb.retrieve import Hit


def hit(file: str, page: int) -> Hit:
    return Hit(
        id=1,
        distance=0.4,
        insurer="VHV",
        product="hausrat",
        file=file,
        page=page,
        clause=None,
        text="",
    )


EXPECTED = [
    Expected("hausrat_haftpflichtkasse.pdf", 29),
    Expected("hausrat_vhv.pdf", 52),
]


def test_hit_with_matching_file_and_page():
    hits = [hit("phv_vhv.pdf", 72), hit("hausrat_vhv.pdf", 52)]
    assert is_hit(hits, EXPECTED) is True


def test_right_file_but_wrong_page_is_no_hit():
    hits = [hit("hausrat_vhv.pdf", 48), hit("hausrat_vhv.pdf", 11)]
    assert is_hit(hits, EXPECTED) is False


def test_right_page_but_wrong_file_is_no_hit():
    hits = [hit("hausrat_vpv.pdf", 29)]
    assert is_hit(hits, EXPECTED) is False


def test_no_hits_is_no_hit():
    assert is_hit([], EXPECTED) is False


def test_nothing_expected_is_no_hit():
    assert is_hit([hit("hausrat_vhv.pdf", 52)], []) is False


# --- expected_without_chunk ---

START_PAGES = {
    ("hausrat_haftpflichtkasse.pdf", 29),
    ("hausrat_vhv.pdf", 52),
    ("hausrat_vpv.pdf", 31),
}


def question(
    id: str, expected: list[Expected], type: QuestionType = "cross"
) -> Question:
    return Question(id=id, de="Frage", en="Question", expected=expected, type=type)


def test_all_expected_pages_have_a_chunk():
    questions = [
        question(
            "q31",
            [
                Expected("hausrat_haftpflichtkasse.pdf", 29),
                Expected("hausrat_vhv.pdf", 52),
            ],
        )
    ]
    assert expected_without_chunk(questions, START_PAGES) == []


def test_reports_expected_page_without_chunk():
    questions = [
        question(
            "q31",
            [
                Expected("hausrat_haftpflichtkasse.pdf", 29),
                Expected("hausrat_vhv.pdf", 53),
            ],
        )
    ]
    assert expected_without_chunk(questions, START_PAGES) == [
        ("q31", Expected("hausrat_vhv.pdf", 53))
    ]


def test_refusal_question_without_expected_gives_no_warning():
    questions = [question("q26", [], type="refusal")]
    assert expected_without_chunk(questions, START_PAGES) == []


# --- load_questions ---


def test_load_questions_turns_expected_into_objects(tmp_path):
    path = tmp_path / "questions.jsonl"
    path.write_text(
        '{"id": "q01", "de": "Frage?", "en": "Question?", '
        '"expected": [{"file": "hausrat_vhv.pdf", "page": 52}], "type": "fact"}\n'
        "\n"
        '{"id": "q26", "de": "Wie alt bist du?", "en": "How old are you?", '
        '"expected": [], "type": "refusal"}\n',
        encoding="utf-8",
    )
    questions = load_questions(path)
    assert [q.id for q in questions] == ["q01", "q26"]
    assert questions[0].expected == [Expected("hausrat_vhv.pdf", 52)]
    assert questions[1].expected == []
