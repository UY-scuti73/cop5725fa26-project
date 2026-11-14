import os
import argparse
import sys

from loguru import logger
import psycopg


def main():
    parser = argparse.ArgumentParser(description="Apply or undo database optimization changes.")
    parser.add_argument("phase", choices=["before", "after"],
                        help="before or after applying schema-changes.sql")
    args = parser.parse_args()

    if args.phase == "before":
        file = "schema-changes.sql"
        is_before = True
    elif args.phase == "after":
        file = "schema-changes-undo.sql"
        is_before = False
    else:
        logger.error(f"Unknown phase '{args.phase}'")
        return

    with open(file) as f:
        sql = f.read()

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        logger.error("DATABASE_URL is not set. Run with: uv run --env-file .env bench/benchmark.py before")
        sys.exit(1)

    with psycopg.connect(database_url, autocommit=True, client_encoding="utf8") as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql)

    if is_before:
        logger.info(f"Executed `{file}`")
    else:
        logger.info(f"Executed `{file}`")

if __name__ == "__main__":
    main()