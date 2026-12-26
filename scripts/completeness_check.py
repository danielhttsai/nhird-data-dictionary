"""Has everything the manuals print been brought in? A local, offline check of
every curated JSON against what its PDF declares and prints.

For each manual (each table of a multi-table manual):
  fields    the number of fields equals the 欄位數 its header declares, and is
            not below the numbered rows its field table prints ("printed",
            recorded by extract_pdf.py and refreshed by every merge);
  code refs every field whose note points to a code table (詳見…(CODE)…譯碼)
            has that code table;
  headings  every code table headed in 三、欄位譯碼 is present;
  rows      no code table has fewer codes than the ruled table the PDF prints
            (a code table kept as printed, cell by cell, under "grid" is whole).

A difference that is legitimate (the header counts something else, the code
table is published elsewhere) is listed with its reason in qa_exceptions.json
and is not reported. Anything else is a finding; with --strict the script exits
1 (watch.py runs it that way in the weekly refresh, so the run fails loudly).

The survey-wave manuals (__wave_) are checked the same way; the TWCR registry
manuals by check_twcr. Survey Excel codebooks (__xls_) and OCR-recovered files
are not read from a PDF and are not checked here.
"""
from __future__ import annotations
import argparse
import io
import json
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
EXC = ROOT / "qa_exceptions.json"
REF = re.compile(r"[（(]\s*([A-Z][A-Z0-9_]+(?:\s*~\s*[A-Z0-9_]+)?)\s*[）)][^。\n]{0,12}?譯碼")


def expand(code: str) -> list[str]:
    code = re.sub(r"\s+", "", code)
    parts = [p for p in re.split(r"[＆&、,，]", code) if p]
    if len(parts) > 1:
        return [c for p in parts for c in expand(p)]
    m = re.match(r"([A-Z_]+?)(\d+)~(?:([A-Z_]+?))?(\d+)$", code)
    if m and (m.group(3) is None or m.group(3) == m.group(1)):
        return [f"{m.group(1)}{n}" for n in range(int(m.group(2)), int(m.group(4)) + 1)]
    return [code]


def check(d: dict) -> list[tuple[str, str]]:
    """[(check id, message)] for one curated JSON."""
    out = []
    fields = d.get("fields") or []
    cbs = d.get("codebooks") or {}
    tables = d.get("tables") or []
    if tables:
        for t in tables:
            n = len({f["seq"] for f in fields if f.get("table") == t["code_short"]})
            if t.get("field_count_declared") is not None and n != t["field_count_declared"]:
                out.append((f"fields:{t['code_short']}",
                            f"{t['code_short']}: header declares {t['field_count_declared']} fields, shown {n}"))
    # a numbered row can hold several columns (Health09: 14 = MH_1 … MH_OTHER): count rows
    rows = len({(f.get("table"), f.get("seq")) for f in fields})
    if not tables and d.get("field_count_declared") is not None and rows != d["field_count_declared"]:
        out.append(("fields", f"header declares {d['field_count_declared']} fields, shown {rows}"))
    # Health102 has two source-reviewed editions with different schemas. Fail
    # closed if a refresh silently drops the second table, source metadata or
    # curated English, or changes the reviewed source identity.
    if d.get("code") == "Health102" and d.get("version_id") in ("legacy", "post-20250624"):
        legacy = d["version_id"] == "legacy"
        sha = ("1cf7340aeb98646b3238fd018d59a162486f3d9cd4183209d5e038ab1b8bc1ec"
               if legacy else "15ab40ff300d0f88a9918deea02c4548fd38e6a051a3dba15557391652f0db90")
        brand, date = ("Brand", "InoculationDate") if legacy else ("BRAND", "INOCULATIONDATE")
        id_width = 12 if legacy else 20
        part1 = [("ID" if legacy else "IDNO", id_width),
                 ("ID_ROC" if legacy else "IDNO_ROC", 1), ("BIRTH_YM", 10),
                 ("Sex" if legacy else "GENDER", 1)]
        for n in range(1, 11):
            part1.extend([(brand + str(n), 11 if n in (3, 10) else 14), (date + str(n), 10)])
        part2 = [("ID", id_width), ("BIRTH_YM", 10), ("Covid_DiagnosedDate", 10),
                 ("Covid_DeathStatus", 1), ("Covid_ModerateorSevere_Status", 1)]
        part2.insert(1 if legacy else 5, ("ID_ROC", 1))
        expected = [(t, i, k, "Char", n) for t, ps in (("part1", part1), ("part2", part2))
                    for i, (k, n) in enumerate(ps, 1)]
        actual = [(x.get("table"), x.get("seq"), x.get("name_en"), x.get("type"), x.get("length"))
                  for x in fields]
        codes = ["AZ", "Moderna", "BioNTech", "Medigen", "Janssen", "Sinopharm", "Sinovac",
                 "Bharat", "Novavax", "SputnikV", "bModerna_BA1", "bModerna_BA4/5",
                 "Novavax_XBB", "Moderna_XBB"]
        books_ok = (set(cbs) == {brand + str(n) for n in range(1, 11)}
                    and all([e.get("code") for e in cb.get("entries", [])] == codes
                            and all(e.get("label_zh") and e.get("label_en") for e in cb["entries"])
                            for cb in cbs.values()))
        if (d.get("pdf_sha256") != sha or d.get("page_count") != 6
                or actual != expected or d.get("field_count_declared") != 30
                or (d.get("printed") or {}).get("field_rows") != 30 or not books_ok
                or any(not x.get("name_zh_en") or not x.get("description_en") for x in fields)
                or [t.get("source_table_code") for t in tables] != ["H_CDC_COVID19_1", "H_CDC_COVID19_2"]
                or [t.get("field_count_declared") for t in tables] != [24, 6]
                or not d.get("primary_keys_raw") or not d.get("primary_keys_en")
                or not d.get("file_size_raw") or "31 December 2023" not in d.get("data_description_en", "")
                or "31 December 2022" not in d.get("data_description_en", "")
                or "20 March 2023" not in d.get("data_description_en", "")):
            out.append(("health102_source", "Reviewed Health102 source, exact field schema, bilingual metadata or shared Ecode coverage changed; re-review the manual."))
    printed = d.get("printed") or {}
    # Society17 2017–2020 has one physical field for each file+column code,
    # but the manuals print 83 additional year-specific definitions. Count
    # these only for the two reviewed source hashes and only when their
    # complete source variants remain explicitly present. The ten printed
    # file counts sum to 17,197; a full source-row audit found 17,280
    # numbered occurrences, with precisely 83 repeated year-specific codes.
    printed_rows = rows
    society17_2017 = (
        d.get("code") == "Society17"
        and d.get("version_id") in (
            "legacy__wave_資料庫使用手冊Society17_國民營養健康調查_2017-2020_",
            "post-20250624__wave_資料庫使用手冊Society17_國民營養健康調查_2017-2020_",
        )
    )
    if society17_2017:
        pair = {
            "legacy__wave_資料庫使用手冊Society17_國民營養健康調查_2017-2020_":
                "c4cb3cf04547a9900cda064ae2cbfcd3c0f04575e731efdbcf3dcb8c053719f9",
            "post-20250624__wave_資料庫使用手冊Society17_國民營養健康調查_2017-2020_":
                "74c2612905e4d0b31afd95ccd3b2949a338ea20fffb1c694066e9f884a83ca3c",
        }
        valid = (
            d.get("pdf_sha256") == pair[d["version_id"]]
            and d.get("field_count_declared") == rows == len(fields) == 17197
            and len({(f.get("table"), f.get("name_en")) for f in fields}) == 17197
            and printed.get("field_rows") == 17280
        )
        extra = 0
        for f in fields:
            if "source_variants" not in f:
                continue
            vs = f["source_variants"]
            if not isinstance(vs, list) or len(vs) != 2:
                valid = False
                continue
            if len({json.dumps(v, ensure_ascii=False, sort_keys=True) for v in vs}) != len(vs):
                valid = False
            for v in vs:
                if not isinstance(v, dict):
                    valid = False
                    continue
                desc = v.get("description_zh", "")
                label = v.get("name_zh", "")
                pages = v.get("pdf_pages")
                if not (
                    re.sub(r"\s+", "", str(v.get("name_en_printed", ""))) == f.get("name_en")
                    and v.get("seq") == f.get("source_seq")
                    and v.get("section") == f.get("source_section")
                    and {"文字": "Char", "數字": "Num"}.get(v.get("type_zh")) == f.get("type")
                    and v.get("length") == f.get("length")
                    and isinstance(label, str) and label and label in f.get("description_zh", "")
                    and isinstance(desc, str) and re.search(r"201[789]|2020", desc)
                    and desc in f.get("description_zh", "")
                    and isinstance(pages, list) and pages
                    and all(isinstance(p, int) and 7 <= p <= 1378 for p in pages)
                ):
                    valid = False
            # Check the actual displayed variant structure, not just substring
            # membership. The source page set must agree with both raw variants.
            if all(isinstance(v, dict) and isinstance(v.get("pdf_pages"), list)
                   and v["pdf_pages"] and all(isinstance(p, int) and 7 <= p <= 1378
                   for p in v["pdf_pages"]) and isinstance(v.get("name_zh"), str)
                   and isinstance(v.get("description_zh"), str)
                   and isinstance(v.get("seq"), int) for v in vs):
                rendered = "\n\n".join(
                    f"〔PDF p.{', '.join(str(p) for p in sorted(set(v['pdf_pages'])))} 原序號 {v['seq']}〕{v['name_zh']}\n{v['description_zh']}".rstrip()
                    for v in vs
                )
                if f.get("description_zh") != rendered or f.get("source_pdf_pages") != sorted({p for v in vs for p in v["pdf_pages"]}):
                    valid = False
            else:
                valid = False
            extra += len(vs) - 1
        if valid and extra == 83:
            printed_rows += extra
        else:
            out.append(("society17_variants", "Reviewed Society17 2017–2020 source/field/variant coverage is incomplete or changed; re-review the manual."))
    if printed.get("field_rows") and printed_rows < printed["field_rows"]:
        out.append(("printed_fields", f"the field table prints {printed['field_rows']} rows, shown {printed_rows}"))

    def has_cb(key: str, table: str | None) -> bool:
        k = f"{table}.{key}" if table else key
        if k in cbs or key in cbs:
            return True
        # a range heading (ICD9CM_1~ICD9CM_3) stored under its own name
        return any(key in expand(name.split(".")[-1]) for name in cbs)

    for f in fields:
        for m in REF.finditer(f.get("description_zh") or ""):
            for c in expand(m.group(1)):
                if not has_cb(c, f.get("table")):
                    who = f"{f['table']}.{f.get('name_en')}" if f.get("table") else f.get("name_en")
                    out.append((f"ref:{c}", f"{who} points to code table {c}, which is not extracted"))
    for h in printed.get("code_table_headings") or []:
        table, _, key = h.rpartition(".")
        if not has_cb(key, table or None):
            out.append((f"heading:{h}", f"code table {h} is headed in the PDF but not extracted"))
    for k, n in (printed.get("code_tables") or {}).items():
        if (cbs.get(k) or {}).get("grid"):
            continue                          # kept cell by cell as printed
        have = len((cbs.get(k) or {}).get("entries") or [])
        if have and have < n:
            out.append((f"rows:{k}", f"code table {k}: the PDF's ruled table has {n} rows, shown {have}"))
    # one finding per (check, message)
    return list(dict.fromkeys(out))


def check_twcr(d: dict, stem: str) -> list[tuple[str, str]]:
    """A TWCR registry manual: as many data items as its edition lists (LF129 = 129),
    a coding guide for each item the manual guides, and every code table those
    guides print (one built from ICD-O or the SSF manual counts)."""
    out = []
    m = re.search(r"_(?:LF|SF)(\d+)_", stem)
    if m and len(d.get("fields") or []) != int(m.group(1)):
        out.append(("fields", f"the manual lists {m.group(1)} items, shown {len(d.get('fields') or [])}"))
    pr = d.get("printed") or {}
    if not pr.get("guides"):
        out.append(("guides", "coding guides not extracted"))
        return out
    cbs = d.get("codebooks") or {}
    by_seq = {str(f.get("seq")): f for f in d.get("fields") or []}
    for seq, n in (pr.get("guide_code_tables") or {}).items():
        f = by_seq.get(seq)
        if f is None:
            out.append((f"guide:{seq}", f"coding guide #{seq} has no data item"))
            continue
        cb = cbs.get(f.get("name_en") or seq) or {}
        if len(cb.get("entries") or []) < n and not cb.get("source", "").startswith(("WHO", "TWCR SSF")):
            out.append((f"guide:{seq}", f"#{seq} {f.get('name_en')}: the guide prints {n} codes, shown {len(cb.get('entries') or [])}"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true", help="exit 1 on any finding")
    ap.add_argument("--all", action="store_true", help="also list excepted differences")
    ap.add_argument("--json", default="", help="write the full result here")
    args = ap.parse_args()
    exc = json.loads(EXC.read_text(encoding="utf-8")) if EXC.exists() else {}
    exc.pop("about", None)
    rows, findings, excepted, files = [], 0, 0, 0
    for p in sorted((ROOT / "extracted").glob("*/*.json")):
        if p.name.startswith("diff_") or "__xls_" in p.stem:
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("_ocr_recovered") or not d.get("fields") and not d.get("field_count_declared"):
            continue
        files += 1
        key = f"{p.parent.name}/{p.stem}"
        ex = exc.get(key, {})
        for cid, msg in (check_twcr(d, p.stem) if p.stem.startswith("twcr_") else check(d)):
            why = ex.get(cid)
            rows.append({"file": key, "check": cid, "message": msg, "excepted": why or ""})
            if why:
                excepted += 1
                if args.all:
                    print(f"  ok   {key}: {msg} — {why}")
            else:
                findings += 1
                print(f"  FIND {key}: {msg}")
    stale = [f"{k}:{c}" for k, v in exc.items() for c in v
             if not any(r["file"] == k and r["check"] == c for r in rows)]
    for s in stale:
        print(f"  STALE exception (no longer needed): {s}")
    print(f"COMPLETENESS: {files} manuals checked, {findings} findings, {excepted} legitimate "
          f"differences on record, {len(stale)} stale exceptions")
    if args.json:
        Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.exit(1 if args.strict and (findings or stale) else 0)


if __name__ == "__main__":
    main()
