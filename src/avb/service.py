from dataclasses import dataclass

import psycopg

from avb.answer import Answer, generate_answer
from avb.bm25 import Bm25Index
from avb.embed import embed_texts
from avb.retrieve import Hit, Mode, retrieve

MAX_DISTANCE = 0.70
REFUSAL_TEXT = "Dazu steht nichts in den Dokumenten. / Not covered in the documents."


@dataclass
class AskResult:
    hits: list[Hit]
    answer: Answer


def search(
    conn: psycopg.Connection,
    index: Bm25Index | None,
    question: str,
    *,
    mode: Mode = "hybrid",
    k: int = 5,
    insurer: str | None = None,
    product: str | None = None,
) -> list[Hit]:
    query_vector = embed_texts([question], "search_query")[0]
    return retrieve(
        conn=conn,
        index=index,
        question=question,
        query_vector=query_vector,
        mode=mode,
        k=k,
        insurer=insurer,
        product=product,
    )


def answer_question(
    conn: psycopg.Connection,
    index: Bm25Index | None,
    question: str,
    *,
    mode: Mode = "hybrid",
    k: int = 5,
    insurer: str | None = None,
    product: str | None = None,
) -> AskResult:
    hits = search(
        conn,
        index,
        question,
        mode=mode,
        k=k,
        insurer=insurer,
        product=product,
    )
    if not hits or min(hit.distance for hit in hits) > MAX_DISTANCE:
        answer = Answer(text=REFUSAL_TEXT, not_in_documents=True, citations=[])
    else:
        answer = generate_answer(question, hits)
    return AskResult(hits=hits, answer=answer)
