"""Local, label-frozen regression benchmark. See docs/evaluation_report.md."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import statistics as stats
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from backend import engine
from backend.app import parse
from backend.classifier import TRAIN

REPEATS = 7


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_gold():
    for row in (HERE / 'gold.sha256').read_text().splitlines():
        checksum, name = row.split()
        if digest(HERE / name) != checksum:
            raise RuntimeError(f'{name} 변경됨. 정답 기준 확인 후 별도 버전에서 실행하세요.')
    return json.loads((HERE / 'gold.json').read_text(encoding='utf-8'))


def ratio(n, d):
    return n / d if d else None


def by_fact(entries):
    # Predicting the right requirement and citing the right line are distinct checks.
    return Counter((src, kind, stage, value) for src, line, kind, stage, value in entries)


def evaluate(item):
    gold = [tuple(e) for e in item['expected']]
    docs = item['docs']
    names = {doc['name']: n for n, doc in enumerate(docs, 1)}
    result = engine.inspect(docs)
    predicted, verifiable = [], []
    conflicts = []
    for row in result['rows']:
        if row['kind'] == 'deadline' and row['state'] == 'conflict':
            conflicts.append(row['stage'])
        for fact in row['refs']:
            index = names.get(fact['source'], 0)
            entry = (index, fact['line'], fact['kind'], fact['stage'], fact['value'])
            predicted.append(entry)
            if index and fact['page'] == 1:
                lines = docs[index-1]['pages'][0].splitlines()
                if 1 <= fact['line'] <= len(lines) and fact['quote'] == lines[fact['line']-1].strip():
                    verifiable.append(entry)
    g, p = by_fact(gold), by_fact(predicted)
    required_dates = [entry for entry in gold if entry[2] == 'deadline']
    got_dates = [entry for entry in predicted if entry[2] == 'deadline']
    # Match remaining tuples without stage. Count a stage error only if all
    # other dimensions match after removing already-correct predictions.
    def drop_stage(counter):
        return Counter((doc,kind,value) for doc,kind,stage,value in counter.elements())
    wrong_stage = (drop_stage(g-p) & drop_stage(p-g)).total()
    return dict(exact_quote=len(verifiable),wrong_stage=wrong_stage,id=item['id'],src=item['source'],target=len(gold),pred=len(predicted),
                tp=(g & p).total(), evidence=(Counter(gold) & Counter(verifiable)).total(),
                missed=list((g-p).elements()), extra=list((p-g).elements()),
                need=item['conflicts'], flagged=sorted(set(conflicts)),
                dates_complete=by_fact(required_dates)==by_fact(got_dates),
                predictions=predicted, uncertain=len(result['unsure']))


def summarise(results):
    counts = {k:sum(r[k] for r in results) for k in ('target','pred','tp','evidence','uncertain','exact_quote','wrong_stage')}
    p,g,h = counts['pred'],counts['target'],counts['tp']
    date_tests = [r for r in results if r['need'] is not None]
    errors = [r['id'] for r in date_tests if r['flagged']!=r['need']]
    complete_correct = sum(r['dates_complete'] and r['flagged']==r['need'] for r in date_tests)
    n = len(date_tests)
    counts.update(units=len(results),precision=ratio(h,p),recall=ratio(h,g),f1=ratio(2*h,p+g),
                  evidence_precision=ratio(counts['evidence'],p),
                  conflicts_correct=n-len(errors),conflicts_total=n,
                  conflicts_pos=sum(bool(r['need']) for r in date_tests),
                  conflicts_tp=sum(bool(r['need']) and r['flagged']==r['need'] for r in date_tests),
                  conflicts_fp=sum(not r['need'] and bool(r['flagged']) for r in date_tests),
                  conflicts_errors=errors,conflicts_accuracy=ratio(n-len(errors),n),
                  dates_and_conflicts_correct=complete_correct)
    return counts


def omission(gold, case):
    out=[]
    aggregate=Counter()
    for draft in gold['drafts']:
        path=HERE/draft['path']
        parsed=parse(path.name,path.read_bytes(),True)
        rows=engine.inspect(case['docs'],parsed)['rows']
        warnings={r['title'] for r in rows if r['kind']=='content' and r['state']=='missing'}
        present=set(draft['present'])
        absent=set(gold['topics'])-present
        for key,values in [('tp',warnings&absent),('fp',warnings&present),('tn',present-warnings),('fn',absent-warnings)]:
            aggregate[key]+=len(values)
        out.append({'file':path.name,'purpose':draft['purpose'],'missed':sorted(absent-warnings),
                    'false_alarms':sorted(present&warnings),'expected':len(absent),'detected':len(warnings&absent)})
    tp,fp,tn,fn=(aggregate[k] for k in ('tp','fp','tn','fn'))
    return dict(aggregate,recall=ratio(tp,tp+fn),fpr=ratio(fp,fp+tn),precision=ratio(tp,tp+fp),details=out)


def timed(gold):
    cases=gold['cases']
    h04=next(c for c in cases if c['id']=='H04')
    files=[(d['path'],(HERE/d['path']).read_bytes()) for d in gold['drafts']]
    ms=[]
    files_ms=[]
    for _ in range(REPEATS):
        for c in cases:
            t=perf_counter_ns()
            engine.inspect(c['docs'])
            ms.append((perf_counter_ns()-t)/1e6)
        for name,buf in files:
            t=perf_counter_ns()
            engine.inspect(h04['docs'],parse(name,buf,True))
            files_ms.append((perf_counter_ns()-t)/1e6)
    return dict(calls=len(ms),mean_ms=stats.mean(ms),median_ms=stats.median(ms),
                draft_calls=len(files_ms),draft_mean_ms=stats.mean(files_ms))


def merged_target(cases):
    # Preserve source order across known excerpts. Do not fetch or store additional text.
    merged = {}
    expected=[]
    for c in cases:
        if c['source'] != 'H':
            continue
        for d in c['docs']:
            for line, text in zip(d['capture_lines'],d['pages'][0].splitlines(),strict=True):
                if merged.setdefault(line,text) != text:
                    raise ValueError('원문 행 번호 중복')
        for f,l,kind,stage,value in c['expected']:
            expected.append((c['docs'][f-1]['capture_lines'][l-1],kind,stage,value))
    order=sorted(merged)
    doc={'name':'대회안내','pages':['\n'.join(merged[n] for n in order)]}
    return {'id':'합본','docs':[doc],'source':'H',
            'expected':[(1,order.index(ln)+1,kind,stage,value) for ln,kind,stage,value in expected],
            'conflicts':['최종 발표자료']}


def evaluate_variant(gold):
    records=[evaluate(c) for c in gold['cases']]
    subsets={'all':records,'public':[r for r in records if r['src']!='S'],
             'other_public':[r for r in records if r['src'] not in ('S','H')],
             'target':[r for r in records if r['src']=='H'],
             'synthetic':[r for r in records if r['src']=='S']}
    metrics={key:summarise(rows) for key,rows in subsets.items()}
    omissions=omission(gold,next(c for c in gold['cases'] if c['id']=='H04'))
    return dict(metrics=metrics,omissions=omissions,timing=timed(gold),cases=records,
                merged=evaluate(merged_target(gold['cases'])))


def main():
    gold=load_gold()
    t=perf_counter_ns()
    engine.inspect(gold['cases'][0]['docs'])
    first=(perf_counter_ns()-t)/1e6
    trained=evaluate_variant(gold)
    with patch.object(engine,'predict',lambda texts:[('other',0.0)]*len(texts)):
        rules=evaluate_variant(gold)
    with TRAIN.open(encoding='utf-8') as train:
        train_lines={r['text'].strip() for r in csv.DictReader(train,delimiter='\t')}
    lines={s.strip() for c in gold['cases'] for doc in c['docs'] for s in doc['pages'][0].splitlines()}
    version=dict(python=platform.python_version(),arch=platform.machine(),repeat=REPEATS,
                 gold=digest(HERE/'gold.json'),engine=digest(ROOT/'backend/engine.py'),
                 classifier=digest(ROOT/'backend/classifier.py'),train=digest(TRAIN),
                 line_overlap=sorted(train_lines & lines),first_ms=first)
    results={'version':version,'C':trained,'rules':rules}
    (HERE/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    from report import write_report
    write_report(ROOT,gold,results)
    for key in ('C','rules'):
        print(key,results[key]['metrics']['all'])
        print(results[key]['timing'])
        for row in results[key]['cases']:
            if row['missed'] or row['extra']:
                print(row['id'],'missed',row['missed'],'extra',row['extra'])
    print(trained['omissions'])


if __name__=='__main__':
    main()
