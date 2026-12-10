import json
from pathlib import Path

from avb.evaluate import refusal_counts

RESULTS_DIR = Path(__file__).parent / "results"
MODE = "hybrid"
THRESHOLDS = [round(0.50 + 0.02 * i, 2) for i in range(16)]  # 0.50 .. 0.80


def calibrate_threshold() -> None:
    latest = sorted(RESULTS_DIR.glob("*.json"))[-1]
    with latest.open(encoding="utf-8") as f:
        results = json.load(f)
    print(f"Results: {latest.name}, mode {MODE}")

    for lang in ("de", "en"):
        rows = [r for r in results if r["lang"] == lang and r["mode"] == MODE]
        n_refusal = sum(1 for r in rows if r["type"] == "refusal")
        n_answerable = len(rows) - n_refusal

        print(f"\n{lang}  threshold  correct refusals  wrong refusals")
        for threshold in THRESHOLDS:
            correct, wrong = refusal_counts(rows, threshold)
            print(
                f"    {threshold:>9.2f}  {correct:>10}/{n_refusal}  {wrong:>11}/{n_answerable}"
            )


if __name__ == "__main__":
    calibrate_threshold()
