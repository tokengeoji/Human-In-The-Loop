"""Single frozen evaluation, plus an optional saved local LLM baseline. No tuning or network."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from backend.rubric import RUBRIC, inspect_pages, ranker, grounded

HERE=Path(__file__).resolve().parent
def digest(f):
    return sha256(f.read_bytes()).hexdigest()

def metrics(predictions,gold):
    tp=tn=fp=fn=agreement=pages=invalid=0
    for row,gt in zip(predictions,gold,strict=True):
        assert row['id']==gt['id']
        for key in RUBRIC:
            p,g=row['predictions'][key],gt['gold'][key]
            assert g['status'] in {'missing','weak','strong'}
            agree=p['status']==g['status']
            agreement+=agree
            invalid+=p['status'] not in ('strong','weak','missing')
            pages+=g['page']>0 and g['page']==p['page']
            alarm=p['status']!='strong'
            expected=g['status']!='strong'
            tp+=alarm and expected
            fp+=alarm and not expected
            fn+=not alarm and expected
            tn+=not alarm and not expected
    return dict(agreement=agreement,correct_page=pages,invalid=invalid,tp=tp,tn=tn,fp=fp,fn=fn,
                precision=round(tp/max(1,tp+fp),4),recall=round(tp/(tp+fn),4),f1=round(2*tp/(2*tp+fp+fn),4),
                fpr=round(fp/(fp+tn),4),seconds=round(sum(r['seconds'] for r in predictions)/len(gold),4))

def main():
    source=HERE/'rubric_gold.json'
    assert digest(source)=='8c0907aed3714f8cfe55a00064d8ddef487185f0be203b92fb677bec5affe4f6'
    gold=json.loads(source.read_text())
    assert ranker()
    results={'inputs':{p.name:digest(p) for p in (source,Path(__file__),HERE.parent/'backend/rubric.py')},'arms':{}}
    for method in ['rules','tfidf','hybrid','cross','qwen']:
        predictions=[]
        if method=='qwen':
            if not (HERE/'qwen_predictions.json').exists():continue
            predictions=json.loads((HERE/'qwen_predictions.json').read_text())
        else:
            for item in gold:
                start=perf_counter()
                rows=inspect_pages(item['pages'],method)
                elapsed=perf_counter()-start
                pred={}
                for r in rows:
                    e=r['evidence']
                    if e:assert grounded(item['pages'],e)
                    pred[r['key']]={'status':r['status'],'page':e['page'] if e else 0,
                        'span':[e['start'],e['end'],e['offset'],len(e['quote'])] if e else None}
                predictions.append(dict(id=item['id'],predictions=pred,seconds=round(elapsed,5)))
        m=metrics(predictions,gold)
        print(method,m,flush=True)
        results['arms'][method]={'metrics':m,'details':predictions}
    (HERE/'loop_results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':main()
