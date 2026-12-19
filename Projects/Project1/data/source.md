# Download Url
'https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-04.parquet'

# Setup
Run this code in python to convert it to a 1000 line csv file.

```python
from pathlib import Path
dataPath = Path.cwd() / "data/taxi_yellow-04.parquet"

import pandas as pd
pd.read_parquet(dataPath, engine="fastparquet")[:1000].to_csv(dataPath.with_suffix(".csv"))
```

>AI: AI suggested the with_suffix('.csv') function and the path directory.
>  Everything else was created from prior knowledge or trial and error.

This code was added to verify.py after the postgress connection.
I was getting an error with bytes instead of strings, and this 
like of code will decode my input.

```python
if isinstance(v, bytes):
    v = v.decode()
```

>AI: AI helped me debug the bytes bug, and helped be 
> create a solution

# Licence
City of New York. 2025 All Rights Reserved. 
NYC is a trademark and service mark of the City of New York.

# Row/Column Count

## Yellow Taxi Data
- Row Count: 3,514,289
- Column Count: 19

## Green Taxi Data
- Row Count: 56,471
- Column Count: 20

## For Hire Vehicles Data
- Row Count: 1,444,626
- Column Count: 7

## High Volume For Hire Vehicles Data
- Row Count: 19,733,038
- Rows Used For Project: 1,973,303
- Column Count: 24

# Update Frequency
Since these are entries for a month that happened over two
years ago, I don't think that it will continue to be updated.

# Updated Guide For P3

In order to get this source, download the parquet files for yellow,
green, for hire vehicles, and high volume for hire vehicles at for 2024-04:
https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

Put this data once downloaded into `data/taxi_data/source`

Rename `yellow_tripdata_2024-04` to `taxi_yellow-04.parquet`

The other lookup tables are already in `data/taxi_data/source`

# Update After The Final Project

Downloading is no longer needed: `data/load.py` reads all four
files straight from their URLs, which are listed in `data/taxi_data/sources.txt`:

- https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-04.parquet
- https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2024-04.parquet
- https://d37ci6vzurychx.cloudfront.net/trip-data/fhv_tripdata_2024-04.parquet
- https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_2024-04.parquet