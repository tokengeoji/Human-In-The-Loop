"""Behavioral regressions from the first review, separate from benchmark labels."""
from io import BytesIO
import json
from pathlib import Path
import unittest

from fastapi import HTTPException
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from backend.app import app, parse
from backend.engine import inspect


SAMPLE = Path(__file__).resolve().parents[1] / 'frontend' / '가상_기획서.pdf'


def sources(*texts):
    return [{'name': f'근거 {i}', 'pages': [text]} for i, text in enumerate(texts, 1)]


def select(result, kind):
    return [row for row in result['rows'] if row['kind'] == kind]


def facts(result, kind):
    return [(ref['stage'], ref['value']) for row in select(result, kind)
            for ref in row['refs']]


class ExtractionChecks(unittest.TestCase):
    def test_decimal_megabytes_are_not_dates(self):
        result = inspect(sources('1차 제출 파일은 1.5MB 이하', '1차 제출 기한 1월 4일 10:00'))
        self.assertEqual(facts(result, 'mb'), [('1차 기획서', 1.5)])
        self.assertEqual(facts(result, 'deadline'), [('1차 기획서', '01.04 10:00')])

    def test_exempt_and_optional_are_not_required(self):
        for text in ['PDF로 제출하지 않아도 됩니다.', 'PDF 제출은 선택입니다.',
                     '선택 제출물: 시연 URL', '기획서 PDF 제출은 필수가 아닙니다.',
                     'URL 제출 여부 자체에는 가산점을 부여하지 않습니다.']:
            with self.subTest(text=text):
                result = inspect(sources(text))
                self.assertEqual(facts(result, 'format'), [])
                self.assertEqual(facts(result, 'link'), [])

    def test_required_clause_survives_optional_neighbor(self):
        text = '1차 기획서 제출은 PDF 필수, URL 선택 제출입니다.'
        result = inspect(sources(text))
        self.assertEqual(facts(result, 'format'), [('1차 기획서', 'PDF')])
        self.assertEqual(facts(result, 'link'), [])
        # Preserve the full line, including the qualifying clause, for audit.
        self.assertEqual(select(result, 'format')[0]['refs'][0]['quote'], text)

    def test_final_demo_url_uses_nearest_heading(self):
        text = ('2. 2차 UX/UI 설계서\n선택 제출물: 클릭 가능한 화면 프로토타입 URL\n'
                '3. 3차 최종 프로토타입\n필수 제출물\n프로토타입 URL\n'
                '4. 최종 발표자료\n필수 제출물\n최종 발표자료 PDF\n'
                '발표·시연에 사용할 프로토타입 URL')
        result = inspect(sources(text))
        self.assertCountEqual(facts(result, 'link'),
                              [('3차 프로토타입', 'URL'), ('최종 발표자료', 'URL')])

    def test_count_of_figures_is_not_page_limit(self):
        result = inspect(sources('1차 기획서 PDF 최대 20쪽', '1차 기획서에 포함할 그림은 최대 3장'))
        self.assertEqual(facts(result, 'pages'), [('1차 기획서', 20)])
        self.assertFalse(any(r['state'] == 'conflict' for r in result['rows']))

    def test_distinct_deliverables_are_not_conflicting_formats(self):
        result = inspect(sources('1차 기획서 필수 제출물: 기획서 PDF',
                                 '1차 기획서 필수 제출물: 소스 코드 ZIP'))
        self.assertIn(('1차 기획서', 'PDF'), facts(result, 'format'))
        self.assertFalse(any(r['state'] == 'conflict' for r in result['rows']))

    def test_page_limit_conflict_within_stage(self):
        result = inspect(sources('1차 기획서 최대 20쪽', '1차 기획서 최대 10쪽'))
        pages = select(result, 'pages')
        self.assertEqual([r['state'] for r in pages], ['conflict'])
        self.assertEqual({ref['value'] for ref in pages[0]['refs']}, {10, 20})

    def test_distinct_stages_are_not_conflicting(self):
        result = inspect(sources('1차 기획서 최대 20쪽', '2차 설계서 최대 10쪽'))
        self.assertCountEqual(facts(result, 'pages'), [('1차 기획서', 20), ('2차 설계서', 10)])
        self.assertFalse(any(r['state'] == 'conflict' for r in result['rows']))

    def test_explicitly_conflicting_times_and_traceability(self):
        documents = sources('1차 제출 기한 1월 4일 10:00',
                            '1차 기획서 제출\n\n1/1 10:00 ~ 1/4 10:10')
        result = inspect(documents)
        deadlines = select(result, 'deadline')
        self.assertEqual([r['state'] for r in deadlines], ['conflict'])
        self.assertCountEqual(facts(result, 'deadline'),
                              [('1차 기획서', '01.04 10:00'), ('1차 기획서', '01.04 10:10')])
        for ref in deadlines[0]['refs']:
            src = next(doc for doc in documents if doc['name'] == ref['source'])
            original = src['pages'][ref['page'] - 1].splitlines()[ref['line'] - 1]
            self.assertEqual(ref['quote'], original)

    def test_replacement_invalidates_file_check_but_not_date(self):
        rules = sources('1차 기획서 제출 기한 1월 4일 10:00\n1차 기획서 필수 제출물 PDF')
        first = inspect(rules, parse('a.txt', b'alpha', True))
        second = inspect(rules, parse('a.txt', b'bravo', True))
        self.assertEqual(select(first, 'deadline')[0]['signature'],
                         select(second, 'deadline')[0]['signature'])
        self.assertNotEqual(select(first, 'format')[0]['signature'],
                            select(second, 'format')[0]['signature'])


class FileChecks(unittest.TestCase):
    def test_pdf_text_pages_and_measurements(self):
        raw = SAMPLE.read_bytes()
        pdf = parse(SAMPLE.name, raw, True)
        self.assertEqual((pdf['format'], pdf['size'], len(pdf['pages'])), ('PDF', len(raw), 2))
        self.assertIn('제안요약', ''.join(pdf['pages'][0].split()))
        self.assertIn('구현계획', ''.join(pdf['pages'][1].split()))
        for limit, state in [(1, 'missing'), (2, 'ok')]:
            result = inspect(sources(f'기획서 PDF 최대 {limit}쪽'), pdf)
            self.assertEqual([r['state'] for r in select(result, 'pages')], [state])

    def test_textless_and_encrypted_pdf_are_rejected(self):
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=500)
        for encrypted in [False, True]:
            with self.subTest(encrypted=encrypted):
                if encrypted:
                    writer.encrypt('sample')
                buf = BytesIO()
                writer.write(buf)
                with self.assertRaises(HTTPException) as error:
                    parse('example.pdf', buf.getvalue())
                self.assertEqual(error.exception.status_code, 422)
                self.assertIn('암호' if encrypted else '텍스트', error.exception.detail)

    def test_wrong_types_bad_encoding_and_unsupported_files(self):
        for filename, raw in [('fake.pdf', b'not pdf'), ('fake.txt', SAMPLE.read_bytes()),
                              ('empty.md', b' '), ('bad.txt', b'\xff'), ('video.mp4', b'demo')]:
            with self.subTest(filename=filename), self.assertRaises(HTTPException) as error:
                parse(filename, raw)
            self.assertEqual(error.exception.status_code, 422)


class ApiChecks(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_demo_and_actual_upload_agree(self):
        demo = self.client.get('/api/demo')
        self.assertEqual(demo.status_code, 200)
        self.assertEqual(demo.headers['cache-control'], 'no-store')
        data = demo.json()
        conflicts = [row['stage'] for row in select(data, 'deadline') if row['state'] == 'conflict']
        self.assertEqual(conflicts, ['최종 발표자료'])
        self.assertIn('기대 효과 및 검증 계획', [r['title'] for r in data['rows']
                                                if r['state'] == 'missing'])
        response = self.client.post('/api/analyze',
                                    data={'sources': json.dumps(data['docs'], ensure_ascii=False)},
                                    files={'draft': (SAMPLE.name, SAMPLE.read_bytes(), 'application/pdf')})
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertEqual(response.json()['rows'], data['rows'])
        self.assertNotIn('pages', response.json()['draft'])

    def test_multiple_source_files(self):
        response = self.client.post('/api/analyze', files=[
            ('rules', ('rules.md', '기획서 제출 마감 1/4 10:00'.encode(), 'text/markdown')),
            ('rules', ('notice.txt', '기획서 제출 마감 1/5 10:00'.encode(), 'text/plain'))])
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r['state'] for r in select(response.json(), 'deadline')], ['conflict'])

    def test_invalid_requests_return_actionable_errors(self):
        docs = sources('1차 기획서 PDF')
        for data in [{'sources': '[]'}, {'sources': 'bad'}, {'sources': json.dumps(docs * 2)},
                     {'sources': json.dumps(docs), 'target': 'unknown'}]:
            with self.subTest(data=data):
                response = self.client.post('/api/analyze', data=data)
                self.assertEqual(response.status_code, 422)
                self.assertTrue(response.json()['detail'])


if __name__ == '__main__':
    unittest.main()
