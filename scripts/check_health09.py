"""Verify the reviewed Health09 edition identities and complete bilingual appendix."""
import hashlib,json,re,unittest
from pathlib import Path
import pdfplumber
from extract_pdf import extract_pdf
from translation_overrides import cache_for_manual
ROOT=Path(__file__).resolve().parent.parent
def j(p):return json.loads(p.read_text(encoding='utf-8'))
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return re.sub(r'\s+','',x or '')
S={'legacy':'7455fbaf6b9b19abedb2746f4e499af253c86c6299c855887c260ed38680fd49',
   'post-20250624':'d27c7c0d153ee4b0557abdb7fde7d5731190c2fdaf31740923140317af47288c'}
class Health09(unittest.TestCase):
 def test_manuals(self):
  manifest={v['version_id']:v for v in j(ROOT/'manifest.json')['versions'] if v['code']=='Health09'}
  self.assertEqual(set(manifest),set(S))
  cache=cache_for_manual({},'Health09')
  ds={}
  for v,s in S.items():
   m=manifest[v];p=ROOT/'raw_pdfs'/m['local_filename'];d=j(ROOT/'extracted'/'Health09'/f'{v}.json')
   ds[v]=d
   self.assertEqual((h(p),m['sha256'],d['pdf_sha256']),(s,s,s))
   self.assertEqual(d['doc_last_updated'],m['doc_last_updated'])
   self.assertEqual(d['update_history_raw'],'2026/07/28' if v=='legacy' else '2025/06/24初版\n2026/01/27修訂')
   self.assertEqual(d['field_count_declared'],34)
   self.assertEqual(len(d['fields']),88)
   self.assertEqual(len({x['seq'] for x in d['fields']}),34)
   raw=extract_pdf(p)
   actual=[(f['name_en'],f['seq'],norm(f['name_zh']),f['type'],f['length'],norm(f['description_zh'])) for f in d['fields']]
   expected=[]
   for f in raw['fields']:
    desc=f['description_zh']
    if v=='post-20250624' and f['name_en']=='CGD_ICD10_11':
     self.assertEqual(desc,'')
     desc=next(f['description_zh'] for f in raw['fields'] if f['name_en']=='CGD_ICD10_12')
    expected.append((f['name_en'],f['seq'],norm(f['name_zh']),f['type'],f['length'],norm(desc)))
   self.assertEqual(actual,expected)
   self.assertEqual(d['file_size_raw'],raw['file_size_raw'])
   self.assertIn('September 2015',d['notes_en'])
   self.assertIn('9月為新、舊代碼併行',norm(d['notes_zh']))
   self.assertIn('ID_M',d['primary_keys_raw'])
   self.assertIn('encrypted',d['primary_keys_en'])
   self.assertEqual(d['codebooks'],{})
   idf=next(f for f in d['fields'] if f['name_en'] in ('ID_M_ROC','ID_ROC_M'))
   self.assertEqual(idf['description_zh'],'0.符合 1.不符合');self.assertEqual(idf['description_en'],'0: conforms; 1: does not conform')
   for obj,pairs in [(d,[('name_zh','name_zh_en'),('data_description_zh','data_description_en'),('notes_zh','notes_en'),('primary_keys_raw','primary_keys_en')])]+[(f,[('name_zh','name_zh_en'),('description_zh','description_en')]) for f in d['fields']]:
    for z,e in pairs:
     self.assertTrue(obj[z] and obj[e])
     self.assertEqual(obj[e],cache[hashlib.sha1(obj[z].encode()).hexdigest()[:16]])
  self.assertEqual(cache_for_manual({'sentinel':'value'},'Health01'),{'sentinel':'value'})
  self.assertEqual(ds['legacy']['fields'][0]['name_en'],'ID_M')
  self.assertEqual(ds['legacy']['fields'][1]['name_en'],'ID_ROC_M')
  self.assertEqual(ds['post-20250624']['fields'][0]['name_en'],'L_D')
  self.assertEqual({f['name_en']:f for f in ds['post-20250624']['fields']}['ID_M']['length'],20)
  self.assertEqual({f['name_en']:f for f in ds['legacy']['fields']}['ID_M']['length'],12)
  diff=j(ROOT/'extracted/Health09/diff_legacy__post-20250624.json')
  self.assertEqual([x['name_en'] for x in diff['added']],['ID_M_ROC'])
  self.assertEqual([x['name_en'] for x in diff['removed']],['ID_ROC_M'])
  self.assertEqual({x['key'] for x in diff['modified']},{'ID_M','BIRTH_YM_M','BIRTH_YM_F','BIRTH_YM'})
  old={x['name_en']:x for x in ds['legacy']['fields']}; new={x['name_en']:x for x in ds['post-20250624']['fields']}
  self.assertEqual(diff['added'],[new['ID_M_ROC']]);self.assertEqual(diff['removed'],[old['ID_ROC_M']])
  for item in diff['modified']:
   k=item['key'];self.assertEqual(item['seq_later'],new[k]['seq'])
   self.assertEqual(item['changes'],{a:{'from':old[k][a],'to':new[k][a]} for a in ('name_zh','type','length','description_zh') if old[k][a]!=new[k][a]})
  pending=j(ROOT/'refresh_pending.json')['held'];self.assertFalse(any(x['code']=='Health09' for x in pending))
  self.assertEqual({(x['code'],x['version_id']) for x in pending},{(k,v) for k in ('Health55','Health56') for v in S})
 def test_appendix(self):
  d=j(ROOT/'appendices/Health09/common.json');self.assertEqual(d['source_sha256'],S)
  for v in S:
   with pdfplumber.open(ROOT/'raw_pdfs'/f'Health09_{v}.pdf') as p:
    grid={str(i+1):p.pages[i].extract_tables()[0] for i in range(6,12)}
   self.assertEqual(grid,d['raw_grids'][v])
   self.assertEqual(sum(map(len,grid.values())),185)
  a,b=d['raw_grids'].values()
  self.assertEqual([(p,i+1) for p in a for i,(x,y) in enumerate(zip(a[p],b[p])) if list(map(norm,x))!=list(map(norm,y))],[('8',1),('8',23),('8',32)])
  used=set()
  for k,n in {'NAT':25,'MH':21,'SPE':8,'COM':16,'CGD':90}.items():
   rows=d['sections'][k]['rows'];items=[r for r in rows if r['kind']=='entry'];self.assertEqual(len(items),n)
   self.assertEqual(len({r['code'] for r in items}),n)
   for r in rows:
    self.assertTrue(r['label_en'])
    self.assertEqual(bool(r['note_en']),bool(r['note_zh']))
    p=str(r['pdf_page']);rr=r['grid_rows']
    for i in rr:
     self.assertNotIn((p,i),used);used.add((p,i))
    cells=[a[p][i-1] for i in rr]
    if k=='NAT':
     self.assertEqual([r['code'],r['label_zh']],cells[0])
    elif r['kind']=='heading':
     self.assertEqual(r['code'],None);self.assertEqual(norm(r['label_zh']),norm(cells[0][0]))
    else:
     cell=next(x for x in cells if x[0]);self.assertEqual(norm(r['code']+r['label_zh']),norm(cell[0]))
     self.assertEqual(norm(r['note_zh']),norm(''.join(x[1] or '' for x in cells)))
     self.assertRegex(r['code'],r'^\d{4}$' if k=='CGD' else r'^\d{2}$')
  self.assertEqual(len([r for r in d['sections']['CGD']['rows'] if r['kind']=='heading']),9)
  self.assertEqual([r['code'] for r in d['sections']['NAT']['rows'][:2]],['空值','00'])
  self.assertNotIn('07',[r['code'] for r in d['sections']['SPE']['rows']])
  mh={r['code']:norm(r['note_zh']) for r in d['sections']['MH']['rows'] if r['note_zh']}
  self.assertEqual(mh,{'08':'民國93.1.1停用',**{str(i):'民國93.1.1新增' for i in range(18,22)}})
  cgd={r['code']:norm(r['note_zh']) for r in d['sections']['CGD']['rows'] if r['note_zh']}
  self.assertEqual({k for k,v in cgd.items() if v.endswith('停用')},{'0108','0307',*[f'070{i}' for i in range(1,7)]})
  self.assertEqual({k for k,v in cgd.items() if v.endswith('新增')},{'0208','0708','0709','0710','0711','0712','0713','0907'})
  self.assertEqual(cgd['0801'],'民國92.7.1修改[唐氏症]');self.assertEqual(cgd['0902'],'民國92.7.1修改[地中海型]')
  self.assertEqual(len(cgd),18)
  self.assertEqual(next(r['grid_rows'] for r in d['sections']['CGD']['rows'] if r['code']=='0902'),[26,27,28,29])
  self.assertEqual({(p,i) for p,rows in a.items() for i in range(1,len(rows)+1)}-used,{('7',1),('8',1),('8',23),('8',32)}|{(p,i) for p in ('10','11','12') for i in (1,2,3)})
if __name__=='__main__':unittest.main()
