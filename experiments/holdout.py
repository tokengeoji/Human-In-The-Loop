"""Evaluate the pre-labelled second set exactly once per arm. Never update the
archived first measurements implicitly. From project root: python experiments/holdout.py
"""
from __future__ import annotations

import csv
import json
import platform
import statistics
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from run import HERE, ROOT, TRAIN, digest, engine, evaluate, parse, summarise

GOLD_HASH='1768a91c1ea543edba470d481caa0898e819f32125e9ef99ef62e70115743d89'
GOLD=HERE/'holdout_gold.json'
ARCHIVE=HERE/'holdout_results.json'


def omission(cases,drafts):
    samples=[]
    counts=Counter()
    for sample in drafts:
        item=cases[sample['case']]
        scopes={row[4] for row in item['expected'] if row[2]=='content'}
        positive=set(sample['present'])
        assert positive <= scopes
        missing=scopes-positive
        start=perf_counter_ns()
        draft=parse(sample['name'],sample['body'].encode('utf-8'),True)
        rows=engine.inspect(item['docs'],draft)['rows']
        elapsed=(perf_counter_ns()-start)/1e6
        flags={r['title'] for r in rows if r['kind']=='content' and r['state']=='missing'}
        counts.update(tp=len(flags&missing),fp=len(flags&positive),tn=len(positive-flags),
                      fn=len(missing-flags),unscoped_warnings=len(flags-scopes))
        samples.append(dict(case=item['id'],name=sample['name'],ms=elapsed,
                            missed=sorted(missing-flags),false_alarms=sorted(flags&positive),
                            out_of_scope=sorted(flags-scopes),expected=sorted(missing)))
    return dict(counts,details=samples,recall=counts['tp']/(counts['tp']+counts['fn']),
                fpr=counts['fp']/(counts['tn']+counts['fp']),
                avg_ms=statistics.mean(s['ms'] for s in samples))


def arm(data):
    cases=data['cases']
    records=[]
    for case in cases:
        start=perf_counter_ns()
        record=evaluate(case)
        record['ms']=(perf_counter_ns()-start)/1e6
        records.append(record)
    groups={'all':records,'application':[x for x in records if x['id'].endswith('00')],
            'submissions':[x for x in records if not x['id'].endswith('00')]}
    groups.update({src:[x for x in records if x['src']==src] for src in data['sources']})
    timing=dict(first_ms=records[0]['ms'],mean_with_first=statistics.mean(r['ms'] for r in records),
                mean_other_ms=statistics.mean(r['ms'] for r in records[1:]),
                median_ms=statistics.median(r['ms'] for r in records))
    return dict(summary={k:summarise(items) for k,items in groups.items()},cases=records,
                omissions=omission({x['id']:x for x in cases},data['drafts']),timing=timing)


def main():
    if digest(GOLD)!=GOLD_HASH:
        raise SystemExit('고정 정답 파일이 변경되었습니다.')
    data=json.loads(GOLD.read_text(encoding='utf-8'))
    old=json.loads((HERE/'gold.json').read_text(encoding='utf-8'))
    assert not ({s['url'] for s in old['sources'].values()} & {s['url'] for s in data['sources'].values()})
    with TRAIN.open(encoding='utf-8') as file:
        trained={r['text'].strip() for r in csv.DictReader(file,delimiter='\t')}
    seen={line.strip() for case in data['cases'] for doc in case['docs'] for line in doc['pages'][0].splitlines()}
    version=dict(engine=digest(ROOT/'backend/engine.py'),classifier=digest(ROOT/'backend/classifier.py'),
                 runner=digest(HERE/'run.py'),app=digest(ROOT/'backend/app.py'),train=digest(TRAIN),
                 holdout=digest(Path(__file__)),gold=digest(GOLD),overlap=sorted(seen&trained),
                 python=platform.python_version(),arch=platform.machine())
    full=arm(data)
    with patch.object(engine,'predict',lambda texts:[('other',0.0)]*len(texts)):
        rules=arm(data)
    out=dict(version=version,C=full,rules=rules)
    if not ARCHIVE.exists():
        with ARCHIVE.open('x',encoding='utf-8') as fh:
            json.dump(out,fh,ensure_ascii=False,indent=2)
            fh.write('\n')
    else:
        original=json.loads(ARCHIVE.read_text(encoding='utf-8'))
        for key in ('C','rules'):
            print(key,'기존 집계와 일치',original[key]['summary']==out[key]['summary'])
        print('원 측정 파일을 유지합니다.')
    for key in ('C','rules'):
        for section in ('all','submissions','application'):
            print(key,section,out[key]['summary'][section])
        print(out[key]['timing'])
        print({k:v for k,v in out[key]['omissions'].items() if k!='details'})


if __name__=='__main__':
    main()
