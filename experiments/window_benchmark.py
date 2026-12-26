"""Evaluate two-source submission windows without handing the engine the target labels."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import platform
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter_ns

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
BASELINE_VERSION='08485ef294f2b5e0941ab6f5d6d720b402407af3'
HASHES={
    'window_gold.json':'d07acd11ca591cee5781b222dfd3e88945052477daf7d77e65e9a80f4a454d56',
    'gold.json':'3a99a0c32bb51ec90602abfefc39860ec39d7f1cd1bf6d0dfe4c9c7e20bf0156',
    'holdout_gold.json':'1768a91c1ea543edba470d481caa0898e819f32125e9ef99ef62e70115743d89',
}
CONFLICT={'disjoint','different'}
MAPPING={'disjoint':'disjoint','deadline':'different','aligned':'same','different':'separate'}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    if digest(path)!=HASHES[path.name]:
        raise ValueError(f'원래 데이터와 달라졌습니다. {path.name}')
    return json.loads(path.read_bytes())


def public_cases(fixture):
    """Use every pre-existing public comparison, including cases with irrelevant lines."""
    for c in fixture['cases']:
        if c['source']=='S' or c['conflicts'] is None:
            continue
        docs=[{'name':doc['name'],'pages':doc['pages']} for doc in c['docs']]
        expected=[x for x in c['expected'] if x[2]=='deadline' and (not c['conflicts'] or x[3] in c['conflicts'])]
        assert len(expected)==2
        if c['id']=='H01': label='disjoint'
        elif c['conflicts']: label='different'
        elif expected[0][3]!=expected[1][3]: label='separate'
        else: label='same'
        refs=[(docs[i-1]['name'],line,value,None) for i,line,_,stage,value in expected]
        yield {'id':c['id'],'label':label,'docs':docs,'expected':refs,'year':2026,'source':c['source']}


def generated_cases(fixture):
    def date(s):
        return datetime.fromisoformat(s).strftime('%Y.%m.%d %H:%M') if s else ''
    for c in fixture['cases']:
        refs=[(d['name'],line,date(end),date(start))
              for d,line,end,start in zip(c['docs'],c['evidence_lines'],c['ends'],c['starts'],strict=True)]
        yield {'id':c['id'],'label':MAPPING[c['label']],'docs':c['docs'],'expected':refs,'year':2027,'source':'synthetic'}


def classify(groups,pair):
    both=[]
    found=set()
    for g in groups:
        names={e['source'] for e in g['refs'] if e.get('value')}
        found.update(names)
        if names>=pair: both.append(g)
    if both:
        chosen=min(both,key=lambda g:['disjoint','different','uncertain','same','single'].index(g['kind']))
        return chosen['kind'],chosen['refs']
    if found>=pair:
        return 'separate',[r for g in groups for r in g['refs']]
    return 'uncertain',[r for g in groups for r in g['refs']]


def evaluate(case,method):
    t=perf_counter_ns()
    groups=method(case['docs'],case['year'])
    elapsed=(perf_counter_ns()-t)/1e6
    names={x[0] for x in case['expected']}
    pred,refs=classify(groups,names)
    texts={x['name']:x['pages'][0].splitlines() for x in case['docs']}
    def supports(entry):
        src,line,end,start=entry
        return any(
            r['source']==src and r['page']==1 and r['line']==line
            and r['quote']==texts[src][line-1].strip() and r['value']==end
            and (start is None or start==r.get('start',''))
            for r in refs)
    evidence=all(map(supports,case['expected']))
    return dict(id=case['id'],expected=case['label'],predicted=pred,
                pair_evidence=evidence,ms=elapsed,
                groups=[{'stage':g['stage'],'kind':g['kind'],
                         'refs':[[r['source'],r['line'],r.get('start',''),r['value']] for r in g['refs']]} for g in groups])


def summarise(rows):
    tp=fp=fn=tn=0
    for row in rows:
        pos=row['expected'] in CONFLICT
        alarm=row['predicted'] in CONFLICT
        tp+=int(pos and alarm)
        fp+=int(not pos and alarm)
        fn+=int(pos and not alarm)
        tn+=int(not pos and not alarm)
    return dict(n=len(rows),tp=tp,fp=fp,fn=fn,tn=tn,
                precision=tp/(tp+fp) if tp+fp else None,recall=tp/(tp+fn) if tp+fn else None,
                f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
                false_alarm_rate=fp/(fp+tn) if fp+tn else None,
                exact=sum(x['expected']==x['predicted'] for x in rows),
                evidence=sum(x['pair_evidence'] for x in rows),
                supported_exact=sum(x['pair_evidence'] and x['expected']==x['predicted'] for x in rows),
                uncertain=sum(x['predicted']=='uncertain' for x in rows),
                errors=[x['id'] for x in rows if x['expected']!=x['predicted']],
                matrix={label:dict(Counter(x['predicted'] for x in rows if x['expected']==label))
                        for label in ['disjoint','different','same','separate']},
                mean_ms=mean(row['ms'] for row in rows))


def data():
    return dict(synthetic=list(generated_cases(load(HERE/'window_gold.json'))),
                public=[*public_cases(load(HERE/'gold.json')),*public_cases(load(HERE/'holdout_gold.json'))])


def assess(method,sets):
    evaluations={}
    for name,cases in sets.items():
        results=[evaluate(case,method) for case in cases]
        evaluations[name]=dict(counts=summarise(results),results=results)
    return evaluations


def previous(engine,docs,year):
    """The pre-window tool only reported different closing times, not disjointness."""
    out=[]
    for r in engine.inspect(docs)['rows']:
        if r['kind']!='deadline':continue
        kind='different' if r['state']=='conflict' else 'same' if len(r['refs'])>1 else 'single'
        out.append(dict(stage=r['stage'],kind=kind,refs=r['refs']))
    return out


def run():
    from backend import rehearsal
    inputs=data()
    scenario={
        'engine':digest(ROOT/'backend'/'engine.py'),
        'rehearsal':digest(ROOT/'backend'/'rehearsal.py'),
        'classifier':digest(ROOT/'backend'/'classifier.py'),
        'training':digest(ROOT/'backend'/'train.tsv'),
        'benchmark':digest(Path(__file__)),
        'gold':HASHES,'python':platform.python_version()}
    result=dict(version=scenario)
    for key,active in (('ai',True),('rules',False)):
        result[key]=assess(lambda docs,year:rehearsal.compare(docs,year=year,use_ai=active),inputs)
        for name,row in result[key].items(): print(key,name,row['counts'])
    archive=HERE/'window_first.json'
    if not archive.exists():
        with archive.open('x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2)
    else:
        first=json.loads(archive.read_bytes())
        for key in ('ai','rules'):
            for name in inputs:
                stable=lambda pack:[(r['id'],r['predicted'],r['pair_evidence']) for r in pack[key][name]['results']]
                print(key,name,'최초 분류 및 두 원문 근거 일치',stable(first)==stable(result))
        print('최초 기록은 보존했습니다.')
    (HERE/'window_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    run()
