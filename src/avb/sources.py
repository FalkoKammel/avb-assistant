import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Source:
    insurer: str
    product: str
    version: str


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as csvfile:
        rows = csv.DictReader(csvfile)
        return list(rows)


def load_sources(path: Path) -> dict[str, Source]:
    rows = read_csv(path)
    sources: dict[str, Source] = {}
    for row in rows:
        sources[row["file"]] = Source(
            insurer=row["insurer"], product=row["product"], version=row["version"]
        )
    return sources


def source_for(pdf: Path, sources: dict[str, Source]) -> Source:
    res = sources.get(pdf.name)
    if res is None:
        raise ValueError(f"{pdf.name} not found in sources.csv")
    return res
