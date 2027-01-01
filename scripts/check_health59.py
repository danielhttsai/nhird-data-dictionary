"""Regression for the reviewed Health59 ZIP members and table-scoped fields.

Does not query patient data or execute an external translation service.
"""
import hashlib
import io
import json
import re
import unittest
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import pdfplumber
from translation_overrides import cache_for_manual

ROOT = Path(__file__).resolve().parent.parent
PRE, GENE = "H_BHP_GD_PRE", "H_BHP_GD_GENE"
def load(p):
    return json.loads(p.read_text(encoding="utf-8"))
def norm(s):
    return re.sub(r"\s+", "", str(s or ""))
def sha(b):
    return hashlib.sha256(b).hexdigest()
def read_member(z, name):
    matches = [p for p in z.namelist() if p.endswith("/" + name)]
    assert len(matches) == 1, matches
    return z.read(matches[0])
def grids(b):
    with pdfplumber.open(io.BytesIO(b)) as pdf:
        return [p.extract_tables() for p in pdf.pages]

class Health59Source(unittest.TestCase):
    def test_both_editions(self):
        b = load(ROOT / "appendices/Health59/common.json")
        manifest = load(ROOT / "manifest.json")
        cache = cache_for_manual({}, "Health59")
        for ed, e in b["editions"].items():
            with self.subTest(edition=ed):
                parent = next(v for v in manifest["versions"] if v["code"] == "Health59" and v["version_id"] == ed)
                archive = (ROOT / "raw_pdfs" / parent["local_filename"]).read_bytes()
                self.assertEqual(sha(archive), e["zip_sha256"])
                self.assertEqual(parent["sha256"], e["zip_sha256"])
                manual = next(v for v in manifest["versions"] if v["code"] == "Health59" and v["version_id"] == e["manual_version_id"])
                appendix = next(v for v in manifest["versions"] if v["code"] == "Health59" and v["version_id"] == e["appendix_version_id"])
                d = next(load(p) for p in (ROOT / "extracted/Health59").glob(ed + "__wave_資料庫使用手冊*.json"))
                supplement = next(load(p) for p in (ROOT / "extracted/Health59").glob(ed + "__wave_Health59_適應症代碼對照.json"))
                with ZipFile(io.BytesIO(archive)) as z:
                    pm = read_member(z, d["source_pdf"])
                    pa = read_member(z, supplement["source_pdf"])
                self.assertEqual(sha(pm), manual["sha256"])
                self.assertEqual(sha(pm), d["pdf_sha256"])
                self.assertEqual(sha(pm), e["manual_sha256"])
                self.assertEqual(sha(pa), appendix["sha256"])
                self.assertEqual(sha(pa), e["appendix_sha256"])
                self.assertEqual(grids(pa), b["raw_grids"])
                self.assertEqual(supplement["fields"], [])
                g = grids(pm)
                self.assertEqual(len(g), 4)
                self.assertEqual(norm(g[0][0][2][5]), "24(產前)17(遺傳)")
                self.assertEqual(d["field_count_declared"], 41)
                self.assertEqual(d["field_count_parts"], [24, 17])
                self.assertEqual(norm(d["notes_zh"]), norm(g[0][0][6][3]))
                self.assertEqual(norm(d["primary_keys_raw"]), norm(g[0][0][7][3]))
                src=[]
                for page in (2,3,4):
                    table=PRE if page<4 else GENE
                    for r in g[page-1][0]:
                        if re.fullmatch(r"\d+\.", r[0] or ""):
                            # Two PDF text-layer glyphs are invisible in the actual printed page.
                            name={"1身分證字號":"身分證字號","2身份證字號性別":"身份證字號性別"}.get(norm(r[3]),norm(r[3]))
                            src.append([table,int(r[0][:-1]),name,r[4],r[5],int(r[6]),norm(r[7]),[page]])
                        elif ed!="legacy" and page==3 and r[3]=="" and r[7] and src[-1][3]=="FOLLOW_R":
                            src[-1][6]+=norm(r[7]);src[-1][7].append(page)
                self.assertEqual(len(src),41)
                self.assertEqual(len(d["fields"]),41)
                self.assertEqual(Counter(f["table"] for f in d["fields"]),{PRE:24,GENE:17})
                keys=set()
                for r,f in zip(src,d["fields"]):
                    self.assertEqual(r,[f["table"],f["seq"],f["name_zh"],f["name_en"],f["type"],f["length"],norm(f["description_zh"]),f["source_pages"]])
                    key=f["table"]+"."+f["name_en"];self.assertNotIn(key,keys);keys.add(key)
                    self.assertTrue(f["name_zh_en"])
                    self.assertEqual(bool(f["description_zh"]),bool(f["description_en"]))
                    for a,c in (("name_zh","name_zh_en"),("description_zh","description_en")):
                        if f[a]:
                            self.assertEqual(cache[hashlib.sha1(f[a].encode()).hexdigest()[:16]],f[c])
                self.assertEqual(sum(not f["description_zh"] for f in d["fields"]),9)
                self.assertEqual(sum(bool(f["description_en"]) for f in d["fields"]),32)
                self.assertEqual([x["field_count_declared"] for x in d["tables"]],[24,17])
                self.assertEqual([x["fields_parsed"] for x in d["tables"]],[24,17])
                fields={f["table"]+"."+f["name_en"]:f for f in d["fields"]}
                f=fields[PRE+".FOLLOW_R"]
                self.assertEqual(re.findall(r"^([0-9]+(?:-[0-9]+)?)_",f["description_zh"],re.M),["1-1","1-2","2","3","4","5-1","5-2","5-3","5-4","6","7"])
                self.assertEqual(re.findall(r"^([0-9]+(?:-[0-9]+)?):",f["description_en"],re.M),["1-1","1-2","2","3","4","5-1","5-2","5-3","5-4","6","7"])
                self.assertEqual(fields[PRE+".AGE"]["seq"],5 if ed=="legacy" else 3)
                self.assertEqual(fields[GENE+".AGE"]["length"],3 if ed=="legacy" else 5)
                expected=[PRE+".CONDITION",GENE+(".CONDITION" if ed=="legacy" else ".CIL2")]
                self.assertEqual(list(d["codebooks"]),expected)
                if ed!="legacy":
                    self.assertEqual(fields[PRE+".CIL2"]["length"],10)
                    self.assertEqual(fields[PRE+".CIL2"]["name_zh"],"檢驗結果")
                    self.assertNotIn(PRE+".CIL2",d["codebooks"])
                    self.assertEqual(fields[GENE+".CIL2"]["length"],20)
                    self.assertEqual(fields[GENE+".CIL2"]["name_zh"],"適應症代碼")
                coded=[]
                table=PRE
                for page,tables in enumerate(b["raw_grids"],1):
                    for rownum,r in enumerate(tables[0],1):
                        if r[0]=="遺傳性疾病檢查":table=GENE
                        if re.fullmatch(r"[0-9][0-9A-Z](?:-[A-Z])?",r[0] or ""):
                            coded.append([table,r[0],r[1],r[2],page,rownum])
                self.assertEqual(len(coded),108)
                allentries=[]
                for table, key, N, V in zip((PRE,GENE),expected,(72,36),(8,6)):
                    entries=b["entries"][table]
                    self.assertEqual(entries,d["codebooks"][key]["entries"])
                    self.assertEqual(len(entries),N)
                    self.assertEqual(sum(x["explanation_required"] for x in entries),V)
                    self.assertEqual(d["codebooks"][key]["grid"]["rows"],[[x["code"],x["label_zh"],x["flag_printed"]] for x in entries])
                    for x in entries:
                        self.assertTrue(x["label_en"])
                        self.assertEqual(x["explanation_required"],x["flag_printed"]=="V")
                        self.assertEqual(cache[hashlib.sha1(x["label_zh"].encode()).hexdigest()[:16]],x["label_en"])
                        allentries.append([table,x["code"],x["label_zh"],x["flag_printed"],x["pdf_page"],x["grid_row"]])
                self.assertEqual(coded,allentries)
                by={x["code"]:x for v in b["entries"].values() for x in v}
                self.assertEqual(len(by),108)
                self.assertIn("Huntington",by["17-E"]["label_en"])
                self.assertIn("Angelman",by["17-F"]["label_en"])
                self.assertIn("Huntington",by["18-G"]["label_en"])
                self.assertIn("Angelman",by["18-H"]["label_en"])
                self.assertIn("Angelman",by["28-G"]["label_en"])
                self.assertIn("Ange",by["28-G"]["label_zh"])
                self.assertTrue(all(by[k]["section"].startswith("Standalone entries") for k in ("21","22","25","26")))
                self.assertEqual(by["25"]["flag_printed"],"V")

if __name__ == "__main__":
    unittest.main()
