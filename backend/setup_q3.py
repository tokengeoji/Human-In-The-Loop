"""Explicit setup only. No implicit downloads from the service."""
from pathlib import Path
from hashlib import sha256
import shutil
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]/'.models'/'q3'
REPO='onnx-community/Qwen3-Reranker-0.6B-ONNX'
REVISION='9995c50e2310679108a55f5ccd16ba8be9f17c20'
FILES={'onnx/model_quantized.onnx':'c9428382bb48bb31e01a6034647c86d6270761781735cafbf6d5cb4a396d0450',
       'tokenizer.json':'aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'}

def verified(file,expected):
    if not file.exists():return False
    digest=sha256()
    with file.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()==expected

def install():
    ROOT.mkdir(parents=True,exist_ok=True)
    for remote,expected in FILES.items():
        file=ROOT/Path(remote).name
        if not verified(file,expected):
            part=file.with_suffix('.part')
            for revision in (REVISION,'main'):
                try:
                    with urlopen(f'https://huggingface.co/{REPO}/resolve/{revision}/{remote}',timeout=120) as src, part.open('wb') as dst:
                        shutil.copyfileobj(src,dst)
                    if verified(part,expected):
                        part.replace(file)
                        break
                except OSError:
                    if revision=='main':raise
                finally:part.unlink(missing_ok=True)
            if not verified(file,expected):raise ValueError('공개 모델 무결성 검사에 실패했습니다.')
        print(file.name,expected)

if __name__=='__main__':install()
