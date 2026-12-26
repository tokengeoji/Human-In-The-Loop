"""Replay frozen engines and reproduce the end-year sensitivity comparison."""
from pathlib import Path
from functools import partial
import json
from window_benchmark import HERE, data, generated_cases, assess, previous, digest, summarise
from window_snapshot import engine, rehearsal

def replay_signature(arm):
    return {name:[(r['id'],r['expected'],r['predicted'],r['pair_evidence'],r['groups'])
                  for r in sample['results']] for name,sample in arm.items()}


def main():
    first=json.loads((HERE/'window_first.json').read_text(encoding='utf-8'))
    old=json.loads((HERE/'window_baseline.json').read_text(encoding='utf-8'))
    files={'engine':'engine.py','classifier':'classifier.py','training':'train.tsv','rehearsal':'rehearsal.py'}
    for key,filename in files.items():
        if digest(HERE/'window_snapshot'/filename)!=first['version'][key]:
            raise ValueError('최초 실행 코드와 다릅니다. '+filename)
    if digest(HERE/'window_benchmark.py')!=first['version']['benchmark']:
        raise ValueError('평가 코드 변경 감지')
    cases=data()
    checks=[('baseline',partial(previous,engine),old['baseline'])]
    for key,active in [('ai',True),('rules',False)]:
        checks.append((key,partial(rehearsal.compare,use_ai=active),first[key]))
    # This sensitivity analysis was added after observing the first result.
    scenario={'official_end_year':[dict(x,year=2027) if x['source']=='H' else x for x in cases['public']]}
    context={'version':first['version'],'years':{'H':2027,'other':2026}}
    for key,call,reference in checks:
        computed=assess(call,cases)
        ok=replay_signature(computed)==replay_signature(reference)
        if not ok: raise RuntimeError(key+' 재현 불일치')
        print(key,'기존 분류·근거·출력 재현 성공')
        if key!='baseline':
            context[key]=assess(call,scenario)['official_end_year']
            print(key,context[key]['counts'])
    archived=HERE/'window_context.json'
    if archived.exists():
        saved=json.loads(archived.read_bytes())
        for key in ['ai','rules']:
            if replay_signature({key:saved[key]})!=replay_signature({key:context[key]}):
                raise RuntimeError('연도 시나리오 재현 불일치')
        print('기존 연도 시나리오 유지')
    else:
        with archived.open('x',encoding='utf-8') as f:
            json.dump(context,f,ensure_ascii=False,indent=2)


if __name__=='__main__':
    main()
