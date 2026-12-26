"""Check the two curated 2017–2020 NAHSIT manuals without re-extracting."""
from pathlib import Path
import json,hashlib,re,zipfile,unittest,copy
from completeness_check import check
ROOT=Path(__file__).resolve().parent.parent
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(b):return hashlib.sha256(b).hexdigest()
SUFFIXES=['2m06yr','0712yr','1318yr','1964yr','abv65yr']
EXPECTED=[(2190,43),(2559,43),(3679,43),(4241,42),(4315,42)]
SECTION_COUNTS=[(1923,27,240,43),(1839,27,693,43),(2943,27,709,43),(3350,27,864,42),(3424,27,864,42)]
class Society17(unittest.TestCase):
 def test_curated_pair(self):
  v=[e for e in load(ROOT/'manifest.json')['versions'] if e['code']=='Society17' and '2017-2020' in e['version_id']]
  self.assertEqual(len(v),2)
  d=[]
  for e in v:
   p=ROOT/'extracted'/'Society17'/(e['version_id']+'.json')
   x=load(p);d.append(x)
   self.assertEqual(x['version_id'],e['version_id']);self.assertEqual(x['pdf_sha256'],e['sha256'])
   self.assertEqual(x['page_count'],1399)
   self.assertEqual(x['field_count_declared'],17197)
   self.assertEqual(x['printed']['field_rows'],17280)
   fields=x['fields']
   self.assertEqual(len(fields),17197)
   self.assertTrue(all(f.get('name_zh_en','').strip() for f in fields))
   self.assertEqual(sum(bool(f.get('description_zh','').strip()) for f in fields),14690)
   self.assertTrue(all(bool(f.get('description_zh','').strip()) == bool(f.get('description_en','').strip()) for f in fields))
   self.assertTrue(x['data_description_en'].strip())
   self.assertTrue(x['primary_keys_en'].strip())
   self.assertNotIn('英文翻譯尚未完整',x['notes_zh'])
   self.assertEqual(len({(f['table'],f['name_en']) for f in fields}),17197)
   self.assertEqual(sum(len(f.get('source_variants',[]))-1 for f in fields if 'source_variants' in f),83)
   self.assertEqual(len(x['tables']),10)
   self.assertIn('ID_card_number',x['primary_keys_raw']);self.assertIn('三套權數',re.sub(r'\s+','',x['notes_zh']))
   self.assertIn('88888',x['notes_zh']);self.assertIn('99999',x['notes_zh'])
   for i,s in enumerate(SUFFIXES):
    for j,t in enumerate((f'qnt_pe_ns_{s}_new',f'fooditem24_ns_{s}')):
     fs=[f for f in fields if f['table']==t]
     self.assertEqual(len(fs),EXPECTED[i][j])
     self.assertEqual([f['seq'] for f in fs],list(range(1,len(fs)+1)))
     self.assertEqual(next(q for q in x['tables'] if q['code_short']==t)['field_count_declared'],EXPECTED[i][j])
     for section,n in zip(('questionnaire','nutrient','exam','food'),SECTION_COUNTS[i]):
      if (j==1)!=(section=='food'):continue
      subset=[f for f in fs if f['source_section']==section]
      self.assertEqual(len(subset),n)
      expected=set(range(1,n+1))
      if i==3 and section=='exam':
       expected.remove(859)
       self.assertEqual({f['name_en'] for f in subset if f['source_seq']==858},{'height_staff','weight_staff'})
      self.assertEqual({f['source_seq'] for f in subset},expected)
   for f in fields:
    self.assertRegex(f['name_en'],r'^[A-Za-z0-9_]+$')
    self.assertIn(f['type'],('Char','Num'));self.assertIsInstance(f['length'],int)
    self.assertGreater(f['length'],0)
    self.assertTrue(all(7<=p<=1378 for p in f['source_pdf_pages']))
    if f.get('source_variants'):
     self.assertGreaterEqual(len(f['source_variants']),2)
     for var in f['source_variants']:
      self.assertEqual(re.sub(r'\s+','',var['name_en_printed']),f['name_en'])
      self.assertEqual(var['seq'],f['source_seq'])
      self.assertEqual(var['length'],f['length'])
      self.assertEqual({'文字':'Char','數字':'Num'}[var['type_zh']],f['type'])
      self.assertIn(var['name_zh'],f['description_zh'])
      self.assertIn(var['description_zh'],f['description_zh'])
      self.assertRegex(var['description_zh'],r'201[789]|2020')
   f=next(f for f in fields if f['table']=='qnt_pe_ns_2m06yr_new' and f['name_en']=='DF0077_2_8')
   self.assertEqual(len(f['source_variants']),2)
   self.assertIn('益生菌',f['description_zh']);self.assertIn('葡萄糖胺',f['description_zh'])
   self.assertIn('2017',f['description_zh']);self.assertIn('2018',f['description_zh'])
  self.assertEqual(d[0]['fields'],d[1]['fields'])
  self.assertEqual(d[0]['tables'],d[1]['tables'])
 def test_completeness_guard(self):
  v=[e for e in load(ROOT/'manifest.json')['versions'] if e['code']=='Society17' and '2017-2020' in e['version_id']]
  for e in v:
   x=load(ROOT/'extracted'/'Society17'/(e['version_id']+'.json'))
   self.assertEqual(check(x),[])
   a=copy.deepcopy(x);next(f for f in a['fields'] if 'source_variants' in f).pop('source_variants')
   self.assertIn('society17_variants',{k for k,_ in check(a)})
   self.assertIn('printed_fields',{k for k,_ in check(a)})
   b=copy.deepcopy(x);b['pdf_sha256']='0'*64
   self.assertIn('society17_variants',{k for k,_ in check(b)})
   c=copy.deepcopy(x);f=next(f for f in c['fields'] if 'source_variants' in f);f['source_variants'][1]=copy.deepcopy(f['source_variants'][0])
   self.assertIn('society17_variants',{k for k,_ in check(c)})
   z=copy.deepcopy(x);z['version_id']='unexpected-2017-2020';self.assertIn('printed_fields',{k for k,_ in check(z)})
   h=copy.deepcopy(x);f=next(f for f in h['fields'] if 'source_variants' in f);f['description_zh']+='\n'+'unrelated text';self.assertIn('society17_variants',{k for k,_ in check(h)})
   p=copy.deepcopy(x);f=next(f for f in p['fields'] if 'source_variants' in f);f['source_pdf_pages']=[999];self.assertIn('society17_variants',{k for k,_ in check(p)})
 def test_archived_source_identity(self):
  entries=[v for v in load(ROOT/'manifest.json')['versions'] if v['code']=='Society17']
  for v in [v for v in entries if v['file_type']=='zip']:
   path=ROOT/'raw_pdfs'/v['local_filename'];self.assertEqual(sha(path.read_bytes()),v['sha256'])
   c=next(e for e in entries if e.get('parent_zip_version')==v['version_id'] and '2017-2020' in e['version_id'])
   with zipfile.ZipFile(path) as z:
    m=[m for m in z.infolist() if m.filename.endswith('2017-2020).pdf') and not m.is_dir()]
    self.assertEqual(len(m),1)
    self.assertEqual(sha(z.read(m[0])),c['sha256'])
if __name__=='__main__':unittest.main()
