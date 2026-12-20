"""Fetch raw Wikipedia 'On This Day' events for all 366 calendar days (MM-DD).

One-off scraper (out of band, not part of the stdlib-only build). Fetches
`https://en.wikipedia.org/api/rest_v1/feed/onthisday/events/{MM}/{DD}` with
polite concurrency and writes a compact JSONL cache of candidates with their
year, summary text, primary Wikipedia URL, and lead extract.

Usage:
    uv run python src/fetch_on_this_day.py --out /tmp/otd_raw.jsonl
"""

import argparse
import calendar
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx

BASE = "https://en.wikipedia.org/api/rest_v1/feed/onthisday/events"
USER_AGENT = "curios-fetch/0.1 (https://github.com/khalido/curios)"
TIMEOUT = httpx.Timeout(connect=5.0, read=20.0, write=5.0, pool=5.0)
MAX_WORKERS = 6


def all_dates() -> list[tuple[int, int]]:
    """All 366 (month, day) pairs using leap year 2024."""
    out = []
    for month in range(1, 13):
        days = calendar.monthrange(2024, month)[1]
        for day in range(1, days + 1):
            out.append((month, day))
    return out


def fetch_day(client: httpx.Client, month: int, day: int) -> tuple[str, list[dict]]:
    mmdd = f"{month:02d}-{day:02d}"
    url = f"{BASE}/{month:02d}/{day:02d}"
    for attempt in range(4):
        try:
            r = client.get(url)
        except httpx.TransportError:
            if attempt < 3:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
        if r.status_code in (429, 500, 502, 503, 504) and attempt < 3:
            time.sleep(1.5 * (attempt + 1))
            continue
        r.raise_for_status()
        events = r.json().get("events") or []
        packed = []
        for ev in events:
            year = ev.get("year")
            text = (ev.get("text") or "").strip()
            pages = ev.get("pages") or []
            if not year or not text or not pages:
                continue
            # Prefer the first page that isn't a bare year/date page
            page = pages[0]
            for p in pages:
                t = (p.get("title") or "").strip()
                if not t.isdigit():
                    page = p
                    break
            page_url = (page.get("content_urls") or {}).get("desktop", {}).get("page")
            if not page_url:
                continue
            packed.append(
                {
                    "date": mmdd,
                    "year": int(year),
                    "text": text,
                    "page_title": page.get("normalizedtitle") or page.get("title"),
                    "source_url": page_url,
                    "extract": (page.get("extract") or "")[:450],
                }
            )
        return mmdd, packed
    raise RuntimeError(f"failed fetching {mmdd}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Wikipedia On This Day (366 days)")
    parser.add_argument("--out", type=Path, required=True, help="Output raw JSONL path")
    args = parser.parse_args()

    dates = all_dates()
    by_day: dict[str, list[dict]] = {}
    headers = {"User-Agent": USER_AGENT}
    with (
        httpx.Client(timeout=TIMEOUT, headers=headers, follow_redirects=True) as client,
        ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool,
    ):
        futs = {pool.submit(fetch_day, client, m, d): (m, d) for m, d in dates}
        for i, fut in enumerate(as_completed(futs), 1):
            mmdd, rows = fut.result()
            by_day[mmdd] = rows
            if i % 60 == 0 or i == len(dates):
                print(f"  {i}/{len(dates)} days fetched", flush=True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with args.out.open("w", encoding="utf-8") as fh:
        for mmdd in sorted(by_day):
            for row in by_day[mmdd]:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                total += 1
    print(f"wrote {total:,} raw events across {len(by_day)}/366 days -> {args.out}")


if __name__ == "__main__":
    main()
