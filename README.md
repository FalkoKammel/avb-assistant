## Start the local DB

Postgres 17 with pgvector runs locally via Docker Compose.

```bash
cp .env.example .env        # adjust the values; .env is not committed
docker compose up -d        # starts the `db` service on 127.0.0.1:5432
docker compose ps           # wait for the status "healthy"
```

The `vector` extension is created on first start by `db/init.sql`. The init script only runs when the volume is empty; after changing it, reset the data with `docker compose down -v`.
