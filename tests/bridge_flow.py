"""Chromium UI test of evidence ranking and reversible participant decisions.

Synthetic excerpts exercise the participant's own input form. This is a
regression test, not a measurement of the model's accuracy on unseen notices.
Run from any directory with python /path/to/tests/bridge_flow.py.
"""

from contextlib import contextmanager
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'screenshots'
NOTICE = '1차 기획서 제출 기한 2월 3일 11:00'
DISTRACTOR = '시연 영상 제출 기한 2월 5일 15:00'
REPLY = '어떤 고객의 어떤 불편을 어떻게 해결할 것인지 적은 문서 제출 기한 2월 3일 10:00'
SOURCES = [('대회 공고', NOTICE), ('추가 일정', DISTRACTOR), ('운영진 안내', REPLY)]


@contextmanager
def local_app():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = str(sock.getsockname()[1])
    url = f'http://127.0.0.1:{port}'
    proc = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.app:app',
                             '--port', port, '--host', '127.0.0.1', '--log-level', 'error'],
                            cwd=ROOT)
    try:
        for _ in range(150):
            if proc.poll() is not None:
                raise RuntimeError(f'Local app exited with {proc.returncode}')
            try:
                urlopen(url, timeout=1).close()
                break
            except OSError:
                time.sleep(.15)
        else:
            raise TimeoutError('Local app did not start')
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def exercise(page, url, width):
    find = page.locator
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('response', lambda response: errors.append((response.url, response.status))
            if response.status >= 400 else None)

    def snap(suffix='', dialog=False):
        page.mouse.move(1, 1)
        if dialog:
            expect(find('dialog')).to_be_visible()
            assert find('dialog').evaluate('d => d.scrollWidth <= d.clientWidth')
        else:
            expect(find('dialog')).not_to_be_visible()
            page.evaluate('scrollTo(0,0)')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width, suffix)
        if width in (1440, 390):
            page.screenshot(path=OUT / f'{width}-bridge{suffix}.png',
                            full_page=not dialog, animations='disabled')

    def vote(name):
        find(f'[data-vote={name}]').click()
        expect(find('[data-vote][aria-pressed=true]')).to_have_attribute('data-vote', name)

    def check_pair(status, when, labels):
        expect(find('#keepTrial')).to_be_enabled()
        expect(find('#answer')).to_have_attribute('data-status', status)
        expect(find('#pick option')).to_have_count(4)
        expect(find('#pick option:checked')).to_have_text('직접 비교 1')
        expect(find('.proof blockquote')).to_have_text([NOTICE, REPLY])
        expect(find('.proofHead b')).to_have_text(['대회 공고', '운영진 안내'])
        expect(find('.proofHead small')).to_have_text(['1쪽 · 1행', '1쪽 · 1행'])
        expect(find('#planned')).to_have_value('2027-02-03T' + when)
        expect(find('#chart .tag:visible')).to_have_text(labels)
        if status in ('unknown', 'separate'):
            expect(find('#previewQ')).to_be_disabled()
        else:
            expect(find('#previewQ')).to_be_enabled()
        if status != 'shift':
            expect(find('#suggest')).to_be_hidden()

    def export():
        with page.expect_download() as download:
            find('#saveSummary').click()
        return download.value.path().read_text(encoding='utf-8')

    def expect_unselected():
        expect(find('#rankList input[type=radio]')).to_have_count(2)
        expect(find('#rankList input:checked')).to_have_count(0)
        expect(find('#tryPair')).to_be_disabled()

    def anchor(index, expected):
        find('#anchor').select_option(index=index)
        expect(find('#anchorText')).to_have_text(expected)
        expect_unselected()

    def choose(text):
        find('.candidate').filter(has_text=text).get_by_role('radio').check()
        expect(find('#rankList input:checked')).to_have_count(1)
        expect(find('#tryPair')).to_be_enabled()

    page.goto(url+'/schedule.html')
    expect(find('#keepTrial')).to_be_enabled(timeout=15000)
    page.evaluate('document.fonts.ready')
    # The optional shortcut uses the same fictional wording and must never
    # present it as an official notice. Start the main exercise independently.
    find('[data-case=practice]').click()
    expect(find('[data-case=practice]')).to_have_attribute('aria-pressed', 'true')
    expect(find('#notice')).to_contain_text('가상 예시')
    expect(find('#notice a')).to_have_count(0)
    expect(find('#bridge')).to_contain_text('기획서')
    find('#bridge').click()
    expect_unselected()
    expect(find('#anchorText')).to_have_text(NOTICE)
    expect(find('.candidate').first).to_contain_text(REPLY)
    page.keyboard.press('Escape')
    find('#new').click()
    find('#name').fill('기획서 마감 비교 연습')
    find('#referenceYear').fill('2027')
    for title, text in SOURCES:
        find('#add').click()
        find('.doc input').last.fill(title)
        find('.doc textarea').last.fill(text)
        expect(find('.doc select').last).to_have_value('')
    find('#go').click()
    expect(find('dialog')).not_to_be_visible()
    expect(find('#keepTrial')).to_be_enabled()
    expect(find('[data-case][aria-pressed=true]')).to_have_count(0)
    expect(find('#bridge')).to_contain_text('기획서')
    expect(find('#pick option')).to_have_count(3)
    expect(find('.proof blockquote')).to_have_text([NOTICE])
    expect(find('#rawState')).to_have_text('연결 확인 필요')
    expect(find('#answer')).to_have_attribute('data-status', 'unknown')
    expect(find('#previewQ')).to_be_disabled()
    expect(find('#suggest')).to_be_hidden()
    expect(find('[data-vote]')).to_have_count(0)
    snap()

    # The recommendation does not select a radio or join the sources. Check
    # both entry points and verify that changing the anchor clears selection.
    find('#bridge').click()
    expect(find('#anchorText')).to_have_text(NOTICE)
    expect(find('#typeRank')).to_contain_text('기획서')
    expect_unselected()
    expect(find('.candidate').first).to_contain_text(REPLY)
    expect(find('.candidate').last).to_contain_text(DISTRACTOR)
    expect(find('.candidate small').first).to_contain_text('기획서')
    expect(find('.candidate small').last).to_contain_text('영상')
    snap('-unselected', dialog=True)
    page.keyboard.press('Escape')
    expect(find('#pick option')).to_have_count(3)
    find('#searchPair').click()
    expect_unselected()
    expect(find('#anchor option')).to_have_count(3)
    choose(DISTRACTOR)
    anchor(2, REPLY)
    expect(find('.candidate').first).to_contain_text(NOTICE)
    anchor(0, NOTICE)
    choose(REPLY)
    snap('-dialog', dialog=True)
    find('#tryPair').click()
    expect(find('dialog')).not_to_be_visible()
    crossed = ['조건 안', '마감 후']
    both = ['조건 안', '조건 안']
    check_pair('unknown', '10:30', crossed)
    expect(find('#answer')).to_contain_text('같은 제출물')
    expect(find('[data-vote][aria-pressed=true]')).to_have_count(0)
    snap('-direct')
    vote('same')
    check_pair('shift', '10:30', crossed)
    expect(find('#answer')).to_contain_text('30분')
    expect(find('#suggest')).to_contain_text('09:50')
    snap('-shift')
    find('#suggest').click()
    check_pair('within', '09:50', both)
    expect(find('#rawState')).to_have_text('표기 불일치')
    expect(find('#chart')).not_to_contain_text('표시 구간 밖')
    snap('-within')
    find('#previewQ').click()
    draft = find('#question').input_value()
    assert NOTICE in draft and REPLY in draft and DISTRACTOR not in draft, draft
    page.keyboard.press('Escape')
    find('#keepTrial').click()
    saved = export()
    assert all(item in saved for item in [
        '직접 비교 1 · 2027-02-03 09:50 KST', '같은 제출물 · 표기 조건 안',
        '시간 원문 · 표기 불일치', '원문 두 곳 직접 선택', '제출 리허설 기록',
        '대회 공고 1쪽 1행 · ' + NOTICE, '운영진 안내 1쪽 1행 · ' + REPLY,
    ]), saved

    # Choosing the same sources in reverse order must not duplicate the pair.
    find('#searchPair').click()
    expect_unselected()
    anchor(2, REPLY)
    choose(NOTICE)
    find('#tryPair').click()
    expect(find('dialog')).not_to_be_visible()
    check_pair('within', '09:50', both)
    vote('separate')
    check_pair('separate', '09:50', both)
    expect(find('#rawState')).to_have_text('비교 해제')
    assert '다른 제출물로 지정해 비교 해제' in export()
    vote('defer')
    check_pair('unknown', '09:50', both)
    deferred = export().split('## 제출 리허설 · 직접 비교 1', 1)[1].split('현재 단계 우선 검토', 1)[0]
    assert '판단 보류' in deferred and '표기 불일치' not in deferred, deferred
    assert '판단 보류 · 판단 보류' not in deferred, deferred
    vote('same')
    check_pair('within', '09:50', both)

    # An unchanged analysis retains the decision. Changing an actual source
    # removes the active comparison and keeps the earlier record as history.
    find('#planEdit').click()
    find('#go').click()
    expect(find('dialog')).not_to_be_visible()
    check_pair('within', '09:50', both)
    find('#planEdit').click()
    revised = REPLY.replace('10:00', '10:20')
    find('.doc textarea').last.fill(revised)
    find('#go').click()
    expect(find('dialog')).not_to_be_visible()
    expect(find('#keepTrial')).to_be_enabled()
    expect(find('#pick option')).to_have_count(3)
    expect(find('#pick')).not_to_contain_text('직접 비교')
    expect(find('.proof blockquote')).to_have_text([NOTICE])
    previous, history = export().split('## 변경 기록', 1)
    assert revised in previous and '직접 비교 1' not in previous, previous
    assert '리허설 재확인 필요' in history and '직접 비교 1' in history, history
    find('#searchPair').click()
    expect_unselected()
    expect(find('.candidate').first).to_contain_text(revised)
    find('#noPair').click()
    expect(find('#answer')).to_contain_text('다른 근거를 선택하지 않았습니다')
    expect(find('#bridge')).to_have_count(0)
    expect(find('#searchPair')).to_be_enabled()
    expect(find('dialog')).not_to_be_visible()
    expect(find('#pick option')).to_have_count(3)
    expect(find('.proof blockquote')).to_have_text([NOTICE])
    find('#history').click()
    expect(find('.history')).to_contain_text('연결할 근거 없음')
    expect(find('.history')).to_contain_text('리허설 재확인 필요')
    expect(find('.history')).to_contain_text('제출 리허설 기록')
    assert not errors, errors


def main():
    OUT.mkdir(exist_ok=True)
    with local_app() as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for width, height in [(1440, 1080), (390, 844), (768, 960), (320, 720)]:
                with browser.new_context(viewport=dict(width=width, height=height),
                                         locale='ko-KR') as context:
                    exercise(context.new_page(), url, width)
                    print(f'OK bridge {width}x{height}', flush=True)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
