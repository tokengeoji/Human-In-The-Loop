"""Behavioral tests for the KST submission rehearsal. Never score these as independent data."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from fastapi.testclient import TestClient

from backend.app import app
from backend.engine import MixedStageError
from backend.plan import simulate
from backend.rehearsal import compare


ROOT = Path(__file__).resolve().parents[1]


def documents(*lines):
    return [dict(name=f'근거 {i}', pages=[text]) for i, text in enumerate(lines, 1)]


def example(dataset, case_id):
    data = json.loads((ROOT / 'experiments' / dataset).read_text(encoding='utf-8'))
    return next(c['docs'] for c in data['cases'] if c['id'] == case_id)


def one(*texts, year=2027):
    group, = compare(documents(*texts), year=year)
    return group


def bounds(group):
    return [{k: ref[k] for k in ('start', 'value')} for ref in group['refs']]


class PublicRehearsals(unittest.TestCase):
    def test_target_competition_no_single_time_solves_final_conflict(self):
        data = json.loads((ROOT / 'backend/sample.json').read_text(encoding='utf-8'))
        sources = [dict(name=r['name'], pages=[r['text']]) for r in data]
        before = deepcopy(sources)
        groups = {g['stage']: g for g in compare(sources, year=2027, use_ai=True)}
        self.assertEqual(sources, before)
        self.assertEqual(set(groups), {'최종 발표자료', '1차 기획서'})
        final = groups['최종 발표자료']
        self.assertEqual(final['kind'], 'disjoint')
        self.assertTrue(final['has_assumption'])
        self.assertEqual(final['opens'], '2027-01-25T10:00')
        self.assertEqual(final['closes'], '2027-01-23T10:00')
        for day, checks in [(22, ['within', 'early']), (24, ['late', 'early']),
                            (26, ['late', 'within'])]:
            with self.subTest(day=day):
                result = simulate(final, f'2027-01-{day}T10:00')
                self.assertEqual(result['checks'], checks)
                self.assertEqual(result['status'], 'blocked')
                self.assertEqual(result['gap_minutes'], 48 * 60)
                self.assertIsNone(result['suggestion'])
        proposal = groups['1차 기획서']
        self.assertEqual(proposal['kind'], 'same')
        self.assertEqual(proposal['opens'], '2026-12-02T10:00')
        self.assertEqual(simulate(proposal, '2027-01-03T18:00')['status'], 'within')

    def test_ambiguous_deliverable_requires_a_reversible_human_decision(self):
        group, = compare(example('gold.json', 'A01'), year=2026)
        self.assertTrue(group['needs_confirmation'])
        self.assertEqual(group['kind'], 'different')
        original = deepcopy(group)
        for decision, expected in [('auto', 'unknown'), ('same', 'shift'),
                                   ('separate', 'separate'), ('defer', 'unknown'),
                                   ('auto', 'unknown')]:
            with self.subTest(decision=decision):
                result = simulate(group, '2026-08-02T08:05', decision)
                self.assertEqual(result['status'], expected)
                if decision == 'same':
                    self.assertEqual(result['checks'], ['late', 'within'])
                    self.assertEqual(result['minutes'], -5)
                    self.assertEqual(result['suggestion'], '2026-08-02T07:50')
                    self.assertEqual(simulate(group, result['suggestion'], 'same')['status'],
                                     'within')
                else:
                    self.assertIsNone(result['suggestion'])
                    self.assertIsNone(result['minutes'])
                self.assertEqual(group, original)

    def test_one_minute_discrepancy_preserves_evidence_after_adjustment(self):
        docs = example('holdout_gold.json', 'C01')
        group, = compare(docs, year=2026)
        self.assertEqual((group['stage'], group['kind']), ('1차 기획서', 'different'))
        self.assertEqual(group['closes'], '2026-09-28T09:59')
        original = deepcopy(group)
        for instant, status, checks in [
            ('09:58', 'within', ['within', 'within']),
            ('09:59', 'boundary', ['within', 'boundary']),
            ('10:00', 'shift', ['boundary', 'late']),
            ('10:01', 'shift', ['late', 'late']),
        ]:
            result = simulate(group, '2026-09-28T' + instant)
            self.assertEqual((result['status'], result['checks']), (status, checks))
        self.assertEqual(group, original)
        for ref, doc in zip(group['refs'], docs, strict=True):
            lines = doc['pages'][ref['page'] - 1].splitlines()
            self.assertEqual(ref['source'], doc['name'])
            self.assertEqual(ref['quote'], lines[ref['line'] - 1])
            self.assertEqual(ref['context'], lines[ref['line'] - 2])


class WindowSafety(unittest.TestCase):
    def test_model_only_link_cannot_block_a_plan_without_human_confirmation(self):
        docs = documents('발표덱 제출 1월 23일 10시', '발표자료 제출 1/25 10:00 ~ 1/27 10:00')
        self.assertEqual(len(compare(docs, use_ai=False)), 2)
        group, = compare(docs, use_ai=True)
        self.assertEqual(group['stage'], '최종 발표자료')
        self.assertTrue(group['needs_confirmation'])
        at = '2027-01-26T09:00'
        self.assertEqual(simulate(group, at)['status'], 'unknown')
        self.assertEqual(simulate(group, at, 'same')['status'], 'blocked')
        self.assertEqual(simulate(group, at, 'separate')['status'], 'separate')
        self.assertEqual(simulate(group, at, 'defer')['status'], 'unknown')

    def test_latest_open_earliest_close_regardless_of_source_order(self):
        notices = ['기획서 제출 기간 1/1 08:00 ~ 1/5 10:00',
                   '기획서 제출 기간 1/2 09:00 ~ 1/4 11:00',
                   '기획서 제출 기간 1/1 09:00 ~ 1/3 18:00']
        for texts in [notices, notices[::-1]]:
            group = one(*texts)
            self.assertEqual((group['opens'], group['closes']),
                             ('2027-01-02T09:00', '2027-01-03T18:00'))
            for at, status in [('02T08:59', 'shift'), ('02T09:00', 'boundary'),
                               ('02T09:01', 'within'), ('03T18:00', 'boundary'),
                               ('03T18:01', 'shift')]:
                self.assertEqual(simulate(group, '2027-01-' + at)['status'], status)

    def test_no_invented_minute_between_touching_or_adjacent_windows(self):
        for minute in ['00', '01', '02']:
            group = one(f'기획서 마감 1/2 10:{minute}', '기획서 제출 기간 1/2 10:00 ~ 1/3 10:00')
            result = simulate(group, '2027-01-02T10:00')
            self.assertEqual(result['status'], 'boundary')
            if minute == '02':
                self.assertEqual(result['suggestion'], '2027-01-02T10:01')
                self.assertEqual(simulate(group, result['suggestion'])['status'], 'within')
            else:
                self.assertIsNone(result['suggestion'])
            if minute == '00':
                self.assertEqual(group['kind'], 'uncertain')
                self.assertEqual(simulate(group, '2027-01-02T10:01')['status'], 'unknown')

    def test_incomplete_or_reversed_window_cannot_be_resolved_by_clicking_same(self):
        for period in ['1/25 10:00 ~ 1/23 10:00', '1/25 10:00 ~ 1/25 09:59',
                       '2027.01.01 10:00 ~ 2026.12.31 10:00', '2/29 10:00',
                       '1/4', '1/2 ~ 1/4 10:00', '1/2 10:00 ~ 1/4']:
            with self.subTest(period=period):
                group = one('기획서 제출 기간 ' + period, '기획서 마감 1/4 11:00')
                self.assertEqual(group['kind'], 'uncertain')
                self.assertTrue(group['incomplete'])
                result = simulate(group, '2027-01-03T10:00', 'same')
                self.assertEqual(result['status'], 'unknown')
                self.assertIsNone(result['suggestion'])
        opening = one('기획서 제출 시작 1/2 10:00')
        self.assertEqual(simulate(opening, '2027-01-03T10:00')['status'], 'unknown')

    def test_cross_year_and_explicit_year_precedence(self):
        for start, end, assumption in [
            ('12/22', '1/4', True), ('2026.12.22', '1/4', True),
            ('12/22', '2027.01.04', True), ('2026.12.22', '2027.01.04', False),
        ]:
            with self.subTest(start=start, end=end):
                year = 2027 if (start, end) == ('12/22', '1/4') else 2030
                group = one(f'기획서 제출 {start} 10:00 ~ {end} 10:00', year=year)
                self.assertEqual((group['opens'], group['closes'], group['has_assumption']),
                                 ('2026-12-22T10:00', '2027-01-04T10:00', assumption))
                self.assertEqual(simulate(group, '2026-12-31T23:59')['status'], 'within')

    def test_separate_winter_open_line_must_not_create_false_impossibility(self):
        group = one('기획서 제출 시작 12월 22일 10:00\n기획서 제출 마감 2027.01.04 10:00')
        self.assertTrue(group['has_assumption'])
        result = simulate(group, '2027-01-03T09:00')
        self.assertEqual(result['status'], 'within')
        self.assertEqual(group['opens'], '2026-12-22T10:00')

    def test_multiple_possible_open_years_abstain_and_survive_api_roundtrip(self):
        group = one('기획서 제출 시작 12/22 10:00', '기획서 마감 2027.01.04 10:00',
                    '기획서 마감 2028.01.04 10:00')
        self.assertEqual(group['kind'], 'uncertain')
        self.assertTrue(group['incomplete'])
        at = '2027-01-03T09:00'
        self.assertEqual(simulate(group, at, 'same')['status'], 'unknown')
        with TestClient(app) as client:
            payload = dict(year=2027, refs=bounds(group), at=at, decision='same')
            response = client.post('/api/rehearse', json=payload)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()['outcome']['status'], 'unknown')

    def test_abbreviated_end_cannot_turn_opening_into_deadline(self):
        for period, close in [('1월 25일 10:00 ~ 27일 10:00', '2027-01-27T10:00'),
                              ('1/25 10:00 ~ 12:00', '2027-01-25T12:00'),
                              ('1/25 10:00부터 12:00까지', '2027-01-25T12:00'),
                              ('2027.01.25 10:00 - 27일 오후 2시 15분', '2027-01-27T14:15'),
                              ('1/25 10:00 ~', None), ('1/25 10:00 이후', None)]:
            with self.subTest(period=period):
                group = one('기획서 제출 ' + period)
                self.assertEqual(group['opens'], '2027-01-25T10:00')
                self.assertEqual(group['closes'], close)
                before = simulate(group, '2027-01-25T09:59')
                self.assertEqual(before['status'], 'shift')
                after = simulate(group, '2027-01-25T10:30')
                self.assertEqual(after['status'], 'within' if close else 'unknown')
                if not close:
                    self.assertIsNone(after['suggestion'])

    def test_foreign_zone_not_kst_but_presentation_title_is_valid(self):
        for zone in ['PT', 'ET', 'PDT', 'EDT', 'GMT', 'CET', '미국 서부 시간']:
            with self.subTest(zone=zone):
                self.assertEqual(compare(documents('기획서 제출 마감 1/4 10:00 ' + zone)), [])
        self.assertEqual(compare(documents('PT 기준 기획서 제출 마감 1/4 10:00')), [])
        group = one('최종 PT 자료 제출 1/4 10:00 KST', '최종 PPT 제출 1/4 10:00')
        self.assertEqual((group['stage'], group['kind']), ('최종 발표자료', 'same'))

    def test_deliverable_types_override_a_shared_round(self):
        for repository in ['GitHub', '깃허브', 'GitLab', '코드 저장소']:
            with self.subTest(repository=repository):
                groups = compare(documents('3차 웹 서비스 URL 제출 마감 1/10 10:00',
                                           f'3차 {repository} 링크 제출 1/15 10:00'))
                self.assertCountEqual([g['stage'] for g in groups], ['3차 프로토타입', '3차 코드'])
                self.assertTrue(all(g['kind'] == 'single' for g in groups))
        aliases = one('3차 GitHub 링크 제출 1/15 10:00', '3차 깃허브 저장소 마감 1/15 10:00')
        self.assertEqual(aliases['kind'], 'same')
        reports = compare(documents('중간보고서 제출 마감 1/25 10:00',
                                    '최종 보고서\n보고서 제출 마감 2/26 10:00'))
        self.assertCountEqual([g['stage'] for g in reports], ['중간 보고서', '최종 보고서'])
        self.assertTrue(all(g['kind'] == 'single' for g in reports))

    def test_separate_deliverables_rounds_and_non_submission_events(self):
        sources = documents('1차 기획서 제출 마감 1/4 10:00\n2차 기획서 제출 마감 1/5 11:00',
                            '영상 제출 마감 1/6 10:00\n참가 신청 마감 1/1 10:00',
                            '평가 기간 1/4 10:00 ~ 1/7 10:00\n기획서 제출 파일은 1.5MB 이하',
                            '기획서 제출 마감 1/2 10:00 UTC\n기획서 제출 마감 취소 1/3 10:00')
        groups = compare(sources)
        self.assertCountEqual([g['stage'] for g in groups],
                              ['1차 기획서', '2차 기획서', '영상', '참가 신청'])
        self.assertTrue(all(g['kind'] == 'single' for g in groups))
        with self.assertRaises(MixedStageError):
            compare([{**sources[0], 'manual': '1차 기획서'}])

    def test_noon_and_midnight(self):
        for clock, hour in [('오전 12시', '00'), ('오후 12시', '12'), ('정오', '12')]:
            self.assertEqual(one('기획서 마감 1월 4일 ' + clock)['closes'],
                             '2027-01-04T' + hour + ':00')


class ParticipantApi(unittest.TestCase):
    def test_real_upload_then_rehearse_with_untrusted_computed_fields(self):
        with TestClient(app) as client:
            text = '기획서 제출 기간 12월 22일 10:00 ~ 1월 4일 10:00'
            response = client.post('/api/analyze', data={'target': '1차 기획서', 'year': '2027'},
                                   files={'rules': ('notice.txt', text.encode(), 'text/plain')})
            self.assertEqual(response.status_code, 200, response.text)
            group, = response.json()['windows']
            self.assertEqual(group['refs'][0]['quote'], text)
            trial = dict(year=2027, refs=bounds(group), at='2027-01-04T10:01')
            self.assertEqual(client.post('/api/rehearse', json=trial).json()['outcome']['status'],
                             'unknown')  # No explicit participant decision or matching signal.
            trial.update(decision='same', closes='2029-01-04T10:00')
            trial['refs'][0]['end_iso'] = '2029-01-04T10:00'
            response = client.post('/api/rehearse', json=trial)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()['outcome']['status'], 'shift')
            self.assertEqual(response.json()['window']['closes'], '2027-01-04T10:00')
            self.assertEqual(response.headers['cache-control'], 'no-store')

    def test_invalid_participant_inputs_are_not_silently_normalized(self):
        base = dict(year=2027, refs=[{'value': '01.04 10:00'}], at='2027-01-03T12:00')
        with TestClient(app) as client:
            for invalid in [dict(year=2100), dict(refs=[]), dict(decision='accept'),
                            dict(at='2027-02-29T10:00'), dict(at='2027-01-03T24:00'),
                            dict(at='2027-1-3T9:0'), dict(at='2027-01-03T09:00Z')]:
                with self.subTest(invalid=invalid):
                    response = client.post('/api/rehearse', json=base | invalid)
                    self.assertEqual(response.status_code, 422)
