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
PATHO_CODES = "21 22 23 24 25 26(99)".split()
# CUT_RESULT is printed as three lists (pp. 11-13): a first list with no heading,
# then the 106 and 113 form versions. Codes repeat across lists with other meanings.
CUT_LISTS = [
    "0 1 2 3 4 5 6 7 a b c d 8".split(),
    "00 02 03 04 05 06 07 e f g 09 10 11 12 99".split(),
    "00 02 03 04 05 06 07 08 09 10 11 12 14 15 16 99".split(),
]
CUT_HEADINGS = ["106年表單版本", "113年表單版本"]

# Exact Health57 screening facility field translations: keep source codes and sizes.
SCREENING = {
    "legacy": [("CHECK_UNIT", "檢查醫療院所代碼", "Screening healthcare facility code", 9),
               ("CHECK_CITY", "檢查醫療院所地區", "Screening healthcare facility area code", 4),
               ("CHECK_HOS", "檢查醫療院所層級", "Screening healthcare facility level", 2)],
    "post-20250624": [("CHECKUNIT", "檢查醫療院所代碼", "Screening healthcare facility code", 20),
                      ("CHECKUNIT_CITY", "檢查醫療院所地區", "Screening healthcare facility area code", 4),
                      ("CHECKUNIT_HOS", "檢查醫療院所層級", "Screening healthcare facility level", 2)],
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def key(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def squash(text):
    """Extraction drops or adds spaces inside Latin text; compare without them."""
    return "".join(text.split())


def check_pathology(version, d, patho, cut, scoped):
    cbs = d["codebooks"]
    assert [e["code"] for e in cbs[patho]["entries"]] == PATHO_CODES, f"{version}: PATHO codes"
    assert cbs[patho]["field_en"] == "Pathological diagnosis result"
    entries = cbs[cut]["entries"]
    sections = list(dict.fromkeys(e["section"] for e in entries))
    assert len(sections) == 3, f"{version}: CUT_RESULT is three lists"
    lists = [[e["code"] for e in entries if e["section"] == s] for s in sections]
    assert lists == CUT_LISTS, f"{version}: CUT_RESULT codes merged, missing or duplicated"
    assert cbs[cut]["field_en"] == "Pathological diagnosis (confirmed) result"
    assert "form version" in cbs[cut]["note"]
    # The archived ROC 113 source has a Chinese/printed-English contradiction.
    # Preserve the raw bilingual entry and the existing explanatory note.
    conflict = [e for e in entries if e["code"] == "08" and "ROC 113" in e["section"]]
    assert len(conflict) == 1, (version, cut, "ROC 113 code 08")
    assert "非鱗狀上皮病變(squamous lesions" in conflict[0]["label_zh"]
    assert "non-squamous epithelial lesions" in conflict[0]["label_en"]
    assert 'English says "squamous lesions"' in cbs[cut]["note"]
    assert "English label here follows the Chinese" in cbs[cut]["note"]
    # the table as printed: same rows in the same order, the two headings between the lists
    rows = cbs[cut]["grid"]["rows"]
    assert [r[0] for r in rows if len(r) == 1] == CUT_HEADINGS
    assert [[r[0], squash(r[1])] for r in rows if len(r) == 2] == \
        [[e["code"], squash(e["label_zh"])] for e in entries], f"{version}: CUT_RESULT grid"
    for name in (patho, cut):
        for e in cbs[name]["entries"]:
            assert e["label_en"] == scoped[key(e["label_zh"])], (version, name, e)
            assert "variation" not in e["label_en"], "上皮變異 is epithelial dysplasia"
    fields = {(f["table"], f["name_en"]): f for f in d["fields"]}
    assert fields["H_BHP_OMS_CONFIRM", patho]["name_zh_en"] == cbs[patho]["field_en"]
    assert fields["H_BHP_OMS_CUT", cut]["name_zh_en"] == cbs[cut]["field_en"]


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
    screening_shared = {key("檢查醫療院所代碼"): "inpatient medical facility code"}
    assert cache_for_manual(screening_shared, "Health57")[key("檢查醫療院所代碼")] == "Screening healthcare facility code"
    assert cache_for_manual(screening_shared, "Health01") == screening_shared
    assert screening_shared[key("檢查醫療院所代碼")] == "inpatient medical facility code"

    for version, oral, conf, patho, cut in [
        ("legacy", "ORAL_RESULT", "CONF_RESULT", "PATHO", "CUT_RESULT"),
        ("post-20250624", "ORALRESULT", "CONFIRMRESULT", "PATHOLOGICAL", "CUTRESULT"),
    ]:
        d = read(f"extracted/Health57/{version}.json")
        versions[version] = d
        # Check exact three distinct source fields and manual-specific overrides.
        for name, zh, en, length in SCREENING[version]:
            rows = [f for f in d["fields"] if f.get("table") == "H_BHP_OMS_CHECK" and f.get("name_en") == name]
            assert len(rows) == 1, (version, name)
            f = rows[0]
            assert (f["name_zh"], f["name_zh_en"], f["type"], f["length"]) == (zh, en, "Char", length)
            assert scoped[key(zh)] == en
        # Tracked compact site payloads must match the full curated field/codebook objects.
        site = read(f"site/static/data/fields/Health57__{version}.json")
        assert site == {"fields": d["fields"], "codebooks": d["codebooks"]}, (version, "site parity")
        manifest = manifests["Health57", version]
        pdf = ROOT / "raw_pdfs" / manifest["local_filename"]
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == d["pdf_sha256"] == manifest["sha256"]
        cbs = d["codebooks"]
        cb = cbs[oral]
        entries = cb["entries"]
        assert [e["code"] for e in entries] == ORAL_CODES, f"{version}: missing/duplicate oral codes"
        assert [[e["code"], e["label_zh"]] for e in entries] == cb["grid"]["rows"]
        assert [e["code"] for e in cbs[conf]["entries"]] == CONF_CODES
        for name in [oral, conf, "RE_EXAMINATION_RESULT"]:
            for e in cbs[name]["entries"]:
                assert e["label_en"] == scoped[key(e["label_zh"])], (version, name, e)
        check_pathology(version, d, patho, cut, scoped)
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
            assert d["field_count_declared"] == len(d["fields"]) == 61
            assert d["field_count_parts"] == [10, 18, 18, 15]
            assert d["doc_last_updated"] == manifest["doc_last_updated"] == "2026-11-24"
            cut_table = next(t for t in d["tables"] if t["code_short"] == "H_BHP_OMS_CUT")
            assert cut_table["field_count_declared"] == cut_table["fields_parsed"] == 15
            check_table = next(t for t in d["tables"] if t["code_short"] == "H_BHP_OMS_CHECK")
            assert check_table["field_count_declared"] == check_table["fields_parsed"] == 18
            assert (check_table["file_size_raw"], cut_table["file_size_raw"]) == ("64 MB", "2 MB")
            confirm = next(f for f in d["fields"] if f["table"] == "H_BHP_OMS_CONFIRM" and f["name_en"] == "CONFIRMUNIT_HOS")
            assert (confirm["seq"], confirm["type"], confirm["length"]) == (15, "Char", 2)
            reexam = cbs["RE_EXAMINATION_RESULT"]
            assert reexam["field_en"] == RE_TITLE
            assert [e["code"] for e in reexam["entries"]] == RE_CODES
            fields = {f["name_en"]: f for f in d["fields"] if f["table"] == "H_BHP_OMS_CUT"}
            assert sorted(f["seq"] for f in fields.values()) == list(range(1, 16))
            for name, seq, length in [("RE_EXAMINATION_RESULT", 14, 2), ("HASCUT", 15, 1)]:
                f = fields[name]
                assert (f["seq"], f["type"], f["length"]) == (seq, "Char", length)
                assert f["description_en"] == scoped[key(f["description_zh"])]
                assert (f["available_notes"][0]["roc_year"], f["available_notes"][0]["ad_year"]) == (114, 2025)
            assert d["printed"]["code_tables"]["RE_EXAMINATION_RESULT"] == 11


    # Structural diff includes full field objects for additions/removals.
    diff = read("extracted/Health57/diff_legacy__post-20250624.json")
    for kind, version in [("removed", "legacy"), ("added", "post-20250624")]:
        source = {(f["table"], f["name_en"]): f for f in versions[version]["fields"]}
        for f in diff[kind]:
            assert f == source[f["table"], f["name_en"]], (kind, f["name_en"])


if __name__ == "__main__":
    validate()
    print("HEALTH57: PASS — archived PDF hashes, PD rows, codebooks (incl. pathology), translations, scoped cache and diff.")
