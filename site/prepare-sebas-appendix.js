// Shared, source-pinned SEBAS appendices. All source cells remain in JSON.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
const SHA='2191959797bb21855611bc2192cc39e27255143105f12c7385c34f1402159b61';
const BUNDLE='Society12-1_SEBAS.json';
const FIELD_SHA={2000:'81fea7edf0025734b05b86bab7aa2408267b079433d0647f6ba06da623284ac3',2006:'afd1b4db408addcf429cd83f184eb278bbc521b6f65674c030642c71faa0b8bf'};
const REVIEWED_VERSIONS=["legacy", "legacy__wave_12小時尿液_血液檢體收集問卷", "legacy__wave_AD2006_12小時尿液_血液檢體收集問卷", "legacy__wave_SEBAS_manual", "legacy__wave_健康檢查紀錄表", "legacy__wave_健康檢查記錄表", "legacy__wave_初訪問卷", "legacy__wave_壓力感受量表", "legacy__wave_家訪問卷", "legacy__xls_AD2000_2000譯碼本_v2", "legacy__xls_AD2006_2006譯碼本_v2", "post-20250624", "post-20250624__wave_12小時尿液_血液檢體收集問卷", "post-20250624__wave_AD2006_12小時尿液_血液檢體收集問卷", "post-20250624__wave_健康檢查紀錄表", "post-20250624__wave_健康檢查記錄表", "post-20250624__wave_初訪問卷", "post-20250624__wave_壓力感受量表", "post-20250624__wave_家訪問卷", "post-20250624__wave_資料庫使用手冊_Society12-1_台灣地區老人健康之社會因素與生物指標研究調查檔_202506", "post-20250624__xls_AD2000_2000譯碼本_v2", "post-20250624__xls_AD2006_2006譯碼本_v2"];
export function checkSebasManifest(manifest){
 const actual=manifest.versions.filter(v=>v.code==='Society12-1').map(v=>v.version_id).sort();
 if(JSON.stringify(actual)!==JSON.stringify(REVIEWED_VERSIONS))throw Error('SEBAS manifest version identities changed; revalidate');
}
const editions={'legacy':'legacy','post-20250624':'post'};
const files=['Society12-1_SEBAS_legacy.html','Society12-1_SEBAS_post.html'];
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const bi=(r)=>'<span lang="en">'+esc(r.english)+'</span>'+(String(r.raw??'')!==String(r.english??'')?'<span lang="zh-Hant">'+esc(r.raw)+'</span>':'');
const notes='<p class="note">Historical SEBAS survey codes, not ICD mappings. Only major categories highlighted green are provided in the released occupation/disease classification where the source specifies this. Source cells, positions and printed shading are preserved; detailed codes are documentation, not proof of released granular variables. / 歷史調查代碼並非 ICD 對照；依原文件標示，職業及疾病釋出資料僅提供綠底大類，細目為說明而非釋出欄位。</p>';
const columnName=n=>{ let v='';while(n>0){n--;v=String.fromCharCode(65+n%26)+v;n=Math.floor(n/26)}return v; };
function rowHTML(r,kind,width) {
 const make=(c,span=1)=>'<td'+(span>1?' colspan="'+span+'"':'')+' class="'+(c.shading&&c.shading!=='auto'?'shaded':'')+'"><small>'+esc(kind==='excel'?c.cell:'C'+c.col+' (span '+c.span+')')+'</small>'+bi(c)+'</td>';
 const cells=kind==='excel'?Array.from({length:width},(_,i)=>{
   const name=columnName(i+1)+r.row;const c=r.cells.find(c=>c.cell===name);
   return c?make(c):'<td></td>';
 }).join(''):r.cells.map(c=>make(c,c.span)).join('');
 return '<tr><th scope="row">'+r.row+'</th>'+cells+'</tr>';
}
const table=(rows,kind,title,width=0)=>'<div class="table-wrap"><table><caption>'+esc(title)+'</caption>'+
 (kind==='excel'?'<thead><tr><th scope="col">Row / 列</th>'+Array.from({length:width},(_,i)=>'<th scope="col">'+columnName(i+1)+'</th>').join('')+'</tr></thead>':'')+
 '<tbody>'+rows.map(r=>rowHTML(r,kind,width)).join('')+'</tbody></table></div>';
function doc(d,title) {
 return '<section><h2>'+esc(title)+'</h2><p>'+esc(d.path)+'</p><small>SHA-256 '+esc(d.sha256)+'</small>'+d.blocks.map(b=>b.paragraph?'<article>'+bi(b)+'</article>':table(b.rows,'word','Source table '+b.table+' / 原表 '+b.table)).join('')+'</section>';
}
function sheet(s,title) {return table(s.rows,'excel',title,s.max_column);}
function page(data,v,edition){
 const vid=edition==='legacy'?'legacy':'post-20250624';
 const link=y=>'../../file/Society12-1/?v='+encodeURIComponent(vid+'__xls_AD'+y+'_'+y+'譯碼本_v2');
 return '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SEBAS / 共用附錄</title><style>body{font:15px/1.55 system-ui,sans-serif;margin:0;background:#f8fafc;color:#1e293b}main{max-width:85rem;padding:24px;margin:auto}section{background:#fff;border:1px solid #cbd5e1;padding:1rem;margin:1rem 0;border-radius:12px}a{color:#075985}.table-wrap{overflow:auto;margin:1rem 0}table{border-collapse:collapse}th,td{border:1px solid #cbd5e1;padding:7px;vertical-align:top;min-width:3rem;text-align:left}caption{font-weight:700;text-align:left}span,small{display:block;white-space:pre-wrap}small{color:#475569;overflow-wrap:anywhere}span[lang=zh-Hant]{color:#475569}.shaded{background:#e7f2df}article{margin:1rem 0}.note{background:#fef3c7;padding:10px}</style></head><body><main><h1>SEBAS — 共用附錄 / Shared documentation</h1><p>'+esc(vid)+' · 2000 (680 variables) / 2006 (1,007 variables)</p><p><a href="'+esc(link(2000))+'">← 2000 field dictionary</a> · <a href="'+esc(link(2006))+'">2006 field dictionary</a> · <a href="'+esc(data.edition_sources[edition].url)+'">原始 ZIP / Official archive</a> · <a href="'+BUNDLE+'" download>結構化 JSON / Structured JSON</a></p><small>Official parent archive SHA-256 '+esc(data.edition_sources[edition].parent_sha256)+'</small>'+notes+'<p class="note">'+esc(data.source_cautions.disease_codes)+' / '+esc(data.source_cautions.disease_codes_zh)+'</p><p class="note">'+esc(data.source_cautions.duration_92)+' / '+esc(data.source_cautions.duration_92_zh)+'</p>'+
 doc(data.overview,'調查簡介 / Study overview')+
 '<section><h2>附件1 / File inventory</h2><small>'+esc(data.file_content.sha256)+'</small>'+data.file_content.sheets.map(s=>sheet(s,s.sheet)).join('')+'</section>'+
 '<section><h2>Laboratory Values / 跨年度檢驗附錄</h2><p>45 assay comparison rows + 3 footnotes, not additional data fields. / 45筆檢驗比較及3註，非額外欄位。</p>'+data.laboratory_values.shared_source_workbooks.map(b=>'<small>'+esc(b.path)+' · '+esc(b.sha256)+'</small>').join('')+sheet(data.laboratory_values.sheet,data.laboratory_values.sheet.sheet)+'</section>'+
 doc(data.coding_principles,'譯碼原則說明與補充 / Coding principles and supplementary tables')+
 '<section><h2>Archive members / 原始檔清單</h2><ul>'+data.edition_sources[edition].members.map(m=>'<li>'+esc(m.relative_path)+'<small>'+esc(m.sha256)+'</small></li>').join('')+'</ul><p>Original blank instruments are documentation, not data-variable lists. / 原始空白問卷及表單非釋出資料欄位。</p></section></main></body></html>';
}
export function clearSebasAppendix(out) {
 for (const f of [BUNDLE,...files])fs.rmSync(path.join(out,'appendices',f),{force:true});
}
export function prepareSebasAppendix(root,out,code,v,ex) {
 if(code!=='Society12-1')return null;
 const vid=v.parent_zip_version||v.version_id;
 const edition=editions[vid];
 if(!edition) {console.warn('Unreviewed SEBAS version: '+v.version_id);return null;}
 const raw=fs.readFileSync(path.join(root,'appendices','Society12-1','SEBAS.json'));
 if(createHash('sha256').update(raw).digest('hex')!==SHA)throw Error('SEBAS reviewed appendix changed');
 const data=JSON.parse(raw);
 const src=data.edition_sources[edition];
 if (v.file_type==='zip') {if(v.sha256!==src.parent_sha256)throw Error('SEBAS parent SHA changed');}
 else {
  const member=src.members.find(x=>x.archive_path===v.archive_member_path);
  if(!member||member.sha256!==v.sha256||!ex||ex.source_parent_sha256!==src.parent_sha256)throw Error('SEBAS member identity mismatch: '+v.version_id);
  if(v.file_type==='xls') {
   const expected=data.field_counts[String(ex.survey_year)];
   if(!expected||ex.fields.length!==expected||createHash('sha256').update(JSON.stringify(ex.fields)).digest('hex')!==FIELD_SHA[ex.survey_year]||ex.source_excel_sha256!==member.sha256||ex.fields.some(f=>!f.description_en||!f.source_excel_cells||!f.source_excel_row||(f.value_labels&&!f.value_labels_en)||(f.supplementary_zh&&!f.supplementary_en)))throw Error('SEBAS field coverage changed: '+v.version_id);
  } else if(ex.fields.length!==0||ex.pdf_sha256!==v.sha256)throw Error('SEBAS instrument/manual should not have data fields');
 }
 const dir=path.join(out,'appendices');fs.mkdirSync(dir,{recursive:true});
 fs.writeFileSync(path.join(dir,BUNDLE),JSON.stringify(data));
 const fname='Society12-1_SEBAS_'+edition+'.html';
 fs.writeFileSync(path.join(dir,fname),page(data,v,edition));
 return fname;
}
