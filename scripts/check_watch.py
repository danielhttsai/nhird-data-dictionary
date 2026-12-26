"""Offline regression checks for version-level coverage and strict monitoring."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fetch_pdfs import PdfVersion
import watch


def manifest(*entries):
    return {'count': len(entries), 'versions': list(entries)}


def row(code, version='legacy', url=None):
    return PdfVersion(code, code.rstrip('0123456789-'), code, version, version,
                      url or f'https://www.mohw.gov.tw/dl-{code}-{version}.html')


def entry(code, version='legacy', kind='pdf', **extra):
    source = row(code, version)
    result = dict(code=code, version_id=version, file_type=kind,
                  detail_url=source.detail_url, local_filename=f'{code}_{version}.{kind}',
                  sha256='1'*64)
    result.update(extra)
    return result


def paths_for(*entries):
    paths = set()
    for e in entries:
        if '/' not in e['local_filename']:
            paths.add('raw_pdfs/' + e['local_filename'])
        if e['file_type'] != 'zip':
            paths.add(watch.extracted_path(e))
    return paths


class CoverageTests(unittest.TestCase):
    def test_exact_version_and_subcode(self):
        a = entry('Society12')
        b = entry('Society12-1')
        c = entry('Society12-1', 'post-20250624')
        rows = [row('Society12'), row('Society12-1'), row('Society12-1','post-20250624')]
        paths = paths_for(a,b,c)
        self.assertEqual(watch.coverage_findings(rows,manifest(a,b,c),paths.__contains__),[])
        self.assertEqual(watch.coverage_findings(rows,manifest(a,b),paths.__contains__),
                         ['Society12-1/post-20250624: missing manifest version'])
        self.assertEqual(watch.coverage_findings(rows,manifest(a,c),paths.__contains__),
                         ['Society12-1/legacy: missing manifest version'])

    def test_raw_url_and_json_are_independent(self):
        a = entry('Health01')
        paths = paths_for(a)
        rows = [row('Health01',url='https://www.mohw.gov.tw/dl-other.html')]
        self.assertEqual(watch.coverage_findings(rows,manifest(a),paths.__contains__),
                         ['Health01/legacy: official listing URL differs from manifest'])
        self.assertEqual(watch.coverage_findings([row('Health01')],manifest(a),lambda p: False),
                         ['Health01/legacy: missing catalogued raw manual',
                          'Health01/legacy: missing curated JSON'])

    def test_zip_registered_pdf_and_excel_no_parent_json_or_child_raw(self):
        p = entry('Society17','post-20250624','zip')
        child = entry('Society17','post-20250624__wave_2017','pdf',
                      parent_zip_version='post-20250624',
                      local_filename='raw_pdfs_zip/Society17_post-20250624/2017.pdf')
        xls = entry('Society17','post-20250624__xls_2017','xls',
                    local_filename='raw_pdfs_zip/Society17_post-20250624/2017.xlsx')
        wrong = entry('Society17','legacy__wave_2017','pdf',parent_zip_version='legacy',
                      local_filename='raw_pdfs_zip/Society17_legacy/2017.pdf')
        rows = [row('Society17','post-20250624')]
        paths = paths_for(p,child,xls)
        self.assertEqual(watch.coverage_findings(rows,manifest(p,child,xls,wrong),paths.__contains__),[])
        self.assertEqual(watch.coverage_findings(rows,manifest(p,wrong),paths.__contains__),
                         ['Society17/post-20250624: ZIP has no registered children'])
        paths.remove(watch.extracted_path(child))
        paths.remove(watch.extracted_path(xls))
        self.assertEqual(watch.coverage_findings(rows,manifest(p,child,xls),paths.__contains__),
                         ['Society17/post-20250624: missing curated child JSON post-20250624__wave_2017',
                          'Society17/post-20250624: missing curated child JSON post-20250624__xls_2017'])

    def test_invalid_manifest_or_listing(self):
        a = entry('Health01')
        b = entry('Health01','a!b')
        c = entry('Health01','a?b')
        for m, rows in [(manifest(a,a),[row('Health01')]),
                        (manifest(a,b,c),[row('Health01')]),
                        ({'count':0,'versions':[a]},[row('Health01')]),
                        (manifest(a),[]),
                        (manifest(a),[row('Health01'),row('Health01')])]:
            with self.subTest(m=m,rows=rows):
                with self.assertRaises(ValueError):
                    watch.coverage_findings(rows,m,lambda p: True)

    def test_baseline_migration_delta_and_repeat_absolute_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline = root / '.listing_baseline.json'
            baseline.write_text(json.dumps(['Society12']),encoding='utf-8')
            a = entry('Society12')
            (root/'manifest.json').write_text(json.dumps(manifest(a)),encoding='utf-8')
            for path in paths_for(a):
                f=root/path
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_text('fixture',encoding='utf-8')
            rows = [row('Society12')]
            with patch.object(watch,'live_versions',return_value=rows):
                self.assertFalse(watch.listing_check(root,baseline))
                self.assertEqual(json.loads(baseline.read_text()),{'schema':2,'versions':[['Society12','legacy']]})
                with patch.object(watch,'write_baseline') as write:
                    self.assertFalse(watch.listing_check(root,baseline))
                    write.assert_not_called()
            # Valid official snapshot contains a real local gap; baseline records
            # source delta once and absolute gap is still signalled every time.
            rows += [row('Society12','post-20250624')]
            with patch.object(watch,'live_versions',return_value=rows):
                self.assertTrue(watch.listing_check(root,baseline))
                self.assertTrue(watch.listing_check(root,baseline))
            self.assertEqual(watch.read_baseline(baseline)[0],{('Society12','legacy'),('Society12','post-20250624')})
            with patch.object(watch,'live_versions',return_value=[row('Society12')]):
                self.assertTrue(watch.listing_check(root,baseline))  # removed version
                self.assertFalse(watch.listing_check(root,baseline))

    def test_failed_verification_never_overwrites_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            path=root/'.listing_baseline.json'
            original=json.dumps({'schema':2,'versions':[['Health01','legacy']]}).encode()
            path.write_bytes(original)
            (root/'manifest.json').write_text(json.dumps(manifest(entry('Health01'))))
            for error in (RuntimeError('partial source'),httpx.HTTPStatusError(
                '503',request=httpx.Request('GET','https://example.com'),response=httpx.Response(503))):
                with patch.object(watch,'live_versions',side_effect=error):
                    self.assertTrue(watch.listing_check(root,path))
                    self.assertEqual(path.read_bytes(),original)
            with patch.object(watch,'live_versions',return_value=[]):
                self.assertTrue(watch.listing_check(root,path))
                self.assertEqual(path.read_bytes(),original)
            (root/'manifest.json').write_text('bad JSON')
            with patch.object(watch,'live_versions',return_value=[row('Health01')]):
                self.assertTrue(watch.listing_check(root,path))
                self.assertEqual(path.read_bytes(),original)
            (root/'manifest.json').write_text(json.dumps(manifest(entry('Health01'))))
            path.write_text('bad baseline')
            with patch.object(watch,'live_versions',return_value=[row('Health01')]):
                self.assertTrue(watch.listing_check(root,path))
                self.assertEqual(path.read_text(),'bad baseline')

    def test_cli_strict_exit_and_all_checks_run(self):
        with patch.object(watch,'local_check',side_effect=[False,False,False]) as local, \
             patch.object(watch,'listing_check',return_value=True) as listing, \
             patch.object(watch,'site_check',return_value=False) as site:
            self.assertEqual(watch.main(strict=True),1)
            self.assertEqual(local.call_count,3)
            listing.assert_called_once()
            site.assert_called_once()
        with patch.object(watch,'local_check',return_value=False), \
             patch.object(watch,'listing_check',return_value=False), \
             patch.object(watch,'site_check',return_value=False):
            self.assertEqual(watch.main(strict=True),0)
        with patch.object(watch,'local_check',return_value=True), \
             patch.object(watch,'listing_check',return_value=True), \
             patch.object(watch,'site_check',return_value=True):
            self.assertEqual(watch.main(strict=False),0)

    def test_site_and_local_unknown(self):
        with patch.object(watch.httpx,'get',side_effect=httpx.ConnectError('offline')):
            self.assertTrue(watch.site_check())
        with patch.object(watch.httpx,'get',return_value=SimpleNamespace(status_code=503)):
            self.assertTrue(watch.site_check())
        with patch.object(watch.httpx,'get',return_value=SimpleNamespace(status_code=200)):
            self.assertFalse(watch.site_check())
        with patch.object(watch.subprocess,'run',side_effect=OSError('failed')):
            self.assertTrue(watch.local_check('gap_check.py',clean_prefix=True))


if __name__ == '__main__':
    unittest.main()
