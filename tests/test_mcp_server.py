from collections.abc import AsyncIterator
from contextlib import nullcontext
from typing import Any

import pytest
from mcp import Client

from avb.answer import Answer, Citation
from avb.mcp_server import mcp
from avb.retrieve import Hit
from avb.service import REFUSAL_TEXT, AskResult

HIT = Hit(1, 0.4, "DEVK", "privathaftpflicht", "phv_devk.pdf", 17, "6.6 Tiere", "Text.")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Client]:
    monkeypatch.setattr("avb.mcp_server.get_dsn", lambda: "test")
    monkeypatch.setattr("avb.mcp_server.connect", lambda dsn: nullcontext())
    monkeypatch.setattr("avb.mcp_server.load_chunks", lambda connection: [])
    monkeypatch.setattr("avb.mcp_server.build_index", lambda items: None)
    async with Client(mcp, raise_exceptions=True) as c:
        yield c


def fake_search(*args: Any, **kwargs: Any) -> list[Hit]:
    return [HIT]


def fake_answer_question_with_citations(*args: Any, **kwargs: Any) -> AskResult:
    return AskResult(
        hits=[HIT],
        answer=Answer(
            text="Nein.",
            not_in_documents=False,
            citations=[
                Citation(source=1, quote="Text.", hit=HIT, verified=True),
                Citation(source=9, quote="erfunden", hit=None, verified=False),
            ],
        ),
    )


def fake_answer_question_with_refusal(*args: Any, **kwargs: Any) -> AskResult:
    return AskResult(
        hits=[],
        answer=Answer(text=REFUSAL_TEXT, not_in_documents=True, citations=[]),
    )


@pytest.mark.anyio
async def test_search_terms_maps_hits(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("avb.service.search", fake_search)
    result = await client.call_tool("search_terms", {"query": "Hund"})
    assert result.is_error is False
    assert result.structured_content == {
        "result": [
            {
                "distance": 0.4,
                "insurer": "DEVK",
                "product": "privathaftpflicht",
                "file": "phv_devk.pdf",
                "page": 17,
                "clause": "6.6 Tiere",
                "text": "Text.",
            }
        ]
    }


@pytest.mark.anyio
async def test_ask_terms_skips_citation_without_hit(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "avb.service.answer_question", fake_answer_question_with_citations
    )
    result = await client.call_tool("ask_terms", {"query": "Hund"})
    assert result.is_error is False
    assert result.structured_content == {
        "answer": "Nein.",
        "found": True,
        "citations": [
            {
                "insurer": "DEVK",
                "product": "privathaftpflicht",
                "file": "phv_devk.pdf",
                "page": 17,
                "clause": "6.6 Tiere",
                "quote": "Text.",
                "verified": True,
            }
        ],
    }


@pytest.mark.anyio
async def test_ask_terms_refusal(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "avb.service.answer_question", fake_answer_question_with_refusal
    )
    result = await client.call_tool("ask_terms", {"query": "Wie backe ich Kuchen?"})
    assert result.is_error is False
    assert result.structured_content == {
        "answer": REFUSAL_TEXT,
        "found": False,
        "citations": [],
    }


@pytest.mark.anyio
async def test_invalid_insurer_is_rejected_before_the_service(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    monkeypatch.setattr("avb.service.search", lambda *a, **k: calls.append("search"))
    monkeypatch.setattr(
        "avb.service.answer_question", lambda *a, **k: calls.append("answer")
    )
    for tool in ("search_terms", "ask_terms"):
        result = await client.call_tool(tool, {"query": "Hund", "insurer": "Allianz"})
        assert result.is_error is True
    assert calls == []
