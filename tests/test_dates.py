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
