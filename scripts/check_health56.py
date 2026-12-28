"""Health56: verify both official PDF versions and exact bilingual codebook coverage."""
import hashlib,json,re,unittest
from collections import Counter
from pathlib import Path
import pdfplumber
from translation_overrides import cache_for_manual
ROOT=Path(__file__).resolve().parents[1]
S={'legacy':'16c272b0d847bf1410b96aa995c321ac641840502d1955c15c2d478a1facb007','post-20250624':'08a6b0a9941deee19a9702ee042fc076a365889f406f0b424d55c9ff0becdc4c'}
def j(p):return json.loads(p.read_text())
def norm(x):return re.sub(r'\s+','',str(x or ''))
class Health56(unittest.TestCase):
 def test_pdf_fields_and_codebooks(self):
  m=j(ROOT/'manifest.json');b=j(ROOT/'appendices/Health56/common.json')
  self.assertEqual(b['source_sha256'],S)
  self.assertEqual(len(b['small_codebooks']),12)
  self.assertEqual([len(t['entries']) for t in b['small_codebooks']],[5,5,3,7,5,6,3,3,6,4,5,5])
  self.assertEqual(Counter(e['section'] for e in b['geography']),{'township/district list':379,'county/city list':22,'old-system section':110,'printed old-system updates':4})
  for ed,sha in S.items():
   d=j(ROOT/'extracted/Health56'/f'{ed}.json');p=ROOT/'raw_pdfs'/f'Health56_{ed}.pdf'
   self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),sha)
   v=next(v for v in m['versions'] if v['code']=='Health56' and v['version_id']==ed)
   self.assertEqual(v['sha256'],sha);self.assertEqual(d['pdf_sha256'],sha)
   self.assertEqual(v['doc_last_updated'], '2026-07-28' if ed=='legacy' else '2026-11-24')
   self.assertEqual(d['doc_last_updated'],v['doc_last_updated']);self.assertEqual(d['update_history'][-1]['date'],'2026/07/28')
   with pdfplumber.open(p) as f:
    self.assertEqual(len(f.pages),17);g=[p.extract_tables() for p in f.pages]
   rows=[]
   for pg in range(2,6):
    for row in g[pg][0]:
     if re.fullmatch(r'\d+\.?', row[0] or ''):
      a=[row[c] for c in ([0,3,4,5,6,9] if len(row)==11 else [0,3,4,5,6,7])]
      a[0]=a[0].rstrip('.'); rows.append(a)
   n=69 if ed=='legacy' else 65
   self.assertEqual(len(rows),n);self.assertEqual(len(d['fields']),n)
   self.assertEqual(len({(f['table'],f['name_en']) for f in d['fields']}),n)
   self.assertEqual(Counter(f['table'] for f in d['fields']),{'H_BHP_BCS_PD':7,'H_BHP_BCS_DATA':53 if ed=='legacy' else 49,'H_BHP_BCS_UNIT':9})
   self.assertEqual(d['field_count_parts'],[7,51 if ed=='legacy' else 49,9])
   for a,f in zip(rows,d['fields']):
    self.assertEqual(list(map(norm,a)),[norm(f[k]) for k in ('seq','name_zh','name_en','type','length','description_zh')],f['name_en'])
    self.assertTrue(f['name_zh_en']); self.assertEqual(bool(f['description_zh']),bool(f['description_en']))
   self.assertEqual({f['name_en'] for f in d['fields'] if not f['description_zh']},{'FER_FAGE','U_AREA'} if ed=='legacy' else {'Q_5_SYEAR','UNIT_AREA'})
   self.assertEqual({f['name_en']:f['codebook_ref'] for f in d['fields'] if 'codebook_ref' in f},{'U_HLEVEL':'HLEVEL'} if ed=='legacy' else {'LIVINGAREA':'LIVING'})
   by={f['name_en']:f for f in d['fields']}
   self.assertEqual(by['SEX']['description_zh'],'M：男；F：女；9：不詳')
   self.assertEqual(by['BIRTH_YM']['length'],6 if ed=='legacy' else 10)
   self.assertIn('YYYYMM' if ed=='legacy' else 'YYYY-MM',by['BIRTH_YM']['description_en'])
   if ed=='legacy':
    self.assertTrue(all(by[k]['description_zh']=='不提供' for k in ('DR','XDR')))
   else:self.assertEqual(by['Q_2_MONTHER']['name_en'],'Q_2_MONTHER')
   # Code tables preserve exact independently extracted grids, including headers/blank cells.
   for t in b['small_codebooks']:
    p=t['pdf_page'];grid=g[p-1][t['table_index']-1]
    self.assertEqual(grid,t['raw_grid'])
    expected=[(row[0],row[1],p,i) for i,row in enumerate(grid[1:],2) if row[0]]
    self.assertEqual(expected,[tuple(e[k] for k in ['code','label_zh','pdf_page','grid_row']) for e in t['entries']])
    self.assertTrue(all(e['label_en'] for e in t['entries']))
    self.assertEqual(d['codebooks'][t['keys'][ed]]['entries'],t['entries'])
   grids={str(p):g[p-1][0] for p in range(10,18)}
   self.assertEqual(grids,b['raw_grids'])
   entries=[]
   for p,grid in grids.items():
    for col in (0,2):
     for i,row in enumerate(grid[1:],2):
      c,l=row[col:col+2]
      if re.fullmatch(r'\d{4}',c or ''):entries.append((c,l,int(p),i,col//2+1))
   self.assertEqual(len(entries),515);self.assertEqual(len(set(e[0] for e in entries)),515)
   self.assertEqual(entries,[tuple(e[k] for k in ('code','label_zh','pdf_page','grid_row','grid_column_pair')) for e in b['geography']])
   self.assertEqual(d['codebooks']['LIVING']['entries'],b['geography'])
   self.assertEqual(d['printed']['field_rows'],n)
   self.assertEqual(d['printed']['code_tables'],{**{t['keys'][ed]:len(t['entries']) for t in b['small_codebooks']},'LIVING':515})
   cache=cache_for_manual({},'Health56')
   for f in d['fields']:
    for a,z in [('name_zh','name_zh_en'),('description_zh','description_en')]:
     if f[a]:self.assertEqual(cache[hashlib.sha1(f[a].encode()).hexdigest()[:16]],f[z])
  self.assertFalse(any(h['code']=='Health56' for h in j(ROOT/'refresh_pending.json')['held']))
 def test_specific_codebook_notes(self):
  b=j(ROOT/'appendices/Health56/common.json');geo={e['code']:e for e in b['geography']}
  self.assertEqual(geo['0200']['label_zh'],geo['0700']['label_zh'])
  self.assertEqual(geo['1700']['label_zh'].replace('臺','台'),geo['0300']['label_zh'].replace('臺','台'))
  self.assertEqual({e['code'] for e in b['geography'] if e['section']=='printed old-system updates'},{'0212','1709','2108','3622'})
  for ed in S:
   c=j(ROOT/'extracted/Health56'/f'{ed}.json')['codebooks']
   result=c['RESULT' if ed=='legacy' else 'PH_RESULT']['entries']
   self.assertIn('six to twelve months',next(x['label_en'] for x in result if x['code']=='3'))
   self.assertTrue(any(e['code']=='Null' for e in c['MC_CAU' if ed=='legacy' else 'Q_3']['entries']))
   self.assertTrue(any(e['code']=='其他代碼' for e in c['HLEVEL' if ed=='legacy' else 'UNIT_HLEVEL']['entries']))
if __name__=='__main__':unittest.main()
