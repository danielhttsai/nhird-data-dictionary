"""Offline regression tests for the weekly listing preflight (no PDF downloads)."""
from __future__ import annotations

import json
from contextlib import nullcontext
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import fetch_pdfs as f


def manual(title: str, ident: int, updated: str = "115-11-24") -> str:
    return (
        f'<tr><td class="title"><a href="https://www.mohw.gov.tw/dl-{ident}.html">{title}</a></td>'
        '<td><time>115-05-26</time></td>'
        f'<td><time>{updated}</time></td></tr>'
    )


def page(category: str, n: int, total: int, last: int, rows: list[str]) -> str:
    pager = (
        f'<section class="page"><span class="hidden-xs">共<em>{total}</em>筆資料，第'
        f'<em>{n}/{last}</em>頁，</span><ul><li class="here"><a '
        f'href="lp-2503-113-xCat-DOS_{category}-{n}-20.html">{n}</a></li></ul></section>'
    )
    return pager + '<section class="listTb"><table><tbody>' + "".join(rows) +         '</tbody></table></section>' + pager


def pages() -> dict[str, str]:
    return {
        f.LIST_URLS[0].format(n=1): page("dc002", 1, 21, 2,
                                         [manual(f"Health{i:02d}_舊版", i) for i in range(1, 21)]),
        f.LIST_URLS[0].format(n=2): page("dc002", 2, 21, 2, [manual("Health21_舊版", 21)]),
        f.LIST_URLS[1].format(n=1): page("dc013", 1, 2, 1, [
            manual("Health01_新版(20250624起適用)", 1001),
            manual("Health02_新版(20250624起適用)", 1002),
        ]),
    }


def crawl(fixture: dict[str, str]) -> list[f.PdfVersion]:
    def get(_, url):
        return SimpleNamespace(text=fixture[url])
    with patch.object(f, "get", side_effect=get), patch.object(f.time, "sleep"):
        return f.crawl_listing(None)


class ListingTest(unittest.TestCase):
    def test_complete_categories(self):
        rows = crawl(pages())
        self.assertEqual(len(rows), 23)
        self.assertEqual(len(f.dedupe_versions(rows)), 23)
        self.assertIn(("Health01", "legacy"), {(r.code, r.version_id) for r in rows})
        self.assertIn(("Health01", "post-20250624"), {(r.code, r.version_id) for r in rows})

    def test_exact_page_size_and_max_page_boundary(self):
        for total in (20, 40):
            count = total // 20
            fixture = pages()
            del fixture[f.LIST_URLS[0].format(n=2)]
            for n in range(1, count + 1):
                fixture[f.LIST_URLS[0].format(n=n)] = page("dc002", n, total, count,
                   [manual(f"Health{i:02d}_舊版", i) for i in range(20*(n-1)+1, 20*n+1)])
            self.assertEqual(len(crawl(fixture)), total + 2)
        n = f.MAX_LIST_PAGES
        rows = [manual(f"Health{i}_舊版", i) for i in range(781,801)]
        total, last, parsed, titles = f.checked_listing_page(
            page("dc002", n, 800, n, rows), f.LIST_URLS[0].format(n=n), n,
            frozenset())
        self.assertEqual((total,last,len(parsed),len(titles)),(800,40,20,20))

    def test_existing_dedupe_latest_across_categories(self):
        fixture = pages()
        fixture[f.LIST_URLS[1].format(n=1)] = page("dc013", 1, 2, 1, [
            manual("Health01_舊版", 1001, "115-12-01"),
            manual("Health02_新版(20250624起適用)", 1002),
        ])
        rows = crawl(fixture)
        deduped = {(r.code, r.version_id): r for r in f.dedupe_versions(rows)}
        self.assertEqual(len(deduped), 22)
        self.assertEqual(deduped[("Health01", "legacy")].detail_url,
                         "https://www.mohw.gov.tw/dl-1001.html")

    def test_known_exclusions_and_unrecognised_title(self):
        fixture = pages()
        skips = sorted(f.KNOWN_DC002_SKIPS)
        fixture[f.LIST_URLS[0].format(n=1)] = page("dc002", 1, 1+len(skips), 1,
            [manual("Health01_舊版", 1)] + [manual(t, 900+i) for i, t in enumerate(skips)])
        self.assertEqual(len(crawl(fixture)), 3)
        fixture[f.LIST_URLS[0].format(n=1)] = page("dc002", 1, 2, 1,
            [manual("Health01_舊版", 1), manual("Unexpected database", 2)])
        with self.assertRaises(RuntimeError):
            crawl(fixture)

    def test_health102_exact_alias(self):
        title = "Health-102_COVID-19疫苗接種與COVID-19確診、中重症及死亡資料檔(2021-2022)"
        self.assertEqual(f.normalize_code(title), ("Health102","Health"))
        self.assertEqual(f.detect_version(title)[0], "legacy")
        self.assertNotIn(title, f.KNOWN_DC002_SKIPS)
        self.assertEqual(len(f.KNOWN_DC002_SKIPS), 2)
        for other in (*f.KNOWN_DC002_SKIPS, title.replace("2021-2022","2021-2023"), "Health-103_其他"):
            self.assertEqual(f.normalize_code(other), (None,None))
        old = f.LIST_URLS[0].format(n=1)
        new = f.LIST_URLS[1].format(n=1)
        fixture = {old: page("dc002",1,3,1,[manual(title,95601)] + [manual(t,900+i) for i,t in enumerate(sorted(f.KNOWN_DC002_SKIPS))]),
                   new: page("dc013",1,1,1,[manual("Health102_COVID-19疫苗接種與COVID-19確診、中重症及死亡資料檔(20250624起適用)",100539)])}
        rows=crawl(fixture)
        self.assertEqual([(r.code,r.version_id) for r in rows],[("Health102","legacy"),("Health102","post-20250624")])
        fixture[old]=page("dc002",1,1,1,[manual(title.replace("2021-2022","2021-2023"),95601)])
        with self.assertRaises(RuntimeError):
            crawl(fixture)

    def test_sebas_exact_alias(self):
        title = "Society-12-1_台灣地區老人健康之社會因素與生物指標研究調查檔"
        self.assertEqual(f.normalize_code(title), ("Society12-1", "Society"))
        self.assertNotIn(title, f.KNOWN_DC002_SKIPS)
        self.assertEqual(f.detect_version(title)[0], "legacy")
        self.assertEqual(f.normalize_code("Society-12-1_其他"), (None,None))
        self.assertEqual(f.normalize_code("Society12_其他"), ("Society12","Society"))

    def test_fail_closed(self):
        u1 = f.LIST_URLS[0].format(n=1)
        u2 = f.LIST_URLS[0].format(n=2)
        v1 = f.LIST_URLS[1].format(n=1)
        good = pages()
        alterations = {
            "empty category": (v1, ""),
            "HTTP 200 error": (v1, "<html>Service unavailable</html>"),
            "wrong category": (v1, page("dc002", 1, 2, 1, [manual("Health01_舊版",1), manual("Health02_舊版",2)])),
            "early repeated page": (u2, good[u1]),
            "repeated title with correct pager": (u2, page("dc002", 2, 21, 2,[manual("Health01_舊版",999)])),
            "repeated URL with distinct title": (u2,page("dc002",2,21,2,[manual("Health21_舊版",1)])),
            "truncated table": (v1,page("dc013",1,2,1,[manual("Health01_新版(20250624起適用)",1001)])),
            "changed total": (u2,page("dc002",2,22,2,[manual("Health21_舊版",21),manual("Health22_舊版",22)])),
            "pager disagreement": (v1,good[v1].replace("共<em>2", "共<em>3",1)),
            "overflow": (v1,page("dc013",1,801,41,[])),
            "zero total": (v1,page("dc013",1,0,1,[])),
            "missing link": (v1,good[v1].replace("/dl-1001.html","/cp-1001.html")),
            "invalid date": (v1,good[v1].replace("115-11-24","115-02-30")),
            "unrecognised title": (v1,good[v1].replace("Health01_新版","Unexpected")),
            "missing second pager": (v1,good[v1].rsplit('<section class="page">',1)[0]),
            "duplicate row URL": (v1,good[v1].replace("/dl-1002.html","/dl-1001.html")),
        }
        for name,(url,response) in alterations.items():
            with self.subTest(name=name):
                fixture = dict(good)
                fixture[url] = response
                with self.assertRaises(RuntimeError):
                    crawl(fixture)
        with patch.object(f, "parse_listing", return_value=[]):
            with self.assertRaises(RuntimeError):
                crawl(good)

    def test_main_does_not_write_after_second_category_failure(self):
        # Testing main's preflight only: use disposable files, simulated HTTP,
        # and assert that download/manifest/pending/state writes do not occur.
        fixture = pages()
        # The second category has already returned a valid first page, then fails.
        fixture[f.LIST_URLS[1].format(n=1)] = page("dc013",1,21,2,
            [manual(f"Health{i:02d}_新版(20250624起適用)",1000+i) for i in range(1,21)])
        fail_at = f.LIST_URLS[1].format(n=2)
        for error in ("blank", "503"):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                raw = root / "raw"
                raw.mkdir()
                pdf = raw / "existing.pdf"
                pdf.write_bytes(b"fixture")
                manifest = root / "manifest.json"
                manifest.write_text(json.dumps({"versions": []}), encoding="utf8")
                before = manifest.read_bytes()
                def get(_, url):
                    if url == fail_at:
                        if error == "503":
                            raise httpx.HTTPStatusError("503", request=httpx.Request("GET",url),
                                                      response=httpx.Response(503))
                        return SimpleNamespace(text="")
                    return SimpleNamespace(text=fixture[url])
                with patch.object(f,"RAW_DIR",raw), patch.object(f,"MANIFEST",manifest), \
                     patch.object(f,"get",side_effect=get), patch.object(f.time,"sleep"), \
                     patch.object(f.httpx,"Client",return_value=nullcontext(None)), \
                     patch.object(f,"load_pending",return_value={"held":[],"unlisted":[]}), \
                     patch.object(f,"save_pending") as save, patch.object(f,"write_state") as state, \
                     patch.object(f,"follow_dl_link") as download:
                    with self.assertRaises((RuntimeError,httpx.HTTPStatusError)):
                        f.main()
                    download.assert_not_called()
                    save.assert_not_called()
                    state.assert_not_called()
                self.assertEqual(manifest.read_bytes(),before)
                self.assertEqual(pdf.read_bytes(),b"fixture")
                self.assertEqual(list(raw.iterdir()),[pdf])


if __name__ == "__main__":
    unittest.main()
