"""Pure minute-level KST rehearsal. The historical constraints are immutable."""
from datetime import datetime,timedelta


def _iso(value):
    return datetime.fromisoformat(value) if value else None


def year_clash(refs):
    explicit={r['end_iso'][:4] for r in refs if r.get('end_iso') and len(r['value'].split()[0])==10}
    return bool(explicit and any(r.get('end_iso') and len(r['value'].split()[0])==5
                                and r['end_iso'][:4] not in explicit for r in refs))


def simulate(group, at, decision='auto'):
    if decision not in ('auto','same','separate','defer'):
        raise ValueError('지원하지 않는 연결 판단입니다.')
    instant=datetime.strptime(at,'%Y-%m-%dT%H:%M')
    if instant.isoformat(timespec='minutes')!=at:
        raise ValueError('분 단위 시각을 입력하세요.')
    checks=[]
    for ref in group['refs']:
        a,b=map(_iso,(ref.get('start_iso'),ref.get('end_iso')))
        if (ref.get('start') and not a) or (ref.get('value') and not b) or not (a or b):
            state='unknown'
        elif a and instant<a:
            state='early'
        elif b and instant>b:
            state='late'
        elif instant in (a,b):
            state='boundary'
        else:
            state='within'
        checks.append(state)
    opening,closing=map(_iso,(group.get('opens'),group.get('closes')))
    result=dict(at=at,checks=checks,status='unknown',suggestion=None,minutes=None,
                gap_minutes=None,decision=decision)
    if decision=='separate':
        return dict(result,status='separate')
    if year_clash(group['refs']):
        return dict(result,reason='year_clash',checks=['unknown']*len(checks))
    if (decision=='defer' or (decision!='same' and group.get('needs_confirmation'))
            or not checks or 'unknown' in checks or group.get('incomplete')):
        return result
    if opening and closing and opening>closing:
        return dict(result,status='blocked',gap_minutes=int((opening-closing).total_seconds()/60))
    if opening and closing and opening==closing:
        return dict(result,status='boundary' if instant==opening else 'unknown')
    if closing:
        result['minutes']=int((closing-instant).total_seconds()/60)
        # A planning buffer, not a forecast of upload latency.
        candidate=closing-timedelta(minutes=10)
        if opening and candidate<=opening:
            candidate=opening+timedelta(minutes=int((closing-opening).total_seconds()/120))
        if (not opening or opening<candidate) and candidate<closing:
            result['suggestion']=candidate.isoformat(timespec='minutes')
    if any(s in checks for s in ('early','late')):
        result['status']='shift'
    elif 'boundary' in checks:
        result['status']='boundary'
    elif closing:
        result['status']='within'
    return result
