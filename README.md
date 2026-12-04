# Steam games and player counts

**Group 9 | Data Engineering**

We join monthly Steam player counts to game metadata using the app ID in the SteamCharts URL. See the [Kaggle dataset](https://www.kaggle.com/datasets/jackogozaly/steam-player-data), [SteamSpy API](https://steamspy.com/api.php), and [Part 1 report](P1_Group_9.pdf).

## Run the sample

Start Docker Desktop and run this from the repo folder.

```sh
docker compose -f compose.dbt-dev.yml run --rm dbt build
```

Expected output is `PASS=35` and 10 rows in `gold.fact_game_activity`.

## Full-data setup: file ingestion

Start Docker Desktop and run these commands from the repository root. This setup uses a separate, persistent warehouse; keep it separate from `compose.dbt-dev.yml`.

1. Create the input folder, then place `Valve_Player_Data.csv` from the linked Kaggle dataset inside it:

   ```sh
   mkdir -p data/raw
   ```

2. Start PostgreSQL and load the CSV:

   ```sh
   docker compose -f compose.pipeline.yml up -d warehouse
   docker compose -f compose.pipeline.yml run --build --rm ingest historical /data/raw/Valve_Player_Data.csv
   ```

3. Collect and load SteamSpy metadata:

   ```sh
   docker compose -f compose.pipeline.yml run --build --rm ingest steamspy /data/raw/steamspy-initial
   ```

   This creates the batch on first use and saves bulk data, game details and the UTC timestamp under `data/raw/steamspy-initial`. Repeat the command to resume or replay it; use a new directory for a fresh collection on a subsequent day.

4. Build, test and check the warehouse:

   ```sh
   docker compose -f compose.pipeline.yml run --build --rm dbt build
   docker compose -f compose.pipeline.yml exec -T warehouse psql -U steam -d steam -c "SELECT COUNT(*) FROM gold.fact_game_activity;"
   ```

   Expected: `PASS=35` (including 26 tests) and **5,271 fact rows** for the full historical dataset.

The CSV loader maps headers by name; each file loads transactionally and existing keys are skipped. The collector respects API rate limits, retries temporary failures and reuses saved responses on retries.

To load an existing JSON batch instead of collecting one, replace the timestamp placeholder with its original UTC collection time:

```sh
docker compose -f compose.pipeline.yml run --build --rm ingest metadata /data/raw/steamspy.json --collected-at '<original UTC timestamp>'
```

Run the analytical queries:

```sh
docker compose -f compose.pipeline.yml exec -T warehouse psql -U steam -d steam -v ON_ERROR_STOP=1 < sql/example_queries.sql
```

Stop the warehouse while retaining its data (`down -v` deletes the volume):

```sh
docker compose -f compose.pipeline.yml stop
```

## Run the Airflow pipeline

Airflow 3.1.8 uses LocalExecutor and a separate metadata database for this local setup. After placing the CSV as above, start Airflow; rebuild with the same command after changing ingestion code or dbt models.

```sh
docker compose -f compose.pipeline.yml -f compose.airflow.yml up -d --build airflow
```

Open <http://localhost:8080> and log in with **admin / admin**, configured in [airflow/passwords.json](airflow/passwords.json). Wait for `steam_warehouse_pipeline` to appear, then unpause and trigger it:

```sh
docker compose -f compose.pipeline.yml -f compose.airflow.yml exec airflow airflow dags unpause steam_warehouse_pipeline
docker compose -f compose.pipeline.yml -f compose.airflow.yml exec airflow airflow dags trigger steam_warehouse_pipeline --conf '{"batch_name":"steamspy-initial"}'
```

`steamspy-initial` replays the saved batch, or collects it if absent. For a fresh collection on a subsequent day, use `batch_name=auto` in the UI to create a batch per run that remains stable across retries.

[DAG source](airflow/dags/steam_warehouse_pipeline.py) · [Graph and verified run](docs/airflow-dag.md)

```mermaid
flowchart LR
    A[ensure_bronze] --> B[load_historical] --> C[collect_metadata] --> D[dbt_build] --> E[validate_results]
```

The schedule is **manual**, with catchup disabled, one active run and two task retries one minute apart. Run only one pipeline at a time; do not run standalone ingestion or dbt commands during an Airflow run.

View task logs in the UI, or check runs and import errors:

```sh
docker compose -f compose.pipeline.yml -f compose.airflow.yml exec airflow airflow dags list-runs steam_warehouse_pipeline
docker compose -f compose.pipeline.yml -f compose.airflow.yml exec airflow airflow dags list-import-errors
```

Verified run `verification_saved_batch`: all five tasks succeeded, all 26 dbt tests passed, and the final table contained 5,271 game-months.

Stop Airflow and its metadata database while retaining their data:

```sh
docker compose -f compose.pipeline.yml -f compose.airflow.yml stop airflow airflow-db
```

## Run dbt with full data

Create the two bronze tables before loading the full data. [sql/bronze.sql](sql/bronze.sql)

| Table | Input | Load key |
|---|---|---|
| `bronze.historical_players` | `Valve_Player_Data.csv`, in the column order in `bronze.sql` | `(url, activity_date)` |
| `bronze.steam_metadata` | `appid`, batch timestamp `collected_at` (UTC), and SteamSpy JSON in `payload` | `(appid, collected_at)` |

Load the SteamSpy bulk page, then use `request=appdetails` for the historical app IDs to fill genres and missing games. dbt reads `name`, `genre`, `developer`, `publisher`, `price` (USD cents), and optional `release_date` (ISO date). Leave missing values null.

Use the same UTC timestamp for all apps in a batch and on retries. Use `ON CONFLICT DO NOTHING` when replaying an input. Commit both loads before running dbt and run one build at a time.

Set `WAREHOUSE_HOST` to the PostgreSQL service name and set `WAREHOUSE_DB`, `WAREHOUSE_USER`, and `WAREHOUSE_PASSWORD`. `WAREHOUSE_PORT` defaults to 5432. The dbt user needs to read bronze and create silver and gold. With the dbt folder mounted at `/dbt`, run:

```sh
dbt build --project-dir /dbt --profiles-dir /dbt
```

## Warehouse models

![dbt lineage from the bronze sources to the gold star schema](docs/dbt-lineage.png)

- Bronze stores the CSV rows and SteamSpy JSON. Silver cleans and types the fields. Gold has four dimensions and one fact row per game per month.
- Monthly growth is 100 × (this month's mean − last month's mean) / last month's mean. It is null if the previous calendar month is missing or its average is zero.
- Game and developer use SCD Type 2 with stable keys. Known developer aliases share an ID. Genre casing corrections use Type 1. The date dimension is static. [Developer aliases](dbt/seeds/developer_aliases.csv)
- The 2012–2021 facts use the first metadata collected for each game. Games with no metadata keep their fact rows and use Unknown for genre and developer. Q4 uses the latest observed price.
- dbt tests check the monthly grain, row coverage, dimension keys, valid measures, and SCD date ranges.

For Part 2 we use PostgreSQL JSONB for the raw payloads and keep all three layers in one database. Hourly sampling and Superset are part of the Part 1 design. [Part 1 schema](sql/schema.sql)

## Query results

On 4 December 2026 dbt ran on 1,019 SteamSpy metadata rows and the full player dataset. It produced 5,271 game-months for 98 games. All 98 games matched metadata, 96 had a primary genre, and all 26 tests passed. Replaying the inputs gave the same fact rows and values. [SQL queries](sql/example_queries.sql)

### Q1. Highest mean monthly player counts

| Game | Months observed | Mean monthly players |
|---|---:|---:|
| Dota 2 | 111 | 451,064.80 |
| PUBG: BATTLEGROUNDS | 55 | 443,975.26 |
| Counter-Strike: Global Offensive | 111 | 327,054.72 |

### Q2. Primary genre activity in September 2021

| Primary genre | Games observed | Mean players per game |
|---|---:|---:|
| Action | 55 | 44,907.77 |
| Massively Multiplayer | 1 | 31,514.52 |
| Casual | 5 | 27,042.30 |

### Q3. Counter-Strike activity from July to September 2021

| Month | Average players | Peak players | Change from prior month |
|---|---:|---:|---:|
| July | 506,067.36 | 763,523 | −7.88% |
| August | 512,081.96 | 802,544 | +1.19% |
| September | 512,350.92 | 942,519 | +0.05% |

### Q4. Current price and historical popularity

Pearson correlation between the latest USD price and the historical mean monthly player count was **−0.2051** across **97 games**.

### Q5. Highest average-to-peak player ratios

| Game | Months observed | Mean monthly ratio |
|---|---:|---:|
| Cookie Clicker | 1 | 76.56% |
| tModLoader | 17 | 71.66% |
| Black Desert | 53 | 69.10% |

## Check the ingestion loaders

Use the isolated test project below: the tests clear its bronze tables, and the final command removes only its containers and volume.

```sh
docker compose -p steam-ingestion-check -f compose.pipeline.yml run --build --rm -e PYTHONPATH=/app -v "$PWD/tests:/tests:ro" --entrypoint python ingest -m unittest discover -s /tests -p 'test_*.py'
docker compose -p steam-ingestion-check -f compose.pipeline.yml down -v
```
