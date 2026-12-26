"""Reproducible local end-to-end checks and screenshot export. No external pages."""
from pathlib import Path
import os, shutil, socket, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'screenshots'
OUT.mkdir(exist_ok=True)


def rehearsal(page, snap):
    """Use live replies for every step, including source and year corrections."""
    L=page.locator

    def state(status, instant, labels):
        # A status can persist across multiple requests. The record button is
        # enabled only when the reply for this particular instant is applied.
        expect(L('#keepTrial')).to_be_enabled()
        expect(L('#answer')).to_have_attribute('data-status',status)
        expect(L('#planned')).to_have_value(instant)
        expect(L('#chart .tag:visible')).to_have_text(labels)
        if status in ('unknown','separate'):
            expect(L('#previewQ')).to_be_disabled()
        else:
            expect(L('#previewQ')).to_be_enabled()
        if status in ('unknown','separate','blocked','within'):
            expect(L('#suggest')).to_be_hidden()

    def capture(name):
        page.evaluate('scrollTo(0,0)')
        snap(name,True)

    def vote(choice):
        button=L(f'[data-vote="{choice}"]')
        button.click()
        expect(button).to_have_attribute('aria-pressed','true')
        expect(L('[data-vote][aria-pressed=true]')).to_have_count(1)

    state('blocked','2027-01-24T10:00',['마감 후','접수 전'])
    expect(L('#reason')).to_contain_text('48시간')
    expect(L('#pick option:checked')).to_have_text('최종 발표자료')
    expect(L('.proof blockquote')).to_have_text(
        ['제출 기한: 2027년 1월 23일 10:00','1/25 10:00 ~ 1/27 10:00'])
    expect(L('.proofHead small')).to_have_text(['1쪽 · 14행','1쪽 · 2행'])
    expect(L('.proofBar')).to_contain_text('2027년')
    capture('rehearsal')
    L('.proof summary').first.click()
    expect(L('.proof details p').first).to_contain_text('최종 발표자료')
    L('#previewQ').click()
    draft=L('#question').input_value()
    assert all(v in draft for v in ('48시간','1월 23일','1/25','1/27','KST','3차 프로토타입 제출팀','오프라인 진출자')), draft
    L('#question').fill(' ')
    L('#copy').click()
    expect(L('#copyHint')).to_contain_text('문구')
    L('#question').fill(draft)
    L('#copy').click()
    expect(L('dialog')).not_to_be_visible()
    assert page.evaluate('navigator.clipboard.readText()')==draft
    L('#planned').fill('2027-01-26T09:00')
    state('blocked','2027-01-26T09:00',['마감 후','조건 안'])
    expect(L('#reason')).to_contain_text('48시간')
    L('#pick').select_option(label='1차 기획서')
    state('within','2027-01-04T09:50',['조건 안','조건 안'])
    expect(L('#rawState')).to_have_text('마감 일치')
    expect(L('#reason')).to_contain_text('10분 남았습니다')
    expect(L('#fileRisk')).to_contain_text('기대 효과')
    capture('proposal-timing')
    L('#fileRisk').click()
    expect(L('#detail')).to_contain_text('기대 효과')
    L('#rehearsal').click()
    state('within','2027-01-04T09:50',['조건 안','조건 안'])
    L('#pick').select_option(label='최종 발표자료')
    state('blocked','2027-01-26T09:00',['마감 후','조건 안'])

    # No implicit linkage for the two AGENT:24 notices. Keep both original
    # quotes visible when the participant accepts a suggested time.
    L('[data-case=agent]').click()
    state('unknown','2026-08-02T08:05',['마감 후','조건 안'])
    expect(L('#answer')).to_contain_text('같은 제출물')
    evidence=['제출 규정 (8월 2일(일) 08:00 마감)','8/1 14:00 ~ 8/2 08:10']
    expect(L('.proof blockquote')).to_have_text(evidence)
    capture('unknown')
    # The former one-minute example is now classified automatically. Exercise
    # the original rescoping shortcut on an actually ambiguous case instead.
    L('#desk').click()
    L('#rescope').click()
    expect(L('.doc select')).to_have_count(2)
    L('.doc select').first.select_option(label='1차 기획서')
    page.keyboard.press('Escape')
    L('#rehearsal').click()
    state('unknown','2026-08-02T08:05',['마감 후','조건 안'])
    expect(L('.proof blockquote')).to_have_text(evidence)
    vote('same')
    state('shift','2026-08-02T08:05',['마감 후','조건 안'])
    expect(L('#suggest')).to_contain_text('07:50')
    capture('shift')
    L('#suggest').click()
    state('within','2026-08-02T07:50',['조건 안','조건 안'])
    expect(L('#rawState')).to_have_text('표기 불일치')
    expect(L('.proof blockquote')).to_have_text(evidence)
    capture('within')
    L('#keepTrial').click()
    with page.expect_download() as dl:
        L('#saveSummary').click()
    summary=dl.value.path().read_text()
    assert all(x in summary for x in [*evidence,'2026-08-02 07:50 KST','같은 제출물',
                                      '제출 리허설 기록','표기 조건 안','표기 불일치']),summary
    L('#history').click()
    expect(L('.history')).to_contain_text('2026-08-02 07:50 KST')
    L('#rehearsal').click()
    state('within','2026-08-02T07:50',['조건 안','조건 안'])
    L('#later').click()
    state('boundary','2026-08-02T08:00',['경계 시각','조건 안'])
    expect(L('#reason')).to_contain_text('초 단위')
    vote('defer')
    state('unknown','2026-08-02T08:00',['경계 시각','조건 안'])
    vote('separate')
    state('separate','2026-08-02T08:00',['경계 시각','조건 안'])
    expect(L('#rawState')).to_have_text('비교 해제')
    expect(L('.proof blockquote')).to_have_text(evidence)
    with page.expect_download() as dl:
        L('#saveSummary').click()
    assert '다른 제출물로 지정해 비교 해제' in dl.value.path().read_text()
    assert '현재 단계 우선 검토 0건' in dl.value.path().read_text()
    L('#desk').click()
    expect(L('[data-tab=conflict] b')).to_have_text('0')
    L('#rehearsal').click()
    state('separate','2026-08-02T08:00',['경계 시각','조건 안'])
    L('[data-vote=separate]').click()
    state('unknown','2026-08-02T08:00',['경계 시각','조건 안'])
    expect(L('[data-vote][aria-pressed=true]')).to_have_count(0)

    # Changing examples with a saved decision requires explicit confirmation.
    L('[data-case=minute]').click()
    expect(L('dialog')).to_contain_text('초기화')
    L('#continueCase').click()
    state('shift','2026-09-28T10:00',['경계 시각','마감 후'])
    expect(L('#suggest')).to_contain_text('09:49')
    expect(L('.proof blockquote')).to_have_text(
        ['제출기한 : ~09월 28일 오전 10시','9/14 10:00 ~ 9/28 09:59'])
    capture('minute')
    L('#planned').fill('2026-09-28T09:59')
    state('boundary','2026-09-28T09:59',['조건 안','경계 시각'])
    L('#earlier').click()
    state('within','2026-09-28T09:49',['조건 안','조건 안'])
    expect(L('#rawState')).to_have_text('표기 불일치')
    L('#planned').fill('')
    expect(L('#reason')).to_contain_text('입력')
    expect(L('#previewQ')).to_be_disabled()
    expect(L('#keepTrial')).to_be_disabled()
    expect(L('#chart svg')).to_have_count(0)
    L('#planned').fill('2026-09-28T09:58')
    state('within','2026-09-28T09:58',['조건 안','조건 안'])
    vote('separate')
    state('separate','2026-09-28T09:58',['조건 안','조건 안'])
    L('#planEdit').click()
    expect(L('#referenceYear')).to_have_value('2026')
    L('#referenceYear').fill('2027')
    L('#go').click()
    expect(L('dialog')).not_to_be_visible()
    state('shift','2027-09-28T10:00',['경계 시각','마감 후'])
    expect(L('[data-vote][aria-pressed=true]')).to_have_count(0)
    L('#history').click()
    expect(L('.history')).to_contain_text('리허설 재확인 필요')
    L('#rehearsal').click()
    L('[data-case=hitl]').click()
    L('#continueCase').click()
    state('blocked','2027-01-24T10:00',['마감 후','접수 전'])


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
            def settled(from_plan=False):
                expect(L('dialog')).not_to_be_visible()
                if from_plan:
                    expect(L('#keepTrial')).to_be_enabled()
                    L('#desk').click()
                t.wait_for_selector('#priority')
            def esc():t.keyboard.press('Escape')
            t.goto(base+'/schedule.html')
            t.evaluate('document.fonts.ready')
            rehearsal(t,snap)
            settled(from_plan=True)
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
            L('#go').click();settled(from_plan=True)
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
            L('#useDemo').click();settled(from_plan=True);expect(L('.row')).to_have_count(13)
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
            L('#go').click();settled(from_plan=True)
            expect(L('[data-tab=conflict] b')).to_have_text('1')
            L('.row').first.click();expect(L('#detail')).to_contain_text('09:59')
            expect(L('#detail')).not_to_contain_text('단계 직접 지정')
            L('#edit').click();L('.doc select').first.select_option(label='1차 기획서')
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
            esc()
            L('#new').click()
            L('#referenceYear').fill('2026')
            for body in ['기획서 제출 기한 2027년 1월 4일 10:00','기획서 제출 12/2 10:00 ~ 1/4 10:00']:
                L('#add').click();L('.doc textarea').last.fill(body)
            L('#go').click()
            expect(L('#answer')).to_contain_text('연도가 다릅니다')
            expect(L('#previewQ')).to_be_disabled()
            L('[data-vote=same]').click();expect(L('#answer')).to_have_attribute('data-status','unknown')
            L('#planEdit').click();L('#referenceYear').fill('2027');L('#go').click()
            expect(L('#answer')).to_have_attribute('data-status','within')
            assert not errors, errors
            print(f'OK {width}x{height}')
            ctx.close()
        browser.close()
finally:
    proc.terminate();proc.wait(timeout=10)
