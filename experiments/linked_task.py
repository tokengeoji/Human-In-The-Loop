"""Post-hoc integration diagnosis with the previous 54 inputs, not independent data."""
from pathlib import Path
import sys,json,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from backend.app import analyze
from backend.engine import STAGES
from backend.plan import simulate
from backend.rehearsal import summarize

TITLES={'기획서':'기획서','설계서':'화면 설계서','프로토타입':'프로토타입','발표자료':'발표자료',
        '영상':'시연 영상','참가신청':'참가 신청','코드':'소스 코드'}
def docs(text):
    return [dict(name=k,pages=[v+' 제출 마감 2월 3일 11:00'])for k,v in TITLES.items()]+[dict(name='추가 안내',pages=[text])]

def measure(row):
    # Use actual product output, including lines missed upstream.
    t=time.perf_counter()
    data=analyze(docs(row['text']),None,STAGES[0],2027)
    elapsed=round((time.perf_counter()-t)*1000,3)
    groups=data['windows']
    ref=[(g,r)for g in groups for r in g['refs']if r['source']=='추가 안내']
    automatic=[]
    hints=[]
    outcome=None
    if len(ref)==1:
        bucket,extra=ref[0]
        automatic=[r['source']for r in bucket['refs']if r is not extra]
        if extra['target_hint']!='기타':
            hints=[r['source']for g in groups if g is not bucket for r in g['refs']
                   if r['target_hint']==extra['target_hint']]
        # Simulate a participant who knows the correct label. No actual person.
        if row['label'] in automatic+hints:
            original=next(r for g in groups for r in g['refs'] if r['source']==row['label'])
            pair=summarize([dict(original),dict(extra)],2027)
            outcome=simulate(pair,'2027-02-03T10:30','same')['status']
    return dict(expected=row['label'],style=row['style'],extracted=len(ref)==1,automatic=automatic,
                hints=hints,oracle_status=outcome,ms=elapsed)

def main():
    gold=json.loads((HERE/'title_blind.json').read_text())
    measure(gold[0])
    rows=list(map(measure,gold))
    metrics={'mean_ms':round(sum(r['ms']for r in rows)/len(rows),2)}
    for name,targets in [('known',True),('other',False)]:
        part=[r for r in rows if (r['expected']!='기타')==targets]
        metrics[name]=dict(n=len(part),extracted=sum(r['extracted']for r in part),
            grouped=sum(r['expected'] in r['automatic']for r in part),
            wrong_group=sum(any(x!=r['expected']for x in r['automatic'])for r in part),
            new_hint=sum(r['expected']in r['hints']for r in part),
            wrong_hint=sum(any(x!=r['expected']for x in r['hints'])for r in part),
            oracle_shift=sum(r['oracle_status']=='shift'for r in part))
    print(metrics)
    out=HERE/'linked_task.json'
    if out.exists():
        previous=json.loads(out.read_bytes())
        for a,b in zip(previous['rows'],rows):
            a.pop('ms');b.pop('ms');assert a==b
    else:
        out.write_text(json.dumps(dict(metrics=metrics,rows=rows),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
