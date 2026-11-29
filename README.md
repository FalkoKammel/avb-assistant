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