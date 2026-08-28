# Project 0

## Information

Name - Jacob Busekrus

Program - CISE, Computer Science, MS, No-Thesis

## Data
NYC Taxi Routes, Yellow, April 2024

I chose April 
because that is the month my birthday is in, and I feel that 
yellow taxis will have more data because they feel more common.

## Install Commands

I made a new conda environment because psycopgm was not
installing properly. I also installed duckdb, but had to use a force 
keyword because it was not working properly without it.

```bash
conda create --name DatabaseSystems python=3.11
conda activate DatabaseSystems
pip install psycopg
pip install duckdb --force
```

>AI: Gemini 3.1 was used to help me understand how to create
> and switch conda environments. 

## Parquet Format
The parquet format is unique because it is column based
instead of row based like CSV. This allows querying to take only the column(s)
needed and can speed up fetching times orders of magnitude faster than row based
queries. For example, if you needed to take an average of a column of data, it would
be inefficient to fetch every row, and only use the specified column of that row.

## Semester Plans
I would like to use something in machine
learning or graph theory to make predictions from taxi routes.