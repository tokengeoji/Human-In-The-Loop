from pathlib import Path
from hashlib import sha256
from io import BytesIO
from json import loads, JSONDecodeError
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pypdf import PdfReader
from .engine import inspect, STAGES, MixedStageError
from .window_api import router,attach_windows

ROOT=Path(__file__).resolve().parents[1]
DEMO=loads((ROOT/'backend/sample.json').read_text(encoding='utf-8'))
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(router)
LIMIT=24_000_000
def reject(reason):
    raise HTTPException(422,detail=reason)

def parse(name,raw,draft=False):
    name=Path(name).name[:150]
    fmt=Path(name).suffix[1:].upper()
    if not raw or len(raw)>LIMIT:reject('빈 파일이거나 파일당 24 MB를 넘었습니다.')
    if fmt=='PDF':
        if not raw.startswith(b'%PDF-'):reject('PDF 파일의 실제 형식을 확인하세요.')
        try:
            pdf=PdfReader(BytesIO(raw))
            if pdf.is_encrypted:reject('암호로 보호된 PDF는 열 수 없습니다. 보호 해제 후 다시 넣어 주세요.')
            if not 0<len(pdf.pages)<=80:reject('1~80쪽 PDF를 사용하세요.')
            pages=[]
            for page in pdf.pages:
                pages.append(page.extract_text() or '')
                if sum(map(len,pages))>120000:reject('파일마다 12만 자까지만 읽습니다.')
        except HTTPException: raise
        except Exception:reject('PDF를 열 수 없습니다. 원본을 PDF로 다시 내보내세요.')
    elif fmt in ('TXT','MD'):
        try:
            if b'\0' in raw or raw.startswith(b'%PDF-'):reject('이 파일은 일반 텍스트가 아닙니다.')
            pages=[raw.decode('utf-8-sig')]
        except UnicodeDecodeError:reject('TXT와 MD는 UTF-8로 저장하세요.')
    else:reject('PDF, TXT, MD 파일만 읽을 수 있습니다.')
    if not any(p.strip() for p in pages):reject('읽을 텍스트가 없습니다. 스캔본은 OCR 처리 후 업로드하세요.')
    if sum(map(len,pages))>120000 or sum(len(p.splitlines()) for p in pages)>3000:
        reject('문서별 12만 자 또는 3천 줄 이내로 나눠 주세요.')
    return dict(name=name,format=fmt,size=len(raw),pages=pages,hash=sha256(raw).hexdigest())

def analyze(documents,draft,target,year=2027):
    if target not in STAGES:reject('지원하지 않는 제출 단계입니다.')
    if not 1<=len(documents)<=8:reject('공고를 1~8개 넣어 주세요.')
    if len({s['name'] for s in documents})!=len(documents):reject('출처 이름을 서로 다르게 지정하세요.')
    try:
        result=inspect(documents,draft,target)
        attach_windows(result,documents,year)
    except MixedStageError as error:
        reject(str(error))
    result['docs']=documents
    result['draft']={k:v for k,v in draft.items() if k!='pages'}|{'count':len(draft['pages'])} if draft else None
    return result

@app.middleware('http')
async def safety(request,call_next):
    if request.method=='POST':
        if not request.headers.get('content-length','').isdigit() or int(request.headers['content-length'])>40_000_000:
            from fastapi.responses import JSONResponse
            return JSONResponse({'detail':'요청 전체는 40 MB 이하로 제한합니다.'},413)
    res=await call_next(request)
    res.headers['Cache-Control']='no-store'
    res.headers['X-Content-Type-Options']='nosniff'
    res.headers['Content-Security-Policy']="default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    return res

@app.get('/api/demo')
def demo():
    pdf=ROOT/'frontend/가상_기획서.pdf'
    return analyze([dict(name=s['name'],pages=[s['text']]) for s in DEMO],parse(pdf.name,pdf.read_bytes(),True),STAGES[0])

@app.get('/api/examples/{code}')
def example(code:str):
    examples=loads((ROOT/'backend/other_examples.json').read_text(encoding='utf-8'))
    if code not in examples:reject('예시를 찾지 못했습니다.')
    item=examples[code]
    return dict(analyze(item['docs'],None,item['target'],item['year']),
                name=item['name'],slug=item['slug'],target=item['target'])

@app.post('/api/analyze')
async def run(request:Request):
    async with request.form(max_files=9,max_fields=5,max_part_size=2_000_000) as form:
        try:
            src=loads(form.get('sources','[]'))
            if not isinstance(src,list) or len(src)>8:raise ValueError
            documents=[]
            for doc in src:
                name=doc['name'].strip()
                pages=doc['pages']
                if not 0<len(name)<=150 or not isinstance(pages,list) or not 1<=len(pages)<=80 or not all(isinstance(p,str) for p in pages):raise ValueError
                if not ''.join(pages).strip() or sum(map(len,pages))>120000 or sum(len(p.splitlines()) for p in pages)>3000:raise ValueError
                manual=doc.get('manual','')
                if manual and manual not in STAGES:reject('출처별 제출 단계를 확인해 주세요.')
                documents.append(dict(name=name,pages=pages,manual=manual))
        except (KeyError,TypeError,AttributeError,ValueError,JSONDecodeError):
            reject('출처 이름과 본문을 모두 입력하세요. 각 문서는 12만 자, 3천 줄 이내여야 합니다.')
        for file in form.getlist('rules'):
            if not hasattr(file,'filename'):reject('공고 파일을 확인하세요.')
            documents.append(await run_in_threadpool(parse,file.filename,await file.read()))
        draft=None
        if file:=form.get('draft'):
            if not hasattr(file,'filename'):reject('제출 파일을 확인하세요.')
            draft=await run_in_threadpool(parse,file.filename,await file.read(),True)
        elif form.get('sample')=='1':
            pdf=ROOT/'frontend/가상_기획서.pdf'
            draft=await run_in_threadpool(parse,pdf.name,pdf.read_bytes(),True)
        year=form.get('year','2027')
        if not isinstance(year,str) or len(year)!=4 or not year.isascii() or not year.isdecimal() or not 2000<=int(year)<=2099:
            reject('마감 기준 연도는 2000~2099 사이로 지정하세요.')
        return await run_in_threadpool(analyze,documents,draft,form.get('target',STAGES[0]),int(year))
@app.post('/api/review')
async def review_pdf(request:Request):
    from .loop import review
    async with request.form(max_files=3,max_fields=2,max_part_size=100_000) as form:
        file=form.get('draft')
        if len(form.multi_items())!=1 or not hasattr(file,'filename') or not file.filename:
            reject('기획서 파일 한 개를 선택하세요.')
        doc=await run_in_threadpool(parse,file.filename,await file.read(),True)
        try:
            return await run_in_threadpool(review,doc)
        except ValueError:
            reject('본문 근거를 검증하지 못했습니다. 텍스트를 선택할 수 있는 문서를 사용하세요.')

@app.post('/api/recover')
async def find_evidence(request:Request):
    from .loop import search_once
    async with request.form(max_files=1,max_fields=2,max_part_size=2000) as form:
        f=form.get('draft')
        question=form.get('question')
        topic=form.get('topic','')
        from .rubric import RUBRIC
        if not isinstance(topic,str) or (topic and topic not in RUBRIC):
            reject('평가 항목을 확인하세요.')
        if not getattr(f,'filename',None) or not isinstance(question,str) or not 1<=len(question.strip())<=200:
            reject('기획서 한 개와 200자 이내 질문을 입력하세요.')
        doc=await run_in_threadpool(parse,f.filename,await f.read(),True)
        return await run_in_threadpool(search_once,doc,question.strip(),topic)

app.mount('/', StaticFiles(directory=ROOT/'frontend',html=True),name='ui')
