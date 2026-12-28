// Health55 source codebook: two reviewed editions, exact source/field/appendix signatures.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
const source={legacy:'b3974f229a9b622d0cb81dfdb423034494fe159ef8cd7565e19a7be0ed48939e','post-20250624':'05e5aef2b1430268b5e04b7a8fdfc6540125c0b956089e59db05a4bf8364f4d1'};
const signatures={legacy:'bbb16908d9c9e30d97b04f8ef9d7f31be75a73079bee592f920f701f32e9cc3e','post-20250624':'fc82ae12e98740b48adc87f2b624bedbd5df558476fb570ddde2dc7db99f2cd8'};
const approved='4a60750477147dc67dac7cdb6324063d3a5be674e3bc697939890b1c9e286e7d';
const bundle='Health55_common.json';
const names={legacy:'Health55_legacy.html','post-20250624':'Health55_post.html'};
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const bi=(zh,en)=>'<span lang="zh-Hant">'+esc(zh)+'</span><span lang="en">'+esc(en)+'</span>';
const annotation={
  legacy:{
    zh:'手冊第2頁主鍵敘述使用 FOBT_SER、CONFIRM_SER，而實際欄位表印 FOBT_SEQ、CONF_SEQ。兩者均照原文保留，不建立未經來源證實的別名或連結規則。PLUG_PLACE 明列「112年無」，不是「112年起無」。',
    en:'Page 2 describes FOBT_SER and CONFIRM_SER, while the actual field tables print FOBT_SEQ and CONF_SEQ. Both are retained as printed; no unverified alias or linkage rule is asserted. PLUG_PLACE states no data in ROC 112 (2023), not from 2023 onward.'
  },
  'post-20250624':{
    zh:'手冊第2頁列欄位19、20、23、24及代碼 PLUGSIZE、PLUGPLACE、REPORT、REPORTAA；實際欄位表的對應印刷代碼分別位於序號15、16、19、20。兩處照錄，不推定手冊敘述的序號對應或實體欄位歷史。PLUGPLACE 第6頁續至第7頁，印「112年起無」；POLYP 第8頁續至第9頁。LIVINGAREA、REGAREA 欄位說明均指向譯碼，故連至原附錄標題 LIVING、REG 的共用碼表；這不是欄名別名。',
    en:'Page 2 prints field numbers 19, 20, 23 and 24 with codes PLUGSIZE, PLUGPLACE, REPORT and REPORTAA; the actual tables print those codes at sequence numbers 15, 16, 19 and 20 respectively. Both are retained as printed; the narrative ordinal mapping and physical schema history are not inferred. PLUGPLACE continues from p. 6 onto p. 7 and states no data from ROC 112 (2023) onward; POLYP continues from p. 8 onto p. 9. The LIVINGAREA and REGAREA field descriptions refer to the codebook; their detail pages link to the common table headed LIVING and REG, respectively. These are codebook references, not field aliases.'
  }
};
export function clearHealth55Appendix(out){
 for(const f of [bundle,...Object.values(names)])fs.rmSync(path.join(out,'appendices',f),{force:true});
}
export function prepareHealth55Appendix(root,out,code,v,ex){
 if(code!=='Health55'||!Object.hasOwn(source,v.version_id))return null;
 const ed=v.version_id;
 if(!ex||v.sha256!==source[ed]||ex.pdf_sha256!==source[ed]||hash(fs.readFileSync(path.join(root,'raw_pdfs',v.local_filename)))!==source[ed])throw Error('Health55 source SHA changed; review before publishing.');
 const keys=['fields','codebooks','data_description_zh','data_description_en','notes_zh','notes_en','primary_keys_raw','primary_keys_en'];
 if(hash(JSON.stringify(Object.fromEntries(keys.map(k=>[k,ex[k]]))))!==signatures[ed])throw Error('Health55 field/codebook/notes signatures changed; review before publishing.');
 const bytes=fs.readFileSync(path.join(root,'appendices','Health55','common.json'));
 if(hash(bytes)!==approved)throw Error('Health55 reviewed appendix SHA changed; review before publishing.');
 const d=JSON.parse(bytes);
 const rows=d.entries;
 if(!Object.entries(source).every(([k,h])=>d.source_sha256[k]===h)||rows.length!==379||new Set(rows.map(r=>r.code)).size!==379||rows.some(r=>!/^\d{4}$/.test(r.code)||!r.label_zh||!r.label_en)||!['LIVING','REG'].every(k=>ex.codebooks[k].entries.length===379&&ex.codebooks[k].entries.every((r,i)=>['code','label_zh','label_en','pdf_page','grid_row','grid_column_pair'].every(key=>r[key]===rows[i][key]))))throw Error('Health55 appendix coverage mismatch.');
 const dir=path.join(out,'appendices');fs.mkdirSync(dir,{recursive:true});
 fs.writeFileSync(path.join(dir,bundle),JSON.stringify(d));
 const a=annotation[ed];
 const html='<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Health55 — Common appendix / 共用附錄</title><style>body{font:16px/1.5 system-ui,sans-serif;color:#1e293b;background:#f8fafc;margin:0}main{max-width:76rem;margin:auto;padding:24px}a{color:#075985}.note{background:#fffbeb;padding:12px;margin:12px 0}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;background:white}th,td{border:1px solid #cbd5e1;padding:8px;text-align:left;vertical-align:top}th{background:#e2e8f0}span[lang]{display:block;white-space:pre-wrap}span[lang=en]{color:#334155}small{overflow-wrap:anywhere}</style></head><body><main>'+
 '<a href="../../file/Health55/?v='+esc(encodeURIComponent(ed))+'">← Health55 field dictionary / 欄位字典</a><h1>Health55 Colorectal Cancer Screening — Common appendix / 大腸癌篩檢共用附錄</h1>'+
 '<p>'+esc(v.version_label)+' · 379 bilingual locality codes / 379 筆雙語地區代碼</p><div class="note">'+bi(a.zh,a.en)+'</div>'+
 '<div class="note">'+bi(d.editorial_notes.zh,d.editorial_notes.en)+'</div>'+
 '<p>本頁反映手冊所載篩檢與資料說明，不是現行臨床篩檢指引或資料可申請性的確認。 / This is documentation of the manual, not current clinical screening guidance or confirmation of data availability.</p>'+
 '<p><a href="'+bundle+'" download>Structured JSON and source grids / 結構化 JSON 與原始表格</a> · <a href="'+esc(v.pdf_url)+'">Original MOHW PDF / 衛福部原始檔</a> · <a href="'+esc(d.geographic_name_source.dataset_page)+'">English locality name source / 英文地名參考</a></p><p>特殊後綴與歷史名稱的英文補註為編譯，非郵政資料原文；結構化 JSON 分開保存原手冊地名、郵政名稱及編譯標記。 / English modifiers and historical-name labels are editorial translations, not claimed as postal source wording. The JSON separately records the manual label, postal base name and translation category.</p><small>Manual SHA-256: '+esc(v.sha256)+'</small>'+
 '<h2>'+esc(d.heading_zh)+' / '+esc(d.heading_en)+'</h2><div class="table-wrap"><table><thead><tr><th scope="col">Code / 代碼</th><th scope="col">Locality / 地名</th><th scope="col">PDF page / 頁</th></tr></thead><tbody>'+
 rows.map(r=>'<tr><td>'+esc(r.code)+'</td><td>'+bi(r.label_zh,r.label_en)+'</td><td>'+esc(r.pdf_page)+'<small> (row '+esc(r.grid_row)+', pair '+esc(r.grid_column_pair)+')</small></td></tr>').join('')+'</tbody></table></div></main></body></html>';
 fs.writeFileSync(path.join(dir,names[ed]),html);
 return names[ed];
}
