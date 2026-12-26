"""Periodic spot-check: local QA, version-level MOHW listing coverage and site.

The listing snapshot is read through the same validated two-category crawler
as the refresh. Coverage checks the catalogued manual and curated JSON; for a
ZIP, it checks the parent and its registered PDF/Excel children, not unregistered
archive members. No downloads of manuals or extraction are performed here.

With --strict, findings *or checks that could not be completed* exit 1. The
gitignored baseline records a complete official listing snapshot, not a local
coverage pass. A legacy code-only baseline is migrated without a false delta.
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Callable

import httpx
from fetch_pdfs import PdfVersion, crawl_listing, dedupe_versions

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASELINE = HERE / '.listing_baseline.json'
SITE = 'https://danielhttsai.github.io/nhird-data-dictionary/'
CODE = re.compile(r'(Health|Society|Welfare)\d+(?:-\d+)?')
Key = tuple[str, str]


def live_versions() -> list[PdfVersion]:
    with httpx.Client(verify=False, timeout=60) as client:
        return dedupe_versions(crawl_listing(client))


def key_of(entry: dict) -> Key:
    code, version = entry['code'], entry['version_id']
    if not isinstance(code, str) or not CODE.fullmatch(code) or not isinstance(version, str) or not version:
        raise ValueError('invalid manifest/listing version identity')
    return code, version


def extracted_path(entry: dict) -> str:
    # Same filename rule as extract_all.py; do not collapse sub-code identities.
    code, version = key_of(entry)
    safe = re.sub(r'[^\w\-]', '_', version, flags=re.UNICODE)[:80]
    return f'extracted/{code}/{safe}.json'


def manifest_index(document: dict) -> dict[Key, dict]:
    entries = document['versions']
    if not isinstance(entries, list) or document.get('count') != len(entries):
        raise ValueError('manifest count/shape mismatch')
    indexed = {}
    paths = {}
    for entry in entries:
        key = key_of(entry)
        if key in indexed:
            raise ValueError(f'duplicate manifest key: {key}')
        indexed[key] = entry
        if entry.get('file_type') in ('pdf', 'xls'):
            path = extracted_path(entry)
            if path in paths and paths[path] != key:
                raise ValueError(f'colliding extracted filename: {paths[path]} and {key}')
            paths[path] = key
    return indexed


def archive_children(parent: dict, entries: dict[Key, dict]) -> list[dict]:
    """Use explicit PDF parent links and the existing Excel bundle convention.

    Excel codebooks have no parent_zip_version; require same code, version
    prefix, and exact archive-stem directory in their registered local path.
    Child raw files are unpacked locally and may be gitignored in CI.
    """
    code, version = key_of(parent)
    dirname = PurePosixPath(parent['local_filename']).stem
    prefix = f'raw_pdfs_zip/{dirname}/'
    children = []
    for (child_code, child_version), child in entries.items():
        if child_code != code:
            continue
        if child.get('parent_zip_version') == version:
            children.append(child)
        elif (child.get('file_type') == 'xls'
              and child_version.startswith(version + '__xls_')
              and str(child.get('local_filename', '')).startswith(prefix)):
            children.append(child)
    return children


def coverage_findings(rows: list[PdfVersion], manifest: dict,
                      exists: Callable[[str], bool]) -> list[str]:
    indexed = manifest_index(manifest)
    if not rows:
        raise ValueError('empty validated listing')
    findings = []
    seen = set()
    for row in rows:
        key = key_of({'code': row.code, 'version_id': row.version_id})
        if key in seen:
            raise ValueError(f'duplicate listed version after dedupe: {key}')
        seen.add(key)
        label = f'{key[0]}/{key[1]}'
        entry = indexed.get(key)
        if entry is None:
            findings.append(f'{label}: missing manifest version')
            continue
        if entry.get('detail_url') != row.detail_url:
            findings.append(f'{label}: official listing URL differs from manifest')
        filename = entry.get('local_filename')
        sha = entry.get('sha256', '')
        if (not isinstance(filename, str) or not filename or '/' in filename or '\\' in filename
                or filename in ('.', '..') or not re.fullmatch(r'[a-f0-9]{64}', str(sha))
                or not exists(f'raw_pdfs/{filename}')):
            findings.append(f'{label}: missing catalogued raw manual')
        kind = entry.get('file_type')
        if kind == 'pdf':
            if not exists(extracted_path(entry)):
                findings.append(f'{label}: missing curated JSON')
        elif kind == 'zip':
            if not isinstance(filename, str) or not filename or '/' in filename or '\\' in filename:
                continue  # raw parent already reported; cannot derive Excel bundle directory
            children = archive_children(entry, indexed)
            if not children:
                findings.append(f'{label}: ZIP has no registered children')
            for child in children:
                if child.get('file_type') not in ('pdf', 'xls'):
                    findings.append(f'{label}: unsupported registered child {child["version_id"]}')
                elif not exists(extracted_path(child)):
                    findings.append(f'{label}: missing curated child JSON {child["version_id"]}')
        else:
            findings.append(f'{label}: unsupported listed manual type {kind!r}')
    return findings


def read_baseline(path: Path) -> tuple[set[Key] | None, bool]:
    if not path.exists():
        return None, False
    data = json.loads(path.read_text(encoding='utf-8'))
    if isinstance(data, list) and all(isinstance(x, str) and CODE.fullmatch(x) for x in data):
        # Old snapshots used collapsed codes; version delta cannot be recovered.
        return None, True
    if not isinstance(data, dict) or data.get('schema') != 2 or not isinstance(data.get('versions'), list):
        raise ValueError('unrecognised listing baseline schema')
    keys = set()
    for item in data['versions']:
        if not isinstance(item, list) or len(item) != 2:
            raise ValueError('invalid version baseline row')
        key = key_of({'code': item[0], 'version_id': item[1]})
        if key in keys:
            raise ValueError('duplicate version baseline row')
        keys.add(key)
    if not keys:
        raise ValueError('empty version baseline')
    return keys, False


def write_baseline(path: Path, keys: set[Key]) -> None:
    # Temp and target share a filesystem, so replacement is atomic.
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix=path.name + '.', delete=False) as out:
            tmp = Path(out.name)
            json.dump({'schema': 2, 'versions': sorted(keys)}, out, ensure_ascii=False)
            out.write('\n')
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def listing_check(root: Path = ROOT, baseline: Path = BASELINE) -> bool:
    """Return True on any finding or an incomplete verification.

    The baseline is the source snapshot, independent from local coverage, so
    an authoritative listing can be recorded despite an absolute local gap.
    Unknown source/manifest/baseline states never overwrite it.
    """
    try:
        rows = live_versions()
        manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
        findings = coverage_findings(rows, manifest, lambda p: (root / p).is_file())
        now = {(v.code, v.version_id) for v in rows}
        previous, migrated = read_baseline(baseline)
        added = sorted(now - previous) if previous is not None else []
        removed = sorted(previous - now) if previous is not None else []
        # Do not touch an unchanged baseline. Only a complete source snapshot
        # that passed manifest/baseline parsing can reach this write.
        if previous != now:
            write_baseline(baseline, now)
    except Exception as e:
        print(f'listing check FAILED ({type(e).__name__}): {e}')
        return True

    for finding in findings:
        print(f'MOHW COVERAGE GAP: {finding}')
    if migrated:
        print(f'listing baseline migrated to {len(now)} versions (no code-only delta)')
    elif previous is None:
        print(f'listing baseline set: {len(now)} versions')
    elif added or removed:
        print(f'MOHW LISTING CHANGED: added {added} removed {removed}')
    else:
        print(f'listing unchanged: {len(now)} versions')
    print(f'listing coverage: {len(findings)} finding(s); registered bundle children only')
    return bool(findings or added or removed)


def local_check(script: str, *args: str, clean_prefix: bool = False) -> bool:
    try:
        result = subprocess.run([sys.executable, str(HERE / script), *args],
                                capture_output=True, text=True, encoding='utf-8',
                                errors='replace', cwd=ROOT)
        print(result.stdout.strip() or result.stderr.strip())
        return result.returncode != 0 or (clean_prefix and not result.stdout.strip().startswith('CLEAN'))
    except Exception as e:
        print(f'{script} FAILED ({type(e).__name__}): {e}')
        return True


def site_check() -> bool:
    try:
        response = httpx.get(SITE, timeout=30, follow_redirects=True)
        print(f'site: HTTP {response.status_code}')
        return response.status_code != 200
    except Exception as e:
        print(f'site check FAILED ({type(e).__name__}): {e}')
        return True


def main(strict: bool = False) -> int:
    # Evaluate all checks, including after one has already found a problem.
    checks = [
        local_check('gap_check.py', clean_prefix=True),
        local_check('completeness_check.py', '--strict'),
        local_check('check_health57.py'),
        listing_check(),
        site_check(),
    ]
    return int(strict and any(checks))


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.exit(main('--strict' in sys.argv))
