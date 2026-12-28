"""Regression for Society20's distinct public manual identities and stored rows."""
from pathlib import Path
import hashlib,json,re,unittest,zipfile
from process_zips import fix_zip_name,derive_wave_id
from translation_overrides import cache_for_manual
ROOT=Path(__file__).resolve().parent.parent
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def sha(b):return hashlib.sha256(b).hexdigest()
class Society20(unittest.TestCase):
 def test_sources(self):
  versions=[v for v in load(ROOT/'manifest.json')['versions'] if v['code']=='Society20']
  self.assertEqual(len(versions),8)
  self.assertEqual(len({v['version_id'] for v in versions}),8)
  expected={'wave_ROC110_AD2021_GSHS2021':('GSHS2021',62),'wave_ROC110_AD2021_GYTS2021':('GYTS2021',87),'wave_ROC112_AD2023_hpa_gytsgshs112_2':('hpa_gytsgshs112_2',84)}
  pairs={}
  for parent in [v for v in versions if v['file_type']=='zip']:
   children=[v for v in versions if v.get('parent_zip_version')==parent['version_id']]
   self.assertEqual(len(children),3)
   with zipfile.ZipFile(ROOT/'raw_pdfs'/parent['local_filename']) as z:
    self.assertEqual(sha((ROOT/'raw_pdfs'/parent['local_filename']).read_bytes()),parent['sha256'])
    actual={fix_zip_name(m.filename):m for m in z.infolist() if not m.is_dir()}
    self.assertEqual(len(actual),3)
    for c in children:
     member=c['local_filename'].split('/',2)[2]
     self.assertIn(member,actual)
     self.assertEqual(sha(z.read(actual[member])),c['sha256'])
     wid,label=derive_wave_id(Path(member).stem,'Society20')
     self.assertEqual(c['version_id'],parent['version_id']+'__'+wid)
     self.assertEqual(c['version_label'],parent['version_label']+' · '+label)
     self.assertEqual(c['pdf_url'],parent['pdf_url'])
     self.assertNotEqual(derive_wave_id(Path(member).stem,'Society10')[0],wid)
     d=load(ROOT/'extracted'/'Society20'/(c['version_id']+'.json'))
     ident,n=expected[wid]; self.assertEqual(d['code_short'],ident)
     self.assertEqual(d['pdf_sha256'],c['sha256'])
     self.assertEqual(d['version_id'],c['version_id'])
     self.assertEqual(d['field_count_declared'],n)
     self.assertEqual([f['seq'] for f in d['fields']],list(range(1,n+1)))
     self.assertEqual(len({f['name_en'] for f in d['fields']}),n)
     self.assertEqual(d['primary_keys_raw'],'無')
     self.assertIn('疫情影響',d['notes_zh'])
     self.assertNotIn('英文欄位及選項翻譯尚未完整',d['notes_zh'])
     self.assertNotIn('translations are incomplete',d['notes_en'])
     self.assertIn('editorial translation',d['notes_en'])
     self.assertTrue(d['data_description_en'].strip())
     self.assertTrue(d['notes_en'].strip())
     self.assertTrue(d['name_zh_en'].strip())
     self.assertEqual(d['primary_keys_en'],'none')
     for f in d['fields']:
      self.assertTrue(f['name_zh_en'].strip())
      self.assertEqual(bool(f['description_zh'].strip()),bool(f['description_en'].strip()))
      self.assertIsNone(re.search(r'[一-鿿]',f['name_zh_en']+f['description_en']))
      if f['description_zh']: self.assertNotIn('translations incomplete',f['description_en'])
     self.assertNotIn('English question/response translations incomplete; source Chinese verified.',d['qa']['warnings'])
     self.assertFalse(d['qa']['errors'])
     self.assertEqual(d['codebooks'],{})
     if wid.endswith('GSHS2021') or wid.endswith('hpa_gytsgshs112_2'):
      key='Q4' if wid.endswith('GSHS2021') else 'B08'
      f=next(f for f in d['fields'] if f['name_en']==key)
      self.assertIn('公分',f['name_zh']);self.assertEqual(f['description_zh'],'單位：公尺')
      self.assertIn('confirm the stored unit',f['description_en'])
     pairs.setdefault(wid,[]).append(d)
  self.assertEqual(set(pairs),set(expected))
  for ds in pairs.values():
   self.assertEqual(len(ds),2);self.assertEqual(ds[0]['fields'],ds[1]['fields'])
  smoking=pairs['wave_ROC110_AD2021_GYTS2021'][0]
  combined=pairs['wave_ROC112_AD2023_hpa_gytsgshs112_2'][0]
  self.assertNotEqual(next(f['name_zh'] for f in smoking['fields'] if f['name_en']=='B08'),next(f['name_zh'] for f in combined['fields'] if f['name_en']=='B08'))
 def test_scoped_cache(self):
  def key(s):return hashlib.sha1(s.encode('utf-8')).hexdigest()[:16]
  shared={key('縣市代號'):'unrelated translation',key('白斑'):'unrelated translation'}
  c=cache_for_manual(shared,'Society20')
  self.assertEqual(c[key('縣市代號')],'City/county code')
  self.assertEqual(c[key('白斑')],'unrelated translation')
  self.assertEqual(cache_for_manual(shared,'Society17'),shared)
  self.assertEqual(cache_for_manual(shared,'Health01'),shared)
  for p in (ROOT/'extracted'/'Society20').glob('*.json'):
   d=load(p)
   for f in d['fields']:
    self.assertEqual(c[key(f['name_zh'])],f['name_zh_en'])
    if f['description_zh'].strip():self.assertEqual(c[key(f['description_zh'])],f['description_en'])
   for z,e in [('data_description_zh','data_description_en'),('notes_zh','notes_en'),('primary_keys_raw','primary_keys_en'),('name_zh','name_zh_en')]:
    self.assertEqual(c[key(d[z])],d[e])
 def test_stable_names(self):
  for name,wid in [
   ('110年青少年健康行為調查使用手冊','wave_ROC110_AD2021_GSHS2021'),
   ('110年青少年吸菸行為調查使用手冊','wave_ROC110_AD2021_GYTS2021'),
   ('112年青少年吸菸暨健康行為調查檔','wave_ROC112_AD2023_hpa_gytsgshs112_2')]:
   for suffix in ('_20261124','(20250624起適用)_20261124','_20281231'):
    self.assertEqual(derive_wave_id('資料庫使用手冊Society20_'+name+suffix,'Society20')[0],wid)
  self.assertEqual(derive_wave_id('Society10_110年國民健康訪問調查','Society10')[0],'wave_ROC110_AD2021')
  for stem in ('資料庫使用手冊Society20_114年青少年吸菸暨健康行為調查檔_20281231', '資料庫使用手冊Society20_110年青少年健康行為調查使用手冊（20250624起適用）_20261124', '資料庫使用手冊Society20_110年青少年健康行為調查使用手冊_20261124 '):
   with self.subTest(stem=stem),self.assertRaisesRegex(ValueError,'Unreviewed Society20 PDF identity'):
    derive_wave_id(stem,'Society20')
if __name__=='__main__':unittest.main()
