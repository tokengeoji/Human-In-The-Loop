"""Inspection primitives. One contest per run. Never resolve conflicting evidence by date order."""
import re
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
from .classifier import predict

TOPICS = {
    '제안 요약': ['제안 요약','서비스 개요','프로젝트 요약','제안 개요'],
    '문제 정의 및 근거': ['문제 정의','문제 상황','문제의 근거','사용자 문제'],
    '핵심 기능': ['핵심 기능','주요 기능','핵심 해결'],
    'AI 활용 계획': ['AI 활용','AI 처리','인공지능 활용','AI 적용','모델 설계'],
    '사용자 시나리오': ['사용자 시나리오','이용 시나리오','사용자 여정','사용자 흐름'],
    'UX/UI 설계 방향': ['UX/UI','UI/UX','화면 설계','화면 구성','인터페이스 설계'],
    '구현 계획': ['구현 계획','개발 계획','구현 일정','개발 일정','구현 로드맵'],
    '기대 효과 및 검증 계획': ['기대 효과','검증 계획','평가 설계','효과 검증','검증 실험'],
}
STAGES=['1차 기획서','2차 설계서','3차 프로토타입','최종 발표자료','참가 신청','공통']
DATE = re.compile(r'(?:(20\d{2})\s*[년./-]\s*)?(\d{1,2})\s*[월./-]\s*(\d{1,2})(?![\d차]|\s*(?:[mMgGkK][bB]|쪽|페이지|장|%))\s*(?:일|\.)?\s*(?:\([월화수목금토일]\))?\s*(?:(오전|오후)\s*)?(?:(\d{1,2})(?::|시\s*)(\d{1,2})?분?)?')
LABEL={'deadline':'마감','format':'파일 형식','pages':'쪽수 상한','mb':'파일 용량','content':'필수 구성','link':'링크 제출'}
def compact(text):
    return re.sub(r'[\W_]+','',text.lower())
def scope(line, current):
    s=compact(line)
    if re.search('발표자료|발표슬라이드|발표제출|발표파일|최종발표|4차',s):return STAGES[3]
    if '2차' in s or '설계서' in s:return STAGES[1]
    if '3차' in s or '프로토타입' in s:return STAGES[2]
    if '1차' in s or '기획서' in s or '제안서' in s:return STAGES[0]
    if '참가신청' in s or '참가접수' in s:return STAGES[4]
    return current

def when(match):
    year,month,day,half,hour,minute=match.groups()
    h=int(hour or 0)
    if half:
        if not 1<=h<=12: raise ValueError
        h=h%12+(12 if half=='오후' else 0)
    dt=datetime(int(year or 2000),int(month),int(day),h,int(minute or 0))
    return (year+'.' if year else '')+dt.strftime('%m.%d')+(dt.strftime(' %H:%M') if hour else '')

def inverted(start, end):
    # Without a year, December -> January can be a valid cross-year period.
    a,b=start.split(),end.split()
    if len(a[0])==len(b[0])==10:
        if a[0]!=b[0]:return a[0]>b[0]
    elif a[0][-5:-3]!=b[0][-5:-3]:
        return False
    if a[0][-5:]!=b[0][-5:]:return a[0][-5:]>b[0][-5:]
    return len(a)==len(b)==2 and a[1]>b[1]

def extract(sources):
    facts=[]; unsure=[]
    for src in sources:
        stage=scope(src['name'],'공통')
        section=False
        lines=[(p,n,x.strip()) for p,page in enumerate(src['pages'],1)
               for n,x in enumerate(page.splitlines(),1) if x.strip()]
        context=''
        scores=predict([x for _,_,x in lines])
        for (p,n,x),(typ,score) in zip(lines,scores):
            ref=dict(source=src['name'],page=p,line=n,quote=x,model=typ,score=round(float(score),3))
            before=len(facts)
            heading=bool(re.search(r'(?:^|\s)[1-4]차|발표\s*자료|(?:제안서|기획서|설계서|참가\s*신청)\s*(?:제출|기간|마감)|참가\s*접수',x))
            if heading and len(x)<65 and not DATE.search(x):
                stage=scope(x,stage)
                section=False
                context=x
            if re.search(r'(필수\s*(?:구성|항목|목차|내용)|포함할\s*내용)',x):
                section=True
            local=scope(x,stage) if not section else stage
            if stage==STAGES[3] and '프로토타입' in x and not re.search(r'3차',x):local=stage
            if re.search(r'[,，]\s*(?:URL|링크|동영상|시연|데모).{0,8}선택',x,re.I):
                x=x.split(',')[0].split('，')[0]
            if len(x)>2400:
                ref.update(stage=local,context=context)
                unsure.append(ref)
                continue
            ref.update(stage=local,context=context)
            def add(kind,value,**extra):
                facts.append(dict(ref,kind=kind,value=value,**extra))
            if re.search(r'선택\s*(?:제출|사항|항목)|\(선택\)|권장|선택적|필수.{0,5}아닙|필요\s*없|제한\s*없|금지|제외|불가|취소|예시\s*[:：]|않아도|선택입|가산점|제출 여부|다운로드|불필요|면제|소스\s*코드.{0,5}ZIP',x):
                if re.search(r'필수|불가|금지|제외|취소|선택',x):unsure.append(ref)
                continue
            x=re.sub(r'정오', '12:00', x)
            dates=list(DATE.finditer(x))
            is_end=bool(re.search('마감|기한|까지|제출|접수|신청',x+' '+context)) or typ=='deadline'
            if dates and is_end and not re.search('평가|심사|발표일|개회|수상|시작일|오픈',x):
                try:
                    if len(dates)>2 or len(dates)==2 and not re.search('~|∼|부터|–| — | - ',x):
                        raise ValueError
                    values=[when(d) for d in dates]
                    if len(values)==2 and inverted(*values):
                        unsure.append(dict(ref,reason='마감이 접수 시작보다 이릅니다. 날짜와 연도를 확인하세요.'))
                        continue
                    same_day=re.search(r'[,，]\s*([^,，]*?)같은\s*날\s*(\d{1,2}):(\d{2})',x)
                    if same_day and len(values)==1:
                        t=datetime(2000,1,1,int(same_day[2]),int(same_day[3])).strftime('%H:%M')
                        add('deadline',values[0],stage=scope(x[:dates[0].start()],stage))
                        add('deadline',values[0].split(' ')[0]+' '+t,stage=scope(same_day[1],stage))
                    else:
                        add('deadline',values[-1],start=values[0] if len(values)>1 else '')
                except ValueError:
                    unsure.append(ref)
            if re.search('이내|이하|최대|상한|한도|제한|넘지|초과할 수 없',x) and not re.search('이상|최소|미만',x):
                for v,u in re.findall(r'(\d+(?:\.\d+)?)\s*(쪽|페이지|[mM][bB]|장|[pP]\b)',x):
                    if u=='장' and re.search('그림|사진|도표|이미지|배너',x):
                        unsure.append(ref)
                        continue
                    add('mb' if u.lower()=='mb' else 'pages',float(v))
            if re.search('제출|필수|파일|양식|기획서|발표자료|슬라이드|형식|자료|설계서',x) or typ=='format':
                formats=re.findall(r'(?<![a-zA-Z])(?:pdf|pptx?|docx|hwp[x]?|zip|md|txt)(?![a-zA-Z])',x,re.I)
                if re.search(r'변환|내보내',x) and len(formats)>1:
                    formats=formats[-1:]
                if len(set(z.upper() for z in formats))==1:
                    add('format',formats[0].upper())
                elif formats: unsure.append(ref)
                if re.search('URL|웹 링크',x,re.I):add('link','URL')
            if local in (STAGES[0],STAGES[-1]) and len(x)<65 and (section or typ=='content' or re.search('필수|포함|작성',x)):
                for title,aliases in TOPICS.items():
                    if any(compact(a) in compact(x) for a in aliases) and not re.search(r'배점|점수|평가\s*항목|\d+점',x):
                        add('content',title)
            if len(facts)==before and (not unsure or ref != unsure[-1]) and x!=context and not re.search(r'기획서 필수 구성',x) and (typ!='other' or re.search('필수|마감|기한|제출|이하|미만|이내',x)):
                unsure.append(ref)
    return facts,unsure

def dates_differ(values):
    pieces=[s.split(' ') for s in values]
    days=[s[0].split('.') for s in pieces]
    return any(len(group)>1 for group in (
      {tuple(d[-2:]) for d in days},{d[0] for d in days if len(d)>2},{s[1] for s in pieces if len(s)>1}))

class MixedStageError(ValueError):
    pass

def inspect(sources, draft=None, target='1차 기획서'):
    facts,unsure=extract(sources)
    # Optional participant action. Keep the automatic stage and the source unchanged.
    overrides={doc['name']:doc['manual'] for doc in sources if doc.get('manual') in STAGES}
    for name in overrides:
        stages={f['stage'] for f in facts if f['source']==name and f['stage']!='공통'}
        if len(stages)>1:
            raise MixedStageError('여러 단계가 감지된 출처입니다. 자동 분류를 유지하거나 단계별로 나눠 넣으세요.')
    for f in facts:
        if f['source'] in overrides:
            f['automatic_stage']=f['stage']
            f['stage']=overrides[f['source']]
    groups=defaultdict(list)
    for f in facts:
        groups[(f['stage'],f['kind'],f['value'] if f['kind']=='content' else '')].append(f)
    rows=[]
    lines=[(i,line.strip(),compact(line)) for i,page in enumerate(draft['pages'],1) for line in page.splitlines() if line.strip()] if draft else []
    headings={compact(title) for title in TOPICS}|{compact(a) for synonyms in TOPICS.values() for a in synonyms}
    for (stage,kind,topic),refs in groups.items():
        vals=list(dict.fromkeys(f['value'] for f in refs))
        v=vals[0]
        title=topic or (stage+' 마감' if kind=='deadline' else LABEL[kind])
        state='review'; finding='직접 확인'; fix='원문과 실제 제출 조건을 확인하세요.'
        conflict=dates_differ(vals) if kind=='deadline' else len(vals)>1
        hit=None
        if conflict:
            state='conflict'
            finding='  /  '.join(map(str,vals))
            fix='두 원문을 함께 인용해 운영진에게 문의하세요. 답변 전에는 어느 한쪽도 확정하지 않습니다.'
        elif kind=='deadline':
            finding=str(v)
            if any(len(s.split(' ')[0])==5 or ' ' not in s for s in vals):
                fix='일부 원문에 연도 또는 시각이 없습니다. 대회 기간과 시간대를 확인하세요.'
            else:fix='추출한 날짜를 원문과 대조하고 개인 일정에 반영하세요.'
        elif kind=='link':
            finding='URL 필수 여부 확인'
            fix='제출 화면에서 링크의 공개 범위와 접속 가능 여부를 확인하세요.'
        elif stage not in (target,'공통'):
            finding='다른 단계 · '+str(v)
            fix='대상 단계를 바꿔 해당 파일을 점검하세요.'
        elif not draft:
            finding='파일 없음'
            fix='검토할 제출 파일을 추가하세요.'
        elif kind=='content':
            match=[]
            for pos,(i,line,key) in enumerate(lines):
                if re.search(r'미정|미작성|작성\s*예정|아직.{0,5}없|추후\s*작성|준비\s*중|작성\s*필요',line):
                    continue
                if not any(compact(alias) in key for alias in TOPICS[v]):
                    continue
                if key.lstrip('0123456789') in headings:
                    if pos+1>=len(lines):continue
                    _,body,following=lines[pos+1]
                    if following.lstrip('0123456789') in headings or len(following)<3 or re.search(r'미정|미작성|작성\s*예정',body):continue
                    line+=' · '+body
                # A complete section name outweighs an incidental short alias elsewhere.
                match.append((compact(v) not in key,len(line),i,line))
            if match:
                _,_,page,text=min(match)
                hit={'page':page,'quote':text[:260]}
                finding=f'{page}쪽에서 표현 발견'
                fix='제목이 같은 것만으로 내용이 충분한지 알 수 없습니다. 본문과 원문을 대조하세요.'
            else:
                state='missing'
                finding='본문 단서 미발견'
                fix=f'「{v}」 본문을 찾아 확인하세요. 빠졌다면 해당 단락을 추가하고 다시 검사하세요.'
        else:
            if kind=='format':
                actual=draft['format']; ok=actual==v
                finding=f'{actual} · 요구 {v}'
                fix=f'{v} 형식으로 내보낸 파일을 다시 넣으세요.'
            if kind=='mb':
                actual=draft['size']; ok=actual<=v*1_000_000
                finding=f'{actual/1e6:.3f} MB / {v:g} MB'
                fix='이미지를 압축하고 내보낸 파일의 크기를 다시 확인하세요.'
            if kind=='pages':
                ok=draft['format']=='PDF' and len(draft['pages'])<=v
                finding=(f"{len(draft['pages'])}쪽 / {v:g}쪽" if draft['format']=='PDF' else 'PDF만 쪽수 확인 가능')
                fix='PDF로 내보내고 분량을 확인하세요.'
            state='ok' if ok else 'missing'
            if ok:fix='현재 파일이 추출한 조건을 충족합니다. 파일이 바뀌면 다시 검사하세요.'
        uid=f'{stage}|{kind}|{topic}'
        signature=sha256(str((refs,finding,draft['hash'] if draft and kind!='deadline' else '')).encode()).hexdigest()[:16]
        rows.append(dict(id=uid,signature=signature,title=title,stage=stage,kind=kind,state=state,finding=finding,fix=fix,refs=refs,hit=hit))
    rows.sort(key=lambda r:['conflict','missing','review','ok'].index(r['state']))
    return {'rows':rows,'unsure':unsure,'fact_count':len(facts)}
