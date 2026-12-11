"""Retrieval eval: hit@5 per language and search mode.

Run from anywhere: uv run --env-file .env python evals/run_evals.py
"""

import json
import statistics
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from avb.bm25 import build_index
from avb.config import get_dsn
from avb.embed import embed_texts
from avb.evaluate import expected_without_chunk, is_hit, load_questions
from avb.retrieve import Mode, retrieve
from avb.store import chunk_start_pages, connect, load_chunks

EVALS_DIR = Path(__file__).parent
QUESTIONS = EVALS_DIR / "questions.jsonl"
RESULTS_DIR = EVALS_DIR / "results"

K = 5
LANGUAGES = ("de", "en")
MODES: tuple[Mode, ...] = ("vector", "bm25", "hybrid")


def run_evals() -> None:
    questions = load_questions(QUESTIONS)
    answerable = [q for q in questions if q.type != "refusal"]

    # One embedding call per language for all questions.
    vectors: dict[tuple[str, str], list[float]] = {}
    for lang in LANGUAGES:
        texts = [q.de if lang == "de" else q.en for q in questions]
        for question, vector in zip(
            questions, embed_texts(texts, "search_query"), strict=True
        ):
            vectors[(question.id, lang)] = vector

    hit_counts = {(lang, mode): 0 for lang in LANGUAGES for mode in MODES}
    results: list[dict] = []

    with connect(get_dsn()) as connection:
        for qid, expected in expected_without_chunk(
            questions, chunk_start_pages(connection)
        ):
            print(
                f"WARN {qid}: {expected.file} p.{expected.page} "
                "- no chunk starts on this page"
            )

        index = build_index(load_chunks(connection))

        for question in questions:
            for lang in LANGUAGES:
                text = question.de if lang == "de" else question.en
                for mode in MODES:
                    hits = retrieve(
                        conn=connection,
                        index=None if mode == "vector" else index,
                        question=text,
                        query_vector=vectors[(question.id, lang)],
                        mode=mode,
                        k=K,
                    )
                    hit = is_hit(hits, question.expected)
                    if hit:
                        hit_counts[(lang, mode)] += 1
                    results.append(
                        {
                            "id": question.id,
                            "type": question.type,
                            "lang": lang,
                            "mode": mode,
                            "hit": hit,
                            "best_distance": min(
                                (h.distance for h in hits), default=None
                            ),
                            "found": [[h.file, h.page] for h in hits],
                            "expected": [asdict(e) for e in question.expected],
                        }
                    )

    print_report(results, hit_counts, len(answerable))
    save_results(results)


def print_report(
    results: list[dict], hit_counts: dict[tuple[str, str], int], total: int
) -> None:
    print(f"\nhit@{K} ({total} answerable questions)\n")
    print(f"{'mode':<8} {'DE':>12} {'EN':>12}")
    for mode in MODES:
        cells = [
            f"{hit_counts[(lang, mode)]}/{total} ({hit_counts[(lang, mode)] / total:.0%})"
            for lang in LANGUAGES
        ]
        print(f"{mode:<8} {cells[0]:>12} {cells[1]:>12}")

    print("\nMisses:")
    for r in results:
        if r["type"] != "refusal" and not r["hit"]:
            found = ", ".join(f"{file} p.{page}" for file, page in r["found"]) or "-"
            print(f"  {r['id']} {r['lang']} {r['mode']:<6} found: {found}")

    # Preview for the refusal threshold (decided in the next step).
    print("\nBest distance per question, vector mode:")
    for lang in LANGUAGES:
        for label, refusal in (("answerable", False), ("refusal", True)):
            distances = [
                r["best_distance"]
                for r in results
                if r["lang"] == lang
                and r["mode"] == "vector"
                and (r["type"] == "refusal") == refusal
                and r["best_distance"] is not None
            ]
            if distances:
                print(
                    f"  {lang} {label:<10} median {statistics.median(distances):.3f}"
                    f"  max {max(distances):.3f}  min {min(distances):.3f}"
                )


def save_results(results: list[dict]) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{datetime.now():%Y-%m-%d_%H%M}.json"
    path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {len(results)} results to {path}")


if __name__ == "__main__":
    run_evals()
