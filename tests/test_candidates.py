import unittest
from fastapi.testclient import TestClient

from backend.app import app, example, analyze, DEMO

class CandidateChecks(unittest.TestCase):
    def test_cross_group_hint_does_not_replace_quote_or_assign_stage(self):
        sample=example('practice')
        self.assertEqual(len(sample['windows']),3)
        a,b,c=[w['refs'][0] for w in sample['windows']]
        self.assertNotEqual(a['stage'],c['stage'])
        self.assertEqual(a['target_hint'],c['target_hint'])
        self.assertNotEqual(a['target_hint'],b['target_hint'])
        for r,d in zip((a,b,c),sample['docs']):
            self.assertEqual(r['quote'],d['pages'][0])

    def test_inconsistent_year_never_suggests_a_past_date(self):
        docs=[dict(name=x['name'],pages=[x['text']])for x in DEMO]
        with TestClient(app) as client:
            for year,status in ((2026,'unknown'),(2027,'blocked')):
                data=analyze(docs,None,'1차 기획서',year=year)
                w=next(x for x in data['windows'] if x['stage']=='최종 발표자료')
                self.assertEqual(w['year_clash'],year==2026)
                post=dict(year=year,at='2027-01-24T10:00',decision='same',needs_confirmation=False,refs=w['refs'])
                outcome=client.post('/api/rehearse',json=post).json()['outcome']
                self.assertEqual(outcome['status'],status)
                self.assertIsNone(outcome['suggestion'])
                if year==2026:self.assertEqual(outcome['reason'],'year_clash')
                else:self.assertEqual(outcome['gap_minutes'],2880)

    def test_full_heading_preferred_over_an_incidental_alias(self):
        pages=['검증 계획이라는 제목의 예시', '기대 효과 및 검증 계획 / 사용자 실험\n두 조건에서 처리 시간을 비교합니다.']
        draft=dict(name='example.pdf',format='PDF',hash='example',pages=pages,size=2300)
        data=analyze([dict(name=x['name'],pages=[x['text']])for x in DEMO],draft,'1차 기획서')
        row=next(r for r in data['rows']if r['title']=='기대 효과 및 검증 계획')
        self.assertEqual(row['hit']['page'],2)
        self.assertEqual(row['state'],'review')
