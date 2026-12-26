# ContestCheck

한 대회의 공고와 제출 파일을 나란히 놓고 **운영진에게 물을 것과 지금 고칠 것을 구분**하는 한국어 검토 도구다. 참가자가 원문을 읽고 판단을 기록한 뒤, 파일이나 출처를 교체하면 어떤 결과가 바뀌었는지 볼 수 있다.

[1차 기획서](submission/proposal.pdf) · [대회 규정과 표기 차이](docs/competition_rules.md) · [제출 전 확인표](submission/submission_checklist.md) · [모바일 화면](screenshots/390-desk.png)

## 로컬에서 실행

Python 3.12를 권장한다. 프로젝트 최상위 디렉터리에서 실행한다. 설치에는 패키지 저장소 접속이 필요하다. 실행할 때 별도 계정·API 키·GPU·Node.js는 필요 없다.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 3000
```

Windows PowerShell에서는 두 번째 줄을 `.\.venv\Scripts\Activate.ps1`로 바꾼다. 브라우저에서 [http://127.0.0.1:3000](http://127.0.0.1:3000)을 연다. 첫 요청 때 합성 문장 244개로 작은 분류기를 학습한다. 종료는 Ctrl+C로 한다.

## 60초 시연 순서

1. **0~15초** · 첫 화면에서 ‘최종 발표자료 마감’을 연다. [DAKER 공개 안내](https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026)에서 2026년 12월 26일 발췌한 규칙은 1월 23일, 상세 일정은 1월 27일이다. ‘문의 문구 검토’에서 내용과 개인정보를 확인한 후 복사할 수 있다. 외부에 게시하지 않는다.
2. **15~30초** · ‘현재 단계 우선 검토 1건’을 누른다. 가상 1차 PDF에서 ‘기대 효과 및 검증 계획’의 본문 단서를 찾지 못했다. ‘검토 기록’에 메모만 남겨도 경고는 유지된다.
3. **30~45초** · ‘가상 수정본 PDF로 다시 검사’를 누른다. 다른 실제 PDF 파일을 읽어 2쪽에서 표현을 찾는다. 이제 본문이 충분한지 직접 확인한다. 발표자료의 규정 충돌은 그대로 남는다.
4. **45~60초** · ‘변경 기록’에서 수정 전후 차이를 확인한다. ‘작업실로’를 누르고 ‘검토표 저장’으로 이 창의 기록을 텍스트 파일로 받는다.

![예시 공고와 가상 기획서의 원문 비교](screenshots/1440-desk.png)

## 내 파일로 검사

- **새 검토**에서 검사할 제출 단계를 고르고 같은 대회의 공고·공지·답변을 서로 다른 이름으로 추가한다. 파일과 붙여 넣기를 합쳐 1~8개까지 가능하다. 표에서 복사할 때는 단계 제목과 날짜를 함께 넣는다. 제출 파일은 한 번에 1개이며 생략할 수 있다.
- 텍스트가 있는 PDF 1~80쪽, UTF-8 TXT·MD를 받는다. 파일당 24 MB, 요청 전체 40 MB, 문서당 12만 자·3천 줄까지다. **대회의 1차 제출 규격은 PDF 1부, 20쪽 이내, 20 MB 이하**다.
- **자료 편집**에서 단계가 불분명한 출처는 ‘이 출처의 단계’를 직접 지정한다. 지정값은 그 출처의 모든 추출 항목에 적용된다. 여러 단계가 섞였다면 해당 부분만 나눠 넣거나 자동 분류로 둔다. 자세한 [교정 실습](docs/technical_design.md#단계-교정-실습)을 참고한다.
- **보류 문장**과 원문 전체도 확인한다. 경고가 없어도 요건이 빠졌을 수 있다. 필수 구성의 다른 표현을 직접 찾았다면 ‘검토 기록’에서 메모와 위치를 적고 ‘본문에서 직접 확인함’을 선택한다. 원문이나 파일을 바꾸면 ‘변경 기록’에서 다시 살필 항목을 확인한다.

파일은 실행 중인 FastAPI 서버에서 처리한다. 개인 컴퓨터의 위 로컬 주소에서 사용할 때 자료가 해당 기기에 머문다. 원격 서버에 접속하면 그 서버로 업로드된다. 개인 정보와 비공개 자료는 넣지 않는다. 새 검토를 시작하거나 새로고침하면 이전 작업이 초기화된다. 다운로드한 검토표와 클립보드에는 인용문 및 기록이 남을 수 있다.

## 어디까지 확인했나

실제 분류·추출·파일 검사·원문 대조·수동 단계 지정·기록 및 재검사가 동작한다. 가상 자료는 연습용 초안·수정본과 명시된 실험 예시다. OCR, 본문 품질이나 자격·저작권의 자동 판정, 실시간 공고 수집, 자동 문의·접수·제출은 지원하지 않는다.

|검증 구분|관찰 결과|해석|
|---|---|---|
|[신규 8개 대회](docs/holdout.md) · 자동|21개 입력, 요건 79개 중 45개 일치, F1 62.9%|표기 충돌 1건을 놓쳤다. 단계 오배정이 주된 원인이다.|
|[같은 8개 대회에서 단계만 교정](experiments/intervention.json) · 모의|정답을 참조해 13개 출처를 지정하면 62개 일치, F1 86.7%|이상적으로 교정한 시뮬레이션이다. 실제 사람의 사용 효과로 해석할 수 없다.|
|[개발 회귀 시험](docs/evaluation_report.md) · 자동|기존 7개 대회의 발췌 20건과 합성 20건, F1 99.4%|오류를 보고 수정한 표본이다. 새로운 대회에 대한 예상 성능으로 쓰지 않는다.|

수동 확인과 범용 LLM 단독 비교, 실제 참가자의 시간 절감 효과는 미측정이다. 서비스 실행 중 외부 AI 호출 비용은 0원이다. 기기·호스팅·개발 비용은 별도다.

## 재현과 편집

앞서 만든 가상환경에서 아래 명령을 실행한다. 단위 시험은 서버를 따로 시작할 필요가 없다. 브라우저 시험은 로컬 임시 포트를 사용한다.

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python experiments/holdout.py
python experiments/intervention.py
python experiments/run.py
```

- `holdout.py`는 보존된 최초 측정과 새 집계를 비교한다. `intervention.py`는 모의 교정 결과를, `run.py`는 현재 회귀 결과와 보고서를 갱신한다. 최초 회귀 측정은 `experiments/baseline.json`에 남는다.
- 자동 화면 시험과 문서 생성에는 Chromium이 필요하다. 시스템의 `chromium`을 쓰거나 `python -m playwright install chromium`으로 준비한다. 한국어 PDF 예시를 다시 만들려면 Noto Sans CJK KR 글꼴을 준비하고 `python experiments/sample.py`를 실행한다. 예시 파일 2개는 이미 포함되어 있다.
- `python tests/browser_flow.py`는 1440·768·390·320px에서 검사하고 [화면 기록](screenshots/)을 갱신한다. [편집용 기획서](submission/proposal_source/index.html)를 수정한 후 `python submission/proposal_source/build.py`로 PDF를 다시 만든다. 제출 전 렌더링과 용량을 재확인한다.

## 설계와 제작 기록

[경쟁 분석](docs/competitor_analysis.md) · [대안 선택](docs/idea_evaluation.md) · [기술 설계와 라이선스](docs/technical_design.md) · [분류 모델](docs/model_card.md) · [개선 기록](docs/improvement_history.md) · [제출 설명](submission/submission_description.md)

제작 과정에서 Codex를 조사, 구현, 테스트와 내부 모의 평가에 사용했다. 참가자가 결과와 규칙을 검토하고 설명해야 한다. 작업은 로컬 Git으로 관리했다. 연결 계정에 새 비공개 GitHub 저장소 생성 권한이 없어 원격에 게시하지 않았다. 제출용 PDF와 개인 검토용 프로젝트 묶음을 구분한다.
