"""Re-check stored quotes with the current verify_quote."""

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from avb.answer import verify_quote
from avb.config import get_dsn
from avb.store import connect

RESULTS_DIR = Path(__file__).parent / "results"


def load_page_texts() -> dict[tuple[str, int], list[str]]:
    texts: dict[tuple[str, int], list[str]] = defaultdict(list)
    with connect(get_dsn()) as connection:
        for file, page, text in connection.execute(
            "SELECT file, page, text FROM chunks"
        ):
            texts[(file, page)].append(text)
    return texts


def reverify(path: Path) -> None:
    with path.open(encoding="utf-8") as f:
        results: list[dict[str, Any]] = json.load(f)
    texts = load_page_texts()

    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])  # old, new, total
    changed: list[str] = []
    for result in results:
        lang = result["lang"]
        for citation in result.get("citations", []):
            old = bool(citation["verified"])
            page_texts = texts.get((citation["file"], citation["page"]), [])
            new = any(verify_quote(citation["quote"], text) for text in page_texts)
            counts[lang][0] += old
            counts[lang][1] += new
            counts[lang][2] += 1
            if old != new:
                mark = "✗ → ✓" if new else "✓ → ✗"
                changed.append(
                    f"  {mark} {result['id']} {lang} {citation['file']} "
                    f"p.{citation['page']}: {citation['quote'][:80]}"
                )

    print(f"{path.name}\n")
    print(f"{'lang':<6}{'old':>10}{'new':>10}")
    for lang in sorted(counts):
        old, new, total = counts[lang]
        print(f"{lang:<6}{f'{old}/{total}':>10}{f'{new}/{total}':>10}")
    print("\nChanged:" if changed else "\nNo quote changed status.")
    for line in changed:
        print(line)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        answers_path = Path(sys.argv[1])
    else:
        answers_path = max(RESULTS_DIR.glob("answers_*.json"))
    reverify(answers_path)
