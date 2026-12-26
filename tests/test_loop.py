"""Regressions for rubric-aware re-search, without optional model weights."""
from pathlib import Path
import json
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app import app, parse
from backend import intent, rubric

ROOT=Path(__file__).resolve().parents[1]

class RubricSearch(TestCase):
    def test_independent_training_examples(self):
        labels,examples=intent.training()
        self.assertEqual(len(set(examples)),108)
        self.assertTrue(all(labels.count(key)==18 for key in set(labels)))
        holdout=json.loads((ROOT/'experiments/intent_holdout.json').read_text())
        self.assertFalse(set(examples).intersection(p for row in holdout for p in row['pages']))

    def test_api_selects_topic_and_falls_back_without_weights(self):
        content=(ROOT/'frontend/split.pdf').read_bytes()
        pages=parse('demo.pdf',content)['pages']
        with TestClient(app) as c, patch.object(intent.semantic,'local_model',return_value=None):
            r=c.post('/api/recover',files={'draft':('demo.pdf',content)},
                     data={'topic':'impact','question':'검증 계획의 비교 기준과 걸리는 시간'})
        self.assertEqual(r.status_code,200)
        data=r.json()
        self.assertEqual(data['model'],intent.LABELS['sparse_topic'])
        self.assertTrue(1<=len(data['rows'])<=5)
        for row in data['rows']:
            self.assertTrue(rubric.grounded(pages,row))

    def test_unknown_topic(self):
        with TestClient(app) as c:
            r=c.post('/api/recover',files={'draft':('demo.txt',b'hello world')},
                     data={'topic':'points','question':'확정 점수'})
            self.assertEqual(r.status_code,422)

    def test_heading_only_never_returns_invented_material(self):
        self.assertEqual(intent.recover(['제목','1차 기획서'],'실험 기준','impact')['rows'],[])

    def test_repeated_queries_do_not_train_on_uploaded_documents(self):
        labels,examples=intent.training()
        saved=list(examples)
        for query in ['서버가 잘못 응답하면','사람이 수정할 내용']:
            intent.recover(['입력한 문장에 오류가 생기면 검토자가 직접 원문을 바로잡는다.'],query,'ux','sparse_topic')
        self.assertEqual(examples,saved)
