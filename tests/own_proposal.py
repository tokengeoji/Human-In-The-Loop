"""Case study, not a performance benchmark. The proposal includes an early list of all headings."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright,expect
from bridge_flow import local_app

ROOT=Path(__file__).resolve().parents[1]
with local_app() as url, sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=which('chromium'))
    for width in (1440,390):
        p=b.new_page(locale='ko-KR',viewport={'width':width,'height':960})
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        L=p.locator
        p.goto(url)
        expect(L('.detail')).to_be_visible(timeout=30000)
        L('[data-do=new]').click()
        L('#file').set_input_files(ROOT/'submission/proposal.pdf')
        expect(L('.facts')).to_contain_text('proposal.pdf',timeout=30000)
        L('[data-key=impact]').click()
        L('[data-do=find]').click()
        for page in [2,9,12]:
            expect(L(f'[data-jump="{page}"]')).to_be_visible()
        L('[data-jump="12"]').click()
        L('.choice').filter(has_text='참가 경험자 12명').first.click()
        L('#context').check()
        L('#reason').fill('12쪽에 두 조건과 참가자 수를 제시했다. 모집과 시험은 아직 계획이다.')
        L('[data-do=apply]').click()
        expect(L('.detail .source').first).to_contain_text('12쪽')
        expect(L('.detail .log')).to_contain_text('아직 계획')
        L('[data-do=rules]').first.click()
        L('[data-page="12"]').first.click()
        expect(L('.fulltext')).to_contain_text('참가 경험자 12명')
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors, errors
        p.close()
        print('self-review passed',width)
    b.close()
