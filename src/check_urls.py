"""Out-of-band link checker for `dist/*.json`.

Walks every built dataset in `dist/` (or one named type), collects all unique
`source_url` values and the pages in `sources`, and checks that each returns HTTP 2xx/3xx. Bot-blocked
403 responses are retried once with a standard browser User-Agent so real 404s
separate cleanly from Cloudflare/WAF blocks. A 429 ("too many requests") is
tried once more, and never counted as broken. English Wikipedia pages are looked
up 50 at a time through its API.

Usage:
    uv run python src/check_urls.py             # check every built dataset
    uv run python src/check_urls.py fact        # check one dataset
    uv run python src/check_urls.py puzzle fact # check several
"""

import asyncio
import json
import sys
from collections import defaultdict
from unicodedata import normalize
from urllib.parse import unquote, urlsplit

import httpx

import classic_puzzles
import clock
import flat
import on_this_day
import reading
import survival
from common import DIST_DIR

INDEXES = flat.TYPES | reading.KINDS | {m.KIND: {"output": m.OUTPUT} for m in (classic_puzzles, survival)}
# Asks bots to stay off its site, and answers 429. fetch_texts.py reads its git repos instead.
SKIP_HOST = "https://standardebooks.org/"
WIKIPEDIA = "https://en.wikipedia.org/wiki/"
ALL_TYPES = ["clock", "on-this-day", *INDEXES]

BOT_HEADERS = {
    "User-Agent": "curios-verifier/1.0 (+https://github.com/khalido/curios)",
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
}
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def collect_urls(types: list[str]) -> dict[str, list[str]]:
    """Map each unique source_url to the list of dataset types that reference it."""
    url_to_types: dict[str, list[str]] = defaultdict(list)
    for t in types:
        if t in ("clock", "on-this-day"):
            path = clock.OUTPUT if t == "clock" else on_this_day.OUTPUT
            if not path.exists():
                continue
            keyed = json.loads(path.read_text(encoding="utf-8"))
            entries = [e for qs in keyed.values() for e in qs]
        else:
            path = DIST_DIR / INDEXES[t]["output"]
            if not path.exists():
                continue
            entries = json.loads(path.read_text(encoding="utf-8"))
        seen_in_type: set[str] = set()
        for entry in entries:
            for u in (entry.get("source_url"), *(s["url"] for s in entry.get("sources", []))):
                if u and u not in seen_in_type and not u.startswith(SKIP_HOST):
                    seen_in_type.add(u)
                    url_to_types[u].append(t)
    return dict(url_to_types)


async def check_wikipedia(client: httpx.AsyncClient, urls: list[str]) -> dict[str, int | str]:
    """200 or 404 for up to 50 pages in one request. Empty if the API won't
    answer, and then each page is asked for by itself."""
    titles = {u: normalize("NFC", unquote(urlsplit(u).path.removeprefix("/wiki/"))).replace("_", " ") for u in urls}
    try:
        r = await client.post("https://en.wikipedia.org/w/api.php", data={"action": "query", "format": "json", "formatversion": 2, "titles": "|".join(titles.values())})
        r.raise_for_status()
        query = r.json()["query"]
    except (httpx.HTTPError, KeyError, ValueError):
        return {}
    renamed = {n["from"]: n["to"] for n in query.get("normalized", [])}
    there = {p["title"] for p in query["pages"] if not p.get("missing") and not p.get("invalid")}
    return {u: 200 if renamed.get(t, t) in there else 404 for u, t in titles.items()}


async def check_all(urls: list[str], concurrency: int = 16, per_host: int = 4) -> dict[str, int | str]:
    sem = asyncio.Semaphore(concurrency)
    hosts: dict[str, asyncio.Semaphore] = defaultdict(lambda: asyncio.Semaphore(per_host))
    results: dict[str, int | str] = {}
    async with httpx.AsyncClient(
        follow_redirects=True, timeout=15, headers=BOT_HEADERS
    ) as client:

        async def check_one(u: str) -> None:
            async with hosts[urlsplit(u).netloc], sem:
                try:
                    r = await client.head(u)
                    if r.status_code == 429:
                        await asyncio.sleep(5)
                        r = await client.head(u)
                    if r.status_code in (400, 403, 404, 405):  # some sites only answer a GET
                        r = await client.get(u, headers=BROWSER_HEADERS)
                    results[u] = r.status_code
                except httpx.HTTPError as exc:
                    results[u] = f"ERR:{type(exc).__name__}"

        wiki = [u for u in urls if u.startswith(WIKIPEDIA)]
        for i in range(0, len(wiki), 50):
            results |= await check_wikipedia(client, wiki[i : i + 50])
        await asyncio.gather(*(check_one(u) for u in urls if u not in results))
    return results


def main() -> None:
    req = sys.argv[1:]
    if req:
        unknown = [t for t in req if t not in ALL_TYPES]
        if unknown:
            sys.exit(f"unknown type(s): {unknown} — known: {', '.join(ALL_TYPES)}")
        types = req
    else:
        types = list(ALL_TYPES)

    url_to_types = collect_urls(types)
    if not url_to_types:
        print("no links found")
        return

    print(f"checking {len(url_to_types)} unique URLs across {', '.join(types)}...")
    results = asyncio.run(check_all(sorted(url_to_types)))

    ok = [u for u, s in results.items() if isinstance(s, int) and 200 <= s < 400]
    blocked = [u for u, s in results.items() if s == 403]
    busy = [u for u, s in results.items() if s == 429]
    broken = [
        (u, s)
        for u, s in sorted(results.items())
        if not (isinstance(s, int) and 200 <= s < 400) and s not in (403, 429)
    ]

    print(
        f"ok (2xx/3xx): {len(ok)}  |  403 (bot-blocked): {len(blocked)}  |  "
        f"429 (too busy to say): {len(busy)}  |  "
        f"broken: {len(broken)}"
    )
    if blocked:
        print("\n--- 403 (bot-blocked — check manually) ---")
        for u in sorted(blocked):
            print(f"  403 [{','.join(url_to_types[u])}] {u}")
    if busy:
        print("\n--- 429 (too busy to say — not checked) ---")
        for u in sorted(busy):
            print(f"  429 [{','.join(url_to_types[u])}] {u}")
    if broken:
        print("\n--- BROKEN ---")
        for u, s in broken:
            print(f"  {s} [{','.join(url_to_types[u])}] {u}")
        sys.exit(1)


if __name__ == "__main__":
    main()
