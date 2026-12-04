"""Transactional, replay-safe loaders for the project's bronze tables."""
import argparse
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

HEADERS = ["Month_Year", "Avg_players", "Gain", "Percent_Gain",
           "Peak_Players", "URL", "Date", "Game_Name"]


def historical_rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None or set(reader.fieldnames) != set(HEADERS) or len(reader.fieldnames) != len(HEADERS):
            raise ValueError(f"Expected CSV columns: {', '.join(HEADERS)}")
        rows = []
        for number, row in enumerate(reader, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed CSV row {number}")
            if any(not row[key].strip() for key in ("Month_Year", "URL", "Date")):
                raise ValueError(f"Missing load key or month in CSV row {number}")
            rows.append(tuple(row[key] for key in HEADERS))
    if not rows:
        raise ValueError("CSV contains no data rows")
    return rows


def metadata_rows(path, collected_at):
    timestamp = datetime.fromisoformat(collected_at.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        raise ValueError("collected-at must include a timezone, e.g. 2026-12-04T10:00:00Z")
    timestamp = timestamp.astimezone(timezone.utc)
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    # Accept a SteamSpy bulk response, one appdetails response, or a list of details.
    if isinstance(payload, dict):
        payload = [payload] if "appid" in payload else list(payload.values())
    if not isinstance(payload, list) or not payload:
        raise ValueError("Expected a nonempty SteamSpy object or list of objects")
    rows, seen = [], set()
    for item in payload:
        if not isinstance(item, dict):
            raise ValueError("Each metadata record must be an object")
        appid = item.get("appid")
        if isinstance(appid, bool) or not isinstance(appid, int) or appid <= 0:
            raise ValueError("Each metadata record needs a positive integer appid")
        if appid in seen:
            raise ValueError(f"Duplicate appid {appid}: merge bulk and details before loading")
        seen.add(appid)
        rows.append((appid, timestamp, Jsonb(item)))
    return rows


def load(conn, kind, rows):
    with conn.cursor() as cursor:
        if kind == "historical":
            cursor.executemany("""
                INSERT INTO bronze.historical_players
                (month_year, avg_players, gain, percent_gain, peak_players,
                 url, activity_date, game_name)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (url, activity_date) DO NOTHING
            """, rows)
        else:
            cursor.executemany("""
                INSERT INTO bronze.steam_metadata (appid, collected_at, payload)
                VALUES (%s, %s, %s)
                ON CONFLICT (appid, collected_at) DO NOTHING
            """, rows)
        return cursor.rowcount


def connect():
    return psycopg.connect(
        host=os.environ["WAREHOUSE_HOST"],
        port=os.environ.get("WAREHOUSE_PORT", "5432"),
        dbname=os.environ["WAREHOUSE_DB"],
        user=os.environ["WAREHOUSE_USER"],
        password=os.environ["WAREHOUSE_PASSWORD"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="kind", required=True)
    historical = commands.add_parser("historical")
    historical.add_argument("path")
    metadata = commands.add_parser("metadata")
    metadata.add_argument("path")
    metadata.add_argument("--collected-at", required=True,
                          help="Original batch timestamp, unchanged on retries")
    collector = commands.add_parser("steamspy", help="Collect, save, and load a resumable batch")
    collector.add_argument("batch_directory", help="Reuse this directory on retries")
    args = parser.parse_args()
    if args.kind == "steamspy":
        from steamspy import collect
        with connect() as conn:
            records = conn.execute("""
                SELECT DISTINCT substring(url from '/app/([0-9]+)')::integer
                FROM bronze.historical_players
            """).fetchall()
        appids = [record[0] for record in records]
        if any(appid is None or appid <= 0 for appid in appids):
            raise ValueError("Historical CSV contains an invalid Steam app URL")
        args.path, args.collected_at = collect(args.batch_directory, appids)
        args.kind = "metadata"
    rows = (historical_rows(args.path) if args.kind == "historical"
            else metadata_rows(args.path, args.collected_at))
    with connect() as conn:
        inserted = load(conn, args.kind, rows)
    print(f"{args.kind}: input={len(rows)}, inserted={inserted}, skipped={len(rows) - inserted}")


if __name__ == "__main__":
    main()
