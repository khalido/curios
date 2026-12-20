"""On This Day pipeline — calendar-keyed historical events (`MM-DD → [entries]`).

Reads committed JSONL snapshots in `sources/on-this-day/*.jsonl`, validates,
dedups, sorts, and writes `dist/on-this-day.json`. Stdlib-only and deterministic,
mirroring `clock.py`'s keyed shape (366 calendar days including `02-29`).

Run via `src/build.py`, or stand-alone:
    uv run python src/on_this_day.py
    uv run python src/on_this_day.py --verify
"""

import calendar
import json
import sys
from collections import defaultdict

from common import (
    DIST_DIR,
    RATINGS,
    SOURCES_DIR,
    clean_text,
    normalize_for_key,
    write_json,
)

OTD_DIR = SOURCES_DIR / "on-this-day"
OUTPUT = DIST_DIR / "on-this-day.json"

CATEGORIES = [
    "space",
    "science",
    "inventions",
    "exploration",
    "nature",
    "culture",
    "history",
    "australia",
]
REQUIRED = ["year", "event", "category", "rating", "lang", "source", "source_url"]
TEXT_FIELD = "event"
MAX_LENGTH = 200
RECEIPT_LIMIT = 140

ALL_DAYS = [
    f"{m:02d}-{d:02d}"
    for m in range(1, 13)
    for d in range(1, calendar.monthrange(2024, m)[1] + 1)
]
ALL_DAYS_SET = set(ALL_DAYS)


def _snapshots():
    if not OTD_DIR.exists():
        return []
    return sorted(OTD_DIR.glob("*.jsonl"))


def _order_counts(counts: dict[str, int], order: list[str]) -> dict[str, int]:
    rank = {k: i for i, k in enumerate(order)}
    keys = sorted(counts, key=lambda k: (rank.get(k, len(order)), k))
    return {k: counts[k] for k in keys}


def process():
    by_day: dict[str, list[dict]] = defaultdict(list)
    seen: set[tuple] = set()
    kept_by_source: dict[str, int] = defaultdict(int)
    drops: dict[str, int] = defaultdict(int)

    for snapshot in _snapshots():
        for lineno, line in enumerate(snapshot.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                sys.exit(f"FAIL: {snapshot.name}:{lineno} is not valid JSON")

            date = raw.get("date", "")
            if date not in ALL_DAYS_SET:
                sys.exit(f"FAIL: {snapshot.name}:{lineno} bad date {date!r}")
            year = raw.get("year")
            if isinstance(year, bool) or not isinstance(year, int):
                sys.exit(f"FAIL: {snapshot.name}:{lineno} bad year {year!r}")
            for field in ("event", "category", "rating", "source", "source_url"):
                if not raw.get(field):
                    sys.exit(f"FAIL: {snapshot.name}:{lineno} missing {field!r}")
            if raw["category"] not in CATEGORIES:
                sys.exit(f"FAIL: {snapshot.name}:{lineno} bad category {raw['category']!r}")
            if raw["rating"] not in RATINGS:
                sys.exit(f"FAIL: {snapshot.name}:{lineno} bad rating {raw['rating']!r}")
            url = raw["source_url"]
            if not isinstance(url, str) or not url.startswith(("http://", "https://")):
                sys.exit(f"FAIL: {snapshot.name}:{lineno} bad source_url {url!r}")

            event = clean_text(raw["event"])
            if not event:
                sys.exit(f"FAIL: {snapshot.name}:{lineno} empty event after clean_text")
            if len(event) > MAX_LENGTH:
                sys.exit(
                    f"FAIL: {snapshot.name}:{lineno} event length {len(event)} "
                    f"exceeds max_length {MAX_LENGTH}"
                )

            key = (date, year, normalize_for_key(event)[:100])
            if key in seen:
                drops["duplicates"] += 1
                continue
            seen.add(key)

            entry = {
                "year": year,
                "event": event,
                "category": raw["category"],
                "rating": raw["rating"],
                "lang": raw.get("lang") or "en",
                "source": raw["source"],
                "source_url": url,
            }
            by_day[date].append(entry)
            kept_by_source[raw["source"]] += 1

    keyed = {
        day: sorted(by_day[day], key=lambda e: (e["year"], e["event"]))
        for day in sorted(by_day)
    }
    return keyed, dict(kept_by_source), dict(drops)


def stats(keyed: dict[str, list[dict]], kept_by_source: dict, drops: dict) -> dict:
    entries = [e for items in keyed.values() for e in items]
    rating_counts: dict[str, int] = defaultdict(int)
    cat_counts: dict[str, int] = defaultdict(int)
    for e in entries:
        rating_counts[e["rating"]] += 1
        cat_counts[e["category"]] += 1
    covered = set(keyed)
    missing = sorted(ALL_DAYS_SET - covered)
    lengths = sorted(len(e["event"]) for e in entries)
    return {
        "total_entries": len(entries),
        "days_covered": len(covered),
        "days_total": len(ALL_DAYS),
        "coverage_pct": round(len(covered) / len(ALL_DAYS) * 100, 2),
        "missing_days": missing,
        "by_source": kept_by_source,
        "rating_breakdown": dict(rating_counts),
        "category_breakdown": _order_counts(cat_counts, CATEGORIES),
        "build_drops": drops,
        "text_length": {
            "min": lengths[0] if lengths else 0,
            "median": lengths[len(lengths) // 2] if lengths else 0,
            "max": lengths[-1] if lengths else 0,
            "receipt_limit": RECEIPT_LIMIT,
            "within_receipt_limit": sum(1 for n in lengths if n <= RECEIPT_LIMIT),
        },
    }


def build() -> dict | None:
    if not _snapshots():
        print(f"{'on-this-day:':<13} no sources/on-this-day/*.jsonl — skipped")
        return None
    keyed, kept_by_source, drops = process()
    write_json(OUTPUT, keyed)
    st = stats(keyed, kept_by_source, drops)
    print(
        f"{'on-this-day:':<13} {st['total_entries']:,} entries  "
        f"coverage={st['days_covered']}/{st['days_total']} ({st['coverage_pct']}%)  "
        f"ratings={st['rating_breakdown']}"
    )
    return st


def verify() -> None:
    if not OUTPUT.exists():
        print(f"{'on-this-day:':<13} no {OUTPUT.name} — skipped")
        return
    keyed = json.loads(OUTPUT.read_text(encoding="utf-8"))
    if not isinstance(keyed, dict):
        sys.exit(f"FAIL: {OUTPUT.name} is not a JSON object")
    required = set(REQUIRED)
    total = 0
    for day, entries in keyed.items():
        if day not in ALL_DAYS_SET:
            sys.exit(f"FAIL: bad date key {day!r}")
        if not isinstance(entries, list):
            sys.exit(f"FAIL: {day} entries is not a list")
        for i, e in enumerate(entries):
            total += 1
            missing = required - e.keys()
            if missing:
                sys.exit(f"FAIL: {day}[{i}] missing keys {missing}")
            if isinstance(e["year"], bool) or not isinstance(e["year"], int):
                sys.exit(f"FAIL: {day}[{i}] bad year {e['year']!r}")
            for field in ("event", "category", "rating", "lang", "source", "source_url"):
                if not isinstance(e[field], str) or not e[field].strip():
                    sys.exit(f"FAIL: {day}[{i}] empty {field!r}")
            if e["category"] not in CATEGORIES:
                sys.exit(f"FAIL: {day}[{i}] bad category {e['category']!r}")
            if e["rating"] not in RATINGS:
                sys.exit(f"FAIL: {day}[{i}] bad rating {e['rating']!r}")
            if not e["source_url"].startswith(("http://", "https://")):
                sys.exit(f"FAIL: {day}[{i}] bad source_url {e['source_url']!r}")
            if len(e["event"]) > MAX_LENGTH:
                sys.exit(f"FAIL: {day}[{i}] event exceeds max_length {MAX_LENGTH}")
    print(f"on-this-day verify ok — {len(keyed)} days, {total} entries")


if __name__ == "__main__":
    if "--verify" in sys.argv[1:]:
        verify()
    else:
        build()
