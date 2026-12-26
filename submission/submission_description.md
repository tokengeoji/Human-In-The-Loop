# ContestCheck 제출 문안

[DAKER 대회 페이지][home]의 로그인 후 양식은 확인되지 않았다. 설명란이 있는 경우 아래 문안을 사용한다. 1차 필수 파일은 [기획서 PDF](proposal.pdf) 1부다. 이 메모는 업로드할 파일에 포함하지 않는다.

## 제목

ContestCheck · 제출 전, 운영진에게 물을 것과 내가 고칠 것을 구분합니다

## 짧은 소개

데이커 개인 참가자가 대회 규칙과 상세 일정, 제출 직전 PDF를 함께 검토하는 도구입니다. 한국어 문장 분류기와 규칙으로 같은 단계의 마감이 서로 다르면 두 원문을 보여 주고, 파일의 쪽수·용량과 필수 내용의 누락 후보를 따로 표시합니다. 참가자가 잘못 묶인 단계를 바로잡거나 수정본을 넣으면 달라진 판정을 확인할 수 있습니다.

## 문제와 시연을 조금 더 설명할 때

이 대회의 최종 발표자료 마감은 규칙에 2027년 1월 23일 10시로 적혀 있습니다. 상세 일정에서는 접수가 1월 25일 10시에 시작해 27일 10시에 끝납니다. ContestCheck는 두 기한 중 하나를 선택하지 않고 문의 문안을 만듭니다. 참가자는 이 문제를 보류한 채 1월 4일에 제출할 기획서의 누락 후보를 확인하고 수정본을 다시 검사할 수 있습니다. 문의 전송과 실제 제출은 참가자가 직접 합니다.

## AI 활용과 자료 출처

- **서비스 안에서** 합성 한국어 244문장으로 학습한 로지스틱 회귀 분류기가 문장 용도를 구분합니다. 수치 추출과 파일 측정은 규칙과 PDF 분석기로 처리합니다. 외부 생성형 AI API를 호출하지 않습니다. 본문 표현만으로 내용의 충실도를 판정할 수 없어 원문과 위치를 보여 줍니다.
- **제작 과정에서** OpenAI Codex를 활용해 대안을 비교하고 설계, 코드, 합성 예시, 검증용 정답과 문서 초안을 만들었습니다. 개발 시험과 다른 대회 자료로 오류를 찾고 출처별 단계 수정 기능을 구현했습니다. 정답은 사람의 이중 검수를 거치지 않았습니다.
- **데모 원문**은 DACON 월간 해커톤 HUMAN IN THE LOOP의 [규칙][rules]과 [상세 일정][schedule] 일부입니다. 2026년 12월 26일에 조회했습니다. [대회 게시판][board] 12월 6일자 문의에 대한 운영진 답변에서 출처와 조회일을 밝힌 공개 공고 일부의 예시 사용을 허용했습니다. 제출 초안과 수정본은 시연용으로 만든 가상 PDF입니다.

## 검증 결과를 인용할 때

개발에 반복 사용한 자료와 겹치지 않는 공개 대회 8개의 발췌 입력 21개에서 요구사항 정답 79개 중 45개를 자동으로 찾았습니다. 정밀도 70.3%, 재현율 57.0%, F1 62.9%였습니다. 대회별 단계 연결 오류로 유일한 실제 마감 표기 차이를 놓쳤습니다.

**정답을 미리 알고 출처 13개의 단계를 바꿔 본 모의 교정**에서는 일치 건수가 62개로 늘고 해당 표기 차이가 드러났습니다. 실제 참가자가 교정한 실험은 하지 않았습니다. 이 결과로 사용자 성과나 시간 절감 효과를 추정할 수 없습니다.

### 작성자용 근거

- [학습 자료·분류 방식](../docs/model_card.md) · [개발 시험 7개 대회와 출처](../docs/evaluation_report.md) · [별도 시험 8개 대회와 출처](../docs/holdout.md)
- [모의 교정 조건](../experiments/intervention.py) · [교정한 출처와 전후 결과](../experiments/intervention.json)
- [scikit-learn](https://scikit-learn.org/) · [pypdf](https://pypdf.readthedocs.io/) · [FastAPI](https://fastapi.tiangolo.com/) · [Pretendard 및 폰트 사용 조건](../frontend/Pretendard-LICENSE.txt)

[home]: https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026
[rules]: https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026?section=info&tab=rules
[schedule]: https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026?section=info&tab=schedule
[board]: https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026?section=board
