import itertools
import json
from collections.abc import Sequence
from typing import Literal

import boto3

MODEL_ID = "eu.cohere.embed-v4:0"
REGION = "eu-central-1"
DIMENSIONS = 1024
BATCH_SIZE = 96

InputType = Literal["search_document", "search_query"]


def build_body(texts: Sequence[str], input_type: InputType) -> str:
    return json.dumps(
        {
            "texts": list(texts),
            "input_type": input_type,
            "output_dimension": DIMENSIONS,
            "embedding_types": ["float"],
        }
    )


def parse_embeddings(response_body: dict) -> list[list[float]]:
    return response_body["embeddings"]["float"]


def embed_texts(texts: list[str], input_type: InputType) -> list[list[float]]:
    client = boto3.client("bedrock-runtime", region_name=REGION)
    results: list[list[float]] = []
    batches = itertools.batched(texts, BATCH_SIZE)
    for batch in batches:
        body = build_body(batch, input_type)
        response = client.invoke_model(modelId=MODEL_ID, body=body)
        data = json.loads(response["body"].read())
        vectors = parse_embeddings(data)
        results.extend(vectors)
    if len(results) != len(texts):
        raise RuntimeError(f"expected {len(texts)} embeddings, got {len(results)}")
    return results
