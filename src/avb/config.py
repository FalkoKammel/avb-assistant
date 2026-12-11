import os
import sys


def get_dsn() -> str:
    dsn = os.environ.get("DATABASE_URL")
    if dsn is None:
        print("ERROR: DATABASE_URL not set (use --env-file .env)", file=sys.stderr)
        sys.exit(1)
    return dsn
