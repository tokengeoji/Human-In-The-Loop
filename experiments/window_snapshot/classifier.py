"""Small Korean intent router for competition guidelines. No network or pickle."""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
import re
import unicodedata

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from threadpoolctl import threadpool_limits

TRAIN = Path(__file__).with_name("train.tsv")

# These concept features are weighted by the trained model, not direct rules.
_SIGNALS = {
    "size": r"\d+\s*(?:[kmg]b|메가|기가|킬로바이트)|용량|파일\s*크기",
    "pages": r"\d+\s*(?:페이지|쪽|매|장|p(?:age)?\b)|분량|쪽수|페이지\s*수|슬라이드\s*수",
    "date": r"\d+\s*월\s*\d+\s*일|\d{1,2}\s*[./-]\s*\d{1,2}|\d+\s*:\s*\d+|\d+\s*시",
    "due": r"마감|시한|기한|종료|기간|까지|기일|제출일|접수일|연장",
    "entry": r"등록|제출|접수|업로드|신청|모집|응모",
    "artifact": r"pdf|docx?|hwp|pptx?|zip|png|jpg|mp4|csv|동영상|첨부|링크|주소|url|확장자|양식|파일",
    "must": r"반드시|필수|제출물|산출물|\d+\s*부",
    "narrative": r"제시|서술|기재|적어|기술해|기술합|기술하|포함|요약|작성|설명|명시|목차|정리|밝혀",
    "planning": r"시나리오|사용자|핵심|문제|개선|목표|기능|설계|기대|근거|활용|개발|검증|구현|요약|계획",
    "optional": r"선택\s*(?:제출|사항|첨부|입력|입니다)|불필요|필수.{0,3}아[닌니닙]|하지\s*않아도|다운로드|금지|불가|반환|허용하지|돌려드리",
    "assessment": r"평가표|배점|수상|시상|심사|투표|평가\s*(?:기간|기준|마감|위원)|\d+\s*점|\d+%|결과\s*발표|멘토링|오프라인",
}
_PATTERNS = [(name, re.compile(expr)) for name, expr in _SIGNALS.items()]


def _clean(text: str) -> str:
    return unicodedata.normalize("NFKC", text).lower().strip()


def _chars(text: str) -> str:
    return re.sub(r"\d+", "0", re.sub(r"\s+", "", _clean(text)))


def _features(text: str) -> list[str]:
    text = _clean(text)
    return [name for name, pattern in _PATTERNS if pattern.search(text)]


@lru_cache(maxsize=1)
def _fit() -> Pipeline:
    with TRAIN.open(encoding="utf-8", newline="") as stream:
        samples = list(csv.DictReader(stream, delimiter="\t"))
    model = Pipeline([
        ("features", FeatureUnion([
            ("chars", TfidfVectorizer(analyzer="char", preprocessor=_chars,
                                      ngram_range=(2, 4), sublinear_tf=True)),
            ("signals", TfidfVectorizer(analyzer=_features, use_idf=False)),
        ])),
        ("intent", LogisticRegression(C=10.0, max_iter=400, random_state=0)),
    ])
    # At this scale a single BLAS worker avoids thread setup overhead.
    with threadpool_limits(limits=1, user_api="blas"):
        model.fit([row["text"] for row in samples], [row["label"] for row in samples])
    return model


def predict(texts: list[str]) -> list[tuple[str, float]]:
    """Preserve input order. Score is uncalibrated and never certifies compliance."""
    if not texts:
        return []
    model = _fit()
    scores = model.predict_proba(texts)
    top = scores.argmax(axis=1)
    return [(str(model.classes_[i]), float(row[i])) for row, i in zip(scores, top)]
