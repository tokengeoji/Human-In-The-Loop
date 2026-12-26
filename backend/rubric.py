"""Grounded passage selection for one versioned DAKER rubric. No generated quotes."""
from functools import lru_cache
from threading import Lock
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from .setup_ranker import ROOT, FILES, verified

TITLES = ['제안 요약', '문제 정의 및 근거', '핵심 기능', 'AI 활용 계획', '사용자 시나리오',
          'UX/UI 설계 방향', '구현 계획', '기대 효과 및 검증 계획']
# Each tuple is a question for review, not an official scoring function.
RUBRIC = {
 'problem': ('문제 정의 및 근거', 25, '누가 언제 어떤 불편을 겪었고, 어떤 근거로 확인했나요?',
  '대상과 불편을 보여 주는 실제 사례 한 건에 출처나 관찰 방법을 덧붙이세요.',
  r'문제|불편|어려|번거|놓치|놓쳤|한계|혼란|반복|애로|부담|헷갈|실수|막히|낭비|고충|빠뜨|늦|놓친|누락되|잊어|지연',
  [('대상',r'참가|운영|이용자|사용자|담당|팀|학생|신청자|초보|심사|발표자|개발자|멘토|지원자|사람|작성자'),
   ('불편한 상황',r'어렵|어려|불편|한계|번거|혼란|헷갈|놓[쳐치친쳤]|누락|반복|실수|중복|찾지|부담|고충|곤란|빠뜨|낭비|지연|못|헤매|다시|없|틀리|오류|늦'),
   ('사례·관찰 근거',r'\d+\s*(?:명|건|회|분|팀|시간|%|월|번|개|일)|사례|조사|인터뷰|게시[글판]|공식|관찰|응답|설문|기록|출처|로그|예컨대|예를 들어|문의글|후기|경험|지난|실제')]),
 'ai': ('해결 방안 및 AI 활용',25,'AI가 어떤 입력을 어떻게 처리하고, 틀리면 누가 어떻게 검증하나요?',
  '모델이 읽을 자료와 수행할 작업을 적고 오답을 검출하거나 되돌리는 절차를 보여 주세요.',
  r'AI|모델|분류|벡터|인공지능|임베딩|LLM|언어모형|신경망|학습|추론|GPT|유사도|OCR|음성 인식|클러스터|검색기',
  [('입력 자료',r'입력|원문|자료|텍스트|발화|이미지|질문|공고|문장|음성|녹음|내용|파일|데이터|사진|문단|설명|문서|기록|PDF|코드|화면|대본|로그|영상|표현|답변|게시글|문의|요강|요청|댓글|올린'),
   ('처리 방식',r'분류|추출|추론|매칭|벡터|임베딩|생성|군집|유사|변환|예측|인식|요약|대조|나눈|분리|탐지|검색|정렬|추천|찾아|번역|비교|전사|연결|점수|선별|후보|매핑|판별'),
   ('검증·오류 처리',r'검증|검사|확인|검토|신뢰|불확실|낮|미만|임계|되묻|보류|오류|오답|오인|정답|예외|거절|거부|불일치|재시도|취소|수정|틀리|틀린|재확인|일치|교정|승인|모호|수동|맞는지|다시|대조')]),
 'ux': ('사용자 경험 설계',20,'사용자가 무엇을 하면 화면이 어떻게 바뀌고, 실패하면 어떻게 복구하나요?',
  '버튼을 누른 뒤의 화면 변화와 입력이 잘못됐을 때 다시 진행하는 방법을 한 흐름으로 적으세요.',
  r'사용자 경험|화면|동선|UX|시나리오|누르|클릭|버튼|누른|터치|띄운|열면|드래그|고르면|보인|표시|보여|업로드|올리면',
  [('사용자 동작',r'누르|누른|눌러|버튼|클릭|올리|올린|고르|고른|선택|업로드|입력|등록|열면|터치|드래그|넣으면|첨부|추가|입장|접속|실행|붙여|끌어|제출하면|시작하면|탭'),
   ('화면 피드백',r'화면|보[여인이]|표시|띄|나타|제시|알림|강조|밑줄|이동|안내|목록|색|미리보기|출력|열린|확인|반환|준다|뜬다|경고|카드'),
   ('예외·복구',r'실패|다시|잘못|오류|예외|취소|수정|재시도|재입력|없|비어|부족|수동|되돌|틀리|읽지|복구|재선택|거부|않으면|불가|못|재등록|대신|끊|불일치|초과|낮|누락|모호|거절')]),
 'build': ('구현 가능성',15,'어떤 도구로 어디까지, 언제 구현할 수 있나요?',
  '실제 사용할 도구를 명시하고, 기간별로 구현할 범위와 다음 단계로 미룰 기능을 구분하세요.',
  r'구현|개발|프로토타입|MVP|일정|스택|서버|제작|구축|배포|python|파이썬|FastAPI|React|SQLite|Streamlit|프론트|백엔드|\d+\s*주차',
  [('기술·도구',r'API|파이썬|Python|자바|프레임워크|피그마|Figma|SQLite|DB|서버|백엔드|리액트|React|HTML|Gradio|Docker|노트북|브라우저|자체 모델|오픈소스|Streamlit|Django|Flask|Node|Vue|Next|저장소|라이브러리|[a-z]{3,}\.js|클라우드|Firebase|supabase|로컬|자바스크립트|스프링|엑셀|Pandas'),
   ('작업 범위',r'연결|구현|수집|화면|저장|설계|파서|기능|배포|공개|개발|프로토타입|MVP|검증|추출|시연|업로드|연동|테스트|제작|제외|완성|분류|입력|우선|읽기|제공|구축|검색|목록|지원|처리|제한'),
   ('일정·단계',r'\d+\s*(?:일|주|월|차|단계|시간)|[첫한두세네]\s*(?:주|날|달)|첫째|둘째|다음 주|이후|단계별|초기|추후|이번 주|전반|후반|하루|이틀|사흘|다음 단계|기한|~\d')]),
 'impact': ('기대 효과 및 검증 계획',15,'무엇과 비교하고, 어떤 지표로 개선 여부를 판단하나요?',
  '같은 과제를 기존 방식과 도구 사용으로 나눠 진행하고 두 조건에서 기록할 지표를 정하세요.',
  r'기대|효과|지표|실험|측정|검증 계획|단축|절감|향상|감소|줄[어이일]|개선|줄겠|비교군|효율|정확도|목표|평균|누락률|전후|사용 전|빨라|편해|걸린 시간|도움이|만족도',
  [('측정 지표',r'시간|소요|걸린|분 이내|초 이내|[률율]|건수|횟수|개수|건 수|점수|정확도|성공 수|만족도|평균|완료 수|재현|F1|중앙값|단계 수|클릭 수|비용|지연|빈도|비중|몇 번'),
   ('비교 기준',r'기존|비교|전후|도입 전|적용 전|사용 전|이전|수작업|수동|대조|종전|대비|기준선|A/B|평소|이용 전|도구 없|미사용|사용하지|번갈아|보통 방식|다르게|두 조건|두 방식|전과|단독|이용하지|이용한 경우|사용한 경우|\d+\s*(?:%|분|초|회|건|점)\s*(?:이[상하내]|미만|감소|단축|줄|향상)'),
   ('실험 방법',r'실험|\d+\s*(?:명|팀|회|건|번|개|주)|설문|테스트|같은|동일|기록|측정|집계|나눠|관찰|무작위|수집|산출|교차|과제|계산|로그|체험|추적|나누어|표본|재고|잰다')])
}
def compact(s):
    return re.sub(r'\s+','',s).lower()

def headings(pages):
    return [{'label':t,'page':next((n for n,p in enumerate(pages,1) if compact(t) in compact(p)),0)}
            for t in TITLES]

def passages(pages):
    """Contiguous exact spans. Short headings can introduce a paragraph but not leak into a prior one."""
    titles = [compact(t) for t in TITLES]
    for p,body in enumerate(pages,1):
        lines=body.splitlines()
        section=-1
        for i,line in enumerate(lines):
            if len(line)<35:
                for idx,title in enumerate(titles):
                    if title in compact(line):
                        section=idx
                        break
            if not line.strip(): continue
            end=i+1
            while end<min(len(lines),i+3):
                row=lines[end].strip()
                if not row or len(row)<=25 and (compact(row) in titles or not re.search('[.?!。다요]$',row)):break
                if len('\n'.join(lines[i:end+1]))>310:break
                end+=1
            quote='\n'.join(lines[i:end])
            # Long unbroken lines are bounded and preserve a character offset.
            for offset in range(0,len(quote),360):
                yield dict(section=section,page=p,start=i+1,end=end,offset=offset,quote=quote[offset:offset+360])

def grounded(pages,c):
    if not 1<=c['page']<=len(pages):return False
    lines=pages[c['page']-1].splitlines()
    if not (1<=c['start']<=c['end']<=len(lines) and c['offset']>=0 and c['quote'].strip()):return False
    text='\n'.join(lines[c['start']-1:c['end']])
    return text[c['offset']:c['offset']+len(c['quote'])]==c['quote']

@lru_cache(maxsize=1)
def ranker():
    if not all(verified(ROOT/path.split('/')[-1],v) for path,v in FILES.items()):return None
    try:
        from tokenizers import Tokenizer
        import onnxruntime as ort
    except ImportError:
        return None
    cfg=ort.SessionOptions()
    cfg.intra_op_num_threads=2
    cfg.inter_op_num_threads=1
    cfg.add_session_config_entry('session.intra_op.allow_spinning','0')
    model=ort.InferenceSession(str(ROOT/'model_quantized.onnx'),cfg,providers=['CPUExecutionProvider'])
    tok=Tokenizer.from_file(str(ROOT/'tokenizer.json'))
    tok.enable_truncation(max_length=160)
    tok.enable_padding(pad_id=1,pad_token='<pad>')
    return tok,model

def rerank(model,pairs):
    tok,sess=model
    encoded=tok.encode_batch(pairs)
    args=dict(input_ids=np.array([t.ids for t in encoded],np.int64),
              attention_mask=np.array([t.attention_mask for t in encoded],np.int64))
    return sess.run(None,args)[0].reshape(-1)

def cues(key,text):
    _,_,_,_,anchor,checks=RUBRIC[key]
    matches=lambda pattern:bool(re.search(pattern,text,re.I))
    return matches(anchor), [label for label,pattern in checks if matches(pattern)]

def inspect_pages(pages,method='auto'):
    """methods = rules / tfidf / hybrid / cross / auto (fall back when weights absent)."""
    model=ranker() if method in ('auto','cross') else None
    if method=='cross' and not model:raise ValueError('먼저 python -m backend.setup_ranker 실행')
    spans=[s for s in passages(pages) if grounded(pages,s)]
    if not spans:raise ValueError('텍스트를 읽을 수 없습니다.')
    refs=[f'{title} {question} {fix}' for title,_,question,fix,*_ in RUBRIC.values()]
    # Sparse search over the current document only. No uploaded document is used as training data.
    sims=np.zeros((5,len(spans)))
    if method!='rules':
        x=TfidfVectorizer(analyzer='char',ngram_range=(2,4),sublinear_tf=True).fit_transform(
            [compact(s) for s in refs]+[compact(s['quote']) for s in spans])
        sims=(x[:5] @ x[5:].T).toarray()
    pools=[]
    for j,(key,(_,_,question,_,_,checks)) in enumerate(RUBRIC.items()):
        pool=[]
        for i,s in enumerate(spans):
            text=s['quote']
            anchor,hits=cues(key,text)
            mass=len(hits)
            cue=(2.6*anchor+mass if anchor else mass*.56)
            sim=float(sims[j,i])
            score=sim if method=='tfidf' else cue+min(2.5,sim*19)
            if method!='tfidf' and s['section'] in ((1,),(3,),(4,5),(6,),(7,))[j]:
                score+=1.65
                anchor=True
            pool.append(dict(**s,hits=hits,anchor=anchor,sim=sim,score=score))
        pool.sort(key=lambda item:-item['score'])
        # Limit duplicate overlapping spans so another page can compete.
        uniq=[]
        for item in pool:
            if all((u['page']!=item['page'] or u['end']!=item['end'] or u['offset']!=item['offset']) for u in uniq):
                uniq.append(item)
            if len(uniq)==4:break
        pools.append(uniq)
    if model:
        logits=iter(rerank(model,[(r[2],s['quote']) for r,pool in zip(RUBRIC.values(),pools) for s in pool]))
        for pool in pools:
            for s in pool:
                s['logit']=float(next(logits))
                s['score']+=.36*np.clip(s['logit']+7,-4,5).item()
            pool.sort(key=lambda s:-s['score'])
    output=[]
    for (key,(title,weight,question,fix,_,checks)),pool in zip(RUBRIC.items(),pools):
        pick=pool[0]
        mass=len(pick['hits'])
        if method=='tfidf':
            state='strong' if pick['sim']>=.10 else 'weak' if pick['sim']>=.033 else 'missing'
        else:
            related=pick['anchor'] or pick['sim']>=.045 or pick.get('logit',-20)>-3.5 or mass==3
            state='strong' if related and mass==3 and len(compact(pick['quote']))>=20 else 'weak' if related else 'missing'
        evidence=None if state=='missing' else pick
        if evidence and not grounded(pages,evidence):raise ValueError('인용 위치 확인 실패')
        output.append(dict(key=key,title=title,weight=weight,question=question,fix=fix,status=state,
                           checks=[t for t,_ in checks],evidence=evidence,candidates=pool))
    return output

# Keep CPU and per-request buffers bounded during concurrent demos.
lock=Lock()
def review(doc):
    pages=doc['pages']
    with lock:
        rows=inspect_pages(pages)
    return dict(rows=rows,doc=doc,headings=headings(pages),
                blanks=[n for n,p in enumerate(pages,1) if not p.strip()],
                model='TF-IDF + BGE' if ranker() else 'TF-IDF + 규칙')
