"""Print editable HTML to a text-searchable Korean PDF. Run from any directory."""
from pathlib import Path
import shutil, threading
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from playwright.sync_api import sync_playwright
from pypdf import PdfReader
HERE=Path(__file__).resolve().parent
output=HERE.parent/'proposal.pdf'
handler=partial(SimpleHTTPRequestHandler,directory=str(HERE.parents[1]))
server=ThreadingHTTPServer(('127.0.0.1',0),handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium'))
    t=browser.new_page(viewport={'width':1200,'height':900})
    t.goto(f'http://127.0.0.1:{server.server_port}/submission/proposal_source/index.html')
    t.emulate_media(media='print')
    t.evaluate('document.fonts.ready')
    assert t.evaluate("Array.from(document.images).every(img=>img.complete && img.naturalWidth>0)")
    checks=t.evaluate("""Array.from(document.querySelectorAll('section')).map((s,i)=>{
      const b=s.getBoundingClientRect(),foot=s.querySelector('footer').getBoundingClientRect();
      let boxes=[...s.querySelectorAll('main,main *')].map(e=>{
        const r=e.getBoundingClientRect();
        // Only screenshots use a cropped viewport. Check the whole viewport and
        // ensure the image covers its interior. All prose uses its full geometry.
        if(e.matches('.desktop>img,.phone>img,.dialogshot>img')){
          let view=e.parentElement.getBoundingClientRect();
          if(getComputedStyle(e.parentElement).overflow!=='hidden'||r.left>view.left+2||
             r.top>view.top+2||r.right<view.right-2||r.bottom<view.bottom-2)throw Error('screen crop '+(i+1));
          return view;
        }
        return r;
      });
      return [i+1,Math.round(foot.top-Math.max(...boxes.map(x=>x.bottom))),Math.round(b.right-Math.max(...boxes.map(x=>x.right)))]
    })""")
    print('Page, footer gap, right gap',checks)
    assert all(row[1]>=0 and row[2]>=0 for row in checks),checks
    t.pdf(path=str(output),prefer_css_page_size=True,print_background=True,tagged=True)
    browser.close()
server.shutdown()
doc=PdfReader(output)
assert len(doc.pages)==len(checks)<=20 and output.stat().st_size<20_000_000
text=''.join(page.extract_text() for page in doc.pages)
for term in ['제안 요약','문제 정의 및 근거','핵심 기능','AI 활용 계획','사용자 시나리오','UX/UI 설계 방향','구현 계획','기대 효과 및 검증 계획']:
    assert term.replace(' ','') in ''.join(text.split()),term
assert '\ufffd' not in text
print('PDF',len(doc.pages),output.stat().st_size)
assert not any(0xe000<=ord(char)<=0xf8ff for char in text), 'Private-use glyphs in extracted text'
for term in ('95.2%', '83.7%', '47/54', '30/33','01.23','01.25'):
    assert term in ''.join(text.split()),term
