FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "psycopg[binary]==3.2.3"
COPY ingestion/*.py /app/
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "/app/load.py"]
