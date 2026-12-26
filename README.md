# ContestCheck · 제출 리허설

**시간을 앞당기면 될까, 운영진에게 물어야 할까?** 한 대회의 규칙과 일정을 붙여 넣고 내 제출 시각을 시험한다. AI가 표현이 다른 제출물을 다시 찾으면 참가자가 두 원문을 직접 확인한다. 접수창과 무관한 KST 분 단위 모의 검토다.

[1차 기획서](submission/proposal.pdf) · [대회 규정과 표기 차이](docs/competition_rules.md) · [제출 전 확인표](submission/submission_checklist.md) · [모바일 화면](screenshots/390-rehearsal.png)

## 로컬에서 실행

Python 3.12를 권장한다. 프로젝트 최상위 디렉터리에서 실행한다. 설치에는 패키지 저장소 접속이 필요하다. 실행할 때 별도 계정·API 키·GPU·Node.js는 필요 없다.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 3000
```

Windows PowerShell에서는 두 번째 줄을 `.\.venv\Scripts\Activate.ps1`로 바꾼다. 브라우저에서 [http://127.0.0.1:3000](http://127.0.0.1:3000)을 연다. 첫 요청 때 합성 문장으로 의도·제목 문맥·용도 분류기를 준비한다. 제품 실행에 외부 모델 다운로드는 없다. 종료는 Ctrl+C로 한다.

## 60초 시연 순서

1. **0~15초 · HUMAN IN THE LOOP**　‘최종 발표자료’에서 1월 23일 마감과 1월 25일 시작 사이 48시간 공백을 본다. ‘문의 초안 검토’에서 두 조건이 같은 대상에게 적용되는지 확인하는 문구를 읽는다. 복사만 가능하다. 1차 기획서 마감은 2027년 1월 4일 10시다.
2. **15~30초 · AGENT:24**　원문을 확인하고 ‘같은 제출물’을 선택한다. 08:05는 이른 마감을 5분 지난다. ‘08.02 07:50으로 이동’하면 명시된 조건 안이라는 결과로 바뀐다. 표기 불일치는 남는다.
3. **30~50초 · 가상 AI 연결**　예시 초기화를 확인하고 ‘두 원문 확인’에서 기획서와 10시 마감 설명을 연결한다. AI가 고른 용도가 같아도 두 문장이 같은 제출물인지는 사람이 정한다. ‘같은 제출물’이면 10:30 계획은 30분 늦고, ‘다른 제출물’이면 비교가 해제된다.
4. **50~60초 · 기록**　‘판단 기록’ 뒤 검토표를 내려받는다. 제출물과 공고를 바꿔 다시 분석하면 어떤 근거가 바뀌었는지 ‘변경 기록’에서 확인한다.

![접수 시각과 두 원문의 관계](screenshots/1440-rehearsal.png)

추가 시연은 ‘아이디어 챌린지’의 09:59와 10:00 차이를 확인한다. 첫 번째 대회에서 제출 단계를 ‘1차 기획서’로 바꾸면 09:50에 마감까지 남은 10분과 가상 초안의 수정 후보를 한 화면에서 본다. 해당 경고를 열고 ‘가상 수정본 PDF로 다시 검사’를 실행한다. 수정본 2쪽에서 본문 표현을 찾는다. 시간과 파일 판단은 독립적이다.

## 내 파일로 검사

- **새 검토**에서 검사할 제출 단계를 고르고 같은 대회의 공고·공지·답변을 서로 다른 이름으로 추가한다. 파일과 붙여 넣기를 합쳐 1~8개까지 가능하다. 표에서 복사할 때는 단계 제목과 날짜를 함께 넣는다. 연도가 생략됐으면 마감 기준 연도를 확인한다. 새 검토의 초깃값은 기기 연도다. 이 대회에서는 2027년이어야 한다. 제출 파일은 한 번에 1개이며 생략할 수 있다.
- 텍스트가 있는 PDF 1~80쪽, UTF-8 TXT·MD를 받는다. 파일당 24 MB, 요청 전체 40 MB, 문서당 12만 자·3천 줄까지다. **대회의 1차 제출 규격은 PDF 1부, 20쪽 이내, 20 MB 이하**다.
- **자료 편집**에서 단계가 불분명한 출처는 ‘이 출처의 단계’를 직접 지정한다. 지정값은 그 출처의 모든 추출 항목에 적용된다. 여러 단계가 섞였다면 해당 부분만 나눠 넣거나 자동 분류로 둔다. 자세한 [교정 실습](docs/technical_design.md#단계-교정-실습)을 참고한다.
- **보류 문장**과 원문 전체도 확인한다. 경고가 없어도 요건이 빠졌을 수 있다. 필수 구성의 다른 표현을 직접 찾았다면 ‘검토 기록’에서 메모와 위치를 적고 ‘본문에서 직접 확인함’을 선택한다. 원문이나 파일을 바꾸면 ‘변경 기록’에서 다시 살필 항목을 확인한다.

파일은 실행 중인 FastAPI 서버에서 처리한다. 개인 컴퓨터의 위 로컬 주소에서 사용할 때 자료가 해당 기기에 머문다. 원격 서버에 접속하면 그 서버로 업로드된다. 개인 정보와 비공개 자료는 넣지 않는다. 새 검토를 시작하거나 새로고침하면 이전 작업이 초기화된다. 다운로드한 검토표와 클립보드에는 인용문 및 기록이 남을 수 있다.

## 어디까지 확인했나

실제 분류·추출·파일 검사·원문 대조·수동 단계 지정·기록 및 재검사가 동작한다. 가상 자료는 연습용 초안·수정본, AI 연결 연습 및 명시된 합성 시험이다. 나머지 세 예시는 2026년 12월 26일 조회한 공개 공고 일부다. OCR, 본문 품질이나 자격·저작권의 자동 판정, 실시간 공고 수집, 자동 문의·접수·제출은 지원하지 않는다.

|검증 구분|관찰 결과|해석|
|---|---|---|
|[제출 시간 비교](docs/window_evaluation.md) · 합성 40쌍|첫 시험 38/40, 뒤에 오류를 고친 회귀 40/40|첫 시험의 충돌 경고 F1 95.2%. 분류기를 꺼도 동일했다.|
|[공개 자료 회귀](docs/window_evaluation.md) · 기존 33쌍|대회별 기준 연도 지정 시 유형 30/33, 충돌 후보 4/4, 오경보 0/29|표현이 다른 세 쌍을 놓쳤다. 공고 전체를 완전히 읽었다는 결과가 아니다.|
|[원문 선택 보조](docs/ai_candidates.md) · 합성 54문장|용도 일치 47/54. 같은 문장에 표준 공고를 붙인 후속 시험에서 42건 중 기본 연결 24건 외에 13개 추가 후보를 찾았다.|추가 후보 오류도 전체에서 3건이다. 사용자 확인이 필요하다.|
|[이전 버전 신규 8개 대회](docs/holdout.md) · 자동|21개 입력, 요건 79개 중 45개 일치, F1 62.9%|표기 충돌 1건을 놓쳤다. 단계 오배정이 주된 원인이다.|
|[같은 8개 대회에서 단계만 교정](experiments/intervention.json) · 모의|정답을 참조해 13개 출처를 지정하면 62개 일치, F1 86.7%|이상적으로 교정한 시뮬레이션이다. 실제 사람의 사용 효과로 해석할 수 없다.|
|[개발 회귀 시험](docs/evaluation_report.md) · 자동|기존 7개 대회의 발췌 20건과 합성 20건, F1 99.4%|오류를 보고 수정한 표본이다. 새로운 대회에 대한 예상 성능으로 쓰지 않는다.|

수동 확인과 범용 LLM 단독 비교, 실제 참가자의 시간 절감 효과는 미측정이다. 서비스 실행 중 외부 AI 호출 비용은 0원이다. 기기·호스팅·개발 비용은 별도다.

## 재현과 편집

앞서 만든 가상환경에서 아래 명령을 실행한다. 단위 시험은 서버를 따로 시작할 필요가 없다. 브라우저 시험은 로컬 임시 포트를 사용한다.

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python experiments/title_eval.py
python experiments/linked_task.py
python experiments/window_replay.py
python experiments/window_diagnostic.py
python experiments/window_benchmark.py
python experiments/window_current.py
python experiments/holdout.py
python experiments/intervention.py
python experiments/run.py
```

- `holdout.py`는 보존된 최초 측정과 새 집계를 비교한다. `intervention.py`는 모의 교정 결과를, `run.py`는 현재 회귀 결과와 보고서를 갱신한다. 최초 회귀 측정은 `experiments/baseline.json`에 남는다.
- 자동 화면 시험과 문서 생성에는 Chromium이 필요하다. 시스템의 `chromium`을 쓰거나 `python -m playwright install chromium`으로 준비한다. 한국어 PDF 예시를 다시 만들려면 Noto Sans CJK KR 글꼴을 준비하고 `python experiments/sample.py`를 실행한다. 예시 파일 2개는 이미 포함되어 있다.
- `python tests/browser_flow.py`와 `python tests/bridge_flow.py`는 1440·768·390·320px에서 검사하고 [화면 기록](screenshots/)을 갱신한다. [편집용 기획서](submission/proposal_source/index.html)를 수정한 후 `python submission/proposal_source/build.py`로 PDF를 다시 만든다. 제출 전 렌더링과 용량을 재확인한다.

기간 비교와 후보 분류의 실험을 구분한다. [최초 측정 재현](docs/window_evaluation.md) · [후보 분류와 탈락한 E5 실험](docs/ai_candidates.md). E5는 제품에서 제외했다. 해당 실험만 선택적으로 `requirements-semantic.txt`와 공개 모델이 필요하다.

## 설계와 제작 기록

[경쟁 분석](docs/competitor_analysis.md) · [대안 선택](docs/idea_evaluation.md) · [기술 설계와 라이선스](docs/technical_design.md) · [분류 모델](docs/model_card.md) · [개선 기록](docs/improvement_history.md) · [제출 설명](submission/submission_description.md)

제작 과정에서 Codex를 조사, 구현, 테스트와 내부 모의 평가에 사용했다. 참가자가 결과와 규칙을 검토하고 설명해야 한다. 이 저장소는 개발 및 검증 기록이다. 대회 참가 신청·최종 제출 또는 데이콘 플랫폼에서의 코드 공유 완료를 의미하지 않는다. 예시와 평가 자료의 출처는 각 실험 문서에 표시했다.
