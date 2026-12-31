"""Cheap, local-only gap scan. Prints only what's wrong (or 'CLEAN').
Run periodically to spot regressions/omissions without any network or LLM cost.

Reports DISTINCT missing named code-tables (the actionable unit), not per-field
mentions — a field that says '詳見 X 譯碼說明' is only a gap when NO codebook
anywhere defines X (cross-references to a sibling field's codebook are ignored)."""
import sys, io, json, glob, os, re, unicodedata
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
U = chr(0xFFFD)
# a *named* table reference: 「name」… or  name+對照表/代碼表/分類表/一覽表
NAMED = re.compile(r'「([^」]{2,20})」\s*(?:譯碼說明|代碼|對照表)'
                   r'|([一-鿿]{2,14}?)(對照表|代碼表|分類表|一覽表)')

def norm(s):
    s = re.sub(r'^(詳見|詳|見|參考|請參考|參)', '', s or '')
    s = re.sub(r'(代碼|對照|一覽|分類|之|的|說明|譯碼|序號|別)', '', s)
    s = s.replace('鄉鎮市區', '鄉鎮').replace('縣市鄉鎮', '鄉鎮').replace('鄉鎮市', '鄉鎮')
    return s.replace('表', '').strip()

HAN = re.compile(r'[一-鿿]')
def zh(s): return bool(s) and bool(HAN.search(s))

# Source-verified bilingual provenance, not untranslated prose. Restrict the
# exception to the two 2017–2020 editions, the four reviewed questionnaire
# tables and exact source/translation pairs. No general Chinese-text whitelist.
_S17_STEM = '資料庫使用手冊Society17_國民營養健康調查_2017-2020_'
_S17_VERSIONS = {
    'legacy__wave_' + _S17_STEM: 'c4cb3cf04547a9900cda064ae2cbfcd3c0f04575e731efdbcf3dcb8c053719f9',
    'post-20250624__wave_' + _S17_STEM: '74c2612905e4d0b31afd95ccd3b2949a338ea20fffb1c694066e9f884a83ca3c',
}
_S17_BETEL = ('1: Areca nut, white lime, betel leaf (葉仔)\n'
              '2: Areca nut, red lime, betel flower (vine; 菁仔)\n'
              '3: Areca nut, hard betel vine\n4: Areca nut, no other ingredients\n'
              '88888: Do not know\n99999: Refused to answer')
_S17_BETEL_ZH = ('1:檳榔子、白灰、荖葉(葉仔)2:檳榔子、紅灰、荖花(藤)(菁仔)'
                 '3:檳榔子、硬荖藤4:檳榔子、無其他配料88888:不知道99999:拒答')
_S17_URINE = ('1: ( - )\n2: +/-\n3: Grade 1 (printed 1價)\n'
              '4: Grade 2 (printed 2價)\n5: Grade 3 (printed 3價)\n'
              '6: Grade 4 (printed 4價)\nNotes:\n(1) Differences by year: Used only in 2017 and 2018.')
_S17_URINE_ZH = '1:(-)2:+/-3:1價4:2價5:3價6:4價說明:(1)年度差異:僅用於2017、2018年'
_S17_TABLES = {
    'qnt_pe_ns_0712yr_new': ('DH0055', [314], [336]),
    'qnt_pe_ns_1318yr_new': ('DH0055', [631], [653]),
    'qnt_pe_ns_1964yr_new': ('DH0112', [955, 956], [975]),
    'qnt_pe_ns_abv65yr_new': ('DH0112', [1282], [1330]),
}

def reviewed_source_gloss(code, file_name, doc, field, dz, de):
    version = doc.get('version_id')
    if (code != 'Society17' or version not in _S17_VERSIONS
            or file_name != version + '.json'
            or doc.get('pdf_sha256') != _S17_VERSIONS[version]):
        return False
    match = _S17_TABLES.get(field.get('table'))
    if match is None:
        return False
    betel_field, betel_pages, urine_pages = match
    source = re.sub(r'\s+', '', unicodedata.normalize('NFKC', dz))
    field_code = field.get('name_en')
    pages = field.get('source_pdf_pages')
    if (field_code == betel_field and pages == betel_pages
            and field.get('name_zh') == '13. 請問您都吃哪一種口味的檳 榔？'):
        return source == _S17_BETEL_ZH and de == _S17_BETEL
    if (field_code in ('sugar_urine', 'protein_urine') and pages == urine_pages
            and field.get('name_zh') == {'sugar_urine': '尿糖', 'protein_urine': '尿蛋白'}[field_code]):
        return source == _S17_URINE_ZH and de == _S17_URINE
    return False

garbled = untr_name = untr_desc = half_en = untr_label = untr_cbt = untr_file = 0
sg, su, sh, sl = [], [], [], []
cb_names = set()          # every table a codebook already defines (by field_zh)
refs = {}                 # normalized table name -> example "code:field"
for f in glob.glob('extracted/*/*.json'):
    if os.path.basename(f).startswith('diff_'):
        continue
    code = os.path.basename(os.path.dirname(f))
    d = json.load(open(f, encoding='utf-8'))
    for nm, cb in (d.get('codebooks') or {}).items():
        if isinstance(cb, dict):
            cb_names.add(norm(cb.get('field_zh', '')))
            cb_names.add(norm(nm))
            if zh(cb.get('field_zh')) and not (cb.get('field_en') or '').strip():
                untr_cbt += 1
            for e in cb.get('entries', []):
                lz = (e.get('label_zh') or '').strip()
                if zh(lz) and U not in lz and not (e.get('label_en') or '').strip():
                    untr_label += 1
                    if len(sl) < 5: sl.append(f'{code}:{nm}:{lz[:14]}')
    for blk in [d] + list(d.get('tables') or []):     # each table of a multi-table manual too
        for kz, ke in [('data_description_zh', 'data_description_en'), ('notes_zh', 'notes_en'),
                       ('primary_keys_raw', 'primary_keys_en'), ('name_zh', 'name_zh_en')]:
            if zh(blk.get(kz)) and not (blk.get(ke) or '').strip():
                untr_file += 1
    for x in d.get('fields', []):
        nz = (x.get('name_zh') or '').strip()
        if not nz:
            continue
        if U in nz:
            garbled += 1
            if len(sg) < 5: sg.append(f'{code}:{x.get("name_en")}')
            continue
        if not (x.get('name_zh_en') or '').strip():
            untr_name += 1
            if len(su) < 5: su.append(f'{code}:{nz[:12]}')
        dz = (x.get('description_zh') or '').strip()
        de = (x.get('description_en') or '').strip()
        if len(dz) >= 8 and U not in dz and not de:
            untr_desc += 1
        if len(re.findall(r'[一-鿿]', de)) >= 2 and not reviewed_source_gloss(
                code, os.path.basename(f), d, x, dz, de):  # unreviewed Han text
            half_en += 1
            if len(sh) < 6: sh.append(f'{code}:{x.get("name_en")}')
        for m in NAMED.finditer(dz):
            nm = norm(m.group(1) or m.group(2))
            if len(nm) >= 2:
                refs.setdefault(nm, f'{code}:{x.get("name_en")}')

# known references that are NOT embeddable local tables (external standards, huge
# per-record free-text, or survey docs not shipped in the source package):
WHITELIST = {
    '適應症',            # Health59 — external per-drug-licence indications (free text)
    '血液腫瘤細詳血液腫瘤',  # Health14 HIST — WHO ICD-O-3 morphology standard (Topography IS built)
    '小時飲食食物',       # Society17 — food-classification doc, not in source ZIP
    '集區',              # Society17 — survey-internal sampling-block codes, not in source ZIP
}
# a referenced table is missing only if no codebook name contains/equals it
missing = {nm: ex for nm, ex in refs.items()
           if nm not in WHITELIST
           and not any(nm in c or c in nm for c in cb_names if c)}

gaps = []
if garbled: gaps.append(f'garbled names: {garbled} {sg}')
if untr_name: gaps.append(f'untranslated names: {untr_name} {su}')
if untr_desc: gaps.append(f'untranslated descriptions: {untr_desc}')
if half_en: gaps.append(f'English descriptions still containing Chinese: {half_en} {sh}')
if untr_label: gaps.append(f'codebook labels missing English: {untr_label} {sl}')
if untr_cbt: gaps.append(f'codebook table titles missing English: {untr_cbt}')
if untr_file: gaps.append(f'file-level blocks missing English: {untr_file}')
if missing:
    gaps.append(f'named code-tables referenced but NOT built: {len(missing)}')
    for nm, ex in sorted(missing.items()):
        gaps.append(f'    · {nm}  (e.g. {ex})')

if gaps:
    print('GAPS FOUND:')
    for g in gaps: print('  -' if not g.startswith('    ') else '', g)
else:
    print('CLEAN — no garbled/untranslated/missing-table gaps.')
