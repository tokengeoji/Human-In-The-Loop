'use strict';
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths={
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2.2c-1 .8-2 1-2 3M12 17v.1',
 plus:'M12 5v14M5 12h14',close:'M5 5l14 14M19 5 5 19', sync:'M21 11a9 9 0 0 0-15-6L3 8M3 3v5h5M3 13a9 9 0 0 0 15 6l3-3M21 21v-5h-5',
 edit:'M4 16 16 4q2-2 4 0t0 4L8 20l-5 1zM14 6l4 4',right:'M9 6l6 6-6 6',down:'M6 9l6 6 6-6',left:'M15 6l-6 6 6 6',
 docs:'M7 3h9l4 4v12H7zM16 3v5h4M4 6v16h12M10 11h7M10 15h5',file:'M5 2h9l5 5v15H5zM14 2v6h5M8 12h8M8 16h6',
 conflict:'M3 7h17l-4-4M21 17H4l4 4M12 10v4', missing:'M10.3 4 2 18q-.7 2 1.7 2h16.6q2.4 0 1.7-2L13.7 4q-1.7-2.7-3.4 0M12 9v4M12 16.5v.1',
 review:'M18 11a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 17l5 5', ok:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7 12l3.5 3.5L17 9',
 copy:'M9 9h12v12H9zM15 6V3H3v12h3', calendar:'M3 5h18v16H3zM7 3v4M17 3v4M3 10h18M7 14h2M13 14h2M7 17h2',
 lock:'M6 10h12v11H6zM8 10V7a4 4 0 1 1 8 0v3M12 14v3',export:'M12 15V3M7 10l5 5 5-5M4 15v5h16v-5',list:'M8 6h13M8 12h13M8 18h13M3 6h.5M3 12h.5M3 18h.5',
 track:'M3 12a9 9 0 1 0 2-6L3 8M3 3v5h5M12 7v6l3 2',bookmark:'M6 3h12v18l-6-4-6 4z',upload:'M12 16V3M7 8l5-5 5 5M3 16v5h18v-5',
};
const icon=(name,n=18)=>'<svg width="'+n+'" height="'+n+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[name]+'"/></svg>';
$$('[data-icon]').forEach(b=>b.insertAdjacentHTML('afterbegin',icon(b.dataset.icon)));
const stages=['1차 기획서','2차 설계서','3차 프로토타입','최종 발표자료','공통'];
const labels={all:'전체',conflict:'규정 충돌',missing:'수정 후보',review:'직접 확인',ok:'조건 충족',signed:'확인 기록'};
const intents={content:'내용',format:'형식',deadline:'일정',limit:'상한',other:'기타'};
const home='https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026';
const app=$('#app'), modal=$('#modal');
let data, draftFile, sample=false, target=stages[0], name='', tab='all', selected='', logs=[], decisions={}, busy=false, toastTimer, mobileDetail=false;
const state=r=>decisions[r.signature]&&(r.state==='review'||(r.state==='missing'&&r.kind==='content'))?'signed':r.state;
function toast(text){$('#toast').textContent=text;$('#toast').className='on';clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').className='',3500)}
function popup(title,body){
 modal.innerHTML='<div class="modalhead"><h2 id="dialogtitle">'+title+'</h2><button class="plain" aria-label="닫기" id="close">'+icon('close',21)+'</button></div>'+body;
 $('#close').onclick=()=>modal.close();if(!modal.open)modal.showModal();
}
function work(active=true){
 $('#desk').classList.toggle('active',active);$('#history').classList.toggle('active',!active)
}
function note(r){return decisions[r.signature]||''}
function save(result,reset=false){
 if(reset){logs=[];decisions={};data=null}
 let changes=[];
 if(data){
  const previous=new Map(data.rows.map(r=>[r.id,r]));
  result.rows.forEach(r=>{
    let old=previous.get(r.id);
    if(!old)changes.push('추가 · '+r.title+' · '+r.finding);
    else if(r.signature!==old.signature){
      if(old.finding!==r.finding||JSON.stringify(r.refs)!==JSON.stringify(old.refs)||note(old))
        changes.push(r.title+' · '+old.finding+' → '+r.finding+(note(old)?' · 이전 기록 해제':''));
    }
    previous.delete(r.id);
  });
  previous.forEach(r=>changes.push('원문에서 사라짐 · '+r.title+' · 해결 여부 확인 필요'));
 }
 decisions=Object.fromEntries(result.rows.filter(r=>note(r)).map(r=>[r.signature,note(r)]));
 logs.unshift({when:new Date().toLocaleTimeString('ko-KR'),title:reset?'첫 검사':'다시 검사',items:reset?[result.docs.length+'개 출처 · 검토 항목 '+result.rows.length+'개']:changes.length?changes:['검출된 조건과 판단에 변화가 없습니다.']});
 data=result;tab='all';mobileDetail=false;
 if(reset)selected='';
 render();
 if(!reset)toast('검사를 마쳤습니다. 변경 내역 '+changes.length+'건');
}
async function demo(){
 if(busy)return;busy=true;
 try{let res=await fetch('/api/demo');if(!res.ok)throw Error();
 const result=await res.json();target=stages[0];sample=true;draftFile=null;name='HUMAN IN THE LOOP';save(result,true);modal.close()}
 catch(e){app.innerHTML='<div class="empty">예시를 불러오지 못했습니다. 서버 연결을 확인하세요.<button id="retry">다시 시도</button></div>';$('#retry').onclick=demo}finally{busy=false}
}
function render(){
 if(!data)return;
 work();
 const rows=data.rows.filter(r=>tab==='all'||state(r)===tab);
 const r=rows.find(q=>q.id===selected)||rows[0];selected=r?.id||'';
 const badge=sample?'공고 발췌 · 가상 PDF':draftFile?'내 제출 파일':'공고만 검토';
 const current=data.rows.filter(q=>['공통',target].includes(q.stage)&&['missing','conflict'].includes(state(q))).length;
 app.innerHTML=`
 <div class="titleline"><div><div class="kicker">${esc(name)}<span></span>${badge}</div><h1>제출 전 검토</h1></div>
 <div class="actions"><button id="edit">${icon('edit',16)}자료 편집</button><button class="primary" id="rerun">${icon('sync',16)}다시 검사</button></div></div>
 <section class="strip"><button id="sources">${icon('docs',19)}<span>공고·안내 <b>${data.docs.length}개</b></span>${icon('right',14)}</button>
 <button id="draft">${icon('file',19)}<span>${esc(target)} <b>${esc(data.draft?.name||'파일 추가')}</b></span>${icon('right',14)}</button>
 <div class="attention">${current?icon('missing',16):icon('review',16)} 현재 단계 ${current?'우선 검토 '+current+'건':'원문 확인 필요'}</div></section>
 <div class="split ${mobileDetail?'detailOpen':''}">
 <section class="queue">
 <div class="queuehead"><h2>검토 항목 <span>${data.rows.length}</span></h2><button class="plain" id="unparsed">${icon('list',16)}보류 문장 ${data.unsure.length}</button></div>
 <div class="tabs">${Object.keys(labels).filter(k=>k!=='signed'||data.rows.some(q=>state(q)==='signed')).map(k=>`<button data-tab="${k}" aria-pressed="${tab===k}">${labels[k]}${k==='all'?'':` <b>${data.rows.filter(q=>state(q)===k).length}</b>`}</button>`).join('')}</div>
 <div class="rows">${rows.map((q,i)=>`<button class="row ${q.id===selected?'selected':''}" data-row="${i}" aria-current="${q.id===selected}">
 <span class="sticon ${state(q)}">${icon(state(q)==='signed'?'bookmark':state(q),19)}</span>
 <span class="rowtext"><strong>${esc(q.title)}</strong><small>${esc(q.kind==='deadline'&&q.state==='conflict'?q.refs.length+'곳의 마감 표기가 다릅니다':q.finding)}</small></span>
 <span class="status ${state(q)}">${labels[state(q)]}</span>${icon('right',15)}</button>`).join('')||'<div class="empty">해당 항목이 없습니다. 보류 문장과 원문도 살펴보세요.</div>'}</div></section>
 <section id="detail">${r?detail(r):'<div class="empty">조건을 찾지 못한 경우 자료 편집에서 단계와 원문을 확인하세요.</div>'}</section></div>
 <div class="foot"><span>${icon('lock',15)} 이 실행 서버에서 분석하며 새로고침하면 검토 기록이 사라집니다.</span><button class="plain" id="export">${icon('export',15)}검토표 저장</button></div>`;
 $('#edit').onclick=$('#sources').onclick=$('#draft').onclick=()=>editor(false);
 $('#rerun').onclick=()=>run();$('#export').onclick=download;
 $('#unparsed').onclick=()=>popup('자동 판단을 보류한 문장',`<div class="pad"><p>선택·예외 조건이나 해석이 어려운 문장입니다. 여기에 없는 원문도 빠질 수 있습니다.</p>${data.unsure.map(x=>source(x)).join('')||'<p>이번 검사에서 보류한 문장이 없습니다.</p>'}</div>`);
 $$('[data-tab]').forEach(el=>el.onclick=()=>{tab=el.dataset.tab;mobileDetail=false;render()});
 $$('[data-row]').forEach(el=>el.onclick=()=>{
 const y=$('.rows').scrollTop;selected=rows[+el.dataset.row].id;mobileDetail=true;render();$('.rows').scrollTop=y;
 if(matchMedia('(max-width:800px)').matches)$('#detail').scrollIntoView({block:'start'});
 else $('.row.selected')?.focus({preventScroll:true});
 });
 if(r)bindDetail(r);
}
function source(z,i=0){
 const value=z.value!==undefined?String(z.value):'';
 return `<div class="source"><div class="origin"><b>${icon('file',15)}${esc(z.source)}</b><span>${z.page}쪽 · ${z.line}행</span></div>
 <blockquote>${esc(z.quote)}</blockquote>
 ${z.kind==='deadline'?'<div class="value">'+icon('calendar',16)+esc(value)+'</div>':''}
 <details><summary>분류 근거</summary>AI 문장 분류 · ${intents[z.model]} (상대 점수 ${z.score.toFixed(2)}, 정답 확률과 다름)<br>단계 문맥 · ${esc(z.context||z.stage)}<br>표기값은 원문에서 별도로 추출합니다.</details></div>`
}
function detail(r){
 const other=![target,'공통'].includes(r.stage),s=state(r);
 return `<button id="back" class="plain">${icon('left',15)}검토 목록</button>
 <div class="subline"><span class="status ${s}">${icon(s==='signed'?'bookmark':s,16)}${labels[s]}</span><span>${other?'다른 단계 · ':''}${esc(r.stage)}</span></div>
 <h2>${esc(r.title)}</h2>
 <p class="lead">${r.state==='conflict'?(other?'현재 파일과 별개로 확인하세요. ':'')+'같은 단계의 '+(r.kind==='deadline'?'마감이':'조건이')+' 서로 다릅니다.':esc(r.finding)}</p>
 ${r.state==='conflict'&&r.kind==='deadline'&&r.refs.length===2?timeline(r):''}
 <div class="evidence"><h3>원문 근거</h3>${name==='HUMAN IN THE LOOP'?'<a target="_blank" rel="noopener" href="'+home+'">대회 페이지 ↗</a>':''}</div>
 <div class="sources">${r.refs.map(source).join('')}</div>
 ${r.hit?'<h3>제출 파일 · '+r.hit.page+'쪽</h3><blockquote>'+esc(r.hit.quote)+'</blockquote>':''}
 <div class="advice"><h3>${r.state==='ok'?'검사 결과':'다음 행동'}</h3><p>${esc(r.fix)}</p>
 ${note(r)?'<div class="memo">내 기록 · '+esc(note(r))+'</div>':''}
 <div class="actions">${r.state==='conflict'?'<button class="primary" id="ask">'+icon('copy',16)+'문의 문구 복사</button>':r.state==='missing'?'<button id="replace" class="primary">'+icon('upload',16)+'파일 교체</button>':''}
 <button id="mark">${icon('bookmark',16)}${note(r)?'기록 수정':'검토 기록'}</button></div></div>`;
}
function timeline(r){
 const dates=r.refs.map(z=>String(z.value).replace(/^20\d\d\./,'').split(' '));
 return `<div class="compare">${dates.map(([d,h],i)=>`<div><small>${esc(r.refs[i].source.split(' · ')[0])}</small><div><b>${esc(d)}</b> ${esc(h)}</div></div>`).join('<div class="versus">'+icon('conflict',22)+'</div>')}</div>`
}
function bindDetail(r){
 $('#back').onclick=()=>{mobileDetail=false;render()};
 if($('#replace'))$('#replace').onclick=()=>editor(false);
 if($('#ask'))$('#ask').onclick=async()=>{
 const q='안녕하세요. '+r.title+' 관련 안내가 서로 달라 문의드립니다.\n'+r.refs.map(z=>'• '+z.source+' ('+z.page+'쪽 '+z.line+'행) '+z.quote).join('\n')+'\n적용되는 기준과 실제 접수 가능 기간을 확인 부탁드립니다.';
 try{await navigator.clipboard.writeText(q);toast('문의 문구를 복사했습니다. 게시 전 내용을 확인하세요.')}catch{popup('문의 문구',`<div class="pad"><textarea readonly>${esc(q)}</textarea>직접 복사해 주세요.</div>`)}
 };
 $('#mark').onclick=()=>{
 const canSign=r.state==='review'||(r.state==='missing'&&r.kind==='content');
 popup('검토 기록',`<div class="pad"><h3>${esc(r.title)}</h3><p>${canSign?'직접 대조한 위치와 판단을 적으세요. 파일 또는 근거가 바뀌면 기록이 해제됩니다.':'메모를 남겨도 충돌이나 파일 측정 결과는 바뀌지 않습니다.'}</p><textarea id="note" maxlength="500" placeholder="확인한 출처, 판단 또는 후속 조치">${esc(note(r))}</textarea><div class="actions"><button id="clear">기록 삭제</button><button class="primary" id="record">기록 저장</button></div></div>`);
 $('#record').onclick=()=>{if(!$('#note').value.trim()){toast('판단 근거를 입력하세요.');return}
 decisions[r.signature]=$('#note').value.trim();record('검토 메모 추가',r)};
 $('#clear').onclick=()=>{delete decisions[r.signature];record('검토 메모 해제',r)}
 }
}
function record(title,r){
 logs.unshift({when:new Date().toLocaleTimeString('ko-KR'),title,items:[r.title+' · '+note(r)]});tab='all';modal.close();render();toast(title)
}
function docField(doc){
 const d=document.createElement('div');d.className='doc';
 d.innerHTML=`<div class="line"><input aria-label="출처 이름" maxlength="140" placeholder="출처 이름" value="${esc(doc.name)}"><button type="button" class="plain del" aria-label="출처 삭제">${icon('close')}</button></div><textarea aria-label="공고 본문" placeholder="단계와 마감이 적힌 문장 등을 원문 그대로 붙여 넣으세요.">${esc(doc.pages.join('\n--- 쪽 구분 ---\n'))}</textarea>`;
 d.querySelector('.del').onclick=()=>d.remove();
 $('#inputs').appendChild(d)
}
function editor(fresh){
 if(busy)return;
 fresh=fresh||!data;
 popup(fresh?'새 검토':'자료 편집',`<form id="form"><div class="pad">
 <p>${fresh?'검사를 시작하면 기존 기록을 지웁니다. 한 대회의 공고만 넣어 주세요.':'원문을 수정하면 관련 판단을 다시 확인합니다. 편집한 자료는 공식 공고와 구분하세요.'}</p>
 <div class="twocol"><label>검토 이름<input id="name" required maxlength="80" placeholder="대회 이름" value="${esc(fresh?'새 대회':name)}"></label>
 <label>검사할 제출 단계<select id="stage">${stages.map(x=>'<option '+(x===(fresh?stages[0]:target)?'selected':'')+'>'+esc(x)+'</option>').join('')}</select></label></div>
 <h3>공고 및 안내 <small>최대 8개</small></h3><input type="file" id="rules" multiple accept=".pdf,.txt,.md" aria-label="공고 파일">
 <div id="inputs"></div><button type="button" id="add" class="plain">${icon('plus',16)}원문 붙여넣기</button>
 <h3>제출 파일 <small>선택</small></h3>
 ${!fresh&&data.draft?'<label class="keep"><input type="checkbox" checked id="keep">현재 파일 유지 · '+esc(data.draft.name)+'</label>':''}
 <input type="file" id="fileinput" accept=".pdf,.txt,.md" aria-label="제출 파일">
 <p>텍스트가 있는 PDF, UTF-8 TXT·MD · 파일당 24 MB, 총 40 MB 이내<br>이 서버에서만 분석합니다. 민감한 문서는 넣지 마세요.</p>
 <div role="alert" id="error"></div></div>
 <div class="modalbottom">${fresh?'<button id="useDemo" type="button">예시로 열기</button>':''}<button class="primary" id="go">검사 시작</button></div></form>`);
 if(!fresh)data.docs.forEach(docField);
 $('#add').onclick=()=>{docField({name:'출처 '+($$('.doc').length+1),pages:['']});$$('.doc textarea').at(-1).focus()};
 if(fresh)$('#useDemo').onclick=demo;
 $('#fileinput').onchange=()=>{if($('#keep'))$('#keep').checked=!$('#fileinput').files.length};
 $('#form').onsubmit=e=>{e.preventDefault();run(fresh,true)}
}
async function run(fresh=false,editing=false){
 if(busy)return;
 let docs=editing?$$('.doc').map(x=>({name:x.querySelector('input').value,pages:x.querySelector('textarea').value.split('\n--- 쪽 구분 ---\n')})):data.docs.map(({name,pages})=>({name,pages}));
 const rules=editing?Array.from($('#rules').files):[];
 const newFile=editing?$('#fileinput').files[0]:null;
 const retain=!editing||(!fresh&&$('#keep')?.checked);
 const file=newFile||(retain?draftFile:null);
 const usingSample=!!(!newFile&&retain&&sample);
 const stage=editing?$('#stage').value:target;
 const title=editing?$('#name').value:name;
 const body=new FormData();
 rules.forEach(f=>body.append('rules',f));
 if(file)body.append('draft',file);
 if(usingSample)body.append('sample','1');
 body.append('target',stage);
 body.append('sources',JSON.stringify(docs));
 const action=editing?$('#go'):$('#rerun'),orig=action.innerHTML;
 busy=true;action.textContent='검사 중…';action.disabled=true;
 try{
 if(docs.length+rules.length>8)throw Error('공고는 최대 8개입니다.');
 if(docs.length+rules.length===0)throw Error('공고 파일을 추가하거나 원문을 붙여 넣으세요.');
 if(!title.trim())throw Error('검토 이름을 입력해 주세요.');
 const res=await fetch('/api/analyze',{method:'POST',body});
 const payload=await res.json();
 if(!res.ok)throw Error(typeof payload.detail==='string'?payload.detail:'입력 조건을 확인하세요.');
 draftFile=file;sample=usingSample;target=stage;name=title;modal.close();
 save(payload,fresh)
 }catch(e){
 const msg=e instanceof TypeError?'서버에 연결할 수 없습니다. 이전 결과를 유지합니다.':e.message;
 if(editing&&$('#error')){$('#error').textContent=msg;$('#error').scrollIntoView({block:'nearest'})}else toast(msg);
 }finally{busy=false;action.disabled=false;action.innerHTML=orig}
}
function download(){
 const out=['# '+name+' 검토 내역',target+' · '+(data.draft?.name||'제출 파일 없음'),'자동 판정은 완전성을 보장하지 않습니다. 원문을 다시 확인하세요.'];
 data.rows.forEach(r=>out.push('','## '+r.title+' · '+labels[state(r)],r.finding,r.fix,...r.refs.map(z=>'> '+z.source+' · '+z.page+'쪽 '+z.line+'행 · '+z.quote),note(r)));
 out.push('','## 보류 문장',...data.unsure.map(z=>z.source+' · '+z.page+'쪽 '+z.line+'행 · '+z.quote),'','## 변경 기록',...logs.flatMap(z=>[z.when+' '+z.title,...z.items]));
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([out.join('\n')],{type:'text/plain;charset=utf-8'}));a.download='contestcheck.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
$('#history').onclick=()=>{
 work(false);app.innerHTML=`<div class="titleline"><div><div class="kicker">${esc(name)}</div><h1>변경 기록</h1></div><button id="return">${icon('left')}작업실로</button></div>
 <section class="history"><p>이 창의 기록만 표시합니다. 조건이 사라졌다면 원문이 누락되었는지 확인하세요.</p>${logs.map(z=>`<article><div>${icon('track')} ${esc(z.when)}</div><div><h3>${esc(z.title)}</h3>${z.items.map(t=>'<p>'+esc(t)+'</p>').join('')}</div></article>`).join('')}</section>`;
 $('#return').onclick=render;
};
$('#desk').onclick=render;$('#new').onclick=()=>editor(true);
$('#help').onclick=()=>popup('이용 안내',`<div class="pad guide">
<h3>1. 원문을 준비하세요</h3><p>새 검토에서 한 대회 공고와 공지, 운영진 답변을 각각 추가하세요. 일정 표의 경우 단계 제목과 날짜를 같이 넣어야 합니다. 원문 발췌가 누락되면 결과도 달라집니다.</p>
<h3>2. 실제 파일과 대조하세요</h3><p>현재 단계의 형식과 분량, 1차 필수 구성 8개 표현을 확인합니다. 내용의 품질은 판단하지 않습니다. 원문, 보류 문장, 누락 가능성이 있는 표·그림까지 직접 살펴보세요.</p>
<h3>3. 판단 근거를 남기고 다시 검사하세요</h3><p>충돌은 운영진에게 확인하세요. 복사한 문구는 자동 전송되지 않습니다. 자료 편집에서 교체하면 변경 기록에서 차이를 볼 수 있습니다. 새로고침 전 검토표를 저장하세요.</p>
<h3>예시에 사용한 자료</h3><p><a href="${home}" target="_blank" rel="noopener">DAKER 월간 해커톤 HUMAN IN THE LOOP</a> · 2026.12.26 조회. 규칙의 단계별 제출물과 상세 일정 중 일부를 발췌했습니다. 필수 구성은 제목만 인용했습니다. <a href="가상_기획서.pdf" download>가상 초안 PDF</a>는 테스트용으로 제작했습니다.</p>
<p>로컬 한국어 문장 분류와 규칙 검사를 사용합니다. 이 도구는 공식 제출이나 접수 여부를 확인하지 않습니다.</p>
</div>`);
demo();
