"""Post-hoc diagnostic only. Training lexicon visible. Do not add these rows to test scores."""
from pathlib import Path
import json
from window_snapshot import rehearsal
from window_benchmark import HERE, assess, digest

# Round-robin, one term per family and level. First alias set is in the training vocabulary.
FAMILIES = [
  # source, learned, modified, natural-language paraphrase
  ('기획서','아이디어설명서','아이디어 설명 문서','어떤 문제를 어떻게 풀지 적은 첫 제안'),
  ('설계서','와이어프레임','앱 와이어프레임','메뉴 배치와 이동 경로 초안'),
  ('프로토타입','배포주소','실행 배포 주소','체험할 수 있는 사이트 주소'),
  ('발표자료','피치덱','투자 피치 덱','무대에서 띄울 슬라이드'),
  ('참가 신청','개인등록','신규 개인 등록','혼자 출전할 사람의 등록'),
  ('시연 영상','데모비디오','제품 데모 비디오','사용 과정을 촬영한 파일'),
  ('소스 코드','실행코드','전체 실행 코드','프로그램 원본 압축파일'),
]

def pair(i,level,other):
    family=FAMILIES[i]
    a=FAMILIES[(i+1)%len(FAMILIES)][level] if other else family[0]
    b=family[level]
    text1=a+(' 마감 ' if '신청' in a or '등록' in a else ' 제출 마감 ')+'2027년 2월 15일 10:00'
    text2=b+(' 마감 ' if '등록' in b else ' 제출 마감 ')+'2027년 2월 15일 10:30'
    return {'id':f'X{level}-{i+1}-{int(other)}','label':'separate' if other else 'different',
            'docs':[dict(name='공고',pages=[text1]),dict(name='일정',pages=[text2])],
            'expected':[('공고',1,'2027.02.15 10:00',None),('일정',1,'2027.02.15 10:30',None)],
            'year':2027,'source':'diagnostic'}

def main():
    data={key:[pair(i,level,diff) for i in range(len(FAMILIES)) for diff in [True,False]]
          for level,key in enumerate(['learned','modified','paraphrase'],1)}
    out={'version':digest(Path(__file__)),'families':FAMILIES}
    for key,active in [('ai',True),('rules',False)]:
        out[key]=assess(lambda docs,year:rehearsal.compare(docs,year=year,use_ai=active),data)
        for k,result in out[key].items():print(key,k,result['counts'])
    archive=HERE/'window_diagnostic.json'
    if not archive.exists():
        with archive.open('x',encoding='utf-8') as f:json.dump(out,f,ensure_ascii=False,indent=2)
    else:
        existing=json.loads(archive.read_bytes())
        for key in ['ai','rules']:
            for k in data:
                assert [x['predicted'] for x in out[key][k]['results']]==[x['predicted'] for x in existing[key][k]['results']]

if __name__=='__main__':
    main()
