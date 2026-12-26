"""API boundary for participant-owned hypothetical plans. Accept times only."""
from .targets import classify
from hashlib import sha256
from typing import Annotated,Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from .rehearsal import compare, summarize
from .plan import simulate, year_clash

router=APIRouter()
Moment=Annotated[str,Field(max_length=16,pattern=r'^((20\d{2}\.)?\d{2}\.\d{2}( [0-2]\d:[0-5]\d)?)?$')]

class Bounds(BaseModel):
    start:Moment=''
    value:Moment=''

class Trial(BaseModel):
    refs:list[Bounds]=Field(min_length=1,max_length=256)
    decision:Literal['same','separate','defer','auto']='auto'
    year:int=Field(ge=2000,le=2099)
    at:str=Field(max_length=16)
    needs_confirmation:bool=True

@router.post('/api/rehearse')
def rehearse(trial:Trial):
    try:
        window=summarize([r.model_dump() for r in trial.refs],trial.year)
        window['needs_confirmation']=trial.needs_confirmation
        return dict(outcome=simulate(window,trial.at,trial.decision),window=window)
    except (ValueError,OverflowError):
        raise HTTPException(422,'기준 연도와 예정 시각을 확인해 주세요.')

def attach_windows(result, docs, year):
    # Keep a single interpretation of a date in both the rehearsal and file views.
    groups=compare(docs,year)
    refs=[r for g in groups for r in g['refs']]
    labels=classify([r['context']+' '+r['quote'] for r in refs])
    for r,label in zip(refs,labels):
        r['target_hint']=label
    result['windows']=groups
    rows=[r for r in result['rows'] if r['kind']!='deadline']
    for g in groups:
        stage=g['stage']
        refs=g['refs']
        g['key']=sha256(repr([(z['source'],z['page'],z['line'],z['quote'],z['context'],z['stage'],z['method']) for z in refs]).encode()).hexdigest()[:16]
        g['year_clash']=year_clash(refs)
        conflict=not g['year_clash'] and g['kind'] in ('disjoint','different')
        finding='  /  '.join(dict.fromkeys(z['value'] or '시작 '+z['start'] for z in refs))
        reason=('같은 제출물인지와 빠진 시각을 원문에서 확인하세요.' if g['needs_confirmation'] or g['incomplete'] else
                '제출 리허설에서 출처별 시간 조건과 내 계획을 대조하세요.')
        if g['year_clash']:reason='명시된 마감 연도와 가정한 연도가 다릅니다. 자료 편집에서 연도를 확인하세요.'
        rows.append(dict(stage=stage,kind='deadline',title=stage+' 마감',id=stage+'|deadline|',
                         signature=g['key'],refs=refs,hit=None,finding=finding,fix=reason,
                         state='conflict' if conflict else 'review'))
    result['rows']=sorted(rows,key=lambda r:(['conflict','missing','review','ok'].index(r['state']),r['kind']!='deadline'))
    result['fact_count']=sum(len(r['refs']) for r in rows)
    result['year']=year
    return result
