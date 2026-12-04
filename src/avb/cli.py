import argparse
import sys
from pathlib import Path

from avb.chunk import check_numbering, chunk_blocks
from avb.cleanup import (
    merge_hyphenated,
    remove_control_chars,
    remove_repeated,
    remove_table_of_contents,
)
from avb.extract import convert, to_blocks
from avb.sources import load_sources, source_for


def ingest(data_dir: Path, sources_csv: Path) -> None:
    if not data_dir.is_dir():
        print("ERROR: directory does not exist", file=sys.stderr)
        sys.exit(1)

    pdfs = sorted(data_dir.glob("*.pdf"))
    if not pdfs:
        print("ERROR: no pdf files found", file=sys.stderr)
        sys.exit(1)
    sources = load_sources(sources_csv)
    for pdf in pdfs:
        source = source_for(pdf=pdf, sources=sources)
        doc = convert(pdf, data_dir / "converted")
        blocks = to_blocks(doc)
        without_control_chars = remove_control_chars(blocks)
        without_toc = remove_table_of_contents(without_control_chars)
        without_repeats = remove_repeated(without_toc)
        merged_blocks = merge_hyphenated(without_repeats)
        headings = sum(b.kind == "heading" for b in merged_blocks)
        print(
            f"insurer: {source.insurer} with {source.product} "
            f"{pdf.name}: {len(blocks)} blocks → {len(merged_blocks)} "
            f"(ctrl -{len(blocks) - len(without_control_chars)}, "
            f"toc -{len(without_control_chars) - len(without_toc)}, "
            f"repeat -{len(without_toc) - len(without_repeats)}, "
            f"merged -{len(without_repeats) - len(merged_blocks)}), "
            f"{headings} headings"
        )
        warnings = check_numbering(merged_blocks)
        chunks = chunk_blocks(merged_blocks)
        print(f"{len(chunks)} Chunks created")
        for warning in warnings:
            print(f"  WARN {warning}", file=sys.stderr)
        for chunk in chunks[:3]:
            print(f"  p.{chunk.page} {chunk.clause}: {chunk.preview()}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="avb",
        description="Inserts PDF files as chunks into embedded vectors into postgres",
    )
    commands = parser.add_subparsers(dest="command")
    ingest_parser = commands.add_parser("ingest", help="Ingest AVB PDFs")
    ingest_parser.add_argument("directory", type=Path)
    ingest_parser.add_argument(
        "--source", default="sources.csv", type=Path, help="Path to sources.csv"
    )

    args = parser.parse_args()
    if args.command == "ingest":
        ingest(args.directory, args.source)
    else:
        parser.print_help()
