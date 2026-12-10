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
