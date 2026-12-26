"""Regression audit of source-pinned legacy/post SEBAS documentation (no downloads)."""
from pathlib import Path
import hashlib,io,json,re,unittest,zipfile,xml.etree.ElementTree as E
from process_zips import derive_wave_id
ROOT=Path(__file__).resolve().parent.parent
def load(p):return json.loads(p.read_text(encoding='utf8'))
def sha(b):return hashlib.sha256(b).hexdigest()
def text(v):return str(v or '')
NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
def exact_xlsx_rows(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        shared=E.fromstring(z.read('xl/sharedStrings.xml'))
        strings=[''.join(t.text or '' for t in si.findall('.//s:t',NS)) for si in shared.findall('s:si',NS)]
        table=E.fromstring(z.read('xl/worksheets/sheet1.xml'))
        rows={}
        for r in table.findall('.//s:sheetData/s:row',NS):
            items={}
            for c in r.findall('s:c',NS):
                val=c.find('s:v',NS)
                if val is None or val.text is None:continue
                x=val.text
                if c.attrib.get('t')=='s':x=strings[int(x)]
                elif c.attrib.get('t') not in ('str','e','b'):x=int(x) if re.fullmatch(r'-?\d+',x) else float(x)
                items[c.attrib['r']]=x
            rows[int(r.attrib['r'])]=items
        return rows
class SEBAS(unittest.TestCase):
 def test_sources_and_fields(self):
    m=load(ROOT/'manifest.json');versions=[v for v in m['versions'] if v['code']=='Society12-1']
    self.assertEqual(len(versions),22);self.assertEqual(len({v['version_id'] for v in versions}),22)
    b=load(ROOT/'appendices/Society12-1/SEBAS.json')
    wave_fields={}
    for ver,ed in [('legacy','legacy'),('post-20250624','post')]:
      items=[v for v in versions if v['version_id']==ver or v.get('parent_zip_version')==ver]
      self.assertEqual(len(items),11)
      parent=next(v for v in items if v['file_type']=='zip')
      data=(ROOT/'raw_pdfs'/parent['local_filename']).read_bytes();self.assertEqual(sha(data),parent['sha256']);self.assertEqual(parent['sha256'],b['edition_sources'][ed]['parent_sha256'])
      with zipfile.ZipFile(io.BytesIO(data)) as z:
       members=b['edition_sources'][ed]['members'];self.assertEqual(len(members),14)
       for mem in members:
        self.assertNotIn('~$',mem['archive_path']);self.assertEqual(sha(z.read(mem['archive_path'])),mem['sha256'])
       for v in items:
        if v is parent:continue
        d=load(ROOT/'extracted/Society12-1'/f"{v['version_id']}.json")
        source=z.read(v['archive_member_path']);self.assertEqual(sha(source),v['sha256']);self.assertEqual(d['source_parent_sha256'],parent['sha256'])
        if v['file_type']=='pdf':
         self.assertEqual(d['fields'],[]);self.assertEqual(d['pdf_sha256'],v['sha256'])
         p=Path(v['archive_member_path']);wid,_=derive_wave_id(p.stem,'Society12-1',p.parent.name,ver)
         self.assertEqual(v['version_id'],ver+'__'+wid)
         continue
        y=d['survey_year'];n={2000:680,2006:1007}[y];self.assertEqual(len(d['fields']),n)
        self.assertEqual(d['source_excel_sha256'],v['sha256'])
        xml=exact_xlsx_rows(source)
        for f in d['fields']:
         k=f['source_excel_row'];raw={c['cell']:c['raw'] for c in f['source_excel_cells']}
         actual=xml[k]
         self.assertEqual({a:x for a,x in actual.items() if x!=''},{a:x for a,x in raw.items() if x!=''})
         self.assertEqual(f['name_en'],actual['B'+str(k)]);self.assertNotEqual(f['name_en'],'CID')
         self.assertTrue(f['description_en']);self.assertEqual(bool(f['value_labels']),bool(f['value_labels_en']))
         self.assertEqual(bool(f['supplementary_zh']),bool(f['supplementary_en']))
        self.assertEqual([f['seq'] for f in d['fields']],list(range(1,n+1)))
        if y in wave_fields:self.assertEqual(wave_fields[y],d['fields'])
        wave_fields[y]=d['fields']
       # Direct DOCX XML structure is independent of python-docx extraction.
       mem=next(x for x in members if x['relative_path']==b['coding_principles']['path'])
       with zipfile.ZipFile(io.BytesIO(z.read(mem['archive_path']))) as word:
        doc=E.fromstring(word.read('word/document.xml'))
        tables=doc.findall('w:body/w:tbl',NS)
        blocks=[x for x in b['coding_principles']['blocks'] if 'rows' in x]
        self.assertEqual(len(tables),8);self.assertEqual(len(blocks),8)
        for table,block in zip(tables,blocks):
         rr=table.findall('w:tr',NS);self.assertEqual(len(rr),len(block['rows']))
         for row,parsed in zip(rr,block['rows']):
          cells=row.findall('w:tc',NS);self.assertEqual(len(cells),len(parsed['cells']))
          for cell,c in zip(cells,parsed['cells']):
           literal=''.join(t.text or '' for t in cell.findall('.//w:t',NS))
           self.assertEqual(re.sub(r'\s+','',literal),re.sub(r'\s+','',c['raw']))
           self.assertTrue(not c['raw'].strip() or c['english'].strip())
    self.assertEqual(len(b['laboratory_values']['sheet']['rows']),50)
    self.assertEqual(b['translation_unique_literals'],930);self.assertEqual(b['translation_occurrences'],1646)
    self.assertIn('833',b['source_cautions']['disease_codes'])
    self.assertEqual(len(wave_fields),2)
 def test_unknown_identity_rejected(self):
    with self.assertRaises(ValueError):derive_wave_id('12小時尿液、血液檢體收集問卷','Society12-1','西元2011年','legacy')
    with self.assertRaises(ValueError):derive_wave_id('未知','Society12-1','西元2000年(民國89年)','legacy')
if __name__=='__main__':unittest.main()
