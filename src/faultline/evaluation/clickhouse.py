"""Read-only queries against ClickHouse's public PyPI dataset (no account needed)."""

import json
import time

import httpx

URL = "https://sql-clickhouse.clickhouse.com/?user=demo"


def query(client: httpx.Client, sql: str) -> list[dict]:
    last, attempt = "", 0
    deadline = time.monotonic() + 2 * 3600
    while attempt < 4 and time.monotonic() < deadline:
        try:
            resp = client.post(URL, content=f"{sql} FORMAT JSONEachRow".encode())
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        else:
            # ClickHouse can report an error in the body after it has started a 200 response
            if resp.status_code == 200 and "DB::Exception" not in resp.text[-2000:]:
                return [json.loads(line) for line in resp.text.splitlines() if line]
            last = f"{resp.status_code}: {resp.text[-400:]}"
            if "QUOTA_EXCEEDED" in resp.text:  # hourly allowance of the free login: wait it out
                time.sleep(120)
                continue
        attempt += 1
        time.sleep(2**attempt)
    raise RuntimeError(f"ClickHouse query failed: {last}")
