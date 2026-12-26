"""Replay an idealized source-level correction, never counting it as blind performance."""
import json
from copy import deepcopy
from run import HERE, evaluate, summarise
from backend.engine import inspect
from backend.app import analyze

gold=json.loads((HERE/'holdout_gold.json').read_text())
pre=[]; post=[]; actions=[]
for c in gold['cases']:
    patched=deepcopy(c)
    auto=evaluate(c)
    pre.append(auto)
    for i,doc in enumerate(patched['docs'],1):
        true={e[3] for e in c['expected'] if e[0]==i}
        predicted={e[3] for e in auto['predictions'] if e[0]==i}
        if len(true)==1 and predicted and predicted!=true:
            doc['manual']=next(iter(true))
            actions.append([c['id'],doc['name'],doc['manual']])
    post.append(evaluate(patched))
    if c['id']=='C01':
        assert pre[-1]['flagged']==[] and post[-1]['flagged']==['1차 기획서']
        assert [x['pages'] for x in c['docs']]==[x['pages'] for x in patched['docs']]
report={'before':summarise(pre),'assisted':summarise(post),'corrections':actions}
(HERE/'intervention.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print(report)
