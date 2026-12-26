import unittest
from backend.engine import inspect

class PeriodTests(unittest.TestCase):
    def check_period(self, period, invalid):
        result=inspect([{'name':'1차 기획서','pages':['제출 기간 '+period]}])
        self.assertEqual(any('reason' in item for item in result['unsure']),invalid)
        self.assertEqual(len(result['rows']),0 if invalid else 1)
    def test_reverse_date(self):
        self.check_period('1/25 10:00 ~ 1/23 10:00',True)
    def test_reverse_time(self):
        self.check_period('1/25 10:00 ~ 1/25 09:59',True)
    def test_new_year(self):
        self.check_period('12/02 10:00 ~ 1/04 10:00',False)
    def test_explicit_years(self):
        self.check_period('2027.01.01 10:00 ~ 2026.12.31 10:00',True)

class AssignmentTests(unittest.TestCase):
    def test_mixed_stage_override_fails_as_input_error(self):
        from backend.app import analyze
        from fastapi import HTTPException
        doc={'name':'공고','pages':['1차 기획서 제출 기한 1월 4일 10:00\n2차 설계서 제출 기한 1월 12일 10:00']}
        auto=analyze([doc],None,'1차 기획서')
        self.assertEqual(len(auto['rows']),2)
        self.assertFalse(any(r['state']=='conflict' for r in auto['rows']))
        with self.assertRaises(HTTPException) as err:
            analyze([{**doc,'manual':'1차 기획서'}],None,'1차 기획서')
        self.assertEqual(err.exception.status_code,422)
    def test_common_is_assignable(self):
        docs=[{'name':'규칙','pages':['기획서\n제출기한 : ~09월 28일 오전 10시']},
              {'name':'안내','pages':['아이디어 기획서 제출\n9/14 10:00 ~ 9/28 09:59']}]
        self.assertEqual(len(inspect(docs)['rows']),2)
        docs[0]['manual']='1차 기획서'
        assigned=inspect(docs)['rows'][0]
        self.assertEqual(assigned['refs'][0]['automatic_stage'],'공통')
        self.assertEqual(assigned['state'],'conflict')
