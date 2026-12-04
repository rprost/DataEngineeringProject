"""Small command helpers for the Airflow pipeline; no Airflow dependency."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from load import connect


def batch_directory(name, run_id):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", name):
        raise ValueError("Invalid batch name")
    if name == "auto":
        if not run_id:
            raise ValueError("Automatic batch naming requires a run ID")
        name = "airflow-" + hashlib.sha256(run_id.encode()).hexdigest()[:24]
    return Path("/data/raw") / name


def validate(conn):
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT
              (SELECT count(*) FROM bronze.historical_players),
              (SELECT count(*) FROM bronze.steam_metadata),
              count(*), count(DISTINCT g.appid),
              count(DISTINCT g.appid) FILTER (WHERE ge.genre_name <> 'Unknown')
            FROM gold.fact_game_activity f
            JOIN gold.dim_game g USING (game_key)
            JOIN gold.dim_genre ge USING (genre_key)
        """)
        history, metadata, facts, games, genres = cursor.fetchone()
        cursor.execute("""
            SELECT count(DISTINCT h.appid)
            FROM silver.stg_historical_players h
            JOIN bronze.steam_metadata m USING (appid)
        """)
        matched = cursor.fetchone()[0]
    if not history or not metadata or facts != history:
        raise ValueError(f"Invalid warehouse counts: history={history}, metadata={metadata}, facts={facts}")
    return {"historical_rows": history, "metadata_rows": metadata, "game_months": facts,
            "historical_games": games, "games_with_metadata": matched, "games_with_genre": genres}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "collect", "validate"])
    args = parser.parse_args()
    if args.command == "init":
        with connect() as conn:
            conn.execute((Path(__file__).resolve().parents[1] / "sql/bronze.sql").read_text())
    elif args.command == "collect":
        directory = batch_directory(os.environ.get("STEAM_BATCH_NAME", "auto"),
                                    os.environ.get("STEAM_RUN_ID", ""))
        subprocess.run([sys.executable, str(Path(__file__).with_name("load.py")),
                        "steamspy", str(directory)], check=True)
    else:
        with connect() as conn:
            result = validate(conn)
        result["airflow_run_id"] = os.environ.get("STEAM_RUN_ID")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
