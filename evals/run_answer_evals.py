import json
from datetime import datetime
from pathlib import Path
from typing import Any

from avb.answer import generate_answer, verify_quote
from avb.bm25 import build_index
from avb.config import get_dsn
from avb.embed import embed_texts
from avb.evaluate import answer_metrics, load_questions
from avb.retrieve import retrieve
from avb.service import MAX_DISTANCE
from avb.store import connect, load_chunks

EVALS_DIR = Path(__file__).parent
QUESTIONS = EVALS_DIR / "questions.jsonl"
RESULTS_DIR = EVALS_DIR / "results"

K = 5
LANGUAGES = ("de", "en")


def run_answer_evals() -> None:
    questions = load_questions(QUESTIONS)

    vectors: dict[tuple[str, str], list[float]] = {}
    for lang in LANGUAGES:
        texts = [q.de if lang == "de" else q.en for q in questions]
        for question, vector in zip(
            questions, embed_texts(texts, "search_query"), strict=True
        ):
            vectors[(question.id, lang)] = vector

    results: list[dict[str, Any]] = []
    with connect(get_dsn()) as connection:
        index = build_index(load_chunks(connection))
        for question in questions:
            for lang in LANGUAGES:
                text = question.de if lang == "de" else question.en
                result: dict[str, Any] = {
                    "id": question.id,
                    "type": question.type,
                    "lang": lang,
                    "expected": [
                        {"file": e.file, "page": e.page} for e in question.expected
                    ],
                }
                print(f"{question.id} {lang} ...", flush=True)
                try:
                    hits = retrieve(
                        conn=connection,
                        index=index,
                        question=text,
                        query_vector=vectors[(question.id, lang)],
                        mode="hybrid",
                        k=K,
                    )
                    best_distance = min(h.distance for h in hits)
                    answer = generate_answer(question=text, hits=hits)
                    citations = []
                    for citation in answer.citations:
                        hit = hits[citation.source - 1]
                        citations.append(
                            {
                                "file": hit.file,
                                "page": hit.page,
                                "quote": citation.quote,
                                "verified": verify_quote(citation.quote, hit.text),
                            }
                        )
                    result |= {
                        "best_distance": best_distance,
                        "threshold_refused": best_distance > MAX_DISTANCE,
                        "not_in_documents": answer.not_in_documents,
                        "text": answer.text,
                        "citations": citations,
                    }
                except Exception as error:  # noqa: BLE001 - keep the paid results
                    result["error"] = repr(error)
                results.append(result)

    print_metrics(results)

    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"answers_{datetime.now():%Y-%m-%d_%H%M}.json"
    with path.open("w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {len(results)} results to {path}")


def print_metrics(results: list[dict[str, Any]]) -> None:
    errors = [r for r in results if "error" in r]
    for r in errors:
        print(f"ERROR {r['id']} {r['lang']}: {r['error']}")

    print(f"\n{'metric':<24}{'DE':>10}{'EN':>10}")
    by_lang = {
        lang: answer_metrics([r for r in results if r["lang"] == lang])
        for lang in LANGUAGES
    }
    for name in by_lang["de"]:
        cells = [
            f"{by_lang[lang][name][0]}/{by_lang[lang][name][1]}" for lang in LANGUAGES
        ]
        print(f"{name:<24}{cells[0]:>10}{cells[1]:>10}")


if __name__ == "__main__":
    run_answer_evals()
