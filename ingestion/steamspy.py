"""Collect a resumable SteamSpy batch; retain raw responses before loading bronze."""
import fcntl
import json
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_URL = "https://steamspy.com/api.php"


def save_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pause(seconds):
    # Keep individual sleeps bounded, including long Retry-After responses.
    while seconds > 0:
        duration = min(seconds, 30)
        time.sleep(duration)
        seconds -= duration


def retry_after(value):
    if not value:
        return 0
    try:
        return max(0, float(value))
    except ValueError:
        try:
            return max(0, parsedate_to_datetime(value).timestamp() - time.time())
        except (ValueError, TypeError):
            return 0


class Client:
    def __init__(self, directory):
        self.clock_path = directory / "request-times.json"

    def get(self, params):
        for attempt in range(4):
            clock = read_json(self.clock_path) if self.clock_path.exists() else {}
            now = time.time()
            wait = max(0, clock.get("any", 0) + 1.1 - now)
            if params["request"] == "all":
                wait = max(wait, clock.get("all", 0) + 60.1 - now)
            pause(wait)
            clock["any"] = time.time()
            if params["request"] == "all":
                clock["all"] = clock["any"]
            save_json(self.clock_path, clock)
            request = Request(API_URL + "?" + urlencode(params),
                              headers={"User-Agent": "SteamDataEngineeringProject/1.0"})
            delay = 2 ** (attempt + 1)
            try:
                with urlopen(request, timeout=30) as response:
                    return json.load(response)
            except HTTPError as error:
                if error.code not in (408, 429, 500, 502, 503, 504):
                    raise
                delay = max(delay, retry_after(error.headers.get("Retry-After")))
                reason = f"HTTP {error.code}"
            except (URLError, TimeoutError, json.JSONDecodeError) as error:
                reason = str(error)
            if attempt == 3:
                raise RuntimeError(f"SteamSpy request failed after 4 attempts: {params}: {reason}")
            print(f"Retrying {params} after {delay:.1f}s: {reason}", flush=True)
            pause(delay)


def valid_app(item):
    return (isinstance(item, dict) and type(item.get("appid")) is int
            and item["appid"] > 0)


def collect(directory, appids, fetch=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # One writer per batch, including multiple containers sharing this directory.
    with (directory / ".lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Another collector is already using this batch") from error
        return collect_locked(directory, sorted(set(appids)), fetch or Client(directory).get)


def collect_locked(directory, appids, fetch):
    if not appids:
        raise ValueError("Load historical CSV before collecting metadata")
    manifest_path = directory / "manifest.json"
    if manifest_path.exists():
        manifest = read_json(manifest_path)
        if manifest["appids"] != appids:
            raise ValueError("Historical app IDs changed; use a new batch directory")
    else:
        manifest = {"collected_at": datetime.now(timezone.utc).isoformat(),
                    "appids": appids, "bulk_page": 0}
        save_json(manifest_path, manifest)
    bulk_path = directory / "bulk.json"
    if bulk_path.exists():
        bulk = read_json(bulk_path)
    else:
        bulk = fetch({"request": "all", "page": 0})
        if not isinstance(bulk, dict) or not bulk or not all(valid_app(x) for x in bulk.values()):
            raise ValueError("SteamSpy returned an invalid bulk response")
        save_json(bulk_path, bulk)
    merged = {str(item["appid"]): item for item in bulk.values() if item["appid"] != 999999}
    details = directory / "details"
    details.mkdir(exist_ok=True)
    unavailable = []
    for index, appid in enumerate(appids, 1):
        path = details / f"{appid}.json"
        if path.exists():
            detail = read_json(path)
        else:
            detail = fetch({"request": "appdetails", "appid": appid})
            if detail not in ({}, []) and (not valid_app(detail) or detail["appid"] not in (appid, 999999)):
                raise ValueError(f"Invalid SteamSpy response for app {appid}")
            save_json(path, detail)
        if not detail or detail.get("appid") == 999999:
            unavailable.append(appid)
        else:
            merged[str(appid)] = {**merged.get(str(appid), {}), **detail}
        print(f"SteamSpy details {index}/{len(appids)}: app {appid}", flush=True)
    output = directory / "steamspy.json"
    save_json(output, merged)
    manifest["records"] = len(merged)
    manifest["unavailable_details"] = unavailable
    manifest["complete"] = True
    save_json(manifest_path, manifest)
    print(f"Saved {len(merged)} metadata records; unavailable details: {unavailable}", flush=True)
    return output, manifest["collected_at"]
