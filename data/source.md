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
- Row Count: 2,964,624
- Column Count: 19

# Update Frequency
Since these are entries for a month that happened over two
years ago, I don't think that it will continue to be updated.