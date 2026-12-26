"""Offline search tests. Neither E5 weights nor network access are required."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from backend import semantic
from backend.rubric import grounded


class SemanticSearchChecks(unittest.TestCase):
    @patch.object(semantic, 'local_model', return_value=None)
    def test_fallback_cites_exact_long_line_offset_and_preserves_blank_pages(self, model):
        pages = ['', '메모\r\n' + '가' * 360 + '대조군에 배정한 세 팀.', '다른 내용']
        data = semantic.search(pages, '대조군')
        self.assertEqual(data, dict(model='문자 TF-IDF', limited=False, rows=[
            dict(page=2, start=2, end=2, offset=360, quote='대조군에 배정한 세 팀.')]))
        self.assertTrue(grounded(pages, data['rows'][0]))
        self.assertEqual(semantic.search(pages, 'zzzz')['rows'], [])

    def test_unverified_files_do_not_load_or_download(self):
        with patch.object(semantic, 'verified', return_value=False), \
                patch('experiments.rejected.models.install') as installer:
            self.assertIsNone(semantic.local_model.__wrapped__())
            installer.assert_not_called()

    @patch.object(semantic, 'local_model', side_effect=RuntimeError('unavailable'))
    def test_runtime_failure_uses_lexical_ranking_and_removes_duplicates(self, model):
        text = '대조군 설명\n대조군은 같은 문제를 종이로 푼다.'
        pages = [text, text]
        result = semantic.search(pages, '대조군')
        self.assertEqual(result['model'], '문자 TF-IDF')
        self.assertEqual(len(result['rows']), 1)
        self.assertTrue(grounded(pages, result['rows'][0]))

    def test_invalid_citation_is_not_returned(self):
        bad = dict(page=1, start=1, end=1, offset=0, quote='대조군을 모집했다.')
        with patch.object(semantic, 'passages', return_value=[bad]), \
                patch.object(semantic, 'local_model', return_value=None):
            self.assertEqual(semantic.search(['다른 문장'], '대조군')['rows'], [])

    def test_shortlist_and_result_caps_are_deterministic(self):
        pages = [f'{n}번 회의 기록' for n in range(80)] + ['마지막 쪽의 대조군']
        with patch.object(semantic, '_neural', return_value=None) as rank:
            one = semantic.search(pages, '대조군')
            two = semantic.search(pages, '대조군')
            self.assertEqual(one, two)
            self.assertTrue(one['limited'])
            self.assertEqual(one['rows'][0]['page'], len(pages))
            self.assertEqual(len(rank.call_args.args[1]), 60)
            self.assertEqual(rank.call_args_list[0], rank.call_args_list[1])
            short = semantic.search(pages[:60], '회의 기록')
            self.assertFalse(short['limited'])
            self.assertEqual(len(short['rows']), 5)
            self.assertTrue(all(grounded(pages, r) for r in short['rows']))

    def test_neural_ranking_uses_asymmetric_prefixes_and_ignores_padding(self):
        question = '어떤 집단과 비교해 검증하나요?'
        pages = ['집단이라는 단어', '첫 번째 모둠은 수기로 작성한다.']
        ids = {'query: ' + question: 0, 'passage: ' + pages[0]: 1, 'passage: ' + pages[1]: 2}

        def encode_batch(texts):
            return [SimpleNamespace(ids=[ids[t], 3], attention_mask=[1, 0]) for t in texts]

        def run(outputs, feed):
            table = np.array([[1., 0.], [.1, .9], [1., 0.], [0., 10000.]], dtype=np.float32)
            hidden = table[feed['input_ids']]
            # Give the best match a misleading padded token to test mean pooling.
            hidden[feed['input_ids'][:, 0] != 2, 1, :] = 0
            return [hidden]

        model = (SimpleNamespace(run=run), SimpleNamespace(encode_batch=encode_batch))
        with patch.object(semantic, 'local_model', return_value=model):
            data = semantic.search(pages, question)
        self.assertEqual(data['model'], 'multilingual-e5-small')
        self.assertEqual(data['rows'][0]['page'], 2)
        self.assertTrue(all(grounded(pages, row) for row in data['rows']))

    def test_blank_input(self):
        with self.assertRaises(ValueError):
            semantic.search(['본문'], '  \n  ')
        self.assertEqual(semantic.search(['', ' '], '질문')['rows'], [])
