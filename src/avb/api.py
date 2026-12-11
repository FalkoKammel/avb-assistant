from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

from avb.bm25 import Bm25Index, build_index
from avb.config import get_dsn
from avb.service import answer_question
from avb.store import connect, load_chunks


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    dsn = get_dsn()
    with connect(dsn) as connection:
        app.state.index = build_index(load_chunks(connection))
    app.state.dsn = dsn
    yield


app = FastAPI(lifespan=lifespan)


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    insurer: str | None = None
    product: str | None = None


class CitationOut(BaseModel):
    insurer: str | None
    file: str
    page: int
    quote: str
    verified: bool
    clause: str | None


class AskResponse(BaseModel):
    answer: str
    found: bool
    citations: list[CitationOut]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask_question(ask_request: AskRequest, request: Request) -> AskResponse:
    index: Bm25Index = request.app.state.index
    with connect(request.app.state.dsn) as connection:
        result = answer_question(
            connection,
            index,
            ask_request.question,
            insurer=ask_request.insurer,
            product=ask_request.product,
        )

    citations = [
        CitationOut(
            insurer=citation.hit.insurer,
            file=citation.hit.file,
            page=citation.hit.page,
            clause=citation.hit.clause,
            quote=citation.quote,
            verified=citation.verified,
        )
        for citation in result.answer.citations
        if citation.hit is not None
    ]

    return AskResponse(
        answer=result.answer.text,
        found=not result.answer.not_in_documents,
        citations=citations,
    )
