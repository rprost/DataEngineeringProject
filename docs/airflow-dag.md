# Airflow pipeline graph

Source: [steam_warehouse_pipeline.py](../airflow/dags/steam_warehouse_pipeline.py).

```mermaid
flowchart LR
    A[ensure_bronze] --> B[load_historical]
    B --> C[collect_metadata]
    C --> D[dbt_build]
    D --> E[validate_results]
```

| Task | Action | Success requirement |
|---|---|---|
| `ensure_bronze` | Create the two bronze tables if absent | Schema SQL completes |
| `load_historical` | Load `data/raw/Valve_Player_Data.csv` | CSV transaction commits; existing keys are skipped |
| `collect_metadata` | Collect or resume a saved SteamSpy batch, then load JSONB | Collection completes and metadata transaction commits |
| `dbt_build` | Run existing seed, silver/gold models, and 26 tests | dbt exits successfully |
| `validate_results` | Log source/fact row counts and metadata/genre coverage | Both sources contain rows and fact count equals historical source count |

DAG: `steam_warehouse_pipeline`. Owner: `pipeline-owner`. Schedule: manual (`schedule=None`).
Catchup is disabled and at most one DAG run is active. Each failed task may retry
twice, one minute apart. Downstream tasks run only after upstream success.

The `batch_name` trigger parameter defaults to `auto`: the run ID determines a
stable batch directory. Retries reuse it; a new run gets a new directory. Set
`batch_name` to `steamspy-initial` to replay the existing snapshot without new API
requests. Newly collected snapshots use their actual collection timestamp, not
Airflow's logical date. Do not trigger multiple fresh collections on the same day.
