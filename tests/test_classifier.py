"""Small regression checks. These are not an evaluation dataset."""
import csv
from collections import Counter
import unittest

from backend.classifier import TRAIN, predict


class IntentChecks(unittest.TestCase):
    def test_training_table(self):
        with TRAIN.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        self.assertGreaterEqual(len(rows), 100)
        self.assertEqual(len(set(row["text"] for row in rows)), len(rows))
        self.assertEqual(set(Counter(r["label"] for r in rows)),
                         {"limit", "deadline", "format", "content", "other"})

    def test_routing(self):
        examples = [
            ("10월 7일까지 신청서를 제출하세요.", "deadline"),
            ("보고서 8쪽 이내", "limit"),
            ("필수 제출물: 문서 PDF", "format"),
            ("팀이 해결하려는 과제와 제안 근거를 서술해 주세요.", "content"),
            ("평가 기간 2/12 ~ 2/14", "other"),
            ("발표 영상 URL 첨부는 선택입니다.", "other"),
            ("평가 기준 | 주제 적합성 30점", "other"),
            ("발표 자료 제출 마감 7/18 13:00", "deadline"),
            ("제출물은 PDF 1개, 13.5MB 이하로 제한", "limit"),
            ("발표 자료 14쪽 PDF 파일 6월 1일까지 제출", "limit"),
            ("제출 | 포맷 jpg는 불가합니다.", "other"),
        ]
        texts, expected = zip(*examples)
        outputs = predict(list(texts))
        self.assertEqual(list(expected), [label for label, _ in outputs])
        self.assertTrue(all(0 <= score <= 1 for _, score in outputs))
        self.assertEqual(outputs, predict(list(texts)))

    def test_no_input(self):
        self.assertEqual(predict([]), [])
        self.assertEqual(predict([""])[0][0], "other")
