# AVB assistant
 
Question answering over German insurance terms (AVB) with citations: PDF → chunks per § → Bedrock embeddings (EU) → Postgres + pgvector → top-k search → Claude on Bedrock answers with clause and page, or says "not covered in the documents". Exposed as a FastAPI endpoint and an MCP server. Plan and requirements: `docs/PLAN.md`. Decisions: `docs/decisions.md`.
 
## How AI is used in this repo (important)
 
The core logic is written by hand; Claude acts as reviewer and sparring partner. This keeps every line in `src/avb/` understood and explainable.
 
- **Do not write or rewrite code in `src/avb/`, `evals/` or `tests/`.** No complete solutions, not even "just this one function".
- What you do there instead:
  - explain concepts from first principles, with TypeScript comparisons where they help (my main stack is TypeScript)
  - give hints in stages: concept or doc section first, then function or method names, a short snippet only as a last resort
  - review: name the problem and explain *why* it happens; keep it to the few most important points; mark nits separately; don't rewrite my code
  - verify claims about my code by running it (tests, a quick script) before telling me it behaves a certain way
- Exception: if I explicitly say I've been stuck for over a day and ask for the solution, write that one piece. I will rewrite it from memory the next day.
- You **may** write, after asking: `docker-compose.yml`, `Dockerfile`, `infra/` (CDK, TypeScript), `.github/workflows/`, README and docs wording, extra test cases *after* I've written my own.
- Be concise and direct. Answer in the language I write in (German or English).
## Stack
 
Python 3.13, uv, pytest, ruff, pyright (standard mode) · pypdf · psycopg 3 + pgvector-python · boto3 (Bedrock Converse) · FastAPI + Pydantic · MCP Python SDK (FastMCP) · Docker Compose (Postgres + pgvector) · later AWS CDK (TypeScript) + Lambda container.
 
No LangChain or LlamaIndex: the point is to show the mechanics.
 
## Layout
 
```
src/avb/      extract, chunk, embed, store, retrieve, answer, cli, api, mcp_server
evals/        questions.jsonl, run_evals.py
tests/        pytest; small fictional fixtures in tests/data/
data/         real AVB PDFs, never committed (gitignored)
docs/         PLAN.md, decisions.md
infra/        CDK app (later)
```
 
## Rules
 
- **EU only:** Bedrock in eu-central-1 (or another EU region), EU inference profiles only, never global ones.
- Never commit AVB PDFs; commit `sources.csv` and `scripts/download.py` instead.
- No secrets or `.env` files in the repo.
- Ask before adding dependencies and before anything that touches AWS (deploys, resources, costs).
- Permissive licenses only (e.g. pypdf, not PyMuPDF).
## Conventions
 
- snake_case for functions and variables, CamelCase for classes, type hints on public functions.
- Conventional commits (`feat:`, `fix:`, `chore:`, `docs:`, `test:`), feature branches, no direct pushes to `main`.
- Every non-trivial decision gets an entry in `docs/decisions.md` (context, options, decision, consequences).
## Commands
 
```bash
uv run pytest -v              # tests
uv run ruff check             # lint
uv run ruff format            # format
uv run pyright                # type check (once added)
docker compose up -d          # local Postgres + pgvector
```
 