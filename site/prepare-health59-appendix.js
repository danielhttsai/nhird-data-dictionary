// Health59: reviewed member documents within two exact MOHW ZIP archives.
// One bilingual indication cross-reference is shared byte-for-byte by the two editions.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
const PRE='H_BHP_GD_PRE', GENE='H_BHP_GD_GENE';
const BUNDLE='Health59_common.json', HTML='Health59_common.html';
const hash=b=>createHash('sha256').update(b).digest('hex');
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const expected={
  "legacy": {
    "zip_sha256": "4dfed7bcdf8fec27c15a54265759b22cb7a7ef67b9a9b55d79ce609ab465fc6f",
    "manual_sha256": "2094206c071991a0c1a8dab5f66ddeaed812ea37aa0975ee5f9826e904674f8d",
    "appendix_sha256": "698dd58d0b77523a07d68f2e533e23d1f956a4a74373654324f49ddaea8fa8b6",
    "archive_url": "https://www.mohw.gov.tw/dl-29045-1341e571-62f9-4532-9b35-730ec3376115.html",
    "manual_version_id": "legacy__wave_資料庫使用手冊Health59_遺傳疾病資料庫",
    "appendix_version_id": "legacy__wave_Health59_適應症代碼對照",
    "signature": "12ba89142239bcca24119b51e38cf93ad41727c1675eb4c540b5f78b2f9bae34",
    "archive": "Health59_legacy.zip"
  },
  "post-20250624": {
    "zip_sha256": "0a93ed3afc89cb95ad11e43a037d01cf2e5ffac7ac1d7193269d5948c80bb200",
    "manual_sha256": "825dc935fd8f6c30dc0ac291bffd5f5c4ca4c9ac58cc048dceaf490ea8a3bf54",
    "appendix_sha256": "698dd58d0b77523a07d68f2e533e23d1f956a4a74373654324f49ddaea8fa8b6",
    "archive_url": "https://www.mohw.gov.tw/dl-100535-21917706-201a-4d14-ad93-ced138b6402f.html",
    "manual_version_id": "post-20250624__wave_資料庫使用手冊Health59_遺傳疾病資料庫_20250624起適用_",
    "appendix_version_id": "post-20250624__wave_Health59_適應症代碼對照",
    "signature": "802d8f498c4f4f9ab873d209865ae44221d3508aeab0cb4ba306d13720a51f33",
    "archive": "Health59_post-20250624.zip"
  }
};
const bundleSHA='952adce7b05e41d5211488b1c2e67d6f16fe9fc53399af6ce67683064cb1360e';
const signatureKeys=['fields','codebooks','tables','field_count_declared','field_count_parts','notes_zh','notes_en','primary_keys_raw','primary_keys_en'];
const signature=ex=>hash(JSON.stringify(Object.fromEntries(signatureKeys.map(k=>[k,ex[k]]))));
export function clearHealth59Appendix(out){
  for(const name of [BUNDLE,HTML])fs.rmSync(path.join(out,'appendices',name),{force:true});
}
function requireReview(msg){throw Error('Health59 '+msg+'; review source before publishing.');}
const refs=(ed)=>[PRE+'.CONDITION',GENE+'.'+(ed==='legacy'?'CONDITION':'CIL2')];
function checkFields(ex,ed,bundle){
  if(!ex||signature(ex)!==expected[ed].signature||ex.field_count_declared!==41||JSON.stringify(ex.field_count_parts)!=='[24,17]')requireReview('field/table signature changed');
  if(ex.tables.length!==2 || ex.fields.length!==41 || new Set(ex.fields.map(f=>f.table+'.'+f.name_en)).size!==41)requireReview('field count or key mismatch');
  for(const [t,N] of [[PRE,24],[GENE,17]]){
    const tab=ex.tables.find(x=>x.code_short===t), rows=ex.fields.filter(x=>x.table===t);
    if(!tab||tab.fields_parsed!==N||tab.field_count_declared!==N||rows.length!==N||rows.some((f,i)=>f.seq!==i+1||!f.name_zh_en||Boolean(f.description_zh)!==Boolean(f.description_en)))requireReview('table identity or translation coverage mismatch');
  }
  const keys=refs(ed);
  if(Object.keys(ex.codebooks).length!==2||keys.some((k,i)=>!ex.fields.some(f=>f.table+'.'+f.name_en===k)||JSON.stringify(ex.codebooks[k]?.entries)!==JSON.stringify(bundle.entries[i===0?PRE:GENE])))requireReview('indication reference scope mismatch');
  if(ed!=='legacy' && (ex.codebooks[PRE+'.CIL2']||ex.fields.find(f=>f.table===PRE&&f.name_en==='CIL2')?.length!==10||ex.fields.find(f=>f.table===GENE&&f.name_en==='CIL2')?.length!==20))requireReview('CIL2 collision');
}
function render(data){
  const editionLinks=Object.entries(data.editions).map(([ed,v])=>'<li><strong>'+esc(ed==='legacy'?'Legacy / 舊版':'2025/06/24 起適用')+'</strong> · <a href="'+esc(v.archive_url)+'">官方 ZIP / Original ZIP</a> · <a href="../../file/Health59/?v='+encodeURIComponent(v.manual_version_id)+'&amp;t='+PRE+'">產前檢測 / Prenatal</a> · <a href="../../file/Health59/?v='+encodeURIComponent(v.manual_version_id)+'&amp;t='+GENE+'">遺傳檢測 / Hereditary</a><br><small>Manual SHA-256: '+esc(v.manual_sha256)+'</small></li>').join('');
  const sections=[[PRE,'產前遺傳診斷 / Prenatal genetic diagnosis'],[GENE,'遺傳性疾病檢查 / Hereditary disease testing']].map(([key,title])=>{
    let prev='';
    const rows=data.entries[key].map(e=>{let heading='';if(e.section&&e.section!==prev){heading='<tr class="group"><th colspan="5">'+esc(e.section)+'</th></tr>';prev=e.section;}
      return heading+'<tr><td>'+esc(e.code)+'</td><td lang="zh-Hant">'+esc(e.label_zh)+'</td><td lang="en">'+esc(e.label_en)+'</td><td>'+esc(e.flag_printed||'—')+'</td><td>'+esc(e.pdf_page)+' · '+esc(e.grid_row)+'</td></tr>';}).join('');
    return '<section><h2>'+esc(title)+' · '+data.entries[key].length+' rows</h2><table><thead><tr><th>Code</th><th>原表 Printed label</th><th>English translation</th><th>說明必填</th><th>Page · grid row</th></tr></thead><tbody>'+rows+'</tbody></table></section>';
  }).join('');
  return '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Health59 適應症及代碼對照表</title><style>body{font:16px system-ui,sans-serif;color:#172033;max-width:1100px;margin:2rem auto;padding:0 1rem;line-height:1.5}h1,h2{line-height:1.2}a{color:#075985}table{width:100%;border-collapse:collapse;font-size:14px}td,th{border:1px solid #ddd;padding:.5rem;text-align:left;vertical-align:top}.group{background:#eef3f7}small{overflow-wrap:anywhere}.note{background:#fffbeb;padding:.8rem}section{margin-top:2rem}@media(max-width:650px){section{overflow-x:auto}table{min-width:650px}}</style></head><body><main><h1>Health59 適應症及代碼對照表<br>Indication code cross-reference</h1><p>共用附錄 · 108 筆原表代碼列（產前 72、遺傳 36）；兩版壓縮檔之原附錄 PDF 位元組相同。 / Shared appendix: 108 printed coded rows (72 prenatal, 36 hereditary); identical appendix PDF in both archives.</p><ul>'+editionLinks+'</ul><p><a href="'+BUNDLE+'" download>Structured JSON / 原始格線與結構化資料</a></p><small>Appendix member SHA-256: '+esc(data.editions.legacy.appendix_sha256)+'</small><p class="note">V = 說明為必填；空白未標 V，不推定其他必填規則。保留原表父層代碼，不推定所有代碼可直接選填。原表中英文拼寫、截斷及舊稱保留在 Printed label；英文欄為依中文編譯。15 原父層標題指平衡性染色體重編，15-B/D 子代碼印非平衡性，均照錄；不推定臨床分類關係。 / V marks a mandatory explanation; blank is not an inferred rule. Parent rows are retained as printed, not confirmed selectable codes. Printed label preserves source English typos, truncation and historical terminology; the English column is an editorial translation from the Chinese. Code 15 prints balanced rearrangement while subordinate rows 15-B/D print unbalanced; both are retained without inferring clinical scope.</p><p class="note">兩版皆 24 產前欄＋17 遺傳欄；新版 PRE.CIL2 為檢驗結果，GENE.CIL2 為適應症代碼，僅後者連至遺傳適應症譯碼。 / Both editions have 24 prenatal and 17 hereditary fields. In the later edition PRE.CIL2 is a test result, GENE.CIL2 an indication code; only GENE.CIL2 links to the hereditary section. This describes the printed manual, not availability or uniqueness of actual records.</p>'+sections+'</main></body></html>';
}
export function prepareHealth59Appendix(root,out,code,v,ex){
  if(code!=='Health59')return null;
  const ed=Object.keys(expected).find(k=>v.version_id===expected[k].manual_version_id||v.version_id===expected[k].appendix_version_id);
  if(!ed)return null;
  const e=expected[ed], raw=fs.readFileSync(path.join(root,'appendices','Health59','common.json'));
  if(hash(raw)!==bundleSHA)requireReview('shared appendix signature changed');
  const data=JSON.parse(raw), info=data.editions[ed];
  if(info.zip_sha256!==e.zip_sha256||info.manual_sha256!==e.manual_sha256||info.appendix_sha256!==e.appendix_sha256||hash(fs.readFileSync(path.join(root,'raw_pdfs',e.archive)))!==e.zip_sha256)requireReview('archive/member identity mismatch');
  const isManual=v.version_id===e.manual_version_id, memberSHA=isManual?e.manual_sha256:e.appendix_sha256;
  if(!ex||v.sha256!==memberSHA||ex.pdf_sha256!==memberSHA)requireReview('member SHA changed');
  if(isManual)checkFields(ex,ed,data);else if(ex.fields.length!==0)requireReview('appendix is not a variable list');
  if(data.entries[PRE].length!==72||data.entries[GENE].length!==36||data.entries[PRE].filter(x=>x.explanation_required).length!==8||data.entries[GENE].filter(x=>x.explanation_required).length!==6)requireReview('code/flag coverage mismatch');
  const dir=path.join(out,'appendices');fs.mkdirSync(dir,{recursive:true});fs.writeFileSync(path.join(dir,BUNDLE),raw);fs.writeFileSync(path.join(dir,HTML),render(data));
  return HTML;
}
