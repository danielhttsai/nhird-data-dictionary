// Curated appendix for the two source-verified Society17 2017–2020 manuals.
// Not a field codebook: PSU and industry codes can vary by year.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import path from 'node:path';

const VERSIONS = new Map([
  ['legacy__wave_資料庫使用手冊Society17_國民營養健康調查_2017-2020_', 'legacy'],
  ['post-20250624__wave_資料庫使用手冊Society17_國民營養健康調查_2017-2020_', 'post'],
]);
const EXPECTED = {
  legacy: 'c4cb3cf04547a9900cda064ae2cbfcd3c0f04575e731efdbcf3dcb8c053719f9',
  post: '74c2612905e4d0b31afd95ccd3b2949a338ea20fffb1c694066e9f884a83ca3c',
};
const APPROVED_BUNDLE_SHA256 = 'd22b5eebb9d23fc435e0ec716457375686651af9ed859e35bed22fabe0b714a8';
const BUNDLE_FILE = 'Society17_2017-2020.json';
const EDITION_FILES = ['Society17_2017-2020_legacy.html', 'Society17_2017-2020_post.html'];
const COUNTS = { reserved: 2, county_strata: 37, psu: 160, industry: 91, occupation: 76, grain: 317, lab: 53, diet: 51, sampling_design: 0 };
const order = ['reserved','sampling_design','county_strata','psu','industry','occupation','grain','lab','diet'];
// All data, including printed punctuation, is escaped before inserting into HTML.
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const escapeAppendixText = esc;
const bi = (zh,en) => '<span lang="zh-Hant">'+esc(zh)+'</span><span lang="en">'+esc(en)+'</span>';
const both = (a,b) => bi(a,b);
const text = x=>esc(x);
const source = r=>text(r.pdf_page)+(r.continuation_pdf_page ? '–'+text(r.continuation_pdf_page) : '')+'<small>printed '+text(r.printed_page)+(r.continuation_pdf_page ? '–'+text(r.continuation_pdf_page-4):'')+'</small>';
const label = r=>both(r.label_zh,r.label_en);
const preceding = r=>both(r.preceding_printed_heading_zh,r.preceding_printed_heading_en);
const column = (title, render)=>({ title, render });
const schemas = {
  reserved: [column('Code / 代碼',r=>text(r.code)),column('Value / 值',label)],
  county_strata: [column('County or city / 縣市',r=>both(r.county_city_zh,r.county_city_en)),
    column('Stratum / 分層',r=>both(r.stratum_zh,r.stratum_en)),column('County districts / 縣市鄉鎮市區數',r=>text(r.county_district_count)),
    column('Districts in stratum / 層內鄉鎮市區數',r=>text(r.district_count)),column('Villages / 村里數',r=>text(r.village_count)),
    column('District names / 鄉鎮市區名稱',r=>r.districts_zh.map((v,i)=>'<div>'+both(v,r.districts_en[i])+'</div>').join(''))],
  psu: [column('Code / 代碼',r=>text(r.code)),column('Year (ROC / AD) / 年度',r=>text(r.visit_year_roc)+' / '+text(r.visit_year_ad)),
    column('County or city / 縣市',r=>both(r.county_city_zh,r.county_city_en)),column('District / 鄉鎮市區',r=>both(r.district_zh,r.district_en))],
  industry: [column('Code / 代碼',r=>text(r.code)),column('Industry / 行業',label),
    column('Description / 說明',r=>both(r.description_zh,r.description_en)),column('Preceding printed heading / 前一印刷標題',preceding),
    column('Applicable years (if specified) / 適用年份（有註明者）',r=>text(r.years_ad?.join(', ')||''))],
  occupation: [column('Code / 代碼',r=>text(r.code)),column('Occupation / 職位',label),
    column('Description / 說明',r=>both(r.description_zh,r.description_en)),column('Preceding printed heading / 前一印刷標題',preceding)],
  grain: [column('Code / 代碼',r=>text(r.code)),column('Food and portion / 食物及份量',label),
    column('Preceding printed heading / 前一印刷標題',preceding)],
  lab: [column('Test / 檢驗項目',r=>both(r.test_zh,r.test_en)),column('Specimen / 檢體種類',r=>both(r.specimen_zh,r.specimen_en)),
    column('Method / 檢驗方法',r=>both(r.method_zh,r.method_en)),column('Editorial caution / 編者提醒',r=>both(r.editor_note_zh,r.editor_note))],
  diet: [column('Category / 大類',r=>text(r.category_code)+both(r.category_zh,r.category_en)),
    column('Group / 小類',r=>text(r.group_code)+both(r.group_zh,r.group_en))],
};
const warn = {
 county_strata:'English names follow 2020 postal names. Original source names are unchanged; historical or discrepant suffixes documented in the JSON. / 英文依 2020 年郵政名稱，保留原手冊中文；年代或行政區字尾差異詳 JSON。',
 psu:'Use visit year + code, not code alone. Q1–Q4 recur in multiple years. / 請以年度＋代碼識別集區；Q1–Q4 跨年度重複。',
 industry:'Code 990 has different applicable years. No J heading is printed before 620–630. The preceding heading is a source-location marker, not a validated hierarchy. / 990 依年度區分；620–630 前未印 J 標題，不自行推斷分類階層。',
 occupation:'Do not invent unprinted grouping headings. / 不推定未印出的職位類別標題。',
 grain:'Preserve source code gaps and portion units. / 原手冊代碼缺號與份量單位照錄。',
 lab:'Preserve printed assay names and discrepancies; confirm exact analytes against actual laboratory variables. / 檢驗名稱與差異照錄，分析前須核對實際檢驗變項。',
};
function sectionHTML(key,s) {
  let body='';
  if (key==='sampling_design') {
    body='<article class="prose" lang="zh-Hant">'+esc(s.source_text_zh)+'</article><article class="prose" lang="en">'+esc(s.source_text_en)+'</article>';
  } else {
    const cols=[...schemas[key],column('PDF page / PDF 頁',source)];
    body='<div class="table-wrap"><table><caption class="sr-only">'+esc(s.title_en)+' / '+esc(s.title_zh)+'</caption><thead><tr>'+
      cols.map(x=>'<th scope="col">'+esc(x.title)+'</th>').join('')+'</tr></thead><tbody>'+
      s.entries.map(r=>'<tr data-entry="1">'+cols.map(x=>'<td>'+x.render(r)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
    if (s.groups?.length) body+='<details><summary>Printed headings / 原印標題 ('+s.groups.length+')</summary><ul>'+
        s.groups.map(g=>'<li>'+bi(g.label_zh,g.label_en)+' — PDF '+source(g)+'</li>').join('')+'</ul></details>';
  }
  return '<section id="'+esc(key)+'"><h2>'+esc(s.title_zh)+' / '+esc(s.title_en)+'</h2><p>PDF '+esc(s.pdf_pages.join(', '))+' · '+s.entries.length+' entries / 筆'+(key==='sampling_design'?' (narrative / 說明全文)':'')+'</p>'+
    (warn[key]?'<p class="note">'+esc(warn[key])+'</p>':'')+body+'</section>';
}
function pageHTML(data,v,edition){
  const ret='../../file/Society17/?v='+encodeURIComponent(v.version_id);
  const heading=edition==='legacy'?'Legacy / 舊適用版本':'Post-20250624 / 20250624 起適用';
  const html = '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Society17 2017–2020 — Appendix / 共用附錄</title><style>'+
  'body{font:16px/1.5 system-ui,sans-serif;color:#1e293b;margin:0;background:#f8fafc}main{max-width:80rem;margin:auto;padding:24px}a{color:#075985}h1,h2{line-height:1.2}section{background:#fff;border:1px solid #cbd5e1;border-radius:12px;padding:1rem;margin:1.25rem 0}nav ul{display:flex;flex-wrap:wrap;gap:0 1.8rem}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;table-layout:auto}th,td{border:1px solid #cbd5e1;padding:8px;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#e2e8f0;min-width:5rem}td span,td small,li span{display:block;white-space:pre-wrap}td span[lang=en]{color:#334155}td span[lang=zh-Hant]{font-weight:600}td div+div{border-top:1px dotted #cbd5e1;margin-top:5px;padding-top:5px}.prose{white-space:pre-wrap}.note{background:#fffbeb;padding:8px}.sr-only{position:absolute;clip:rect(0,0,0,0)}details{margin-top:1em}'+
  '</style></head><body><main><a href="'+esc(ret)+'">← Society17 field dictionary / 欄位字典</a><h1>Society17 2017–2020 — Common appendix / 共用附錄</h1><p>'+esc(heading)+' · '+esc(v.version_label||'')+'</p><p>787 structured entries and sampling design narrative / 787 筆結構化紀錄及抽樣設計全文</p>'+
  '<p>Chinese is retained from the source; English is editorial translation. / 中文保留原文，英文為編譯。 No automatic field-code mapping is asserted. / 未自行對應欄位與代碼表。</p>'+
  '<p><a href="Society17_2017-2020.json" download>Structured JSON / 結構化 JSON（含原文頁面）</a> · <a href="'+esc(v.pdf_url)+'">Original MOHW archive / 衛福部原始檔</a> · <a href="https://data.gov.tw/dataset/5949">English place names / 地名英文資料</a></p>'+
  '<small>Manual SHA-256: '+esc(v.sha256)+'</small><nav aria-label="Appendix contents / 附錄目錄"><ul>'+order.map(k=>'<li><a href="#'+k+'">'+esc(data.sections[k].title_zh)+' / '+esc(data.sections[k].title_en)+'</a></li>').join('')+'</ul></nav>'+
  order.map(k=>sectionHTML(k,data.sections[k])).join('')+'</main></body></html>';
  return html;
}
// Only these three known generated outputs are managed. Remove stale copies
// before generation; a failed generation stops npm build before Pages upload.
export function clearSociety17Appendix(out) {
  const dir=path.join(out,'appendices');
  for(const file of [BUNDLE_FILE,...EDITION_FILES]) fs.rmSync(path.join(dir,file),{force:true});
}
export function prepareSociety17Appendix(root,out,code,v,ex) {
  if(code!=='Society17') return null;
  if(!VERSIONS.has(v.version_id)) {
    if(v.version_id.includes('2017-2020')) console.warn('Society17 appendix: unreviewed version, no appendix link: '+v.version_id);
    return null;
  }
  const edition=VERSIONS.get(v.version_id);
  if(!ex||ex.pdf_sha256!==EXPECTED[edition]||v.sha256!==EXPECTED[edition]) {
    throw new Error('Society17 2017–2020 source SHA changed; revalidate appendix before publication: '+v.version_id);
  }
  // Reviewed versions must remain fully bilingual; a future extraction
  // must not silently replace the curated field dictionary with partial data.
  const fields=ex.fields || [];
  if(fields.length!==17197 || fields.some(f=>typeof f.name_zh_en!=='string'||!f.name_zh_en.trim())
      || fields.filter(f=>f.description_zh?.trim()).length!==14690
      || fields.some(f=>Boolean(f.description_zh?.trim())!==Boolean(f.description_en?.trim()))) {
    throw new Error('Society17 bilingual field coverage changed; revalidate translations before publication');
  }
  const approvedBytes=fs.readFileSync(path.join(root,'appendices','Society17','2017-2020.json'));
  if(createHash('sha256').update(approvedBytes).digest('hex')!==APPROVED_BUNDLE_SHA256) {
    throw new Error('Society17 approved appendix content SHA mismatch; revalidate changed bundle before publication');
  }
  const data=JSON.parse(approvedBytes.toString('utf8'));
  if(Object.keys(data.sections).length!==order.length || !Object.entries(EXPECTED).every(([key,sha])=>data.manual_source_sha256[key]===sha)
     || !Object.entries(COUNTS).every(([key,n])=>data.sections[key]?.entries?.length===n)){
    throw new Error('Society17 appendix bundle identity or section cardinality mismatch');
  }
  const dir=path.join(out,'appendices');fs.mkdirSync(dir,{recursive:true});
  fs.writeFileSync(path.join(dir,BUNDLE_FILE),JSON.stringify(data));
  const fname='Society17_2017-2020_'+edition+'.html';
  fs.writeFileSync(path.join(dir,fname),pageHTML(data,v,edition));
  return fname;
}

// The global search description normally truncates Chinese text at 70 chars.
// This known year-varying field would lose the 2018 contrast. Preserve both
// choices as a compact bilingual index summary only for the reviewed manuals.
export function society17VariantSearch(code,v,f) {
  if(code!=='Society17'||!VERSIONS.has(v.version_id)||f.name_en!=='DF0077_2_8')return null;
  const variants=f.source_variants;
  const has=(name,year)=>variants?.some(x=>x.name_zh.includes(name)&&x.description_zh.includes(String(year)));
  if(variants?.length!==2||!has('益生菌',2017)||!has('葡萄糖胺',2018)){
    throw new Error('Society17 DF0077_2_8 source year variants changed; revalidate index');
  }
  return '2017: 益生菌 (Probiotics); 2018: 葡萄糖胺 (Glucosamine)';
}
