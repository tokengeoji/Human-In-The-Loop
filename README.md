# RubricLoop

**“검증 계획은 4쪽에 썼는데, 비교 방법은 어디 있지?”** 데이커 개인 참가자가 평가 질문에 답하는 문장을 기획서에서 찾아 읽고, 잘못된 경고와 실제 누락을 구분하는 도구다. 월간 해커톤 HUMAN IN THE LOOP 1차 기준을 적용한다.

[기획서 PDF](submission/proposal.pdf) · [편집 원본](submission/proposal_source/index.html) · [대회 규정](docs/competition_rules.md) · [시연과 구현](docs/loop_design.md) · [경고 성능](docs/loop_evaluation.md) · [검색 성능](docs/retrieval_results.md) · [제출 점검표](submission/submission_checklist.md)

![기획서 4쪽의 검증 계획과 미확인 단서](screenshots/1440-loop-review.png)

## 1분 시연

1. **이미 쓴 근거를 되찾기**　기본 화면의 'AI로 다시 찾는 예시'를 연다. 별도 [분산 예시](frontend/split.pdf)의 4쪽에는 기대 효과만 있어 경고가 뜬다. ‘근거 다시 찾기’로 3쪽의 연습 시간 측정 문장을 찾는다. ‘앞뒤 한 행’도 포함해 두 조건을 확인하고 이유를 적는다. 원문은 바뀌지 않고 이 파일에서만 확인 상태가 바뀐다. 검색에서 못 찾으면 ‘쪽별로 찾기’에서 3쪽을 고른다.
2. **실제 누락을 고쳐 보기**　'예시 처음부터'로 돌아간다. [가상 초안](frontend/before.pdf)에 '수정 예정' 메모를 남기고 '예시 수정본 적용'을 누른다. [수정본](frontend/after.pdf) 4쪽에 비교 기준과 실험 방법이 추가된 것을 확인한다. 이전 버전의 판단을 자동으로 이어받지 않는다.
3. **내 파일 검토**　본인에게 이용 권한이 있는 파일 한 개를 선택한다. 쪽별 원문, 단서, 제목 8개와 분량을 대조한다. 표와 그림은 직접 확인해 쪽과 설명을 남긴다. 검토 기록을 JSON으로 저장할 수 있다. [모바일 예시](screenshots/390-loop-linked.png) · [변경 비교](screenshots/1440-loop-diff.png)

[이 기획서 자체 점검](docs/own_review.md) · [독립 검토용 프롬프트](docs/independent_review_prompt.md)

## 실행

Python 3.12, CPU 환경에서 프로젝트 루트를 기준으로 실행한다. 명령은 Linux 기준이며 Windows PowerShell에서는 가상환경을 `.\.venv\Scripts\Activate.ps1`로 활성화한다.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-semantic.txt
python -m experiments.rejected.models
python -m uvicorn backend.app:app --host 127.0.0.1 --port 3000 --no-access-log
```

[브라우저에서 열기](http://127.0.0.1:3000) · 종료는 Ctrl+C. 모델 설치 명령은 공개 E5 ONNX 파일과 토크나이저를 내려받아 SHA-256을 확인한다. 과거 일정 표현 검색 실험의 설치 스크립트를 재사용했다. 앱 실행 중 모델을 받거나 외부 추론 API를 호출하지 않는다. 첫 재검색 때 모델 적재와 합성 예문 학습 때문에 더 오래 걸린다.

경량 실행은 `python -m pip install -r requirements.txt` 후 위의 마지막 명령을 사용한다. E5가 없으면 문자 TF-IDF와 항목 분류기로 동작하고 실제 방법을 표시한다. PDF 1~80쪽, UTF-8 TXT·MD 초안, 파일당 24 MB·12만 자·3천 줄까지 읽는다. **대회 제출 조건은 PDF 1부, 20쪽·20 MB 이내, 핵심 기능 최대 3개**다. 제목 일치 여부와 평가지표 관련 표현을 보조 단서로만 사용한다.

## 어디까지 검증했나

- [첫 비교](experiments/loop_results.json)와 [추가 보호 조치 후 재검사](experiments/guard_results.json)는 합성 초안 12편이다. 현재 경고가 필요한 40건 모두에 경고했고 충분한 20건 중 9건에도 경고했다. 사람의 확인이 필요하다. 근거 쪽 일치는 29/40이었다.
- [평가 질문 재검색](experiments/intent_results.json)은 정답 한 개가 있는 네 문단 중 하나를 찾는 별도 합성 과제다. 새 20문항에서 E5와 항목 분류를 결합한 방식은 1위 15건, 2위 이내 18건이었다. E5 단독과 합계가 같았다. 앞선 두 묶음의 [사후 진단](docs/retrieval_results.md)에서는 문자 검색과 항목 분류의 조합이 2위 이내에서 더 좋았다. 실제 제출물 개선 효과는 아직 모른다.
- 실제 PDF 읽기, 검색, 사람의 수정과 재검토를 구현했다. 예시 3종은 가상 서비스다. `intent_examples.json`, `rubric_gold.json`, `recovery_gold.json`, `search_holdout.json`, `intent_holdout.json`은 모두 AI 에이전트가 만든 가상 자료다. 등장하는 사례와 수치는 조사 결과가 아니다.
- 원격 실행 시 파일과 질문은 실행 서버로 전송된다. 비공개·개인 자료는 넣지 않는다. 앱은 원문을 DB에 저장하지 않는다. 작업은 새로고침 시 사라지지만 내려받은 JSON에는 파일명·인용문·메모가 남는다. 스캔 이미지 자동 판독, 대회 URL 수집, 자격·저작권 판단, 점수 예측, 자동 제출은 지원하지 않는다.

## 재현과 개발 기록

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests
python tests/loop_flow.py
python tests/own_proposal.py
python tests/browser_flow.py
python tests/bridge_flow.py
python submission/proposal_source/build.py
```

화면과 출력 시험에는 PATH의 Chromium이 필요하다. [예시 생성](experiments/make_pair.py)은 `python experiments/make_pair.py`로 재현한다. [경고 비교](docs/loop_evaluation.md), [재검색 실험](docs/retrieval_results.md), [Qwen 비교](docs/qwen_baseline.md), [도구와 라이선스](docs/loop_design.md)에 조건을 정리했다. 별도 모델을 쓰는 실험은 일반 앱 실행에 필요하지 않다.

[전환 근거](docs/pivot.md) · [공개 사례 25건](docs/competitor_analysis.md) · [대안 비교](docs/idea_evaluation.md) · [개선 이력](docs/improvement_history.md). 일정 검토는 [기존 ContestCheck](https://github.com/tokengeoji/Human-In-The-Loop/tree/705b8e8eb28ece411ce1af6e2b41cff6ff38684b)의 보조 화면으로 남겨 두었다. 앱의 '일정 대조'에서 사용할 수 있다. 이 저장소는 참가자의 독립 개발 결과물이며 공식 심사·참가·제출 상태를 나타내지 않는다.
