"""Manual-scoped translations take precedence over the shared SHA-1 cache.

Health57 uses oral-cancer terminology. The same Chinese text (e.g. 白斑)
can refer to a different condition in another manual, so the shared cache
must not be edited globally to fix this particular context. Society20 likewise
keeps exact source-translated survey labels and response sets in a scoped cache.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def cache_for_manual(cache: dict[str, str], code: str) -> dict[str, str]:
    filename = {"Health57": "health57_overrides.json", "Society20": "society20_overrides.json", "Health09": "health09_overrides.json", "Health55": "health55_overrides.json", "Health56": "health56_overrides.json", "Health59": "health59_overrides.json"}.get(code)
    if filename is None:
        return cache
    overrides = json.loads(
        (ROOT / "translations" / filename).read_text(encoding="utf-8")
    )
    return {**cache, **{
        hashlib.sha1(zh.encode("utf-8")).hexdigest()[:16]: en
        for zh, en in overrides.items()
    }}
