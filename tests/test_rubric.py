"""Offline regression checks for the proposal reader and its source citations."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pypdf import PdfReader, PdfWriter

from backend.app import app
from backend import rubric


FRONTEND = Path(__file__).resolve().parents[1] / 'frontend'


def pdf_bytes(writer):
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


class PassageChecks(unittest.TestCase):
    def test_invalid_citations_are_rejected(self):
        pages = ['첫 장', '제목\n발표자가 대본을 고른다.\n입력을 확인한다.']
        exact = dict(page=2, start=2, end=3, offset=0,
                     quote='발표자가 대본을 고른다.\n입력을 확인한다.')
        self.assertTrue(rubric.grounded(pages, exact))
        for change in [
            dict(page=0), dict(page=1), dict(page=3), dict(start=0),
            dict(start=3, end=2), dict(end=4), dict(offset=-1), dict(offset=1),
            dict(quote=''), dict(quote='발표자가 대본을 읽는다.'),
            dict(quote='발표자가 대본을 고른다. 입력을 확인한다.'),
        ]:
            with self.subTest(change=change):
                self.assertFalse(rubric.grounded(pages, exact | change))

    def test_long_line_has_reversible_character_offsets(self):
        original = '한글과 ASCII를 섞은 긴 줄. ' * 50 + '마지막 문장.'
        parts = list(rubric.passages([original]))
        self.assertGreater(len(parts), 1)
        offset = 0
        for part in parts:
            self.assertTrue(rubric.grounded([original], part))
            self.assertEqual(part['offset'], offset)
            offset += len(part['quote'])
        self.assertEqual(''.join(part['quote'] for part in parts), original)

    def test_evidence_does_not_cross_a_new_heading_or_blank_line(self):
        text = '구현 계획\nReact로 녹음을 구현한다.\n기대 효과 및 검증 계획\n시간을 줄인다.\n\n별도 메모'
        spans = list(rubric.passages([text]))
        self.assertTrue(spans)
        for span in spans:
            if span['start'] <= 2:
                self.assertLessEqual(span['end'], 2)
            if span['start'] <= 4:
                self.assertLessEqual(span['end'], 4)


class ReviewEndpointChecks(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(rubric, 'ranker', return_value=None))
        self.client = self.enterContext(TestClient(app))

    def upload(self, name, raw):
        return self.client.post('/api/review', files={'draft': (name, raw)})

    def reviewed(self, name, raw):
        response = self.upload(name, raw)
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertTrue(response.headers['content-type'].startswith('application/json'))
        self.assertIn('no-store', response.headers['cache-control'])
        data = response.json()
        doc = data['doc']
        self.assertEqual(doc['size'], len(raw))
        self.assertEqual(doc['hash'], sha256(raw).hexdigest())
        self.assertCountEqual([r['key'] for r in data['rows']], rubric.RUBRIC)
        for row in data['rows']:
            self.assertEqual(row['status'] == 'missing', row['evidence'] is None)
            for ref in row['candidates'] + ([row['evidence']] if row['evidence'] else []):
                self.assertTrue(rubric.grounded(doc['pages'], ref))
        return data

    def test_rejects_missing_wrong_or_duplicate_file_fields(self):
        draft = ('draft', ('demo.txt', '가상 기획서'.encode()))
        other = ('extra', ('other.md', b'Other'))
        for files in [[('draft', (None, 'text'))], [other], [draft, draft], [draft, other]]:
            with self.subTest(fields=[f[0] for f in files]):
                response = self.client.post('/api/review', files=files)
                self.assertEqual(response.status_code, 422)

    def test_rejects_unreadable_and_mislabeled_uploads(self):
        for name, raw in [('empty.pdf', b''), ('fake.pdf', b'Plain text'),
                          ('bad.pdf', b'%PDF-1.4\n%%EOF'), ('draft.pdf.txt', b'%PDF-1.7'),
                          ('bad.txt', b'\xff\xfe\x80'), ('blank.md', b' \t\n'),
                          ('binary.txt', b'data\x00more'), ('draft.docx', b'doc')]:
            with self.subTest(name=name):
                self.assertEqual(self.upload(name, raw).status_code, 422)

    def test_valid_pdf_over_byte_limit_is_rejected(self):
        raw = (FRONTEND / 'before.pdf').read_bytes()
        # Exercise both sides of the limit without an oversized upload fixture.
        with patch('backend.app.LIMIT', len(raw)):
            self.assertEqual(self.upload('demo.pdf', raw).status_code, 200)
            self.assertEqual(self.upload('demo.pdf', raw + b'\n').status_code, 422)

    def test_all_blank_encrypted_and_overlong_pdfs_are_rejected(self):
        empty = PdfWriter()
        empty.add_blank_page(width=240, height=300)
        self.assertEqual(self.upload('blank.pdf', pdf_bytes(empty)).status_code, 422)
        for n_blank, encrypted in [(0, True), (80, False)]:
            with self.subTest(encrypted=encrypted, extra_pages=n_blank):
                writer = PdfWriter()
                writer.add_page(PdfReader(FRONTEND / 'before.pdf').pages[0])
                for _ in range(n_blank):
                    writer.add_blank_page(width=240, height=300)
                if encrypted:
                    writer.encrypt('sample-password')
                self.assertEqual(self.upload('demo.pdf', pdf_bytes(writer)).status_code, 422)

    def test_blank_pages_preserve_original_page_numbers(self):
        readable = PdfReader(FRONTEND / 'before.pdf').pages[0]
        writer = PdfWriter()
        writer.add_blank_page(width=240, height=300)
        writer.add_page(readable)
        writer.add_blank_page(width=240, height=300)
        data = self.reviewed('mixed.pdf', pdf_bytes(writer))
        self.assertEqual(data['blanks'], [1, 3])
        self.assertEqual(data['doc']['pages'], ['', readable.extract_text(), ''])
        self.assertEqual(data['headings'][0]['page'], 2)
        for row in data['rows']:
            for ref in row['candidates']:
                self.assertEqual(ref['page'], 2)

    def test_html_is_preserved_as_json_data(self):
        text = '제안 요약\r\n  <img src=x onerror="alert(1)">\n</script><script>alert(2)</script>\n'
        for name in ['draft.md', 'draft.txt']:
            with self.subTest(name=name):
                data = self.reviewed(name, text.encode('utf-8-sig'))
                self.assertEqual(data['doc']['pages'], [text])
                self.assertEqual(data['blanks'], [])

    def test_headings_alone_are_not_substantive_evidence(self):
        data = self.reviewed('headings.md', '\n'.join(rubric.TITLES).encode())
        self.assertEqual(len(data['headings']), 8)
        self.assertTrue(all(h['page'] == 1 for h in data['headings']))
        self.assertFalse(any(r['status'] == 'strong' for r in data['rows']))

    def test_demo_changes_only_the_final_body_and_improves_its_evidence(self):
        results = []
        for name in ['before.pdf', 'after.pdf']:
            raw = (FRONTEND / name).read_bytes()
            result = self.reviewed(name, raw)
            pages = [p.extract_text() for p in PdfReader(BytesIO(raw)).pages]
            self.assertEqual(result['doc']['pages'], pages)
            self.assertEqual([h['page'] for h in result['headings']], [1, 1, 2, 2, 3, 3, 4, 4])
            results.append(result)
        before, after = [item['doc']['pages'] for item in results]
        self.assertEqual(before[:3], after[:3])
        self.assertEqual(before[3].split(rubric.TITLES[-1])[0], after[3].split(rubric.TITLES[-1])[0])
        impacts = [next(row for row in item['rows'] if row['key'] == 'impact') for item in results]
        self.assertEqual([row['status'] for row in impacts], ['weak', 'strong'])
        self.assertEqual([row['evidence']['page'] for row in impacts], [4, 4])

class ConservativeReview(unittest.TestCase):
    def test_unrelated_and_negative(self):
        from backend.loop import review
        for t in ['사과 물통 시간 10명 기존 음료 500원 도로를 찾읍시다.',
                  '기존 방식과 비교할 지표가 없고 실험 방법이나 시간은 정하지 않았다.']:
            self.assertNotEqual(review(dict(pages=[t]))['rows'][-1]['status'],'strong')

    def test_recovery_is_bound_to_file(self):
        raw='실패 시 사용자에게 다시 입력하라고 안내한다.'.encode()
        with TestClient(app) as c, patch('backend.semantic.local_model',return_value=None):
            files={'draft':('제안서.md',raw)}
            res=c.post('/api/recover',files=files,data={'question':'실패'})
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.json()['hash'],sha256(raw).hexdigest())
            self.assertEqual(res.json()['rows'][0]['quote'],raw.decode())
            for q in [' ','가'*201]:
                self.assertEqual(c.post('/api/recover',files=files,data={'question':q}).status_code,422)
