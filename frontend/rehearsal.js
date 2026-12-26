'use strict';
// Minute arithmetic is performed on Korean wall-clock values, independent of browser time zone.
let trials=new Map(), currentKey='', exampleCode='', serial=0;
const fmt=d=>d?d.slice(5,10).replace('-','.')+' '+d.slice(11):'미기재';
const minutesOf=x=>Date.parse(x+':00Z')/60000;
const momentAt=m=>new Date(Math.round(m)*60000).toISOString().slice(0,16);
const duration=n=>n>=1440&&n%1440===0&&n!==2880?(n/1440)+'일':n>=60&&n%60===0?(n/60)+'시간':n>=60?Math.floor(n/60)+'시간 '+(n%60)+'분':n+'분';
const cases=[
 ['hitl','HUMAN IN THE LOOP','dacon-human-in-the-loop-2026'],
 ['agent','AGENT:24','agent-24-hackathon'],
 ['minute','아이디어 챌린지','csafcas'],
 ['practice','가상 · AI 연결','']
];
const meanings={unknown:'판단 보류',blocked:'공통 시간 없음',shift:'일정 조정 필요',within:'표기 조건 안',boundary:'경계 시각',separate:'비교에서 분리'};
const votes={auto:'자동 연결',same:'같은 제출물',separate:'다른 제출물',defer:'판단 보류'};
const checkText={within:'조건 안',early:'접수 전',late:'마감 후',boundary:'경계 시각',unknown:'확인 필요'};
const groupText={disjoint:'공통 시간 없음',different:'표기 불일치',same:'마감 일치',single:'단일 근거',uncertain:'시각 확인 필요'};
function resetTrials(){trials.clear();currentKey='';serial++}
function invalidateTrials(next){
 if(data.year===next.year&&JSON.stringify(data.docs)===JSON.stringify(next.docs)){
  next.windows.push(...data.windows.filter(g=>g.paired));
 }
 const keys=new Set(next.windows.map(w=>w.key));
 for(const key of trials.keys()){
  if(!keys.has(key)||next.year!==data.year){
    const old=data.windows.find(w=>w.key===key);
    logs.unshift({when:new Date().toLocaleTimeString('ko-KR'),title:'리허설 재확인 필요',items:[(old?.stage||'일정')+' · 근거 또는 기준 연도 변경으로 이전 시각과 판단을 해제했습니다.']});
    trials.delete(key);
  }
 }
 serial++;
}
function defaultPlan(g){
 const a=g.opens&&minutesOf(g.opens), b=g.closes&&minutesOf(g.closes);
 if(g.kind==='disjoint')return momentAt((a+b)/2);
 const times=g.refs.map(z=>z.end_iso).filter(Boolean).map(minutesOf);
 if(times.length>1&&Math.max(...times)>Math.min(...times)){
  const gap=Math.max(...times)-Math.min(...times);
  return momentAt(b+Math.max(1,Math.floor(gap/2)));
 }
 if(b)return momentAt(b-10);
 return g.opens||g.year+'-01-01T10:00'
}
function lastTrialText(key=currentKey){
 const g=data.windows.find(x=>x.key===key),tr=trials.get(key);
 if(!g||!tr?.outcome)return '';
 return ['','## 제출 리허설 · '+g.stage+' · '+tr.at.replace('T',' ')+' KST',
  '기준 연도 '+data.year+' · '+[...new Set([votes[tr.decision],meanings[tr.outcome.status]])].join(' · '),
  tr.decision==='separate'?'다른 제출물로 지정해 비교 해제':tr.outcome.status==='unknown'?'판단 보류 · 근거 개별 확인':'시간 원문 · '+groupText[g.kind],
  ...g.refs.map((z,i)=>z.source+' '+z.page+'쪽 '+z.line+'행 · '+z.quote+' · '+checkText[tr.outcome.checks[i]]),
  '표기 조건만 대조합니다. 실제 접수 여부는 확인할 수 없습니다.'].join('\n')
}
function useCase(code){
 if(code===exampleCode&&!logs.slice(1).length)return;
 if(data&&(!exampleCode||!sample&&draftFile||logs.length>1)){
  popup('다른 예시 열기','<div class="pad"><p>현재 자료와 검토 기록이 초기화됩니다. 필요한 경우 검토표를 먼저 저장하세요.</p><div class="actions"><button id="saveFirst">검토표 저장</button><button class="primary" id="continueCase">예시 열기</button></div></div>');
  $('#saveFirst').onclick=download;$('#continueCase').onclick=()=>demo(code);
 }else demo(code)
}
function drawChart(g,outcome){
 const refs=g.refs.map(r=>({...r,a:r.start_iso?minutesOf(r.start_iso):null,b:r.end_iso?minutesOf(r.end_iso):null}));
 const focus=minutesOf(outcome.at);
 let points=refs.flatMap(r=>[r.a,r.b]).filter(x=>x!==null);
 if(!points.length||g.incomplete)return '<p class="proofNote">시각이 빠졌거나 기간이 유효하지 않아 시간축을 그릴 수 없습니다. 자료 편집에서 원문을 확인하세요.</p>';
 const ends=refs.map(r=>r.b).filter(x=>x!==null);
 let start=Math.min(...points),end=Math.max(...points);
 const cluster=ends.length>1?Math.max(...ends)-Math.min(...ends):0;
 if(cluster&&cluster<120&&end-start>cluster*6&&g.kind!=='disjoint')start=Math.min(...ends)-Math.max(10,cluster);
 if(end===start)start=end-60;
 if(end-start<60&&g.kind==='same')start=end-180;
 const buffer=Math.max(end-start>=40?15:5,(end-start)*.15);
 start=Math.floor(start-buffer);end=Math.ceil(end+buffer);
 const width=880,left=16;
 const x=m=>left+width*Math.max(0,Math.min(1,(m-start)/(end-start)));
 const focusX=x(focus),clamp=(q,min,max)=>Math.min(max,Math.max(min,q));
 const gap=g.kind==='disjoint',a=g.opens?minutesOf(g.opens):null,b=g.closes?minutesOf(g.closes):null;
 const height=refs.length*64+90;
 const ticks=Array.from({length:5},(_,i)=>start+Math.round((end-start)*i/4));
 const y=i=>65+i*64;
 const font='font-family="Pretendard,sans-serif"';
 const withGap=gap&&outcome.status==='blocked'&&x(a)>x(b);
 const gapFill=withGap?`<rect x="${x(b)}" y="38" width="${x(a)-x(b)}" height="${height-81}" fill="url(#hatch)"/>`:'';
 const pin=clamp(focusX,102,810);
 const svg=`<svg viewBox="0 0 912 ${height}" role="img" aria-label="출처별 제출 기간과 예정 시각 비교" ${font}>
 <defs><pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse"><path d="M0 9L9 0" stroke="#f4c5bd" stroke-width="1.5"/></pattern></defs>
 ${ticks.map(t=>`<line x1="${x(t)}" y1="40" x2="${x(t)}" y2="${height-36}" stroke="#dde4ef" stroke-dasharray="4 4"/>`).join('')}
 ${gapFill}
 <path d="M${focusX} 32V${height-41}" stroke="#152742" stroke-width="2"/>
 ${refs.map((r,i)=>{
  const yy=y(i),s=r.a===null?left:x(r.a),e=r.b===null?left+width:x(r.b);
  const color=i%2?'#008575':'#4555d7';
  return `<rect x="16" y="${yy-10}" width="880" height="20" rx="5" fill="#eff2f7"/>
   ${e>s?`<rect x="${s}" y="${yy-10}" width="${e-s}" height="20" rx="4" fill="${color}" opacity="${r.a===null?.17:1}"/>`:''}
   <path d="M${focusX} ${yy-11}v22" stroke="#152742" stroke-width="2"/>
   ${r.a===null?`<path d="M16 ${yy}H${e}" stroke="${color}" stroke-dasharray="5 5" stroke-width="2.5"/>`:''}
   ${[r.a,r.b].map((m,j)=>m!==null&&m>=start&&m<=end?`<line x1="${x(m)}" x2="${x(m)}" y1="${yy-15}" y2="${yy+15}" stroke="${color}" stroke-width="3"/><text x="${clamp(x(m),68,844)}" y="${yy+33}" text-anchor="middle" stroke="white" paint-order="stroke" stroke-width="3.5" fill="${color}" font-weight="630" font-size="15">${j?'마감':'시작'} ${end-start<1440?momentAt(m).slice(11):fmt(momentAt(m))}</text>`:'').join('')}`
 }).join('')}

 <circle cx="${focusX}" cy="32" r="4.5" fill="#152742"/>
 <rect x="${pin-91}" y="0" width="182" height="31" rx="6" fill="#192742"/>
 <text x="${pin}" y="21" fill="white" text-anchor="middle" font-size="16" font-weight="630">${focus<start?'← ':focus>end?'→ ':''}예정　${fmt(outcome.at)}</text>
 ${ticks.map((t,i)=>`<text x="${x(t)}" y="${height-5}" text-anchor="${!i?'start':i===4?'end':'middle'}" font-size="14" fill="#6b788e">${end-start<1440?momentAt(t).slice(11):fmt(momentAt(t))}</text>`).join('')}
 </svg>`;
 return `<div class="timeline"><div class="trackNames">${refs.map((r,i)=>`<div><b>${esc(r.source.split(' · ')[0])}</b><span class="tag ${outcome.checks[i]}">${checkText[outcome.checks[i]]}</span></div>`).join('')}</div>
 <div id="plot">${svg}</div></div>
 <div class="mobileBars">${refs.map((r,i)=>`<div><div class="barHead"><b>${esc(r.source)}</b><span class="tag ${outcome.checks[i]}">${checkText[outcome.checks[i]]}</span></div>
 <svg viewBox="0 0 330 27" aria-hidden="true"><path d="M0 13H330" stroke="#edf1f7" stroke-width="12"/><path d="M${r.a===null?0:x(r.a)*.36} 13H${r.b===null?330:x(r.b)*.36}" stroke="${i%2?'#008575':'#4555d7'}" stroke-width="10" ${r.a===null?'stroke-dasharray="4 3"':''}/><path d="M${focusX*.36} 0v27" stroke="#192742" stroke-width="2.5"/></svg><small>${r.start_iso?fmt(r.start_iso)+' 시작':'시작 미기재'} · ${r.end_iso?fmt(r.end_iso)+' 마감':'마감 미기재'}</small></div>`).join('')}</div>
 <div class="axisLegend">${refs.some(r=>!r.start_iso)?'점선은 시작 미기재 · ':''}${withGap?'<span>사선은 두 안내 사이의 공백 · </span>':''}${focus<start||focus>end?'예정 시각이 표시 구간 밖입니다. ':''}마감 부근 확대 · KST</div>`
}
function yearClash(g){
 const years=g.refs.filter(r=>r.end_iso&&r.value.split(' ')[0].length===10).map(r=>r.end_iso.slice(0,4));
 return years.length>0&&g.refs.some(r=>r.end_iso&&r.value.split(' ')[0].length===5&&!years.includes(r.end_iso.slice(0,4)));
}
function diagnosis(g,tr){
 const o=tr.outcome;
 if(tr.noMatch&&g.refs.length===1)return ['비교할 다른 근거를 선택하지 않았습니다','판단 보류','현재 한 곳의 시간 조건만 표시합니다. 자료를 추가하거나 ‘비교할 원문 찾기’에서 다시 선택하세요.'];
 if(yearClash(g)&&!['defer','separate'].includes(tr.decision))return ['원문과 기준 연도가 다릅니다','연도 확인','연도가 생략된 마감과 명시된 마감의 연도가 다릅니다. 자료 편집에서 마감 연도를 확인하세요.'];
 if(o.status==='blocked')return ['공통으로 제출할 시간이 없습니다',duration(o.gap_minutes)+' 차이','한쪽 마감이 다른 쪽 시작보다 '+duration(o.gap_minutes)+' 빠릅니다. 같은 대상에 적용되는지 운영진에게 확인하세요.'];
 if(o.status==='separate')return ['서로 다른 제출물로 분리했습니다','비교 해제','원문은 유지하고 두 조건을 하나로 합치지 않습니다. 각 자료의 날짜를 따로 확인하세요.'];
 if(o.status==='unknown'&&g.refs.length===1&&!g.incomplete&&$('#bridge'))return ['다른 안내에도 같은 제출물이 있을까요?','추가 확인','위의 두 원문 확인을 눌러 같은 용도로 분류된 문장을 비교해 보세요.'];
 if(o.status==='unknown'&&g.refs.length===1)return ['원문을 더 확인해야 합니다','확인 필요','날짜와 시각, 제출 대상을 확인하고 자료 편집에서 공고나 일정을 추가하세요.'];
 if(o.status==='unknown')return [tr.decision==='auto'&&g.needs_confirmation?'같은 제출물의 안내인가요?':'예정 시각을 판단할 수 없습니다','확인 필요',g.incomplete?'시각이 없거나 시작과 마감이 역전됐습니다. 원문을 확인하세요.':'원문 제목과 날짜를 대조하고 같은 제출물인지 선택하세요. 접수 여부는 확정하지 않습니다.'];
 if(o.status==='shift')return [o.minutes<0?'가장 이른 마감보다 '+duration(-o.minutes)+' 늦습니다':'아직 접수가 시작되지 않았습니다','조건 이탈',o.checks.includes('late')?'예정 시각을 앞당겨 다시 확인하세요. 추천 시각은 업로드 시간을 보장하지 않습니다.':'선택한 시각에 접수가 시작되지 않은 안내가 있습니다.'];
 if(o.status==='boundary')return ['시작 또는 마감과 같은 분입니다','경계 확인','초 단위의 접수 규칙을 알 수 없습니다. 경계에서 떨어진 시각으로 다시 확인하세요.'];
 return ['명시된 시간 조건 안에 있습니다','조건 안',g.refs.length===1?'한 곳의 조건만 확인했습니다. 비교할 원문을 추가하거나 직접 찾아보세요.':g.kind==='different'?'계획을 옮겨도 원문의 시간 차이는 남습니다. 운영진에게 정확한 마감을 확인하세요.':'시간 조건만 비교한 결과입니다. 실제 접수창과 파일 조건은 따로 확인하세요.'];
}
function showRehearsal(){
 if(!data)return;
 $$('nav button').forEach(b=>b.classList.toggle('active',b.id==='rehearsal'));
 const groups=data.windows;
 const g=groups.find(r=>r.key===currentKey)||groups[0];
 currentKey=g?.key||'';
 const example=cases.find(c=>c[0]===exampleCode);
 const title=example?'예시로 연습':'내 자료로 검토';
 const base=example?.[2]?'https://daker.ai/public/hackathons/'+example[2]:'';
 const other=g&&!g.paired?groups.filter(w=>!w.paired&&w!==g).flatMap(w=>w.refs):[];
 const anchor=g?.refs.find(r=>r.target_hint!=='기타'&&other.some(o=>o.target_hint===r.target_hint));
 const files=g?.stage===target&&data.draft?data.rows.filter(r=>r.kind!=='deadline'&&[target,'공통'].includes(r.stage)&&state(r)==='missing'):[];
 app.innerHTML=`
 <div class="caseBar"><div class="caseTabs"><b>${title}</b>${cases.map(([id,label])=>`<button data-case="${id}" aria-pressed="${id===exampleCode}">${label}</button>`).join('')}</div>
 <button class="plain" id="planEdit">${icon('edit',16)} 자료 편집</button></div>
 ${g?`<section class="sim">
 <div class="simTop"><div><span class="meta">${esc(name)}　/　제출 리허설</span>
 <div class="stageLine"><select id="pick" aria-label="리허설 대상">${groups.map(w=>`<option value="${w.key}" ${w===g?'selected':''}>${esc(w.stage==='공통'?'제출 대상 확인':w.stage)}</option>`).join('')}</select>
 <span id="rawState"></span></div></div>
 <div class="when"><label for="planned">제출 예정 시각 <small>KST</small></label><input id="planned" type="datetime-local" min="2000-01-01T00:00" max="2099-12-31T23:59"></div></div>
 ${anchor&&!trials.get(g.key)?.noMatch?`<button class="bridge" id="bridge">${icon('review',18)} AI가 다른 묶음에서도 ‘${esc(hint(anchor))}’ 후보를 찾았습니다. 두 원문 확인 ${icon('right',16)}</button>`:''}
 <div class="outcome" role="status"><h1 id="answer">시간 조건을 비교하고 있습니다</h1><p id="reason"></p></div>
 ${files.length?`<button id="fileRisk">${icon('missing',16)} ${esc(data.draft.name)} · 확인할 항목 ${files.length}건　${esc(files[0].title)} ${icon('right',16)}</button>`:''}
 <div id="chart"></div>
 <div class="simActions"><div class="shifts"><button id="earlier">−10분</button><button id="later">+10분</button><button class="plain" id="suggest"></button></div><div class="actions"><button id="keepTrial">${icon('bookmark',16)}판단 기록</button><button class="primary" id="previewQ">${icon('copy',16)}문의 초안 검토</button></div></div>
 </section>
 <div class="proofBar"><div><h2>연결한 원문 <span>${g.refs.length}개</span></h2>
 <p>${g.paired?'선택한 두 문장만 별도로 대조합니다. 기준 '+data.year+'년 · ':g.has_assumption?'생략된 마감 연도는 '+data.year+'년으로 가정했습니다. ':''}자료 편집에서 연도와 출처별 단계를 바꿀 수 있습니다.</p></div>
 <div class="decisions" role="group" aria-label="원문 관계 선택">
 ${groups.filter(w=>!w.paired).reduce((n,w)=>n+w.refs.length,0)>1?'<button id="searchPair" class="plain">'+icon('review',16)+'비교할 원문 찾기</button>':''}
 ${g.refs.length<2?'':['same','separate','defer'].map(x=>`<button data-vote="${x}">${votes[x]}</button>`).join('')}</div></div>
 <div class="proofList">${g.refs.map((r,i)=>`<div class="proof"><div class="proofHead"><b>${icon('file',16)} ${esc(r.source)}${edited(r)?' · 편집됨':''}</b><small>${r.page}쪽 · ${r.line}행</small></div><p>${esc(r.context||r.source)}</p><blockquote>${esc(r.quote)}</blockquote>
 <details><summary>연결 근거 보기</summary><p>${esc(r.method)} · ${esc(r.stage)}<br>AI 문장 의도 ${intents[r.model]} · 제출물 용도 후보 ${esc(hint(r))}<br>숫자와 기간은 원문에서 계산했습니다. 사용자가 대상을 다시 지정할 수 있습니다.</p></details></div>`).join('')}</div>
 <div id="notice" class="sourceInfo">${base?`<a target="_blank" rel="noopener" href="${base}">DAKER 공고 ↗</a>　2026.12.26 조회 · 공개 자료 일부 · `:exampleCode==='practice'?'가상 예시 · 실제 공고와 무관합니다. ':''}시각은 가정이며 실제 접수를 보장하지 않습니다.</div>
 `:'<section class="empty noTime"><h2>비교할 제출 시각이 없습니다</h2><p>자료 편집에서 단계 제목과 날짜, 시각을 함께 넣어 주세요. 날짜가 없는 조건은 원문·파일 검토에 있습니다.</p></section>'}
 <div class="foot"><button id="goFile" class="plain">${icon('docs',16)} ${esc(target)} 원문·파일 검토 ${icon('right',15)}</button><button class="plain" id="saveSummary">${icon('export',16)} 검토표 저장</button></div>`;
 $$('.caseTabs [data-case]').forEach(b=>b.onclick=()=>useCase(b.dataset.case));
 $('#planEdit').onclick=()=>editor(false);$('#saveSummary').onclick=download;
 $('#goFile').onclick=()=>{tab='all';mobileDetail=false;selected=data.rows.find(r=>r.stage===target&&r.state==='missing')?.id||'';render();window.scrollTo(0,0)};
 if(!g)return;
 if($('#fileRisk'))$('#fileRisk').onclick=()=>{
  tab='all';mobileDetail=true;selected=files[0].id;render();
  window.scrollTo(0,0);if(matchMedia('(max-width:800px)').matches)$('#detail').scrollIntoView();
 };
 if($('#bridge'))$('#bridge').onclick=()=>chooseEvidence(anchor);
 if($('#searchPair'))$('#searchPair').onclick=()=>chooseEvidence(g.refs[0]);
 const tr=trials.get(g.key)||{at:defaultPlan(g),decision:'auto'};
 trials.set(g.key,tr);
 $('#planned').value=tr.at;
 $('#pick').onchange=e=>{currentKey=e.target.value;showRehearsal()};
 const refresh=()=>evaluatePlan(g,tr);
 $('#planned').oninput=()=>{tr.at=$('#planned').value;refresh()};
 function move(m){if(!Number.isFinite(m))return;tr.at=momentAt(m);$('#planned').value=tr.at;refresh()}
 $('#earlier').onclick=()=>move(minutesOf(tr.at)-10);
 $('#later').onclick=()=>move(minutesOf(tr.at)+10);
 $('#suggest').onclick=()=>{if(tr.outcome?.suggestion)move(minutesOf(tr.outcome.suggestion))};
 $$('[data-vote]').forEach(b=>b.onclick=()=>{
  tr.decision=tr.decision===b.dataset.vote?'auto':b.dataset.vote;
  logs.unshift({when:new Date().toLocaleTimeString('ko-KR'),title:'원문 관계 변경',items:[g.stage+' · '+votes[tr.decision]]});
  refresh();
 });
 $('#keepTrial').onclick=()=>{
  if(!tr.outcome)return;
  logs.unshift({when:new Date().toLocaleTimeString('ko-KR'),title:'제출 리허설 기록',items:lastTrialText().split('\n').filter(Boolean)});
  toast('변경 기록에 저장했습니다. 창을 닫기 전 검토표를 내려받으세요.');
 };
 $('#previewQ').onclick=()=>question(g,tr);
 refresh();
}
async function evaluatePlan(g,tr){
 const request=++serial;
 tr.outcome=null;
 $('#previewQ').disabled=$('#keepTrial').disabled=true;
 $('#suggest').hidden=true;
 delete $('#answer').dataset.status;
 $$('[data-vote]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.vote===tr.decision));
 try{
  if(!$('#planned').validity.valid||!tr.at)throw Error('예정 시각을 입력하세요.');
  const res=await fetch('/api/rehearse',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
   year:data.year,decision:yearClash(g)&&tr.decision!=='separate'?'defer':tr.decision,needs_confirmation:g.needs_confirmation||tr.noMatch===true||!!($('#bridge')&&g.refs.length===1),at:tr.at,
   refs:g.refs.map(({start,value})=>({start,value}))
  })});
  if(request!==serial||!$('#planned'))return;
  if(!res.ok)throw Error('시간 조건을 확인할 수 없습니다. 시각을 확인하고 긴 문서는 나눠 넣어 주세요.');
  const reply=await res.json();
  if(request!==serial||!$('#planned'))return;
  tr.outcome=reply.outcome;
  const o=tr.outcome, [headline,flag,why]=diagnosis(g,tr);
  $('#answer').textContent=headline;
  $('#reason').textContent=(o.status==='within'&&o.minutes>0?'가장 이른 마감까지 '+duration(o.minutes)+' 남았습니다. ':'')+why;
  $('#rawState').className='rawState '+(['separate','unknown'].includes(o.status)?'':g.kind);
  $('#rawState').textContent=tr.decision==='separate'?'비교 해제':tr.decision==='defer'||(o.status==='unknown'&&!g.incomplete)?'연결 확인 필요':groupText[g.kind];
  if(yearClash(g)&&tr.decision!=='separate')$('#rawState').textContent='연도 확인 필요';
  if(tr.noMatch)$('#rawState').textContent='다른 근거 없음';
  $('#chart').innerHTML=yearClash(g)?'':drawChart(g,o);
  $('#keepTrial').disabled=false;
  $('#previewQ').disabled=['unknown','separate'].includes(o.status);
  if(o.suggestion&&o.suggestion!==tr.at&&o.status!=='within'){
   $('#suggest').hidden=false;
   $('#suggest').textContent=fmt(o.suggestion)+'으로 이동';
  }
  $('#answer').dataset.status=o.status;
 }catch(e){
  if(request!==serial||!$('#answer'))return;
  $('#answer').textContent='리허설을 진행할 수 없습니다';
  $('#reason').textContent=e.message;$('#chart').innerHTML='';$('#rawState').textContent='';
 }
}
function question(g,tr){
 const q='안녕하세요. '+(g.stage==='공통'||g.paired?'산출물':g.stage)+' 제출 시간에 관해 문의드립니다.\n'+g.refs.map((z,i)=>'근거 '+(i+1)+(edited(z)?' (편집한 자료)':'')+(z.automatic_stage?' (단계 직접 지정)':'')+' · '+z.quote).join('\n')+'\n'+(tr.outcome.status==='blocked'?'한쪽 마감이 다른 안내의 시작보다 '+duration(tr.outcome.gap_minutes)+' 앞선 것으로 읽힙니다. ':'')+(exampleCode==='hitl'&&g.stage==='최종 발표자료'?'3차 프로토타입 제출팀과 오프라인 진출자에게 같은 접수 기간이 적용되나요? 각 대상의 접수 시작과 마감 시각(KST)을 확인 부탁드립니다.':'각 안내의 적용 대상과 실제 접수 시작·마감 시각(KST)을 확인 부탁드립니다.');
 popup('문의 초안 검토',`<div class="pad"><p>마감 기준 ${data.year}년 가정 · ${votes[tr.decision]}. 원문과 공개 범위를 확인하고 출처를 적어 주세요. 복사만 하며 게시하지 않습니다.</p><textarea id="question" rows="9" aria-label="문의 초안">${esc(q)}</textarea><p id="copyHint"></p><button id="copy" class="primary">검토한 문구 복사</button></div>`);
 $('#copy').onclick=async()=>{if(!$('#question').value.trim()){$('#copyHint').textContent='문구를 입력하세요.';return}
 try{await navigator.clipboard.writeText($('#question').value);modal.close();toast('문의 초안을 복사했습니다.')}
 catch{$('#question').select();$('#copyHint').textContent='선택한 문장을 직접 복사하세요.'}}
}
$('#rehearsal').onclick=showRehearsal;
demo();

// A selected pair is an extra scenario. It never overwrites the extracted evidence.
function hint(r){return (r.target_hint||'기타').replace(/^([123]차|최종) /,'').replace('기타','직접 확인')}
function chooseEvidence(first){
 const refs=data.windows.filter(g=>!g.paired).flatMap(g=>g.refs);
 const sentence=r=>[r.context,r.quote].filter(Boolean).join(' · ');
 const describe=r=>esc(r.source)+'　'+r.page+'쪽 '+r.line+'행'+(edited(r)?' · 편집됨':'');
 const options=refs.map((r,i)=>`<option value="${i}" ${r.rid===first.rid?'selected':''}>${describe(r)} · ${esc(r.context||r.quote)}</option>`).join('');
 popup('비교할 원문 찾기',`<div class="pad match">
 <label>기준 원문<select id="anchor">${options}</select></label>
 <blockquote id="anchorText"></blockquote>
 <p id="typeRank" aria-live="polite"></p>
 <div id="rankList"></div>
 </div><div class="modalbottom"><button id="noPair">맞는 근거 없음</button><button id="tryPair" class="primary" disabled>두 원문만 대조</button></div>`);
 let round=0,base,pool,chosen;
 const list=$('#rankList'),why=$('#typeRank'),button=$('#tryPair');
 function order(){
  ++round;
  base=refs[Number($('#anchor').value)];
  pool=refs.filter(r=>r.rid!==base.rid);
  chosen=null;button.disabled=true;list.innerHTML='';why.textContent='같은 대회에서 비슷한 표현을 찾고 있습니다.';
  $('#anchorText').textContent=sentence(base);
  if(base.target_hint!=='기타')pool.sort((a,b)=>Number(base.target_hint===b.target_hint)-Number(base.target_hint===a.target_hint));
  const ranking=pool.map((_,i)=>i);
  why.textContent='AI 용도 후보 · '+hint(base)+'　같은 용도여도 단계가 다를 수 있습니다. 비교할 한 줄을 고르세요.';
  list.innerHTML=ranking.map((i,j)=>`<label class="candidate"><input type="radio" value="${i}" name="candidate"><span><small>${esc(hint(pool[i]))}　·　${describe(pool[i])}</small>${esc(sentence(pool[i]))}</span></label>`).join('');
  list.onchange=e=>{chosen=pool[+e.target.value];button.disabled=false};
 }
 $('#anchor').onchange=order;
 $('#noPair').onclick=()=>{
  logs.unshift({when:new Date().toLocaleTimeString('ko-KR'),title:'연결할 근거 없음',items:[base.source+' · '+sentence(base)+' · 새 비교를 만들지 않았습니다.']});
  const active=data.windows.find(w=>w.key===currentKey);
  if(active?.refs.length===1&&active.refs[0].rid===base.rid){
    trials.get(currentKey).noMatch=true;modal.close();showRehearsal();
  }else modal.close();
  toast('비교를 추가하지 않았습니다. 기존 원문은 유지됩니다.');
 };
 button.onclick=async()=>{
  const token=++round,pair=[base,chosen],bounds=pair.map(({start,value})=>({start,value}));
  button.disabled=true;
  try{
   const res=await fetch('/api/rehearse',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({refs:bounds,year:data.year,at:data.year+'-01-01T10:00',decision:'defer'})});
   if(!res.ok)throw Error();
   const w=(await res.json()).window;
   if(token!==round||!modal.open||!button.isConnected)return;
   const key='pair-'+pair.map(z=>z.rid).sort().join('-');
   const existing=data.windows.find(g=>g.key===key);
   if(!existing){
    const number=data.windows.filter(g=>g.paired).length+1;
    w.refs=pair.map((r,i)=>({...r,...w.refs[i]}));
    data.windows.push({...w,stage:'직접 비교 '+number,paired:true,key,needs_confirmation:true});
   }
   const previous=trials.get(currentKey);
   if(previous)delete previous.noMatch;
   currentKey=key;
   logs.unshift({when:new Date().toLocaleTimeString('ko-KR'),title:'원문 두 곳 직접 선택',items:pair.map(r=>r.source+' · '+sentence(r))});
   modal.close();showRehearsal();window.scrollTo(0,0);
  }catch{why.textContent='시간을 불러오지 못했습니다. 자료를 확인한 후 다시 시도하세요.';button.disabled=false}
 };
 order()
}
