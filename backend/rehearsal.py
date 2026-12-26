"""Compare submission windows. Yearless deadlines are scenarios, never inferred official dates."""
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits

from .engine import DATE, STAGES, compact, when, MixedStageError
from .classifier import predict

# Authored task vocabulary and deterministic synthetic sentence templates.
# No dates, competition-specific titles, or participant documents are fitted.
TITLES = {
    STAGES[0]: '아이디어기획안 기획안 기획서 사업제안서 제안서 사업계획서 예선제안 아이디어설명서 예선기획서 기획문서 서비스기획서',
    STAGES[1]: 'UX설계서 UI설계서 UXUI설계 디자인설계 설계자료 화면디자인 설계서 와이어프레임 화면설계 UX시안 디자인시안',
    STAGES[2]: 'MVP 프로토타입 서비스링크 배포주소 구현결과 시제품 데모앱 작동모델 프로토타입구현 MVP산출물 구현물',
    STAGES[3]: '발표용자료 발표파일 발표PPT 발표슬라이드 발표문 최종발표자료 발표자료 피치덱 발표덱 본선발표본 발표용PDF',
    STAGES[4]: '참가접수 참가등록 참가신청 참가신청서 개인등록 참가자모집 참여신청 접수신청 지원서 대회신청 사전등록',
    '영상': '소개영상 시연동영상 시연영상 동영상 홍보영상 데모영상 데모비디오 소개비디오 발표영상 시연비디오',
    '코드': '코드 소스코드 실행코드 저장소 코드저장소 소스파일 깃허브 코드파일 분석코드 원천코드',
    '기타': '접수 제출 마감 등록 대회일정 심사기간 종료 평가 본선 안내 공지 규정 신청방법 일정표 신청기간 자료 산출물',
}
PATTERNS = ('{}', '{}접수일', '{}제출', '{}마감', '{}최종등록', '{}을올려주세요')
DATE_TAG = re.compile(r'마감|기한|종료|까지|제출|접수|신청|등록|모집|기간|업로드|납품|송부|제한일|응모')
START = re.compile(r'시작|개시|오픈|부터|이후')
IGNORE = re.compile(r'시상|개회|접근\s*가능|접속\s*가능|링크\s*유지|발표일|결과\s*발표|투표|평가\s*기간|평가\s*마감|심사\s*마감|심사\s*기간|설명회|오리엔테이션|심사\s*종료|예시\s*[:：]|취소|철회|폐기')
GAP = re.compile(r'[~∼〜–—-]|부터')
SHORT_END = re.compile(
    r'(?:(\d{1,2})\s*일(?:\s*\([월화수목금토일]\))?\s*)?'
    r'((?:오전|오후)?\s*\d{1,2}(?::\d{2}|시(?:\s*\d{1,2}분)?))(?![\d:])'
)
# Single letter pairs such as PT also occur in Korean presentation titles.
# A suffix after the date, or an explicit time-zone qualifier, disambiguates them.
FOREIGN_ZONE = re.compile(
    r'(?<![A-Za-z])(?:UTC|GMT|[PMCE][DS]T|JST|CET|CEST|BST|IST|HKT|SGT|AEST|AEDT)(?![A-Za-z])'
    r'|한국\s*시간이\s*아닌|미국\s*(?:동부|서부)\s*(?:시간|시각)|현지\s*(?:시간|시각)', re.I)
SHORT_ZONE = re.compile(r'(?<![A-Za-z])[PMCE]T(?![A-Za-z])', re.I)
HARD = [
    ('영상',r'영상|비디오'),
    ('코드',r'소스코드|코드파일|깃허브|깃랩|github|gitlab|bitbucket|코드제출|코드마감|(?:코드|소스|git|깃)저장소|저장소(?:링크|url|주소)'),
    ('데이터',r'데이터셋|데이터파일|원자료'),
    ('중간 보고서',r'(?:중간|진행|경과)(?:결과|진행|성과)?(?:보고서|리포트)'),
    ('최종 보고서',r'최종(?:결과|성과)?(?:보고서|리포트)'),
    ('보고서',r'보고서|리포트'),
    (STAGES[4],r'참가신청|참가접수|참가등록|참여신청|참가자모집'),
    (STAGES[3],r'발표자료|발표파일|발표슬라이드|발표용|발표ppt|피치덱|최종발표|최종p?pt|p?pt자료'),
    (STAGES[1],r'설계서|uxui|화면설계|디자인시안|와이어프레임'),
    (STAGES[2],r'프로토타입|mvp|시제품|(?:서비스|웹앱|웹사이트|배포|데모앱)(?:접속)?(?:링크|url|주소)'),
    (STAGES[0],r'기획서|기획안|제안서|사업계획서'),
    ('신청',r'신청|지원접수'),
]
ORDER = ['disjoint','different','uncertain','same','single']

@lru_cache(maxsize=1)
def model():
    samples=[(pattern.format(term.lower()),label) for label,terms in TITLES.items()
             for term in terms.split() for pattern in PATTERNS]
    classifier=make_pipeline(TfidfVectorizer(analyzer='char',ngram_range=(1,4),sublinear_tf=True),
                             LogisticRegression(C=12,random_state=7,max_iter=300))
    with threadpool_limits(limits=1,user_api='blas'):
        classifier.fit([x for x,_ in samples],[y for _,y in samples])
    return classifier

def cues(text):
    key=compact(text)
    return next((label for label,pattern in HARD if re.search(pattern,key)),None)

def _stage(heading, line, name, inferred, score):
    # Prefer an explicit deliverable or round to a general document name.
    phrase=compact(line)
    title=compact(heading)
    tag=cues(line) or cues(heading)
    if tag=='보고서':
        detail=cues(heading) or cues(name)
        if detail in ('중간 보고서','최종 보고서'):tag=detail
    phase=re.search(r'(?<!\d)([1-9])차',line) or re.search(r'(?<!\d)([1-9])차',heading)
    source='본문·제목'
    if tag is None and score>=.55 and inferred!='기타':
        tag=inferred
        source='문맥 분류'
    if tag==inferred and score>=.55 and source=='본문·제목':source='문맥 분류와 원문 일치'
    if not tag:
        tag=cues(name)
        if tag:source='자료 이름'
    if not phase and not tag:
        phase=re.search(r'(?<!\d)([1-9])차',name)
    if phase:
        index=int(phase[1])
        normal=STAGES[index-1] if index<=4 else f'{index}차'
        if not tag or tag==normal:
            tag=normal
        elif tag!=STAGES[4]:
            tag=f'{index}차 '+re.sub(r'^\d차 |^최종 (?=발표자료)','',tag)
    if tag=='신청' or (not tag and compact(heading)=='접수'):tag=STAGES[4]
    if tag is None and re.search('최종산출물|최종결과물|최종본',phrase+title):
        tag='최종 산출물'
    return tag or '공통',source if tag else '대상 미확인'

def iso(value,year):
    if not value or ' ' not in value:return None
    stamp=value if len(value.split()[0])==10 else str(year)+'.'+value
    return datetime.strptime(stamp,'%Y.%m.%d %H:%M').isoformat(timespec='minutes')

def _normalize(start,end,year):
    # The chosen reference year refers to the END. Only infer the prior year
    # across an obvious winter break. Invalid or reversed dates are abstentions.
    year1=year2=year
    if end and len(end.split()[0])==10:year1=year2=int(end[:4])
    if start and end:
        ms,me=int(start.split()[0][-5:-3]), int(end.split()[0][-5:-3])
        winter=ms>=10 and me<=3
        if len(start.split()[0])==10 and len(end.split()[0])<10:
            year2=int(start[:4])+int(winter)
        elif winter:
            year1=year2-1
    a,b=iso(start,year1),iso(end,year2)
    if a and b and b<a:raise ValueError
    return a,b

def _short_end(start, tail):
    """Expand an explicit day or bare clock only on the right of a range marker."""
    match=SHORT_END.match(tail.strip())
    if not match:return ''
    day,clock=match.groups()
    stamp=start.split()[0]
    if day:
        stamp=stamp.rsplit('.',1)[0]+'.'+day
    date=DATE.fullmatch(stamp+' '+clock)
    if not date:return ''
    try:return when(date)
    except ValueError:return ''

def _non_local(text,heading,tail):
    if FOREIGN_ZONE.search(text) or FOREIGN_ZONE.search(heading):return True
    if SHORT_ZONE.search(tail):return True
    return any(re.match(r'\s*(?:기준|시간|시각)',part[zone.end():])
               for part in (text,heading) for zone in SHORT_ZONE.finditer(part))

def _records(docs,use_ai):
    rows=[]
    for d in docs:
        heading=''
        for p,page in enumerate(d['pages'],1):
            for i,raw in enumerate(page.splitlines(),1):
                x=raw.strip()
                if not x or len(x)>1600:continue
                norm=re.sub('정오','12:00',x)
                dates=list(DATE.finditer(norm))
                if not dates:
                    if len(x)<80 and (cues(x) or DATE_TAG.search(x) or re.search(r'\d차|예선|결선|본선|심사|평가|발표',x)):
                        heading=x
                    continue
                if IGNORE.search(x):continue
                if len(dates)>2:continue
                rows.append((d,p,i,x,heading,norm,dates))
                heading=''
    if not rows:return
    labels=predict([r[3] for r in rows]) if use_ai else [('other',0.)]*len(rows)
    texts=[compact(r[4]+' '+DATE.sub('',r[5])) for r in rows]
    if use_ai:
        probs=model().predict_proba(texts)
        assignments=[(str(model().classes_[a.argmax()]),float(a.max())) for a in probs]
    else:assignments=[('기타',0.)]*len(rows)
    for (doc,p,i,x,heading,norm,dates),(intent,confidence),(label,score) in zip(rows,labels,assignments):
        explicit=DATE_TAG.search(x) or START.search(x)
        if not explicit and IGNORE.search(heading):continue
        tail=norm[dates[0].end():].lstrip()
        if _non_local(x,heading,tail):continue
        if not explicit and intent!='deadline' and not DATE_TAG.search(heading) and not cues(heading) and not cues(doc['name']):continue
        if re.search('심사|평가',x) and not re.search('제출|접수',x):continue
        try:values=[when(t) for t in dates]
        except ValueError:continue
        if len(values)==2 and not GAP.search(norm[dates[0].end():dates[1].start()]):continue
        base=dict(source=doc['name'],page=p,line=i,quote=x,model=intent,score=round(float(confidence),3),
                  context=heading,stage_guess=label,stage_score=round(score,3),kind='deadline')
        intervals=[]
        same_day=re.search(r'[,，]\s*([^,，]*?)같은\s*날\s*(\d{1,2}):(\d{2})',norm)
        if same_day and len(values)==1:
            try:clock=datetime(2000,1,1,int(same_day[2]),int(same_day[3])).strftime('%H:%M')
            except ValueError:continue
            intervals=[('',values[0],x[:dates[0].start()]),('',values[0].split()[0]+' '+clock,same_day[1])]
        elif len(values)==2:intervals=[(values[0],values[1],x)]
        elif (marker:=GAP.match(tail)) and (marker[0] not in '-–—' or
                not tail[marker.end():].strip() or SHORT_END.match(tail[marker.end():].strip())):
            intervals=[(values[0],_short_end(values[0],tail[marker.end():]),x)]
        elif tail.startswith('이후'):intervals=[(values[0],'',x)]
        elif START.search(x) and not re.search('기한|마감|종료|까지',x):intervals=[(values[0],'',x)]
        else: intervals=[('',values[0],x)]
        for start,end,phrase in intervals:
            stage,method=_stage(heading,phrase,doc['name'],label,score)
            yield dict(base,start=start,value=end,stage=stage,method=method,
                       rid=f'{p}-{i}-{len(intervals)}-{stage}')

def summarize(refs,year=2027):
    """Return the intersection of stated constraints. An omitted open time is unknown."""
    ends=[];starts=[];incomplete=False
    # Process standalone openings last without changing the evidence order.
    # Use a consistent end anchor or abstain if its year is ambiguous.
    anchors=set()
    for r in sorted(refs,key=lambda r:not r['value']):
        try:
            reference=year
            if r['start'] and not r['value'] and len(r['start'].split()[0])==5 and anchors:
                winter=int(r['start'][:2])>=10
                candidates={y-int(winter and early) for y,early in anchors}
                if len(candidates)!=1:raise ValueError
                reference=next(iter(candidates))
            a,b=_normalize(r['start'],r['value'],reference)
        except ValueError:
            a=b=None
            incomplete=True
        r['start_iso']=a
        r['end_iso']=b
        r['assumed']=any(len(v.split()[0])==5 for v in [r['start'],r['value']] if v)
        if (r['start'] and not a) or (r['value'] and not b):incomplete=True
        if b:
            ends.append(b)
            anchors.add((int(b[:4]),int(b[5:7])<=3))
        if a:starts.append(a)
    opening=max(starts,default=None)
    closing=min(ends,default=None)
    if incomplete or not ends:kind='uncertain'
    elif opening and opening>closing:kind='disjoint'
    elif opening==closing:kind='uncertain'
    elif len(refs)<2:kind='single'
    elif len(set(ends))>1 or len(set(starts))>1:kind='different'
    elif len(ends)<2:kind='uncertain'
    else:kind='same'
    return dict(kind=kind,refs=refs,opens=opening,closes=closing,year=year,
                incomplete=incomplete,has_assumption=any(r['assumed'] for r in refs))

def compare(docs,year=2027,use_ai=True):
    groups=defaultdict(list)
    records=list(_records(docs,use_ai))
    overrides={d['name']:d.get('manual') for d in docs if d.get('manual')}
    for name in overrides:
        if len({r['stage'] for r in records if r['source']==name and r['stage']!='공통'})>1:
            raise MixedStageError('여러 단계가 감지된 출처입니다. 단계를 나누거나 자동 분류를 유지하세요.')
    for index,r in enumerate(records):
        if r['source'] in overrides:
            r['automatic_stage']=r['stage']
            r['stage']=overrides[r['source']]
            r['method']='직접 지정'
        r['rid']=str(index)
        groups[r['stage']].append(r)
    result=[]
    for stage,refs in groups.items():
        window=summarize(refs,year)
        window.update(stage=stage,needs_confirmation=(stage=='공통' or any(r['method']=='문맥 분류' for r in refs)))
        result.append(window)
    return sorted(result,key=lambda g:ORDER.index(g['kind']))
