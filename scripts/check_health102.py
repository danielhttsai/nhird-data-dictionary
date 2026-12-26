"""Source-pinned Health102 completeness regression (no network)."""
import copy, json, hashlib, unittest
from pathlib import Path
from completeness_check import check
ROOT=Path(__file__).resolve().parent.parent
class Health102(unittest.TestCase):
    def test_verified_pair(self):
        manifest=json.loads((ROOT/'manifest.json').read_text())
        versions=[x for x in manifest['versions'] if x['code']=='Health102']
        self.assertEqual({x['version_id'] for x in versions},{'legacy','post-20250624'})
        for v in versions:
            d=json.loads((ROOT/'extracted/Health102'/(v['version_id']+'.json')).read_text())
            self.assertEqual(hashlib.sha256((ROOT/'raw_pdfs'/v['local_filename']).read_bytes()).hexdigest(),v['sha256'])
            self.assertEqual(d['pdf_sha256'],v['sha256'])
            self.assertEqual(check(d),[])
            self.assertEqual([t['record_count_raw'] for t in d['tables']],['2,629萬2,415筆','887萬1,744筆'])
            self.assertEqual([t['file_size_raw'].replace(' ','') for t in d['tables']],['7GB','365MB'])
            self.assertEqual([x['description_zh'] for x in d['fields'] if x['name_en']=='BIRTH_YM'],['YYYY-MM','MM/ YYYY'])
            for modify in ('missing','width','blank','code','metadata','sha','reorder'):
                q=copy.deepcopy(d)
                if modify=='missing':q['fields'].pop()
                elif modify=='width':q['fields'][0]['length']=99
                elif modify=='blank':q['fields'][0]['description_en']=''
                elif modify=='code':next(iter(q['codebooks'].values()))['entries'].pop()
                elif modify=='metadata':q['data_description_en']=''
                elif modify=='sha':q['pdf_sha256']='0'*64
                else:q['fields'][-1]['seq']=99
                self.assertIn('health102_source',{k for k,_ in check(q)},modify)
if __name__=='__main__':unittest.main()
