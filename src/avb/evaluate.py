import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from avb.retrieve import Hit

QuestionType = Literal["fact", "cross", "named", "exact", "refusal"]


@dataclass
class Expected:
    file: str
    page: int


@dataclass
class Question:
    id: str
    de: str
    en: str
    expected: list[Expected]
    type: QuestionType
    answer_key: str | None = None


def is_hit(hits: list[Hit], expected: list[Expected]) -> bool:
    return any(Expected(hit.file, hit.page) in expected for hit in hits)


def load_questions(path: Path) -> list[Question]:
    questions: list[Question] = []
    with open(path, encoding="utf-8") as json_file:
        for line in json_file:
            if not line.strip():
                continue
            data = json.loads(line)
            questions.append(
                Question(
                    id=data["id"],
                    de=data["de"],
                    en=data["en"],
                    expected=[
                        Expected(file=e["file"], page=e["page"])
                        for e in data["expected"]
                    ],
                    type=data["type"],
                    answer_key=data.get("answer_key"),
                )
            )
    return questions


def expected_without_chunk(
    questions: list[Question], start_pages: set[tuple[str, int]]
) -> list[tuple[str, Expected]]:
    entries: list[tuple[str, Expected]] = []
    for question in questions:
        for expected in question.expected:
            if (expected.file, expected.page) not in start_pages:
                entries.append((question.id, expected))
    return entries


def refusal_counts(results: list[dict[str, Any]], threshold: float) -> tuple[int, int]:
    correct = 0
    wrong = 0
    for result in results:
        refused = result["best_distance"] > threshold
        if not refused:
            continue
        if result["type"] == "refusal":
            correct += 1
        else:
            wrong += 1
    return correct, wrong


def answer_metrics(results: list[dict[str, Any]]) -> dict[str, tuple[int, int]]:
    """Count answer-quality metrics as (count, total) pairs."""

    verified_quotes = 0
    all_quotes = 0
    expected_cited = 0
    false_not_found = 0
    correct_refusals = 0
    n_answerable = 0
    n_refusal = 0

    for result in results:
        if "error" in result:
            continue
        if result["type"] == "refusal":
            n_refusal += 1
            if result["not_in_documents"]:
                correct_refusals += 1
            continue

        n_answerable += 1
        if result["not_in_documents"]:
            false_not_found += 1

        citations = result["citations"]
        all_quotes += len(citations)
        verified_quotes += sum(1 for c in citations if c["verified"])

        expected = {(e["file"], e["page"]) for e in result["expected"]}
        if any((c["file"], c["page"]) in expected for c in citations):
            expected_cited += 1

    return {
        "quote_accuracy": (verified_quotes, all_quotes),
        "expected_source_cited": (expected_cited, n_answerable),
        "false_not_found": (false_not_found, n_answerable),
        "correct_refusal": (correct_refusals, n_refusal),
    }


def correctness_counts(results: list[dict[str, Any]]) -> dict[str, tuple[int, int]]:
    """Count judge verdicts as (count, total) pairs.

    Callers filter by language; each result needs a "verdict" key.
    """
    counts = {"correct": 0, "partial": 0, "incorrect": 0}
    for result in results:
        verdict = result["verdict"]
        if verdict not in counts:
            raise ValueError(f"unknown verdict {verdict!r}")
        counts[verdict] += 1

    total = len(results)
    return {verdict: (count, total) for verdict, count in counts.items()}


def changed_verdicts(
    before: list[dict[str, Any]], after: list[dict[str, Any]]
) -> list[tuple[str, str, str, str]]:
    """Return (question_id, lang, old_verdict, new_verdict) for every answer
    whose verdict changed, sorted by question_id and lang."""
    before_map = {(r["question_id"], r["lang"]): r["verdict"] for r in before}
    after_map = {(r["question_id"], r["lang"]): r["verdict"] for r in after}
    common = before_map.keys() & after_map.keys()

    changed: list[tuple[str, str, str, str]] = []
    for question_id, lang in sorted(common):
        old = before_map[(question_id, lang)]
        new = after_map[(question_id, lang)]
        if old != new:
            changed.append((question_id, lang, old, new))
    return changed
