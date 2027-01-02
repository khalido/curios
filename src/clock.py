"""Literary-clock pipeline — minute-keyed quotes for building literary clocks.

Reads the CSV snapshots in `sources/clock/`, dedups, splits each quote around
its time phrase, writes `dist/clock-quotes.json` (keyed `HH:MM → entries`).
Deterministic — a no-source-changed build produces a byte-identical diff.

Run via the `build.py` runner, or stand-alone:
    uv run python src/clock.py            # fetch + rebuild
    uv run python src/clock.py --no-fetch # use the committed sources/
"""

import csv
import json
import re
import sys
import urllib.request
from collections import defaultdict

from common import (
    DIST_DIR,
    RATINGS,
    SOURCES_DIR,
    clean_text,
    normalize_for_key,
    write_json,
)

CLOCK_DIR = SOURCES_DIR / "clock"
RATINGS_FILE = CLOCK_DIR / "ratings.json"
OUTPUT = DIST_DIR / "clock-quotes.json"

# Every clock entry carries these keys; `quote` is the primary text field.
# Exposed so the build runner can describe the dataset in dist/index.json
# without re-deriving the schema (mirrors `flat.TYPES[...]["required"]`).
REQUIRED = [
    "quote", "before", "time_phrase", "after",
    "title", "author", "rating", "lang", "source",
]
TEXT_FIELD = "quote"

ALL_TIMES = [f"{h:02}:{m:02}" for h in range(24) for m in range(60)]
ALL_TIMES_SET = set(ALL_TIMES)

# Each source declares: where to fetch it, where it lands on disk, and how its
# CSV is shaped. The shape lets us share one loader for all sources.
SOURCES = {
    "johannesne": {
        "url": "https://raw.githubusercontent.com/JohsEnevoldsen/literature-clock/master/litclock_annotated.csv",
        "file": CLOCK_DIR / "johannesne.csv",
        "has_header": False,
        "quoting": csv.QUOTE_NONE,
    },
    "scifi-fantasy": {
        "url": "https://raw.githubusercontent.com/brianpipa/literaryclock-scifi-fantasy/master/quote%20to%20image/scifi-fantasy.csv",
        "file": CLOCK_DIR / "scifi-fantasy.csv",
        "has_header": True,
        "quoting": csv.QUOTE_MINIMAL,
    },
}


# Optional local curated JSONL sources (offline, committed under sources/clock/).
# Each line carries: time, time_phrase, quote, title, author, rating (and optional source_url).
JSONL_SOURCES = {
    "curios-gaps": CLOCK_DIR / "curios-gaps.jsonl",
}


def fetch_all() -> None:
    CLOCK_DIR.mkdir(parents=True, exist_ok=True)
    for name, cfg in SOURCES.items():
        print(f"Fetching {name}: {cfg['url']}")
        target = cfg["file"]
        # Atomic write — a partial fetch must not overwrite the committed
        # snapshot in place (--no-fetch would silently use the corrupt copy).
        tmp = target.with_suffix(target.suffix + ".tmp")
        urllib.request.urlretrieve(cfg["url"], tmp)
        tmp.replace(target)
        kb = target.stat().st_size / 1024
        print(f"  saved {target.name} ({kb:.0f} KB)")


def load_source(name: str):
    """Yield raw stripped cell lists from a source CSV. Caller validates shape.

    JohannesNE uses raw pipe-split (no quoting). scifi-fantasy uses standard
    CSV double-quoting. Header rows are skipped if present.
    """
    cfg = SOURCES[name]
    with cfg["file"].open(encoding="utf-8") as f:
        reader = csv.reader(f, delimiter="|", quoting=cfg["quoting"])
        if cfg["has_header"]:
            next(reader, None)
        for row in reader:
            yield [c.strip() for c in row]


# Tokens we know how to handle in the upstream nsfw column. "nsfw" and the
# typo "nswf" are recognized so we drop them cleanly; anything else means
# the row is malformed (a quote bled into this cell during CSV parsing).
KNOWN_NSFW_TOKENS = {"", "sfw", "unknown", "nsfw", "nswf"}


# Upstream CSV typo fixes — `johannesne.csv` uses raw pipe-split (QUOTE_NONE)
# and mixes spelling variants across contributors. Kept small and explicit.
AUTHOR_ALIASES = {
    "C Mantis": "C. Mantis",
    "Donald E Westlake": "Donald E. Westlake",
    "G.J Minett": "G.J. Minett",
    "Hunter S Thompson": "Hunter S. Thompson",
    "JG Ballard": "J.G. Ballard",
    "JK Rowling": "J.K. Rowling",
    "J.R.R Tolkien": "J.R.R. Tolkien",
    "KateThompson": "Kate Thompson",
    "Patrick RobinsonHamilton": "Patrick Robinson-Hamilton",
    "Philip K Dick": "Philip K. Dick",
    "WG Sebald": "W.G. Sebald",
}


def clean_author(raw: str) -> str:
    """Clean upstream CSV artifacts and unify initial spacing on author names."""
    s = clean_text(raw)
    s = s.replace("\\ ", " ").replace("’", "'")
    # Strip stray unmatched trailing/leading quotes from QUOTE_NONE rows
    if s.endswith('"') and s.count('"') % 2 == 1:
        s = s[:-1].strip()
    if s.startswith('"') and s.count('"') % 2 == 1:
        s = s[1:].strip()
    # Unify spaced initials (J. K. Rowling → J.K. Rowling) and missing space after dot (L.P.Hartley → L.P. Hartley)
    s = re.sub(r"\b([A-Z])\.\s+(?=[A-Z]\.)", r"\1.", s)
    s = re.sub(r"\b([A-Z]\.)([A-Z][a-z])", r"\1 \2", s)
    return AUTHOR_ALIASES.get(s, s)


def clean_title(raw: str) -> str:
    """Clean upstream CSV artifacts on book titles."""
    s = clean_text(raw)
    s = s.replace("\\ ", " ").replace("’", "'").replace("‘", "'")
    if s.endswith('"') and s.count('"') % 2 == 1:
        s = s[:-1].strip()
    if s.startswith('"') and s.count('"') % 2 == 1:
        s = s[1:].strip()
    return s


def _canonicalize_field(entries: list[dict], field: str) -> None:
    """Unify case/punctuation variants (e.g. 'Thud' vs 'Thud!') to the most frequent spelling."""
    groups: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for e in entries:
        val = e[field]
        if val:
            groups[normalize_for_key(val)][val] += 1
    canon: dict[str, str] = {}
    for key, counts in groups.items():
        if len(counts) > 1:
            # Prefer highest count, then punctuation (-, !, .), then Title Case, then alphabetical
            best = max(
                counts,
                key=lambda v: (
                    counts[v],
                    sum(ch in "-!.'" for ch in v),
                    sum(1 for w in v.split() if w and w[0].isupper()),
                    -len(v),
                    v,
                ),
            )
            canon[key] = best
    if canon:
        for e in entries:
            k = normalize_for_key(e[field])
            if k in canon:
                e[field] = canon[k]


def dedup_key(time: str, quote: str) -> tuple:
    """Stable dedup key. 120 chars of normalized quote — long enough to be
    distinctive, short enough that small prefix variations don't fragment it.

    Title is intentionally NOT part of the key — different sources spell the
    same book differently. At the same minute, two different books practically
    never share the same first 120 normalized characters of quote text.
    """
    return (time, normalize_for_key(quote)[:120])


def split_around_phrase(quote: str, time_phrase: str):
    """Split quote into (before, after) around time_phrase.
    Returns (None, None) if time_phrase isn't found in quote."""
    if not time_phrase:
        return None, None
    parts = re.split(re.escape(time_phrase), quote, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) != 2:
        return None, None
    return parts[0], parts[1]


def rating_from_nsfw(value: str) -> str | None:
    """Map the upstream nsfw column to a canonical rating. `nsfw` rows return
    None — the caller drops them. `sfw` → `family` ("not explicit" is the
    family tier; these aren't vetted specifically for young children).
    Anything else → `unrated`.
    """
    v = value.lower().strip()
    if v in ("nsfw", "nswf"):  # nswf is a typo in upstream
        return None
    if v == "sfw":
        return "family"
    return "unrated"


def process():
    by_time: dict[str, list[dict]] = defaultdict(list)
    seen: set[tuple] = set()

    drops_by_source = {name: defaultdict(int) for name in SOURCES}
    kept_by_source = {name: 0 for name in SOURCES}
    for name, path in JSONL_SOURCES.items():
        if path.exists():
            drops_by_source[name] = defaultdict(int)
            kept_by_source[name] = 0
    split_failures = 0

    ratings_map: dict[str, str] = {}
    if RATINGS_FILE.exists():
        ratings_map = json.loads(RATINGS_FILE.read_text(encoding="utf-8"))
        for rk, rv in ratings_map.items():
            if rv not in RATINGS:
                sys.exit(f"FAIL: {RATINGS_FILE.name} bad rating {rv!r} for {rk!r}")

    for source_name in SOURCES:
        for cells in load_source(source_name):
            drops = drops_by_source[source_name]

            # Allow 5 or 6 columns — older rows lack the nsfw flag.
            # Anything else is malformed (e.g. brianpipa's CSV has rows
            # where the nsfw cell starts with `"unknown` but never closes,
            # so csv greedily consumes the next row(s) into one giant cell).
            if not (5 <= len(cells) <= 6):
                drops["malformed"] += 1
                continue
            cells = cells + [""] * (6 - len(cells))
            time, phrase_raw, quote_raw, title_raw, author_raw, nsfw_raw = cells

            # Reject rows whose nsfw cell isn't a recognized token — almost
            # always a sign the CSV parser merged adjacent rows.
            nsfw_lower = nsfw_raw.lower()
            if "\n" in nsfw_lower or nsfw_lower not in KNOWN_NSFW_TOKENS:
                drops["malformed"] += 1
                continue

            if time not in ALL_TIMES_SET:
                drops["invalid_time"] += 1
                continue

            rating = rating_from_nsfw(nsfw_raw)
            if rating is None:
                drops["dropped_nsfw"] += 1
                continue

            quote = clean_text(quote_raw)
            title = clean_title(title_raw)
            author = clean_author(author_raw)
            time_phrase = clean_text(phrase_raw)

            key = dedup_key(time, quote)
            if key in seen:
                drops["duplicates"] += 1
                continue
            seen.add(key)

            if rating == "unrated":
                rating = ratings_map.get(f"{time}|{key[1]}", "unrated")

            before, after = split_around_phrase(quote, time_phrase)
            if before is None:
                split_failures += 1

            # Field order: full quote first, then the before/phrase/after triple
            # in reading order so consumers can render them with a single concat.
            entry = {
                "quote": quote,
                "before": before,
                "time_phrase": time_phrase,
                "after": after,
                "title": title,
                "author": author,
                "rating": rating,
                "lang": "en",
                "source": source_name,
            }
            by_time[time].append(entry)
            kept_by_source[source_name] += 1

    for source_name, path in JSONL_SOURCES.items():
        if not path.exists():
            continue
        drops = drops_by_source[source_name]
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            raw = json.loads(line)
            time = raw.get("time", "")
            if time not in ALL_TIMES_SET:
                drops["invalid_time"] += 1
                continue
            rating = raw.get("rating", "family")
            if rating not in RATINGS:
                sys.exit(f"FAIL: {path.name}:{lineno} bad rating {rating!r}")
            url = raw.get("source_url")
            if url is not None and (
                not isinstance(url, str) or not url.startswith(("http://", "https://"))
            ):
                sys.exit(f"FAIL: {path.name}:{lineno} bad source_url {url!r}")
            quote = clean_text(raw["quote"])
            title = clean_title(raw["title"])
            author = clean_author(raw["author"])
            time_phrase = clean_text(raw["time_phrase"])
            key = dedup_key(time, quote)
            if key in seen:
                drops["duplicates"] += 1
                continue
            seen.add(key)

            if rating == "unrated":
                rating = ratings_map.get(f"{time}|{key[1]}", "unrated")
            before, after = split_around_phrase(quote, time_phrase)
            if before is None:
                split_failures += 1
            entry = {
                "quote": quote,
                "before": before,
                "time_phrase": time_phrase,
                "after": after,
                "title": title,
                "author": author,
                "rating": rating,
                "lang": raw.get("lang", "en"),
                "source": source_name,
            }
            if url:
                entry["source_url"] = url
            by_time[time].append(entry)
            kept_by_source[source_name] += 1

    # Unify case/punctuation spelling variants across CSV sources so lookups
    # into dist/books.json and dist/authors.json hit one canonical key.
    all_entries = [e for entries in by_time.values() for e in entries]
    _canonicalize_field(all_entries, "author")
    _canonicalize_field(all_entries, "title")
    flat = [
        {"time": t, **e}
        for t in sorted(by_time)
        for e in by_time[t]
    ]

    return by_time, flat, {
        "kept_by_source": kept_by_source,
        "drops_by_source": {k: dict(v) for k, v in drops_by_source.items()},
        "split_failures": split_failures,
    }


def stats(by_time, flat, build_info) -> dict:
    counts = sorted([len(v) for v in by_time.values()], reverse=True)
    covered = set(by_time.keys())
    missing = sorted(ALL_TIMES_SET - covered)

    rating_counts: dict[str, int] = defaultdict(int)
    for e in flat:
        rating_counts[e["rating"]] += 1

    busiest = sorted(
        [(t, len(v)) for t, v in by_time.items()],
        key=lambda x: x[1],
        reverse=True,
    )[:5]

    return {
        "total_entries": len(flat),
        "minutes_covered": len(covered),
        "minutes_total": len(ALL_TIMES),
        "coverage_pct": round(len(covered) / len(ALL_TIMES) * 100, 2),
        "missing_minutes": missing,
        "distribution": {
            "single": sum(1 for c in counts if c == 1),
            "two": sum(1 for c in counts if c == 2),
            "three_plus": sum(1 for c in counts if c >= 3),
            "more_than_five": sum(1 for c in counts if c > 5),
            "max_per_minute": counts[0] if counts else 0,
            "busiest_minutes": [{"time": t, "count": c} for t, c in busiest],
        },
        "rating_breakdown": dict(rating_counts),
        "by_source": build_info["kept_by_source"],
        "build_drops": build_info["drops_by_source"],
        "split_failures": build_info["split_failures"],
        "sources": [
            {"name": name, "url": cfg["url"]} for name, cfg in SOURCES.items()
        ],
    }


def report(st: dict) -> None:
    print(f"clock:      {st['total_entries']:,} entries")
    print(f"  by source:  {st['by_source']}")
    print(
        f"  coverage:   {st['minutes_covered']}/{st['minutes_total']} "
        f"({st['coverage_pct']}%)"
    )
    if st["missing_minutes"]:
        print(f"  missing:    {len(st['missing_minutes'])} minutes")
    d = st["distribution"]
    print(
        f"  per-minute: 1={d['single']}  2={d['two']}  3+={d['three_plus']}  "
        f">5={d['more_than_five']}  max={d['max_per_minute']}"
    )
    print(f"  ratings:    {st['rating_breakdown']}")
    print(f"  drops:      {st['build_drops']}")
    if st["split_failures"]:
        print(f"  split fails: {st['split_failures']}")


def build(fetch: bool = True) -> dict:
    """Build `dist/clock-quotes.json`. Returns the per-type stats dict."""
    if fetch:
        fetch_all()
    else:
        for cfg in SOURCES.values():
            if not cfg["file"].exists():
                sys.exit(f"--no-fetch given but {cfg['file']} does not exist")

    by_time, flat, info = process()
    keyed = {t: by_time[t] for t in sorted(by_time)}
    write_json(OUTPUT, keyed)
    st = stats(by_time, flat, info)
    report(st)
    return st


def verify() -> None:
    keyed = json.loads(OUTPUT.read_text(encoding="utf-8"))
    required = set(REQUIRED)
    valid_sources = set(SOURCES) | set(JSONL_SOURCES)
    total = 0
    for time, entries in keyed.items():
        if not re.match(r"^\d{2}:\d{2}$", time):
            sys.exit(f"FAIL: bad time key {time!r}")
        for e in entries:
            total += 1
            missing = required - e.keys()
            if missing:
                sys.exit(f"FAIL: {time} entry missing keys {missing}")
            if e["source"] not in valid_sources:
                sys.exit(f"FAIL: {time} entry has unknown source {e['source']!r}")
            if e["rating"] not in RATINGS:
                sys.exit(f"FAIL: {time} entry has bad rating {e['rating']!r}")
            # before is None iff after is None — both indicate the time
            # phrase couldn't be located. Consumers must null-check.
            if (e["before"] is None) != (e["after"] is None):
                sys.exit(f"FAIL: {time} entry has before/after nullability mismatch")
    print(f"clock verify ok — {len(keyed)} minutes, {total} entries")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--verify" in args:
        verify()
    else:
        build(fetch="--no-fetch" not in args)
