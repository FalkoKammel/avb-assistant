import argparse
import json
from pathlib import Path

from avb.evaluate import changed_verdicts, correctness_counts


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare the verdicts of two judge runs."
    )
    parser.add_argument("before", type=Path, help="judged_*.json of the earlier run")
    parser.add_argument("after", type=Path, help="judged_*.json of the later run")
    args = parser.parse_args()

    with args.before.open(encoding="utf-8") as f:
        results_before: list[dict[str, str]] = json.load(f)
    with args.after.open(encoding="utf-8") as f:
        results_after: list[dict[str, str]] = json.load(f)

    keys_before = {(r["question_id"], r["lang"]) for r in results_before}
    keys_after = {(r["question_id"], r["lang"]) for r in results_after}
    only_one = sorted(keys_before ^ keys_after)

    changed = changed_verdicts(results_before, results_after)
    print(f"{args.before.name} -> {args.after.name}")
    print(f"{len(changed)} changed verdicts\n")
    for qid, lang, old, new in changed:
        print(f"{qid} {lang}: {old} -> {new}")

    if only_one:
        missing = ", ".join(f"{qid} {lang}" for qid, lang in only_one)
        print(f"\nin only one run (not compared): {missing}")

    print()
    for lang in ("de", "en"):
        counts_before = correctness_counts(
            [r for r in results_before if r["lang"] == lang]
        )
        counts_after = correctness_counts(
            [r for r in results_after if r["lang"] == lang]
        )
        parts = [
            f"{verdict} {count}/{total} -> {counts_after[verdict][0]}/"
            f"{counts_after[verdict][1]}"
            for verdict, (count, total) in counts_before.items()
        ]
        print(f"{lang}   " + "   ".join(parts))


if __name__ == "__main__":
    main()
