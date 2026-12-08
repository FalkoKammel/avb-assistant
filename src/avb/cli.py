import argparse
import os
import sys
from pathlib import Path
from typing import Literal

from avb.answer import MAX_DISTANCE, generate_answer
from avb.bm25 import build_index, search_bm25
from avb.chunk import check_numbering, chunk_blocks, context_text
from avb.cleanup import (
    merge_hyphenated,
    remove_control_chars,
    remove_repeated,
    remove_soft_hyphens,
    remove_table_of_contents,
)
from avb.embed import embed_texts
from avb.extract import convert, to_blocks
from avb.retrieve import Hit, fetch_hits, hybrid_search, search
from avb.sources import Source, load_sources, source_for
from avb.store import connect, create_schema, load_chunks, replace_file


def get_dsn() -> str:
    dsn = os.environ.get("DATABASE_URL")
    if dsn is None:
        print("ERROR: DATABASE_URL not set (use --env-file .env)", file=sys.stderr)
        sys.exit(1)
    return dsn


def ingest(data_dir: Path, sources_csv: Path) -> None:
    dsn = get_dsn()

    if not data_dir.is_dir():
        print("ERROR: directory does not exist", file=sys.stderr)
        sys.exit(1)

    pdfs = sorted(data_dir.glob("*.pdf"))
    if not pdfs:
        print("ERROR: no pdf files found", file=sys.stderr)
        sys.exit(1)
    sources = load_sources(sources_csv)
    sources_by_pdf: dict[str, Source] = {}
    for pdf in pdfs:
        source = source_for(pdf=pdf, sources=sources)
        sources_by_pdf[pdf.name] = source

    with connect(dsn) as connection:
        create_schema(connection)
        for pdf in pdfs:
            doc = convert(pdf, data_dir / "converted")
            blocks = to_blocks(doc)
            without_soft_hyphens = remove_soft_hyphens(blocks)
            without_control_chars = remove_control_chars(without_soft_hyphens)
            without_toc = remove_table_of_contents(without_control_chars)
            without_repeats = remove_repeated(without_toc)
            merged_blocks = merge_hyphenated(without_repeats)
            headings = sum(b.kind == "heading" for b in merged_blocks)
            source = sources_by_pdf[pdf.name]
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
            vectors = embed_texts(
                [context_text(chunk, source) for chunk in chunks], "search_document"
            )
            replace_file(
                conn=connection,
                source=source,
                file=pdf.name,
                chunks=chunks,
                vectors=vectors,
            )


def ask(
    question: str,
    k: int,
    insurer: str | None,
    product: str | None,
    mode: Literal["vector", "bm25", "hybrid"],
    retrieve_only: bool,
) -> None:
    dsn = get_dsn()

    embedded_question = embed_texts([question], "search_query")[0]
    hits: list[Hit] = []
    with connect(dsn) as connection:
        if mode == "vector":
            hits = search(
                conn=connection,
                query_vector=embedded_question,
                k=k,
                insurer=insurer,
                product=product,
            )
        else:
            index = build_index(load_chunks(connection))
            if mode == "bm25":
                chunk_ids = search_bm25(
                    index=index,
                    question=question,
                    k=k,
                    insurer=insurer,
                    product=product,
                )
                hits = fetch_hits(
                    conn=connection,
                    chunk_ids=chunk_ids,
                    query_vector=embedded_question,
                )
            else:
                hits = hybrid_search(
                    conn=connection,
                    index=index,
                    question=question,
                    query_vector=embedded_question,
                    k=k,
                    insurer=insurer,
                    product=product,
                )

    for hit in hits:
        print(
            f"{hit.distance:.3f} {hit.insurer} {hit.product} p.{hit.page} "
            f"{hit.clause or '-'} | {hit.preview()}"
        )

    if retrieve_only:
        return

    if not hits or min(hit.distance for hit in hits) > MAX_DISTANCE:
        print("\nNot in the documents.")
        return

    answer = generate_answer(question, hits)
    print(f"\n{answer.text}\n")
    for citation in answer.citations:
        mark = "✓" if citation.verified else "✗"
        if citation.hit is None:
            print(f'{mark} [{citation.source}] unknown source | "{citation.quote}"')
        else:
            hit = citation.hit
            print(
                f"{mark} [{citation.source}] {hit.insurer} | {hit.product} | "
                f'p.{hit.page} | "{citation.quote}"'
            )


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="avb",
        description="Ingest AVB PDFs into Postgres and search them.",
    )
    commands = parser.add_subparsers(dest="command")

    ingest_parser = commands.add_parser("ingest", help="Ingest AVB PDFs")
    ingest_parser.add_argument("directory", type=Path)
    ingest_parser.add_argument(
        "--source", default="sources.csv", type=Path, help="Path to sources.csv"
    )

    ask_parser = commands.add_parser("ask", help="Answer a question from the AVB")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--insurer", help="Only chunks of this insurer")
    ask_parser.add_argument("--product", help="Only chunks of this product")
    ask_parser.add_argument(
        "--mode",
        default="hybrid",
        choices=["vector", "bm25", "hybrid"],
        help="vector, bm25 or hybrid search",
    )
    ask_parser.add_argument("--k", default=5, type=int, help="Number of hits")
    ask_parser.add_argument(
        "--retrieve-only",
        action="store_true",
        help="Only print the hits, do not call the model",
    )

    args = parser.parse_args()
    if args.command == "ingest":
        ingest(args.directory, args.source)
    elif args.command == "ask":
        ask(
            args.question,
            args.k,
            args.insurer,
            args.product,
            args.mode,
            args.retrieve_only,
        )
    else:
        parser.print_help()
