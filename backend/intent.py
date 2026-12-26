"""Evidence recovery conditioned on the *participant-selected* topic, never the gold answer."""
import json
from pathlib import Path
from functools import lru_cache
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from . import semantic
from .rubric import compact, grounded, passages, RUBRIC

EXAMPLES=Path(__file__).with_name('intent_examples.json')
LABELS={'sparse':'문자 검색','e5':'E5','sparse_topic':'문자 검색 + 항목 분류','intent':'E5 + 항목 분류'}

@lru_cache(maxsize=1)
def training():
    bank=json.loads(EXAMPLES.read_text(encoding='utf-8'))
    assert set(bank)==set(RUBRIC)|{'other'}
    labels=[k for k,rows in bank.items() for _ in rows]
    docs=[s for rows in bank.values() for s in rows]
    return labels,docs

@lru_cache(maxsize=1)
def sparse_model():
    labels,docs=training()
    vec=TfidfVectorizer(analyzer='char',ngram_range=(2,4),sublinear_tf=True)
    train=vec.fit_transform(list(map(compact,docs)))
    return vec,LogisticRegression(C=8,max_iter=500).fit(train,labels)

@lru_cache(maxsize=1)
def deep_model():
    labels,docs=training()
    v=semantic.vectors_for(['passage: '+s for s in docs])
    if v is None:
        return None
    center=v.mean(axis=0)
    return center,LogisticRegression(C=8,max_iter=500).fit(normalize(v-center),labels)

def scale(x):
    return (x-x.mean())/max(x.std(),1e-6)

def rank(question,topic,candidates,lexical,method):
    quotes=[s['quote'] for s in candidates]
    if method=='sparse':
        return lexical
    if method=='sparse_topic':
        vec,clf=sparse_model()
        evidence=clf.decision_function(vec.transform([compact(s) for s in quotes]))
        base=lexical
    else:
        v=semantic.vectors_for(['query: '+question]+['passage: '+s for s in quotes])
        if v is None:raise RuntimeError('E5 unavailable')
        base=v[1:] @ v[0]
        if method=='e5':
            return base
        center,clf=deep_model()
        evidence=clf.decision_function(normalize(v[1:]-center))
    role=evidence[:,list(clf.classes_).index(topic)]
    # Query still ranks passages within the same topic. No calibration as a probability.
    return .65*scale(role)+.35*scale(base)

def recover(pages,question,topic,method='auto'):
    if topic not in RUBRIC or not question.strip():raise ValueError('검색할 평가 항목과 질문이 필요합니다.')
    # Short isolated headings are rarely useful as evidence. Manual page view is exhaustive.
    unique={}
    for item in passages(pages):
        key=compact(item['quote'])
        if len(key)>=15:
            unique.setdefault(key,item)
    if not unique:return dict(model='후보 없음',limited=False,rows=[])
    x=TfidfVectorizer(analyzer='char',ngram_range=(2,4),sublinear_tf=True).fit_transform([compact(question),*unique])
    sims=(x[1:] @ x[0].T).toarray().ravel()
    idx=semantic._shortlist(sims)
    spans=list(unique.values())
    candidates=[spans[i] for i in idx]
    arm='intent' if method=='auto' else method
    try:
        order=rank(question,topic,candidates,sims[idx],arm)
    except Exception:
        if method!='auto':raise
        arm='sparse_topic'
        order=rank(question,topic,candidates,sims[idx],arm)
    rows=[]
    for i in np.argsort(-order,kind='stable'):
        s=candidates[i]
        if grounded(pages,s) and not any(semantic._overlap(s,prev) for prev in rows):
            rows.append({k:s[k] for k in ('page','start','end','offset','quote')})
        if len(rows)==5:break
    return dict(model=LABELS[arm],limited=len(spans)>semantic.CAP,rows=rows)
