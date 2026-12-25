"""Offline regression check for the curated Health57 oral screening correction.

The two PDFs are the exact archived manual versions in manifest.json.
Run from the repository with python scripts/check_health57.py.
A future revised manual can legitimately change its schema; update the
version-specific expectations after reviewing that source, not by adding
undocumented fields or exceptions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from translation_overrides import cache_for_manual

ROOT = Path(__file__).resolve().parent.parent
ORAL_CODES = "0 1 2 3 4 5 6 7 71 72 73 76 8 9 10 11(99)".split()
CONF_CODES = "00 08 09 10 11 12 13 14 15 16 17(99) 20".split()
RE_CODES = "00 20 12 13 08 09 10 14 15 16 99".split()
RE_TITLE = "Clinical diagnosis (re-examination) result"
PD_LEGACY = "ID ID_S ID_ROC ID_TYPE SEX BIRTH_YM LIVING REG NATIVE".split()


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def key(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def validate():
    manifests = {
        (v["code"], v["version_id"]): v
        for v in read("manifest.json")["versions"]
    }
    versions = {}
    shared = {key("白斑"): "vitiligo", key("紅白斑"): "vulvar dermatitis"}
    scoped = cache_for_manual(shared, "Health57")
    assert scoped[key("白斑")] == "Leukoplakia"
    assert scoped[key("紅白斑")] == "Erythroleukoplakia"
    assert scoped[key("非均質性白斑")] == "Non-homogeneous leukoplakia"
    assert scoped[key("紅斑")] == "Erythroplakia"
    assert scoped[key("口腔黏膜下纖維化症")] == "Oral submucous fibrosis"
    assert scoped[key("扁平苔癬或類扁平苔癬反應(lichen planus, lichenoidreaction)")] == "Lichen planus or lichenoid reaction"
    assert cache_for_manual(shared, "Health01") == shared
    assert shared[key("白斑")] == "vitiligo", "shared cache was modified"

    for version, oral, conf in [
        ("legacy", "ORAL_RESULT", "CONF_RESULT"),
        ("post-20250624", "ORALRESULT", "CONFIRMRESULT"),
    ]:
        d = read(f"extracted/Health57/{version}.json")
        versions[version] = d
        manifest = manifests["Health57", version]
        pdf = ROOT / "raw_pdfs" / manifest["local_filename"]
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == d["pdf_sha256"] == manifest["sha256"]
        cbs = d["codebooks"]
        cb = cbs[oral]
        entries = cb["entries"]
        assert [e["code"] for e in entries] == ORAL_CODES, f"{version}: missing/duplicate oral codes"
        assert [[e["code"], e["label_zh"]] for e in entries] == cb["grid"]["rows"]
        assert [e["code"] for e in cbs[conf]["entries"]] == CONF_CODES
        for name in [oral, conf] + (["RE_EXAMINATION_RESULT"] if version == "legacy" else []):
            for e in cbs[name]["entries"]:
                assert e["label_en"] == scoped[key(e["label_zh"])], (version, name, e)
        pd = [f for f in d["fields"] if f["table"] == "H_BHP_OMS_PD"]
        table = next(t for t in d["tables"] if t["code_short"] == "H_BHP_OMS_PD")
        if version == "legacy":
            assert [f["name_en"] for f in pd] == PD_LEGACY
            assert [f["seq"] for f in pd] == list(range(1, 10))
            assert table["field_count_declared"] == 10 and table["fields_parsed"] == 9
            assert "fields:H_BHP_OMS_PD" in read("qa_exceptions.json")["Health57/legacy"]
            reexam = cbs["RE_EXAMINATION_RESULT"]
            assert reexam["field_en"] == RE_TITLE
            assert [e["code"] for e in reexam["entries"]] == RE_CODES
            fields = {f["name_en"]: f for f in d["fields"] if f["table"] == "H_BHP_OMS_CUT"}
            assert fields["RE_EXAMINATION_RESULT"]["name_zh_en"] == RE_TITLE
            for name in ("RE_EXAMINATION_RESULT", "HASCUT"):
                f = fields[name]
                assert f["description_en"] == scoped[key(f["description_zh"])]
                assert (f["available_notes"][0]["roc_year"], f["available_notes"][0]["ad_year"]) == (114, 2025)
        else:
            assert [f["seq"] for f in pd] == list(range(1, 11))
            assert table["field_count_declared"] == table["fields_parsed"] == 10
            assert (pd[-1]["name_en"], pd[-1]["type"], pd[-1]["length"]) == ("BIRTH_Y", "Char", 4)

    # Structural diff includes full field objects for additions/removals.
    diff = read("extracted/Health57/diff_legacy__post-20250624.json")
    for kind, version in [("removed", "legacy"), ("added", "post-20250624")]:
        source = {(f["table"], f["name_en"]): f for f in versions[version]["fields"]}
        for f in diff[kind]:
            assert f == source[f["table"], f["name_en"]], (kind, f["name_en"])


if __name__ == "__main__":
    validate()
    print("HEALTH57: PASS — archived PDF hashes, PD rows, codebooks, translations, scoped cache and diff.")
