"""Manual full-data pipeline. Trigger with batch_name=steamspy-initial to replay."""
from datetime import datetime, timedelta, timezone

from airflow.sdk import DAG, Param
from airflow.providers.standard.operators.bash import BashOperator

PYTHON = "/opt/pipeline-venv/bin/python"
HELPER = "/opt/project/ingestion/pipeline.py"

with DAG(
    dag_id="steam_warehouse_pipeline",
    description="Historical CSV + SteamSpy → bronze → dbt → validated gold",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(hours=1),
    default_args={"owner": "pipeline-owner", "retries": 2, "retry_delay": timedelta(minutes=1)},
    params={"batch_name": Param("auto", type="string", pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$",
                                description="auto creates a batch per run; steamspy-initial replays the saved batch")},
    tags=["steam", "data-engineering"],
) as dag:
    ensure_bronze = BashOperator(
        task_id="ensure_bronze",
        bash_command=f"{PYTHON} {HELPER} init",
    )
    load_historical = BashOperator(
        task_id="load_historical",
        bash_command=f"{PYTHON} /opt/project/ingestion/load.py historical /data/raw/Valve_Player_Data.csv",
    )
    collect_metadata = BashOperator(
        task_id="collect_metadata",
        bash_command=f"{PYTHON} {HELPER} collect",
        env={"STEAM_BATCH_NAME": "{{ params.batch_name }}", "STEAM_RUN_ID": "{{ run_id }}"},
        append_env=True,
        execution_timeout=timedelta(minutes=30),
    )
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="/opt/pipeline-venv/bin/dbt build --project-dir /opt/project/dbt "
                     "--profiles-dir /opt/project/dbt --target-path /opt/airflow/dbt-target "
                     "--log-path /opt/airflow/dbt-logs",
    )
    validate_results = BashOperator(
        task_id="validate_results",
        bash_command=f"{PYTHON} {HELPER} validate",
        env={"STEAM_RUN_ID": "{{ run_id }}"},
        append_env=True,
    )

    ensure_bronze >> load_historical >> collect_metadata >> dbt_build >> validate_results
