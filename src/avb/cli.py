import argparse
import sys
from pathlib import Path

from avb.extract import convert, to_blocks


def ingest(data_dir: Path) -> None:
    if not data_dir.is_dir():
        print("ERROR: directory does not exist", file=sys.stderr)
        sys.exit(1)

    pdfs = sorted(data_dir.glob("*.pdf"))
    if not pdfs:
        print("ERROR: no pdf files found", file=sys.stderr)
        sys.exit(1)
    for pdf in pdfs:
        doc = convert(pdf, data_dir / "converted")
        blocks = to_blocks(doc)
        headings = sum(b.kind == "heading" for b in blocks)
        print(f"{pdf.name}: {len(blocks)} blocks with {headings} headings")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="avb",
        description="Inserts PDF files as chunks into embedded vectors into postgres",
    )
    commands = parser.add_subparsers(dest="command")
    ingest_parser = commands.add_parser(
        "ingest", help="ingest takes one positional argument: the data directory"
    )
    ingest_parser.add_argument("directory")
    args = parser.parse_args()
    if args.command == "ingest":
        ingest(Path(args.directory))
    else:
        parser.print_help()
