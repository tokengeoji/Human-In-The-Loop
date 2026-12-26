"""Diagnostic of question-to-paragraph retrieval only. Every question has one answer."""
from unittest.mock import patch
from pathlib import Path
import json
from hashlib import sha256
from backend import semantic as s
from backend.rubric import grounded
from time import perf_counter

HERE=Path(__file__).resolve().parent

def run(rows,method):
    report=[]
    for q in rows:
        assert len(q['pages'])==4 and q['answer'] in range(1,5)
        start=perf_counter()
        result=s.search(q['pages'],q['question'])
        sec=perf_counter()-start
        assert result['model']==method
        assert all(grounded(q['pages'],r) for r in result['rows'])
        order=[r['page'] for r in result['rows']]
        rank=order.index(q['answer'])+1 if q['answer'] in order else 0
        report.append(dict(id=q['id'],order=order,rank=rank,seconds=round(sec,5)))
    summary=dict(top1=sum(r['rank']==1 for r in report),top2=sum(1<=r['rank']<=2 for r in report),
                 seconds=round(sum(r['seconds'] for r in report)/len(report),4))
    print(method,summary)
    return {'metrics':summary,'details':report}

if __name__=='__main__':
    raw=(HERE/'recovery_gold.json').read_bytes()
    rows=json.loads(raw)
    assert len(rows)==20 and s.local_model()
    with patch.object(s,'_neural',return_value=None):
        lexical=run(rows,s.FALLBACK)
    dense=run(rows,s.E5)
    out=dict(data=sha256(raw).hexdigest(),tfidf=lexical,e5=dense)
    (HERE/'recovery_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
