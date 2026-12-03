import io
import json

import boto3
import pytest

from avb.embed import build_body, embed_texts, parse_embeddings


def test_build_body():
    result = build_body(("a", "b"), "search_query")
    assert json.loads(result) == {
        "texts": ["a", "b"],
        "input_type": "search_query",
        "output_dimension": 1024,
        "embedding_types": ["float"],
    }


def test_parse_embeddings():
    fake_body = {
        "id": "1",
        "texts": ["Fahrräder sind bis 500 Euro versichert.", "Wasser aus Rohren."],
        "response_type": "embeddings_by_type",
        "embeddings": {"float": [[0.0383, -0.0268], [0.0112, 0.0457]]},
    }

    assert parse_embeddings(fake_body) == [[0.0383, -0.0268], [0.0112, 0.0457]]


class FakeClient:
    def invoke_model(self, modelId: str, body):
        json_body = json.dumps(
            {
                "embeddings": {
                    "float": [
                        [0.0383, -0.0268],
                        [0.0112, 0.0457],
                        [1.3244, 1.76767],
                    ]
                }
            }
        )
        return {"body": io.BytesIO(json_body.encode())}


def fake_init(runtime: str, region_name: str):
    return FakeClient()


def test_embed_texts_raises_on_count_mismatch(monkeypatch):
    monkeypatch.setattr(boto3, "client", fake_init)
    with pytest.raises(RuntimeError):
        embed_texts(["aasdf", "asdfas"], "search_document")
