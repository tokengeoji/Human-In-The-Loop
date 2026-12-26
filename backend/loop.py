"""Separate the initial warning from counter-evidence suggested for a human."""
import re
from . import rubric

def guard(rows):
    # Conservative post-check introduced after the frozen retrieval comparison.
    for r in rows:
        e=r['evidence']
        if r['status']!='strong' or not e:
            continue
        if re.search(r'미정|추후.{0,6}(?:결정|정하|정할)|(?:정하지|계획하지|실시하지|설계하지|결정하지|수행하지).{0,3}않|(?:지표|방법|계획|근거|비교|기준|자료|대상).{0,3}없',e['quote']):
            r['caution']='미정 또는 부정 표현을 발견했습니다. 실제로 계획을 제시했는지 확인하세요.'
        elif not e['anchor'] and e['sim']<.045:
            r['caution']='표현은 일부 일치하지만 평가 항목과의 관련성이 낮습니다. 다른 근거가 있는지 살펴보세요.'
        if r.get('caution'):
            r['status']='weak'
    return rows


def search_once(doc,question,topic=""):
    from .semantic import search
    from .intent import recover
    with rubric.lock:
        result=recover(doc['pages'],question,topic) if topic else search(doc['pages'],question)
    return dict(**result,hash=doc['hash'])

def review(doc):
    pages=doc['pages']
    with rubric.lock:
        rows=guard(rubric.inspect_pages(pages,'hybrid'))
    # A neural ranking must not silently clear a warning.
    return dict(rows=rows,doc=doc,headings=rubric.headings(pages),
                blanks=[n for n,p in enumerate(pages,1) if not p.strip()],model='TF-IDF + 규칙')
