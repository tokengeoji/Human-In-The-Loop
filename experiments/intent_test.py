"""Four arms and a fixed independent question set, with equal candidate pools."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json
from backend import intent
from backend.rubric import grounded

HERE=Path(__file__).resolve().parent
GOLD=HERE/'intent_holdout.json'
def study():
    docs=json.loads(GOLD.read_text(encoding='utf-8'))
    assert len(docs)==20 and intent.deep_model() and intent.sparse_model()
    out={'hashes':{p.name:sha256(p.read_bytes()).hexdigest() for p in
                   [GOLD,intent.EXAMPLES,Path(intent.__file__),Path(intent.semantic.__file__),Path(__file__)]}}
    for method in intent.LABELS:
        result=[]
        for case in docs:
            ps=case['pages']
            assert len(ps)==4 and 1<=case['answer']<=4
            start=perf_counter()
            r=intent.recover(ps,case['question'],case['category'],method)
            elapsed=perf_counter()-start
            assert r['model']==intent.LABELS[method]
            assert all(grounded(ps,i) for i in r['rows'])
            order=[i['page'] for i in r['rows']]
            rank=order.index(case['answer'])+1 if case['answer'] in order else 0
            result.append(dict(id=case['id'],order=order,rank=rank,seconds=round(elapsed,5)))
        metrics=dict(top1=sum(r['rank']==1 for r in result),top2=sum(1<=r['rank']<=2 for r in result),
                     seconds=round(sum(r['seconds'] for r in result)/len(result),4))
        print(method,metrics,flush=True)
        out[method]={'metrics':metrics,'details':result}
    (HERE/'intent_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':study()
