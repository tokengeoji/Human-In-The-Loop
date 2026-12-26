"""Second opinion on document type for the evidence chooser. No scores authorize a merge."""
from functools import lru_cache
import re
from .engine import DATE,STAGES,compact
from .rehearsal import TITLES,HARD,PATTERNS
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
# Authored descriptions of deliverable purpose and format. Domain negatives include
# activities that use the same nouns but require different actions.
LEXICON={
 STAGES[0]: '아이디어제안 초안 문서기획 계획서 제안내용 해결아이디어 문제정의 서비스계획 개발배경 아이디어개요 기획단계 대상고객 문제점과해결방안 서비스제안 개념제안 솔루션제시 사업아이템 서비스구상 아이디어를정리한문서 어떤불편을어떻게해결 개발하려는서비스의목표와기대효과 아이디어와실현가능성을설명 사업모델및추진계획',
 STAGES[1]: '화면흐름 정보구조 UI시안 UX플로우 유저플로우 메뉴구조 기능정의서 사용자여정 화면정의서 스토리보드 피그마 Figma 화면구성안 인터페이스설계 화면전환도 화면별동작과이동경로 구성요소와화면배치 버튼을누르면어디로이동 화면사이를오가는순서 앱의화면을그린도면 인터랙션설계 화면의모양과동작 UI디자인',
 STAGES[2]: '프로토타입주소 시연URL 라이브데모 배포URL 서비스접속 접속링크 데모사이트 시범서비스 접속주소 웹앱 실행주소 체험페이지 체험판 구현버전 구동되는앱 동작하는웹서비스 데모링크 페이지링크 테스트버전 심사위원이직접실행해볼수있는주소 설치없이브라우저에서체험할수있는사이트 실제작동하는결과물 서비스를조작해볼수있는링크',
 STAGES[3]: '발표덱 PT자료 프레젠테이션 발표슬라이드쇼 발표자용PPT 본선PPT 피칭자료 발표화면 결선발표 피칭덱 발표용문서 최종PT 프리젠테이션 피치자료 구두발표용PDF 발표본 슬라이드 심사위원앞에서띄울자료 무대에서보여줄장표 발표할때화면에띄울파일 발표에쓰는장표',
 STAGES[4]: '대회등록 출전접수 출전등록 사전접수 참가자등록 선착순모집 참가희망자 참가의향 개인참여 신청접수 참가자접수 참가의사 출전희망 출전신청 참여등록 참가하고싶은분 참가할사람은신청 혼자서출전할분 참가할분은등록 참가자를모집합니다 첫참여를희망하는분',
 '영상': '시연클립 홍보영상 녹화본 녹화파일 동작영상 시연녹화 앱구동영상 영상링크 데모촬영물 서비스소개동영상 유튜브링크 영상URL mp4 시연장면을촬영 조작과정을녹화 사용하는모습을녹화 실제동작하는장면을찍은파일 작동과정을촬영한파일',
 '코드': '프로그램원본 구현소스 원본코드 Github Gitlab 코드압축파일 레포지토리 리포지토리 소스일체 실행스크립트 소스압축본 깃저장소 프로젝트소스 개발소스 소스폴더 파이썬스크립트 git주소 구현한프로그램의원본파일 개발한소스전체를압축 실행에필요한스크립트일체',
 '기타':'신분증 통장사본 서약서 이의신청 설명회 관람신청 멘토링신청 정보동의 증빙심사 팀변경 참가포기 출석신청 접수취소 팀장교체 예측결과 최종보고서 중간보고서 결과보고서 접속계정 테스터모집 시연계정 발표대본 발표참관 발표자명단 발표순서 참가확인증 담당자변경 자료제출 그림파일 원본데이터 수정요청서 아이디어심사 투표참여 설문조사 코드리뷰신청 발표연습 심사신청 운영진모집 이용약관 수상자서류 피드백신청 예선결과 공개동의서',
}

def samples():
    for label,terms in TITLES.items():
        for term in (terms+' '+LEXICON[label]).split():
            for pattern in PATTERNS:
                yield pattern.format(term.lower()),label

@lru_cache(maxsize=1)
def fit():
    model=make_pipeline(TfidfVectorizer(analyzer='char',ngram_range=(1,4),sublinear_tf=True),
                        LogisticRegression(C=12,max_iter=300,random_state=17))
    x,y=zip(*samples())
    with threadpool_limits(limits=1,user_api='blas'):model.fit(x,y)
    return model

def classify(lines):
    if not lines:return []
    texts=[compact(DATE.sub('',s))[:420] for s in lines]
    model=fit()
    p=model.predict_proba(texts)
    return [str(model.classes_[v.argmax()]) if max(v)>=0.42 and text else '기타' for text,v in zip(texts,p)]
