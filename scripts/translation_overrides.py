"""Manual-scoped translations take precedence over the shared SHA-1 cache.

Health57 uses oral-cancer terminology. The same Chinese text (e.g. 白斑)
can refer to a different condition in another manual, so the shared cache
must not be edited globally to fix this particular context.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def cache_for_manual(cache: dict[str, str], code: str) -> dict[str, str]:
    if code != "Health57":
        return cache
    overrides = json.loads(
        (ROOT / "translations" / "health57_overrides.json").read_text(encoding="utf-8")
    )
    return {**cache, **{
        hashlib.sha1(zh.encode("utf-8")).hexdigest()[:16]: en
        for zh, en in overrides.items()
    }}
