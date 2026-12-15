from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from pydantic import BaseModel

from avb import service
from avb.bm25 import Bm25Index, build_index
from avb.config import get_dsn
from avb.store import connect, load_chunks

Insurer = Literal["Haftpflichtkasse", "VHV", "VPV", "DEVK"]
Product = Literal["hausrat", "privathaftpflicht"]


@dataclass
class AppContext:
    dsn: str
    index: Bm25Index


@asynccontextmanager
async def app_lifespan(server: MCPServer) -> AsyncGenerator[AppContext, None]:
    dsn = get_dsn()
    with connect(dsn) as connection:
        index = build_index(load_chunks(connection))
    yield AppContext(dsn=dsn, index=index)


mcp = MCPServer("avb-assistant", lifespan=app_lifespan)


class SearchResult(BaseModel):
    distance: float
    insurer: str
    product: str
    file: str
    page: int
    clause: str | None
    text: str


class CitationResult(BaseModel):
    insurer: str
    product: str
    file: str
    page: int
    clause: str | None
    quote: str
    verified: bool


class AnswerResult(BaseModel):
    answer: str
    found: bool
    citations: list[CitationResult]


@mcp.tool()
def search_terms(
    ctx: Context[AppContext],
    query: str,
    insurer: Insurer | None = None,
    product: Product | None = None,
) -> list[SearchResult]:
    """Search German insurance terms (AVB) and return the 5 most relevant passages.

    The corpus covers home contents insurance (product "hausrat") and private
    liability insurance (product "privathaftpflicht") from the insurers
    Haftpflichtkasse, VHV, VPV and DEVK. Each result is a passage in the original
    German text with insurer, product, file, page and clause. A lower distance
    means a closer match.

    Use this tool to compare insurers (one call per insurer), to read the exact
    wording of a clause, or to run several searches in a row. The passages are
    raw search results: nothing is checked, and they may not answer the question.
    For a direct question about coverage, prefer ask_terms.
    The query can be German or English; German usually matches better.
    """
    state = ctx.request_context.lifespan_context
    with connect(state.dsn) as connection:
        hits = service.search(
            connection,
            state.index,
            query,
            insurer=insurer,
            product=product,
        )
    return [
        SearchResult(
            distance=hit.distance,
            insurer=hit.insurer,
            product=hit.product,
            file=hit.file,
            page=hit.page,
            clause=hit.clause,
            text=hit.text,
        )
        for hit in hits
    ]


@mcp.tool()
def ask_terms(
    ctx: Context[AppContext],
    query: str,
    insurer: Insurer | None = None,
    product: Product | None = None,
) -> AnswerResult:
    """Answer a question about German insurance terms (AVB) with quoted sources.

    The corpus covers home contents insurance (product "hausrat") and private
    liability insurance (product "privathaftpflicht") from the insurers
    Haftpflichtkasse, VHV, VPV and DEVK.

    Use this tool for a direct question about coverage, limits or obligations,
    e.g. "Is bicycle theft covered by VHV?". It searches the terms, writes an
    answer only from the passages it finds, and quotes them in the original
    German with insurer, product, file, page and clause. A call takes about
    5 to 20 seconds.

    Each citation has "verified": true if the quote was found word for word in
    its source, false if not; do not rely on unverified quotes. "found" is false
    when the documents do not answer the question; then the answer says so, and
    any citations only show related passages, not an answer. To compare insurers
    or to read raw clause text, use search_terms instead.
    The question can be German or English; the answer is in the language of the
    question.
    """
    state = ctx.request_context.lifespan_context
    with connect(state.dsn) as connection:
        result = service.answer_question(
            connection,
            state.index,
            query,
            insurer=insurer,
            product=product,
        )
    citations = [
        CitationResult(
            insurer=citation.hit.insurer,
            product=citation.hit.product,
            file=citation.hit.file,
            page=citation.hit.page,
            clause=citation.hit.clause,
            quote=citation.quote,
            verified=citation.verified,
        )
        for citation in result.answer.citations
        if citation.hit is not None
    ]
    return AnswerResult(
        answer=result.answer.text,
        found=not result.answer.not_in_documents,
        citations=citations,
    )


if __name__ == "__main__":
    mcp.run()
