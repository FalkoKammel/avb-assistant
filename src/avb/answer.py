import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

import boto3

from avb.retrieve import Hit

if TYPE_CHECKING:
    from mypy_boto3_bedrock_runtime import BedrockRuntimeClient
    from mypy_boto3_bedrock_runtime.type_defs import ToolTypeDef

ANSWER_MODEL_ID = "eu.anthropic.claude-sonnet-4-6"
REGION = "eu-central-1"

ANSWER_TOOL: "ToolTypeDef" = {
    "toolSpec": {
        "name": "answer",
        "description": "Return the answer with word-for-word quotes from the sources.",
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "answer": {"type": "string"},
                    "not_in_documents": {"type": "boolean"},
                    "citations": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "source": {"type": "integer"},
                                "quote": {"type": "string"},
                            },
                            "required": ["source", "quote"],
                        },
                    },
                },
                "required": ["answer", "not_in_documents", "citations"],
            }
        },
    }
}

INSTRUCTIONS = """\
You answer questions about AVB (Allgemeine Versicherungsbedingungen, general \
insurance conditions) of German insurers. The sources below are the most relevant \
passages found by a search over the AVB of several insurers and products.

Rules:
- Answer only from these sources. Do not add knowledge from outside them.
- Answer in the language of the question.
- The sources can come from different insurers. Say which insurer and product each \
statement refers to. If the question names an insurer or product, use only sources \
of that insurer or product.
- Support every statement with quotes. Each quote must be copied word for word from \
exactly one source, in the original German, as one continuous passage: no \
omissions, no "...", no rewording, no combining of passages. Give the source number \
with each quote.
- If the sources do not answer the question, say so plainly instead of guessing.
- Some passages belong to an add-on, an optional module or a specific tariff \
(e.g. "nur sofern ausdrücklich vereinbart", Zusatzbedingungen, Schutzbrief, \
Exklusiv-Tarif). If so, say that the cover applies only if that add-on or tariff \
was agreed. Do not present it as basic cover."""


@dataclass
class Citation:
    source: int
    quote: str
    hit: Hit | None
    verified: bool


@dataclass
class Answer:
    text: str
    not_in_documents: bool
    citations: list[Citation]


def verify_quote(quote: str, chunk_text: str) -> bool:
    clean_quote = re.sub(r"\s+", "", quote)
    clean_chunk_text = re.sub(r"\s+", "", chunk_text)
    if not clean_quote:
        return False
    return clean_quote in clean_chunk_text


def build_prompt(question: str, hits: list[Hit]) -> str:
    sources = [
        f"[{number}] {hit.insurer} | {hit.product} | "
        f"{hit.clause or '-'} | S. {hit.page}\n{hit.text}"
        for number, hit in enumerate(hits, start=1)
    ]
    return (
        INSTRUCTIONS
        + "\n\nSources:\n\n"
        + "\n\n".join(sources)
        + "\n\nQuestion: "
        + question
    )


def parse_answer(tool_input: dict, hits: list[Hit]) -> Answer:
    citations: list[Citation] = []
    for citation in tool_input["citations"]:
        source = citation["source"]
        quote = citation["quote"]
        hit = hits[source - 1] if 1 <= source <= len(hits) else None
        verified = hit is not None and verify_quote(quote, hit.text)
        citations.append(
            Citation(source=source, quote=quote, hit=hit, verified=verified)
        )

    return Answer(
        text=tool_input["answer"],
        not_in_documents=tool_input["not_in_documents"],
        citations=citations,
    )


def call_model(prompt: str) -> dict:
    client: BedrockRuntimeClient = boto3.client("bedrock-runtime", region_name=REGION)
    response = client.converse(
        modelId=ANSWER_MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        toolConfig={"tools": [ANSWER_TOOL], "toolChoice": {"tool": {"name": "answer"}}},
        inferenceConfig={"maxTokens": 2000, "temperature": 0},
    )
    if response["stopReason"] != "tool_use":
        raise RuntimeError(
            f"model stopped with {response['stopReason']}, expected tool_use"
        )
    message = response["output"].get("message")
    if message is None:
        raise RuntimeError("model returned no message")
    for block in message["content"]:
        if "toolUse" in block:
            return block["toolUse"]["input"]
    raise RuntimeError("model returned no toolUse block")


def generate_answer(question: str, hits: list[Hit]) -> Answer:
    prompt = build_prompt(question=question, hits=hits)
    tool_input = call_model(prompt)
    return parse_answer(tool_input=tool_input, hits=hits)
