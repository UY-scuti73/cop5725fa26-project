import argparse
from pathlib import Path

import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[3]  # Projects/Project1/data/ -> repo root
SOURCE = REPO / 'data' / 'taxi_data' / 'source'
SAMPLES = REPO / 'data' / 'sample_data'
FILES = (
    'green_tripdata_2024-04.parquet',
    'yellow_tripdata_2024-04.parquet',
    'fhv_tripdata_2024-04.parquet',
    'fhvhv_tripdata_2024-04.parquet',
)


def sample(path, rows):
    parquet = pq.ParquetFile(path)
    total = parquet.metadata.num_rows
    step = max(1, total // rows)
    pieces = []
    taken = 0
    offset = 0
    for batch in parquet.iter_batches(batch_size=500_000):
        first = (-offset) % step
        indices = list(range(first, batch.num_rows, step))[:rows - taken]
        if indices:
            pieces.append(batch.take(pa.array(indices)))
            taken += len(indices)
        offset += batch.num_rows
        if taken >= rows:
            break
    return pa.Table.from_batches(pieces, schema=parquet.schema_arrow), total, step


def main():
    parser = argparse.ArgumentParser(description='Write every nth row of each TLC parquet file to data/sample_data/ as CSV.')
    parser.add_argument('--rows', type=int, default=10_000)
    args = parser.parse_args()
    if args.rows < 1:
        parser.error('--rows must be positive')

    SAMPLES.mkdir(exist_ok=True)
    for name in FILES:
        path = SOURCE / name
        if name.startswith('yellow') and not path.exists():
            path = SOURCE / 'taxi_yellow-04.parquet'  # the name used in Projects 1-3
        table, total, step = sample(path, args.rows)
        out = SAMPLES / f'{Path(name).stem}_sample.csv'
        pacsv.write_csv(table, out)
        print(f'{name}: {total:,} rows, 1 in every {step:,} -> {table.num_rows:,} rows in {out.relative_to(REPO)}')


if __name__ == '__main__':
    main()
