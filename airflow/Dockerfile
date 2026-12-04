FROM apache/airflow:3.1.8-python3.11
USER root
RUN python -m venv /opt/pipeline-venv \
    && /opt/pipeline-venv/bin/pip install --no-cache-dir \
       "dbt-core==1.8.7" "dbt-postgres==1.8.2" "psycopg[binary]==3.2.3"
COPY --chown=airflow:root ingestion /opt/project/ingestion
COPY --chown=airflow:root sql/bronze.sql /opt/project/sql/bronze.sql
COPY --chown=airflow:root dbt /opt/project/dbt
USER airflow
