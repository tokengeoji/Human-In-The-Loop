"""Write a synthetic two-page demonstration PDF. No contestant material."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright
with sync_playwright() as worker:
    browser=worker.chromium.launch(executable_path=shutil.which('chromium'))
    page=browser.new_page()
    page.set_content("""<!doctype html><html lang=ko><meta charset=utf-8><title>가상 기획서 | 제출 연습용</title>
    <style>@page {size:A5;margin:17mm} body{font:15px/1.8 "Noto Sans CJK KR";color:#182653}
    h1{font-size:28px;margin-bottom:36px}h2{font-size:18px;margin:25px 0 0}small{color:#275de3}</style>
    <small>가상 입력 · 검토 연습용 초안 / 01</small><h1>발표 순서 알림</h1>
    <h2>제안 요약</h2>대기 중인 발표자에게 순번 변화를 알린다.
    <h2>문제 정의 및 근거</h2>가상의 두 팀이 앞 발표의 종료를 놓쳤다고 가정한다.
    <h2>핵심 기능</h2>바뀐 순서를 대기 화면에 표시한다.
    <h2>AI 활용 계획</h2>진행자의 구두 안내에서 다음 순서를 추출한다.
    <section style="break-before:page"><small>가상 입력 · 검토 연습용 초안 / 02</small>
    <h2>사용자 시나리오</h2>발표자가 번호를 등록하고 바뀐 시각을 확인한다.
    <h2>UX/UI 설계 방향</h2>현재 순서와 다음 차례를 분리해 보여 준다.
    <h2>구현 계획</h2>1주간 대기 화면을 구현한다.</section>""")
    page.pdf(path=str(Path(__file__).parents[1]/'frontend/가상_기획서.pdf'),prefer_css_page_size=True)
    page.locator('section').evaluate('''s=>s.insertAdjacentHTML("beforeend","<h2>기대 효과 및 검증 계획</h2>알림 전후 팀별 입장 지연 시간을 비교한다. 목표는 중앙값 1분 단축이다.")''')
    page.locator('small').evaluate_all("els=>els.forEach(e=>e.textContent=e.textContent.replace('초안','수정본'))")
    page.pdf(path=str(Path(__file__).parents[1]/'frontend/가상_수정본.pdf'),prefer_css_page_size=True)
    browser.close()
