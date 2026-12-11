from contextlib import nullcontext
from typing import Any

import pytest
from fastapi.testclient import TestClient

from avb.answer import Answer, Citation
from avb.api import app
from avb.retrieve import Hit
from avb.service import REFUSAL_TEXT, AskResult

HIT = Hit(1, 0.4, "VHV", "hausrat", "hausrat_vhv.pdf", 80, "F 1 Fahrrad", "Text.")


def fake_answer_question_with_citations(*args: Any, **kwargs: Any) -> AskResult:
    return AskResult(
        hits=[HIT],
        answer=Answer(
            text="Ja, versichert.",
            not_in_documents=False,
            citations=[
                Citation(source=1, quote="Text.", hit=HIT, verified=True),
                Citation(source=9, quote="erfunden", hit=None, verified=False),
            ],
        ),
    )


def fake_answer_question_with_refusal(*args: Any, **kwargs: Any) -> AskResult:
    return AskResult(
        hits=[HIT],
        answer=Answer(text=REFUSAL_TEXT, not_in_documents=True, citations=[]),
    )


def fake_answer_question_must_not_be_called(*args: Any, **kwargs: Any) -> AskResult:
    raise AssertionError("answer_question must not be called for invalid input")


def fake_connect(dsn: str) -> nullcontext[None]:
    return nullcontext()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("avb.api.connect", fake_connect)
    app.state.index = None
    app.state.dsn = "test"
    return TestClient(app)


def test_answer_with_citations(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("avb.api.answer_question", fake_answer_question_with_citations)
    response = client.post("/ask", json={"question": "Ist mein Fahrrad versichert?"})
    assert response.status_code == 200
    assert response.json() == {
        "answer": "Ja, versichert.",
        "found": True,
        "citations": [
            {
                "insurer": "VHV",
                "file": "hausrat_vhv.pdf",
                "page": 80,
                "clause": "F 1 Fahrrad",
                "quote": "Text.",
                "verified": True,
            }
        ],
    }


def test_answer_with_refusal(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("avb.api.answer_question", fake_answer_question_with_refusal)
    response = client.post("/ask", json={"question": "Ist mein Fahrrad versichert?"})
    assert response.status_code == 200
    assert response.json() == {
        "answer": REFUSAL_TEXT,
        "found": False,
        "citations": [],
    }


def test_empty_question(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "avb.api.answer_question", fake_answer_question_must_not_be_called
    )
    response = client.post("/ask", json={"question": ""})
    assert response.status_code == 422


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
