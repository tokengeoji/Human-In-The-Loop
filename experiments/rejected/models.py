"""Explicit setup only. No implicit downloads from the service."""
from pathlib import Path
from hashlib import sha256
import shutil
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[2]/'.models'
REPO='Xenova/multilingual-e5-small'
REVISION='761b726dd34fb83930e26aab4e9ac3899aa1fa78'
FILES={'onnx/model_quantized.onnx':'f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193',
       'tokenizer.json':'0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39'}

def verified(file,expected):
    if not file.exists():return False
    digest=sha256()
    with file.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()==expected

def install():
    ROOT.mkdir(exist_ok=True)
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
