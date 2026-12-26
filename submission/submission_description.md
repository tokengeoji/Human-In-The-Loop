# ContestCheck 제출 문안

[공식 대회 페이지](https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026)의 로그인 후 설명란이 있을 때 활용할 문안이다. 1차 제출 파일은 [기획서 PDF](proposal.pdf) 하나다.

## 제목

ContestCheck · 시간을 앞당기면 될까? 운영진에게 물어봐야 할까?

## 한 문장 소개

데이커 개인 참가자가 각 공고에 제출 예정 시각을 대입하고, 시간을 바꿔 해결할 문제와 운영진에게 확인할 문제를 구분하는 제출 리허설 도구입니다.

## 소개문

같은 발표자료를 두고 규칙에는 1월 23일 10시 마감, 상세 일정에는 1월 25일 10시 시작으로 적혀 있습니다. 두 안내가 같은 대상에 적용된다면 그 사이에 48시간의 공백이 있습니다. 시간을 앞당겨도 두 조건을 동시에 만족할 수 없습니다. 반면 서로 다른 두 마감이 08:00과 08:10이라면 08:05로 계획한 시각을 07:50으로 옮겨 볼 수 있습니다.

ContestCheck는 출처별 접수 조건을 시간축에 놓고, 사람이 정한 시각에서 무엇이 달라지는지 보여 줍니다. 이름이 달라 따로 묶인 안내는 AI가 용도별로 제시합니다. 참가자가 두 원문을 읽고 동일한 제출물로 확인하거나 분리합니다. 공고나 PDF를 바꾸면 변경된 근거를 다시 검토할 수 있습니다. 실제 접수 여부는 운영진과 플랫폼에서 확인해야 합니다.

## AI 활용 및 자료

- 한국어 합성 문장으로 문장 의도, 제목 문맥, 제출물 용도를 분류하는 로지스틱 회귀 모델을 학습했습니다. 시간 구간, 파일 형식·용량·쪽수는 코드로 직접 검사합니다. 사용자 문서는 모델 학습에 넣지 않습니다.
- OpenAI Codex로 기획 비교, 설계, 구현, 합성 예시와 정답 작성, 검토 및 문서 제작을 진행했습니다. 역할을 나눠 반례를 찾고 합성 검증과 브라우저 시험을 수행했습니다. 사람의 이중 검수와 참가자 사용성 시험은 아직 진행하지 않았습니다.
- 공개 예시는 2026년 12월 26일 조회한 [해당 대회 규칙](https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026?section=info&tab=rules)과 [상세 일정](https://daker.ai/public/hackathons/dacon-human-in-the-loop-2026?section=info&tab=schedule), [AGENT:24](https://daker.ai/public/hackathons/agent-24-hackathon), [아이디어 챌린지](https://daker.ai/public/hackathons/csafcas)의 일부입니다. 두 PDF와 AI 원문 연결 연습은 가상 자료입니다.

## 작성자용 근거

[시연 방법](../README.md) · [공식 규격](../docs/competition_rules.md) · [기간 비교의 최초·회귀 시험](../docs/window_evaluation.md) · [AI 후보의 효과와 오제안](../docs/ai_candidates.md) · [검토 이력](../docs/improvement_history.md)
