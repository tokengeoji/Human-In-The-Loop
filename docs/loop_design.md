# RubricLoop 기획서 검토 설계

데이커 개인 참가자가 제출 전에 **내 기획서의 어느 문장이 평가 질문에 답하는지** 확인하는 도구다. [검토 화면](../frontend/loop.js)은 파일 규격, 자동으로 찾은 단서, 참가자의 결정을 따로 표시한다. 실제 심사 점수나 접수 성공 여부는 알 수 없다.

## 1. 대회 기준과 파일 대조

[HUMAN IN THE LOOP 제출 규칙](https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026?section=info&tab=rules)과 [평가 기준 검토안](https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026?section=info&tab=evaluation)의 2026년 12월 26일 확인 내용을 적용한다. 기준은 코드에 고정돼 있다. 공지가 바뀌면 [규정 기록](competition_rules.md), 화면의 제한값, 서버의 항목과 질문을 함께 갱신해야 한다.

| 구분 | 동작 |
|---|---|
| 1차 제출 규격 | PDF 1부, 전체 20쪽 이내, 20,000,000바이트 이하인지 확인한다. 핵심 기능은 최대 3개이며 참가자가 직접 센다. |
| 검토용 입력 | 한 번에 파일 한 개를 받는다. 파일당 24 MB, 요청 전체 40 MB, PDF 1~80쪽, 문서당 12만 자·3천 줄까지다. UTF-8 TXT·MD는 검토 화면에서 한 쪽으로 취급한다. |
| 필수 구성 | 공백과 영문 대소문자 차이를 무시해 지정된 제목 8개가 나오는지 찾는다. 서버는 처음 나온 쪽을 기록하며 화면에서는 문구가 반복되는 쪽을 모두 열 수 있다. 목차에서만 발견하거나 다른 표현을 놓칠 수 있다. |

브라우저가 파일을 `draft`로 담아 `POST /api/review`에 보낸다. [FastAPI](../backend/app.py)는 PDF의 파일 표식과 암호화 여부를 확인하고 pypdf로 쪽별 텍스트를 추출한다. 손상됐거나 모든 쪽에서 글자를 읽지 못하면 거절한다. 일부만 비어 있으면 쪽 번호를 보존해 경고한다. OCR은 지원하지 않는다. 표의 읽기 순서, 그림과 스캔본은 원본에서 확인해야 한다.

## 2. 근거 찾기와 사람의 정정

[초기 점검](../backend/loop.py)은 같은 쪽에서 연속된 최대 세 행을 묶고 긴 행을 나눈다. [검색 규칙](../backend/rubric.py)은 문자 2~4개 단위 TF-IDF 유사도, 항목별 표현과 단서, 인접한 제목을 이용해 후보를 정렬한다. 인용문은 추출한 원문의 쪽·시작 행·끝 행·문자 위치와 대조한다. 쪽과 행은 1부터, 문자 위치는 0부터 센다.

| 평가 항목 | 참가자가 원문에서 확인할 내용 |
|---|---|
| 문제 정의 및 근거 | 대상, 구체적인 불편, 사례나 관찰 근거 |
| 해결 방안 및 AI 활용 | 입력 자료, 처리 방식, 오류 검증과 수정 |
| 사용자 경험 설계 | 사용자의 동작, 화면 반응, 실패 후 복구 |
| 구현 가능성 | 도구, 작업 범위, 일정 |
| 기대 효과 및 검증 계획 | 측정 지표, 비교 기준, 실험 방법 |

관련 표현을 찾지 못하면 **단서 미발견**, 일부 단서만 있거나 인용이 짧으면 **보완 권장**으로 표시한다. 세 단서가 모두 있고 공백 제외 20자 이상이면 **근거 후보**로 분류한다. 이때 “계획하지 않았다” 같은 부정·미정 표현을 감지하거나 항목과의 관련성이 낮으면 다시 보완을 권한다. 가상 사례도 단어가 맞으면 후보가 되고, 설명이 여러 쪽에 흩어지면 경고가 남을 수 있다.

**근거 다시 찾기**를 열면 기본 질문으로 검색한다. 질문을 바꿔 검색할 때도 매번 현재 파일, 선택한 평가 항목, 질문을 `POST /api/recover`로 보낸다. 질문은 앞뒤 공백을 제외해 1~200자다.

- [재검색](../backend/intent.py)은 공백 제외 15자 미만 후보를 제외하고 중복 문구를 합친다. 후보가 60개를 넘으면 문자 유사도 상위 최대 45개와 나머지 구간에서 고르게 뽑은 문장을 합쳐 60개로 줄인다. 이 과정에서 근거를 놓칠 수 있다.
- [다국어 E5](../backend/semantic.py)가 질문과 문단을 구분해 벡터로 표현한다. 긴 입력은 192토큰에서 잘릴 수 있다. 학습용 [합성 예문 108개](../backend/intent_examples.json)는 평가 항목 다섯 가지와 기타 유형에 18개씩이다. 예문의 평균을 빼고 정규화한 벡터로 로지스틱 회귀를 학습한다. 사용자 문서로 모델을 훈련하지 않는다.
- 문서 내 후보끼리 표준화해 선택한 항목의 분류 점수 65%, 질문과의 코사인 유사도 35%로 순서를 정한다. 가중치는 구현자가 미리 정했으며 품질 확률이 아니다. E5가 없거나 실행할 수 없으면 문자 TF-IDF 기반 검색과 분류를 결합한다. 항목을 보내지 않는 API 호출은 과거 질문 검색과 호환된다. 화면에는 실제 사용한 방법과 겹치지 않는 원문 후보를 최대 5개 표시한다. BGE와 Qwen은 비교 실험에만 쓰였다.
- 기본 점검이 놓친 조건을 [분산된 문서](../frontend/split.pdf) 3쪽에서 찾고, 선택한 원문 앞뒤 한 행도 포함해 근거를 남길 수 있다. 문단을 직접 고르기 전까지는 경고가 사라지지 않는다.
- 참가자는 검색 후보나 특정 쪽의 한 행을 고르고 이유를 적어 **직접 확인**으로 기록한다. 원본 그림·표에서 찾았다면 쪽을 지정하고 확인한 내용을 여섯 글자 이상 적는다. 이 경우 자동 인용 대신 사람의 메모가 남는다. 근거가 부족하면 **수정 예정**에 계획을 남긴다. 결정을 취소하면 자동 상태로 돌아간다. 검색만으로 경고가 해제되지는 않는다.

## 3. 수정 전후 비교

수정본을 새로 점검한 뒤 직전 파일과 현재 파일의 **자동 결과끼리** 대조한다. 상태가 달라지면 단서 증가·감소를 표시한다. 상태가 같아도 인용문이나 쪽이 달라지면 근거 변경, 모두 같으면 판정 유지로 표시한다. 문서 전체의 변경 내역은 제공하지 않는다. 다른 단락을 편집해도 문서 안의 단어 빈도가 달라져 후보 순위가 바뀔 수 있다.

파일의 SHA-256 값이 같거나 새 파일을 읽지 못하면 비교를 진행하지 않고 기존 기록을 유지한다. 이전 판단은 비교 화면에 따로 표시하고 새 파일에 자동 적용하지 않는다. 다른 파일이나 이전 질문에 대한 뒤늦은 응답은 무시한다. [일정 대조](../frontend/schedule.html)는 별도 창의 보조 도구다. 공고 자동 수집, 대회 계정 연동, 문의 전송과 실제 제출은 구현 범위 밖이다.

## 전송과 보관

- **서버**에 파일이 전송되고 검토 응답에 쪽별 원문과 파일 정보, 인용 후보가 포함된다. 개인 기기에서 로컬 서버를 띄우면 그 기기에서 처리하고 원격 접속 시 해당 서버가 원문을 받는다. 외부 추론 API를 호출하거나 업로드를 재학습에 쓰지 않는다.
- **보관**을 위한 사용자 DB나 파일 저장소는 없다. 서버는 응답에 `Cache-Control: no-store`를 설정한다. 큰 업로드는 처리 중 임시 디스크에 기록될 수 있고 배포 환경의 로그 보존 정책은 별도다. 인증과 격리된 PDF 실행 환경을 갖추지 않은 개인용 시제품이므로 개인정보와 기밀 자료는 올리지 않는다.
- **브라우저**는 현재와 직전 파일, 원문, 메모를 탭 메모리에 둔다. 메모는 서버에 전송하지 않는다. 새 검토가 성공하거나 새로고침하면 이전 작업을 복원할 수 없다. 내려받은 원본과 검토 기록은 기기에 남는다. 기록 JSON에는 파일명, 해시, 인용문, 판단 이유와 취소 이력이 포함된다.

## 재현과 출처

[검토 시험](../tests/test_rubric.py)은 입력 오류, 빈 쪽 보존, 원문 인용과 제목만 있는 문서, [가상 초안](../frontend/before.pdf)과 [수정본](../frontend/after.pdf)을 검사한다. [재검색 시험](../tests/test_semantic.py)은 모델 부재와 실행 오류, 후보 수 제한, 잘못된 인용 배제와 벡터 계산을 확인한다. [개발 의존성](../requirements-dev.txt)을 설치한 뒤 모델 다운로드 없이 실행할 수 있다.

```bash
python -m unittest discover -s tests -p 'test_rubric.py'
python -m unittest discover -s tests -p 'test_semantic.py'
```

Chromium 환경에서는 [화면 시험](../tests/loop_flow.py)을 `python tests/loop_flow.py`로 실행한다. 화면 너비별 원문 확인, 판단 취소, 비교, 기록 다운로드와 잘못된 파일에서의 복구를 검사하고 화면 캡처를 갱신한다.

[선택 의존성](../requirements-semantic.txt)과 [설치 스크립트](../experiments/rejected/models.py)는 E5 재검색에만 필요하다. 설치 시 공개 모델을 내려받고 SHA-256을 확인한다. 앱 실행 중에는 자동으로 받지 않는다. 서버 시작 전에 다음 명령을 실행한다.

```bash
python -m pip install -r requirements-semantic.txt
python experiments/rejected/models.py
```

[원 모델](https://huggingface.co/intfloat/multilingual-e5-small)은 MIT로 표시돼 있다. [사용한 ONNX 변환본](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78)의 모델 카드에는 별도 라이선스 표기가 없다.

| 구성 요소 | 라이선스 |
|---|---|
| [FastAPI](https://pypi.org/project/fastapi/0.141.1/) · [Pydantic](https://pypi.org/project/pydantic/2.13.4/) · [ONNX Runtime](https://pypi.org/project/onnxruntime/1.23.2/) | MIT |
| [Starlette](https://pypi.org/project/starlette/1.6.0/) · [Uvicorn](https://pypi.org/project/uvicorn/0.52.1/) · [pypdf](https://pypi.org/project/pypdf/6.21.4/) · [scikit-learn](https://pypi.org/project/scikit-learn/1.8.0/) · [NumPy](https://raw.githubusercontent.com/numpy/numpy/v2.3.5/LICENSE.txt) | BSD-3-Clause, 배포 바이너리의 추가 고지는 별도 확인 |
| [python-multipart](https://pypi.org/project/python-multipart/0.0.32/) · [Tokenizers](https://raw.githubusercontent.com/huggingface/tokenizers/v0.22.1/LICENSE) | Apache-2.0 |
| [Pretendard](../frontend/Pretendard-LICENSE.txt) | SIL OFL 1.1 |

## 별도 비교 모델

모델 가중치는 저장소와 배포 ZIP에 포함하지 않았다. 비교 조건을 재현하려면 해당 파일의 사용 조건을 확인한 뒤 선택 설치한다.

- [BAAI/bge-reranker-base](https://huggingface.co/BAAI/bge-reranker-base)는 MIT 표기다. [Xenova 변환본](https://huggingface.co/Xenova/bge-reranker-base)은 별도의 라이선스 표기를 확인하지 못했다. `python -m backend.setup_ranker`로 고정 해시를 검증해 설치한 다음 `python -m experiments.measure_loop`를 실행한다. 현재 저장된 [Qwen2.5](qwen_baseline.md) 예측이 있으면 함께 채점한다. 제품에 추가된 보수적 경고 규칙은 `python -m experiments.guard_check`로 따로 측정한다.
- [Qwen2.5-1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF)와 [Qwen3-Reranker-0.6B ONNX](https://huggingface.co/onnx-community/Qwen3-Reranker-0.6B-ONNX)는 Apache 2.0 표기다. Qwen3의 선택 설치는 `python -m backend.setup_q3`이고 [16문항 재정렬 시험](../experiments/second_test.py)은 `python -m experiments.second_test`이다. 질문과 문장을 입력해 yes와 no 토큰의 출력값 차이로 순서를 정한다. 채점용 LLM이나 내용을 생성하는 기능으로 배포하지 않았다.
- [검색 방식별 조건과 재현 명령](retrieval_results.md)과 [초기 접두어 실험](prefix_audit.md)을 구분한다. E5의 최초 일정 문장 연결 실험은 기획서 평가 질문 검색과 다른 과제였다.
