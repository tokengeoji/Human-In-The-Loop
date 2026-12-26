'use strict';
const $=s=>document.querySelector(s), app=$('#app'), modal=$('#modal'), file=$('#file');
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const official='https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026?section=info&tab=';
const paths={
  ok:'M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9 M8 12l3 3 5-6',
  alert:'M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9 M12 7v6 M12 16v.1',
  page:'M6 2h8l5 5v15H5V2h1 M14 2v6h5 M8 13h8 M8 17h6',
  upload:'M12 15V3 M7 8l5-5 5 5 M4 14v6h16v-6',
  diff:'M3 7h17l-4-4 M21 17H4l4 4',
  arrow:'M4 12h16 M14 6l6 6-6 6',
  more:'M9 6l6 6-6 6',
  save:'M12 3v13 M7 11l5 5 5-5 M4 16v5h16v-5',
  loop:'M3 12a9 9 0 1 1 3 6 M3 6v6h6',
  x:'M6 6l12 12 M6 18L18 6',
  search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0 M16 16l5 5'
};
const icon=(name,size=17)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
$('[data-do=new]').insertAdjacentHTML('afterbegin',icon('upload'));
const text={weak:'보완 권장',missing:'단서 미발견',strong:'근거 후보',todo:'수정 예정',human:'직접 확인'};
const badge=status=>`<span class="state ${status}">${icon(['strong','human'].includes(status)?'ok':'alert',16)} ${text[status]}</span>`;
const loc=e=>e.image?`${e.page}쪽 · 그림 또는 표 직접 확인`:`${e.page}쪽 · ${e.start}${e.start===e.end?'':'–'+e.end}행`;
const fmt=n=>(n/1000000).toFixed(2);
const unmet=row=>row.checks.filter(h=>!row.evidence?.hits.includes(h));
const status=(r,report=cur)=>report.notes[r.key]?.status||r.status;
const needs=r=>!['human','strong'].includes(status(r));
const selected=()=>cur.rows.find(r=>r.key===key);
const safeUrl=(tab,caption)=>`<a class="link" target="_blank" rel="noopener noreferrer" href="${official+tab}">${caption} ↗</a>`;
const checkFile=d=>d.format==='PDF'&&d.size<=20000000&&d.pages.length<=20;
let cur=null,old=null,key,mode='home',busy=false,timer,replace=false,options=[],searchId=0;
function toast(t){
  const el=$('#notice');el.textContent=t;el.hidden=false;
  clearTimeout(timer);timer=setTimeout(()=>el.hidden=true,4800);
}
function show(title,content){
  modal.innerHTML=`<div class="spread"><h2 id="modalTitle">${title}</h2><button class="quiet" data-do="close" aria-label="닫기">${icon('x',21)}</button></div>${content}`;
  if(!modal.open)modal.showModal();
  modal.scrollTop=0;
}
function openFile(isReplacement){
  replace=isReplacement;
  show(replace?'수정본과 비교하기':'내 기획서 검토',`
    <p>${replace?'직전 파일과 새 파일의 자동 점검 결과를 비교합니다. 직접 확인한 내용은 이전 버전에만 남습니다.':'월간 해커톤 HUMAN IN THE LOOP의 1차 기획서 기준을 적용합니다. 새 검토를 시작하면 현재 기록을 지웁니다.'}</p>
    <div class="filezone"><button data-do="browse" class="primary">${icon('upload')} 파일 선택</button>
    <p class="muted">여기에 파일 한 개를 끌어다 놓아도 됩니다.</p>
    <small>PDF · TXT · MD　최대 24 MB</small></div>
    <p class="muted">이 서버로 파일을 보내 처리합니다. 텍스트를 선택할 수 있는 문서를 사용하세요. 개인정보나 비공개 자료는 올리지 마세요. TXT와 MD는 초안 확인용입니다.</p>
    <div class="buttons">${!replace?'<button data-do="sample" class="text">가상 초안 열기</button>':cur?.sample==='before'?'<button data-do="after" class="text">예시 수정본 적용</button>':''}<button data-do="close" class="quiet">취소</button></div>`);
  const zone=$('.filezone');
  zone.ondragover=e=>{e.preventDefault()};
  zone.ondrop=e=>{e.preventDefault();if(e.dataTransfer.files.length!==1){zone.querySelector('p').textContent='파일 한 개만 놓아 주세요.';return}
    load(e.dataTransfer.files[0],replace)};
}
file.onchange=()=>{if(file.files[0])load(file.files[0],replace);file.value=''};
async function api(path,blob,question){
  const body=new FormData();body.append('draft',blob,blob.name);
  if(question){body.append('question',question);body.append('topic',key)}
  const res=await fetch('/api/'+path,{method:'POST',body});
  if(!res.ok)throw Error((await res.json().catch(()=>({}))).detail||'파일 처리 중 오류가 발생했습니다.');
  return res.json();
}
async function load(blob,compare=false,sample=''){
  if(busy)return;
  busy=true;modal.close();searchId++;$('#notice').hidden=true;
  app.innerHTML='<div class="wait" role="status">기획서에서 평가 항목과 연결할 문장을 찾고 있습니다.</div>';
  try{
    if(sample){
      const resp=await fetch(sample+'.pdf');
      if(!resp.ok)throw Error('예시 파일을 열지 못했습니다.');
      blob=new File([await resp.blob()],sample==='before'?'말결_기획서_초안.pdf':sample==='split'?'말결_근거분산.pdf':'말결_기획서_수정본.pdf',{type:'application/pdf'});
    }
    if(blob.size>24000000)throw Error('24 MB 이하 파일을 선택하세요.');
    const data=await api('review',blob);
    if(compare&&cur?.doc.hash===data.doc.hash){paint();toast('같은 파일입니다. 현재 기록을 유지했습니다.');return}
    old=compare?cur:null;
    cur={...data,sample,blob,notes:{},history:[]};
    key=cur.rows.find(needs)?.key||cur.rows[0].key;
    mode=old?'diff':'home';paint();window.scrollTo(0,0);
  }catch(e){
    if(cur)paint();else app.innerHTML='<div class="wait">파일을 다시 선택해 주세요.</div>';
    show('검토하지 못했습니다',`<p role="alert">${esc(e.message)}</p><p>${cur?'이전 검토 기록을 유지했습니다.':''}</p><button data-do="${compare?'compare':'new'}">다른 파일 선택</button>`);
  }finally{busy=false}
}
function facts(){
  const d=cur.doc;
  const read=cur.headings.filter(h=>h.page).length;
  return `<section class="facts" aria-label="파일 정보">
    <div class="file"><span class="fileicon">${icon('page',31)}</span><span><b>${esc(d.name)}</b><small>${cur.sample?'가상 예시 · ':''}${d.format} · ${fmt(d.size)} MB</small></span></div>
    <div class="checks"><span><b class="${!checkFile(d)?'bad':''}">${checkFile(d)?'규격 범위 안':'규격 확인 필요'}</b></span><span>분량 <b>${d.pages.length} / 20쪽</b></span><span>제목 일치 <b>${read} / 8</b></span></div>
    <button class="quiet" data-do="rules">규격 상세 ${icon('more',15)}</button>
   </section>
   ${checkFile(d)?'':'<p class="alert">제출 규격을 확인하세요. 1차 제출 파일은 PDF 1부, 20쪽 이내, 20 MB 이하여야 합니다.</p>'}
   ${cur.blanks.length?`<p class="alert">${cur.blanks.join(', ')}쪽의 텍스트를 읽을 수 없습니다. 이미지와 표는 원본 파일에서 확인하세요.</p>`:''}`;
}
function quote(e,action=false,highlight=false){
  const cleaned=esc(e?.quote||'');
  const lines=cleaned.split('\n');
  if(highlight&&lines.length)lines[lines.length-1]='<mark>'+lines[lines.length-1]+'</mark>';
  return `<div class="quote"><div class="spread source"><span>${e?'기획서 원문　'+loc(e):'자동 연결된 문장 없음'}</span>${action?'<button class="text" data-do="source">쪽 전체 보기 '+icon('more',14)+'</button>':''}</div>
    <blockquote>${e?.image?'이미지 속 내용은 자동으로 읽지 않았습니다. 원본 그림과 검토 메모를 확인하세요.':e?lines.join('\n'):'다른 표현이나 이미지에 근거가 있는지 직접 확인하세요.'}</blockquote></div>`;
}
function detail(r){
  const note=cur.notes[r.key], missing=unmet(r);
  return `<article class="surface detail"><div class="spread"><h2>${r.title}</h2>${badge(status(r))}</div>
   <p class="question">${r.question}</p>
   ${quote(note?.e||r.evidence,true,!note&&r.status==='weak')}
   ${note?`<div class="log"><b>검토 메모</b>　${esc(note.reason)}<br>최초 자동 점검은 ‘${text[r.status]}’입니다. <button class="text" data-do="undo">내 판단 취소</button></div>`:''}
   ${note?'<details class="prior"><summary>최초 자동 점검 상세</summary>'+quote(r.evidence):''}
   <div class="cells" aria-label="자동으로 찾은 단서">${r.checks.map(t=>`<span class="${missing.includes(t)?'warn':'ok'}">${icon(missing.includes(t)?'alert':'ok',16)}${t==='측정 지표'&&!missing.includes(t)&&r.status==='weak'?'지표 관련 표현':t} ${missing.includes(t)?'미확인':'발견'}</span>`).join('')}</div>
   <div class="guide"><b>${note?'자동 점검 기준':missing.length?'이렇게 보완해 보세요':'원문에서 확인할 점'}</b>${r.caution?esc(r.caution):missing.length?r.fix:'단서가 있는 문장입니다. 실제 사례에 근거한 내용인지, 질문에 충분히 답하는지는 직접 확인하세요.'}</div>
   ${note?'</details>':''}
   <div class="buttons"><button data-do="find" class="primary">${icon('search')} 근거 다시 찾기</button><button data-do="todo">수정 예정</button>
   <button class="quiet" data-do="next">다음 항목 ${icon('arrow')}</button></div></article>`;
}
function home(){
  const n=cur.rows.filter(needs).length;
  return `<div class="columns"><aside class="surface"><div class="spread paneTitle"><h2>평가 항목</h2><span class="count">검토 알림 ${n} / 5</span></div>
     <div class="rows">${cur.rows.map((r,i)=>`<button data-key="${r.key}" aria-pressed="${r.key===key}" class="row ${r.key===key?'on':''}"><span class="index">0${i+1}</span><span class="label">${r.title}<small>배점 ${r.weight}점</small></span>${badge(status(r))}</button>`).join('')}</div>
     <div class="caption">배점은 공식 검토안 기준입니다. 후보의 적절성은 직접 확인하세요.</div></aside>${detail(selected())}</div>`;
}
function delta(r,i){
  const prev=old.rows[i],level={strong:2,weak:1,missing:0};
  return level[r.status]>level[prev.status]?'단서 증가':level[r.status]<level[prev.status]?'단서 감소':
    prev.evidence?.quote!==r.evidence?.quote||prev.evidence?.page!==r.evidence?.page?'근거 변경':'판정 유지';
}
function diff(){
  if(!old)return `<section class="surface wait"><h2>수정본을 불러오면 두 버전을 비교합니다.</h2><p class="stack">현재 파일　${esc(cur.doc.name)}</p><button data-do="compare">수정본 선택</button></section>`;
  return `<section class="surface"><div class="change"><div class="compare"><div>이전 · <b>${esc(old.doc.name)}</b>　${old.doc.pages.length}쪽</div><div>현재 · <b>${esc(cur.doc.name)}</b>　${cur.doc.pages.length}쪽</div></div>
  <p class="muted stack">자동 점검끼리 비교합니다. 이전 파일의 직접 확인 기록은 새 파일로 옮기지 않습니다.</p></div>
  ${cur.rows.map((r,i)=>({r,i,d:delta(r,i)})).sort((a,b)=>Number(a.d==='판정 유지')-Number(b.d==='판정 유지')).map(({r,i,d})=>{
    const before=old.rows[i],note=old.notes[r.key];
    const added=unmet(before).filter(t=>!unmet(r).includes(t)),lost=unmet(r).filter(t=>!unmet(before).includes(t));
    const changes=[added.length?added.join('·')+' 발견':'',lost.length?lost.join('·')+' 미확인':''].filter(Boolean).join('　');
    return `<details ${d!=='판정 유지'||note?'open':''}><summary><b>${r.title}</b>　<span class="${d==='단서 감소'?'bad':'arrow'}">${d}${changes?'　'+changes:''}</span></summary>
      <div class="compare"><div><p class="stack">이전　${badge(before.status)}</p>${quote(before.evidence)}
      ${note?`<p class="log">이전 기록 · ${text[note.status]}　${esc(note.reason)}</p>${note.e?quote(note.e):''}`:''}</div>
      <div><p class="stack">현재　${badge(r.status)}</p>${quote(r.evidence)}
      <button class="text" data-key="${r.key}">현재 근거 검토 ${icon('arrow')}</button></div></div></details>`;
  }).join('')}</section>`;
}
function paint(){
  const n=cur.rows.filter(needs).length;
  const main=mode==='home';
  const heading=!main?'수정 전후 비교':!checkFile(cur.doc)?'제출 파일 규격을 확인하세요':cur.blanks.length?'읽지 못한 쪽을 먼저 확인하세요':n===1&&!cur.notes.impact&&cur.rows.find(needs).key==='impact'&&unmet(cur.rows[4]).includes('비교 기준')?'검증 계획에 비교 기준이 보이지 않아요':n?`평가 항목 ${n}개를 먼저 확인하세요`:'추가 알림이 없습니다. 원본을 확인하세요';
  document.querySelectorAll('nav button').forEach(b=>b.dataset.do===mode?b.setAttribute('aria-current','page'):b.removeAttribute('aria-current'));
  app.innerHTML=`<div class="spread top"><div><div class="crumb"><b>HUMAN IN THE LOOP</b><span>/</span><span>1차 기획서</span><button data-do="rules" class="quiet">기준 보기 ${icon('more',14)}</button></div><h1>${heading}</h1></div>
    <div class="flex">${cur.sample==='before'?'<button class="text" data-do="after">예시 수정본 적용 '+icon('arrow')+'</button>':cur.sample?'<button class="text" data-do="sample">예시 처음부터</button>':''}<button data-do="compare">${icon('diff')} 수정본 비교</button></div></div>
    ${facts()}${main?home():diff()}
    ${main&&cur.sample?`<div class="switchDemo">${cur.sample==='before'?'다른 쪽에 이미 쓴 설명이 있다면? <button class="text" data-do="split">AI로 다시 찾는 예시 '+icon('arrow')+'</button>':cur.sample==='split'?'가상 예시 · 검증 방법을 4쪽과 다른 쪽에 나눠 썼습니다. ‘근거 다시 찾기’로 원문을 확인하세요.':''}</div>`:''}
    <div class="spread foot"><span>텍스트만 점검합니다. 이미지와 표는 원본에서 확인하세요.　·　${cur.model}</span>
    <button class="quiet" data-do="save">${icon('save')} 검토 기록 저장</button></div>`;
  const btn=$('.row.on');
  if(btn){
    const rows=$('.rows');
    rows.scrollLeft=btn.getBoundingClientRect().left-rows.getBoundingClientRect().left+rows.scrollLeft-(rows.clientWidth-btn.offsetWidth)/2;
  }
}
// A contents page can name every section before the actual explanation.
function references(){
  const squash=t=>t.replace(/\s+/gu,'').toLowerCase();
  const pages=cur.doc.pages.map(squash);
  return cur.headings.map(h=>({...h,all:pages.flatMap((p,i)=>p.includes(squash(h.label))?[i+1]:[])}));
}
function relatedPages(r){
  const indexes={problem:[1],ai:[2,3],ux:[4,5],build:[6],impact:[7]};
  return Array.from(new Set(references().filter((_,i)=>indexes[r.key].includes(i)).flatMap(h=>h.all))).sort((a,b)=>a-b);
}
function rules(){
  show('1차 기획서 기준',`<p class="muted">DAKER · 2026.12.26 조회　${safeUrl('rules','규칙')}　${safeUrl('evaluation','평가 기준')}</p>
    <p>PDF 1부, 20쪽 이내, 20 MB 이하입니다. 핵심 기능이 세 개 이하인지는 직접 확인하세요.</p>
    <p><b>현재 파일</b>　${cur.doc.format}　${cur.doc.pages.length}쪽　${cur.doc.size.toLocaleString('ko-KR')}바이트</p>
    <h3>필수 구성 8개</h3><p class="muted">같은 문구가 나오는 쪽을 모두 표시합니다. 제목을 다르게 썼거나 목차만 있는 경우 본문에서 확인하세요.</p>
    ${references().map(h=>`<div class="spread entry"><span>${h.label}</span>${h.all.length?`<div class="places">${h.all.map(n=>`<button class="text" data-page="${n}">${n}쪽</button>`).join('')}</div>`:'<span class="warn">문구 미발견</span>'}</div>`).join('')}
    <h3>평가 기준 검토안</h3>${cur.rows.map(r=>`<div class="spread entry">${r.title}<b>${r.weight}점</b></div>`).join('')}`);
}
function source(n,ref){
  const doc=cur.doc;
  show('추출한 원문',`<div class="spread stack"><span>${esc(doc.name)}</span><div><select id="sheet" aria-label="쪽 선택">${doc.pages.map((_,i)=>`<option value="${i+1}" ${i+1===n?'selected':''}>${i+1}쪽</option>`).join('')}</select></div></div>
    <div class="fulltext">${doc.pages[n-1].trim()?doc.pages[n-1].split(/\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]/).map((line,i)=>{
      const tag=ref&&ref.page===n&&i>=ref.start-1&&i<ref.end?'mark':'span';
      return `<${tag} class="line"><em>${i+1}</em>${esc(line)}</${tag}>`;
    }).join(''):'이 쪽에 읽을 수 있는 문장이 없습니다.'}</div>
    <p class="muted">행 번호는 추출한 텍스트 기준입니다. 문단 순서와 그림은 원본에서 대조하세요.</p>
    <div class="buttons"><button data-do="download">원본 저장</button><button data-do="close" class="quiet">닫기</button></div>`);
  $('#sheet').onchange=e=>source(Number(e.target.value),ref);
  $('mark.line')?.scrollIntoView({block:'center'});
}
function choices(rows){
  options=rows;
  $('#options').innerHTML=options.map((e,i)=>`<label class="choice"><input type="radio" name="pick" value="${i}"><span><b>${loc(e)}</b>${e.image?'원본 그림·표에서 직접 확인한 내용을 아래에 적으세요.':esc(e.quote)}</span></label>`).join('')||'<p>일치한 문장이 없습니다. 검색어를 바꾸거나 쪽을 직접 선택하세요.</p>';
  $('#options').scrollTop=0;
}
async function search(){
  const q=$('#query').value.trim(),id=++searchId,report=cur;
  if(!q){$('#discover').textContent='질문을 한 글자 이상 입력하세요.';return}
  $('#discover').textContent='질문과 평가 항목에 맞는 문장을 찾고 있습니다…';
  $('#options').innerHTML='';options=[];
  try{
    const data=await api('recover',report.blob,q);
    if(id!==searchId||!$('#options')||cur!==report)return;
    if(data.hash!==report.doc.hash)throw Error('다른 버전의 검색 결과입니다.');
    $('#discover').textContent=data.model+' · '+(data.limited?'최대 60개 후보 중 ':'')+data.rows.length+'개 제안 · 관련 없는 문장도 나올 수 있습니다.';
    choices(data.rows);
  }catch(e){if(id===searchId&&$('#discover'))$('#discover').textContent=e.message}
}
function decide(todo){
  const r=selected(),places=relatedPages(r);
  show(todo?'수정 예정으로 남기기':'근거 다시 찾기',`<p><b>${r.title}</b>　${r.question}</p>
  ${todo?'':`<form id="ask" class="flex"><input id="query" maxlength="200" value="${esc(r.question)}" aria-label="검색 질문"><button>검색</button></form>
  <div class="spread"><span class="muted">연결할 근거를 선택하세요.</span>
   <div><select id="manual" aria-label="직접 찾을 쪽"><option value="0">쪽별로 찾기</option>${cur.doc.pages.map((_,i)=>`<option value="${i+1}">${i+1}쪽</option>`).join('')}</select></div></div>
  ${places.length>1?`<div class="places shortlist"><small>관련 문구가 있는 쪽</small> ${places.map(n=>`<button class="text" data-jump="${n}">${n}쪽</button>`).join('')}</div>`:''}
  <div id="discover" role="status"></div><div id="options"></div><label class="expand"><input type="checkbox" id="context"> 선택한 문장 앞뒤 한 행도 함께 기록</label>`}
  <label for="reason"><h3>${todo?'무엇을 고칠까요?':'이 문장이 근거가 되는 이유'}</h3></label>
  <textarea rows="2" id="reason" required maxlength="500" placeholder="${todo?'추가하거나 수정할 내용을 적으세요.':'질문에 어떻게 답하는지 적으세요.'}"></textarea>
  <p class="bad" id="invalid" role="alert"></p>
  <div class="buttons"><button class="primary" data-do="${todo?'plan':'apply'}">${todo?'수정 계획 저장':'선택한 근거로 확인'}</button><button data-do="close" class="quiet">취소</button></div>`);
  if(todo)return;
  $('#ask').onsubmit=e=>{e.preventDefault();$('#manual').value='0';search()};
  $('#manual').onchange=e=>{
    const page=Number(e.target.value);if(!page)return search();
    searchId++;$('#discover').textContent='직접 선택 · 텍스트 한 행 또는 그림·표를 연결합니다.';
    choices([{page,image:true},...cur.doc.pages[page-1].split(/\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]/).map((quote,i)=>({quote,page,start:i+1,end:i+1,offset:0})).filter(s=>s.quote.trim())]);
  };
  search();
}
function note(action){
  let e=options[Number($('input[name=pick]:checked')?.value)];
  const reason=$('#reason')?.value.trim();
  if(e&&!e.image&&$('#context')?.checked){
    const lines=cur.doc.pages[e.page-1].split(/\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]/);
    const start=Math.max(e.start-1,1),end=Math.min(e.end+1,lines.length);
    e={page:e.page,start,end,offset:0,quote:lines.slice(start-1,end).join('\n')};
  }
  if(action==='apply'&&!e){$('#invalid').textContent='연결할 원문을 선택하세요.';return}
  if(action!=='undo'&&!reason){$('#invalid').textContent='판단 이유나 수정 계획을 적어 주세요.';return}
  if(action==='apply'&&e.image&&reason.length<6){$('#invalid').textContent='그림이나 표에서 직접 확인한 내용을 여섯 글자 이상 적어 주세요.';return}
  if(action==='undo')delete cur.notes[key];
  else cur.notes[key]={status:action==='apply'?'human':'todo',reason,e:action==='apply'?e:null};
  cur.history.push({key,action,decision:cur.notes[key]||null});
  modal.close();paint();toast(action==='undo'?'자동 점검 상태로 되돌렸습니다.':'이 파일의 검토 기록에 반영했습니다.');
}
function save(blob,name){
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500);
}
function record(v){
  return v&&{hash:v.doc.hash,name:v.doc.name,format:v.doc.format,bytes:v.doc.size,headings:v.headings,unreadable:v.blanks,
    rows:v.rows.map(r=>({key:r.key,title:r.title,automatic:r.status,evidence:r.evidence,manual:v.notes[r.key]||null})),history:v.history};
}
document.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  const a=b.dataset.do;
  if(a==='close'){modal.close();return}
  if(a==='help')return show('RubricLoop 이용 안내',`<h3>1. 기획서 한 개를 준비하세요</h3><p>예시 파일로 시험하거나 내 기획서를 올리세요. 제출 형식은 자동으로 검사하고 8개 필수 구성은 제목과 본문을 나눠 봅니다.</p>
   <h3>2. 평가 항목별 근거를 읽으세요</h3><p>단어와 표현으로 단서를 찾아 5개 항목에 연결합니다. 단서가 부족하면 ‘근거 다시 찾기’로 질문을 바꿔 보세요. 현재 평가 항목에 맞는 문장인지와 질문에 가까운지를 함께 봅니다. E5가 없으면 문자 기반 분류와 검색을 씁니다. 자동 판정이 틀리면 쪽을 직접 골라 원문과 이유를 남기세요.</p>
   <h3>3. 수정본과 비교하세요</h3><p>두 파일의 근거를 대조하고 수정할 곳을 결정합니다. 기록을 저장하면 인용문과 메모가 JSON에 포함됩니다. 새로고침하면 작업이 지워집니다.</p>
   <p class="muted">대회와 독립된 도구입니다. 실제 점수, 접수 성공, 규정 충족을 확정하지 않습니다. 파일과 질문은 매번 이 서버에서 처리하며 외부 추론 API를 호출하지 않습니다.</p>`);
  if(busy)return;
  if(a==='new'||a==='compare')return openFile(a==='compare');
  if(a==='browse')return file.click();
  if(a==='sample')return load(null,false,'before');
  if(a==='split')return load(null,false,'split');
  if(!cur)return;
  if(a==='after')return load(null,true,'after');
  if(a==='home'||a==='diff'){mode=a;paint();return}
  if(b.dataset.key||a==='next'){
    key=b.dataset.key||cur.rows[(cur.rows.indexOf(selected())+1)%5].key;
    mode='home';paint();$('.row.on')?.focus({preventScroll:true});return;
  }
  if(a==='rules')return rules();
  if(b.dataset.jump){
    $('#manual').value=b.dataset.jump;
    $('#manual').dispatchEvent(new Event('change'));
    return;
  }
  if(b.dataset.page)return source(Number(b.dataset.page),null);
  if(a==='source'){const ref=cur.notes[key]?.e||selected().evidence;return source(ref?.page||1,ref)}
  if(a==='find'||a==='todo')return decide(a==='todo');
  if(['apply','undo','plan'].includes(a))return note(a);
  if(a==='download')return save(cur.blob,cur.doc.name);
  if(a==='save')return save(new Blob([JSON.stringify({rubric:'HITL 1차 2026-12-26',current:record(cur),previous:record(old)},null,2)],{type:'application/json'}),'RubricLoop.json');
});
modal.addEventListener('close',()=>{if(modal.open)return;searchId++;options=[];modal.innerHTML=''});
load(null,false,'before');
