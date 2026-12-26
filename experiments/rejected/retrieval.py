"""Propose a reading order for a human. Ranking never merges dates."""
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from backend.engine import DATE
from .models import ROOT,FILES,verified

def key(text):
    cleaned=DATE.sub(' ',text)
    cleaned=re.sub(r'제출|마감|접수|기한|업로드|까지|종료|완료|시작|기간|일정',' ',cleaned)
    return re.sub(r'[^\w가-힣]+',' ',cleaned).strip() or '자료'

@lru_cache(maxsize=1)
def local_model():
    if not all(verified(ROOT/Path(k).name,v) for k,v in FILES.items()):return None
    import onnxruntime as ort
    from tokenizers import Tokenizer
    options=ort.SessionOptions()
    options.intra_op_num_threads=2
    options.inter_op_num_threads=1
    session=ort.InferenceSession(str(ROOT/'model_quantized.onnx'),sess_options=options,providers=['CPUExecutionProvider'])
    tok=Tokenizer.from_file(str(ROOT/'tokenizer.json'))
    tok.enable_truncation(max_length=96)
    tok.enable_padding(pad_id=1,pad_token='<pad>')
    return session,tok

def vectorize(texts,model):
    session,tok=model
    batches=[]
    for offset in range(0,len(texts),12):
        ts=tok.encode_batch(['query: '+t for t in texts[offset:offset+12]])
        ids=np.array([t.ids for t in ts],dtype=np.int64)
        mask=np.array([t.attention_mask for t in ts],dtype=np.int64)
        hidden=session.run(None,dict(input_ids=ids,attention_mask=mask,token_type_ids=np.zeros_like(ids)))[0]
        pooled=(hidden*mask[:,:,None]).sum(axis=1)/mask.sum(axis=1,keepdims=True)
        batches.append(pooled/np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1.e-10))
    return np.concatenate(batches)

lock=Lock()
def rank(anchor,candidates,mode='auto'):
    texts=[key(x) for x in [anchor,*candidates]]
    sim=None
    if mode!='tfidf':
        try:
            with lock:
                model=local_model()
                if model:
                    vectors=vectorize(texts,model)
                    sim=vectors[1:]@vectors[0]
        except Exception:
            if mode=='e5':raise
    if sim is not None:
        method='e5'
    else:
        if mode=='e5':raise RuntimeError('python -m backend.models 로 모델을 설치하세요.')
        method='tfidf'
        x=TfidfVectorizer(analyzer='char',ngram_range=(1,3),sublinear_tf=True).fit_transform(texts)
        sim=(x[1:]@x[0].T).toarray().ravel()
    return {'method':method,'order':np.argsort(-sim,kind='stable').tolist()}
