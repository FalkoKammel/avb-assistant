# Plan: AVB assistant

## Goal
Ask a question about German insurance terms (AVB) and get an answer that cites the clause and page, or an honest "not covered in the documents".

## What it demonstrates
- Python backend: ingest pipeline, retrieval, LLM answers
- RAG with citations and a refusal when the documents don't cover the question
- Evals: numbers instead of "it seems to work"
- MCP: the same logic used as a tool in Claude Desktop
- AWS, EU only: Bedrock in eu-central-1, EU inference profile, CDK

## Scope
**In scope:** backend only. The UIs are FastAPI's built-in Swagger page (`/docs`) and Claude Desktop via MCP.
**Optional:** a small demo page, only if there's time.
**Out of scope:** login, users, chat history, uploading your own PDFs, personal data.

## Functional requirements
1. **Ingest:** `uv run avb ingest data/` reads all PDFs. It stores each chunk with insurer, product, file, page and clause (§ number + heading), plus its embedding.
2. **Search:** `search(query, insurer=None, k=5)` returns the most similar chunks with metadata and a score.
3. **Ask:** `POST /ask {"question": "...", "insurer": null}` returns `{answer, citations: [{insurer, file, page, clause, quote}], found: bool}`.
   - The answer uses only the retrieved chunks. Every statement carries a citation.
   - Below a similarity threshold, or when the model finds nothing: `found: false` with "Not covered in the documents".
   - Code checks that every cited quote really appears in the chunk text, so fabricated quotes are caught.
4. **MCP server:** tools `search_terms(query, insurer?)` and `ask_terms(question, insurer?)`. stdio for Claude Desktop, Streamable HTTP for the deployment.
5. **Evals:** `evals/questions.jsonl` with 30 questions (25 answerable with the expected file and clause; 5 not answerable). `uv run avb eval` prints:
   - retrieval hit@5: is the expected clause among the top 5?
   - citation accuracy: does the answer cite the expected clause?
   - refusal rate on the unanswerable questions
6. **Comparison agent:** "compare insurer A and B on topic X". It plans several searches and produces a comparison table. Before it saves or sends a result, it asks for approval.

## Non-functional requirements
- Bedrock only in an EU region, with EU inference profiles only, never global ones.
- No personal data: AVBs are public documents.
- The PDFs are not committed. `sources.csv` (insurer, product, URL) and `scripts/download.py` are.
- Permissive licenses only: pypdf (BSD), not PyMuPDF (AGPL).
- Tests and lint run in CI; evals run in CI once the eval set exists.
- Target cost of the deployed demo: under about €20/month.

## Stack
| Part | Choice |
|---|---|
| Language, tooling | Python 3.13, uv, pytest, ruff, pyright |
| PDF | pypdf |
| Embeddings | Bedrock: Cohere Embed Multilingual or Titan Text Embeddings V2 (to be decided, see decisions.md) |
| Vector DB | Postgres + pgvector (Docker locally) |
| DB access | psycopg 3 + pgvector-python |
| LLM | Claude on Bedrock via the Converse API, EU inference profile |
| API | FastAPI + Pydantic |
| MCP | official MCP Python SDK (FastMCP) |
| Infra | AWS CDK (TypeScript), Python app in a Lambda container image |

## Milestones (thin slice first)
1. **Setup:** repo, uv, CI, Postgres + pgvector in Docker, 10 AVB PDFs (2 product lines × 5 insurers).
2. **Ingest:** one PDF end to end (extract → chunk → embed → store → hard-coded question → top 5 printed), then all 10.
3. **Answers:** citations, quote check, refusal, eval set of 30 questions.
4. **MCP:** server connected to Claude Desktop.
5. **Quality:** evals in CI, README with architecture diagram and eval numbers.
6. **AWS:** CDK, Lambda container behind API Gateway, vector DB decision, demo video. Optional: comparison against Amazon Bedrock Knowledge Bases on the same eval set.
7. **Agent:** comparison agent with an approval step.