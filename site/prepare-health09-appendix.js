// Shared Health09 source tables, bound to exactly the two reviewed manual editions.
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
const source = {
  legacy: '7455fbaf6b9b19abedb2746f4e499af253c86c6299c855887c260ed38680fd49',
  'post-20250624': 'd27c7c0d153ee4b0557abdb7fde7d5731190c2fdaf31740923140317af47288c'
};
const approved = '8174bb17a7849aaa4c3e209505d090acdcd747587c2cb5f12edd7a6d8bca82b1';
const names = {legacy:'Health09_legacy.html','post-20250624':'Health09_post.html'};
const bundle = 'Health09_common.json';
const counts = {NAT:25,MH:21,SPE:8,COM:16,CGD:90};
const sectionHead = {MH:1,SPE:23,COM:32};
const esc = x => String(x ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const bi = (zh,en)=>'<span lang="zh-Hant">'+esc(zh)+'</span><span lang="en">'+esc(en)+'</span>';
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export function clearHealth09Appendix(out){
  for(const filename of [bundle,...Object.values(names)]) fs.rmSync(path.join(out,'appendices',filename),{force:true});
}
function render(data,v){
  const version=v.version_id;
  return '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'+
    '<title>Health09 — Common appendix / 共用附錄</title><style>body{font:16px/1.5 system-ui,sans-serif;color:#1e293b;background:#f8fafc;margin:0}main{max-width:78rem;margin:auto;padding:24px}a{color:#075985}section{background:#fff;border:1px solid #cbd5e1;border-radius:12px;margin:1.25rem 0;padding:1rem}nav ul{display:flex;flex-wrap:wrap;gap:0 1.5rem}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse}th,td{border:1px solid #cbd5e1;padding:8px;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#e2e8f0}span[lang]{display:block;white-space:pre-wrap}span[lang=en]{color:#334155}tr[data-kind=heading]{background:#f1f5f9;font-weight:600}.note{background:#fffbeb;padding:8px}small{overflow-wrap:anywhere}</style></head><body><main>'+
    '<a href="../../file/Health09/?v='+esc(encodeURIComponent(version))+'">← Health09 field dictionary / 欄位字典</a><h1>Health09 Birth Reporting Database — Common appendix / 出生通報檔共用附錄</h1>'+
    '<p>'+esc(v.version_label)+' · 160 bilingual code entries / 160 筆雙語代碼；9 printed group headings / 9 個原印群組標題</p>'+
    '<p>Chinese is retained from the manual; English is editorial translation. Code gaps, leading zeros, historical notes and source units are preserved. / 中文保留手冊原文，英文為編譯；保留缺號、前導零、歷史註記及原單位。</p>'+
    '<div class="note">'+bi(data.editorial_notes.zh,data.editorial_notes.en)+'</div>'+
    '<p><a href="'+bundle+'" download>Structured JSON and exact source grids / 結構化 JSON 與原始表格</a> · <a href="'+esc(v.pdf_url)+'">Original MOHW PDF / 衛福部原始檔</a></p>'+
    '<small>Manual SHA-256: '+esc(v.sha256)+'</small>'+
    '<nav aria-label="Appendix contents / 附錄目錄"><ul>'+Object.entries(data.sections).map(([k,s])=>'<li><a href="#'+k+'">'+esc(s.title_zh)+' / '+esc(s.title_en)+'</a></li>').join('')+'</ul></nav>'+
    Object.entries(data.sections).map(([k,s])=>{
      const heading=Object.hasOwn(sectionHead,k)?data.raw_grids[version]['8'][sectionHead[k]-1][0]:k==='CGD'?data.raw_grids[version]['10'][0][0]:s.title_zh;
      return '<section id="'+k+'"><h2>'+esc(heading)+' / '+esc(s.title_en)+'</h2><p>'+counts[k]+' entries / 筆</p><div class="table-wrap"><table><thead><tr><th scope="col">Code / 代碼</th><th scope="col">Label / 名稱</th><th scope="col">Source note / 備註</th><th scope="col">PDF page / 頁</th></tr></thead><tbody>'+
        s.rows.map(r=>'<tr data-kind="'+esc(r.kind)+'" data-section="'+k+'"><td>'+(r.code==='空值'?bi(r.code,'Blank value'):esc(r.code))+'</td><td>'+bi(r.label_zh,r.label_en)+'</td><td>'+bi(r.note_zh,r.note_en)+'</td><td>'+esc(r.pdf_page)+'<small> (grid '+esc(r.grid_rows.join(','))+')</small></td></tr>').join('')+
        '</tbody></table></div></section>';
    }).join('')+'</main></body></html>';
}
export function prepareHealth09Appendix(root,out,code,v,ex){
  if(code!=='Health09'||!Object.hasOwn(source,v.version_id))return null;
  const version=v.version_id;
  if(!ex||v.sha256!==source[version]||ex.pdf_sha256!==source[version]||
    hash(fs.readFileSync(path.join(root,'raw_pdfs',v.local_filename)))!==source[version]){
    throw new Error('Health09 source SHA changed; re-review appendix before publishing.');
  }
  const fields=ex.fields||[];
  if(fields.length!==88||new Set(fields.map(f=>f.name_en)).size!==88||new Set(fields.map(f=>f.seq)).size!==34||fields.some(f=>!f.name_zh_en?.trim()||!f.description_zh?.trim()||!f.description_en?.trim())||
    !ex.primary_keys_en?.includes('ID_M')||!ex.notes_en?.includes('September 2015')||
    !fields.some(f=>f.name_en===(version==='legacy'?'ID_ROC_M':'ID_M_ROC'))||
    fields.some(f=>f.name_en===(version==='legacy'?'ID_M_ROC':'ID_ROC_M'))){
    throw new Error('Health09 field/translation integrity changed; re-review.');
  }
  const bytes=fs.readFileSync(path.join(root,'appendices','Health09','common.json'));
  if(hash(bytes)!==approved)throw new Error('Health09 reviewed appendix content SHA changed; re-review.');
  const d=JSON.parse(bytes.toString('utf8'));
  if(!Object.entries(source).every(([v,h])=>d.source_sha256[v]===h&&Object.values(d.raw_grids[v]).flat().length===185)||
    !Object.entries(counts).every(([k,n])=>d.sections[k].rows.filter(r=>r.kind==='entry').length===n)||
    Object.values(d.sections).flatMap(s=>s.rows).some(r=>!r.label_en||Boolean(r.note_zh)!==Boolean(r.note_en)))throw new Error('Health09 appendix coverage changed.');
  const dir=path.join(out,'appendices');fs.mkdirSync(dir,{recursive:true});
  fs.writeFileSync(path.join(dir,bundle),JSON.stringify(d));
  fs.writeFileSync(path.join(dir,names[version]),render(d,v));
  return names[version];
}
