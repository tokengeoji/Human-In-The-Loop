"""First comparison on a fresh separate sample. Each set contains a single relevant excerpt."""
from pathlib import Path
import json
from hashlib import sha256
from time import perf_counter
from backend import second_pass as q, semantic as s
from experiments.probe_search import run,patch

HERE=Path(__file__).resolve().parent
if __name__=='__main__':
    raw=(HERE/'search_holdout.json').read_bytes()
    assert sha256(raw).hexdigest()=='72745f358dbc50de0d439d6584c16ffa9c2c355fce9100eb58f757979fee811f'
    rows=json.loads(raw)
    assert len(rows)==16 and s.local_model() and q.model()
    with patch.object(s,'_neural',return_value=None):
        lexical=run(rows,s.FALLBACK)
    dense=run(rows,s.E5)
    retrieve=s.search
    def second(pages,question):
        v=retrieve(pages,question)
        return dict(v,model='E5 + Qwen3',rows=q.rerank(question,v['rows']))
    with patch.object(s,'search',second):
        combined=run(rows,'E5 + Qwen3')
    out=dict(data=sha256(raw).hexdigest(),tfidf=lexical,e5=dense,qwen3=combined)
    (HERE/'second_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
