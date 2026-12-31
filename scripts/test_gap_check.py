"""Regression test for the reviewed Society17 glosses.

Run from any directory: python scripts/test_gap_check.py
Reads only the two versioned public dictionary fixtures; tests the scanner
in a temporary directory, never writing to the repository or the real data.
"""
import copy
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
STEM = '資料庫使用手冊Society17_國民營養健康調查_2017-2020_'
VERSIONS = ('legacy', 'post-20250624')
TABLES = ('qnt_pe_ns_0712yr_new', 'qnt_pe_ns_1318yr_new',
          'qnt_pe_ns_1964yr_new', 'qnt_pe_ns_abv65yr_new')
HAN = re.compile('[一-鿿]')


def scan(doc, filename, count, code='Society17'):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        dest = root / 'extracted' / code / filename
        dest.parent.mkdir(parents=True)
        dest.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / 'gap_check.py')], cwd=root,
            check=True, capture_output=True, encoding='utf-8').stdout
        match = re.search(r'English descriptions still containing Chinese: (\d+)', result)
        observed = int(match.group(1)) if match else 0
        if observed != count:
            raise AssertionError((filename, count, observed, result))


def main():
    docs = []
    for v in VERSIONS:
        filename = v + '__wave_' + STEM + '.json'
        doc = json.loads((ROOT / 'extracted' / 'Society17' / filename).read_text(encoding='utf-8'))
        rows = [r for r in doc['fields']
                if len(HAN.findall(r.get('description_en') or '')) >= 2]
        keys = {(r['table'], r['name_en']) for r in rows}
        expected = {(table, field) for i, table in enumerate(TABLES)
                    for field in ('DH0055' if i < 2 else 'DH0112',
                                  'sugar_urine', 'protein_urine')}
        assert len(rows) == 12 and keys == expected
        docs.append((filename, {k: doc[k] for k in ('version_id', 'pdf_sha256')}, rows))

    cases = 0
    for i, (filename, metadata, rows) in enumerate(docs):
        scan(dict(metadata, fields=rows), filename, 0)
        cases += len(rows)
        # Wrong code, filename, wave identity, source SHA, missing document keys.
        other_name, other_meta, _ = docs[1-i]
        for path, code, meta in [
            (filename, 'Health57', metadata),
            ('other.json', 'Society17', metadata),
            (other_name, 'Society17', metadata),
            (filename, 'Society17', dict(metadata, pdf_sha256=other_meta['pdf_sha256'])),
            (filename, 'Society17', dict(metadata, version_id='unreviewed')),
            (filename, 'Society17', {'version_id': metadata['version_id']}),
            (filename, 'Society17', {'pdf_sha256': metadata['pdf_sha256']}),
        ]:
            scan(dict(meta, fields=rows), path, len(rows), code)
            cases += len(rows)

        mutations = []
        for row in rows:
            pos = TABLES.index(row['table'])
            for key, val in [
                ('table', TABLES[pos ^ 1]), ('name_en', 'unexpected'),
                ('name_zh', '其他欄位'), ('source_pdf_pages', [1]),
                ('description_zh', row['description_zh'] + '新增文字'),
                ('description_en', row['description_en'] + '未譯'),
                ('description_en', row['description_en'].replace('betel leaf', 'leaf') if 'betel leaf' in row['description_en'] else row['description_en'].replace('2018', '2019')),
                ('description_en', row['description_en'].replace('white lime', 'red lime') if 'white lime' in row['description_en'] else row['description_en'].replace('Grade 1', 'Grade 2')),
            ]:
                assert row[key] != val
                mutations.append(dict(row, **{key: val}))
            for key in ('table', 'source_pdf_pages', 'name_en'):
                changed = copy.copy(row)
                del changed[key]
                mutations.append(changed)
        scan(dict(metadata, fields=mutations), filename, len(mutations))
        scan(dict(metadata, fields=[dict(rows[0], description_en='One 字')]), filename, 0)
        scan(dict(metadata, fields=[dict(rows[0], description_en='Two 字字')]), filename, 1)
        # Only source formatting is normalized; an identical normalized
        # source on a wrong table still fails, and target formatting is exact.
        formatted = dict(rows[0], description_zh='　' + rows[0]['description_zh'].replace('：', ' : ') + ' ')
        scan(dict(metadata, fields=[formatted]), filename, 0)
        scan(dict(metadata, fields=[dict(formatted, table=TABLES[1])]), filename, 1)
        scan(dict(metadata, fields=[dict(rows[0], description_en=rows[0]['description_en'].replace('1: ', '1:  '))]), filename, 1)
        cases += len(mutations) + 5
    print(f'PASS: {cases} field-level scanner cases, including all 24 reviewed rows.')


if __name__ == '__main__':
    main()
