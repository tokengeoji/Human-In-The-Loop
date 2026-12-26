"""Build two fictional rehearsal proposals. Run python experiments/make_pair.py."""

from base64 import b64encode
from html import escape
from io import BytesIO
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright
from pypdf import PdfReader

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"

# The only change between the two documents is the body of the final section.
SECTIONS = (
    ("제안 요약", (
        "말결은 혼자 발표를 준비하는 해커톤 참가자를 위한 리허설 도우미다.",
        "혼자 연습하면 어떤 설명을 건너뛰었는지 알아차리기 어렵다.",
        "말결은 대본과 녹음을 대조해 빠진 설명을 찾도록 돕는다.",
        "발표자는 AI가 짚은 구간을 듣고 필요한 대목만 다시 연습한다.",
    )),
    ("문제 정의 및 근거", (
        "발표자는 시연 화면을 넘기는 데 집중하다가 중요한 설명을 놓치기 쉽다.",
        "가상 사례로, 참가자가 오류 복구 방법을 설명하는 장면을 떠올려 보자.",
        "대본에는 ‘다시 시도를 누르면 입력한 글이 돌아옵니다’라고 적혀 있다.",
        "녹음에는 ‘이제 다음 화면을 보겠습니다’라는 말만 남았다.",
        "타이머로는 이 차이를 알 수 없어 참가자가 녹음을 처음부터 들으며 대본과 대조해야 한다.",
    )),
    ("핵심 기능", (
        "발표자가 대본에서 중요한 문장을 고르면 점검 목록을 만든다.",
        "녹음이 끝나면 각 문장과 뜻이 비슷한 발화를 찾아 재생 시점을 연결한다.",
        "발표자가 빠진 설명을 다시 녹음하면 그 구간만 새 녹음과 대조한다.",
    )),
    ("AI 활용 계획", (
        "AI는 대본과 실제 발화에서 표현이 달라도 뜻이 같은 문장을 찾는다.",
        "음성 인식 모델이 녹음을 텍스트로 바꾸고 각 발화에 시작 시각과 종료 시각을 붙인다.",
        "문장 임베딩 모델로 대본의 핵심 문장과 각 발화의 의미 유사도를 계산한다.",
        "가장 비슷한 발화와 앞뒤 문장을 보여 주고 유사도가 낮으면 ‘확인 필요’로 표시한다.",
        "발표자가 해당 구간을 듣고 인식 오류를 고치면 수정한 텍스트로 다시 대조한다.",
    )),
    ("사용자 시나리오", (
        "참가자가 대본에서 오류 복구 문장을 선택하고 녹음을 시작한다.",
        "시연을 마치면 ‘확인 필요’ 목록에서 그 문장을 눌러 앞뒤 발화를 듣는다.",
        "설명을 건너뛴 것을 확인하고 해당 대목만 다시 녹음한다.",
        "새 녹음을 듣고 복구 방법이 담겼는지 확인한 뒤 연습을 마친다.",
    )),
    ("UX/UI 설계 방향", (
        "화면 왼쪽에 대본을 두고 오른쪽에 선택한 문장의 녹음 구간을 배치한다.",
        "녹음 중에는 파형과 경과 시간을 표시해 마이크 입력 상태를 알린다.",
        "처리 중에는 ‘대본과 대조 중’을 표시하고 완료되면 확인할 문장 수를 알린다.",
        "문장을 누르면 바로 앞 발화부터 재생하고 대본에서 선택한 줄을 강조한다.",
        "마이크 권한이 없으면 대본을 유지한 채 녹음 파일을 올리는 버튼을 보여 준다.",
    )),
    ("구현 계획", (
        "1주 차에는 React로 대본 편집기와 브라우저 녹음 기능을 구현한다.",
        "2주 차에는 FastAPI에 음성 인식과 문장 유사도 계산을 연결한다.",
        "3주 차에는 부분 재녹음과 오류 복구를 구현하고 가상 대본으로 시험한다.",
        "시연에서는 실제 녹음을 처리하고 원본과 변환문은 세션 종료 시 지운다.",
    )),
)
FINAL_TITLE = "기대 효과 및 검증 계획"
BEFORE = ("발표 준비 시간을 줄일 것으로 기대한다.",)
AFTER = (
    "참가자 12명이 기존 방식과 말결로 발표를 준비하고 평균 소요 시간과 누락률을 비교한다.",
    "길이와 핵심 문장 수가 같은 대본 두 편을 쓰고 6명씩 연습 순서를 바꾼다.",
    "대본을 연 순간부터 최종 녹음까지 걸린 시간과 녹음에서 빠진 핵심 문장의 비율을 잰다.",
    "두 검토자가 녹음을 따로 듣고 의견이 갈린 문장은 함께 재확인한다.",
    "기존 방식보다 평균 준비 시간을 15% 이상 줄이고 누락률은 높이지 않는 것이 목표다.",
)

CSS = """
@page { size: 1120px 792px; margin: 0 }
* { box-sizing: border-box; margin: 0; print-color-adjust: exact }
body { font-family: Pretendard, sans-serif; color:#133d39; background:#faf9f3 }
article { height:792px; position:relative; break-after:page }
article:last-child { break-after:auto }
header { height:82px; display:flex; align-items:center; gap:15px; margin:0 57px;
         font-weight:630; font-size:19px; letter-spacing:0 }
header i { display:flex; gap:6px; margin-left:auto }
header i b { height:6px; width:42px; border-radius:6px; background:#d5ded6 }
header i b.active { background:#157466 }
section { padding:45px 57px 0; position:relative }
section:first-of-type { background:#103e3c; color:#fbfcf4; height:328px;
                        display:flex; justify-content:center; flex-direction:column;
                        padding-top:0 }
h2 { font-size:36px; line-height:1.3; font-weight:760; margin-bottom:19px }
section:first-of-type h2 { color:#dbf58e }
p { font-size:22px; line-height:1.78; font-weight:470; width:max-content; white-space:nowrap }
section:first-of-type p { font-size:21px; color:#f2f7f4 }
section:last-of-type p:first-of-type { font-size:23px; font-weight:680; margin-bottom:7px }
figure { position:absolute; right:44px; top:36px; width:254px; height:254px }
footer { position:absolute; left:57px; right:57px; bottom:37px; border-top:1px solid #bdccc0 }
footer:after { content:""; position:absolute; width:61px; height:4px; top:-2px; background:#128274 }
"""


def artwork(index):
    """A waveform, an aligned transcript, a replay control and a test checklist."""
    heights = [14, 36, 21, 62, 86, 48, 30, 64, 39, 103, 132, 105, 71, 31, 54, 79, 47, 24, 36, 13]
    wave = "".join(f'<path d="M{31 + n*10} {126-h/2}v{h}"/>' for n, h in enumerate(heights))
    art = (
        wave,
        '<path d="M55 72h91m-91 26h147M55 154h93m-93 26h125"/>'
        '<path stroke="#64c4ad" d="M55 126h147" stroke-dasharray="2 10"/>'
        '<circle cx="177" cy="126" r="10" fill="#dbf58e" stroke="none"/>',
        '<path d="M182 74a73 73 0 1 1-110-2l13-11M52 61h34v34"/>'
        '<path d="M111 99l48 28-48 28z" fill="#dbf58e"/>',
        '<path d="M60 79l10 10 20-22M60 128l10 10 20-22M60 177l10 10 20-22"/>'
        '<path stroke="#64c4ad" d="M115 80h78M115 129h58M115 178h78"/>',
    )[index]
    return f"""<figure><svg viewBox="0 0 254 254" fill="none" stroke-linecap="round"
      stroke-linejoin="round"><circle cx="127" cy="127" r="124" stroke="#397670"/>
      <circle cx="127" cy="127" r="105" stroke="#47837b" stroke-dasharray="1 6"/>
      <g stroke="#dbf58e" stroke-width="5">{art}</g></svg></figure>"""


def sections_for(final_lines, distributed):
    result=SECTIONS + ((FINAL_TITLE, final_lines),)
    if distributed:
        # A deliberately split explanation. The test procedure is on a separate page.
        result=result[:5]+((result[5][0],result[5][1][:3]+(
            "발표자 열두 명이 한 번은 스스로, 한 번은 말결을 켜고 비슷한 대본을 연습한다.",
            "순서를 절반씩 바꿔 두 차례의 녹음을 마칠 때까지 각각 몇 분이 걸렸는지 잰다.",
        )),)+result[6:]
    return result


def render_html(font, final_lines, distributed=False):
    sections = sections_for(final_lines, distributed)
    articles = []
    for i in range(4):
        steps = "".join('<b class="active"></b>' if n == i else '<b></b>' for n in range(4))
        parts = [
            '<article><header><svg width="38" height="32" viewBox="0 0 38 32">'
            '<path stroke="#128274" stroke-width="5" stroke-linecap="round" '
            'd="M4 13v6m7-11v16m7-21v26m7-20v14m7-10v6"/></svg>'
            f'말결　 /　 발표 리허설 도우미　 ·　 가상 기획서　 0{i+1}<i>{steps}</i></header>'
        ]
        for n, (heading, lines) in enumerate(sections[i*2:i*2+2]):
            body = "".join(f"<p>{escape(line)}</p>" for line in lines)
            parts.append(f"<section><h2>{heading}</h2>{body}{artwork(i) if n == 0 else ''}</section>")
        articles.append("".join(parts) + "<footer></footer></article>")
    return f"""<!doctype html><html lang="ko"><meta charset="utf-8">
    <title>말결 | 발표 리허설 도우미 · 가상 기획서</title>
    <style>@font-face {{font-family:Pretendard; font-weight:100 900;
        src:url(data:font/woff2;base64,{font}) format('woff2')}}{CSS}</style>
    <body>{''.join(articles)}</body></html>"""


def verify(data, final_lines, distributed=False):
    pages = PdfReader(BytesIO(data)).pages
    if len(pages) != 4:
        raise ValueError(f"Expected four pages, got {len(pages)}.")
    sections = sections_for(final_lines, distributed)
    for i, page in enumerate(pages):
        lines = [s.strip() for s in page.extract_text().splitlines() if s.strip()]
        expected = [s for heading, body in sections[2*i:2*i+2] for s in (heading, *body)]
        if not lines or "가상 기획서" not in lines[0] or lines[1:] != expected:
            raise ValueError(f"Unexpected text on page {i+1}: {lines}")


def main():
    font = b64encode((FRONTEND / "PretendardVariable.woff2").read_bytes()).decode()
    files = {}
    with sync_playwright() as worker:
        browser = worker.chromium.launch(executable_path=which("chromium"))
        page = browser.new_page(viewport={"width": 1120, "height": 792})
        for name, lines in (("before", BEFORE), ("after", AFTER), ("split", BEFORE)):
            page.set_content(render_html(font, lines, name=="split"))
            page.evaluate("document.fonts.ready")
            for section in page.locator("section").all():
                if section.evaluate("""s => {
                    const edge = s.querySelector('figure')?.getBoundingClientRect().left ?? 1088;
                    return [...s.querySelectorAll('p')].some(p =>
                        p.getBoundingClientRect().right > edge - 16);
                }"""):
                    raise ValueError(f"Text overlaps illustration or margin: {section.inner_text()}")
            data = page.pdf(prefer_css_page_size=True, print_background=True)
            verify(data, lines, name=="split")
            files[name] = data
        browser.close()
    for name, data in files.items():
        (FRONTEND / f"{name}.pdf").write_bytes(data)
        print(f"Verified {name}.pdf, {len(data):,} bytes")


if __name__ == "__main__":
    main()
