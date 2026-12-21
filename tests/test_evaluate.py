from typing import Any

import pytest

from avb.evaluate import (
    Expected,
    Question,
    QuestionType,
    answer_metrics,
    changed_verdicts,
    correctness_counts,
    expected_without_chunk,
    is_hit,
    load_questions,
    refusal_counts,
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


def test_load_questions_reads_expected_and_answer_key(tmp_path) -> None:
    path = tmp_path / "questions.jsonl"
    path.write_text(
        '{"id": "q01", "de": "Frage?", "en": "Question?", '
        '"expected": [{"file": "hausrat_vhv.pdf", "page": 52}], "type": "fact", '
        '"answer_key": "Yes."}\n'
        "\n"
        '{"id": "q26", "de": "Wie alt bist du?", "en": "How old are you?", '
        '"expected": [], "type": "refusal"}\n',
        encoding="utf-8",
    )
    questions = load_questions(path)
    assert [q.id for q in questions] == ["q01", "q26"]
    assert questions[0].expected == [Expected("hausrat_vhv.pdf", 52)]
    assert questions[0].answer_key == "Yes."
    assert questions[1].answer_key is None


RESULTS: list[dict[str, Any]] = [
    {"type": "refusal", "best_distance": 0.70},
    {"type": "refusal", "best_distance": 0.55},
    {"type": "fact", "best_distance": 0.68},
    {"type": "fact", "best_distance": 0.40},
]


def test_refusal_above_threshold_is_correct() -> None:
    results = [{"type": "refusal", "best_distance": 0.70}]
    assert refusal_counts(results, 0.60) == (1, 0)


def test_refusal_below_threshold_is_not_counted() -> None:
    results = [{"type": "refusal", "best_distance": 0.55}]
    assert refusal_counts(results, 0.60) == (0, 0)


def test_answerable_above_threshold_is_wrong() -> None:
    results = [{"type": "fact", "best_distance": 0.68}]
    assert refusal_counts(results, 0.60) == (0, 1)


def test_distance_at_threshold_is_not_refused() -> None:
    results = [{"type": "refusal", "best_distance": 0.70}]
    assert refusal_counts(results, 0.70) == (0, 0)


def test_mixed_results() -> None:
    assert refusal_counts(RESULTS, 0.60) == (1, 1)
    assert refusal_counts(RESULTS, 0.70) == (0, 0)


# ---answer_metrics---

ANSWER_EXPECTED = [{"file": "a.pdf", "page": 1}]

ANSWER_RESULTS: list[dict[str, Any]] = [
    {
        "type": "fact",
        "not_in_documents": False,
        "expected": ANSWER_EXPECTED,
        "citations": [
            {"file": "a.pdf", "page": 1, "verified": True},
            {"file": "a.pdf", "page": 9, "verified": False},
        ],
    },
    {
        "type": "fact",
        "not_in_documents": False,
        "expected": ANSWER_EXPECTED,
        "citations": [{"file": "b.pdf", "page": 2, "verified": True}],
    },
    {
        "type": "fact",
        "not_in_documents": True,
        "expected": ANSWER_EXPECTED,
        "citations": [],
    },
    {"type": "refusal", "not_in_documents": True, "expected": [], "citations": []},
]


def test_answer_metrics_mixed() -> None:
    assert answer_metrics(ANSWER_RESULTS) == {
        "quote_accuracy": (2, 3),
        "expected_source_cited": (1, 3),
        "false_not_found": (1, 3),
        "correct_refusal": (1, 1),
    }


def test_answer_metrics_skips_errors() -> None:
    results = [*ANSWER_RESULTS, {"type": "fact", "error": "timeout"}]
    assert answer_metrics(results) == answer_metrics(ANSWER_RESULTS)


def test_answer_metrics_empty() -> None:
    assert answer_metrics([]) == {
        "quote_accuracy": (0, 0),
        "expected_source_cited": (0, 0),
        "false_not_found": (0, 0),
        "correct_refusal": (0, 0),
    }


# ---correctness_counts---


def test_counts_each_verdict() -> None:
    assert correctness_counts(
        [
            {"verdict": "correct"},
            {"verdict": "correct"},
            {"verdict": "correct"},
            {"verdict": "partial"},
            {"verdict": "partial"},
            {"verdict": "incorrect"},
        ]
    ) == {"correct": (3, 6), "partial": (2, 6), "incorrect": (1, 6)}


def test_empty_list_returns_all_0() -> None:
    assert correctness_counts([]) == {
        "correct": (0, 0),
        "partial": (0, 0),
        "incorrect": (0, 0),
    }


def test_typo_raises_value_error() -> None:
    with pytest.raises(ValueError):
        correctness_counts([{"verdict": "incorect"}])


# ---changed_verdicts---


def test_same_verdict_before_and_after() -> None:
    assert (
        changed_verdicts(
            [{"question_id": "q10", "lang": "de", "verdict": "incorrect"}],
            [{"question_id": "q10", "lang": "de", "verdict": "incorrect"}],
        )
        == []
    )


JUDGED_BEFORE = [
    {"question_id": "q10", "lang": "de", "verdict": "incorrect"},
    {"question_id": "q01", "lang": "en", "verdict": "partial"},
]
JUDGED_AFTER = [
    {"question_id": "q10", "lang": "de", "verdict": "correct"},
    {"question_id": "q01", "lang": "en", "verdict": "incorrect"},
]


def test_improved_and_regressed_verdicts_in_result() -> None:
    assert changed_verdicts(JUDGED_BEFORE, JUDGED_AFTER) == [
        ("q01", "en", "partial", "incorrect"),
        ("q10", "de", "incorrect", "correct"),
    ]


def test_keys_in_only_one_file_are_skipped() -> None:
    assert (
        changed_verdicts(
            [{"question_id": "q10", "lang": "de", "verdict": "incorrect"}],
            [{"question_id": "q11", "lang": "de", "verdict": "incorrect"}],
        )
        == []
    )
