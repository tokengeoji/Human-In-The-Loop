"""Produce a review-friendly Korean report directly from the measured records."""
from __future__ import annotations

import json


def pct(value):
    return '—' if value is None else f'{value*100:.1f}%'


def pr(n,d):
    return f'{n}/{d} ({pct(n/d if d else None)})'


def show(values):
    return ' · '.join(values) or '없음'


def write_report(root,gold,results):
    version=results['version']
    baseline=json.loads((root/'experiments'/'baseline.json').read_text(encoding='utf-8'))
    if baseline['version']['gold'] != version['gold']:
        raise ValueError('초기 실험과 정답 파일이 다릅니다.')
    old=baseline['C']
    C=results['C']
    rules=results['rules']
    main=C['metrics']['all']
    other=C['metrics']['other_public']
    comp=rules['metrics']['all']
    draft=C['omissions']
    previous=old['metrics']['all']
    m=C['merged']
    original=C['metrics']['target']
    delta=100*(main['f1']-comp['f1'])
    lines=[f"""# ContestCheck 검증 기록

**판단 범위** 2026년 12월 26일에 열람한 DAKER 공개 공고 7개에서 발췌한 20개 입력과 직접 만든 20개 입력을 검사했다. 최초 정답을 고정한 뒤 같은 자료로 실패를 분석하고 재실행할 수 있는 회귀 시험이다. 실제 참가자의 오류 감소, 시간 절감, 일반 공고의 평균 성능이나 수상 가능성은 측정하지 않았다.

## 1. 측정 결과

전체 요구사항 {main['target']}개 중 {main['tp']}개를 정확히 찾아 F1은 **{pct(main['f1'])}**였다. 대상 대회와 합성 입력을 뺀 나머지 공개 6개 대회에서는 {other['tp']}/{other['target']}개를 찾아 F1은 {pct(other['f1'])}였다. 동일한 검사에서 분류기를 끄면 전체 F1은 {pct(comp['f1'])}로, 분류기를 썼을 때의 차이는 {delta:+.1f}%p다. 차이는 이 표본에서만 관찰한 값이다.

|방식 및 표본|입력|정답 / 출력 / 일치|정밀도|재현율|F1|원문 근거 정확도|마감 충돌 정확도|
|---|---:|---:|---:|---:|---:|---:|---:|
|A · 참가자 수동 확인|미실시|—|—|—|—|—|—|
|B · 범용 LLM 단독|미실시|—|—|—|—|—|—|"""]
    rows=[('규칙 비교군 · 전체',comp),('C · 전체',main),('C · 공개 7개 대회',C['metrics']['public']),
          ('↳ 이 대회',C['metrics']['target']),('↳ 그 외 공개 6개 대회',other),('C · 합성',C['metrics']['synthetic'])]
    for name,s in rows:
        lines.append(f"|{name}|{s['units']}|{s['target']} / {s['pred']} / {s['tp']}|{pct(s['precision'])}|{pct(s['recall'])}|{pct(s['f1'])}|{pr(s['evidence'],s['pred'])}|{pr(s['conflicts_correct'],s['conflicts_total'])}|")
    lines.append(f"""
C는 로컬 분류기, 규칙 추출, 출처 대조, 파일 검사로 이어지는 처리 과정에서 **사람이 수정하기 전의 출력**을 쟀다. 범용 LLM이나 자율적으로 웹을 탐색하는 도구는 사용하지 않는다. 규칙 비교군은 같은 엔진의 문장 분류 함수만 모든 문장에 `other`를 반환하도록 바꾼다. 학습 모델의 추가 효과를 확인하는 비교군이며 A나 B의 대용으로 해석하지 않는다.

마감 충돌이 있는 {main['conflicts_pos']}건 중 {main['conflicts_tp']}건에서 충돌 단계를 맞혔다. 충돌이 없는 {main['conflicts_total']-main['conflicts_pos']}건 중 {main['conflicts_fp']}건에서 잘못 경고했다. **두 날짜를 모두 놓쳐도 충돌 없음은 맞을 수 있다.** 마감별 출처·단계·값까지 모두 일치해야 정답으로 세면 {pr(main['dates_and_conflicts_correct'],main['conflicts_total'])}다. 단계 집합이 틀린 입력은 {show(main['conflicts_errors'])}이다.

### 출처 위치, 단계, 문맥

C에서 인용한 문자열과 출처의 페이지·행이 일치한 비율은 {pr(main['exact_quote'],main['pred'])}였다. 정답과 단계·종류·값까지 일치한 근거는 {pr(main['evidence'],main['pred'])}였다. 문서·종류·값이 같지만 다른 단계에 붙인 건수는 C {main['wrong_stage']}개, 분류기 제외 {comp['wrong_stage']}개다. 별도 확인 후보로 보낸 줄은 각각 {main['uncertain']}개와 {comp['uncertain']}개다. 출처 표시가 있어도 문장의 의미와 제출 단계를 확인해야 한다.

추가로 이 대회 H01~H05의 동일 발췌를 당시 화면 순서대로 한 문서에 합쳤다. 중복 제목은 한 번만 넣었으며 중간에 생략한 문장은 복원하지 않았다. 원래 분리 입력의 정답 {original['tp']}/{original['target']}에서 합본은 {m['tp']}/{m['target']}, 추가 오답은 {m['pred']-m['tp']}개였다. 합본의 마감 충돌 판정은 {show(m['flagged'])}이며 기대 단계는 최종 발표자료다. 이 문맥 검사는 주 지표에 중복 합산하지 않았다.

### 실제 파일을 읽은 누락 검사

H04의 1차 8개 구성 제목과 직접 작성한 Markdown 파일 8개로 총 64개 항목을 대조했다. 누락은 {draft['tp']+draft['fn']}개, 내용 존재는 {draft['tn']+draft['fp']}개다. **누락 탐지율 {pr(draft['tp'],draft['tp']+draft['fn'])}, 오경보율 {pr(draft['fp'],draft['fp']+draft['tn'])}**이며 경고 정밀도는 {pr(draft['tp'],draft['tp']+draft['fp'])}다. 출시 전에는 경고가 집중되는 문장을 원문에서 확인해야 한다.

|가상 초안|내용|탐지 / 누락|놓친 누락|잘못 경고한 항목|
|---|---|---:|---|---|""")
    for d in draft['details']:
        lines.append(f"|[{d['file']}](../experiments/drafts/{d['file']})|{d['purpose']}|{d['detected']} / {d['expected']}|{show(d['missed'])}|{show(d['false_alarms'])}|")
    lines.append(f"""
누락 분모는 제출 파일에 내용이 없는 항목, 오경보 분모는 실제로 있는 항목이다. `missing` 상태만 경고로 세므로, `review`는 경고 아님으로 센다. `review`는 승인도 아니다. 제목 일치만으로 본문 적합성을 검증할 수 없어 의도적으로 의미를 기준으로 정답을 세웠다. H04 외 제출 조건, PDF·이미지의 추출 품질, 내용의 정확성과 설득력은 이 수치에 포함하지 않았다.

### 처리 시간과 사용료

|방식|공고 1입력 평균|중앙값|초안 1파일 평균|외부 API 호출 / 사용료|
|---|---:|---:|---:|---:|""")
    for name,run in [('C',C),('분류기 제외',rules)]:
        t=run['timing']
        lines.append(f"|{name}|{t['mean_ms']:.2f} ms|{t['median_ms']:.2f} ms|{t['draft_mean_ms']:.2f} ms|0회 / 0원|")
    t=C['timing']
    lines.append(f"""
Python {version['python']} · {version['arch']}에서 단일 프로세스로 실행했다. 모듈을 가져온 다음 H01 최초 호출은 학습 포함 {version['first_ms']:.2f} ms였다. 이후 공고 40개와 파일 8개를 {version['repeat']}회씩 순차 처리한 각 {t['calls']}회와 {t['draft_calls']}회의 `perf_counter_ns` 경과 시간을 썼다. 공고는 이미 메모리에 올린 짧은 텍스트의 검사 시간이며 초안은 바이트에서 텍스트로 변환하는 시간까지 포함한다. 디스크 읽기, 업로드, 전체 공고 PDF, 화면 표시, 사람의 검토는 제외했다. 전기·서버·노동 비용은 미산정이다.

## 2. 정답과 원문

[gold.json](../experiments/gold.json)의 각 입력에는 출처, 발췌문, 대상 필드와 기대값을 함께 보관한다. 조회일은 모두 2026-12-26이며, 발췌는 출처 및 조회일을 표시하는 공개 예시로 한정했다. 사용자 게시글, 비공개 작품 및 계정 정보는 쓰지 않았다.

|기호|공개 원문|입력 수|
|---|---|---:|""")
    for key,src in gold['sources'].items():
        n=sum(c['source']==key for c in gold['cases'])
        lines.append(f"|{key}|[{src['name']}]({src['url']})|{n}|")
    lines.append(f"""
S01~S20은 작성한 합성 반례다. 공개 입력에서는 공식 화면의 빈 줄과 주변 설명을 걷어 내고 지정된 문장 또는 제목만 발췌했다. `capture_lines`는 당시 화면 텍스트 덤프 위치다. 인용문은 정답 파일에서 직접 대조할 수 있고, 변경되는 웹페이지의 고정 행 번호로 쓰지 않는다. 제목이 짧거나 기간만 있을 때는 문서명에 당시 화면의 제출 종류를 넣기도 했다. 예를 들어 K01의 문서명에는 ‘기획서’가 있다. 임의로 업로드한 전체 공고의 성능과 차이가 날 수 있다.

- 시험 설계 역할의 AI가 엔진의 지원 범위를 읽고 결과를 실행하기 전 예상 정답을 작성했다. 대상 대회 H01·H02·H04는 데모 원문과 일부 겹친다. 학습 문장과 시험 입력의 공백 양끝 제거 후 완전히 같은 줄은 {len(version['line_overlap'])}개다. 문구 유사성, 대회 선택 편향, 개발 중 반복 사용은 남는다. 별도의 사람 2인 검수나 미공개 시험군은 없다.
- `expected`의 각 원소는 문서 순번, 발췌문 줄 번호, 필드, 단계, 값 순서다. 문서와 줄 번호는 1부터 시작한다. 마감·필수 형식·상한 쪽수·상한 MB·명시된 URL·1차 표준 목차 8종에 한정한다. PDF 1부의 부수, 라이선스, 자격, 최소 분량, 핵심 기능 개수 등은 측정 대상 밖이다. 선택·권장·심사·취소·무효 날짜에서 의무 조건을 내면 오답이다.
- 연도·시각은 적힌 정밀도를 보존하며 ‘정오’는 12시, ‘같은 날’은 직전 날짜에 연결한다. 연도 미표기만으로 충돌을 만들지 않는다. 일치하는 단계에서 양쪽에 명시된 월·일 또는 연도·시각이 다르면 충돌이다. 접수와 제출, 시작과 마감은 나눈다. H01은 발표자료, A01은 산출물, P01은 참가 신청에 관한 표기 차이다. 어느 날짜가 유효한지는 판정하지 않았다.
- 요구사항 정답은 입력·출처·종류·단계·값이 같은 개수다. 서로 다른 줄에 반복된 동일 요건은 발생 횟수만큼 평가한다. 정밀도 = 일치 / 출력, 재현율 = 일치 / 정답, F1 = 2 × 일치 / (출력 + 정답)으로 전체 합산한다. 근거 정확도는 위 일치 조건에 정답의 줄, 1쪽, 실제 인용문 문자열까지 맞춘 개수 / 전체 출력이다. 필드를 정확히 맞힌 모든 줄이 원문과 일치하면 근거 정확도와 정밀도는 같다.
- 충돌 평가는 `conflicts`가 null이 아닌 25건에서 충돌로 표시된 단계 집합 전체가 맞아야 한다. 마감 2개를 별도 정답으로 갖는 사례를 대상으로 한다. 첨부 파일의 내용 존재는 제목 아래 최소한의 설명 또는 대응 내용을 적은 문장이 있는 경우다. 제목만 복사하거나 ‘미정’으로 적은 경우는 누락으로 분류했다. 예를 들어 `no-keywords.md`는 개요·사용 흐름·AI·검증의 네 항목을 담은 것으로 정했다. 다른 해석이 가능한 단일 주석 기준이다.

## 3. 실패 사례와 회귀 비교

초기 실행 [baseline.json](../experiments/baseline.json)의 엔진 식별값은 `{baseline['version']['engine'][:12]}`, 현재 [results.json](../experiments/results.json)은 `{version['engine'][:12]}`이다. 같은 정답 데이터의 SHA-256 접두어는 `{version['gold'][:12]}`다. 초기 기록은 보존하며 다시 실행하면 현재 값만 갱신한다.

|같은 정답으로 검사|초기 실행|현재 실행|
|---|---:|---:|
|추출 F1|{pct(previous['f1'])}|{pct(main['f1'])}|
|마감 추출 및 충돌 동시 정답|{previous['dates_and_conflicts_correct']}/25|{main['dates_and_conflicts_correct']}/25|
|누락 탐지율|{pct(old['omissions']['recall'])}|{pct(draft['recall'])}|
|오경보율|{pct(old['omissions']['fpr'])}|{pct(draft['fpr'])}|

초기에는 P01이 한 문장에 두 요구를 담아서 접수와 기획서 제출 시각이 섞였다. S10의 정오 표기와 S17의 소수점 용량도 취약했다. `labels-only.md`에서 실제 내용이 비어 있어도 제목만으로 8개 누락을 모두 놓쳤다. 다음 표는 현재 실행에서 남은 추출 오답이다.

|입력|조건|빠뜨린 값|잘못 낸 값|
|---|---|---|---|""")
    issues=0
    def display(entries):
        return show([f'{src}번 {stage} {kind} {value}' for src,kind,stage,value in entries])
    for case,result in zip(gold['cases'],C['cases']):
        if result['missed'] or result['extra']:
            lines.append(f"|{case['id']}|{case['purpose']}|{display(result['missed'])}|{display(result['extra'])}|")
            issues+=1
    if not issues:
        lines.append('|—|이 고정 입력에서 추출 오답 없음|—|—|')
    lines.append("""
입력에서 미확정으로 남은 문장 수와 전체 예측은 결과 JSON의 각 사례에 있다. 정답이 있는데 자동 항목을 만들지 못한 보류도 누락으로 센다. 오류를 확인한 뒤 같은 표본을 다시 쓰면 개선 폭을 일반화할 수 없으므로 다음 평가는 새 대회 단위로 분리한다.

## 4. 미실시 비교와 재현

A는 실제 참가자를 모집하지 않아, B는 동일 입력 조건의 별도 일반 모델을 실행하지 않아 미측정이다. 현재 보고서 작성에 사용한 AI를 독립 평가 모델로 간주하지 않았다. 독립 검증은 다음과 같이 설계한다.

1. 새로운 공개 공고 12개를 대회 단위로 선정한다. 서로 다른 검수자 2명이 원문 행과 요구사항을 독립 표기하고 불일치를 조정한다. 사전에 보지 않은 기획서 수정 전후 파일을 준비하며 제출 허가를 받지 못한 자료는 합성한다.
2. 참가자 12명이 A·B·C를 모두 경험하되 같은 문서를 다시 보지 않도록 세 조건과 문서 순서를 순환 배정한다. A는 검색 가능한 원문과 빈 표만 쓴다. B는 동일 본문과 제출 파일의 추출 텍스트를 범용 모델에 한 번 넣는다. 모델·버전·생성 설정·토큰·비용을 기록하고, 결제 없는 환경을 먼저 사용한다. C는 동일 텍스트와 파일을 이 도구에 넣는다.
3. B와 C에서 기계의 첫 출력과 사람 수정 후 결과를 따로 채점한다. A의 최종 표도 같은 필드·원문·누락·충돌 기준으로 평가한다. 참가자별 완료 시간, 미해결 오해 수, 잘못된 경고, 수정 후 잔여 오류를 기록한다. 소규모 탐색 시험이므로 개인별 변화와 중앙값을 제시하고 효과의 일반화를 보류한다.
4. B의 고정 요청문은 ‘같은 대회의 각 문서에서 의무적인 제출 마감, 형식, 쪽수 상한, MB 상한, URL, 필수 목차를 찾아 문서 번호·행·단계·종류·값·원문을 적으세요. 근거가 부족하면 보류하고, 같은 단계의 마감 충돌과 제출 파일의 누락 후보를 별도 표로 작성하세요.’로 한다. 정답 파일은 모델에 전달하지 않는다.

프로젝트 루트에서 `python experiments/run.py`로 현재 측정과 이 문서를 함께 갱신한다. `gold.sha256`로 정답 파일과 가상 초안의 변경을 먼저 점검한다. 실행 환경에 따라 시간값은 달라질 수 있다.
""")
    (root/'docs'/'evaluation_report.md').write_text('\n'.join(lines),encoding='utf-8')
