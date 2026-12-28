"""Health55 reviewed two-edition source completeness and bilingual codebook regression."""
import hashlib,json,re,unittest
from pathlib import Path
from collections import Counter
import pdfplumber
from translation_overrides import cache_for_manual
ROOT=Path(__file__).resolve().parents[1]
S={'legacy':'b3974f229a9b622d0cb81dfdb423034494fe159ef8cd7565e19a7be0ed48939e','post-20250624':'05e5aef2b1430268b5e04b7a8fdfc6540125c0b956089e59db05a4bf8364f4d1'}
def j(path):return json.loads(path.read_text())
def norm(t):return re.sub(r'\s+','',str(t or ''))
class Health55(unittest.TestCase):
 def test_source(self):
  m=j(ROOT/'manifest.json');bundle=j(ROOT/'appendices/Health55/common.json');self.assertEqual(bundle['source_sha256'],S)
  for ed,sha in S.items():
   d=j(ROOT/'extracted/Health55'/f'{ed}.json');pdf=ROOT/'raw_pdfs'/f'Health55_{ed}.pdf'
   self.assertEqual(hashlib.sha256(pdf.read_bytes()).hexdigest(),sha);self.assertEqual(d['pdf_sha256'],sha)
   v=next(v for v in m['versions'] if v['code']=='Health55' and v['version_id']==ed);self.assertEqual(v['sha256'],sha)
   with pdfplumber.open(pdf) as f:
    self.assertEqual(len(f.pages),15);g=[p.extract_tables() for p in f.pages]
   rows=[]
   for i,ts in enumerate(g[2:9],3):
    for t in ts:
     for row in t:
      if re.fullmatch(r'\d+',row[0] or ''):
       rows.append([row[k] for k in (0,3,4,5,6,9)])
      elif ed=='post-20250624' and i in (7,9) and not row[0] and row[9] and row[4] in (None,''):
       # Named continuation on the page following PLUGPLACE or POLYP, not a new field.
       if rows and rows[-1][2] in ('PLUGPLACE','POLYP') and row[9] not in ('資料描述',):
        rows[-1][-1]=(rows[-1][-1] or '')+row[9]
   self.assertEqual(len(rows),75);self.assertEqual(len(d['fields']),75)
   self.assertEqual(Counter(x['table'] for x in d['fields']),{'H_BHP_CCS_PD':9,'H_BHP_CCS_FOBT':21,'H_BHP_CCS_CUT':25,'H_BHP_CCS_CONF':20})
   for a,f in zip(rows,d['fields']):
    self.assertEqual(list(map(norm,a)),[norm(f[k]) for k in ('seq','name_zh','name_en','type','length','description_zh')],f['name_en'])
    self.assertTrue(f['name_zh_en']);self.assertEqual(bool(f['description_zh']),bool(f['description_en']))
   self.assertEqual(sum(not f['description_zh'] for f in d['fields']),9)
   blank={(f['table'],f['name_en']) for f in d['fields'] if not f['description_zh']}
   notprovided={(f['table'],f['name_en']) for f in d['fields'] if f['description_zh']=='不提供'}
   self.assertTrue(blank.isdisjoint(notprovided))
   self.assertEqual(notprovided, {('H_BHP_CCS_CONF','F_MEMO')} if ed=='legacy' else {('H_BHP_CCS_CUT','CHECKMETHOD_O'),('H_BHP_CCS_CONF','FOLLOWREASONMEMO'),('H_BHP_CCS_CONF','TREATMENTREASON')})
   self.assertTrue(all(f['description_en']=='Not provided.' for f in d['fields'] if (f['table'],f['name_en']) in notprovided))
   self.assertEqual(set(d['codebooks']),{'LIVING','REG'})
   refs={f['name_en']:f['codebook_ref'] for f in d['fields'] if 'codebook_ref' in f}
   self.assertEqual(refs,{} if ed=='legacy' else {'LIVINGAREA':'LIVING','REGAREA':'REG'})
   self.assertEqual(d['doc_last_updated'], '2026-09-22' if ed=='legacy' else '2026-11-24')
   self.assertEqual(v['doc_last_updated'],d['doc_last_updated'])
   self.assertEqual(d['update_history'][-1]['date'],'2026/07/28')
   self.assertEqual(d['field_count_parts'],[9,21,25,20])
   self.assertEqual(sum(d['field_count_parts']),len(d['fields']))
   self.assertFalse(any(f['name_en'] in ('FOBT_SER','CONFIRM_SER') for f in d['fields']))
   fby={f['name_en']:f for f in d['fields'] if f['table']=='H_BHP_CCS_CUT'}
   self.assertIn('1: Cecum',fby['CHECK_SCOPE' if ed=='legacy' else 'CHECKSCOPE']['description_en'])
   place=fby['PLUG_PLACE' if ed=='legacy' else 'PLUGPLACE']
   self.assertIn('1: Cecum',place['description_en'])
   self.assertIn('No data in ROC 112 (2023).' if ed=='legacy' else 'No data from ROC 112 (2023) onward.',place['description_en'])
   self.assertIn('2010–2025',d['data_description_en']);self.assertEqual(norm(d['notes_zh']),norm(g[1][0][1][1]));self.assertEqual(norm(d['primary_keys_raw']),norm(g[1][0][2][1]))
   self.assertIn('FOBT_SER' if ed=='legacy' else 'FOBTSERIAL',d['primary_keys_en'])
   self.assertEqual(d['printed']['field_rows'],75)
   self.assertEqual(d['printed']['code_tables'],{'LIVING':379,'REG':379})
   source={str(i):g[i-1][0] for i in range(10,16)}
   self.assertEqual(source,bundle['raw_grids'][ed])
   rows=[]
   for page,t in source.items():
    self.assertEqual(len(t[0]),2 if page=='15' else 4)
    for col in range(0,len(t[0]),2):
     for row,a in enumerate(t[1:],2):
      rows.append((a[col],a[col+1],int(page),row,col//2+1))
   self.assertEqual(len(rows),379);self.assertEqual(len(set(r[0] for r in rows)),379)
   self.assertEqual(rows,[tuple(e[k] for k in ('code','label_zh','pdf_page','grid_row','grid_column_pair')) for e in bundle['entries']])
   for cb in d['codebooks'].values():
    self.assertEqual(cb['entries'],[{k:e[k] for k in ('code','label_zh','label_en','pdf_page','grid_row','grid_column_pair')} for e in bundle['entries']])
    self.assertFalse(any(re.search(r'\b\d{4}\b',e['label_zh']) or not e['label_en'] for e in cb['entries']))
   cache=cache_for_manual({},'Health55')
   for f in d['fields']:
    for a,b in [('name_zh','name_zh_en'),('description_zh','description_en')]:
     if f[a]:self.assertEqual(cache[hashlib.sha1(f[a].encode()).hexdigest()[:16]],f[b])
  self.assertEqual(sum(e['name_translation']=='exact locality name' for e in bundle['entries']),360)
  self.assertEqual(len([e for e in bundle['entries'] if e['name_translation']!='exact locality name']),19)
  self.assertFalse(any(x['code']=='Health55' for x in j(ROOT/'refresh_pending.json')['held']))
 def test_new_notes(self):
  expected={'legacy':{'CHECK_M_O':'99.8%','PLUG_RESECTION':'95.5%','PLUG_REMAIN':'95.5%','F_REASON':'65.9%','TREAT_REASON':'99.6%'},'post-20250624':{'NATIVEMARK':'67.8%','PLUGREMAIN':'95.6%','FOLLOWREASON':'65.8%','TREATMENT':'99.1%'}}
  for ed,fields in expected.items():
   d=j(ROOT/'extracted/Health55'/f'{ed}.json')
   by={f['name_en']:f for f in d['fields']}
   for k,val in fields.items():
    for lang in ['zh','en']:self.assertIn(val,by[k]['description_'+lang])
   self.assertEqual([f['name_en'] for f in d['fields'] if f['name_en']==('FOBT_CITY' if ed=='legacy' else 'CONFIRMUNIT')],['FOBT_CITY' if ed=='legacy' else 'CONFIRMUNIT'])
if __name__=='__main__':unittest.main()
