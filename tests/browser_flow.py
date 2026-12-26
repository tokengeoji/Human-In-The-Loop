"""Reproducible local end-to-end checks and screenshot export. No external pages."""
from pathlib import Path
import os, shutil, socket, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'screenshots'
os.chdir(ROOT)
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
base=f'http://127.0.0.1:{port}'
proc=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:app','--port',str(port),'--host','127.0.0.1','--log-level','error'])
try:
    for _ in range(120):
        try:
            urllib.request.urlopen(base,timeout=1).close();break
        except OSError: time.sleep(.15)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for width,height in [(1440,1080),(390,844),(768,960),(320,720)]:
            ctx=browser.new_context(viewport={'width':width,'height':height},locale='ko-KR',permissions=['clipboard-read','clipboard-write'])
            t=ctx.new_page(); errors=[]
            t.on('pageerror',lambda e:errors.append(str(e)))
            t.set_default_timeout(5000)
            L=t.locator
            def snap(title,whole=False):
                assert t.evaluate('document.documentElement.scrollWidth<=window.innerWidth'), (width,title)
                if width in [390,1440]:
                    t.screenshot(path=OUT/f'{width}-{title}.png',full_page=whole,animations='disabled')
            def settled():
                expect(L('dialog')).not_to_be_visible()
                t.wait_for_selector('#priority')
            def esc():t.keyboard.press('Escape')
            t.goto(base);settled()
            t.evaluate('document.fonts.ready')
            expect(L('.row')).to_have_count(13)
            snap('desk',True)
            L('.row').first.click()
            expect(L('.compare')).to_contain_text('01.27')
            if width<=800:snap('evidence')
            L('#ask').click();snap('question');L('#copy').click()
            assert '1월 23일' in t.evaluate('navigator.clipboard.readText()')
            with t.expect_download() as dl: L('#export').click()
            assert '현재 단계 우선 검토 1건 · 다른 단계 1건' in dl.value.path().read_text()
            L('#priority').click()
            expect(L('#detail')).to_contain_text('기대 효과')
            L('#mark').click();L('#note').fill('수정 예정');L('#record').click()
            expect(L('#priority')).to_contain_text('1건')
            L('#mark').click();L('#confirm').check();L('#record').click()
            expect(L('#noteError')).to_contain_text('쪽수')
            L('#confirm').uncheck();L('#note').fill('다른 표현으로 쓴 단락 확인');L('#confirm').check()
            L('#location').fill('2쪽 마지막 단락');snap('review')
            L('#record').click();expect(L('#detail .status')).to_contain_text('확인 기록')
            L('#mark').click();L('#clear').click()
            expect(L('#priority')).to_contain_text('1건')
            L('#replace').click()
            expect(L('#fileinput')).to_be_in_viewport()
            L('#fileinput').set_input_files({'name':'test.pdf','mimeType':'application/pdf','buffer':b'broken'})
            L('#go').click()
            expect(L('#error')).to_contain_text('PDF')
            snap('error')
            L('#fileinput').set_input_files('experiments/drafts/complete.md')
            L('#go').click();settled();expect(L('#draft')).to_contain_text('complete.md')
            expect(L('main')).to_contain_text('MD · 요구 PDF')
            L('#history').click();expect(L('.history')).to_contain_text('제출 파일 변경')
            t.evaluate('scrollTo(0,0)');snap('history',True)
            L('#return').click();L('#edit').click()
            d=L('.doc textarea').nth(1);d.fill(d.input_value().replace('1/27','1/23'));L('#go').click();settled()
            expect(L('#invalid')).to_contain_text('마감이 접수 시작보다')
            L('#invalid').click();expect(L('dialog')).to_contain_text('수정 또는 추가한 행');esc()
            L('#new').click();L('#go').click();expect(L('#error')).to_contain_text('공고')
            L('#add').click();L('.doc textarea').fill('1차 기획서 제출 기한 12월 11일 16:00')
            L('#rules').set_input_files({'name':'변경.txt','mimeType':'text/plain','buffer':'1차 기획서 제출 기한 12월 14일 16:00\n필수 제출물 PDF 3쪽 이내'.encode()})
            L('#fileinput').set_input_files('frontend/가상_기획서.pdf')
            L('#go').click();settled()
            expect(L('main')).to_contain_text('2쪽 / 3쪽')
            L('.row').first.click();expect(L('#detail')).to_contain_text('12.14')
            L('#edit').click();L('.doc textarea').first.fill('1차 기획서 제출 기한 12월 14일 16:00')
            L('#go').click();settled()
            expect(L('[data-tab=conflict] b')).to_have_text('0')
            L('[data-tab=review]').click();L('.row').first.click();expect(L('#detail')).to_contain_text('편집한 자료 포함')
            with t.expect_download() as dl: L('#export').click()
            assert '12.14' in dl.value.path().read_text()
            L('#help').click();expect(L('dialog')).to_contain_text('가상 초안');esc()
            L('#new').click();L('#add').click();snap('inputs')
            L('#useDemo').click();settled();expect(L('.row')).to_have_count(13)
            L('#priority').click();t.evaluate("scrollTo(0,0)") if width>800 else None
            snap('missing')
            if width==390:L('#detail').screenshot(path=OUT/'390-before-detail.png')
            L('#revision').click()
            expect(L('#draft')).to_contain_text('가상_수정본.pdf')
            expect(L('#detail')).to_contain_text('2쪽에서 표현 발견')
            expect(L('[data-tab=conflict] b')).to_have_text('1')
            expect(L('[data-tab=missing] b')).to_have_text('0')
            t.wait_for_timeout(3800)
            snap('rechecked')
            if width==390:L('#detail').screenshot(path=OUT/'390-after-detail.png')
            with t.expect_download() as dl: L('#export').click()
            saved=dl.value.path().read_text()
            assert '현재 단계 우선 검토 0건 · 다른 단계 1건' in saved and '제출 파일 2쪽' in saved
            L('#history').click()
            expect(L('.history')).to_contain_text('본문 단서 미발견 → 2쪽에서 표현 발견')
            snap('delta',True)
            L('#new').click()
            L('#name').fill('기획서 마감 대조 연습')
            for title,body in [('제출물 규칙','기획서\n제출기한 : ~09월 28일 오전 10시'),('상세 일정','아이디어 기획서 제출\n9/14 10:00 ~ 9/28 09:59')]:
                L('#add').click()
                L('.doc input').last.fill(title)
                L('.doc textarea').last.fill(body)
            L('#go').click();settled()
            expect(L('[data-tab=conflict] b')).to_have_text('0')
            L('#rescope').click();L('.doc select').first.select_option(label='1차 기획서')
            L('#go').click();settled()
            expect(L('[data-tab=conflict] b')).to_have_text('1')
            L('.row').first.click();expect(L('#detail')).to_contain_text('단계 직접 지정')
            expect(L('#detail')).to_contain_text('09:59')
            t.wait_for_timeout(3800)
            snap('assigned')
            L('#ask').click()
            assert '단계 직접 지정' in L('#question').input_value()
            assert '제출물 규칙' not in L('#question').input_value()
            L('#question').fill('문의 문구 수정 테스트')
            L('#copy').click()
            assert t.evaluate('navigator.clipboard.readText()')=='문의 문구 수정 테스트'
            L('#edit').click()
            L('.doc textarea').first.fill('1차 기획서 제출 기한 1월 4일 10:00\n2차 설계서 제출 기한 1월 12일 10:00')
            L('#go').click()
            expect(L('#error')).to_contain_text('여러 단계')
            assert not errors, errors
            print(f'OK {width}x{height}')
            ctx.close()
        browser.close()
finally:
    proc.terminate();proc.wait(timeout=10)
