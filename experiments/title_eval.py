"""Evaluate evidence chooser labels separately from time detection."""
from hashlib import sha256
from pathlib import Path
import json,sys
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent))
from backend.rehearsal import STAGES,compare
from backend.targets import classify,samples

def run():
    f=base/'title_blind.json'
    gold=json.loads(f.read_text())
    labels=dict(zip(STAGES[:5]+['영상','코드'],['기획서','설계서','프로토타입','발표자료','참가신청','영상','코드']))
    def infer(s,ai):
        groups=compare([dict(name='공고',pages=[s])],year=2027,use_ai=ai)
        return groups[0]['stage'] if len(groups)==1 else '기타'
    def measure(guesses):
        results=[dict(expected=r['label'],guess=labels.get(g,'기타'),style=r['style']) for r,g in zip(gold,guesses)]
        ok=lambda r:r['expected']==r['guess']
        counts={style:sum(ok(r) for r in results if r['style']==style) for style in ('표준','변형','서술')}
        counts.update(total=sum(map(ok,results)),correct_target=sum(ok(r) and r['expected']!='기타' for r in results),
                      false_target=sum(not ok(r) and r['guess']!='기타' for r in results),
                      outside=sum(ok(r) and r['expected']=='기타' for r in results))
        return dict(counts=counts,results=results)
    result=dict(gold=sha256(f.read_bytes()).hexdigest(),module=sha256((base.parent/'backend/targets.py').read_bytes()).hexdigest(),training=len(list(samples())))
    for k,guesses in [('rules',[infer(r['text'],False)for r in gold]),('windows',[infer(r['text'],True)for r in gold]),('chooser',classify([r['text']for r in gold]))]:
        result[k]=measure(guesses)
        print(k,result[k]['counts'])
    out=base/'title_results.json'
    if not out.exists():out.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    else:assert json.loads(out.read_text())==result

if __name__=='__main__':run()
