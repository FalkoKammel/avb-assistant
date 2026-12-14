# AVB assistant

Ask a question about German insurance terms (AVB, *Allgemeine Versicherungsbedingungen*) and get an answer that quotes the clause and page it comes from, or says that the documents don't cover it.

The corpus is home contents (Hausrat) and private liability (Privathaftpflicht) terms from DEVK, Haftpflichtkasse, VHV and VPV: 8 PDFs, about 3,600 chunks. Questions can be in German or English; quotes stay in the original German.

The retrieval and answering mechanics are written directly, without LangChain or LlamaIndex.

## How it works

```
ingest:  PDF -> Docling (headings, tables) -> cleanup -> chunks per heading
             -> Cohere Embed v4 -> Postgres + pgvector
ask:     question -> vector search + BM25, merged with Reciprocal Rank Fusion
             -> top 5 chunks -> Claude Sonnet 4.6 -> quote check -> answer
```

The same core (`src/avb/service.py`) is used by three entry points: the CLI, a FastAPI app and an MCP server.

- **Quote check:** code verifies that every cited quote appears word for word in the chunk it cites. A quote that fails is marked as unverified.
- **Refusal:** if even the closest chunk is too far from the question, the model is not called. Otherwise the model can still answer that the documents don't cover it.
- **EU only:** both models run on Amazon Bedrock through EU inference profiles, called from `eu-central-1`.

The reasons behind these choices are in [docs/decisions.md](docs/decisions.md).

## What works today

- `avb ingest` and `avb ask` on the command line; `ask` takes `--insurer`, `--product` and `--mode vector|bm25|hybrid`
- A FastAPI app with `POST /ask`, `GET /health` and Swagger UI at `/docs`
- An MCP server (stdio) with the tool `search_terms`: hybrid search with optional insurer and product filters, returning the top 5 passages as structured output
- Evals for retrieval and answers, with every question in German and English
- Tests, lint and type checks in CI

## Eval results

37 questions, 29 answerable and 8 that should be refused, run on 2026-12-12.

| Retrieval, expected page in the top 5 | German | English |
|---|---|---|
| vector | 25/29 | 23/29 |
| BM25 | 9/29 | 9/29 |
| hybrid (default) | 23/29 | 23/29 |

| Answers (hybrid) | German | English |
|---|---|---|
| quotes verified | 67/71 | 84/86 |
| expected page cited | 22/29 | 22/29 |
| wrongly answered "not covered" | 4/29 | 4/29 |
| correctly refused | 8/8 | 8/8 |

Quote counts were rechecked on 2026-12-14 after the quote check stopped depending on whitespace (letter-spaced text in one PDF made three correct quotes fail). The answers themselves were not regenerated.
Hybrid search does not yet beat vector search alone. The question set is small, so a difference of one or two questions says little.

## What is still missing

Planned in [docs/PLAN.md](docs/PLAN.md), not built yet:

- MCP tool `ask_terms` (the full answer with verified quotes) and setup in Claude Desktop
- Deployment: Dockerfile, AWS CDK stack, Lambda
- A comparison agent ("compare insurer A and B on topic X") with an approval step
- Evals in CI and a single `avb eval` command
- A fifth insurer (Allianz and Zurich block the download, see [docs/sources.md](docs/sources.md))

Known weaknesses:

- Some tables of contents end up in the chunks.
- A clause name does not always say whether it belongs to the main terms, an add-on or a product tier, so an answer can mix them up.
- Unverified quotes are flagged but still returned, and claims in the answer text itself are not checked.
- BM25 does not split German compounds and helps little with English questions.
- The embedding model and the answer model have not been compared with alternatives yet.
- Scanned PDFs are not supported.
- The download link for the Haftpflichtkasse liability terms did not resolve on 2026-12-12, so a fresh clone gets 7 of the 8 PDFs.

## Start the local DB

Postgres 18 with pgvector runs locally via Docker Compose.

```bash
cp .env.example .env        # adjust the values; .env is not committed
docker compose up -d        # starts the `db` service on 127.0.0.1:5432
docker compose ps           # wait for the status "healthy"
```

The `vector` extension is created on first start by `db/init.sql`. The init script only runs when the volume is empty; after changing it, reset the data with `docker compose down -v`.

## Getting the documents

The insurance terms (AVB PDFs) are public, but they are not stored in this repo. `sources.csv` lists each document (insurer, product, version, target file name, source URL). To download them into `data/`:

```bash
uv run python scripts/download.py
```

Files that already exist in `data/` are skipped. The script prints one status line per document (`ok`, `skip` or `ERROR: <reason>`) and exits with code 1 if any download failed.

If a source URL stops working, look up the current link on the insurer's website and update `sources.csv`.

## Ingest and ask

You need [uv](https://docs.astral.sh/uv/), Docker, and AWS credentials with access to both Bedrock models. Set `DATABASE_URL` in `.env` to match the `POSTGRES_*` values. Ingest and questions call Bedrock, which costs money.

```bash
uv sync

# Docling is in its own dependency group; the first run takes a few minutes per PDF
uv run --group ingest --env-file .env avb ingest data

uv run --env-file .env avb ask "Ist Fahrraddiebstahl versichert?"
uv run --env-file .env avb ask "Is my dog covered?" --insurer DEVK --product privathaftpflicht

# API with Swagger UI on http://127.0.0.1:8000/docs
uv run --env-file .env fastapi dev src/avb/api.py
```

## MCP server

The MCP server runs over stdio and builds the BM25 index once at startup. To try it in the [MCP Inspector](https://github.com/modelcontextprotocol/inspector) (needs Node.js):

```bash
npx @modelcontextprotocol/inspector uv run --env-file .env python -m avb.mcp_server
```

Switch the server on in the Inspector, open the Tools tab and call `search_terms`. Each call embeds the query on Bedrock.

`uv run mcp dev src/avb/mcp_server.py` does not work here: it loads the file under a module name that is not registered, and the generic `Context[AppContext]` type then fails during import. Starting the server as a module (`python -m avb.mcp_server`) avoids this.

## Tests and evals

```bash
uv run pytest
uv run ruff check && uv run ruff format --check && uv run pyright

# these call Bedrock
uv run --env-file .env python evals/run_evals.py
uv run --env-file .env python evals/run_answer_evals.py
```