import csv
import sys
import urllib.error
import urllib.request
from pathlib import Path

DATA_DIR = Path("data")


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as csvfile:
        rows = csv.DictReader(csvfile)
        return list(rows)


def download(file: str, url: str) -> str:
    target = DATA_DIR / file
    if target.exists():
        print(f"skip {file}")
        return "skip"
    try:
        response = urllib.request.urlopen(url, timeout=30)
        downloaded_file = response.read()
        if not downloaded_file.startswith(b"%PDF-"):
            print(f"ERROR {file}: not a PDF")
            return "error"
        target.write_bytes(downloaded_file)
    except urllib.error.URLError as e:
        print(f"ERROR {file}: {e.reason}")
        return "error"
    print(f"ok {file}")
    return "ok"


def main() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    errors = 0
    for row in read_csv("sources.csv"):
        res = download(file=row["file"], url=row["url"])
        if res == "error":
            errors += 1
    if errors > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
