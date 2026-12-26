"""Explicit setup only. No implicit downloads from the service."""
from pathlib import Path
from hashlib import sha256
import shutil
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]/'.models'/'bge'
REPO='Xenova/bge-reranker-base'
REVISION='280bcc27a84e0b898c251e06fddb25171bd9b101'
FILES={'onnx/model_quantized.onnx':'dd98f3e67837d23210a6b7550c08cced4f61845b940ac45be3565840a10f3244',
       'tokenizer.json':'48564c5c7d3fa64d85d95e65414a542385f88b0f128fd8d4163fd7a57f2be05c'}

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
