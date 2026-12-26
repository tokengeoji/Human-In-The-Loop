"""Pre-specified ranking test. Positive top-1, top-3, MRR and forced list on negatives."""
from pathlib import Path
import json,sys,time,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from rejected.retrieval import rank
def run(mode,rows):
    rank("연습",["예시"],mode)
    details=[]
    for row in rows:
        start=time.perf_counter()
        result=rank(row['anchor'],row['candidates'],mode)
        ms=(time.perf_counter()-start)*1000
        pos=row['answer']
        r=result['order'].index(pos)+1 if pos is not None else None
        details.append(dict(id=row['id'],order=result['order'],position=r,ms=round(ms,3)))
    ranks=[d['position']for d in details if d['position']]
    summary=dict(positives=len(ranks),top1=ranks.count(1),top3=sum(r<=3 for r in ranks),
                mrr=round(sum(1/r for r in ranks)/len(ranks),4),no_match=len(rows)-len(ranks),
                auto_merged=0,warm_mean_ms=round(sum(d['ms']for d in details)/len(rows),2))
    return dict(metrics=summary,details=details)
if __name__=='__main__':
    f=HERE/'retrieval_gold.json'
    rows=json.loads(f.read_text())
    assert len(rows)==24 and all(len(r['candidates'])==5 for r in rows)
    out=dict(sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    for mode in ('tfidf','e5'):
        out[mode]=run(mode,rows)
        print(mode,out[mode]['metrics'])
    path=HERE/'retrieval_results.json'
    if not path.exists():path.write_text(json.dumps(out,ensure_ascii=False,indent=2))
    else:
        prev=json.loads(path.read_text())
        assert out['sha256']==prev['sha256']
        for mode in ('tfidf','e5'):
            assert [d['order']for d in out[mode]['details']]==[d['order']for d in prev[mode]['details']]
