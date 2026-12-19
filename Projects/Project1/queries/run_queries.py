"""Run q01.sql through q08.sql and save up to 500 rows per query.

Run from the repo root (where .env is):
    uv run --env-file .env Projects/Project1/queries/run_queries.py
Requires: psycopg, python-dotenv
"""
import csv
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]  # Projects/Project1/queries/ -> repo root
RESULTS = ROOT / 'results'
ROW_LIMIT = 500


def main():
    load_dotenv(REPO / '.env')
    database_url = os.environ.get('DATABASE_URL')
    if not database_url:
        raise SystemExit('Set DATABASE_URL in .env or your environment.')

    files = [ROOT / f'q{i:02d}.sql' for i in range(1, 9)]
    missing = [path.name for path in files if not path.is_file()]
    if missing:
        raise SystemExit('Missing SQL files: ' + ', '.join(missing))
    RESULTS.mkdir(parents=True, exist_ok=True)

    with psycopg.connect(database_url, connect_timeout=10) as conn:
        # Prevent accidental database modifications by any query file.
        with conn.cursor() as settings:
            settings.execute('SET TRANSACTION READ ONLY')
            settings.execute("SET TIME ZONE 'America/New_York'")

        for index, path in enumerate(files, start=1):
            sql = path.read_text(encoding='utf-8-sig').strip()
            if not sql:
                raise ValueError(f'{path.name} is empty.')
            # Named cursors fetch only the requested rows into Python.
            # Each file must contain one SELECT statement (WITH is supported).
            with conn.cursor(name=f'query_{index:02d}') as cursor:
                cursor.execute(sql)
                rows = cursor.fetchmany(ROW_LIMIT)
                headers = [column.name for column in cursor.description]

            destination = RESULTS / f'{path.stem}.csv'
            with destination.open('w', newline='', encoding='utf-8') as output:
                writer = csv.writer(output)
                writer.writerow(headers)
                writer.writerows(rows)
            print(f'{path.name}: saved {len(rows)} rows to {destination}', flush=True)

    print('Finished all eight queries.')


if __name__ == '__main__':
    main()
