"""What the scripts that judge or write about the texts share. Out of band: these
call the `ko` CLI, so nothing in the build imports them."""

import hashlib
import html
import json
import re
import subprocess
from pathlib import Path

from common import SOURCES_DIR

# What a `ko` call, or reading its answer, can fail with.
FAILURES = (subprocess.SubprocessError, ValueError, KeyError, TypeError)


def ko(args: list[str], text: str) -> dict:
    proc = subprocess.run(["ko", *args], input=text, text=True, capture_output=True, check=True, timeout=120)
    return json.loads(proc.stdout)


def why(exc: Exception) -> str:
    return f"{type(exc).__name__}: {getattr(exc, 'stderr', '') or exc}"[:300]


def prompt_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def plain(kind: str, slug: str) -> str:
    """A fetched piece as plain text."""
    path = SOURCES_DIR / kind / "text" / f"{slug}.xhtml"
    text = re.sub(r"<br ?/>|</(p|h\d|blockquote|div)>", "\n", path.read_text(encoding="utf-8"))
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", "", text))).strip()
