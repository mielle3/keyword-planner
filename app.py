# -*- coding: utf-8 -*-
"""
블로그 키워드 플래너 (네이버 블로그용)

실행:  python app.py   ->  브라우저에서 http://127.0.0.1:8765 이 열립니다.

분석 순서
  1. 내가 고른 네이버 블로그 주제(공식 32개 중) + 이달의 시즌 이슈 + 오늘의 이슈 + 내 블로그 유입 검색어로 씨앗 구성
  2. 네이버 자동완성을 2단계로 파고들어 실제 검색 문구를 대량 수집                 (무료, 키 불필요)
  3. 키워드별 수치 측정
       - 네이버 검색광고 키워드도구: 월간 검색수(PC/모바일), 경쟁 정도              (무료, 검색광고 키)
       - NAVER API HUB 블로그 검색: 전체 글 수, 최근 7일 새 글 수, 상위 글          (무료, API HUB 키)
       - NAVER API HUB 지식iN 검색: 질문 수                                        (무료, API HUB 키)
       - NAVER API HUB 검색어 트렌드: 최근 7일 vs 직전 21일 변화율                 (무료, API HUB 키)
       - 카카오 블로그 검색: 다음 블로그 글 수                                      (무료, 카카오 키, 선택)
       - 키가 없으면 자동완성 노출 순위로 수요를 추정
  4. 기회 점수(0~100) = 수요 35% + 상승세 25% + (100-경쟁) 25% + 글감 적합도 15%, 없는 항목은 빼고 비율 재조정
  5. 키워드마다 네이버 블로그 글 기획안(문장)을 작성
"""
import base64
import subprocess
import os
import shutil
import hashlib
import html
import hmac
import json
import math
import random
import re
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
def local_data_dir():
    """이 PC의 기본 저장 위치 (AppData)."""
    if sys.platform.startswith("win"):
        return Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming")) / "KeywordPlanner"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "KeywordPlanner"
    return Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "KeywordPlanner"


def user_data_dir():
    """키·기록 저장 위치. 기본은 이 PC의 AppData.
    집·회사 PC를 같이 쓰려면 구글 드라이브 같은 동기화 폴더를 지정하고, AppData에는 그 위치만 적어 둠(data_location.txt)."""
    if os.environ.get("KEYWORD_PLANNER_DATA"):
        return Path(os.environ["KEYWORD_PLANNER_DATA"])
    loc = local_data_dir() / "data_location.txt"
    try:
        p = Path(loc.read_text(encoding="utf-8").strip())
    except Exception:
        return local_data_dir()
    if not str(p):
        return local_data_dir()
    # 윈도우 시작 때 구글 드라이브가 프로그램보다 늦게 붙으면 공유 폴더가 잠시 없음 →
    # 바로 이 PC 폴더로 넘어가면 두 PC 데이터가 갈라지므로 최대 2분 기다림
    for i in range(120):
        if p.exists():
            return p
        if i == 0:
            print(f"공유 데이터 폴더({p})가 아직 안 보여요. 구글 드라이브가 켜질 때까지 기다리는 중…", flush=True)
        time.sleep(1)
    global SHARED_MISSING
    SHARED_MISSING = str(p)
    return local_data_dir()


SHARED_MISSING = ""  # 공유 폴더를 정해 뒀는데 못 찾아 이 PC 폴더로 켠 경우 그 경로


def gdrive_dir():
    """이 PC의 구글 드라이브 '내 드라이브' 폴더 (Google Drive for desktop)."""
    names = ("내 드라이브", "My Drive")
    cands = []
    if os.name == "nt":
        import string
        cands += [Path(f"{L}:\\") / n for L in string.ascii_uppercase[2:] for n in names]
    home = Path.home()
    cands += [home / n for n in names] + [home / "Google Drive" / n for n in names] + [home / "Google Drive"]
    try:
        for d in (home / "Library" / "CloudStorage").glob("GoogleDrive-*"):
            cands += [d / n for n in names]
    except Exception:
        pass
    for c in cands:
        try:
            if c.is_dir():
                return c
        except Exception:
            pass
    return None


DATA = user_data_dir()
HISTORY = DATA / "history"
CONFIG_PATH = DATA / "config.json"
SAVED_PATH = DATA / "saved.json"
USAGE_PATH = DATA / "usage.json"
PREEMPT_PATH = DATA / "preempt.json"
EVERGREEN_CHECK_PATH = DATA / "evergreen_check.json"
import writer as _writer  # AI 글쓰기 (작가 지침·블로그 기억·초안 보관·docx)
WRITER = _writer.Store(DATA)
KST = timezone(timedelta(hours=9))
APP_VERSION = "2026.11.21-368"  # 화면 파일을 바꿀 때마다 올림 (예전 창·브라우저 캐시와 구분)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"

DEFAULT_CONFIG = {
    "naver_client_id": "", "naver_client_secret": "",
    "searchad_api_key": "", "searchad_secret": "", "searchad_customer_id": "", "kakao_rest_key": "",
    "topics": [], "include_issues": True, "my_keywords": [],
    "site": {"name": "", "url": "", "offers": []}, "site_boost": True, "site_tools": [],
    "watchlist": ["악동뮤지션", "아이유", "임영웅", "성시경", "데이식스"],
    "scale": "보통", "use_signal_bz": True, "port": 8765,
    "anthropic_api_key": "", "gemini_api_key": "", "ai_provider": "antigravity", "agy_path": "", "agy_model": "", "ai_web_check": True, "gemini_model": "", "claude_code_path": "", "gemini_cli_path": "",
    "blog_id": "", "dislikes": [], "auto_refresh_hours": 4, "auto_draft_per_day": 0, "morning_drafts": True, "morning_time": "06:40",
    # 워드프레스 자동 올리기(호규상 12/15 "플래너에서 워드프래스에 지정 카테고리에 태그와 함께 저장", "처음부터 공개 발행, 사이트명 맞음")
    "wp_site": "https://booknstudy.com", "wp_user": "", "wp_app_pw": "", "wp_status": "publish", "wp_auto": True,
}
# 수집 규모: 씨앗당 2단계 확장 수, 분석할 키워드 총량
SCALES = {"빠름": {"depth2": 1, "budget": 120}, "보통": {"depth2": 3, "budget": 240}, "정밀": {"depth2": 5, "budget": 420}}
DAILY_LIMITS = {"search": 25000, "trend": None, "searchad": None}

# ------------------------------------------------------------------ 네이버 블로그 공식 주제 (4그룹 32개)
# 씨앗 키워드: {m}=이번 달, {s}=계절, {y}=올해
TOPIC_GROUPS = {
    "엔터테인먼트·예술": {
        "문학·책": ["책 추천", "베스트셀러", "{s} 책 추천"],
        "영화": ["{m}월 개봉 영화", "넷플릭스 영화 추천", "영화 추천"],
        "미술·디자인": ["전시회 추천", "그림 그리기", "디자인 툴"],
        "공연·전시": ["{m}월 전시회", "뮤지컬", "{m}월 축제"],
        "음악": ["{s} 노래 추천", "플레이리스트", "콘서트 일정"],
        "드라마": ["드라마 추천", "드라마 촬영지", "{m}월 드라마"],
        "스타·연예인": ["아이돌 컴백", "연예인 패션", "{m}월 컴백"],
        "만화·애니": ["애니 추천", "웹툰 추천", "애니 극장판"],
        "방송": ["예능 추천", "방송 맛집", "예능 촬영지"],
    },
    "생활·노하우·쇼핑": {
        "일상·생각": ["{m}월 할일", "생활꿀팁", "다이소 추천템"],
        "육아·결혼": ["아이랑 가볼만한곳", "이유식", "결혼 준비"],
        "반려동물": ["강아지 간식", "고양이 용품", "강아지 산책"],
        "좋은글·이미지": ["좋은 글귀", "{m}월 인사말", "{s} 감성 문구"],
        "패션·미용": ["{s} 코디", "{s} 스킨케어", "{s} 네일"],
        "인테리어·DIY": ["{s} 인테리어", "원룸 인테리어", "정리수납"],
        "요리·레시피": ["{s} 제철 음식", "집밥 레시피", "에어프라이어 요리"],
        "상품리뷰": ["{s} 가전 추천", "다이소 신상", "올리브영 추천"],
        "원예·재배": ["식물 키우기", "베란다 텃밭", "{s} 꽃"],
    },
    "취미·여가·여행": {
        "게임": ["모바일 게임 추천", "스팀 게임 추천", "닌텐도 스위치 게임"],
        "스포츠": ["러닝", "골프", "{s} 운동"],
        "사진": ["아이폰 사진", "카메라 추천", "{s} 출사"],
        "자동차": ["신차 출시", "자동차 보험", "중고차"],
        "취미": ["취미 추천", "뜨개질", "원데이클래스"],
        "국내여행": ["{m}월 국내여행", "당일치기 여행", "{s} 여행지"],
        "세계여행": ["{m}월 해외여행", "일본 여행", "동남아 여행"],
        "맛집": ["{s} 맛집", "데이트 맛집", "서울 맛집"],
    },
    "지식·동향": {
        "IT·컴퓨터": ["노트북 추천", "아이폰 꿀팁", "AI 활용"],
        "사회·정치": ["{y} 달라지는 제도", "생활 법률", "{m}월 지원금"],
        "건강·의학": ["{s} 건강관리", "영양제 추천", "다이어트 식단"],
        "비즈니스·경제": ["적금 추천", "{y} 연말정산", "재테크", "금리 전망", "창업 아이템", "{m}월 신제품"],
        "국제·글로벌": ["환율", "해외 직구", "해외여행 물가", "{y} 글로벌 트렌드"],
        "어학·외국어": ["영어 공부", "일본어 공부", "토익"],
        "교육·학문": ["초등 공부법", "자격증 추천", "공부법"],
    },
}
TOPICS = {t: seeds for g in TOPIC_GROUPS.values() for t, seeds in g.items()}
# '새 글' 창에서 키워드만 받아 검색 데이터를 모을 때(enrich) 사용자가 고른 것은 그대로 둠.
# (2026-11-30: img_format·lead_style이 이 목록에 없어 새 글 창의 '이미지 포맷'·'대표 그림'이 버려지고 있었음)
ENRICH_KEEP = ("user_note", "concept_plan", "target_id", "style", "index_topic", "index_request", "event", "img_format", "lead_style")
# 한 번에 고르는 추천 묶음
TOPIC_PRESETS = [
    {"name": "공연·여행 (떠나셈 맞춤)", "topics": ["공연·전시", "음악", "국내여행", "세계여행"]},
    {"name": "여행·맛집", "topics": ["국내여행", "세계여행", "맛집", "요리·레시피"]},
    {"name": "육아·교육", "topics": ["육아·결혼", "교육·학문", "요리·레시피", "건강·의학"]},
    {"name": "문화·엔터", "topics": ["영화", "드라마", "공연·전시", "음악", "스타·연예인"]},
    {"name": "리뷰·쇼핑", "topics": ["상품리뷰", "IT·컴퓨터", "패션·미용", "인테리어·DIY"]},
    {"name": "사회·문화", "topics": ["교육·학문", "문학·책", "미술·디자인", "공연·전시"]},
    {"name": "경제·국제", "topics": ["비즈니스·경제", "국제·글로벌", "IT·컴퓨터", "상품리뷰"]},
    {"name": "생활·재테크", "topics": ["일상·생각", "비즈니스·경제", "건강·의학", "인테리어·DIY"]},
]
TOPIC_GROUP_OF = {t: g for g, ts in TOPIC_GROUPS.items() for t in ts}
ISSUE_TOPIC = "오늘의 이슈"
CIVIC_TOPIC = "생활 제도 일정"
NEWS_TOPIC = "분야별 뉴스 이슈"  # 예전 기록 호환용


def news_topic(label):
    return f"{label} 뉴스"


NEWS_HINTS = {"사회": ["신청", "지원금", "대상", "자격", "방법", "정리", "뜻", "기간"],
              "생활·제도": ["신청", "기간", "대상", "마감", "조회", "방법", "계산"],
              "문화": ["전시", "예매", "일정", "기간", "가격", "후기", "위치", "관람"],
              "경제": ["전망", "금리", "가격", "계산", "신청", "조회", "정리"],
              "국제": ["환율", "여행", "전망", "정리", "뜻", "영향"],
              "IT·과학": ["출시", "가격", "사용법", "비교", "후기", "설정"],
              "연예": ["출연", "방송", "일정", "공개", "회차", "시청"],
              "건강": ["증상", "효과", "방법", "예방", "음식", "시기"],
              "스포츠": ["일정", "중계", "순위", "예매", "결과", "명단"]}
# (구글 뉴스 섹션 코드 또는 "q:검색어", 분야 이름). 같은 분야 이름은 합쳐서 보여 줌
NEWS_SECTIONS = [("BUSINESS", "경제"), ("WORLD", "국제"),
                 ("q:교육 OR 복지 OR 환경 OR 저출생 OR 기후 OR 고령화 OR 청년 OR 육아 OR 지원금 when:2d", "사회"),
                 ("NATION", "사회"),
                 ("q:전시 OR 공연 OR 박물관 OR 미술관 OR 문화재 OR 출간 OR 신간 OR 국립극장 OR 축제 when:2d", "문화"),
                 ("q:신청 마감 OR 신청 기간 OR 고지서 OR 세액공제 OR 바우처 OR 환급 OR 지원금 신청 when:3d", "생활·제도"),
                 ("TECHNOLOGY", "IT·과학"), ("ENTERTAINMENT", "연예"), ("HEALTH", "건강"), ("SPORTS", "스포츠")]
MINE_TOPIC = "내 블로그 유입어"
# 고단가 중점 분야(호규상 2026-12-03 "키워드 중점 키워드를 항상 우선 순위에 넣을 것" · 분야·글감 예시는 호규상이 준 표 그대로)
# words: 이 낱말이 든 키워드는 어느 주제에서 나왔든 '중점'으로 표시하고 순위 맨 앞에 둠 · seeds: 고른 주제와 상관없이 늘 모으는 씨앗(하루 분야당 2개씩 돌아가며)
FOCUS_TOPIC = "고단가 중점"
FOCUS = {
    "금융·보험·재테크": {"words": ["대출 한도", "대출 금리", "대출금리", "금리 비교", "연말정산", "절세", "퇴직연금", "IRP", "irp", "ISA", "isa", "실손", "자동차보험", "보험 갱신"],
                    "seeds": ["대출 한도 금리 비교", "연말정산 절세 방법", "퇴직연금 IRP", "ISA 계좌", "실손보험 갱신", "자동차보험 갱신"]},
    "법률·세무·노무": {"words": ["상속", "증여", "전세보증금", "보증금 반환", "부당해고", "실업급여"],
                  "seeds": ["상속 절차", "증여 절차", "전세보증금 반환", "부당해고", "실업급여 수급 조건"]},
    "자동차·부동산·인테리어": {"words": ["신차 구매", "중고차 구매", "자동차 리스", "장기렌트", "이사 견적", "이사견적", "청소 견적", "샷시", "욕실 리모델링"],
                      "seeds": ["신차 구매 조건", "중고차 구매", "자동차 리스", "장기렌트", "이사 청소 견적", "샷시 교체", "욕실 리모델링"]},
    "IT·가전·통신": {"words": ["인터넷 가입", "인터넷 TV", "인터넷 tv", "가입 사은품", "휴대폰 성지", "폰 성지", "자급제", "요금제", "노트북 스펙", "가전 스펙"],
                 "seeds": ["인터넷 TV 신규 가입 사은품", "휴대폰 성지", "자급제 요금제", "노트북 스펙 비교", "가전 스펙 비교"]},
    "창업·교육·자격증": {"words": ["정부지원금", "소상공인 정책자금", "정책자금", "국가기술자격증", "자격증 시험 일정", "자격증 준비", "온라인 강의", "어학", "국비지원"],
                   "seeds": ["소상공인 정책자금", "정부지원금 창업", "국가기술자격증 시험 일정", "자격증 준비법", "온라인 강의 국비지원", "어학 공부"]},
}
# 호규상 12/3 "겹치는 것 빼기"(허브 7a74084): naver blog 제외 주제(의료·법률 중 파산류)와 겹치는 '병원·의료·시술' 분야 전체와 개인회생은 뺌.
# 대출·보험 키워드는 남기되 상품 추천·홍보 없이 제도 설명으로만(기획안에 FLAG_TEXT["noad"] 한 줄)
FOCUS_NOAD = ["대출", "금리 비교", "실손", "자동차보험", "보험 갱신"]
FOCUS_BONUS = 15  # 중점 분야 키워드 가산점(점수 표시용) — 순위는 점수와 별개로 중점 키워드를 늘 앞에 둠


def focus_of(kw):
    """키워드가 고단가 중점 분야(호규상 12/3 표)에 들면 분야 이름, 아니면 ''."""
    t = kw or ""
    for name, f in FOCUS.items():
        if any(w in t for w in f["words"]):
            return name
    return ""

# 시즌 씨앗을 주제에 연결하기 위한 별칭
LIFE, TREND, FOOD, TRAVEL, KIDS, HEALTH = "일상·생각", "일상·생각", "요리·레시피", "국내여행", "육아·결혼", "건강·의학"
BEAUTY, MONEY, HOME, CULTURE, IT = "패션·미용", "비즈니스·경제", "인테리어·DIY", "공연·전시", "IT·컴퓨터"
SEASON_EXTRA = {KIDS: ["교육·학문"], IT: ["상품리뷰"], HOME: ["일상·생각"], CULTURE: ["영화"]}

SEASON_SEEDS = {
    1: [("신년 계획", [LIFE], None), ("신년운세", [TREND], None), ("연말정산", [MONEY], None),
        ("겨울방학", [KIDS], None), ("스키장", [TRAVEL], None), ("방어", [FOOD], None), ("딸기 디저트", [FOOD], None),
        ("설날 선물", [LIFE, MONEY], None), ("겨울 가습기", [HOME, IT], None), ("독감", [HEALTH], None)],
    2: [("졸업식", [KIDS, LIFE], None), ("발렌타인데이", [TREND, FOOD], (2, 14)), ("입학 준비물", [KIDS], None),
        ("봄 신상", [BEAUTY], None), ("정월대보름", [FOOD, TREND], None), ("설날", [LIFE, TRAVEL], None),
        ("연말정산 환급", [MONEY], None), ("봄맞이 대청소", [HOME], None)],
    3: [("입학", [KIDS], None), ("화이트데이", [TREND, FOOD], (3, 14)), ("봄 대청소", [HOME], None),
        ("미세먼지", [HEALTH, IT], None), ("벚꽃 개화", [TRAVEL, CULTURE], None), ("봄 코디", [BEAUTY], None),
        ("봄동", [FOOD], None), ("공기청정기", [IT, HOME], None)],
    4: [("벚꽃 명소", [TRAVEL], None), ("피크닉", [LIFE, FOOD], None), ("캠핑", [TRAVEL, CULTURE], None),
        ("환절기 비염", [HEALTH], None), ("중간고사", [KIDS], None), ("봄 나물", [FOOD], None), ("자외선 차단제", [BEAUTY], None)],
    5: [("어린이날", [KIDS, TRAVEL], (5, 5)), ("어버이날", [LIFE], (5, 8)), ("스승의날", [KIDS], (5, 15)),
        ("종합소득세", [MONEY], None), ("가정의달 선물", [LIFE, MONEY], None), ("부처님오신날", [CULTURE, TRAVEL], None),
        ("장미축제", [CULTURE], None), ("여름 다이어트", [HEALTH], None)],
    6: [("현충일", [LIFE], (6, 6)), ("장마", [HOME, LIFE], None), ("여름휴가", [TRAVEL], None),
        ("에어컨 청소", [HOME, IT], None), ("제습기", [IT, HOME], None), ("여름 다이어트", [HEALTH], None),
        ("여름 코디", [BEAUTY], None), ("콩국수", [FOOD], None)],
    7: [("워터파크", [TRAVEL, KIDS], None), ("복날", [FOOD, HEALTH], None), ("여름방학", [KIDS], None),
        ("폭염", [HEALTH, LIFE], None), ("전기요금", [MONEY, HOME], None), ("휴가 준비물", [TRAVEL, LIFE], None),
        ("빙수", [FOOD], None), ("선풍기", [IT], None)],
    8: [("광복절", [LIFE, CULTURE], (8, 15)), ("말복", [FOOD], None), ("개학 준비물", [KIDS], None),
        ("여름 세일", [BEAUTY, IT], None), ("늦여름 휴가", [TRAVEL], None), ("추석 선물", [LIFE, MONEY], None)],
    9: [("추석", [LIFE, TRAVEL, FOOD], None), ("추석 선물세트", [LIFE, MONEY], None), ("가을 나들이", [TRAVEL, KIDS], None),
        ("환절기 비염", [HEALTH], None), ("가을 코디", [BEAUTY], None), ("전어", [FOOD], None), ("가을 캠핑", [TRAVEL, CULTURE], None)],
    10: [("단풍", [TRAVEL], None), ("할로윈", [TREND, KIDS], (10, 31)), ("가을 축제", [CULTURE], None),
         ("한글날", [KIDS, CULTURE], (10, 9)), ("독감 예방접종", [HEALTH, KIDS], None), ("트렌치코트", [BEAUTY], None),
         ("대하", [FOOD], None), ("가을 이불", [HOME], None)],
    11: [("수능", [KIDS, TREND], None), ("수능 선물", [LIFE], None), ("빼빼로데이", [TREND, FOOD], (11, 11)),
         ("김장", [HOME, FOOD], None), ("블랙프라이데이", [IT, BEAUTY], None), ("패딩", [BEAUTY], None),
         ("연말정산", [MONEY], None), ("독감 예방접종", [HEALTH, KIDS], None), ("가습기", [HOME, IT], None),
         ("늦가을 단풍", [TRAVEL], None), ("크리스마스 선물", [LIFE, KIDS], None), ("귤", [FOOD], None),
         ("송년회", [FOOD, LIFE], None), ("크리스마스 트리", [HOME, CULTURE], None)],
    12: [("크리스마스", [CULTURE, TRAVEL, FOOD], (12, 25)), ("크리스마스 선물", [LIFE, KIDS], (12, 25)),
         ("송년회", [FOOD, LIFE], None), ("연말정산", [MONEY], None), ("겨울방학", [KIDS], None),
         ("동지 팥죽", [FOOD], (12, 22)), ("해돋이 명소", [TRAVEL], (12, 31)), ("신년 다이어리", [LIFE], None),
         ("겨울 스킨케어", [BEAUTY], None), ("난방비", [MONEY, HOME], None), ("연말 결산", [TREND], None)],
}

INTENTS = [
    (("티켓팅", "예매", "선예매", "일반예매", "티켓 오픈", "티켓오픈", "예매처", "예매 방법", "예매일정", "좌석", "좌석배치도", "취켓팅"),
     ["{q} 일정·가격·좌석 총정리 (+성공 팁)", "{q} 성공하려면 미리 준비할 것"],
     ["예매 일정", "좌석·가격 정리", "티켓팅 성공 팁", "예매 바로가기"], True),
    (("콘서트", "내한", "팬미팅", "페스티벌", "라인업", "투어", "앵콜", "공연 일정", "셋리스트"),
     ["{q} 일정·장소·예매 정보 한 번에 정리", "{q}, 가기 전에 알아둘 모든 것"],
     ["공연 일정과 장소", "예매 일정·가격", "관람 팁·셋리스트"], True),
    (("출시일", "출시", "사전예약", "사전 예약", "개봉", "개봉일", "개봉 예정", "공개일", "공개 예정", "오픈일", "얼리버드"),
     ["{q} 언제? 일정·가격 미리 정리", "{q} 미리 보기, 놓치지 않으려면"],
     ["언제 나오나", "가격·혜택 정리", "미리 준비할 것"], True),
    (("시기", "언제", "날짜", "일정", "기간", "디데이", "시간표", "마감"),
     ["{q}, {y}년 기준으로 정리했어요", "{q} 헷갈린다면 이 글 하나로 끝"],
     ["{y}년 일정", "놓치기 쉬운 포인트", "미리 준비하면 좋은 것"], True),
    (("레시피", "만들기", "만드는법", "황금레시피", "양념", "끓이는법"),
     ["{q} 실패 없이 따라 하는 법", "{q} 직접 해보니 이 비율이 정답"],
     ["재료 준비", "순서대로 따라 하기", "맛있게 만드는 팁"], False),
    (("가볼만한곳", "갈만한곳", "명소", "여행지", "여행지 추천", "핫플", "맛집", "장소", "장소 추천", "숙소", "카페"),
     ["{q} BEST 5 직접 골라봤어요", "{q}, 실패 없는 곳만 모았어요"],
     ["고른 기준", "추천 리스트", "가기 전 알아둘 점"], False),
    (("추천", "베스트", "순위", "인기"),
     ["{q} BEST 5, 직접 비교해서 골랐어요", "{q} 고민이라면 이것부터 보세요"],
     ["고르는 기준", "추천 리스트", "사기 전 체크할 점"], False),
    (("블랙프라이데이", "세일", "할인", "특가", "쿠폰"),
     ["{q} 할인 품목·일정 총정리", "{q} 놓치면 아쉬운 꿀템 정리"],
     ["언제·어디서 하나", "할인 폭 큰 품목", "싸게 사는 요령"], True),
    (("가격", "비용", "최저가", "얼마", "가격표", "예상가격", "대여", "렌탈"),
     ["{q} 얼마일까? {y} 최신 정리", "{q} 아끼는 방법까지 총정리"],
     ["가격 정리", "할인 받는 법", "구매 전 체크"], True),
    (("후기", "리뷰", "솔직", "장단점"),
     ["{q} 솔직하게 써봤어요 (장단점)", "{q}, 사기 전에 꼭 보세요"],
     ["써보게 된 이유", "좋았던 점·아쉬운 점", "이런 분께 추천"], False),
    (("오류", "안됨", "안 됨", "안옴", "안 옴", "먹통", "오류코드", "인식 안", "연결 안", "해결"),
     ["{q} 원인과 해결 방법, 이것부터 확인하세요", "{q}일 때 바로 해볼 수 있는 방법 정리"],
     ["증상별로 먼저 확인할 것", "해결 방법 단계별 정리", "그래도 안 될 때(고객센터·문의)"], False),
    (("취소", "환불", "해지", "탈퇴", "취소 수수료", "환불 수수료", "환불규정", "주문취소", "취소표"),
     ["{q}, 조건과 기간 한 번에 정리", "{q} 방법과 수수료·처리 기간 총정리"],
     ["가능한 경우와 안 되는 경우", "단계별 방법", "수수료·처리 기간"], False),
    (("고객센터", "전화번호", "상담원", "상담원 연결"),
     ["{q} 운영시간과 상담원 연결 순서", "{q} 연결 전에 준비할 것 정리"],
     ["운영시간·연결 순서", "전화 말고 빠른 방법(채팅·앱)", "자주 묻는 문의"], False),
    (("재발급", "복구", "분실", "분실신고", "찾기"),
     ["{q} 방법과 준비물 정리", "{q} 처음부터 끝까지 따라 하기"],
     ["먼저 확인할 것", "단계별 방법", "준비물·주의사항"], False),
    (("투표", "문자투표", "재방송", "방청", "방청 신청", "다시보기", "최종순위", "우승자"),
     ["{q} 방법과 일정 한 번에 정리", "{q}, 놓치지 않게 정리했어요"],
     ["일정·기간", "참여(시청) 방법", "결과·다음 회차"], True),
    (("신청", "조회", "신청방법", "자격", "대상", "계산", "환급", "모의계산"),
     ["{q} 이렇게 하면 쉬워요", "{q} 단계별로 정리했어요"],
     ["대상·자격 확인", "단계별 방법", "놓치기 쉬운 점"], True),
    (("방법", "하는법", "꿀팁", "보관법", "보관", "세탁", "관리", "청소", "정리", "루틴"),
     ["{q} 이렇게 하면 쉬워요", "{q}, 해보니 이게 제일 편했어요"],
     ["먼저 알아둘 것", "단계별 방법", "자주 하는 실수"], False),
    (("선물", "세트", "키트", "포장"),
     ["{q} 받는 사람이 좋아한 리스트", "{q} 고민 끝! 가격대별 추천"],
     ["가격대별 추천", "센스 있는 고르는 법", "포장·전달 팁"], False),
    (("준비물", "체크리스트", "리스트", "필수템"),
     ["{q} 빠짐없이 체크리스트", "{q}, 이것만 챙기면 돼요"],
     ["꼭 필요한 것", "있으면 좋은 것", "미리 사두면 좋은 시기"], False),
    (("비교", "차이", "vs"),
     ["{q} 비교해봤어요", "{q}, 나한테 맞는 건?"],
     ["비교 기준", "항목별 차이", "상황별 선택"], False),
    (("옷차림", "코디", "룩", "아우터", "패딩"),
     ["{q}, 요즘 날씨에 딱 맞게", "{q} 실패 없는 조합 모음"],
     ["날씨·기온 체크", "추천 조합", "포인트 아이템"], False),
]
DEFAULT_INTENT = (["{q} 알아두면 좋은 정보 총정리", "요즘 많이 찾는 {q}, 핵심만 정리"],
                  ["요즘 왜 많이 찾을까", "핵심 정리", "알아두면 좋은 팁"], False)
PRODUCT_INTENT = (["{q} 사기 전에 꼭 볼 장단점 정리", "{q} 직접 써보고 느낀 점"],
                  ["왜 필요할까", "고를 때 볼 것", "장단점 정리"], False)
PRODUCT_CATS = {"IT·컴퓨터", "상품리뷰", "인테리어·DIY", "패션·미용", "반려동물", "자동차", "사진"}

# 검색 의도별 기획 문장 재료: (독자, 담을 내용, 도입부에서 약속할 것)
INTENT_INFO = {
    "티켓팅": ("예매를 준비하는 사람", "예매 일정과 좌석·가격, 티켓팅 성공 팁", "예매 일정부터 성공 팁"),
    "콘서트": ("공연을 보러 가려는 사람", "공연 일정과 장소, 예매 방법, 관람 팁", "일정·장소·예매 정보"),
    "출시일": ("나오기 전에 미리 알아보는 사람", "공개·출시 일정과 가격·혜택, 미리 준비할 것", "일정과 가격"),
    "시기": ("정확한 날짜와 시기를 확인하려는 사람", "올해 정확한 일정과 언제부터 준비하면 좋은지", "일정과 준비 시점"),
    "레시피": ("직접 만들어 보려는 사람", "재료와 분량, 순서, 실패하지 않는 팁", "재료부터 꿀팁"),
    "가볼만한곳": ("갈 곳을 고르는 사람", "장소별 특징과 위치·운영 정보, 방문 팁", "추천 장소와 방문 팁"),
    "추천": ("무엇을 고를지 비교 중인 사람", "고르는 기준과 추천 목록, 각각의 장단점", "고르는 기준과 추천 목록"),
    "블랙프라이데이": ("할인 기간에 싸게 사려는 사람", "행사 일정과 할인 폭이 큰 품목, 싸게 사는 요령", "일정과 할인 품목"),
    "가격": ("가격과 비용을 미리 알아보는 사람", "가격대와 비용 구성, 아끼는 방법", "가격과 아끼는 방법"),
    "후기": ("사기 전에 실제 사용 경험을 확인하려는 사람", "직접 써본 경험과 좋았던 점·아쉬운 점", "솔직한 장단점"),
    "오류": ("지금 오류로 불편을 겪고 있는 사람", "증상별 원인과 바로 해볼 수 있는 해결 방법", "원인과 해결 방법"),
    "취소": ("취소·환불을 하려는 사람", "가능 조건과 방법, 수수료와 처리 기간", "가능 조건과 처리 기간"),
    "고객센터": ("문의할 곳을 찾는 사람", "운영시간과 연결 순서, 전화보다 빠른 방법", "운영시간과 연결 방법"),
    "재발급": ("다시 발급·복구해야 하는 사람", "준비물과 단계별 방법, 주의할 점", "준비물과 방법"),
    "투표": ("방송에 참여하거나 결과를 확인하려는 사람", "참여 방법과 일정, 결과", "방법과 일정"),
    "신청": ("신청이나 조회를 해야 하는 사람", "대상과 자격, 신청 순서, 놓치기 쉬운 점", "대상 확인부터 신청 방법"),
    "방법": ("방법을 따라 해 보려는 사람", "단계별 방법과 자주 하는 실수", "방법과 주의할 점"),
    "선물": ("선물을 고르는 사람", "가격대별 추천과 센스 있게 고르는 요령", "가격대별 추천"),
    "준비물": ("빠뜨리지 않고 준비하려는 사람", "꼭 필요한 것과 있으면 좋은 것을 나눈 체크리스트", "체크리스트"),
    "비교": ("무엇을 고를지 고민하는 사람", "항목별 차이와 상황별 추천", "차이점과 선택 기준"),
    "옷차림": ("날씨에 맞는 옷을 고르는 사람", "기온별 추천 조합과 포인트 아이템", "코디 조합"),
}
DEFAULT_INFO = ("'{kw}'에 대해 알아보는 사람", "꼭 알아야 할 핵심 정보와 알아두면 좋은 팁", "핵심 정보와 팁")
PRODUCT_INFO = ("구매를 고민하는 사람", "고르는 기준과 장단점, 사기 전 확인할 점", "고르는 기준과 장단점")
TREND_INFO = ("화제가 된 이유가 궁금한 사람", "무슨 일인지, 왜 화제인지, 알아두면 좋은 점", "핵심 내용")

# 뉴스에서 출발한 글: (독자, 담을 내용, 약속, 제목 틀, 소제목)
NEWS_BRIEF = {
    "문화": ("이번 주말 볼거리·갈 곳을 찾는 사람", "어떤 행사·작품인지, 볼거리와 의미, 일정·장소·예매 방법", "일정·장소·예매 방법",
           ["{q} 일정·장소·예매 총정리", "{q} 가기 전 꼭 알아둘 볼거리", "{y} {q} 관람 팁, 직접 정리했어요"],
           ["어떤 행사·작품인가", "볼거리와 의미", "일정·장소·예매", "함께 가 볼 곳"]),
    "경제": ("내 돈과 일에 어떤 영향이 있는지 궁금한 사람", "무슨 일인지, 왜 중요한지, 내 지갑에 미치는 영향", "핵심 내용과 내 지갑에 미치는 영향",
           ["{q} 무슨 일? 핵심만 쉽게 정리", "{q}, 내 지갑에는 어떤 영향이 있을까", "{y} {q} 알아둘 점 총정리"],
           ["무슨 일이 있었나", "왜 중요한가", "내 지갑에 미치는 영향", "지금 해 둘 일"]),
    "국제": ("해외 소식이 내 생활에 어떤 영향을 주는지 궁금한 사람", "무슨 일인지, 배경, 우리나라와 내 생활에 미치는 영향", "배경과 우리에게 미치는 영향",
           ["{q} 무슨 일? 배경부터 쉽게 정리", "{q}, 우리 생활에는 어떤 영향이 있을까", "{y} {q} 정리"],
           ["무슨 일이 있었나", "배경 한 번에 이해하기", "우리나라·내 생활에 미치는 영향", "더 알아볼 곳"]),
    "_": ("뉴스를 보고 내 생활에 어떤 영향이 있는지 궁금한 사람", "무슨 일인지, 왜 중요한지, 내 생활에 미치는 영향", "핵심 내용과 내 생활에 미치는 영향",
          ["{q} 무슨 일? 핵심만 쉽게 정리", "{q}, 우리 생활에 어떤 영향이 있을까", "{y} {q} 알아둘 점 총정리"],
          ["무슨 일이 있었나", "왜 중요한가", "내 생활에 미치는 영향", "더 알아볼 곳"]),
}


def news_brief_of(section):
    return NEWS_BRIEF.get(section) or NEWS_BRIEF["_"]

# 주제별로 잘 맞는 연관어 (후보 중 이 단어가 들어간 것을 우선)
GENERIC_HINTS = ["추천", "방법", "후기", "정리", "비교"]
CAT_HINTS = {
    "문학·책": ["추천", "베스트셀러", "줄거리", "후기", "리스트"], "영화": ["추천", "개봉", "후기", "결말", "쿠키"],
    "미술·디자인": ["전시", "그리기", "추천", "툴", "강좌"], "공연·전시": ["일정", "예매", "전시", "추천", "축제"],
    "음악": ["추천", "플레이리스트", "콘서트", "가사", "일정"], "드라마": ["추천", "촬영지", "결말", "출연진", "ost"],
    "스타·연예인": ["컴백", "패션", "프로필", "일정", "콘서트"], "만화·애니": ["추천", "극장판", "순위", "결말"],
    "방송": ["촬영지", "맛집", "추천", "출연진", "재방송"],
    "일상·생각": ["꿀팁", "추천", "방법", "선물", "준비"], "육아·결혼": ["아이", "아기", "개월", "준비", "추천", "유아"],
    "반려동물": ["강아지", "고양이", "추천", "간식", "방법"], "좋은글·이미지": ["글귀", "문구", "인사말", "명언", "모음"],
    "패션·미용": ["코디", "네일", "컬러", "추천", "브랜드", "스킨케어"], "인테리어·DIY": ["인테리어", "정리", "수납", "조명", "셀프"],
    "요리·레시피": ["레시피", "만들기", "황금레시피", "보관", "메뉴"], "상품리뷰": ["추천", "후기", "비교", "가격", "최저가"],
    "원예·재배": ["키우기", "물주기", "분갈이", "추천", "텃밭"],
    "게임": ["추천", "공략", "순위", "출시", "쿠폰"], "스포츠": ["일정", "방법", "추천", "규칙", "중계"],
    "사진": ["설정", "보정", "추천", "출사", "촬영"], "자동차": ["가격", "출시", "비교", "보험", "연비"],
    "취미": ["추천", "배우기", "클래스", "방법", "준비물"], "국내여행": ["가볼만한곳", "코스", "숙소", "여행지", "명소"],
    "세계여행": ["여행", "코스", "준비물", "날씨", "환전"], "맛집": ["맛집", "추천", "메뉴", "웨이팅", "가성비"],
    "IT·컴퓨터": ["추천", "설정", "비교", "사용법", "꿀팁"], "사회·정치": ["신청", "제도", "지원금", "자격", "조회"],
    "건강·의학": ["증상", "효과", "방법", "시기", "식단"], "비즈니스·경제": ["신청", "조회", "계산", "환급", "비용", "조건", "서류", "자격", "갈아타기", "주의사항", "비교", "추천"],
    "어학·외국어": ["공부법", "독학", "시험", "일정", "교재"], "교육·학문": ["공부법", "시험", "일정", "추천", "준비"],
    ISSUE_TOPIC: ["가격", "출시", "일정", "명소", "후기"], MINE_TOPIC: GENERIC_HINTS,
    FOCUS_TOPIC: ["비교", "비용", "가격", "조건", "방법", "절차", "후기", "일정"],
    "국제·글로벌": ["환율", "직구", "물가", "여행", "전망", "트렌드"],
    NEWS_TOPIC: ["가격", "전망", "출시", "방법", "뜻", "정리", "일정"],
}
CAT_HINTS[CIVIC_TOPIC] = ["신청", "기간", "대상", "방법", "조회", "마감", "계산", "납부", "조건"]
TOPIC_GROUP_OF[CIVIC_TOPIC] = "생활"
TOPIC_GROUP_OF[FOCUS_TOPIC] = "중점"
for _l, _h in NEWS_HINTS.items():
    CAT_HINTS[news_topic(_l)] = _h
    TOPIC_GROUP_OF[news_topic(_l)] = "뉴스"

# 내 홈페이지 연계: 사이트에서 제공하는 서비스 → 이 단어가 들어간 키워드와 연결
OFFER_TRIGGERS = {
    "공연·티켓 예매": ["예매", "티켓", "티켓팅", "콘서트", "공연", "뮤지컬", "내한", "팬미팅", "페스티벌", "좌석", "전시", "연극",
                   "어워드", "어워즈", "시상식", "MMA", "MAMA"],
    "여행·투어": ["여행", "여행지", "투어", "패키지여행", "항공권", "가볼만한곳", "가볼만한 곳", "여행 코스", "해외여행", "당일치기",
               "축제", "불꽃", "빛축제", "벚꽃", "단풍", "명소", "해돋이", "일출", "숙소", "1박2일", "나들이", "크리스마스마켓"],
    "숙소·호텔": ["숙소", "호텔", "펜션", "리조트", "호캉스", "글램핑", "캠핑장", "독채"],
    "맛집·예약": ["맛집", "예약", "웨이팅", "오마카세", "코스요리"],
    "쇼핑·상품": ["최저가", "할인", "세일", "블랙프라이데이", "구매", "가격", "쿠폰"],
    "교육·클래스": ["클래스", "강의", "자격증", "원데이클래스", "강좌", "수강"],
}
OFFER_ACTION = {"공연·티켓 예매": "예매", "여행·투어": "예약", "숙소·호텔": "예약", "맛집·예약": "예약",
                "쇼핑·상품": "구매", "교육·클래스": "신청"}

# 주제와 어긋나는 키워드 제외
TOPIC_EXCLUDE = {"국내여행": ["해외", "일본", "유럽", "동남아", "베트남", "태국", "오사카", "도쿄", "삿포로"],
                 "세계여행": ["국내"], "맛집": ["레시피", "만들기"]}
NEWS_EXCLUDE = ["기사", "뉴스", "속보", "보도", "신문", "기자", "사설", "칼럼", "인터뷰", "ppt", "PPT", "영어로", "한자",
                "와이프", "남편", "아내", "부인", "재산", "나이", "이혼", "열애", "학력", "고향", "집안", "스파이", "국적",
                "고객센터", "전화번호", "콜센터", "나무위키", "위키", "인스타", "atm", "ATM"]
for _l in NEWS_HINTS:
    TOPIC_EXCLUDE[news_topic(_l)] = NEWS_EXCLUDE
TOPIC_EXCLUDE[news_topic("스포츠")] = NEWS_EXCLUDE + ["대출", "금리", "주가", "채용", "보험", "카드", "적금", "예금", "캐피탈", "할인", "혜택", "포켓몬", "편성표"]

BLOCK_WORDS = ["사망", "숨져", "숨진", "사고", "살인", "폭행", "흉기", "검찰", "기소", "구속", "재판", "판결", "경찰",
               "대통령", "국회", "탄핵", "선거", "정당", "민주당", "국민의힘", "장관", "총리", "외교",
               "전쟁", "테러", "화재", "참사", "성범죄", "마약", "자살", "지진", "북한", "퇴진", "논란", "혐의",
               "통상", "교섭", "본부장", "면담", "회담", "군수", "국방", "살균제", "피해자", "유족", "징역", "체포",
               "야동", "성인", "19금", "도박", "토토", "카지노",
               "미군", "주한", "전작권", "안보", "트럼프", "해킹", "정부", "여당", "야당", "시위", "집회", "파업",
               "정자법", "정치자금", "여론조사", "심서", "선고", "공판", "명태균", "윤석열", "이재명", "김건희", "특검"]
POLITICS_WORDS = [
    # 기관·직책
    "대통령", "대통령실", "청와대", "국회", "국회의원", "장관", "차관", "총리", "국무", "국정", "청문회", "도지사", "시장 후보",
    "당대표", "원내", "비대위", "최고위", "대변인", "정부", "여당", "야당", "여야", "정당", "정권", "행정부",
    # 정당
    "민주당", "국민의힘", "국힘", "조국혁신당", "개혁신당", "진보당", "정의당", "새로운미래",
    # 선거·여론
    "선거", "대선", "총선", "지선", "보궐", "투표", "공천", "출마", "후보", "경선", "여론조사", "지지율", "당선",
    # 사법·수사
    "검찰", "검사", "기소", "구속", "영장", "재판", "판결", "선고", "공판", "항소", "상고", "법원", "헌재", "헌법재판",
    "수사", "특검", "압수수색", "혐의", "피고인", "정자법", "정치자금", "뇌물", "횡령",
    # 정국·이념
    "탄핵", "계엄", "내란", "개헌", "시위", "집회", "파업", "규탄", "퇴진", "논란", "정쟁", "좌파", "우파", "보수", "진보",
    # 안보·외교·북한
    "북한", "대북", "통일부", "국방", "국방부", "미사일", "안보", "외교", "회담", "정상회담", "통상", "제재",
    "미군", "주한", "전작권", "트럼프", "바이든", "푸틴", "시진핑",
    # 인물(최근 정치 이슈)
    "윤석열", "이재명", "김건희", "한동훈", "조국", "명태균", "이준석", "홍준표", "김문수",
    "한덕수", "김민석", "추미애", "최민희", "이승만", "박정희", "통일교", "녹취", "피의자", "방화", "흉악", "실형", "징역형",
    "與", "野", "제명", "징계", "당 대표", "당대표", "친윤", "친명", "비명", "의총", "대표 측", "반란", "암살", "입건", "뺑소니",
    "실종", "수색", "송치", "체포", "검거", "고발", "고소", "배현진", "장동혁", "정점식",
]
SCANDAL_WORDS = ["음주운전", "성폭력", "성폭행", "성추행", "불륜", "스캔들", "부음", "부친상", "모친상", "별세", "사망", "숨져",
                 "추락", "충돌", "참변", "학대", "마약", "도박", "숨지", "치어", "치여", "흉기", "살해", "투신"]
BLOCK_WORDS = list(dict.fromkeys(BLOCK_WORDS + POLITICS_WORDS + SCANDAL_WORDS))
MEDIA_SUFFIX = ("일보", "신문", "뉴스", "방송", "TV", "tv")

# 블로그 주제와 무관한 이슈 (사용자가 그 분야를 고르지 않았으면 이슈·선제 글감에서 뺌)
OFFTOPIC = {
    "게임": ["gta", "지티에이", "게임", " 롤 ", "리그오브레전드", "lck", "발로란트", "배그", "배틀그라운드", "메이플", "로스트아크", "로아",
            "피파", "fc온라인", "fc 온라인", "스팀", "닌텐도", "스위치2", "플스", "ps5", "ps6", "엑스박스", "xbox", "포켓몬", "원신",
            "블루아카", "니케", "던파", "던전앤파이터", "오버워치", "디아블로", "마인크래프트", "로블록스", "젤다", "e스포츠", "티원", "t1 ",
            "페이커", "트레일러", "얼리액세스", "패치노트", "쿠폰번호", "리세마라", "티어"],
    "스포츠": ["경기 일정", "경기 결과", "중계", "하이라이트", "라인업", "득점", "야구", "축구", "농구", "배구", "kbo", "epl",
              "k리그", "mlb", "nba", "챔피언스리그", "월드컵", "올림픽", "손흥민", "이강인", "김민재", "오타니", "프리미어리그", " vs "],
    "연예": ["아이돌", "컴백", "뮤비", "티저", "팬미팅", "열애", "결혼 발표", "데뷔", "시청률", "예능", "몇부작", " ost", "직캠", "소속사", "출연진"],
}


# 방송·예능·드라마 프로그램 안내류(방송 시간·편성·출연진·다시보기·직관·시청률 등)는 글감에서 뺌 — 분야를 골랐어도(호규상 12/1 「신인감독 김연경2 방송 시간과 출연진 13명, 직관·다시보기 확인 기준」을 보고 "그런 건 관심없어", 허브 orders 1f7898e)
BROADCAST_INFO_WORDS = ("방송 시간", "방송시간", "방영 시간", "방영시간", "편성표", "방송 편성", "출연진", "출연자", "다시보기", "재방송", "결방", "직관", "시청률")


def broadcast_info(kw):
    """방송 프로그램 안내 글감인가(낱말 기준, 띄어쓰기 무시)."""
    k = norm(kw or "")
    return any(norm(w) in k for w in BROADCAST_INFO_WORDS)


def offtopic(kw, topics=None):
    """블로그 주제와 무관한 이슈인지 (사용자가 그 분야를 고르지 않았을 때만 True)."""
    t = " " + (kw or "").lower() + " "
    chosen = set(topics or [])
    for cat, words in OFFTOPIC.items():
        if cat == "연예" and chosen & {"방송", "드라마", "스타·연예인", "음악", "영화"}:
            continue
        if cat in chosen:
            continue
        if any(w in t for w in words):
            return True
    return False

# ------------------------------------------------------------------ 공통

_lock = threading.Lock()
JOB = {"running": False, "log": [], "result": None, "error": None, "stage": "", "pct": 0}


def log(msg):
    stamp = datetime.now(KST).strftime("%H:%M:%S")
    with _lock:
        JOB["log"].append(f"[{stamp}] {msg}")
    print(f"[{stamp}] {msg}", flush=True)


def progress(stage, pct):
    with _lock:
        JOB["stage"], JOB["pct"] = stage, int(pct)


# API_키.md: 사용자가 키를 적어 두는 개인 파일. 프로그램 폴더나 저장 폴더에 두면 실행할 때 읽어서 설정에 기억함.
# (AI에게 보내는 작가 지침·블로그 기억과는 별개 파일이며, 배포 압축 파일에도 넣지 않음)
KEY_FILE_NAMES = ("API_키.md", "api_keys.md")
KEY_ALIASES = {
    "gemini_api_key": ("gemini", "구글", "google", "gemini api", "gemini_api_key", "google api"),
    "anthropic_api_key": ("claude", "anthropic", "클로드", "claude api", "anthropic_api_key"),
    "searchad_api_key": ("검색광고 api key", "검색광고 액세스라이선스", "searchad_api_key"),
    "searchad_secret": ("검색광고 secret", "검색광고 비밀키", "searchad_secret"),
    "searchad_customer_id": ("검색광고 customer id", "customer id", "searchad_customer_id"),
    "naver_client_id": ("api hub client id", "네이버 client id", "client id", "naver_client_id"),
    "naver_client_secret": ("api hub client secret", "네이버 client secret", "client secret", "naver_client_secret"),
    "kakao_rest_key": ("카카오", "kakao", "kakao_rest_key"),
}


def read_key_file():
    found = {}
    for d in (Path(__file__).parent, DATA):
        for name in KEY_FILE_NAMES:
            p = d / name
            if not p.exists():
                continue
            try:
                for line in p.read_text(encoding="utf-8").splitlines():
                    m = re.match(r"^\s*[-*]?\s*([^:=]+?)\s*[:=]\s*`?([^`\s]+)`?\s*$", line)
                    if not m:
                        continue
                    label, val = m.group(1).strip().lower(), m.group(2).strip()
                    if len(val) < 6 or "여기에" in val or "붙여" in val:
                        continue
                    for key, names in KEY_ALIASES.items():
                        if label in names or any(label == n for n in names):
                            found[key] = val
                            break
            except Exception as e:
                print(f"{name} 읽기 실패:", e)
    return found


_cfg_lock = threading.Lock()




def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception as e:
            print("config.json 읽기 실패:", e)
    keys = read_key_file()
    changed = {k: v for k, v in keys.items() if cfg.get(k) != v}
    if changed:  # 키 파일 내용을 설정에 기억 (다음부터는 파일이 없어도 유지)
        cfg.update(changed)
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            print("※ API_키.md에서 키를 읽어 기억했어요: " + ", ".join(changed))
        except Exception:
            pass
    if cfg.get("ai_provider") in ("gemini", "claude", "gemini_cli"):  # 유료 API 폐지(v42) · 개인 계정 Gemini CLI 중단 → Antigravity(v43)
        cfg["ai_provider"] = "antigravity"
    if cfg.get("ai_default_v", 0) < 2:  # v39: 기본 AI를 Gemini로 (예전 기본값 Claude Max였던 설치본도 한 번 전환)
        if cfg.get("ai_provider") in ("claude_code", None, ""):
            cfg["ai_provider"] = "antigravity"
        cfg["ai_default_v"] = 2
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    if not cfg.get("dislike_tv_v"):  # 「신인감독 김연경2 …」을 '관심 없음'으로(호규상 12/1 "그런 건 관심없어") — 한 번만, 뒤에 지우면 그대로
        if "신인감독 김연경" not in cfg.get("dislikes", []):
            cfg["dislikes"] = (cfg.get("dislikes") or [])[-99:] + ["신인감독 김연경"]
        cfg["dislike_tv_v"] = 1
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    if cfg.get("auto_draft_v", 0) < 4:  # 미리 써 두기·아침 글 끔(호규상 12/6 "추천 글은 이제 미리 쓰지 말 것. 아무 것도 시키지 않으면 작성하지 말 것") — 한 번만 끄고, 뒤에 설정에서 직접 켠 것은 그대로 둠(12/1 '하루 3편'은 이 지시로 끝)
        cfg["auto_draft_per_day"] = 0
        cfg["morning_drafts"] = False
        cfg["auto_draft_v"] = 4
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    if cfg.get("auto_draft_v", 0) < 5:  # 아침 6편 켬(호규상 2026-12-09 "매일 아침 7:30분 … 합이 6개 글 제미나이 통해 자동 생성해둘 것") — 한 번만 켜고, 뒤에 설정에서 직접 끈 것은 그대로 둠 · '미리 써 두기'(하루 N편)는 꺼 둔 그대로
        cfg["morning_drafts"] = True
        cfg["morning_time"] = "07:30"
        cfg["auto_draft_v"] = 5
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    if cfg.get("auto_draft_v", 0) < 6:  # 8시 전에 볼 수 있게 07:30 → 06:40(호규상 2026-12-30 "일단 아침에 출근하거나 집에서 아침에 8시 전에 확인만 되면 돼": 5편에 15~25분, 실패하면 20분 뒤 다시). 직접 바꾼 시각은 그대로
        if cfg.get("morning_time") == "07:30":
            cfg["morning_time"] = "06:40"
        cfg["auto_draft_v"] = 6
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    if cfg.get("scale") not in SCALES:
        cfg["scale"] = "보통"
    return cfg


def save_config(cfg):
    DATA.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def has_naver(cfg):
    return bool(cfg.get("naver_client_id") and cfg.get("naver_client_secret"))


def has_searchad(cfg):
    return bool(cfg.get("searchad_api_key") and cfg.get("searchad_secret") and cfg.get("searchad_customer_id"))


# 네이버 검색·데이터랩 API는 2026년 7월 31일부터 신규 신청을 NAVER API HUB(네이버 클라우드)로만 받습니다.
# HUB 키를 먼저 시도하고, 예전 developers.naver.com 키라면 기존 주소로 자동 전환합니다.
NAVER_ENDPOINTS = {
    "hub": {"blog": "https://naverapihub.apigw.ntruss.com/search/v1/blog",
            "kin": "https://naverapihub.apigw.ntruss.com/search/v1/kin",
            "trend": "https://naverapihub.apigw.ntruss.com/search-trend/v1/search"},
    "legacy": {"blog": "https://openapi.naver.com/v1/search/blog.json",
               "kin": "https://openapi.naver.com/v1/search/kin.json",
               "trend": "https://openapi.naver.com/v1/datalab/search"},
}
_naver_mode = {"mode": None}


def naver_headers(cfg, mode):
    if mode == "hub":
        return {"X-NCP-APIGW-API-KEY-ID": cfg["naver_client_id"], "X-NCP-APIGW-API-KEY": cfg["naver_client_secret"]}
    return {"X-Naver-Client-Id": cfg["naver_client_id"], "X-Naver-Client-Secret": cfg["naver_client_secret"]}


def naver_call(cfg, api, params=None, body=None):
    """api: blog | kin | trend. 처음 성공한 방식(HUB/기존)을 기억해 이후 호출에 사용."""
    modes = [_naver_mode["mode"]] if _naver_mode["mode"] else ["hub", "legacy"]
    last = None
    for mode in modes:
        url = NAVER_ENDPOINTS[mode][api]
        try:
            if body is None:
                res = json.loads(http_get(url + "?" + urllib.parse.urlencode(params), naver_headers(cfg, mode)))
            else:
                res = http_post_json(url, body, naver_headers(cfg, mode))
            _naver_mode["mode"] = mode
            bump("trend" if api == "trend" else "search")
            return res
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (401, 403, 404):
                raise
        except urllib.error.URLError as e:
            last = e
    raise last


def kakao_blog_total(cfg, kw):
    """다음(카카오) 블로그 검색 결과 수."""
    url = "https://dapi.kakao.com/v2/search/blog?" + urllib.parse.urlencode({"query": kw, "size": 1})
    res = json.loads(http_get(url, {"Authorization": f"KakaoAK {cfg['kakao_rest_key']}"}))
    return int(res.get("meta", {}).get("total_count", 0))


def _open(req, timeout=12, retries=3):
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code == 429 and i < retries - 1:  # 너무 빠르면 잠시 쉬고 재시도
                time.sleep(1.5 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if i < retries - 1:
                time.sleep(1)
                continue
            raise


def http_get(url, headers=None, timeout=12):
    return _open(urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})}), timeout)


def http_post_json(url, body, headers=None, timeout=12):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"User-Agent": UA, "Content-Type": "application/json", **(headers or {})})
    return json.loads(_open(req, timeout))


def strip_tags(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    for a, b in (("&quot;", '"'), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&#39;", "'"), ("&apos;", "'")):
        s = s.replace(a, b)
    return s.strip()


def norm(s):
    return re.sub(r"\s+", "", s or "").lower()


def season_of(month):
    return {3: "봄", 4: "봄", 5: "봄", 6: "여름", 7: "여름", 8: "여름", 9: "가을", 10: "가을"}.get(month, "겨울")


# 제외어가 들어 있어도 생활 정보인 낱말 (예: '자동차 검사'의 검사 ≠ 검찰 검사)
BLOCK_SAFE = ["자동차 검사", "자동차검사", "정기검사", "종합검사", "건강검사", "수면다원검사", "검사 예약", "검사비", "내시경 검사",
              "화재보험", "사고이력", "정부 지원", "정부지원금", "정부 바우처", "보험처리", "교통사고 합의금", "교통사고 보험처리", "교통사고 보험", "정부24", "정부 창업지원금", "정부지원"]


def is_blocked(text):
    t = text or ""
    for w in sorted(BLOCK_SAFE, key=len, reverse=True):   # 긴 말부터 지워야 '교통사고 보험처리'가 통째로 빠짐
        t = t.replace(w, " ")
    return any(w in t for w in BLOCK_WORDS) or (text or "").endswith(MEDIA_SUFFIX)


def has_hangul(text):
    return bool(re.search(r"[가-힣]", text or ""))


def trend_blocked(t):
    """키워드 또는 연결된 뉴스 제목 중 하나라도 정치·사건사고 단어가 있으면 제외."""
    return is_blocked(t.get("keyword", "")) or any(is_blocked(n.get("title", "")) for n in t.get("news", []))


def korean_trend(t):
    """구글 트렌드 한국 피드에 섞여 들어오는 외국어 항목 제외 (키워드나 관련 기사에 한글이 있어야 함)."""
    return has_hangul(t.get("keyword")) or any(has_hangul(n.get("title")) for n in t.get("news", [])[:2])


def is_sentence(text):
    t = text.replace(" ", "")
    return bool(re.search(r"(다|요|네|까|죠|해|라)$", t)) and not t.endswith(("방법", "만들기"))


def looks_like_name(x, head):
    """'김장'→'김장훈'처럼 씨앗 뒤에 한 글자만 붙은 건 사람 이름일 가능성이 높아 제외."""
    t = x.replace(" ", "")
    return t.startswith(head) and len(t) == len(head) + 1 and "가" <= t[-1] <= "힣"


def josa(word, a, b):
    """받침 유무에 따라 조사 선택 (은/는, 이/가, 을/를)."""
    ch = (word or " ").strip()[-1:]
    if "가" <= ch <= "힣":
        return a if (ord(ch) - 0xAC00) % 28 else b
    return b if ch.isalpha() else a


# ------------------------------------------------------------------ 데이터 소스

def naver_autocomplete(q):
    url = "https://ac.search.naver.com/nx/ac?" + urllib.parse.urlencode({
        "q": q, "con": 1, "frm": "nv", "ans": 2, "r_format": "json", "r_enc": "UTF-8",
        "r_unicode": 0, "t_koreng": 1, "run": 2, "rev": 4, "q_enc": "UTF-8", "st": 100})
    d = json.loads(http_get(url, {"Referer": "https://www.naver.com/"}))
    items = d.get("items") or [[]]
    return [it[0] for it in items[0] if it and isinstance(it[0], str)]


def parse_google_trends_rss(xml_text):
    root = ET.fromstring(xml_text)
    out = []
    for item in root.iter():
        if not item.tag.endswith("item"):
            continue
        row = {"keyword": "", "traffic": "", "news": []}
        for ch in item:
            tag = ch.tag.split("}")[-1]
            if tag == "title":
                row["keyword"] = (ch.text or "").strip()
            elif tag == "approx_traffic":
                row["traffic"] = (ch.text or "").strip()
            elif tag == "news_item":
                n = {}
                for g in ch:
                    gt = g.tag.split("}")[-1]
                    if gt == "news_item_title":
                        n["title"] = strip_tags(g.text)
                    elif gt == "news_item_source":
                        n["source"] = (g.text or "").strip()
                    elif gt == "news_item_url":
                        n["url"] = (g.text or "").strip()
                if n.get("title"):
                    row["news"].append(n)
        if row["keyword"]:
            out.append(row)
    return out


def fetch_google_trends():
    return parse_google_trends_rss(http_get("https://trends.google.com/trending/rss?geo=KR"))


NEWS_STOP = set("""뉴스 기자 오늘 내일 어제 올해 내년 지난해 이번 최근 사실상 이후 이전 관련 대한 위해 통해 가운데 이유 결과 발표 공개
속보 단독 종합 영상 사진 자막뉴스 인터뷰 분석 전망 상황 문제 우려 가능성 계획 확인 시작 마감 지속 여파 영향 첫 최대 최소 국내 해외 글로벌
미국 한국 중국 일본 서울 정부 업계 시장 기업 사람 이번엔 만에 이상 이하 위한 대해 따라 있다 없다 했다 한다 된다 나선 나서 밝혀 밝혔다 직접 써보니
하락 상승 급등 급락 검토 공격 새로운 규명 위험 예방 투자 결혼 학교 증가 감소 개선 추진 도입 강화 확대 축소 논의 지원 조사 기록 역대 사상 신규
최고 최저 대표 회장 사장 CEO 출시 공식 발견 연구 개발 성공 실패 주의 경고 효과 방법 이유 비결 화제 인기 반응 근황 고백 공개해 깜짝 결국 드디어
개최 열려 열린 진행 운영 행사 참여 참가 모집 선정 수상 기념 대부분 토요일 일요일 주말 평일 오전 오후 밤부터 집에 냄새 문자 보낸 강화해야 제각각
멀티미디어 카드 한컷 수첩 단독 속보 종합 50대 60대 40대 30대 20대 10대
제자리 딴사람 경고 비교 역설 몰락 눈물 냉기 불똥 우려 실험 글쎄 파격가 원정
월요일 화요일 수요일 목요일 금요일 조건 직후 직전 관계 시기 신청 기간 대상 의학 치료 건강 예방 습관 우승 경기 승리 패배 불투명 임직원 직원 직장 수비 공격
사무총장 정상 이슈 신뢰 편지 탄식 생산국 위기 존립 재원 결정 보조금 전액 삭감 수장 체제 합의 준수 촉구 보충제 확대 협력 연계 이색 곳곳 연휴 제작사
기준 자격 일정 가격 비용 금액 혜택 할인 후기 추천 순위 선택 준비 변화 성장 미래 시대 세계 전국 지역 현장 무대 축하 경사 우울함 인상 마지막""".split())
JOSA = ("에서는", "으로는", "에게서", "에서", "으로", "에게", "까지", "부터", "보다", "처럼", "은", "는", "을", "를", "의", "에", "와", "과")


def fetch_news_sections():
    """구글 뉴스(한국) 분야별 헤드라인. 정치·사건사고 기사는 제외."""
    out = {}
    for label in dict.fromkeys(l for _, l in NEWS_SECTIONS):
        out[label] = []
        NEWS_DROPPED[label] = 0

    def feed_url(code):
        if code.startswith("q:"):
            return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": code[2:], "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
        return f"https://news.google.com/rss/headlines/section/topic/{code}?hl=ko&gl=KR&ceid=KR:ko"

    def grab(code):
        try:
            return _open(urllib.request.Request(feed_url(code), headers={"User-Agent": UA}), timeout=8, retries=2)
        except Exception:
            return None
    ex = ThreadPoolExecutor(max_workers=6)
    futs = [ex.submit(grab, code) for code, _ in NEWS_SECTIONS]
    deadline = time.time() + 30          # 전체 30초 안에 온 것만 씀
    xmls = []
    for f in futs:
        try:
            xmls.append(f.result(timeout=max(0.1, deadline - time.time())))
        except Exception:
            xmls.append(None)
    ex.shutdown(wait=False)
    for (code, label), xml in zip(NEWS_SECTIONS, xmls):
        try:
            if not xml:
                continue
            root = ET.fromstring(xml)
            rows, dropped = [], 0
            for it in root.iter("item"):
                title = strip_tags(it.findtext("title") or "")
                src = ""
                if " - " in title:
                    title, src = title.rsplit(" - ", 1)
                if not title or not has_hangul(title):
                    continue
                if is_blocked(title):
                    dropped += 1
                    continue
                pub = ""
                try:
                    pub = parsedate_to_datetime(it.findtext("pubDate")).astimezone(KST).strftime("%m.%d %H:%M")
                except Exception:
                    pass
                rows.append({"title": title.strip(), "source": src.strip(), "link": (it.findtext("link") or "").strip(), "pub": pub})
            for r in rows:
                r["terms"] = clean_terms(title_terms(r["title"], 8))[:6]
            have = {norm(x["title"]) for x in out[label]}
            out[label] += [r for r in rows if norm(r["title"]) not in have]
            out[label] = out[label][:30]
            NEWS_DROPPED[label] = NEWS_DROPPED.get(label, 0) + dropped
        except Exception:
            pass
    return out


NEWS_DROPPED = {}
_news_cache = {"at": 0, "data": None}


def news_cached(refresh=False):
    if refresh or not _news_cache["data"] or time.time() - _news_cache["at"] > 600:
        _news_cache["data"] = fetch_news_sections()
        _news_cache["at"] = time.time()
    return _news_cache["data"]


# ===== 뉴스 블로그 제안: 기사와 맞는 검색어만(호규상 2026-12-22 "자진퇴사, 실업급여가 연예분야 블로그 제안이니?", "뉴스 제안 고쳐") =====
# 원인: 제목 속 흔한 낱말 하나("조건 따져"의 '조건')를 네이버 자동완성으로 늘린 뒤 기사와 대조하지 않아 '실업급여조건'이 연예 1위로 나옴.
# 검색어의 모든 낱말이 ① 그 기사 제목에 있거나 ② 검색 의도 낱말(신청·방법·일정…)이어야 하고, 흔한 낱말(NEWS_STOP) 말고 제목의 고유한 낱말이 하나는 있어야 함.
NEWS_INTENT = sorted(set("""신청 신청방법 신청하기 방법 받는방법 받는법 하는법 기간 대상 대상자 자격 조건 기준 금액 가격 비용 요금 할인 혜택 조회 잔액 잔액조회 사용 사용처 사용법 사용방법
이용 이용방법 이용시간 일정 날짜 시간 언제 언제부터 마감 마감일 지급 지급일 지급시기 뜻 의미 정리 총정리 비교 추천 순위 후기 예매 예매하기 예매방법 예약 예약방법 입장료 관람료 관람 관람시간 전시
위치 주차 주차장 주차요금 가는법 출시 출시일 개봉 개봉일 공개 공개일 출연 회차 서류 필요서류 준비물 계산 계산기 환급 수수료 증상 초기증상 원인 효과 부작용 전망 이유 영향 결과 발표 홈페이지 중복 여부
및 의 는 은 이 가 을 를 도 과 와""".split()), key=lambda w: -len(w))


def _news_tokens(title):
    """기사 제목 낱말(조사 뗀 꼴도 함께, 소문자)."""
    out = set()
    for w in re.findall(r"[가-힣A-Za-z0-9]+", title.lower()):
        out.add(w)
        for j in JOSA:
            if len(w) > len(j) + 1 and w.endswith(j):
                out.add(w[: -len(j)])
                break
    return out


NEWS_WIDE = set("공연 전시 전시회 미술관 박물관 축제 콘서트 트레이드 이적 발생률 바우처 주식 직장인 청년 소상공인".split())  # 이 말만으로는 어느 기사인지 알 수 없는 넓은 낱말


def news_match(kw, titles, section="", today=None):
    """검색어가 다루는 기사 제목. 맞는 기사가 없으면 '' (제안에서 뺌)."""
    this_year = (today or datetime.now(KST).date()).year
    if any(int(y) < this_year - 1 for y in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", kw or "")):  # '2010년 비트코인 가격' 같은 지난 해 검색어
        return ""
    if re.fullmatch(r"\d+\s*[가-힣]{1,2}", (kw or "").strip()):  # '39세'
        return ""
    k = re.sub(r"20\d\d년?|(?<!\d)\d{1,2}월", " ", (kw or "").lower())
    words = re.findall(r"[가-힣A-Za-z0-9]+", k)
    stop = {w.lower() for w in NEWS_STOP | NEWS_WIDE}
    if not words or (len(words) == 1 and len(words[0]) <= 3):  # '이란'·'호랑이'·'내가' 같은 짧은 낱말 하나는 글감이 아님
        return ""
    intents = [w for w in NEWS_INTENT if not (section == "국제" and w in ("시간", "위치", "일정"))]
    for title in titles or []:
        if not title or (section == "연예" and _writer.ENT_NEWS_SKIP.search(title)):  # 열애·운세·사생활 기사에서는 글감을 뽑지 않음(07:00 '연예 소식'과 같은 기준)
            continue
        toks = _news_tokens(title)

        def split(w, seen=False):
            """낱말을 제목 낱말·의도 낱말로 남김없이 나눔 → 고유한 제목 낱말이 들었으면 2, 의도·흔한 낱말뿐이면 1, 못 나누면 0."""
            if not w:
                return 2 if seen else 1
            best = 0
            for t in toks:
                if w.startswith(t) and (len(t) >= 2 or t == w):
                    best = max(best, split(w[len(t):], seen or (len(t) >= 2 and t not in stop and t not in NEWS_INTENT and not t.isdigit())))
            for t in intents:
                if w.startswith(t):
                    best = max(best, split(w[len(t):], seen))
            return best
        got = [split(w) for w in words]
        names = [norm(x) for x in re.findall(r"[‘'「《<]([^’'」》>]{2,24})[’'」》>]", title)]
        cut = len(words) == 1 and any(words[0] in n and words[0] != n and " " in q for n, q in zip(names, re.findall(r"[‘'「《<]([^’'」》>]{2,24})[’'」》>]", title)))  # 작품 이름의 한 조각('천천히 강렬하게' → '천천히')
        if all(got) and max(got) == 2 and not cut:
            return title
    return ""


def news_src_for(src, kw):
    """맞는 기사를 근거 기사로 앞세운 src. 맞는 기사가 없으면 None. 기사 정보가 없는 옛 기록·직접 입력은 그대로."""
    rows = src.get("news_list") or []
    titles = list(dict.fromkeys([src.get("news") or ""] + [r.get("title", "") for r in rows]))
    if not any(titles):
        return src
    t = news_match(kw, titles, src.get("section", ""))
    if not t:
        return None
    if t == src.get("news"):
        return src
    row = next((r for r in rows if r.get("title") == t), {})
    return {**src, "news": t, "news_source": row.get("source", ""), "news_list": [row] + [r for r in rows if r is not row]}


def title_terms(title, limit=3):
    """기사 제목 하나에서 분석해 볼 만한 낱말 (조사 떼고, 일반어 제외)."""
    out = []
    for tok in re.findall(r"[가-힣A-Za-z0-9]{2,}", re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", title)):
        t = tok
        for j in JOSA:
            if len(t) > len(j) + 1 and t.endswith(j):
                t = t[: -len(j)]
                break
        if (len(t) < 2 or t in NEWS_STOP or t.isdigit() or is_blocked(t)
                or re.fullmatch(r"\d+(월|일|년|위|개|명|만|억|조|배|%)?", t) or t in out
                or (re.search(r"\d", t) and has_hangul(t))
                or (has_hangul(t) and t.endswith(("다", "요", "나", "져", "며", "니", "까", "게", "면", "냐", "네", "죠")))
                or (has_hangul(t) and len(t) >= 3 and t.endswith(("고", "라", "럴", "던", "는데")))):
            continue
        out.append(t)
    out.sort(key=lambda t: -(len(t) >= 3 or bool(re.fullmatch(r"[A-Za-z0-9]+", t))))
    return out[:limit]


def headline_terms(rows, limit=3):
    """여러 기사에 반복해서 나오는 핵심어 (블로그 씨앗용)."""
    df = {}
    first = {}
    for r in rows:
        for t in set(r.get("terms") or title_terms(r["title"], 6)):
            df[t] = df.get(t, 0) + 1
            first.setdefault(t, r)
    # 여러 기사에 반복된 말 중, 고유명사처럼 보이는 것(세 글자 이상 또는 영문) 우선
    weight = lambda t: df[t] * (1.6 if len(t) >= 3 or re.fullmatch(r"[A-Za-z0-9]+", t) else 1.0)
    ranked = sorted([t for t, c in df.items() if c >= 2], key=lambda t: (-weight(t), -len(t)))
    return [(t, df[t], first[t]) for t in ranked[:limit]]


def fetch_signal_bz():
    data = json.loads(http_get("https://api.signal.bz/news/realtime"))
    return [{"rank": x.get("rank"), "keyword": x.get("keyword")} for x in data.get("top10", []) if x.get("keyword")]


def searchad_volumes(cfg, keywords):
    """네이버 검색광고 키워드도구: 월간 검색수(PC+모바일)와 경쟁 정도. 5개씩 조회."""
    out = {}
    uri = "/keywordstool"

    def qcnt(v):
        if isinstance(v, (int, float)):
            return int(v)
        return 5 if "<" in str(v) else int(re.sub(r"\D", "", str(v)) or 0)  # "< 10" 은 5로 간주

    for i in range(0, len(keywords), 5):
        batch = [k.replace(" ", "") for k in keywords[i:i + 5]]
        ts = str(int(time.time() * 1000))
        sig = base64.b64encode(hmac.new(cfg["searchad_secret"].encode(), f"{ts}.GET.{uri}".encode(),
                                        hashlib.sha256).digest()).decode()
        url = "https://api.searchad.naver.com" + uri + "?" + urllib.parse.urlencode(
            {"hintKeywords": ",".join(batch), "showDetail": 1})
        bump("searchad")
        res = json.loads(http_get(url, {"X-Timestamp": ts, "X-API-KEY": cfg["searchad_api_key"],
                                        "X-Customer": str(cfg["searchad_customer_id"]), "X-Signature": sig}))
        wanted = {norm(b) for b in batch}
        for row in res.get("keywordList", []):
            k = norm(row.get("relKeyword"))
            if k in wanted:
                pc, mo = qcnt(row.get("monthlyPcQcCnt")), qcnt(row.get("monthlyMobileQcCnt"))
                clk = (row.get("monthlyAvePcClkCnt") or 0) + (row.get("monthlyAveMobileClkCnt") or 0)
                out[k] = {"pc": pc, "mobile": mo, "total": pc + mo, "comp": row.get("compIdx"),
                          "ad_depth": row.get("plAvgDepth"), "ad_clicks": round(clk, 1) if isinstance(clk, (int, float)) else None}
        time.sleep(0.15)
    return out


def searchad_bids(cfg, keywords, position=3, device="MOBILE"):
    """네이버 검색광고 예상 입찰가: 모바일 광고 3위에 노출되려면 광고주가 클릭당 얼마를 내야 하는지(원). 고단가의 직접 근거."""
    out = {}
    uri = "/estimate/average-position-bid/keyword"
    for i in range(0, len(keywords), 20):
        batch = [k.replace(" ", "") for k in keywords[i:i + 20]]
        ts = str(int(time.time() * 1000))
        sig = base64.b64encode(hmac.new(cfg["searchad_secret"].encode(), f"{ts}.POST.{uri}".encode(),
                                        hashlib.sha256).digest()).decode()
        bump("searchad")
        res = http_post_json("https://api.searchad.naver.com" + uri,
                             {"device": device, "items": [{"key": b, "position": position} for b in batch]},
                             {"X-Timestamp": ts, "X-API-KEY": cfg["searchad_api_key"],
                              "X-Customer": str(cfg["searchad_customer_id"]), "X-Signature": sig})
        for row in res.get("estimate", []):
            if row.get("bid") is not None:
                out[norm(row.get("keyword"))] = int(row["bid"])
        time.sleep(0.15)
    return out


def blog_stats(cfg, kw, today):
    """전체 글 수 + 상위 글 3개 (정확도순), 최근 7일 새 글 수 (최신순 100개 중)."""
    a = naver_call(cfg, "blog", {"query": kw, "display": 3, "sort": "sim"})
    top = [{"title": strip_tags(it.get("title")), "link": it.get("link"), "blogger": it.get("bloggername"),
            "date": it.get("postdate")} for it in a.get("items", [])]
    b = naver_call(cfg, "blog", {"query": kw, "display": 100, "sort": "date"})
    cutoff = (today - timedelta(days=7)).strftime("%Y%m%d")
    recent = sum(1 for it in b.get("items", []) if (it.get("postdate") or "0") >= cutoff)
    out = {"total": int(a.get("total", 0)), "recent7": recent, "recent7_capped": recent >= 100, "top": top}
    try:  # 지식iN 질문 수: 궁금해하는 사람이 많다는 신호
        out["kin_total"] = int(naver_call(cfg, "kin", {"query": kw, "display": 1}).get("total", 0))
    except Exception:
        out["kin_total"] = None
    if cfg.get("kakao_rest_key"):
        try:
            out["daum_total"] = kakao_blog_total(cfg, kw)
        except Exception:
            out["daum_total"] = None
    return out


ANCHOR = "유튜브"  # 데이터랩 값은 요청 안에서만 비교 가능해서, 매 요청에 같은 기준 키워드를 넣어 서로 비교


def datalab_trends(cfg, keywords, today):
    end = today - timedelta(days=1)
    start = end - timedelta(days=27)
    out = {}
    for i in range(0, len(keywords), 4):
        batch = keywords[i:i + 4]
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "timeUnit": "date",
                "keywordGroups": [{"groupName": "__anchor__", "keywords": [ANCHOR]}] +
                                 [{"groupName": k, "keywords": [k]} for k in batch]}
        res = naver_call(cfg, "trend", body=body)
        series = {g["title"]: [d["ratio"] for d in g.get("data", [])] for g in res.get("results", [])}
        anchor = series.get("__anchor__") or []
        a_avg = sum(anchor) / len(anchor) if anchor else 0
        for k in batch:
            vals = series.get(k) or []
            if len(vals) < 14:
                continue
            r, p = sum(vals[-7:]) / 7, sum(vals[:-7]) / len(vals[:-7])
            out[norm(k)] = {"growth": round((r - p) / p * 100, 1) if p else (100.0 if r else 0.0),
                            "index": round(sum(vals) / len(vals) / a_avg * 100, 2) if a_avg else None}
        time.sleep(0.1)
    return out, f"{start.isoformat()}~{end.isoformat()}"



# ------------------------------------------------------------------ 기록·사용량

def recent_keywords(days=3):
    kws = set()
    if not HISTORY.exists():
        return kws
    cutoff = datetime.now(KST) - timedelta(days=days)
    for p in sorted(HISTORY.glob("*.json"), reverse=True)[:10]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if datetime.fromisoformat(d["generated_at"]) < cutoff:
                continue
            for t in d.get("topics", []):
                kws.update(norm(it["keyword"]) for it in t.get("items", [])[:3])
        except Exception:
            pass
    return kws


def list_history():
    items = []
    if HISTORY.exists():
        for p in sorted(HISTORY.glob("*.json"), reverse=True)[:90]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                items.append({"id": p.stem, "generated_at": d["generated_at"], "date": d.get("date"),
                              "count": d["stats"]["items"], "topics": len(d.get("selected_topics", []))})
            except Exception:
                pass
    return items


_usage_lock = threading.Lock()


def bump(api, n=1):
    """API별 오늘 호출 수 기록 (네이버 한도: 검색 25,000회/일, 검색어 트렌드 1,000회/일)."""
    with _usage_lock:
        try:
            u = json.loads(USAGE_PATH.read_text(encoding="utf-8"))
        except Exception:
            u = {}
        day = datetime.now(KST).date().isoformat()
        if u.get("date") != day:
            u = {"date": day}
        u[api] = u.get(api, 0) + n
        DATA.mkdir(parents=True, exist_ok=True)
        USAGE_PATH.write_text(json.dumps(u), encoding="utf-8")


def usage_today():
    try:
        u = json.loads(USAGE_PATH.read_text(encoding="utf-8"))
        if u.get("date") == datetime.now(KST).date().isoformat():
            return u
    except Exception:
        pass
    return {}


# ------------------------------------------------------------------ 제목·기획안

def classify(q):
    for words, titles, outline, add_year in INTENTS:
        for w in words:
            if q.endswith(w) or f" {w}" in q or q.replace(" ", "").endswith(w.replace(" ", "")):
                return words[0], titles, outline, add_year
    return None, *DEFAULT_INTENT


def make_titles(q, year, cat):
    key, titles, outline, add_year = classify(q)
    if key is None and EVERGREEN_META.get(norm(q), {}).get("type") == "생활해결":
        _, titles, outline, add_year = next(x for x in INTENTS if x[0][0] == "방법")   # 생활 문제 해결형은 방법 안내 틀
    elif key is None and cat in PRODUCT_CATS:
        titles, outline, add_year = PRODUCT_INTENT
    out = []
    last = q.split()[-1] if q.split() else q
    for tpl in titles:
        shown = f"{year} {q}" if add_year and "{y}" not in tpl and not re.search(r"(19|20)\d\d", q) else q
        t = tpl.format(q=shown, y=year)
        # 틀의 첫 낱말이 키워드 끝말과 같으면 빼기: '콘서트 일정 일정·장소' → '콘서트 일정·장소'
        t = re.sub(re.escape(shown) + r" " + re.escape(last) + r"([·\s,])", shown + r"\1", t, count=1)
        t = re.sub(r"(\S+) \1(?=[\s·,]|$)", r"\1", t)  # 같은 낱말 연속 반복 제거
        out.append(t)
    outline = [o.format(y=year) if "{y}" in o else o for o in outline]
    return out, outline, key


def make_brief(it, cat, sub, today):
    """키워드 하나에 대한 네이버 블로그 글 기획안 (문장)."""
    kw, m, y = it["keyword"], it["metrics"], today.year
    key = it["intent"]
    news_style = it["kind"] == "news" and not key
    if news_style:
        reader, what, promise = news_brief_of(it.get("src", {}).get("section"))[:3]
    elif it["kind"] == "trend" and norm(kw) == norm(it["seed"]):
        reader, what, promise = TREND_INFO
    elif key:
        reader, what, promise = INTENT_INFO[key]
    elif cat in PRODUCT_CATS:
        reader, what, promise = PRODUCT_INFO
    else:
        reader, what, promise = DEFAULT_INFO
        reader = reader.format(kw=kw)

    # 왜 지금
    why = []
    src = it.get("src", {})
    if it["kind"] == "trend":
        why.append(f"오늘 구글 트렌드 급상승 검색어에 '{it['seed']}'{josa(it['seed'], '이', '가')} 올랐습니다"
                   + (f"(검색 {src['traffic']})" if src.get("traffic") else "") + ".")
        if src.get("news"):
            why.append(f"관련 기사: “{src['news']}”.")
    elif it["kind"] == "season":
        dl = src.get("days_left")
        if dl is not None:
            why.append(f"'{it['seed']}'까지 {dl}일 남아, 지금부터 검색이 몰리는 시기입니다." if dl > 0
                       else f"오늘이 '{it['seed']}'입니다. 당일 검색이 가장 많습니다.")
        else:
            why.append(f"{src.get('month', today.month)}월은 '{it['seed']}' 관련 검색이 몰리는 시기입니다.")
    elif it["kind"] == "news":
        if src.get("news_list"):  # 키워드와 낱말이 가장 많이 겹치는 기사를 예시로
            words = [w for w in kw.split() if norm(w) != norm(it["seed"]) and len(w) >= 2]
            hit = lambda r: sum(norm(w) in norm(r["title"]) for w in words)
            best = max(src["news_list"], key=hit)
            if hit(best) or norm(kw) == norm(it["seed"]):
                src = {**src, "news": best["title"], "news_source": best["source"]}
            else:
                src = {**src, "news": ""}
        why.append(f"오늘 {src.get('section', '')} 뉴스에서 '{it['seed']}' 관련 보도가 "
                   + (f"{src['count']}건 이상 나왔습니다." if src.get("count", 2) >= 2 else "나왔습니다.")
                   + (f" 기사: “{src['news']}”" + (f"({src['news_source']})" if src.get("news_source") else "") + "." if src.get("news") else "")
                   + " 뉴스로 관심이 생긴 사람들이 쉽게 풀어 쓴 설명 글을 찾는 시점입니다.")
    elif it["kind"] == "civic":
        en = date.fromisoformat(src["end"])
        if src.get("days_to_start", 0) > 0:
            why.append(f"'{src['civic']}' 시기가 {src['days_to_start']}일 뒤 시작됩니다. {src['note']} 시작 전에 미리 올려 두면 검색이 몰릴 때 노출되기 좋습니다.")
        else:
            why.append(f"지금은 '{src['civic']}' 기간입니다. {src['note']} 마감({en.month}월 {en.day}일)까지 {src['days_left']}일 남아, 마감 전 확인하려는 사람이 많은 때입니다.")
    elif it["kind"] == "watch":
        why.append(f"관심 키워드 '{src.get('watch', it['seed'])}'에서 '{kw}' 검색이 나타나고 있습니다. "
                   "일정이 발표되기 전후로 검색이 몰리는 유형이라, 먼저 써 두면 상위 노출을 선점하기 좋습니다.")
    elif it["kind"] == "preempt":
        why.append(f"'{kw}'{josa(kw, '은', '는')} 다가오는 일정을 미리 찾는 검색어입니다. "
                   "날짜가 가까워질수록 검색이 늘어나는 유형이라 미리 써 두면 유리합니다.")
    elif it["kind"] == "mine":
        why.append(f"내 블로그에 사람을 데려온 검색어 '{it['seed']}'에서 넓힌 키워드입니다. "
                   "이미 검색 노출이 되는 주제라, 이어지는 글을 쓰면 유입을 늘리기 쉽습니다.")
    else:
        eg = src.get("evergreen") or {}
        if eg.get("verdict") in ("상시", "대체로 상시"):
            why.append(f"'{it['seed']}'{josa(it['seed'], '은', '는')} 상시 키워드 검증을 통과했습니다: {eg.get('reason', '')}"
                       " 유행을 타지 않아 한 번 써 두면 오래 유입이 들어오는 글감입니다.")
        else:
            why.append(f"'{it['seed']}'{josa(it['seed'], '은', '는')} 계절과 상관없이 꾸준히 찾는 주제입니다.")
    if m.get("growth") is not None:
        g = m["growth"]
        why.append(f"네이버 검색어 트렌드 기준 최근 7일 검색량이 직전 3주보다 {abs(g):.0f}% {'늘었' if g >= 0 else '줄었'}습니다.")
    if m.get("volume"):
        why.append(f"월간 검색수는 약 {m['volume']:,}회입니다.")

    # 무엇을
    words_kw = kw.split()
    # 연관어 정리: 지난 달 키워드, 끝말이 잘려 다른 뜻이 된 것('용인시 축제'→'용인시 축산') 제외
    good_rel = [r for r in it.get("related", []) if norm(r) != norm(kw) and not past_month(r)
                and (len(words_kw) < 2 or norm(words_kw[-1]) in norm(r) or norm(kw) in norm(r))]
    it = {**it, "related": good_rel}
    rel = good_rel[:2]
    content = f"{what}{josa(what, '을', '를')} 한 글에 정리합니다."
    if rel:
        content += " 함께 많이 찾는 " + ", ".join(f"'{r}'" for r in rel) + "까지 다루면 검색 유입을 넓힐 수 있습니다."

    # 어떻게 차별화
    total, rec = m.get("blog_total"), m.get("recent7")
    narrower = [r for r in it.get("related", []) if norm(kw) in norm(r) and len(norm(r)) > len(norm(kw))]
    longer = min(narrower, key=len) if narrower else None
    if total is None:
        angle = "경쟁 데이터가 없습니다(설정에서 네이버 키를 넣으면 표시). 직접 찍은 사진과 경험담 위주로 쓰는 것을 권장합니다."
    elif total < 30_000:
        angle = f"관련 블로그 글이 {total:,}건으로 적은 편이라, 기본 정보만 충실히 정리해도 상위 노출을 노려볼 만합니다."
    elif total < 300_000:
        angle = f"관련 글이 {total:,}건으로 경쟁은 보통입니다. 직접 찍은 사진, 날짜가 들어간 최신 정보로 차별화하세요."
    else:
        angle = f"관련 글이 {total:,}건으로 경쟁이 치열합니다."
        angle += (f" '{kw}'보다 범위를 좁힌 '{longer}'{josa(longer, '을', '를')} 제목 앞에 두는 편이 유리합니다." if longer
                  else " 지역·대상·상황을 좁혀 제목을 잡는 편이 유리합니다.")
    if rec is not None and rec >= 30:
        angle += f" 최근 7일에만 새 글이 {'100건 이상' if m.get('recent7_capped') else f'{rec}건'} 올라왔습니다. 지금 한창 쓰이는 주제라 빨리 올리는 게 좋습니다."

    flag = (EVERGREEN_META.get(norm(kw)) or EVERGREEN_META.get(norm(it["seed"])) or {}).get("flag")
    if it["kind"] == "civic":
        flag = "ymyl" if src.get("ymyl") else None
        angle += " 날짜·금액은 그해 공식 공고(기관 홈페이지)로 확인하고, 글에 '○월 ○일 기준'을 적어 두세요."
    if flag in FLAG_TEXT:
        angle += " " + FLAG_TEXT[flag]
    if any(w in kw for w in FOCUS_NOAD):
        angle += " " + FLAG_TEXT["noad"]
    titles, outline, _ = make_titles(kw, y, cat)
    if it["kind"] == "trend" and norm(kw) == norm(it["seed"]):
        titles = [f"{kw} 뭐길래 다들 찾을까? 핵심만 정리", f"요즘 화제인 {kw}, 무슨 일인지 정리했어요"]
        outline = ["무슨 일인지", "왜 화제인지", "알아두면 좋은 점"]
    if news_style:
        nb = news_brief_of(src.get("section"))
        tpls = nb[3]
        if norm(kw) != norm(it["seed"]) and "무슨 일" in tpls[0]:
            tpls = ["{q} 쉽게 정리, 꼭 알아둘 핵심", tpls[1], "{y} {q} 정리"]
        titles = [re.sub(r"(\S+) \1(?=[\s·,?]|$)", r"\1", t.format(q=kw, y=y)) for t in tpls]
        outline = list(nb[4])
    full_outline = [f"들어가며: 요즘 '{kw}' 많이 찾는 이유"] + outline + ["마무리: 요약"]

    season_line = {"trend": "요즘 여기저기서 이야기가 많아서", "season": f"{today.month}월이 되니 주변에서도 많이 물어보셔서",
                   "evergreen": "늘 궁금해하시는 분들이 많아서",
                   "mine": "이웃분들이 많이 물어보셔서", "news": "뉴스를 보고 궁금해하시는 분들이 많아서"}.get(it["kind"], "궁금해하시는 분들이 많아서")
    intro = (f"요즘 '{kw}' 찾아보시는 분들 많으시죠? {season_line} 직접 알아보고 정리해 봤어요. "
             f"이 글 하나로 {promise}까지 한 번에 확인해 보세요.")
    tags = []
    for t in [kw] + it.get("related", []) + [it["seed"]] + ([sub] if sub in TOPICS else []):
        t = "#" + re.sub(r"[^\w가-힣]", "", t.replace(" ", ""))
        if len(t) > 1 and t not in tags:
            tags.append(t)
    if news_style:
        sec_name = it.get("src", {}).get("section", "")
        one_line = (f"오늘 {sec_name} 뉴스 ‘{it['seed']}’ 이슈를 " if norm(kw) != norm(it["seed"]) else f"오늘 {sec_name} 뉴스에 나온 ‘{kw}’, ") + \
                   f"{promise} 중심으로 쉽게 풀어 주는 글"
    elif reader.startswith("'"):  # 의도가 뚜렷하지 않은 키워드
        one_line = f"'{kw}'{josa(kw, '을', '를')} 찾는 사람이 궁금해할 {promise}{josa(promise, '을', '를')} 한 번에 정리하는 글"
    else:
        one_line = f"{reader}{josa(reader, '을', '를')} 위해 {promise}{josa(promise, '을', '를')} 정리하는 글"
    return {"one_line": one_line, "why": " ".join(why), "reader": reader,
            "content": content, "angle": angle, "titles": titles, "outline": full_outline,
            "intro": intro, "tags": tags[:10]}


# ------------------------------------------------------------------ 분석 파이프라인

def black_friday(y):
    d = date(y, 11, 1)
    return d + timedelta(days=(4 - d.weekday()) % 7 + 21)  # 11월 넷째 금요일


# (행사 이름 패턴, 연도 → 날짜). 행사가 지나면 '날짜·선물·준비물'처럼 행사 전에 찾는 키워드는 뺌
PAST_EVENTS = [
    (r"수능|수학능력시험", lambda y: suneung_day(y)),
    (r"빼빼로", lambda y: date(y, 11, 11)),
    (r"블랙프라이데이|블프", black_friday),
    (r"크리스마스|성탄절", lambda y: date(y, 12, 25)),
    (r"동지", lambda y: date(y, 12, 22)),
    (r"할로윈|핼러윈", lambda y: date(y, 10, 31)),
    (r"추석", lambda y: None), (r"설날", lambda y: None),
]
PRE_EVENT_WORDS = re.compile(r"날짜|언제|디데이|d-?day|D-\d|몇일|며칠|시간표|선물|도시락|준비물|응원|입실|예약|사전|카운트다운|전날|당일|이벤트|세일|할인|선물세트|트리|케이크 예약|코디|데이트")


def past_event(kw, today=None):
    """이미 지난 행사(최근 45일)의 '행사 전' 키워드인지. 예: 수능 끝난 뒤의 '2026 수능 날짜'."""
    today = today or datetime.now(KST).date()
    for pat, fn in PAST_EVENTS:
        if not re.search(pat, kw):
            continue
        d = fn(today.year)
        if not d or not (0 < (today - d).days <= 45):
            continue
        years = [int(x) for x in re.findall(r"(20\d\d)", kw)]
        if any(yy > today.year for yy in years):  # '2027 수능 날짜'처럼 다음 해 것은 유지
            continue
        if PRE_EVENT_WORDS.search(kw) or norm(kw) in {norm(pat.split("|")[0]), norm(f"{today.year} " + pat.split("|")[0])}:
            return True
    return False


def season_seeds_for(today):
    out = []
    months = [today.month] + ([today.month % 12 + 1] if today.day >= 15 else [])
    for mo in months:
        for kw, cats, fixed in SEASON_SEEDS[mo]:
            days_left = None
            if past_event(kw, today):   # 수능·빼빼로데이처럼 이미 지난 행사의 씨앗은 쓰지 않음
                continue
            if fixed:
                yy = today.year + (1 if fixed[0] < today.month else 0)
                days_left = (date(yy, fixed[0], fixed[1]) - today).days
                if days_left < 0 or days_left > 40:
                    continue
            out.append({"seed": kw, "cats": cats, "days_left": days_left, "month": mo})
    return out


def urgency_of(kind, src):
    if kind == "civic":
        left = src.get("days_left", 30)
        return "오늘" if left <= 7 else "이번주" if left <= 21 else "이번달"
    dl = src.get("days_left")
    if dl is not None:
        return "오늘" if dl <= 3 else "이번주" if dl <= 10 else "이번달"
    return {"trend": "오늘", "news": "오늘", "season": "이번달", "mine": "이번주", "watch": "이번주", "preempt": "이번주"}.get(kind, "상시")


def build_seed_plan(cfg, today, trends, news=None):
    m, s, y = today.month, season_of(today.month), today.year
    topics = [t for t in cfg.get("topics", []) if t in TOPICS]
    plan = []  # (topic, topic, seed, kind, src)
    for t in topics:
        for sd in TOPICS[t]:
            plan.append((t, t, sd.format(m=m, s=s, y=y), "evergreen", {}))
    y2 = y + (1 if m >= 10 else 0)
    if cfg.get("include_issues", True):
        for c in civic_active(today):
            for sd in c["seeds"]:
                plan.append((CIVIC_TOPIC, CIVIC_TOPIC, sd.format(y=y, y2=y2), "civic",
                             {"civic": c["name"], "note": c["note"], "end": c["end_date"].isoformat(),
                              "start": c["start_date"].isoformat(), "days_left": c["days_left"],
                              "days_to_start": c["days_to_start"], "ymyl": bool(c.get("ymyl"))}))
    for t, kw, r in evergreen_seeds(topics, today):
        plan.append((t, t, kw, "evergreen", {"evergreen": {k: r.get(k) for k in ("verdict", "reason", "volume", "cv", "yoy") if r.get(k) is not None}}))
    for x in season_seeds_for(today):
        targets = set()
        for c in x["cats"]:
            targets.update([c] + SEASON_EXTRA.get(c, []))
        for t in targets & set(topics):
            plan.append((t, t, x["seed"], "season", {"days_left": x["days_left"], "month": x["month"]}))
    for name, f in FOCUS.items():  # 고단가 중점 분야: 고른 주제와 상관없이 늘 모음(호규상 12/3) · 분야당 하루 2개씩 날마다 돌아가며
        sd = f["seeds"]; k0 = (today.toordinal() * 2) % len(sd)
        for kw in dict.fromkeys([sd[k0], sd[(k0 + 1) % len(sd)]]):
            plan.append((FOCUS_TOPIC, FOCUS_TOPIC, kw, "focus", {"focus": name}))
    for kw in cfg.get("my_keywords", [])[:30]:
        kw = kw.strip()
        if kw and not is_blocked(kw):
            plan.append((MINE_TOPIC, MINE_TOPIC, kw, "mine", {}))
    if cfg.get("include_issues", True):
        for t in [t for t in trends if korean_trend(t) and len(norm(t["keyword"])) > 2]:
            if trend_blocked(t):
                continue
            plan.append((ISSUE_TOPIC, ISSUE_TOPIC, t["keyword"], "trend",
                         {"traffic": t.get("traffic"), "news": t["news"][0]["title"] if t.get("news") else "",
                          "news_source": t["news"][0].get("source") if t.get("news") else ""}))
        for label, rows in (news or {}).items():
            if label == "연예":  # 열애·운세·사생활 기사는 글감 씨앗에서 뺌
                rows = [r for r in rows if not _writer.ENT_NEWS_SKIP.search(r["title"])]
            hts = headline_terms(rows, 40)
            df = {t: c for t, c, _ in hts}
            seeds = []  # (씨앗, 건수, 대표 기사, 관련 기사들)
            for term, cnt, row in hts[:3]:
                seeds.append((term, cnt, row, [r for r in rows if term in (r.get("terms") or [])]))
            # 기사별로 고른 키워드('용인시 축제', '일경험 드림')도 씨앗으로: 한 단어에 몰리지 않게
            for r in rows[:12]:
                if len(seeds) >= 6:
                    break
                k = news_keyword(r["title"], r.get("terms"), label, df)
                if k and len(norm(k)) >= 2 and not is_blocked(k) and all(norm(k) != norm(x[0]) for x in seeds):
                    seeds.append((k, 1, r, [r]))
            for term, cnt, row, same in seeds:
                plan.append((news_topic(label), news_topic(label), term, "news",
                             {"section": label, "count": cnt, "news": row["title"], "news_source": row.get("source", ""),
                              "news_list": [{"title": x["title"], "source": x.get("source", ""), "link": x.get("link", "")} for x in same[:8]]}))
    return plan


def collect_candidates(plan, scale, rng, avoid):
    """자동완성 1단계 + 2단계 확장. 후보마다 노출 순위·횟수로 '자동완성 지수'를 계산."""
    cache = {}

    def fetch_all(queries, label, base_pct, span):
        queries = [q for q in dict.fromkeys(queries) if q not in cache]
        done = 0

        def job(q):
            try:
                time.sleep(rng.random() * 0.2)
                return q, naver_autocomplete(q)
            except Exception:
                return q, None

        with ThreadPoolExecutor(max_workers=4) as ex:
            for q, res in ex.map(job, queries):
                cache[q] = res
                done += 1
                if done % 10 == 0 or done == len(queries):
                    progress(f"{label} ({done}/{len(queries)})", base_pct + span * done / max(1, len(queries)))

    log(f"1단계: 씨앗 키워드 {len(set(p[2] for p in plan))}개로 네이버 자동완성 수집")
    fetch_all([p[2] for p in plan], "키워드 수집 1차", 5, 20)

    cands = {}  # norm(keyword) -> candidate
    expand = []

    def add(cat, sub, seed, kind, src, q, pos, depth, parent):
        if kind == "news":
            src = news_src_for(src, q) or src
        k = norm(q)
        c = cands.get(k)
        echo = k == norm(parent)  # 검색어 자기 자신이 1순위로 나오는 건 수요 근거가 아님
        score = None if echo else max(0.0, 100 - pos * 8) * (0.85 if depth == 2 else 1.0)
        if c is None:
            cands[k] = {"keyword": q, "cat": cat, "sub": sub, "seed": seed, "kind": kind, "src": src,
                        "ac_best": score, "ac_hits": 0 if echo else 1, "depth": depth, "related": [], "parent": parent}
        else:
            if not echo:
                c["ac_hits"] += 1
                c["ac_best"] = max(c["ac_best"] or 0, score)
            # 시즌·실시간 출처가 상시보다 우선
            prio = {"trend": 3, "watch": 3, "news": 2, "mine": 2, "season": 1, "preempt": 1}
            if prio.get(kind, 0) > prio.get(c["kind"], 0):
                c.update(cat=cat, sub=sub, seed=seed, kind=kind, src=src)

    def valid(x, head):
        return ((head in x or head in x.replace(" ", "")) and not is_blocked(x) and not is_sentence(x)
                and not looks_like_name(x, head) and len(x) <= 30)

    def fits(kind, src, x):  # 뉴스에서 나온 검색어는 그 기사와 맞는 것만
        return kind != "news" or news_src_for(src, x) is not None

    for cat, sub, seed, kind, src in plan:
        res = cache.get(seed) or []
        head = seed.split()[0]
        sugg = [x for x in res if valid(x, head) and fits(kind, src, x)]
        if kind == "trend" and norm(seed) not in {norm(x) for x in sugg}:
            sugg = [seed] + sugg
        for pos, x in enumerate(sugg):
            add(cat, sub, seed, kind, src, x, pos, 1, seed)
        # 관련어 기록
        for x in sugg:
            cands[norm(x)]["related"] = [r for r in sugg if norm(r) != norm(x)][:6]
        longer = [x for x in sugg if norm(x) != norm(seed)]
        for x in longer[: scale["depth2"]]:
            expand.append((cat, sub, seed, kind, src, x))

    if expand:
        log(f"2단계: 연관 검색어 {len(expand)}개로 한 단계 더 수집")
        fetch_all([e[5] for e in expand], "키워드 수집 2차 (연관어 확장)", 25, 25)
        for cat, sub, seed, kind, src, parent in expand:
            res = cache.get(parent) or []
            head = parent.split()[0]
            sugg = [x for x in res if valid(x, head) and norm(x) != norm(parent) and fits(kind, src, x)]
            for pos, x in enumerate(sugg):
                add(cat, sub, seed, kind, src, x, pos, 2, parent)
                c = cands[norm(x)]
                if not c["related"]:
                    c["related"] = [parent] + [r for r in sugg if norm(r) != norm(x)][:5]

    ok = sum(1 for v in cache.values() if v is not None)
    for c in cands.values():
        # 이 키워드로 검색했을 때 딸려 나오는 연관 검색어 수 (많을수록 검색이 활발하다는 신호)
        kids = cache.get(c["keyword"])
        head = c["keyword"].split()[0]
        c["ac_children"] = len([x for x in kids if valid(x, head)]) if kids else None
        pos = c["ac_best"] if c["ac_best"] is not None else 55.0
        hits = min(100, c["ac_hits"] * 25)
        kid = min(100, c["ac_children"] * 10) if c["ac_children"] is not None else 50
        c["ac_index"] = round(0.6 * pos + 0.25 * hits + 0.15 * kid, 1)
        c["fresh_penalty"] = norm(c["keyword"]) in avoid
    return list(cands.values()), len(cache), ok


def percentile_map(values):
    """값 → 0~100 백분위."""
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return lambda v: None
    n = len(vals)

    def f(v):
        if v is None:
            return None
        lo = sum(1 for x in vals if x < v)
        eq = sum(1 for x in vals if x == v)
        return round(100 * (lo + 0.5 * eq) / n, 1)
    return f


def fit_score(it):
    """글감 적합도: 검색 의도가 뚜렷하고, 분야에 맞고, 2~4어절 롱테일일수록 블로그 글로 쓰기 좋음."""
    kw = it["keyword"]
    words = len(kw.split())
    s = 40 + (25 if it.get("intent") else 0) + (15 if any(h in kw for h in CAT_HINTS.get(it["cat"], GENERIC_HINTS)) else 0)
    s += -15 if words == 1 and len(kw) <= 4 else 15 if 2 <= words <= 4 else 5
    return max(0, min(100, s))


# ---------- 네이버 블로그 새 글 주제(호규상 2026-12-28 "주제를 금리/세금/혜택/지원금/교육/시험으로 줄이자. 그럼 여행은 쓰지 말자. 맛집이랑", "일단 집중하고 나중에 다른 것도 늘리는 쪽?") ----------
# 주제는 data/naver_topics.json 한 곳에서만 정함(저장소에서 읽어 판을 올리지 않아도 바뀜). 호규상이 직접 주제를 넣어 쓰는 글·워드프레스 몫은 막지 않음.
NAVER_TOPICS_FILE = "data/naver_topics.json"
_naver_topics = {"at": 0.0, "conf": None}


def naver_topics(refresh=False):
    if refresh or not _naver_topics["conf"] or time.time() - _naver_topics["at"] > 3600:
        _naver_topics.update(at=time.time(), conf=_repo_json(NAVER_TOPICS_FILE))
    return _naver_topics["conf"] or {}


def naver_topic_of(c, conf=None):
    """글감이 드는 네이버 주제 이름(없으면 ''). 상시 목록 글감은 목록에 적힌 주제(focus)·분야(cats)로, 나머지는 키워드 낱말로."""
    conf = conf if conf is not None else naver_topics()
    ts = conf.get("topics") or []
    t, kw = c.get("eg_hub"), c.get("keyword", "")
    if t:
        mine = [t.get("focus") or ""] + (t.get("focus") or "").split("·")  # '혜택·지원금'처럼 둘을 묶은 주제도, '창업·자영업'처럼 이름에 가운뎃점이 든 주제도
        return next((x["name"] for x in ts if x["name"] in mine or t.get("cat") in (x.get("cats") or [])), "")
    if _is_travel(c):
        return "여행" if any(x["name"] == "여행" for x in ts) else ""
    if conf.get("skip") and re.search(conf["skip"], kw):
        return ""
    return next((x["name"] for x in ts if x.get("rx") and re.search(x["rx"], kw)), "")


# 네이버 홈페이지 글 하루 1편(호규상 2026-12-29 "내 사이트들의 홍보가 우선이고 관련된 주제를 항상 하루에 1개 이상은 넣을 것. 모든 사이트를 통틀어서 1개고 너무 자주 넣으면 역효과가 있을 것.
# 문제는 글들의 퀄리티와 주제성.", "그리고 항속성."). 글감 → 이을 쪽은 data/naver_sites.json 한 곳에서만 정함(저장소에서 읽어 판을 올리지 않아도 바뀜).
NAVER_SITES_FILE = "data/naver_sites.json"


def naver_site_link(c, conf):
    """상시 목록 글감 → 그 주제를 실제로 다루는 홈페이지 쪽 {site, host, title, url}. 설정에 적힌(확인한) 글감만, 없으면 None."""
    i = (c.get("eg_hub") or {}).get("id")
    return next(({"site": s["name"], "host": s["host"], "title": p["title"], "url": p["url"]} for s in conf.get("sites") or [] for p in s.get("pages") or [] if i and i in p["ids"]), None)


def pick_top(items):
    """오늘 쓸 글 TOP 10 id 목록: 급한 공공 일정 2개 → 네이버 새 글 주제(호규상 12/28) → 나머지. 각각 고단가 중점 키워드 먼저(호규상 12/3, 분야마다 최대 2개), 그 밖은 주제당 최대 2개·뉴스 최대 3개."""
    top, per = [], {}
    civic_now = sorted([c for c in items if c["topic"] == CIVIC_TOPIC and c["src"].get("days_left", 99) <= 21],
                       key=lambda c: (not naver_topic_of(c), c["src"].get("days_left", 99), -c["score"]))
    seen_ev = set()
    for c in civic_now:
        if c["src"].get("civic") in seen_ev or len(top) >= 2:
            continue
        seen_ev.add(c["src"].get("civic"))
        top.append(c["id"])
        per[CIVIC_TOPIC] = per.get(CIVIC_TOPIC, 0) + 1
    news_names = {news_topic(l) for _, l in NEWS_SECTIONS}
    conf = naver_topics()
    for c in sorted(items, key=lambda c: (not naver_topic_of(c, conf), not c.get("focus"), -c["score"])):  # 네이버 새 글 주제 안에서 중점 키워드를 먼저(호규상 12/28·12/3) · 중점은 주제 대신 중점 분야마다 최대 2개
        slot = "focus:" + c["focus"] if c.get("focus") else c["topic"]
        if c["id"] in top or per.get(slot, 0) >= 2:
            continue
        if c.get("focus"):
            per[slot] = per.get(slot, 0) + 1
            top.append(c["id"])
            if len(top) == 10:
                break
            continue
        if c["topic"] in news_names and per.get("_news", 0) >= 3:
            continue
        per[c["topic"]] = per.get(c["topic"], 0) + 1
        if c["topic"] in news_names:
            per["_news"] = per.get("_news", 0) + 1
        top.append(c["id"])
        if len(top) == 10:
            break
    return top


def score_items(items):
    """기회 점수와 계산 근거."""
    vol_p = percentile_map([math.log10(i["metrics"]["volume"] + 1) for i in items if i["metrics"].get("volume") is not None])
    blog_p = percentile_map([math.log10(i["metrics"]["blog_total"] + 1) for i in items if i["metrics"].get("blog_total") is not None])
    sat_p = percentile_map([i["metrics"]["blog_total"] / max(i["metrics"]["volume"], 10) for i in items
                            if i["metrics"].get("blog_total") is not None and i["metrics"].get("volume")])
    idx_p = percentile_map([i["metrics"].get("dl_index") for i in items if i["metrics"].get("dl_index") is not None])
    for it in items:
        mt = it["metrics"]
        parts, notes = {}, []
        # 수요
        if mt.get("volume") is not None:
            parts["demand"] = vol_p(math.log10(mt["volume"] + 1))
            notes.append(f"수요 {parts['demand']:.0f}: 월간 검색수 {mt['volume']:,}회의 전체 후보 내 백분위")
        elif mt.get("dl_index") is not None:
            parts["demand"] = idx_p(mt["dl_index"])
            notes.append(f"수요 {parts['demand']:.0f}: 데이터랩 검색 지수의 백분위")
        else:
            parts["demand"] = it["ac_index"]
            notes.append(f"수요 {parts['demand']:.0f}: 자동완성 노출 순위·노출 횟수 {it['ac_hits']}회·딸린 연관어 "
                         f"{it['ac_children'] if it['ac_children'] is not None else '?'}개로 추정 (추정)")
        # 상승세
        if mt.get("growth") is not None:
            parts["growth"] = round(max(0, min(100, (mt["growth"] + 30) / 1.3)), 1)
            notes.append(f"상승세 {parts['growth']:.0f}: 최근 7일 검색량 변화 {mt['growth']:+.0f}% (-30%→0점, +100%→100점)")
        else:
            dl = it["src"].get("days_left")
            parts["growth"] = {"trend": 80, "news": 72, "watch": 70, "preempt": 65, "mine": 65, "focus": 60,
                               "season": 75 if dl is not None and dl <= 14 else 60}.get(it["kind"], 40)
            notes.append(f"상승세 {parts['growth']:.0f}: " + {"trend": "오늘 급상승 검색어", "season": "이달의 시즌 이슈",
                                                            "evergreen": "상시 수요 주제", "mine": "내 블로그 유입어", "focus": "고단가 중점 분야",
                                                            "watch": "관심 키워드의 예고성 검색어", "preempt": "다가오는 일정 검색어",
                                                            "news": "오늘 분야별 뉴스에 반복 등장"}.get(it["kind"], "상시 수요 주제") + " 기준 기본값 (추정)")
        # 경쟁 (높을수록 경쟁 심함)
        if mt.get("blog_total") is not None and mt.get("volume"):
            parts["competition"] = sat_p(mt["blog_total"] / max(mt["volume"], 10))
            notes.append(f"경쟁 {parts['competition']:.0f}: 블로그 글 수 ÷ 월간 검색수 = {mt['blog_total'] / max(mt['volume'], 10):.1f}의 백분위")
        elif mt.get("blog_total") is not None:
            parts["competition"] = blog_p(math.log10(mt["blog_total"] + 1))
            notes.append(f"경쟁 {parts['competition']:.0f}: 블로그 글 {mt['blog_total']:,}건의 백분위")
        elif mt.get("comp"):
            parts["competition"] = {"높음": 80, "중간": 50, "낮음": 20}.get(mt["comp"], 50)
            notes.append(f"경쟁 {parts['competition']:.0f}: 검색광고 경쟁 정도 '{mt['comp']}'")
        parts["fit"] = fit_score(it)
        notes.append(f"글감 적합도 {parts['fit']:.0f}: " + ", ".join(
            x for x in [("검색 의도 뚜렷함" if it.get("intent") else "검색 의도 불분명"),
                        ("분야와 잘 맞음" if any(h in it["keyword"] for h in CAT_HINTS.get(it["cat"], GENERIC_HINTS)) else ""),
                        f"{len(it['keyword'].split())}어절"] if x))
        weights = {"demand": 0.35, "growth": 0.25, "competition": 0.25, "fit": 0.15}
        tot_w = sum(w for k, w in weights.items() if parts.get(k) is not None)
        s = 0.0
        for k, w in weights.items():
            if parts.get(k) is not None:
                s += (100 - parts[k] if k == "competition" else parts[k]) * w
        score = s / tot_w if tot_w else 0
        if it.get("fresh_penalty"):
            score *= 0.8
            notes.append("최근 3일 안에 상위 추천된 키워드라 20% 감점")
        it["score"] = round(score, 1)
        it["parts"] = parts
        it["score_notes"] = notes
        it["score_formula"] = ("수요 35% + 상승세 25% + (100-경쟁) 25% + 글감 적합도 15%" if "competition" in parts
                               else "수요 47% + 상승세 33% + 글감 적합도 20% (경쟁 데이터 없음, 비율 재조정)")


def measure(cfg, items, today, rng, sources, pct_from=55, pct_to=90):
    """선택된 키워드의 실측 수치를 채움 (키가 있는 만큼)."""
    for c in items:
        c.setdefault("metrics", {})
    if not items:
        return
    if has_searchad(cfg):
        progress("월간 검색수 조회", pct_from)
        log("네이버 검색광고: 월간 검색수 조회 중…")
        try:
            vols = searchad_volumes(cfg, [c["keyword"] for c in items])
            for c in items:
                v = vols.get(norm(c["keyword"]))
                if v:
                    c["metrics"].update(volume=v["total"], volume_pc=v["pc"], volume_mobile=v["mobile"], comp=v["comp"])
            sources["월간 검색수"] = {"ok": True, "note": f"{len(vols)}개 키워드"}
        except Exception as e:
            sources["월간 검색수"] = {"ok": False, "note": key_error_text(e, "검색광고")}
    else:
        sources["월간 검색수"] = {"ok": False, "note": "검색광고 키 필요", "missing": True}

    if has_naver(cfg):
        log("블로그 발행량·최근 7일 새 글·지식iN 질문 수 측정 중…")
        done, fails, first_err = 0, 0, None

        def bjob(c):
            try:
                time.sleep(rng.random() * 0.3)
                return c, blog_stats(cfg, c["keyword"], today), None
            except Exception as e:
                return c, None, e

        span = (pct_to - pct_from) * 0.75
        with ThreadPoolExecutor(max_workers=3) as ex:
            for c, st, err in ex.map(bjob, items):
                done += 1
                if st:
                    c["metrics"].update(blog_total=st["total"], recent7=st["recent7"], recent7_capped=st["recent7_capped"],
                                        kin_total=st.get("kin_total"), daum_total=st.get("daum_total"))
                    c["top_posts"] = st["top"]
                else:
                    fails += 1
                    first_err = first_err or err
                if done % 8 == 0:
                    progress(f"블로그 경쟁도 측정 ({done}/{len(items)})", pct_from + 3 + span * done / len(items))
        ok = done - fails
        sources["블로그 발행량"] = {"ok": ok > 0, "note": f"{ok}개 측정" if ok else key_error_text(first_err, "API HUB")}

        progress("검색어 트렌드 조회", pct_from + 3 + span)
        # 데이터랩은 하루 1,000회 한도 → 1차 순위 상위 일부만
        targets = sorted(items, key=lambda c: -c.get("_pre", 0))[:min(len(items), 80)]
        log(f"네이버 검색어 트렌드: {len(targets)}개 키워드 추이 조회 중…")
        try:
            dl, period = datalab_trends(cfg, [c["keyword"] for c in targets], today)
            for c in targets:
                d = dl.get(norm(c["keyword"]))
                if d:
                    c["metrics"].update(growth=d["growth"], dl_index=d["index"])
            sources["검색어 트렌드"] = {"ok": True, "note": f"{len(dl)}개 · {period}"}
        except Exception as e:
            sources["검색어 트렌드"] = {"ok": False, "note": key_error_text(e, "API HUB")}
    else:
        sources["블로그 발행량"] = {"ok": False, "note": "API HUB 키 필요", "missing": True}
        sources["검색어 트렌드"] = {"ok": False, "note": "API HUB 키 필요", "missing": True}


def measure_one(keyword):
    """기획안을 열었는데 수치가 비어 있을 때: 그 키워드만 지금 다시 측정."""
    cfg = load_config()
    today = datetime.now(KST).date()
    it = {"keyword": keyword, "metrics": {}, "_pre": 0}
    sources = {}
    measure(cfg, [it], today, random.Random(), sources)
    errors = [f"{k}: {v['note']}" for k, v in sources.items() if not v.get("ok")]
    return {"keyword": keyword, "metrics": it["metrics"], "top_posts": it.get("top_posts", []), "errors": errors,
            "keys": {"searchad": has_searchad(cfg), "naver": has_naver(cfg)}}


def key_error_text(e, name):
    if isinstance(e, urllib.error.HTTPError):
        return {401: f"{name} 키가 맞지 않아요", 403: f"{name}에서 이 API 사용 신청이 필요해요",
                429: "오늘 호출 한도를 넘었어요"}.get(e.code, f"{name} 오류 {e.code}")
    return f"{name} 연결 실패" if e else f"{name} 실패"


def site_fit(kw, cfg):
    site = cfg.get("site") or {}
    if not site.get("name"):
        return None
    for offer in site.get("offers", []):
        if any(w in kw for w in OFFER_TRIGGERS.get(offer, [offer])):
            return offer
    return None


def tool_fit(kw, cfg):
    """내 사이트 도구(예: 떠나셈 재산세 계산기) 중 이 키워드와 연결되는 것. 가장 길게 맞는 검색어 우선."""
    k = norm(kw)
    best, blen = None, 0
    for t in cfg.get("site_tools") or []:
        for w in t.get("keywords") or []:
            n = norm(w)
            if n and n in k and len(n) > blen:
                best, blen = t, len(n)
    return dict(best) if best else None


def site_plan(it, offer, cfg):
    site = cfg["site"]
    name, url, kw = site["name"], site.get("url", ""), it["keyword"]
    action = OFFER_ACTION.get(offer, "확인")
    where = {"티켓팅": "‘예매 일정’ 단락 바로 아래", "콘서트": "‘예매 일정·가격’ 단락 바로 아래",
             "가볼만한곳": "추천 장소 소개가 끝나는 곳"}.get(it.get("intent"), "핵심 정보를 정리한 단락 바로 뒤")
    return {
        "offer": offer,
        "placement": f"{where}와 글 마지막, 두 곳에 링크를 넣으세요.",
        "ctas": [f"{name}에서 {kw} 바로 {action}하기 →", f"{kw}, {name}에서 한 번에 {action}할 수 있어요",
                 f"👉 {name} 바로가기{(': ' + url) if url else ''}"],
        "section": f"{name}에서 {action}하는 방법",
        "caution": "링크는 1~2개만 넣고, 링크 앞뒤로 직접 정리한 정보를 충분히 쓰세요. "
                   "정보 없이 외부 링크만 많은 글은 네이버 검색에서 품질이 낮게 평가될 수 있습니다(일반적으로 알려진 경향).",
    }


_myblog_cache = {"at": 0, "id": "", "posts": [], "error": ""}


def _naver_add_date(s):
    """네이버 전체 글 목록의 addDate: '2026. 11. 28.' 또는 '8분 전'·'3시간 전'."""
    m = re.match(r"(\d{4})\. (\d{1,2})\. (\d{1,2})\.", s or "")
    if m:
        return date(*map(int, m.groups())).isoformat()
    now = datetime.now(KST)
    m = re.match(r"(\d+)(분|시간) 전", s or "")
    if m:
        n = int(m.group(1))
        return (now - (timedelta(minutes=n) if m.group(2) == "분" else timedelta(hours=n))).date().isoformat()
    return now.date().isoformat()


def my_blog_posts(cfg, refresh=False):
    """내 네이버 블로그 글. 공개 전체 글 목록(PostTitleListAsync)을 기준으로 하고, 안 되면 RSS(최근 50편). 1시간 캐시.
    전체 목록을 쓰는 까닭: RSS 50편만 보면 그보다 오래된 같은 주제 글을 놓친다(naver blog 실제 실수 · 허브 COMMON_RULES 13번)."""
    bid = re.sub(r"[^\w\-]", "", (cfg.get("blog_id") or "").strip().split("/")[-1])
    if not bid:
        return []
    if not refresh and _myblog_cache["id"] == bid and time.time() - _myblog_cache["at"] < 3600:
        return _myblog_cache["posts"]
    posts, err = [], ""
    try:
        for page in range(1, 41):  # 30편씩 최대 1,200편
            raw = http_get(f"https://blog.naver.com/PostTitleListAsync.naver?blogId={bid}&currentPage={page}&countPerPage=30", timeout=12)
            d = json.loads(raw.replace("\\'", "'"))
            lst = d.get("postList") or []
            for p in lst:
                t = urllib.parse.unquote_plus(p.get("title") or "").strip()
                if t:
                    posts.append({"title": html.unescape(t), "date": _naver_add_date(p.get("addDate", "")),
                                  "link": f"https://blog.naver.com/{bid}/{p.get('logNo', '')}", "category": ""})
            if not lst or page * 30 >= int(d.get("totalCount") or 0):
                break
    except Exception:
        posts = []
    if not posts:
        try:
            root = ET.fromstring(http_get(f"https://rss.blog.naver.com/{bid}.xml", timeout=10))
            for it in root.iter("item"):
                t = strip_tags(it.findtext("title") or "").strip()
                if t:
                    pub = ""
                    try:
                        pub = parsedate_to_datetime(it.findtext("pubDate")).astimezone(KST).date().isoformat()
                    except Exception:
                        pass
                    posts.append({"title": t, "date": pub, "link": (it.findtext("link") or "").strip(),
                                  "category": strip_tags(it.findtext("category") or "").strip()})
        except Exception as e:
            err = f"내 블로그 글을 읽지 못했어요({type(e).__name__}). 블로그 ID와 공개 설정을 확인해 주세요."
    _myblog_cache.update(at=time.time(), id=bid, posts=posts, error=err)
    return posts


# ---------- 네이버 블로그 글 읽기 (스마트에디터 ONE → 초안 형식) ----------
def _nv_text(fragment):
    t = re.sub(r"<br\s*/?>", "\n", fragment)
    t = re.sub(r"</p>", "\n", t)
    t = re.sub(r"<(b|strong)[^>]*>(.*?)</\1>", lambda m: "**" + strip_tags(m.group(2)).strip() + "**" if strip_tags(m.group(2)).strip() else "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", "", t)
    t = html.unescape(t).replace("​", "").replace("\xa0", " ")
    return "\n".join(l.rstrip() for l in t.splitlines())


def naver_post_ref(url_or_id):
    """URL에서 blogId·logNo 추출 (blog.naver.com/아이디/번호, PostView, m.blog 모두)."""
    u = str(url_or_id).strip()
    m = re.search(r"blogId=([\w-]+).*?logNo=(\d+)", u) or re.search(r"blog\.naver\.com/([\w-]+)/(\d+)", u)
    return (m.group(1), m.group(2)) if m else (None, None)


def fetch_naver_post(url):
    """공개 네이버 블로그 글을 읽어 {title, text(초안 형식), stats} 반환."""
    bid, no = naver_post_ref(url)
    if not bid:
        raise ValueError("네이버 블로그 글 주소가 아니에요 (예: https://blog.naver.com/아이디/글번호)")
    raw = http_get(f"https://blog.naver.com/PostView.naver?blogId={bid}&logNo={no}", timeout=15)
    h = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    title = ""
    mt = re.search(r'<div class="se-module se-module-text se-title-text">(.*?)</div>', h, re.S) or re.search(r"<title>(.*?)</title>", h, re.S)
    if mt:
        title = re.sub(r"\s*:\s*네이버 블로그\s*$", "", _nv_text(mt.group(1)).strip())
    start = h.find('class="se-main-container"')
    if start < 0:
        raise ValueError("글 본문을 찾지 못했어요 (비공개이거나 예전 편집기로 쓴 글일 수 있어요)")
    body = h[start:]
    end = re.search(r'<div class="(post_footer_contents|post-btn|wrap_postcomment)', body)
    body = body[:end.start()] if end else body
    parts = re.split(r'(?=<div class="se-component se-)', body)
    out, st = [], {"headings": 0, "images": 0, "tables": 0, "quotes": 0, "font_sizes": {}}
    for p in parts:
        m = re.match(r'<div class="se-component se-(\w+)', p)
        if not m:
            continue
        kind = m.group(1)
        for fs in re.findall(r"se-fs-fs(\d+)", p):
            st["font_sizes"][fs] = st["font_sizes"].get(fs, 0) + 1
        if kind == "sectionTitle":
            st["headings"] += 1
            out.append("## " + _nv_text(p).strip().replace("\n", " "))
        elif kind == "quotation":
            st["quotes"] += 1
            q = [l for l in _nv_text(p).splitlines() if l.strip()]
            out.append("\n".join("> " + l.strip() for l in q))
        elif kind == "table":
            st["tables"] += 1
            rows = []
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", p, re.S):
                cells = [_nv_text(c).strip().replace("\n", " ") for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                if cells:
                    rows.append("| " + " | ".join(cells) + " |")
            if rows:
                rows.insert(1, "| " + " | ".join([":---"] * (rows[0].count("|") - 1)) + " |")
                out.append("\n".join(rows))
        elif kind in ("image", "imageGroup", "imageStrip"):
            st["images"] += 1
            cap = re.search(r'<div class="se-module se-module-text se-caption">(.*?)</div>', p, re.S)
            out.append("[📸 이미지" + (": " + _nv_text(cap.group(1)).strip() if cap else "") + "]")
        elif kind == "horizontalLine":
            out.append("---")
        elif kind in ("text", "oglink", "placesMap"):
            t = _nv_text(p).strip()
            if t:
                out.append(t)
    text = "\n\n".join(x for x in out if x.strip())
    text = re.sub(r"\*\*\s*\*\*", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    st["chars"] = len(re.sub(r"\s+", "", text))
    return {"title": title, "text": text, "stats": st, "url": f"https://blog.naver.com/{bid}/{no}"}


def parse_ledger_csv(text):
    """콘텐츠 장부 CSV(허브 ledger.csv · 공개 사본 ledger_public.csv) → 줄 목록. 열 이름은 띄어쓰기·밑줄 무시."""
    import csv as _csv, io as _io
    key = lambda k: re.sub(r"[\s_]", "", str(k or "").lstrip("\ufeff"))
    COLS = {"date": ("날짜",), "state": ("상태",), "section": ("섹션",), "channel": ("채널",), "title": ("제목",), "targets": ("대상",), "url": ("주소",)}
    out = []
    for r in _csv.DictReader(_io.StringIO(str(text or "").lstrip("\ufeff"))):
        r = {key(k): str(v or "").strip() for k, v in r.items()}
        it = {f: next((r[k] for k in ks if r.get(k)), "") for f, ks in COLS.items()}
        if it["title"] and re.match(r"\d{4}-\d{2}-\d{2}", it["date"]):
            it["section"] = it["section"] or it["channel"]
            out.append(it)
    return out


PUBLIC_LEDGER_URL = "https://raw.githubusercontent.com/mielle3/keyword-planner/main/data/ledger_public.csv"
_public_ledger = {"at": 0, "rows": [], "error": ""}


def public_ledger(refresh=False):
    """허브가 매일 갱신하는 콘텐츠 장부 공개 사본(호규상 결정 2026-11-29). 손으로 불러오지 않아도 됨. 1시간 캐시, 못 받으면 마지막 값."""
    if not refresh and time.time() - _public_ledger["at"] < 3600:
        return _public_ledger["rows"]
    try:
        rows = parse_ledger_csv(http_get(PUBLIC_LEDGER_URL + f"?t={int(time.time()) // 600}", timeout=12))
        _public_ledger.update(at=time.time(), rows=rows, error="")
    except Exception as e:
        _public_ledger.update(at=time.time(), error=type(e).__name__)
    return _public_ledger["rows"]


def load_ledger():
    """통합 허브 콘텐츠 장부(content/ledger.csv)를 불러온 것. 모든 섹션이 만든·만들 글·쪽 목록."""
    try:
        return json.loads((DATA / "ledger.json").read_text(encoding="utf-8"))
    except Exception:
        return {"imported_at": "", "rows": []}


def overlap_rows(cfg):
    """겹침을 볼 목록 하나로: 허브 콘텐츠 장부(불러온 경우, 다른 섹션·예정 글 포함) + 내 블로그 전체 글(공개 목록)."""
    rows, seen = [], set()
    for r in public_ledger() + list(load_ledger().get("rows") or []):  # 공개 사본(자동) + 손으로 불러온 장부(있으면)
        k = r.get("url") or (r.get("date"), norm(r.get("title", "")))
        if k in seen:
            continue
        seen.add(k)
        rows.append(r)
    for p in my_blog_posts(cfg):
        if p.get("link") not in seen and p.get("date"):
            rows.append({"date": p["date"], "state": "발행", "section": "내 블로그", "channel": "네이버 블로그", "title": p["title"], "targets": "", "url": p.get("link", "")})
    return rows


def ledger_hits(keyword, rows, today=None):
    """키워드와 같은 대상을 다룬 장부 줄. 대상 이름이 키워드에 들어 있거나, 키워드 낱말이 모두 제목에 있으면 같은 대상으로 봄.
    7일 안(또는 앞으로 예정)이면 recent=True — 허브 공통 규칙 13번: 새 글 대신 그 글에 덧붙임."""
    today = today or datetime.now(KST).date()
    k = norm(keyword)
    words = [norm(w) for w in keyword.split() if len(w) >= 2]
    out = []
    for r in rows:
        targets = [norm(t) for t in re.split(r"[,·/]", r.get("targets", "")) if len(t.strip()) >= 2]
        title = norm(r.get("title", ""))
        if not (any(t and t in k for t in targets) or (words and all(w in title for w in words))):
            continue
        try:
            d = datetime.strptime(r.get("date", "")[:10], "%Y-%m-%d").date()
        except ValueError:
            continue
        out.append({**r, "recent": abs((today - d).days) <= 7 or (r.get("state") == "예정" and d >= today)})
    return sorted(out, key=lambda r: r.get("date", ""), reverse=True)


def apply_learning(items, cfg):
    """공부한 것 반영: 관심 없음(−), 내 블로그에 이미 쓴 주제(−), 저장·발행한 분야(+)."""
    dislikes = [norm(d) for d in cfg.get("dislikes", []) if d]
    posts = my_blog_posts(cfg)
    ledger = overlap_rows(cfg)
    my_titles = [norm(p["title"]) for p in posts]
    liked_topics = {}
    try:
        for s_ in load_saved():
            t = s_.get("item", {}).get("topic")
            if t:
                liked_topics[t] = liked_topics.get(t, 0) + (2 if s_.get("status") == "발행 완료" else 1)
        for d in WRITER.index():
            if d.get("topic"):
                liked_topics[d["topic"]] = liked_topics.get(d["topic"], 0) + (2 if d.get("status") == "발행 완료" else 1)
    except Exception:
        pass
    for c in items:
        k = norm(c["keyword"])
        if any(d and (d == k or d in k) for d in dislikes):
            c["score"] = round(max(0.0, c["score"] - 25), 1)
            c["score_notes"].append("‘관심 없음’으로 표시한 글감과 비슷해 −25점 (내 선택 반영)")
            c["learned"] = "dislike"
            continue
        hits = ledger_hits(c["keyword"], ledger) if ledger else []
        if hits:  # 허브 콘텐츠 장부(모든 섹션) — 내 블로그 RSS보다 넓고, 예정 글까지 봄
            h = hits[0]
            where = f"{h['date']} {h.get('state', '')} · {h.get('section', '')} · 「{h['title'][:40]}」"
            if h["recent"]:
                c["score"] = round(max(0.0, c["score"] - 30), 1)
                c["score_notes"].append(f"7일 안에 같은 대상 글이 있어 −30점: {where} — 새 글보다 그 글에 덧붙이기(허브 공통 규칙 13번)")
                c["learned"] = "ledger7"
            else:
                c["score"] = round(max(0.0, c["score"] - 10), 1)
                c["score_notes"].append(f"예전에 같은 대상 글이 있어 −10점: {where} — 쓴다면 서로 링크하고 다른 각도(계산·사례·후속 소식)로")
                c["learned"] = "written"
            c["ledger"] = [{k: x.get(k, "") for k in ("date", "state", "section", "channel", "title", "url")} for x in hits[:3]]
            continue
        words = [norm(w) for w in c["keyword"].split() if len(w) >= 2]
        if my_titles and words and any(all(w in t for w in words) for t in my_titles):
            c["score"] = round(max(0.0, c["score"] - 10), 1)
            c["score_notes"].append("내 블로그에 이미 비슷한 글이 있어 −10점 (새 글보다 기존 글 업데이트를 고려)")
            c["learned"] = "written"
            continue
        n = liked_topics.get(c.get("cat") or c.get("topic"), 0)
        if n:
            bonus = min(6, 2 + n)
            c["score"] = round(min(100.0, c["score"] + bonus), 1)
            c["score_notes"].append(f"내가 자주 저장·작성하는 분야라 +{bonus}점 (내 선택 반영)")


def finalize(items, today, cfg=None):
    cfg = cfg or load_config()
    score_items(items)
    try:
        apply_learning(items, cfg)
    except Exception:
        traceback.print_exc()
    for c in items:
        tool = tool_fit(c["keyword"], cfg)
        c["tool"] = tool
        if tool and cfg.get("site_boost", True):
            c["score"] = round(min(100.0, c["score"] + 6), 1)
            c["score_notes"].append(f"내 사이트 도구({tool['name']})와 연결되는 키워드라 +6점 (설정에서 끌 수 있음)")
        offer = None if tool else site_fit(c["keyword"], cfg)
        c["site_fit"] = offer
        if offer and cfg.get("site_boost", True):
            c["score"] = round(min(100.0, c["score"] + 6), 1)
            c["score_notes"].append(f"내 사이트({cfg['site']['name']}) {offer}와 연결되는 키워드라 +6점 (설정에서 끌 수 있음)")
    for c in items:  # 고단가 중점 분야(호규상 12/3): 어느 주제에서 나왔든 표시하고 가산점 · 순위는 아래에서 늘 앞으로
        c["focus"] = focus_of(c["keyword"]) or c["src"].get("focus", "")
        if c["focus"]:
            c["score"] = round(min(100.0, c["score"] + FOCUS_BONUS), 1)
            c["score_notes"].append(f"고단가 중점 분야({c['focus']}) 키워드라 +{FOCUS_BONUS}점, 추천 순서 맨 앞")
    for c in items:
        c["id"] = uuid.uuid5(uuid.NAMESPACE_URL, c["keyword"] + c["cat"]).hex[:12]
        c["topic"] = c["cat"]
        c["urgency"] = urgency_of(c["kind"], c["src"])
        c["grade"] = "높음" if c["score"] >= 70 else "보통" if c["score"] >= 55 else "낮음"
        _w = c["keyword"].split()
        c["related"] = [r for r in c.get("related", []) if not past_month(r)
                        and (len(_w) < 2 or norm(_w[-1]) in norm(r) or norm(c["keyword"]) in norm(r))]
        c["brief"] = make_brief(c, c["cat"], c["sub"], today)
        if c["site_fit"]:
            sp = site_plan(c, c["site_fit"], cfg)
            c["brief"]["site"] = sp
            c["brief"]["outline"].insert(len(c["brief"]["outline"]) - 1, sp["section"])
        for k in ("_pre", "fresh_penalty", "sub", "cat", "parent", "ac_best"):
            c.pop(k, None)


def past_month(kw, today=None):
    """'10월 축제'처럼 이미 지난(1~4달 전) 달이 들어간 키워드."""
    mm = re.search(r"(?<!\d)(\d{1,2})월", kw)
    if not mm or not 1 <= int(mm.group(1)) <= 12:
        return False
    td = today or datetime.now(KST).date()
    cur, m = td.month, int(mm.group(1))
    if m == cur and td.day >= 20:  # 이번 달도 막바지 → '11월 공모주 일정' 같은 글은 이미 늦음 (다음 달 글이 유리)
        return True
    return 1 <= (cur - m) % 12 <= 4


def pick_for_measure(cands, budget, rng, per_topic_min=6, per_seed=3):
    """주제별 1차 점수로 고르게 뽑아 정밀 측정 대상 결정."""
    groups = {}
    cands = [c for c in cands if not any(w in c["keyword"] for w in TOPIC_EXCLUDE.get(c["cat"], []))
             and not past_month(c["keyword"]) and not past_event(c["keyword"])]
    for c in cands:
        c["intent"] = classify(c["keyword"])[0]
        c["_pre"] = c["ac_index"] + 0.5 * fit_score(c) + rng.random() * 6 - (30 if c["fresh_penalty"] else 0)
        if c["kind"] == "trend" and len(c["keyword"].split()) == 1 and not c["intent"]:
            c["_pre"] -= 25  # '날씨', '일본' 같은 단독 명사 이슈는 글감으로 약함
        groups.setdefault(c["cat"], []).append(c)
    per = max(per_topic_min, budget // max(1, len(groups)))
    out = []
    for gname, arr in groups.items():
        if gname == CIVIC_TOPIC:  # 일정(건보료·종부세·수능…)마다 2개까지, 진행 중인 일정 수만큼 몫을 늘림
            arr.sort(key=lambda c: (c["src"].get("days_left", 99), -c["_pre"]))
            ev_n, picked = {}, []
            for c in sorted(arr, key=lambda c: -c["_pre"]):
                ev = c["src"].get("civic")
                if ev_n.get(ev, 0) >= 2:
                    continue
                ev_n[ev] = ev_n.get(ev, 0) + 1
                picked.append(c)
            out += picked[:max(per, 2 * len(ev_n))]
            continue
        arr.sort(key=lambda c: -c["_pre"])
        seed_n, picked = {}, []
        for c in arr:
            if c["kind"] == "trend" and norm(c["keyword"]) != norm(c["seed"]) and not c["intent"]:
                continue  # '배구 이재영 인스타' 같은 인물 검색 변형은 글감이 아님
            if seed_n.get(c["seed"], 0) >= per_seed:
                continue  # 같은 씨앗에서 나온 비슷한 키워드로 도배되지 않게
            seed_n[c["seed"]] = seed_n.get(c["seed"], 0) + 1
            picked.append(c)
        if len(picked) < per and arr and arr[0]["kind"] != "trend":  # 씨앗이 적은 주제는 제한을 조금 풀어 채움 (이슈는 제외)
            ids = {id(c) for c in picked}
            seed_n2 = dict(seed_n)
            for c in arr:
                if id(c) in ids or seed_n2.get(c["seed"], 0) >= per_seed * 2:
                    continue
                seed_n2[c["seed"]] = seed_n2.get(c["seed"], 0) + 1
                picked.append(c)
        out += picked[:per]
    return out


def run_job():
    t0 = time.time()
    cfg = load_config()
    scale = SCALES[cfg["scale"]]
    now = datetime.now(KST)
    today = now.date()
    rng = random.Random(time.time())
    sources = {}
    if not cfg.get("topics"):
        raise RuntimeError("먼저 내 블로그 주제를 골라 주세요.")

    progress("오늘의 이슈 확인 · 구글 트렌드·실시간 검색어·분야별 뉴스", 2)
    log("구글 트렌드·실시간 검색어·분야별 뉴스를 동시에 확인 중…")
    trends, signal, news = [], [], {}
    ex = ThreadPoolExecutor(max_workers=3)
    jobs = {"구글 트렌드": ex.submit(fetch_google_trends)}
    if cfg.get("use_signal_bz", True):
        jobs["실시간 검색어"] = ex.submit(fetch_signal_bz)
    if cfg.get("include_issues", True):
        jobs["분야별 뉴스"] = ex.submit(news_cached, True)
    deadline, done_n = time.time() + 40, 0     # 느린 곳이 있어도 40초 뒤엔 있는 자료로 진행
    for name, fut in jobs.items():
        try:
            res = fut.result(timeout=max(0.1, deadline - time.time()))
        except Exception as e:
            res = None
            sources[name] = {"ok": False, "note": "응답이 너무 느려 건너뜀" if isinstance(e, TimeoutError) or "Timeout" in type(e).__name__ else "연결 실패"}
            log(f"{name}: {sources[name]['note']}")
        done_n += 1
        progress(f"오늘의 이슈 확인 ({done_n}/{len(jobs)}) · {name} 완료", 2 + 6 * done_n / len(jobs))
        if res is None:
            continue
        if name == "구글 트렌드":
            trends = res
            sources[name] = {"ok": True, "note": f"급상승 {len(trends)}개"}
        elif name == "실시간 검색어":
            signal = res
            sources[name] = {"ok": True, "note": f"{len(signal)}개 (signal.bz)"}
        else:
            news = res
            n_news = sum(len(v) for v in news.values())
            sources[name] = {"ok": n_news > 0, "note": f"헤드라인 {n_news}건 (정치·사건 제외)" if n_news else "연결 실패"}
    ex.shutdown(wait=False)
    if not news and cfg.get("include_issues", True):
        news = _news_cache.get("data") or {}
    plan = build_seed_plan(cfg, today, trends, news)
    sources["시즌 캘린더"] = {"ok": True, "note": f"{today.month}월 이슈 {len(season_seeds_for(today))}개"}
    cands, n_q, n_ok = collect_candidates(plan, scale, rng, recent_keywords())
    sources["네이버 자동완성"] = {"ok": n_ok > 0, "note": f"{n_ok}회 조회 · 후보 {len(cands)}개"}
    log(f"후보 키워드 {len(cands)}개 확보")

    items = pick_for_measure(cands, scale["budget"], rng)
    log(f"정밀 분석 대상 {len(items)}개")
    measure(cfg, items, today, rng, sources)
    progress("행사 날짜 확인", 91)
    items, past = filter_past_events(items, today, limit=80)
    sources["행사 날짜 확인"] = {"ok": True, "note": f"지난 행사 {len(past)}개 제외"}
    tv = [it for it in items if broadcast_info(it["keyword"])]
    if tv:  # 방송 프로그램 안내류는 글감에서 뺌(호규상 12/1 "그런 건 관심없어")
        items = [it for it in items if not broadcast_info(it["keyword"])]
        log("방송 안내 글감 제외: " + ", ".join(it["keyword"] for it in tv[:8]))
    if past:
        log("지난 행사 제외: " + ", ".join(it["keyword"] for it in past[:8]))
    progress("점수 계산·기획안 작성", 93)
    finalize(items, today, cfg)
    for it in items:
        if it.get("event"):
            it["event_line"] = event_line(it["event"])

    order = [FOCUS_TOPIC] + ([ISSUE_TOPIC, CIVIC_TOPIC] + [news_topic(l) for l in dict.fromkeys(l for _, l in NEWS_SECTIONS)]
             if cfg.get("include_issues", True) else []) + \
            ([MINE_TOPIC] if cfg.get("my_keywords") else []) + [t for t in TOPICS if t in cfg["topics"]]
    topics = []
    for t in order:
        arr = sorted([c for c in items if c["topic"] == t], key=lambda c: (not c.get("focus"), -c["score"]))  # 중점 키워드 먼저
        if arr:
            topics.append({"name": t, "group": TOPIC_GROUP_OF.get(t, ""), "items": arr})
    top = pick_top(items)

    hot = build_hot_issues(trends, signal, news)

    result = {"generated_at": now.isoformat(timespec="seconds"), "date": today.isoformat(), "scale": cfg["scale"],
              "sources": sources, "hot_issues": hot, "topics": topics, "top": top,
              "news": {k: v[:6] for k, v in news.items()},
              "selected_topics": cfg["topics"],
              "stats": {"queries": n_q, "candidates": len(cands), "items": len(items), "seconds": round(time.time() - t0)}}
    return _finish_job(result, now, t0, cands, items)


def build_hot_issues(trends, signal, news):
    hot, seen = [], set()
    for kw, summary, src in ([(t["keyword"], t["news"][0]["title"] if t.get("news") else "", f"구글 트렌드 {t.get('traffic', '')}")
                              for t in trends[:10] if not trend_blocked(t)] + [(x["keyword"], "", f"실시간 {x['rank']}위") for x in signal[:10]]):
        if (norm(kw) in seen or is_blocked(kw) or is_blocked(summary) or not (has_hangul(kw) or has_hangul(summary))
                or len(norm(kw)) <= 2):  # '집', '돈' 같은 두 글자 이하 단어는 글감이 아님
            continue
        seen.add(norm(kw))
        hot.append({"keyword": kw, "summary": summary, "source": src, "section": "실시간"})
    # 분야별로 한 건씩: 경제·국제·IT·연예·건강이 고루 보이게
    news_hot = []
    for label, rows in news.items():
        hts = headline_terms(rows, 40)
        terms = hts[:1]
        if terms:
            term, cnt, row = terms[0]
            term = news_keyword(row["title"], row.get("terms"), label, {t: c for t, c, _ in hts}) or term
            news_hot.append({"keyword": term, "summary": row["title"], "source": f"{label} 뉴스 {cnt}건", "section": label,
                             "news_source": row.get("source", "")})
        elif rows:
            news_hot.append({"keyword": rows[0]["title"][:18], "summary": rows[0]["title"], "source": f"{label} 뉴스", "section": label})
    mixed = []  # 실시간 1 · 분야 2 · 실시간 1 · 분야 2 … 순서로 섞어 화면이 낮아도 여러 분야가 보이게
    while hot or news_hot:
        if hot:
            mixed.append(hot.pop(0))
        mixed += news_hot[:2]
        news_hot = news_hot[2:]
    return naver_first(mixed)


def naver_first(hot):
    """오늘의 이슈: 네이버 새 글 주제에 드는 것을 앞으로(나머지 순서는 그대로)."""
    conf = naver_topics()
    return sorted(hot, key=lambda h: not (naver_topic_of(h, conf) or naver_topic_of({"keyword": h.get("summary", "")}, conf)))


_hot_cache = {"at": 0, "data": None}


def hot_now(refresh=False):
    """오늘의 이슈만 빠르게(2~5초): 구글 트렌드 + 실시간 검색어 + 분야별 뉴스. 5분 캐시."""
    if not refresh and _hot_cache["data"] and time.time() - _hot_cache["at"] < 300:
        return _hot_cache["data"]
    ex = ThreadPoolExecutor(max_workers=3)
    ft, fs, fn = ex.submit(fetch_google_trends), ex.submit(fetch_signal_bz), ex.submit(news_cached, refresh)
    out = []
    for f in (ft, fs, fn):
        try:
            out.append(f.result(timeout=25))
        except Exception:
            out.append([] if f is not fn else {})
    ex.shutdown(wait=False)
    trends = [t for t in out[0] if korean_trend(t)]
    data = {"hot_issues": build_hot_issues(trends, out[1], out[2]), "fetched_at": datetime.now(KST).isoformat(timespec="seconds")}
    _hot_cache.update(at=time.time(), data=data)
    return data


def _finish_job(result, now, t0, cands, items):
    HISTORY.mkdir(parents=True, exist_ok=True)
    rid = now.strftime("%Y-%m-%d_%H%M%S")
    (HISTORY / f"{rid}.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    result["id"] = rid
    progress("완료", 100)
    log(f"완료! 후보 {len(cands)}개 중 {len(items)}개 분석 ({round(time.time() - t0)}초)")
    return result


CULTURE_WORDS = ["특별전", "기획전", "전시회", "전시", "뮤지컬", "연극", "콘서트", "공연", "축제", "박람회", "페스티벌", "음악회",
                 "오페라", "발레", "신간", "박물관", "미술관", "도서관", "영화제"]
NOT_PLACE = {"전시", "개시", "표시", "지시", "도시", "제시", "게시", "감시", "무시", "동시", "당시", "수시", "즉시", "평시", "역시"}


def is_place(w):
    return bool(re.fullmatch(r"[가-힣]{1,4}(특례시|광역시|시|군|구)", w)) and w not in NOT_PLACE


def clean_terms(terms):
    """기사 낱말 다듬기: 조사·복수 '들' 떼기, 꾸밈말('불안한'·'시작된')·일반어 빼기."""
    out = []
    for x in terms or []:
        x = re.sub(r"(?<=..)(으로|로|만이|이란|라는|에도)$", "", x)
        x = re.sub(r"(?<=[시군구])(서|선)$", "", x)
        x = re.sub(r"(?<=..)들$", "", x)
        x = re.sub(r"(?<=...)엔$", "", x)  # '크리스마스엔'
        if (len(x) < 2 or re.match(r"\d", x) or re.search(r"(?<=.)(한|된|던|운|는|진|친|할|될)$", x)
                or x in ("글쎄", "전문가", "관계자", "업계", "정부", "당국", "시민", "주민", "객석", "무대", "발언자", "작품")
                or x in NEWS_STOP):
            continue
        if x not in out:
            out.append(x)
    return out


def news_keyword(title, terms, section, df=None):
    """기사 제목에서 블로그 키워드 고르기: 지역+행사 종류 > 따옴표 속 이름 > 지명이 아닌 핵심어."""
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", title)
    terms = clean_terms(terms or title_terms(title, 8))
    inst = lambda x: bool(re.search(r"(의회|시청|구청|군청|도청|교육청|공사|공단|위원회)$", x))
    place = next((x for x in terms if is_place(x)), "").replace("특례시", "시").replace("광역시", "시")
    cw = next((w for w in CULTURE_WORDS if w in t), None)
    if section == "문화" and cw and place:
        return f"{place} {cw}"
    quoted = []
    for x in re.findall(r"[‘'「《<]([^’'」》>]{2,24})[’'」》>]", t):  # 큰따옴표는 발언 인용이라 제외
        x = re.sub(r"\s+", " ", re.sub(r"[^\w가-힣 ]", " ", x)).strip()
        if (has_hangul(x) and 2 <= len(x.replace(" ", "")) <= 14 and not is_blocked(x) and x not in ("글쎄", "헉", "충격") and x not in NEWS_STOP
                and not re.search(r"(하락|상승|급등|급락|폭락|논란|했다|한다|이다|까지|으로|에서|도전|폭발|관계|승부|마무리|한마디)$", x)
                and not re.search(r"\d+(점|골|승|패|위|억|만)|(과|와|의|을|를|에|도) ", x)):
            quoted.append(x)
    if quoted:
        return quoted[0]
    main = next((x for x in terms if not is_place(x)), None)
    if df:  # 이 분야 기사들에서 자주 나온 핵심어가 있으면 그것을 (오늘 관심이 몰린 말)
        hot = max((x for x in terms if not is_place(x)), key=lambda x: df.get(x, 0), default=None)
        if hot and df.get(hot, 0) >= 2:
            main = hot
            compound = next((x for x in terms if hot in x and x != hot and not inst(x)), None)
            other = next((x for x in terms if x != hot and not is_place(x) and not inst(x) and len(x) >= 3 and hot not in x
                          and df.get(x, 0) >= 2), None)  # 묶을 말도 이 분야에서 두 번 이상 나온 말만
            if len(hot) <= 2 and compound:  # '청년' → 기사 속 '청년센터'
                main = compound
            elif len(hot) <= 2 and other:  # '청년' + '일자리'
                main = f"{hot} {other}"
    if section == "문화" and cw:
        return f"{main} {cw}" if main and cw not in main and main not in cw else cw
    return main or (terms[0] if terms else "")


def analyze_keyword(keyword, ctx=None):
    """직접 분석: 키워드 하나를 2단계로 확장하고 같은 기준으로 순위.
    ctx = {section, title, source}: 뉴스 기사에서 출발한 경우 기사 맥락이 들어간 기획안을 만듦."""
    cfg = load_config()
    today = datetime.now(KST).date()
    rng = random.Random(time.time())
    if ctx and ctx.get("title"):
        df = {}
        try:
            for term, cnt, _ in headline_terms(news_cached(False).get(ctx.get("section"), []), 40):
                df[term] = cnt
        except Exception:
            pass
        keyword = news_keyword(ctx["title"], None, ctx.get("section"), df) or keyword
    keyword = keyword.strip()[:40]
    topic = "직접 분석"
    kind, src = "evergreen", {}
    if ctx and ctx.get("section"):
        topic = news_topic(ctx["section"])
        kind = "news"
        src = {"section": ctx["section"], "count": 1, "news": ctx.get("title", "")[:120], "news_source": ctx.get("source", "")[:40],
               "news_list": [{"title": ctx.get("title", "")[:160], "source": ctx.get("source", "")[:40], "link": ctx.get("link", "")[:600]}]}
    words = keyword.split()
    variants = [keyword, keyword.replace(" ", "")]
    if len(words) >= 3:
        variants += [" ".join(words[:2]), " ".join(words[-2:])]
    elif len(words) == 2:
        variants += [words[0] + " " + words[1][:1]]  # '제주 겨' 처럼 덜 친 상태의 추천어
    plan = [(topic, topic, v, kind, dict(src)) for v in dict.fromkeys(variants) if v]
    cands, n_q, n_ok = collect_candidates(plan, {"depth2": 6}, rng, set())
    if len(words) >= 2:  # 부분 문구로 넓힌 결과 중 원래 키워드의 첫 단어가 없는 건 제외 ('제주 겨울 여행' → '일본 겨울 여행지' 제외)
        cands = [c for c in cands if words[0] in c["keyword"].replace(" ", "")]
    if norm(keyword) not in {norm(c["keyword"]) for c in cands}:
        cands.append({"keyword": keyword, "cat": topic, "sub": topic, "seed": keyword, "kind": kind, "src": dict(src),
                      "ac_best": None, "ac_hits": 0, "depth": 1, "related": [], "parent": keyword,
                      "ac_children": 0, "ac_index": 40.0, "fresh_penalty": False})
    items = pick_for_measure(cands, 40, rng, per_topic_min=40, per_seed=40)
    if norm(keyword) not in {norm(c["keyword"]) for c in items}:
        items = [c for c in cands if norm(c["keyword"]) == norm(keyword)] + items[:39]
    sources = {"네이버 자동완성": {"ok": n_ok > 0, "note": f"{n_ok}회 조회 · 후보 {len(cands)}개"}}
    measure(cfg, items, today, rng, sources)
    finalize(items, today, cfg)
    items.sort(key=lambda c: (norm(c["keyword"]) != norm(keyword), -c["score"]))
    return {"keyword": keyword, "items": items, "sources": sources, "context": ctx or None,
            "concepts": concept_groups(keyword, items), "records": keyword_records(keyword, cfg),
            "generated_at": datetime.now(KST).isoformat(timespec="seconds")}


# ---------- 검색한 키워드로 '어떤 글을 쓸지' 콘셉트 묶음 + 내 기록 ----------
FACETS = [  # (콘셉트 이름, 연관 검색어 패턴, 독자 상황, 제목 꼬리, 시리즈 순서)
    ("기준·조건", r"기준|조건|대상|자격|과실|비율|등급|요건|범위|기한|기간", "자기 상황이 어디에 해당하는지 먼저 알고 싶은 독자", "기준 정리", 1),
    ("절차·방법", r"방법|절차|순서|신청|처리|신고|접수|하는법|발급|조회|대처|요령", "지금 바로 무엇부터 해야 할지 찾는 독자", "처리 순서 총정리", 2),
    ("비용·금액", r"비용|가격|요금|금액|합의금|보상금|위자료|얼마|수수료|할인|환급|지원금|계산", "받을 돈·낼 돈을 미리 가늠하려는 독자", "금액 기준과 계산법", 3),
    ("보험·법률", r"보험|합의|형사|민사|소송|변호사|벌금|벌점|면허|처벌|과태료|특례", "보험·법적 처리에서 손해 보지 않으려는 독자", "보험·법적 처리 핵심", 4),
    ("병원·치료", r"병원|치료|한의원|한방|입원|통원|진단|후유증|물리치료|검사", "치료와 비용 처리를 함께 알아보는 독자", "치료·진료비 처리 정리", 5),
    ("서류·준비물", r"서류|준비물|증명|확인서|양식|사진|블랙박스|증거", "빠뜨리는 서류 없이 준비하려는 독자", "필요 서류 체크리스트", 6),
    ("비교·선택", r"비교|추천|차이|vs|순위|어디|종류|장단점", "여러 선택지 중 무엇이 나은지 고르려는 독자", "선택지 비교", 7),
    ("일정·발표", r"일정|날짜|언제|마감|발표|기한|시간", "날짜를 놓치지 않으려는 독자", "일정 정리", 8),
    ("후기·사례", r"후기|사례|경험|실제|썰", "실제 사례로 감을 잡으려는 독자", "사례로 보는 정리", 9),
]


def concept_groups(keyword, items):
    """연관 검색어를 독자 상황별로 묶어 '글 콘셉트'로. 묶음마다 검색 수치 합과 대표 검색어."""
    out = []
    main = norm(keyword)
    prio = ["비용·금액", "보험·법률", "병원·치료", "서류·준비물", "일정·발표", "비교·선택", "후기·사례", "기준·조건", "절차·방법"]
    owner = {}  # 검색어 하나는 묶음 하나에만 (더 구체적인 묶음 우선)
    for c in items:
        for name in prio:
            pat = next(f[1] for f in FACETS if f[0] == name)
            if norm(c["keyword"]) != main and re.search(pat, c["keyword"]):
                owner[c["keyword"]] = name
                break
    for name, pat, reader, tail, order in FACETS:
        hit = [c for c in items if owner.get(c["keyword"]) == name]
        if not hit:
            continue
        hit.sort(key=lambda c: -(c.get("metrics", {}).get("volume") or 0) - c["score"])
        vol = sum((c.get("metrics", {}).get("volume") or 0) for c in hit)
        top = hit[:5]
        words = [c["keyword"] for c in top]
        out.append({"name": name, "reader": reader, "order": order, "volume": vol, "count": len(hit),
                    "keywords": [{"keyword": c["keyword"], "volume": c.get("metrics", {}).get("volume"), "score": c["score"], "id": c["id"]} for c in top],
                    "title": f"{keyword} {tail}: " + "·".join(w.replace(keyword, "").strip() or w for w in words[:3]),
                    "angle": f"{reader}를 위해 '{', '.join(words[:3])}'를 한 글에서 해결하는 {name} 중심 글",
                    "lead_id": top[0]["id"]})
    out.sort(key=lambda g: (-(g["volume"] or 0), -g["count"]))
    if len(out) < 4:  # 연관 검색어가 적을 때도 빈손으로 끝나지 않게: 독자 상황별 기본 콘셉트 (검색 확인 전)
        have = {g["name"] for g in out}
        lead = next((c["id"] for c in items if norm(c["keyword"]) == main), items[0]["id"] if items else "")
        for name, pat, reader, tail, order in sorted(FACETS, key=lambda f: f[4]):
            if name in have or name in ("후기·사례", "일정·발표"):
                continue
            out.append({"name": name, "reader": reader, "order": order, "volume": 0, "count": 0, "keywords": [],
                        "title": f"{keyword} {tail}", "angle": f"{reader}를 위한 {name} 중심 글", "lead_id": lead, "guess": True})
            if len(out) >= 6:
                break
    return out[:6]


def keyword_records(keyword, cfg):
    """내 기록 검토: 내 블로그에 이미 올린 글 · 지난 초안 · 유입(인기) 검색어 중 이 키워드와 관련된 것."""
    k = norm(keyword)
    words = [norm(w) for w in keyword.split() if len(w) >= 2] or [k]
    try:
        posts = [p for p in my_blog_posts(cfg) if any(w in norm(p["title"]) for w in words)][:8]
    except Exception:
        posts = []
    drafts = [{"id": d["id"], "title": d.get("title") or d.get("keyword"), "date": (d.get("created_at") or "")[:10]}
              for d in WRITER.index() if any(w in norm(d.get("keyword", "") + (d.get("title") or "")) for w in words)][:8]
    mine = [m for m in cfg.get("my_keywords", []) if any(w in norm(m) for w in words)][:8]
    return {"posts": posts, "drafts": drafts, "my_keywords": mine}


# ---------- Antigravity CLI 설치·로그인 (설정 화면 버튼) ----------
AGY_JOB = {"running": False, "log": "", "ok": None, "path": ""}


IMGTEST_JOB = {"running": False, "result": None, "error": "", "started": 0}


def start_agy_imgtest():
    if IMGTEST_JOB["running"]:
        return
    IMGTEST_JOB.update(running=True, result=None, error="", started=time.time())

    def go():
        try:
            cfg = load_config()
            r = _writer.agy_image_test(cfg.get("agy_path", ""), cfg.get("agy_model", ""))
            if r["files"]:
                import base64 as _b64
                f = Path(r["files"][0])
                kind = "jpeg" if f.suffix.lower() in (".jpg", ".jpeg") else f.suffix.lower().lstrip(".")
                r["preview"] = f"data:image/{kind};base64," + _b64.b64encode(f.read_bytes()[:6_000_000]).decode()
            IMGTEST_JOB["result"] = r
        except Exception as e:
            IMGTEST_JOB["error"] = str(e)
        finally:
            IMGTEST_JOB["running"] = False
    threading.Thread(target=go, daemon=True).start()


GENIMG = {}  # 초안 id → {running, total, files: {번호: 파일 이름}, error, started}
_genimg_lock = threading.Lock()


def genimg_dir(did):
    return DATA / "genimg" / re.sub(r"[^\w\-]", "_", did)[:80]


# ===== 연예 글 사진 찾기(호규상 2026-12-22 "초안을 쓰면 사진 파일도 찾아서 크롭해서 올려줘야 할 거 아냐") =====
# 위키미디어 공용에서 '■ 사진 목록'의 검색어로 이용 허락(CC0·CC BY·CC BY-SA·퍼블릭 도메인)이 붙은 사진만 골라 내려받고,
# 원고의 출처 줄·목록 줄을 그 사진의 저작자·이용 조건으로 채움. 자르기(가로 3:2 · 세로 4:5)는 화면(static/app.js entCrop)이 함.
# 기사 사진·TV 캡처는 찾지 않음(저작권·초상권). 바깥 요청에는 이 PC·사용자 정보를 넣지 않음(일반 이름의 User-Agent).
ENT_UA = "BlogPhotoFinder/1.0 (personal blog helper)"
ENT_PHOTO_REV = 2  # 사진 고르는 규칙을 바꾸면 올림 → 예전 규칙으로 찾은 사진은 초안을 열 때 다시 찾음(static/app.js ENT_PHOTO_REV와 같게 · 12/22 롯데 엠블럼·소방서가 v342 뒤에도 남음)
ENT_JOBS = {}


def entphoto_dir(did):
    return DATA / "entphoto" / re.sub(r"[^\w\-]", "_", did)[:80]


def _commons_get(url, timeout=30, waits=(5, 15, 30)):
    """위키미디어 요청: 너무 잦다(429)고 하면 Retry-After만큼(없으면 5·15·30초) 쉬었다 다시."""
    for i, wait in enumerate(tuple(waits) + (None,)):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ENT_UA}), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise
            try:
                wait = min(60, max(wait, int(e.headers.get("Retry-After") or 0)))
            except ValueError:
                pass
            time.sleep(wait)


def commons_search(query, limit=20, waits=(5, 15, 30)):
    """위키미디어 공용 파일 검색 → 쓸 수 있는 사진 후보(이용 조건·저작자·크기 포함)."""
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": limit,
        "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1600})
    d = json.loads(_commons_get(url, waits=waits).decode("utf-8", errors="replace"))
    out = []
    for p in (d.get("query") or {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        m = ii.get("extmetadata") or {}
        lic = strip_tags((m.get("LicenseShortName") or {}).get("value", ""))
        if ii.get("mime") not in ("image/jpeg", "image/png") or not _writer.ENT_LICENSE_OK.match(lic):
            continue
        about = " ".join([p.get("title", "")] + [strip_tags((m.get("ObjectName") or {}).get("value", ""))])  # 이름 맞추기는 파일 이름·제목만(설명·분류는 낱말이 섞여 엉뚱한 사진이 걸림 — 12/22 '폐업', 'NEW'→New York)
        ctx = " ".join(strip_tags((m.get(k) or {}).get("value", "")) for k in ("ImageDescription", "Categories"))
        if _writer.ENT_NOT_PHOTO.search(about + " " + ctx) or int(ii.get("width") or 0) < 600:  # 로고·엠블럼·포스터·화면 캡처 빼기
            continue
        artist = re.sub(r"\s+", " ", strip_tags((m.get("Artist") or {}).get("value", ""))).strip()[:60] or "저작자 표시 없음"
        out.append({"title": p.get("title", ""), "page": ii.get("descriptionurl", ""), "src": ii.get("thumburl") or ii.get("url"), "orig": ii.get("url"),
                    "w": int(ii.get("width") or 0), "h": int(ii.get("height") or 0), "license": lic, "artist": artist, "index": p.get("index", 99), "about": about, "ctx": ctx[:2000]})
    out.sort(key=lambda x: (x["index"], -min(x["w"], 2400)))  # 검색 순위 먼저, 같으면 큰 사진
    return out


def ent_find_photos(did):
    """초안의 '■ 사진 목록' 줄마다 사진을 찾아 내려받고 원고의 출처 줄을 채움. 결과는 초안 메타 ent_photos."""
    rec = WRITER.get(did)
    if not rec:
        raise ValueError("초안이 없어요")
    clean = _writer.ent_reset_photos(rec.get("text", ""))  # 예전에 찾은 사진 주소·출처는 먼저 지움
    if clean != rec.get("text", ""):
        WRITER.update(did, text=clean)
        rec = {**rec, "text": clean}
    rows = _writer.ent_photo_rows(clean)[:3]
    if not rows:
        raise ValueError("초안에 '■ 사진 목록' 줄이 없어요")
    d = entphoto_dir(did)
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.*"):  # 예전에 받은 사진은 지우고 새로 고름
        old.unlink()
    found, meta, used = {}, [], set()
    for r in rows:
        q = r["query"] or rec.get("keyword", "")
        try:  # 첫 낱말로 넓혀 다시 찾지 않음(12/22 '롯데' → 롯데 엠블럼·소방서) · 제목·설명·분류에 이름이 있는 사진만
            cands = [c for c in commons_search(q) if c["page"] not in used and _writer.ent_relevant(c["about"], q, c.get("ctx", ""))]
        except Exception as e:  # 연결 문제: 원고는 그대로 두고 '사진 다시 찾기'로 다시
            meta.append({"n": r["n"], "query": q, "error": f"검색하지 못함({e}) — 잠시 뒤 '사진 다시 찾기'"[:200], "retry": True})
            continue
        got = None
        for c in cands[:5]:
            data = b""
            for u in dict.fromkeys(x for x in (c["src"], c.get("orig")) if x):  # 줄인 사진이 안 되면 원본
                try:
                    data = _commons_get(u)
                    c = {**c, "src": u}
                    break
                except Exception:
                    continue
            if len(data) < 20000:
                continue
            f = d / f"{r['n']}{'.png' if c['src'].lower().endswith('.png') else '.jpg'}"
            for old in d.glob(f"{r['n']}.*"):
                old.unlink()
            f.write_bytes(data)
            got = {**c, "file": f.name}
            break
        if not got:
            meta.append({"n": r["n"], "query": q, "error": "이용 허락(CC0·CC BY·CC BY-SA·퍼블릭 도메인) 사진을 찾지 못함"})
            continue
        used.add(got["page"])
        credit = f"사진: {got['artist']}, {got['license']}, 위키미디어 공용"
        found[r["n"]] = {"url": got["page"], "license": got["license"], "credit": credit}
        meta.append({"n": r["n"], "query": q, "file": got["file"], "page": got["page"], "license": got["license"], "credit": credit, "w": got["w"], "h": got["h"], "where": r["where"]})
    skip = {m["n"] for m in meta if m.get("retry")}
    if not found and not skip:  # 관련 사진이 한 장도 없음 → 초안을 지우고 사진이 확인된 새 소식을 제안(호규상 12/22 "관련 이미지와 사진들을 가져오지 못할거면 글 자체를 없애고 새로운 뉴스를 제안해")
        return ent_drop_draft(did, rec, [r["query"] for r in rows if r["query"]])
    WRITER.update(did, text=_writer.ent_apply_photos(rec.get("text", ""), found, skip=skip))
    WRITER.set_meta(did, ent_photos=meta, ent_rev=ENT_PHOTO_REV, ent_state="")
    return meta


def _ent_hook(did):
    threading.Timer(1.0, start_ent_photos, args=(did,)).start()  # 저장이 끝난 뒤(목록 파일 쓰기 뒤) 시작


ENT_DROPPED_PATH = DATA / "ent_dropped.json"


def ent_drop_draft(did, rec, queries):
    """관련 사진이 없는 연예 초안: 지우고, 지운 기록과 새 소식 제안(07:00 목록 중 이 글과 다른 소식)을 남김."""
    name = rec.get("keyword") or (rec.get("title") or "")
    WRITER.delete(did)
    shutil.rmtree(entphoto_dir(did), ignore_errors=True)
    try:
        dropped = json.loads(ENT_DROPPED_PATH.read_text(encoding="utf-8"))
    except Exception:
        dropped = []
    dropped = ([{"at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "keyword": name, "queries": queries}] + dropped)[:30]
    ENT_DROPPED_PATH.write_text(json.dumps(dropped, ensure_ascii=False), encoding="utf-8")
    if not (ent_news_state().get("items") or []) and not ENT_NEWS["running"]:  # 제안할 소식이 없으면 바로 모음
        threading.Thread(target=collect_ent_news, daemon=True).start()
    return [{"n": 0, "dropped": name, "error": f"관련 사진을 찾지 못해 「{name}」 초안을 지웠어요 — 뉴스 탭 '연예 소식'에서 사진이 확인된 새 소식을 골라 주세요"}]


def start_ent_photos(did):
    st = ENT_JOBS.get(did) or {}
    if st.get("running"):
        return st
    ENT_JOBS[did] = st = {"running": True, "error": "", "photos": [], "started": time.time()}

    def run():
        try:
            st["photos"] = ent_find_photos(did)
        except Exception as e:
            st["error"] = str(e)[:300]
        finally:
            st["running"] = False
    threading.Thread(target=run, daemon=True).start()
    return st


_writer.ON_ENT_SAVED = _ent_hook


def genimg_files(did):
    """이미 만든 그림: {0: '01.jpg', …} (번호는 그림 지시문 순서, 0부터)."""
    out = {}
    d = genimg_dir(did)
    if d.exists():
        for f in sorted(d.iterdir()):
            m = re.fullmatch(r"(\d{2})\.(png|jpe?g|webp)", f.name, re.I)
            if m:
                out[int(m.group(1)) - 1] = f.name
    return out


GENIMG_QUOTA = {"until": 0}  # Antigravity 그림 한도가 풀리는 시각(모든 초안 공통, 그 전에는 agy를 부르지 않음)
GENIMG_WAIT = {}  # 초안 id → 한도가 풀리면 이어서 만들 타이머(초안마다 하나)
GENIMG_MARGIN = 120  # 풀리는 시각 뒤 여유(초)


def _genimg_wait(did, st):
    """한도에 걸린 초안: 풀리는 시각에 남은 그림을 이어서 만듦(추가 요금 없음 · 호규상 12/16 "저 방식은 추가로 돈이 나가는거잖아" → ③)."""
    until = GENIMG_QUOTA["until"]
    st["wait_until"] = until
    old = GENIMG_WAIT.pop(did, None)
    if old:
        old.cancel()

    def resume():
        GENIMG_WAIT.pop(did, None)
        try:
            start_genimg(did)
        except Exception as e:
            st["error"], st["wait_until"] = str(e), 0
    t = threading.Timer(max(1.0, until - time.time()), resume)
    t.daemon = True
    GENIMG_WAIT[did] = t
    t.start()


def start_genimg(did, redo=False):
    """초안의 그림 지시문마다 Antigravity로 그림 1장씩(지시문 그대로 · 호규상 12/15 "글과 그림을 자동으로 제작해야지"). 이미 만든 번호는 건너뜀.
    그림 한도(429)에 걸리면 실패로 끝내지 않고, 풀리는 시각까지 기다렸다가 남은 그림을 이어서 만듦(호규상 12/16)."""
    rec = WRITER.get(did) or {}
    prompts = _writer.prompt_blocks(rec.get("text", ""))
    if not prompts:
        raise ValueError("이 초안에 그림 지시문이 없어요")
    st = GENIMG.get(did)
    if st and st.get("running"):
        return st
    if redo:
        for f in genimg_dir(did).glob("*"):
            f.unlink()
    st = GENIMG[did] = {"running": True, "total": len(prompts), "error": "", "started": time.time(), "at": 0, "wait_until": 0}
    if time.time() < GENIMG_QUOTA["until"]:  # 다른 초안이 이미 한도에 걸림 → 부르지 않고 같이 기다림
        st["running"] = False
        _genimg_wait(did, st)
        return st

    def go():
        try:
            with _genimg_lock:  # 그림은 한 번에 한 장씩(구독 한도·PC 부담)
                cfg = load_config()
                skip = genimg_skip(did)  # 그림 카드에 직접 넣어 이미 사이트에 올린 그림은 만들지 않음(한도 아낌)
                for i, pr in enumerate(prompts):
                    if i in genimg_files(did) or i in skip:
                        continue
                    if time.time() < GENIMG_QUOTA["until"]:  # 줄 서 있는 사이 다른 초안이 한도에 걸림
                        _genimg_wait(did, st)
                        return
                    st["at"] = i
                    _writer.agy_make_image(pr, genimg_dir(did) / f"{i + 1:02d}.png", cfg.get("agy_path", ""), cfg.get("agy_model", ""))
        except _writer.ImageQuotaError as e:
            GENIMG_QUOTA["until"] = max(GENIMG_QUOTA["until"], time.time() + e.wait + GENIMG_MARGIN)
            _genimg_wait(did, st)
        except Exception as e:
            st["error"] = str(e)
        finally:
            st["running"] = False
    threading.Thread(target=go, daemon=True).start()
    return st


def genimg_skip(did):
    """이미 워드프레스에 올린 그림 번호(그림 카드에 직접 넣은 것, wp_media의 i)."""
    return {int(v.get("i", -1)) for v in ((WRITER.get(did) or {}).get("wp_media") or {}).values()}


def genimg_state(did):
    st = GENIMG.get(did) or {}
    wait = st.get("wait_until", 0) if st.get("wait_until", 0) > time.time() and did in GENIMG_WAIT else 0
    return {"running": bool(st.get("running")), "total": st.get("total") or len(_writer.prompt_blocks((WRITER.get(did) or {}).get("text", ""))),
            "files": genimg_files(did), "skip": sorted(genimg_skip(did)), "error": st.get("error", ""), "at": st.get("at", 0), "wait_until": wait,
            "seconds": round(time.time() - st["started"]) if st.get("running") else 0, "wp_post": (WRITER.get(did) or {}).get("wp_post")}


class WPError(Exception):
    pass


def wp_call(cfg, method, route, data=None, headers=None, query=None, timeout=60):
    """워드프레스 REST API(애플리케이션 비밀번호, 기본 인증). 비밀번호는 이 PC 설정에만 있고 화면·기록에 내보내지 않음."""
    import base64 as _b64
    site, user, pw = (cfg.get("wp_site") or "").rstrip("/"), cfg.get("wp_user") or "", (cfg.get("wp_app_pw") or "").replace(" ", "")
    if not (site and user and pw):
        raise WPError("설정 → 워드프레스 자동 올리기에 사이트 주소·사용자 이름·애플리케이션 비밀번호를 넣어 주세요")
    auth = "Basic " + _b64.b64encode(f"{user}:{pw}".encode("utf-8")).decode()
    h = {"User-Agent": UA, "Authorization": auth, **(headers or {})}
    body = data
    if isinstance(data, (dict, list)):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json; charset=utf-8"
    qs = ("?" + urllib.parse.urlencode(query)) if query else ""
    urls = [site + "/wp-json" + route + qs, site + "/?rest_route=" + urllib.parse.quote(route) + (("&" + qs[1:]) if qs else "")]
    last = None
    for n, url in enumerate(urls):
        req = urllib.request.Request(url, data=body, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace") or "null")
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")[:400]
            try:
                msg = json.loads(txt).get("message") or txt
            except Exception:
                msg = txt
            if e.code == 404 and n == 0 and "rest_no_route" not in txt:  # 고유 주소(퍼머링크)가 기본값인 사이트는 /wp-json이 없음
                last = WPError(f"워드프레스 응답 {e.code}: {strip_tags(msg)[:200]}")
                continue
            if e.code in (401, 403):
                raise WPError(f"워드프레스가 거절했어요({e.code}): 사용자 이름·애플리케이션 비밀번호를 확인해 주세요 · {strip_tags(msg)[:160]}")
            raise WPError(f"워드프레스 응답 {e.code}: {strip_tags(msg)[:200]}")
        except (urllib.error.URLError, TimeoutError) as e:
            raise WPError(f"사이트에 연결하지 못했어요: {e}")
    raise last or WPError("워드프레스에 연결하지 못했어요")


def wp_upload_media(cfg, data_url, name, alt=""):
    import base64 as _b64
    head, _, b64 = str(data_url).partition(",")
    ctype = (re.search(r"data:([\w/+.-]+)", head) or [None, "image/webp"])[1]
    name = re.sub(r"[^\w.\-]", "-", name or "image.webp")[:100] or "image.webp"
    m = wp_call(cfg, "POST", "/wp/v2/media", _b64.b64decode(b64), {"Content-Type": ctype,
                "Content-Disposition": f'attachment; filename="{name}"'}, timeout=120)
    if alt:
        try:
            wp_call(cfg, "POST", f"/wp/v2/media/{m['id']}", {"alt_text": alt[:250]})
        except WPError:
            pass
    return {"id": m["id"], "url": m.get("source_url", "")}


def wp_image_upload(cfg, did, b):
    """그림 카드에 끌어다 놓은 그림 한 장(브라우저가 wmCropLead로 자르고 wpImgBlob로 만든 WebP)을 사이트에 올리고 초안에 기록.
    기록: wp_media = {파일명: {id, url, i}} — 다시 열어도 다시 올리지 않음, 다 모이면 화면이 바로 발행(호규상 12/17 Gemini 웹 그림 → 워드프레스 한 번에)."""
    rec = WRITER.get(did)
    if not rec:
        raise WPError("초안을 찾지 못했어요")
    if rec.get("wp_post"):
        raise WPError("이 글은 이미 워드프레스에 올라가 있어요")
    name = re.sub(r"[^\w.\-]", "-", str(b.get("name") or ""))[:100]
    if not name:
        raise WPError("그림 파일명이 없어요")
    m = wp_upload_media(cfg, b.get("data", ""), name, str(b.get("alt", "")))
    media = dict(rec.get("wp_media") or {})
    media[name] = {"id": m["id"], "url": m["url"], "i": int(b.get("index") or 0)}
    WRITER.set_meta(did, wp_media=media)
    return {**m, "name": name, "media": media}


def wp_term_ids(cfg, kind, names, create):
    """카테고리·태그 이름 → id. 카테고리는 사이트에 있는 것만(새로 만들지 않음), 태그는 없으면 만듦."""
    ids, miss = [], []
    for nm in names:
        nm = nm.strip()
        if not nm:
            continue
        found = wp_call(cfg, "GET", f"/wp/v2/{kind}", query={"search": nm, "per_page": 100}) or []
        hit = next((t for t in found if strip_tags(t.get("name", "")).strip().lower() == nm.lower()), None)
        if not hit and create:
            try:
                hit = wp_call(cfg, "POST", f"/wp/v2/{kind}", {"name": nm})
            except WPError as e:
                if "term_exists" in str(e) or "이미" in str(e):
                    hit = next(iter(found), None)
                else:
                    raise
        if hit:
            ids.append(hit["id"])
        else:
            miss.append(nm)
    return ids, miss


def wp_precheck(cfg, did, b):
    """올리기 전 확인(허브 COMMON_RULES 21번, 호규상 2027-01-02): 분류·연재·겹침·되풀이·AI 말투. 걸린 이유 목록(비면 올려도 됨)."""
    rec = WRITER.get(did) or {}
    title = str(b.get("title") or rec.get("title") or rec.get("keyword") or "")
    out = []
    cat = str(b.get("cat") or "").strip()
    cats, cmiss = wp_term_ids(cfg, "categories", [cat], create=False) if cat else ([], [])
    if not cats:
        out.append("분류: " + (f"사이트에 「{cat}」 분류가 없습니다" if cat else "초안에 카테고리가 없습니다") + " · 사이트에 이미 있는 분류 가운데서 고르기(새로 만들지 않음)")
    po = _writer.person_only_issue(cat)
    po and out.append("분류: " + po)
    cat_posts = wp_call(cfg, "GET", "/wp/v2/posts", query={"categories": cats[0], "per_page": 100, "_fields": "id,title,link"}) if cats else []
    recent = wp_call(cfg, "GET", "/wp/v2/posts", query={"categories": cats[0], "per_page": 20, "_fields": "id,title,content"}) if cats else []
    hits = []
    kw = str(rec.get("keyword") or "").strip()
    for q in dict.fromkeys(x for x in (kw, title, _writer.ko_terms(kw), _writer.ko_terms(title)) if x):  # '이디엄' 글도 '관용구' 연재·글을 찾게
        hits += wp_call(cfg, "GET", "/wp/v2/posts", query={"search": q[:60], "per_page": 20, "_fields": "id,title,link"}) or []
    t = lambda p: (p.get("title") or {}).get("rendered", "")
    # 제목에 이름이 든 다른 분류(예: '이디엄' 글 → 「관용구」 분류)의 글 목록: 그 분류의 번호 연재를 잇는지 봄(17395, 1/2)
    tt, series = _writer._norm(_writer.ko_terms(title)), []
    for c in wp_call(cfg, "GET", "/wp/v2/categories", query={"per_page": 100, "_fields": "id,name"}) or []:
        nm = _writer._norm(c.get("name", ""))
        if len(nm) >= 2 and nm in tt and (not cats or c["id"] != cats[0]):
            series += wp_call(cfg, "GET", "/wp/v2/posts", query={"categories": c["id"], "per_page": 100, "_fields": "id,title,link"}) or []
    out += _writer.publish_issues(rec, title, [t(p) for p in cat_posts or []], [(t(p), p.get("link", "")) for p in hits],
                                  [(t(p), (p.get("content") or {}).get("rendered", "")) for p in recent or []],
                                  series_titles=[(t(p), p.get("link", "")) for p in series])
    return out


def naver_precheck(cfg, did):
    """네이버 붙여넣기 전 확인: 내 블로그 전체 글 제목과 겹침·연재 꼴, 다른 초안과 같은 소제목·첫머리, AI 말투. 분류는 네이버 편집기에서 사람이 고름."""
    rec = WRITER.get(did) or {}
    posts = my_blog_posts(cfg) or []
    title = str(rec.get("title") or rec.get("keyword") or "")
    titles = [(p.get("title", ""), p.get("link", "")) for p in posts]
    others = []
    for d in WRITER.index()[:60]:
        if d.get("id") != did and d.get("style") != "wp":
            o = WRITER.get(d["id"]) or {}
            others.append((o.get("title") or o.get("keyword") or "", o.get("text", "")))
    return _writer.publish_issues(rec, title, None, titles, others, check_series=False)


def wp_publish(cfg, did, b):
    """글 하나 올리기. 같은 초안(기록) 또는 같은 슬러그 글이 사이트에 있으면 다시 올리지 않음(두 PC 겹침 방지)."""
    rec = WRITER.get(did) or {}
    if rec.get("wp_post") and not b.get("force"):
        return {**rec["wp_post"], "already": True}
    slug = re.sub(r"[^a-z0-9\-]", "", str(b.get("slug") or "").lower())[:180]
    if slug:
        same = wp_call(cfg, "GET", "/wp/v2/posts", query={"slug": slug, "status": "publish,draft,pending,future,private", "per_page": 5}) or []
        if same:
            out = {"id": same[0]["id"], "link": same[0].get("link", ""), "status": same[0].get("status", ""), "at": datetime.now(KST).isoformat(timespec="seconds"), "already": True}
            WRITER.set_meta(did, wp_post=out)
            return out
    issues = wp_precheck(cfg, did, b)
    if issues:
        WRITER.set_meta(did, wp_block=issues)
        raise WPError("올리기 전 확인에서 걸려 올리지 않았어요 · " + " / ".join(issues))
    cats, cmiss = wp_term_ids(cfg, "categories", [str(b.get("cat") or "")], create=False)
    tags, _ = wp_term_ids(cfg, "tags", [str(t) for t in (b.get("tags") or [])][:15], create=True)
    post = {"title": str(b.get("title") or rec.get("title") or rec.get("keyword") or "")[:200], "content": str(b.get("content") or ""),
            "status": cfg.get("wp_status") if cfg.get("wp_status") in ("publish", "draft") else "publish",
            "excerpt": str(b.get("excerpt") or "")[:500]}
    if slug:
        post["slug"] = slug
    if cats:
        post["categories"] = cats
    if tags:
        post["tags"] = tags
    if b.get("featured"):
        post["featured_media"] = int(b["featured"])
    r = wp_call(cfg, "POST", "/wp/v2/posts", post, timeout=120)
    out = {"id": r["id"], "link": r.get("link", ""), "status": r.get("status", ""), "at": datetime.now(KST).isoformat(timespec="seconds"),
           "cat_missing": cmiss, "host": HOST}
    WRITER.set_meta(did, wp_post=out)
    return out


def start_agy_install():
    if AGY_JOB["running"]:
        return
    AGY_JOB.update(running=True, log="", ok=None, path="")

    def work():
        try:
            if os.name != "nt":
                raise RuntimeError("윈도우 PC에서만 설치할 수 있어요")
            cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                   "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; irm https://antigravity.google/cli/install.ps1 | iex"]
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            AGY_JOB["log"] = ((p.stdout or "") + "\n" + (p.stderr or "")).strip()[-3000:]
            found = _writer.find_agy(load_config().get("agy_path", ""))
            AGY_JOB.update(ok=bool(found), path=found or "")
        except subprocess.TimeoutExpired:
            AGY_JOB.update(ok=False, log="10분 안에 끝나지 않았어요. 회사 네트워크나 보안 프로그램이 다운로드를 막고 있을 수 있어요.")
        except Exception as e:
            AGY_JOB.update(ok=False, log=str(e))
        finally:
            AGY_JOB["running"] = False
    threading.Thread(target=work, daemon=True).start()


def open_agy_login():
    """새 명령 창에서 agy를 실행해 구글 로그인하게 함."""
    exe = _writer.find_agy(load_config().get("agy_path", ""))
    if not exe:
        raise RuntimeError("Antigravity가 아직 설치되지 않았어요. 먼저 [설치하기]를 눌러 주세요.")
    if os.name != "nt":
        raise RuntimeError("윈도우 PC에서만 열 수 있어요")
    subprocess.Popen(["cmd", "/c", "start", "Antigravity 로그인", "cmd", "/k", exe])
    return exe


# ---------- 오늘의 글 계획 ----------
PLAN_JOB = {"running": False, "error": "", "text": "", "at": "", "started": 0}


def plan_context(cfg):
    ctx = {"my_posts": [p["title"] for p in (cfg.get("_my_posts") or [])[:30]],
           "my_keywords": cfg.get("my_keywords", [])[:20]}
    try:
        cut = (datetime.now(KST) - timedelta(days=14)).isoformat()
        ctx["drafts"] = [d.get("title") or d.get("keyword") for d in WRITER.index() if (d.get("created_at") or "") >= cut][:20]
    except Exception:
        ctx["drafts"] = []
    try:
        files = sorted(HISTORY.glob("*.json"), reverse=True) if HISTORY.exists() else []
        d = json.loads(files[0].read_text(encoding="utf-8")) if files else {}
        kws = []
        for t in d.get("topics", []):
            kws += [it.get("keyword") for it in t.get("items", [])[:3] if it.get("keyword")]
        ctx["today"] = kws[:15]
    except Exception:
        ctx["today"] = []
    try:
        news = []
        for sec, arr in news_cached(False).items():
            news += [n.get("title", "") for n in arr[:3]]
        ctx["news"] = news[:15]
    except Exception:
        ctx["news"] = []
    return ctx


def start_daily_plan():
    if PLAN_JOB["running"]:
        return
    PLAN_JOB.update(running=True, error="", started=time.time())

    def work():
        try:
            cfg = cfg_with_posts()
            text, _sys, _user = _writer.make_daily_plan(WRITER, cfg, plan_context(cfg), datetime.now(KST))
            PLAN_JOB.update(text=text, at=datetime.now(KST).strftime("%Y-%m-%d %H:%M"))
            try:
                (WRITER.mem_dir / "오늘의_글_계획_최근.md").write_text(text, encoding="utf-8")
            except Exception:
                pass
        except _writer.WriterError as e:
            PLAN_JOB["error"] = str(e)
        except Exception as e:
            traceback.print_exc()
            PLAN_JOB["error"] = f"글 계획을 만들지 못했어요: {e}"
        finally:
            PLAN_JOB["running"] = False
    threading.Thread(target=work, daemon=True).start()


# ---------- 내 문체 학습 ----------
VOICE_JOB = {"running": False, "error": "", "started": 0, "done": 0}


def start_voice_learn(samples):
    if VOICE_JOB["running"]:
        return
    VOICE_JOB.update(running=True, error="", started=time.time())

    def work():
        try:
            _writer.learn_voice(WRITER, load_config(), samples)
            VOICE_JOB.update(done=time.time())
        except _writer.WriterError as e:
            VOICE_JOB["error"] = str(e)
        except Exception as e:
            traceback.print_exc()
            VOICE_JOB["error"] = f"문체를 학습하지 못했어요: {e}"
        finally:
            VOICE_JOB["running"] = False
    threading.Thread(target=work, daemon=True).start()


# ---------- AI 글 아이디어 (검색 수치 + 콘셉트 묶음 + 내 기록 + 최근 뉴스를 검토) ----------
IDEAS = {}  # keyword → {"running", "ideas", "error", "started"}


def start_ideas(keyword, items):
    k = norm(keyword)
    cur = IDEAS.get(k)
    if cur and cur.get("running"):
        return
    IDEAS[k] = {"running": True, "ideas": [], "error": "", "started": time.time()}
    cfg = cfg_with_posts()

    def work():
        try:
            news = []
            try:
                for sec, arr in news_cached(False).items():
                    news += [n.get("title", "") for n in arr if any(w in n.get("title", "") for w in keyword.split())]
            except Exception:
                pass
            data = {"keyword": keyword, "items": items[:30], "concepts": concept_groups(keyword, items),
                    "records": keyword_records(keyword, cfg), "news": news[:8],
                    "my_posts": [p["title"] for p in (cfg.get("_my_posts") or [])[:30]]}
            ideas = _writer.make_ideas(WRITER, cfg, data, datetime.now(KST).date())
            IDEAS[k].update(running=False, ideas=ideas)
        except _writer.WriterError as e:
            IDEAS[k].update(running=False, error=str(e))
        except Exception as e:
            traceback.print_exc()
            IDEAS[k].update(running=False, error=f"아이디어를 만들지 못했어요: {e}")
    threading.Thread(target=work, daemon=True).start()


# ------------------------------------------------------------------ 선제 글감: 사람들이 몰리기 전에 먼저 쓸 글

PREEMPT_SEEDS = ["콘서트 티켓팅", "{m2}월 콘서트", "연말 콘서트", "내한 공연", "팬미팅 예매", "페스티벌 라인업",
                 "티켓 오픈", "뮤지컬 예매", "{m2}월 개봉 영화", "개봉 예정 영화", "공개 예정 드라마", "{m2}월 축제",
                 "출시 예정", "사전예약", "{y2} 달라지는 제도", "얼리버드 예약"]
WATCH_SUFFIX = ["", " 콘서트", " 티켓팅"]
EVENT_RE = re.compile(r"티켓|예매|오픈|라인업|캐스팅|사전 ?예약|출시|개봉|공개|일정|콘서트|내한|팬미팅|페스티벌|축제|얼리버드|신청|달라지는|투어|시즌[0-9]|컴백")
TICKET_RE = re.compile(r"티켓|예매|좌석|취켓팅")


def guess_topic(kw):
    rules = [("빕스|애슐리|뷔페|레스토랑|맛집|오마카세", "맛집"), ("뮤지컬|연극|전시|축제|페스티벌", "공연·전시"), ("콘서트|내한|팬미팅|앨범|컴백|티켓|예매", "음악"),
             ("개봉|영화", "영화"), ("드라마|시즌", "드라마"), ("출시|사전 ?예약|얼리버드", "상품리뷰"),
             ("제도|지원|신청", "사회·정치")]
    for pat, t in rules:
        if re.search(pat, kw):
            return t
    return "일상·생각"


def freshen(result, today=None):
    """저장된 분석 결과를 보여 줄 때 오늘 기준으로 철 지난 글감을 빼고 발행 시기를 다시 계산."""
    td = today or datetime.now(KST).date()
    # 행사·출시·상장·시상식 같은 글감은 오늘 기준으로 뉴스 재확인 (하루 한 번, 캐시)
    targets = []
    for coll in [result.get("items") or []] + [t.get("items") or [] for t in (result.get("topics") or [])]:
        for it in coll:
            if isinstance(it, dict) and EVENT_WORDS.search(it.get("keyword", "")) and it.get("keyword") not in {x.get("keyword") for x in targets}:
                targets.append(it)
    targets = targets[:60]
    if targets:
        try:
            with ThreadPoolExecutor(max_workers=8) as ex:
                for it, ev in zip(targets, ex.map(lambda it: check_event(it["keyword"], td), targets)):
                    if ev.get("status") not in (None, "generic", "unknown"):
                        for coll in [result.get("items") or []] + [t.get("items") or [] for t in (result.get("topics") or [])]:
                            for x in coll:
                                if isinstance(x, dict) and x.get("keyword") == it["keyword"]:
                                    x["event"] = ev
        except Exception:
            traceback.print_exc()

    def ok(it):
        kw = it.get("keyword", "")
        if it.get("kind") == "news" and news_src_for(it.get("src") or {}, kw) is None:  # 예전 판이 저장한 기사와 안 맞는 제안도 화면에서 뺌
            return False
        return not past_month(kw, td) and not past_event(kw, td) and (it.get("event") or {}).get("status") != "past"
    if isinstance(result.get("items"), list):
        result["items"] = [it for it in result["items"] if not isinstance(it, dict) or ok(it)]
        for it in result["items"]:
            if isinstance(it, dict) and "timing" in it:
                it["timing"] = publish_timing(it, td)
    for t in result.get("topics", []) or []:
        if isinstance(t.get("items"), list):
            t["items"] = [it for it in t["items"] if ok(it)]
    if isinstance(result.get("top"), list) and result.get("topics"):
        alive = {it.get("id"): it for t in result["topics"] for it in t.get("items", [])}
        conf = naver_topics()
        result["top"] = sorted((i for i in result["top"] if i in alive), key=lambda i: not naver_topic_of(alive[i], conf))  # 저장된 결과도 네이버 새 글 주제 먼저(호규상 12/28)
    if isinstance(result.get("hot_issues"), list):
        result["hot_issues"] = naver_first(result["hot_issues"])
    return result


def publish_timing(it, today):
    kw = it["keyword"]
    mm = re.search(r"(\d{1,2})월", kw)
    if mm and 1 <= int(mm.group(1)) <= 12:
        mo = int(mm.group(1))
        yy = today.year + (1 if mo < today.month else 0)
        start = date(yy, mo, 1)
        if start <= today:
            nxt = mo % 12 + 1
            return f"{mo}월이 이미 시작됐어요. 지금 바로 발행하고, 다음 글은 '{nxt}월' 버전으로 준비하세요."
        best = max(today, start - timedelta(days=21))
        return f"{mo}월 시작 2~3주 전({best.month}월 {best.day}일 무렵)까지 발행하면 좋습니다."
    if TICKET_RE.search(kw):
        return "티켓 오픈 3~7일 전에 발행하세요. 예매 직전에 '일정·방법' 검색이 가장 많이 몰립니다(일반적인 경향, 추정). 공식 예매처 공지에서 오픈 날짜를 먼저 확인하세요."
    if re.search(r"라인업|캐스팅", kw):
        return "라인업·캐스팅 발표 직후 바로 쓰고, 발표 내용이 바뀌면 글을 고쳐 최신으로 유지하세요."
    if re.search(r"개봉|공개|출시|사전 ?예약", kw):
        return "공개·출시 1~2주 전에 발행하세요. 날짜가 확정되면 제목에 날짜를 넣어 고치는 게 좋습니다."
    if re.search(r"콘서트|내한|팬미팅|페스티벌|투어", kw):
        return "일정 발표 직후 또는 예매 오픈 1~2주 전에 발행하세요."
    return "이번 주 안에 발행하는 것을 권장합니다."


def preempt_scores(items):
    sat_vals = [math.log10(i["metrics"]["blog_total"] + 1) - (math.log10(i["metrics"]["volume"] + 1) if i["metrics"].get("volume") else 0)
                for i in items if i["metrics"].get("blog_total") is not None]
    sat_p = percentile_map(sat_vals)
    for it in items:
        m, p = it["metrics"], it["parts"]
        sat = None
        if m.get("blog_total") is not None:
            sat = sat_p(math.log10(m["blog_total"] + 1) - (math.log10(m["volume"] + 1) if m.get("volume") else 0))
        g, d = p.get("growth", 50), p.get("demand", 50)
        score = (0.4 * g + 0.35 * (100 - sat) + 0.25 * d) if sat is not None else (0.6 * g + 0.4 * d)
        if it.get("site_fit"):
            score += 4
        it["preempt"] = round(min(100.0, score), 1)
        it["preempt_label"] = "지금 선점" if it["preempt"] >= 68 else "준비해 두기" if it["preempt"] >= 55 else "지켜보기"
        sig = []
        if it["kind"] == "trend":
            sig.append("오늘 급상승")
        if it["kind"] == "watch":
            sig.append(f"관심: {it['src'].get('watch', it['seed'])}")
        if TICKET_RE.search(it["keyword"]):
            sig.append("예매 신호")
        elif re.search(r"개봉|공개|출시|사전 ?예약", it["keyword"]):
            sig.append("공개·출시 예정")
        if m.get("growth") is not None and m["growth"] >= 15:
            sig.append(f"검색 상승 +{round(m['growth'])}%")
        if m.get("blog_total") is not None and m["blog_total"] < 20000:
            sig.append(f"블로그 글 적음 {m['blog_total']:,}건")
        if it.get("site_fit"):
            sig.append("내 사이트 연계")
        it["signals"] = sig
        it["preempt_formula"] = ("상승세 40% + (100-포화도) 35% + 수요 25%" if sat is not None
                                 else "상승세 60% + 수요 40% (블로그 글 수 데이터 없음)") + (" + 내 사이트 연계 4점" if it.get("site_fit") else "")


def upcoming_calendar(today, days=75):
    out, seen = [], set()
    for k in range(0, 4):
        mo = (today.month - 1 + k) % 12 + 1
        for kw, cats, fixed in SEASON_SEEDS[mo]:
            if not fixed or kw in seen:
                continue
            yy = today.year + (1 if fixed[0] < today.month else 0)
            d = date(yy, fixed[0], fixed[1])
            dl = (d - today).days
            if 0 <= dl <= days:
                seen.add(kw)
                pub = max(today, d - timedelta(days=14))
                out.append({"name": kw, "date": d.isoformat(), "d_day": dl, "publish_by": pub.isoformat(),
                            "topics": sorted(set(cats))})
    for c in civic_active(today):  # 생활 제도: 마감일 기준
        if 0 <= c["days_left"] <= days:
            out.append({"name": c["name"] + " 마감", "date": c["end_date"].isoformat(), "d_day": c["days_left"],
                        "publish_by": max(today, c["end_date"] - timedelta(days=14)).isoformat(), "topics": [c["topic"]]})
    return sorted(out, key=lambda x: x["d_day"])


# ------------------------------------------------------------------ 생활 제도 달력: 매년 같은 시기에 돌아오는 신청·납부·마감

def suneung_day(y):
    """수능일: 보통 11월 셋째 목요일 (교육부 공고로 확정)."""
    d = date(y, 11, 1)
    first_thu = d + timedelta(days=(3 - d.weekday()) % 7)
    return first_thu + timedelta(days=14)


# start/end: (월, 일) 또는 함수(연도 → date). note: 해마다 반복되는 통상 시기(정확한 날짜는 그해 공고 확인).
CIVIC_CALENDAR = [
    {"name": "수능 이후 입시 일정", "start": lambda y: suneung_day(y) + timedelta(days=1), "end": (12, 31), "topic": "교육·학문",
     "seeds": ["수능 가채점", "수능 등급컷", "수능 성적 발표일", "정시 원서접수 기간", "정시 지원 전략"],
     "note": "수능 다음 날부터 가채점·등급컷, 12월 초 성적 통지, 12월 말 정시 원서접수로 이어집니다(날짜는 해마다 교육부·대교협 공고 확인)."},
    {"name": "지역가입자 건강보험료 조정", "start": (11, 1), "end": (11, 30), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["건강보험료 조정신청", "지역가입자 건강보험료", "건강보험료 11월 인상"],
     "note": "지역가입자 보험료는 매년 11월분부터 새 소득·재산 자료로 다시 계산돼 1년 동안 적용됩니다. 고지서를 받고 조정 신청 방법을 찾는 시기입니다."},
    {"name": "연말정산 미리보기", "start": (10, 20), "end": (12, 31), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["연말정산 미리보기", "연말정산 미리보기 서비스", "연말정산 카드 공제 한도", "연금저축 세액공제", "IRP 세액공제 한도"],
     "note": "국세청 홈택스 연말정산 미리보기가 열리는 시기라, 남은 기간 카드 사용·연금 납입 계획을 세우려는 검색이 몰립니다."},
    {"name": "고향사랑기부제 연말 마감", "start": (11, 15), "end": (12, 31), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["고향사랑기부제", "고향사랑기부제 답례품", "고향사랑기부제 세액공제"],
     "note": "12월 31일까지 기부해야 그해 세액공제를 받을 수 있어 연말에 기부와 검색이 몰립니다."},
    {"name": "에너지바우처 신청", "start": (11, 1), "end": (12, 31), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["에너지바우처 신청", "에너지바우처 대상", "에너지바우처 사용처"],
     "note": "동절기 난방비 지원이라 겨울 들어 검색이 늘고 연말에 신청이 마감되는 경우가 많습니다(신청 기간은 해마다 공고 확인)."},
    {"name": "종합부동산세 고지·납부", "start": (11, 20), "end": (12, 15), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["종합부동산세 고지서", "종부세 납부 기간", "종부세 분납"],
     "note": "11월 말 고지서가 나오고 12월 1~15일에 납부합니다. 고지서를 받은 직후 검색이 가장 많습니다."},
    {"name": "국가장학금 1차 신청", "start": (11, 20), "end": (12, 31), "topic": "교육·학문",
     "seeds": ["국가장학금 신청 기간", "국가장학금 1차 신청", "국가장학금 소득분위"],
     "note": "다음 학년도 1학기 국가장학금 1차 신청이 보통 11월 말~12월에 열립니다(한국장학재단 공고 확인)."},
    {"name": "국가건강검진 연말 마감", "start": (11, 1), "end": (12, 31), "topic": "건강·의학", "ymyl": True,
     "seeds": ["국가건강검진 연말", "건강검진 미수검", "국가건강검진 대상자 조회"],
     "note": "국가건강검진은 해당 연도 12월 31일까지 받아야 해서 연말에 예약 검색이 몰립니다."},
    {"name": "12월 자동차세 납부", "start": (12, 10), "end": (12, 31), "topic": "자동차",
     "seeds": ["12월 자동차세 납부", "자동차세 조회", "자동차세 연납 신청"],
     "note": "자동차세 2기분 납부 시기이고, 다음 해 1월 연납 할인을 미리 알아보는 시기입니다."},
    {"name": "자동차세 연납 할인", "start": (1, 1), "end": (1, 31), "topic": "자동차",
     "seeds": ["자동차세 연납", "자동차세 연납 할인", "자동차세 연납 신청 방법"],
     "note": "1월에 한 해 자동차세를 미리 내면 할인을 받을 수 있어 1월에 검색이 몰립니다(할인율은 해마다 확인)."},
    {"name": "새해 달라지는 제도", "start": (12, 1), "end": (1, 20), "topic": "비즈니스·경제",
     "seeds": ["{y2} 달라지는 것", "{y2} 달라지는 제도", "{y2} 최저시급"],
     "note": "12월 초 예산·세법이 확정되고 연말연시에 '새해 달라지는 것' 정리 수요가 큽니다."},
    {"name": "소상공인 정책자금 공고", "start": (12, 20), "end": (1, 31), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["소상공인 정책자금", "소상공인 정책자금 신청 방법", "소상공인 지원사업"],
     "note": "새해 정책자금·지원사업 공고가 연말연초에 나오는 경우가 많습니다(공고 시점은 추정, 공고 확인)."},
    {"name": "연말정산 간소화·환급", "start": (1, 10), "end": (2, 28), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["연말정산 간소화 서비스", "연말정산 기간", "연말정산 환급금 지급일"],
     "note": "1월 중순 간소화 자료가 열리고 2월에 회사 연말정산이 마무리됩니다."},
    {"name": "부가세 확정신고(2기)", "start": (1, 1), "end": (1, 25), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["부가세 신고 기간", "부가세 신고 방법", "간이과세자 부가세 신고"], "note": "개인사업자 2기 부가세 확정신고는 1월 25일까지입니다."},
    {"name": "부가세 확정신고(1기)", "start": (7, 1), "end": (7, 25), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["부가세 신고 기간", "부가세 신고 방법"], "note": "개인사업자 1기 부가세 확정신고는 7월 25일까지입니다."},
    {"name": "근로·자녀장려금 정기신청", "start": (5, 1), "end": (5, 31), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["근로장려금 신청", "근로장려금 자격", "자녀장려금 신청"], "note": "근로·자녀장려금 정기신청은 매년 5월입니다."},
    {"name": "종합소득세 신고", "start": (5, 1), "end": (5, 31), "topic": "비즈니스·경제", "ymyl": True,
     "seeds": ["종합소득세 신고 기간", "종합소득세 신고 방법", "종합소득세 환급"], "note": "종합소득세 신고·납부는 매년 5월 31일까지입니다."},
    {"name": "7월 재산세", "start": (7, 10), "end": (7, 31), "topic": "비즈니스·경제", "seeds": ["재산세 납부 기간", "재산세 조회"],
     "note": "주택분 재산세 1기분은 7월 16~31일에 납부합니다."},
    {"name": "9월 재산세", "start": (9, 10), "end": (9, 30), "topic": "비즈니스·경제", "seeds": ["9월 재산세", "재산세 조회"],
     "note": "주택분 재산세 2기분·토지분은 9월 16~30일에 납부합니다."},
    {"name": "8월 주민세", "start": (8, 10), "end": (8, 31), "topic": "비즈니스·경제", "seeds": ["주민세 납부", "주민세 조회"],
     "note": "주민세(개인분)는 8월 16~31일에 납부합니다."},
]
CIVIC_LEAD = 14  # 시작 2주 전부터 미리 쓰라고 알려 줌


def _civic_date(v, y):
    return v(y) if callable(v) else date(y, v[0], v[1])


def civic_active(today):
    """오늘 기준으로 '곧 시작'이거나 '진행 중'인 생활 제도 일정."""
    out = []
    for c in CIVIC_CALENDAR:
        for y in (today.year - 1, today.year, today.year + 1):
            st = _civic_date(c["start"], y)
            en = _civic_date(c["end"], y if _civic_date(c["end"], y) >= st else y + 1)
            if en < st:
                en = _civic_date(c["end"], y + 1)
            if st - timedelta(days=CIVIC_LEAD) <= today <= en:
                out.append({**c, "start_date": st, "end_date": en, "days_left": (en - today).days,
                            "days_to_start": (st - today).days})
                break
    return sorted(out, key=lambda c: c["days_left"])


# ------------------------------------------------------------------ 상시 키워드 사전 · 상시성 검증

def load_evergreen():
    try:
        d = json.loads((Path(__file__).parent / "evergreen.json").read_text(encoding="utf-8"))
        return ({t: [k for k in kws if not is_blocked(k)] for t, kws in d.get("topics", {}).items()},
                {norm(k): v for k, v in d.get("meta", {}).items()})
    except Exception:
        return {}, {}


EVERGREEN, EVERGREEN_META = load_evergreen()
FLAG_TEXT = {
    "ymyl": "돈·건강·법과 관련된 주제라 네이버도 신뢰도를 엄격히 봅니다. 기관 공식 자료(날짜 포함)를 근거로 쓰고, 승인·수익·효과·판결을 단정하지 마세요.",
    "changes": "앱 화면과 절차가 자주 바뀌는 주제입니다. 글에 확인 날짜를 적고, 직접 찍은 화면 캡처로 단계별로 보여 주세요.",
    "noad": "대출·보험 주제는 상품 추천·홍보 없이 제도 설명(금리 비교표·갱신 시기·조건)으로만 씁니다. 특정 상품 가입을 권하거나 링크로 유도하지 않습니다(금융소비자보호법 · 호규상 12/3).",
    "phone": "네이버가 검색 결과에 전화번호를 바로 보여 주는 경우가 많아 번호만 쓰면 클릭이 적을 수 있어요(추정). 운영시간·상담원 연결 순서·채팅 문의처럼 번호 외 정보를 함께 담으세요.",
}
EG_JOB = {"running": False, "pct": 0, "stage": "", "error": None}


def load_eg_check():
    try:
        return json.loads(EVERGREEN_CHECK_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"checked_at": None, "results": {}}


def datalab_monthly(cfg, keywords, today):
    """최근 24개월 월별 검색 추이(네이버 데이터랩). 키워드마다 [24개 값] (요청 안 상대값이지만 모양 비교엔 충분)."""
    first_this = today.replace(day=1)
    end = first_this - timedelta(days=1)                       # 지난달 말
    start = date(end.year - 2, end.month, 1) + timedelta(days=32)
    start = start.replace(day=1)                                 # 24개월 전 달의 1일
    out = {}
    for i in range(0, len(keywords), 5):
        batch = keywords[i:i + 5]
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "timeUnit": "month",
                "keywordGroups": [{"groupName": k, "keywords": [k]} for k in batch]}
        res = naver_call(cfg, "trend", body=body)
        for g in res.get("results", []):
            pts = {d["period"][:7]: d["ratio"] for d in g.get("data", [])}
            months = []
            y, mo = start.year, start.month
            while (y, mo) <= (end.year, end.month):
                months.append(pts.get(f"{y:04d}-{mo:02d}", 0.0))
                mo += 1
                if mo > 12:
                    y, mo = y + 1, 1
            out[norm(g["title"])] = {"series": [round(v, 1) for v in months], "end": end.strftime("%Y-%m")}
        time.sleep(0.12)
    return out


def judge_evergreen(r):
    """24개월 추이·검색수로 판정. verdict: 상시 / 대체로 상시 / 계절형 / 하락 / 검색 적음 / 미검증."""
    vol = r.get("volume")
    ser = r.get("series")
    if vol is not None and vol < 100:
        return "검색 적음", "월 검색 100회 미만이라 글을 써도 유입이 거의 없어요."
    if not ser or sum(ser) == 0:
        if vol:
            return "미검증", f"월 {vol:,}회 검색되지만 1년 추이는 아직 확인 못 했어요(API HUB 키 필요)."
        if r.get("ac"):
            return "미검증", "네이버 자동완성에 나오는 검색어예요. 1년 추이·검색수는 키가 있어야 검증돼요."
        return "미검증", ("자동완성 확인에 실패했어요(잠시 후 다시 검증)." if r.get("ac") is None
                         else "자동완성에 안 나와요. 사람들이 이 표현으로는 잘 안 찾아요.")
    last12, prev12 = ser[-12:], ser[-24:-12]
    mean = sum(last12) / 12
    if mean == 0:
        return "검색 적음", "최근 1년 검색이 거의 없어요."
    sd = (sum((v - mean) ** 2 for v in last12) / 12) ** 0.5
    cv = sd / mean
    peak = max(last12) / mean
    yoy = (mean - sum(prev12) / 12) / (sum(prev12) / 12) * 100 if prev12 and sum(prev12) else None
    r.update(cv=round(cv, 2), peakiness=round(peak, 2), yoy=round(yoy, 1) if yoy is not None else None)
    # 피크 달: 평균의 1.4배 넘는 달 (최근 12개월 기준, 실제 달 이름으로)
    ey, em = map(int, r.get("end", "2000-12").split("-"))
    months = [((em - 11 + i - 1) % 12) + 1 for i in range(12)]
    peaks = [months[i] for i, v in enumerate(last12) if v >= mean * 1.4]
    r["peak_months"] = sorted(set(peaks))
    if yoy is not None and yoy <= -35:
        return "하락", f"1년 전보다 검색이 {abs(yoy):.0f}% 줄었어요. 관심이 식는 중이에요."
    if cv >= 0.45 or peak >= 1.9:
        pm = ", ".join(f"{m}월" for m in r["peak_months"]) or "특정 달"
        return "계절형", f"{pm}에 검색이 몰려요(변동 {cv:.2f}). 그 달 3~4주 전에 쓰면 좋아요."
    if cv < 0.25 and peak < 1.5:
        return "상시", f"최근 1년 매달 고르게 검색돼요(변동 {cv:.2f}" + (f", 1년 전 대비 {yoy:+.0f}%" if yoy is not None else "") + ")."
    return "대체로 상시", f"1년 내내 검색되지만 달마다 차이가 조금 있어요(변동 {cv:.2f})."


def eg_score(r):
    """상시 키워드 점수: 검색수(40) + 꾸준함(35) + 경쟁 적음(25). 없는 값은 빼고 재계산 (추정)."""
    parts = []
    if r.get("volume"):
        parts.append((min(100, math.log10(r["volume"] + 1) / 5 * 100), 40))
    if r.get("cv") is not None:
        parts.append((max(0, 100 - r["cv"] * 160), 35))
    if r.get("blog_total") is not None and r.get("volume"):
        ratio = r["blog_total"] / max(r["volume"], 1)        # 검색 1회당 글 수 (작을수록 유리)
        parts.append((max(0, min(100, 100 - math.log10(ratio + 0.01) * 35 - 20)), 25))
    if not parts:
        return None
    return round(sum(v * w for v, w in parts) / sum(w for _, w in parts), 1)


def run_evergreen_check():
    """사전 전체를 검증: 자동완성(무료) → 월간 검색수(검색광고) → 24개월 추이(데이터랩) → 블로그 글 수(API HUB)."""
    cfg = load_config()
    today = datetime.now(KST).date()
    kws = list(dict.fromkeys(k for ks in EVERGREEN.values() for k in ks))
    res = {norm(k): {"keyword": k} for k in kws}

    def st(stage, pct):
        EG_JOB.update(stage=stage, pct=int(pct))

    st("네이버 자동완성 확인", 3)

    def ac(k):
        try:
            sug = naver_autocomplete(k)
            return k, any(norm(x).startswith(norm(k)) or norm(k).startswith(norm(x)) for x in sug) or bool(sug)
        except Exception:
            return k, None
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, (k, ok) in enumerate(ex.map(ac, kws)):
            res[norm(k)]["ac"] = ok
            if i % 25 == 0:
                st(f"네이버 자동완성 확인 ({i}/{len(kws)})", 3 + 22 * i / len(kws))
    if has_searchad(cfg):
        st("월간 검색수 조회", 26)
        try:
            vols = searchad_volumes(cfg, kws)
            for k in kws:
                v = vols.get(norm(k))
                if v:
                    res[norm(k)].update(volume=v["total"], comp=v["comp"], ad_depth=v.get("ad_depth"), ad_clicks=v.get("ad_clicks"))
        except Exception as e:
            EG_JOB["error"] = key_error_text(e, "검색광고")
        st("광고 클릭 단가(예상 입찰가) 조회", 38)
        try:
            bids = searchad_bids(cfg, kws)
            for k in kws:
                if norm(k) in bids:
                    res[norm(k)]["cpc"] = bids[norm(k)]
        except Exception as e:
            print("[예상 입찰가 조회 실패]", e)  # 없어도 나머지 판정은 진행
    if has_naver(cfg):
        st("24개월 검색 추이 조회", 45)
        try:
            dl = datalab_monthly(cfg, kws, today)
            for k in kws:
                if norm(k) in dl:
                    res[norm(k)].update(dl[norm(k)])
        except Exception as e:
            EG_JOB["error"] = key_error_text(e, "API HUB 검색어 트렌드")
        st("블로그 글 수 조회", 70)
        try:  # 키가 안 맞으면 650번 헛돌지 않게 한 번 먼저 시험
            naver_call(cfg, "blog", {"query": kws[0], "display": 1})
            blog_ok = True
        except Exception as e:
            blog_ok = False
            EG_JOB["error"] = key_error_text(e, "API HUB")

        def bt(k):
            try:
                return k, int(naver_call(cfg, "blog", {"query": k, "display": 1}).get("total", 0))
            except Exception:
                return k, None
        with ThreadPoolExecutor(max_workers=3) as ex:
            for i, (k, tot) in enumerate(ex.map(bt, kws if blog_ok else [])):
                if tot is not None:
                    res[norm(k)]["blog_total"] = tot
                if i % 25 == 0:
                    st(f"블로그 글 수 조회 ({i}/{len(kws)})", 70 + 25 * i / len(kws))
    for k, r in res.items():
        r["verdict"], r["reason"] = judge_evergreen(r)
        r["score"] = eg_score(r)
        # 고단가 판정: 예상 클릭 단가가 있으면 그것으로, 없으면 광고 경쟁도로 (추정)
        cpc = r.get("cpc")
        r["high_value"] = bool((cpc is not None and cpc >= 1000) or (cpc is None and r.get("comp") == "높음" and (r.get("ad_depth") or 0) >= 10))
    data = {"checked_at": datetime.now(KST).isoformat(timespec="seconds"), "results": res,
            "level": {"searchad": has_searchad(cfg), "naver": has_naver(cfg)}}
    DATA.mkdir(parents=True, exist_ok=True)
    EVERGREEN_CHECK_PATH.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    st("완료", 100)
    return data


def start_evergreen_check():
    if EG_JOB["running"]:
        return False
    EG_JOB.update(running=True, pct=0, stage="준비 중", error=None)

    def w():
        try:
            run_evergreen_check()
        except Exception as e:
            traceback.print_exc()
            EG_JOB["error"] = str(e)
        finally:
            EG_JOB["running"] = False
    threading.Thread(target=w, daemon=True).start()
    return True


def evergreen_seeds(topics, today, per_topic=4):
    """오늘의 추천에 넣을 상시 키워드: 검증 결과가 있으면 '상시·대체로 상시' 중 점수 높은 것, 없으면 날짜별로 돌아가며."""
    chk = load_eg_check().get("results", {})
    out = []
    soon = {today.month, today.month % 12 + 1}
    for t in topics:
        kws = [k for k in EVERGREEN.get(t, []) if EVERGREEN_META.get(norm(k), {}).get("auto", True)]
        if not kws:
            continue
        # 계절형으로 판정된 키워드는 피크 달(이번 달·다음 달)에만 넣음: 건보료 조정(11월) 같은 것
        peak = [chk[norm(k)] for k in kws if chk.get(norm(k), {}).get("verdict") == "계절형"
                and soon & set(chk[norm(k)].get("peak_months") or [])]
        out += [(t, r["keyword"], r) for r in sorted(peak, key=lambda r: -(r.get("score") or 0))[:2]]
        good = [chk[norm(k)] for k in kws if chk.get(norm(k), {}).get("verdict") in ("상시", "대체로 상시")]
        if good:
            good.sort(key=lambda r: -(r.get("score") or 0))
            pool = good[:per_topic * 3]
            off = today.toordinal() % max(1, len(pool))      # 매일 조금씩 다른 키워드
            pick = (pool[off:] + pool[:off])[:per_topic]
            out += [(t, r["keyword"], r) for r in pick]
        else:
            seasonal_or_bad = {norm(k) for k in kws if chk.get(norm(k), {}).get("verdict") in ("계절형", "하락", "검색 적음")}
            rest = [k for k in kws if norm(k) not in seasonal_or_bad]
            off = (today.toordinal() * per_topic) % max(1, len(rest))
            pick = (rest[off:] + rest[:off])[:per_topic]
            out += [(t, k, chk.get(norm(k), {})) for k in pick]
    return out


# ------------------------------------------------------------------ 행사 날짜 확인 (지난 행사 거르기)

EVENT_WORDS = re.compile(r"콘서트|공연|페스티벌|축제|팬미팅|내한|투어|뮤지컬|연극|전시|박람회|시상식|어워드|어워즈|MMA|MAMA|라인업|티켓|예매|불꽃|"
                         r"출시|발매|개봉|사전 ?예약|쇼케이스|공개일|출시일|발매일|개봉일|신청|접수|마감|모집|청약|세일|블프|블랙프라이데이|이벤트|프로모션|할인 ?행사|오픈일|개장|폐장|"
                         r"상장|상장일|IPO|ipo|공모주|공모가|수요예측|시상식|발표일|결과 발표")
EVENT_STRIP = {"라인업", "티켓팅", "티켓", "예매", "일정", "가격", "좌석", "좌석배치도", "시간", "장소", "정보", "예약", "사전예약", "오픈",
               "출시", "출시일", "발매", "발매일", "개봉", "개봉일", "공개일", "신청", "신청기간", "신청방법", "접수", "마감", "모집", "기간", "날짜", "상장", "상장일", "IPO", "ipo", "공모가", "시상식",
               "방법", "후기", "출연진", "날짜", "시간표", "타임테이블", "셋리스트", "굿즈", "주차", "가는법", "위치", "할인", "취켓팅"}
EVENT_GENERIC = {"콘서트", "공연", "페스티벌", "축제", "팬미팅", "내한", "투어", "뮤지컬", "연극", "전시", "연말", "연초", "겨울", "여름", "가을", "봄",
                 "영화", "드라마", "개봉", "공개", "출시", "예정", "국내", "해외", "서울", "부산", "추천", "무료", "단독", "아이돌", "클래식", "내년", "올해"}
PAST_RE = re.compile(r"성료|폐막|막\s?내려|막내려|성황리|마무리|열렸다|개최됐|진행됐|끝났|마쳤|폐회|대장정|피날레|막 올렸다|"
                     r"출시됐|출시했|정식 출시|발매됐|발매했|개봉했|개봉한|흥행|누적 관객|판매량|마감됐|마감했|접수 마감|조기 마감|종료됐|종료했|"
                     r"연기됐|연기했|출시 연기|발매 연기|무기한 연기|취소됐|취소했|중단됐|폐지|돌아온|출시 첫날|출시 첫 주|첫날 매출|하루 매출|판매 돌파|만장 돌파|관객 돌파|사용 후기|실사용|"
                     r"수상자 명단|수상했|수상…|다시 수상|영예|우뚝|트로피|품었다|휩쓸|결과 발표|당첨자 발표|합격자 발표|"
                     r"상장 첫날|상장 이틀째|상장 하루 만|상장했|상장 후|상장 이후|거래 시작|첫 거래|시총 .{0,6}달성|공모가.{0,4}(웃돌|밑돌|하회|상회)")
FUTURE_RE = re.compile(r"열린다|연다|개최한다|개최 예정|예정|앞두고|티켓 ?오픈|예매 ?오픈|사전 ?예약|D-\d|내달|다음 달|라인업 공개|라인업 발표|첫 공개|"
                       r"출시한다|출시 예정|발매한다|발매 예정|개봉한다|개봉 예정|접수한다|접수 시작|신청 시작|모집한다|오픈한다")
_event_cache = {}


def event_core(kw):
    words = [w for w in kw.split() if w not in EVENT_STRIP and not re.fullmatch(r"(19|20)\d\d(년)?", w)]
    core = " ".join(words).strip()
    proper = [w for w in words if w not in EVENT_GENERIC and not re.fullmatch(r"\d{1,2}월", w)]
    return core, bool(proper)


def title_dates(title, pub):
    """제목 속 '10월 4일', '10.3~5' 같은 날짜 → date 목록 (기사 날짜의 해 기준)."""
    out = []
    for mo, d in re.findall(r"(\d{1,2})월\s?(\d{1,2})일", title) + re.findall(r"(?<![\d.])(\d{1,2})\.(\d{1,2})(?![\d.])(?!\s?(?:배|km|%|조|억|만|점|kg|m|명|원|개|도|시간|년|위|세|g|cm|mm|ℓ|L|배럴|포인트|p|%p|bp|mm))", title):
        mo, d = int(mo), int(d)
        if 1 <= mo <= 12 and 1 <= d <= 31:
            try:
                dt = date(pub.year, mo, d)
            except ValueError:
                continue
            if (pub - dt).days > 200:  # 연말 기사에 나온 '1월 5일'은 다음 해
                dt = date(pub.year + 1, mo, d)
            out.append(dt)
    for mo in re.findall(r"(\d{1,2})월\s?(?:중|초|말|개최|열려|예정)", title):
        mo = int(mo)
        if 1 <= mo <= 12:
            dt = date(pub.year + (1 if (pub.month - mo) > 6 else 0), mo, 15)
            out.append(dt)
    return out


def check_event(kw, today):
    """구글 뉴스로 행사가 이미 끝났는지 확인. status: upcoming / past / unknown / generic."""
    core, proper = event_core(kw)
    if not proper or not EVENT_WORDS.search(kw):
        return {"status": "generic"}
    key = norm(core) + "|" + today.isoformat()
    if key in _event_cache:
        return _event_cache[key]
    res = {"status": "unknown", "core": core}
    try:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": f"{core} when:150d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
        root = ET.fromstring(http_get(url, timeout=10))
        need = [norm(w) for w in core.split() if len(w) >= 2 and w not in EVENT_GENERIC] or [norm(core)]
        arts = []
        for it in root.iter("item"):
            title = strip_tags(it.findtext("title") or "")
            src = ""
            if " - " in title:
                title, src = title.rsplit(" - ", 1)
            if not all(n in norm(title) for n in need):
                continue
            try:
                pub = parsedate_to_datetime(it.findtext("pubDate")).astimezone(KST).date()
            except Exception:
                continue
            arts.append({"title": title.strip(), "source": src.strip(), "link": (it.findtext("link") or "").strip(),
                         "pub": pub, "dates": title_dates(title, pub)})
        arts.sort(key=lambda a: a["pub"], reverse=True)
        fut = [(d, a) for a in arts for d in a["dates"] if d >= today]
        past = [(d, a) for a in arts for d in a["dates"] if d < today and (today - d).days <= 150]
        past_sig = [a for a in arts if PAST_RE.search(a["title"]) and (today - a["pub"]).days <= 90
                    and not any(d >= today for d in a["dates"])]
        fut_sig = [a for a in arts if FUTURE_RE.search(a["title"]) and (today - a["pub"]).days <= 7
                   and not PAST_RE.search(a["title"])]
        # 가장 최근 기사가 '끝났다' 쪽이면 지난 행사로 (다음 회차 소식이 그 뒤에 나왔으면 예정으로)
        latest_past = max([a["pub"] for a in past_sig] + [a["pub"] for _, a in past], default=None)
        latest_fut = max([a["pub"] for _, a in fut] + [a["pub"] for a in fut_sig], default=None)
        # 최근 2일 기사가 '이미 열렸다·수상했다'면, 오늘 날짜가 적힌 예고 기사보다 우선 (당일 끝난 행사)
        recent_past = [a for a in arts if (today - a["pub"]).days <= 2 and PAST_RE.search(a["title"])]
        later = [d for a in arts if (today - a["pub"]).days <= 7 for d in a["dates"] if d > today]
        if recent_past and not later:
            res = {"status": "past", "date": today.isoformat(), "evidence": recent_past[0]}
        elif fut and (latest_past is None or latest_fut >= latest_past):
            d, a = min(fut, key=lambda x: x[0])
            res = {"status": "upcoming", "date": d.isoformat(), "evidence": a}
        elif fut_sig and (latest_past is None or latest_fut > latest_past):
            res = {"status": "upcoming", "evidence": fut_sig[0]}
        elif past or past_sig:
            d = max((x[0] for x in past), default=None)
            res = {"status": "past", "date": d.isoformat() if d else None,
                   "evidence": (max(past, key=lambda x: x[1]["pub"])[1] if past else past_sig[0])}
        elif arts:
            res = {"status": "unknown", "evidence": arts[0]}
        res["core"] = core
    except Exception:
        res = {"status": "unknown", "core": core, "error": True}
    if res.get("evidence"):
        ev = res["evidence"]
        res["evidence"] = {"title": ev["title"], "source": ev["source"], "link": ev["link"], "pub": ev["pub"].isoformat()}
    _event_cache[key] = res
    return res


def filter_past_events(items, today, limit=60):
    """행사형 키워드의 날짜를 뉴스로 확인해 이미 끝난 행사는 빼고, 나머지에는 확인 결과를 붙임."""
    targets = [it for it in items if EVENT_WORDS.search(it["keyword"])][:limit]
    with ThreadPoolExecutor(max_workers=6) as ex:
        for it, ev in zip(targets, ex.map(lambda it: check_event(it["keyword"], today), targets)):
            it["event"] = ev
    past = [it for it in items if it.get("event", {}).get("status") == "past"]
    return [it for it in items if it.get("event", {}).get("status") != "past"], past


def event_line(ev):
    """화면에 보여 줄 한 줄: 무엇을 근거로 판단했는지."""
    if not ev or ev.get("status") in (None, "generic"):
        return ""
    e = ev.get("evidence") or {}
    src = f" ({e.get('source', '')} {e.get('pub', '')[5:].replace('-', '.')})" if e else ""
    if ev["status"] == "upcoming":
        when = ""
        if ev.get("date"):
            dd = date.fromisoformat(ev["date"])
            when = f"{dd.month}월 {dd.day}일 예정 · "
        return f"일정 확인: {when}기사 “{e.get('title', '')}”{src}"
    if ev["status"] == "past":
        return f"지난 행사: “{e.get('title', '')}”{src}"
    return "일정 미확인: 최근 기사에서 날짜를 찾지 못했어요. 쓰기 전에 공식 공지·예매처에서 날짜를 꼭 확인하세요."


def run_preempt():
    t0 = time.time()
    cfg = load_config()
    now = datetime.now(KST)
    today = now.date()
    rng = random.Random(time.time())
    m2 = today.month % 12 + 1
    y2 = today.year + (1 if today.month >= 10 else 0)
    plan = [("선제", "선제", sd.format(m2=m2, y2=y2), "preempt", {}) for sd in PREEMPT_SEEDS]
    for name in cfg.get("watchlist", [])[:20]:
        name = name.strip()
        if name:
            plan += [("선제", "선제", name + suf, "watch", {"watch": name}) for suf in WATCH_SUFFIX]
    sources = {}
    trends = []
    try:
        _tp = [t for t in cfg.get("topics", []) if t in TOPICS]
        trends = [t for t in fetch_google_trends() if korean_trend(t) and not is_blocked(t["keyword"])
                  and not trend_blocked(t)]
        sources["구글 트렌드"] = {"ok": True, "note": f"급상승 {len(trends)}개 확인"}
    except Exception:
        sources["구글 트렌드"] = {"ok": False, "note": "연결 실패"}
    for t in trends[:10]:
        plan.append(("선제", "선제", t["keyword"], "trend",
                     {"traffic": t.get("traffic"), "news": t["news"][0]["title"] if t.get("news") else ""}))
    cands, n_q, n_ok = collect_candidates(plan, {"depth2": 2}, rng, set())
    sources["네이버 자동완성"] = {"ok": n_ok > 0, "note": f"{n_ok}회 조회 · 후보 {len(cands)}개"}
    cands = [c for c in cands if EVENT_RE.search(c["keyword"])]
    for c in cands:
        c["cat"] = c["sub"] = guess_topic(c["keyword"])
    items = pick_for_measure(cands, 90, rng, per_topic_min=12, per_seed=3)
    items = sorted(items, key=lambda c: -c["_pre"])[:90]
    items, past = filter_past_events(items, today, limit=90)
    items = items[:70]
    n_up = sum(1 for it in items if it.get("event", {}).get("status") == "upcoming")
    sources["행사 날짜 확인"] = {"ok": True, "note": f"지난 행사 {len(past)}개 제외 · 날짜 확인 {n_up}개"}
    measure(cfg, items, today, rng, sources, 30, 90)
    finalize(items, today, cfg)
    preempt_scores(items)
    for it in items:
        it["timing"] = publish_timing(it, today)
        ev = it.get("event") or {}
        it["event_line"] = event_line(ev)
        if ev.get("status") == "upcoming" and ev.get("date"):
            dd = date.fromisoformat(ev["date"])
            left = (dd - today).days
            it["timing"] = (f"행사일 {dd.month}월 {dd.day}일(D-{left}) 기준, " +
                            ("지금 바로 발행하세요." if left <= 14 else f"{max(1, left - 21)}일 안에 발행하면 좋습니다.")) + " " + it["timing"]
        elif ev.get("status") == "unknown":
            it["preempt"] = round(it["preempt"] * 0.85, 1)  # 날짜를 못 찾은 건 조금 낮춰서
    items.sort(key=lambda c: -c["preempt"])
    result_past = [{"keyword": it["keyword"], "line": event_line(it.get("event"))} for it in past[:20]]
    result = {"generated_at": now.isoformat(timespec="seconds"), "items": items, "sources": sources,
              "calendar": upcoming_calendar(today), "watchlist": cfg.get("watchlist", []), "past_events": result_past,
              "stats": {"candidates": len(cands), "items": len(items), "seconds": round(time.time() - t0)}}
    DATA.mkdir(parents=True, exist_ok=True)
    PREEMPT_PATH.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def start_job():
    with _lock:
        if JOB["running"]:
            return False
        JOB.update(running=True, log=[], result=None, error=None, stage="준비 중", pct=0)

    def worker():
        try:
            res = run_job()
            with _lock:
                JOB["result"] = res
            try:
                auto_drafts(res)
            except Exception:
                traceback.print_exc()
        except Exception as e:
            traceback.print_exc()
            with _lock:
                JOB["error"] = str(e)
        finally:
            with _lock:
                JOB["running"] = False

    threading.Thread(target=worker, daemon=True).start()
    return True


# ------------------------------------------------------------------ 저장함

def load_saved():
    try:
        return json.loads(SAVED_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def write_saved(items):
    DATA.mkdir(parents=True, exist_ok=True)
    SAVED_PATH.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")


SAVED_RANK = {"쓸 예정": 0, "작성 중": 1, "발행 완료": 2}


def sync_saved_status(saved=None, posts=None, drafts=None):
    """저장함 상태를 초안·발행과 맞춤(허브 12/2 호규상 "당뇨글은 썼는데 여기선 쓸 예정이라고 계속 되어 있음").
    같은 키워드(띄어쓰기·대소문자 무시) 초안이 있으면 '작성 중', 그 초안이 '발행 완료'이거나 내 블로그 전체 글 목록 제목에 키워드 낱말이 모두 있으면 '발행 완료'.
    사람이 고른 상태가 더 앞선 단계면 그대로(뒤로 되돌리지 않음). 바꾼 저장함 목록(바꾼 게 없으면 None)."""
    saved = load_saved() if saved is None else saved
    drafts = WRITER.index() if drafts is None else drafts
    posts = (_myblog_cache.get("posts") or []) if posts is None else posts
    titles = [norm(p.get("title", "")) for p in posts]
    dmap = {}
    for d in drafts:
        k = norm(d.get("keyword", ""))
        if k:
            dmap[k] = max(dmap.get(k, 0), 2 if d.get("status") == "발행 완료" else 1)
    changed = False
    for x in saved:
        kw = (x.get("item") or {}).get("keyword", "")
        want = dmap.get(norm(kw), 0)
        words = [norm(w) for w in kw.split() if len(w) >= 2]
        if words and any(all(w in t for w in words) for t in titles):
            want = 2
        if want > SAVED_RANK.get(x.get("status"), 0):
            x["status"] = {1: "작성 중", 2: "발행 완료"}[want]
            changed = True
    return saved if changed else None


def _sync_saved_now(fetch=False):
    try:
        if fetch:
            my_blog_posts(load_config())
        out = sync_saved_status()
        if out is not None:
            write_saved(out)
    except Exception:
        traceback.print_exc()


# ------------------------------------------------------------------ 웹 서버

SECRET_KEYS = ("naver_client_id", "naver_client_secret", "searchad_api_key", "searchad_secret",
               "searchad_customer_id", "kakao_rest_key", "anthropic_api_key", "gemini_api_key", "wp_app_pw")


def mask(v):
    return (v[:3] + "•" * 6 + v[-2:]) if v and len(v) > 7 else ("•" * 6 if v else "")


def check_keys(cfg):
    out = {}
    today = datetime.now(KST).date()
    if has_searchad(cfg):
        try:
            v = searchad_volumes(cfg, ["블로그"])
            out["searchad"] = {"ok": bool(v), "message": "연결됨" if v else "연결됐지만 결과가 비어 있어요"}
        except Exception as e:
            out["searchad"] = {"ok": False, "message": key_error_text(e, "검색광고")}
    else:
        out["searchad"] = {"ok": False, "message": "키를 넣어 주세요"}
    if has_naver(cfg):
        try:
            naver_call(cfg, "blog", {"query": "블로그", "display": 1})
            msg = "블로그 검색 연결됨" + (" (예전 개발자센터 키)" if _naver_mode["mode"] == "legacy" else "")
            try:
                datalab_trends(cfg, ["블로그"], today)
                msg += " · 검색어 트렌드 연결됨"
                ok = True
            except Exception as e:
                msg += " · 검색어 트렌드: " + key_error_text(e, "API HUB")
                ok = False
            out["naver"] = {"ok": ok, "message": msg}
        except Exception as e:
            out["naver"] = {"ok": False, "message": key_error_text(e, "API HUB")}
    else:
        out["naver"] = {"ok": False, "message": "키를 넣어 주세요"}
    if cfg.get("kakao_rest_key"):
        try:
            kakao_blog_total(cfg, "블로그")
            out["kakao"] = {"ok": True, "message": "연결됨"}
        except Exception as e:
            out["kakao"] = {"ok": False, "message": key_error_text(e, "카카오")}
    else:
        out["kakao"] = {"ok": False, "message": "선택 사항"}
    return out


def app_state():
    cfg = load_config()
    auto_topics = False
    if not cfg.get("topics"):  # 처음이면 고르는 단계 없이 '공연·여행 (떠나셈 맞춤)'으로 바로 시작
        cfg["topics"] = list(TOPIC_PRESETS[0]["topics"])
        save_config(cfg)
        auto_topics = True
    stage = 1 + has_searchad(cfg) + has_naver(cfg)
    td = datetime.now(KST).date()
    fmt = dict(m=td.month, s=season_of(td.month), y=td.year)
    examples = {t: [sd.format(**fmt) for sd in seeds[:2]] for t, seeds in TOPICS.items()}
    return {"topics_catalog": {g: list(ts) for g, ts in TOPIC_GROUPS.items()}, "topics": cfg["topics"],
            "topic_examples": examples, "topic_presets": TOPIC_PRESETS, "version": APP_VERSION, "data_dir": str(DATA), "auto_topics": auto_topics,
            "include_issues": cfg.get("include_issues", True), "my_keywords": cfg.get("my_keywords", []),
            "update": {k: _update[k] for k in ("latest", "notes", "available", "error")},
            "editor_fs": cfg.get("editor_fs") or {"body": 16, "heading": 19, "small": 13},
            "sync": {"data_dir": str(DATA), "local": str(DATA) == str(local_data_dir()), "gdrive": str(gdrive_dir() or ""), "missing": SHARED_MISSING,
                     "host": HOST, "others": other_hosts(), "lead": lead_host(), "lead_ai": lead_host(need_ai=True)},  # 자동 작업을 실제로 맡은 PC(호규상 12/17 "문구 고쳐")
            "auto": {"startup": bool(startup_shortcut_path() and startup_shortcut_path().exists()),
                     "windows": os.name == "nt", "hours": cfg.get("auto_refresh_hours", 4),
                     "drafts_per_day": cfg.get("auto_draft_per_day", 0),
                     "morning": bool(cfg.get("morning_drafts", False)), "morning_time": cfg.get("morning_time", "06:40"),
                     "morning_last": {k: ({i: {x: j.get(x) for x in ("state", "error", "tries")} for i, j in v.items()} if k == "jobs" else v) for k, v in (MORNING["last"] or _morning_state()).items() if k != "volumes"}, "morning_running": MORNING["running"]},
            "learn": {"blog_id": cfg.get("blog_id", ""), "dislikes": cfg.get("dislikes", [])[-30:],
                      "posts": len(_myblog_cache["posts"]) if _myblog_cache["id"] else None, "error": _myblog_cache["error"]},
            "ai": {"provider": cfg.get("ai_provider", "antigravity"), "agy_path": cfg.get("agy_path", ""), "agy_model": cfg.get("agy_model", ""),
                   "antigravity": bool(_writer.find_agy(cfg.get("agy_path", ""))), "web": cfg.get("ai_web_check", True),
                   "claude_code_path": cfg.get("claude_code_path", ""), "gemini_cli_path": cfg.get("gemini_cli_path", ""),
                   "gemini_cli": bool(_writer.find_gemini_cli(cfg.get("gemini_cli_path", ""))),
                   "claude": bool(cfg.get("anthropic_api_key")), "gemini": bool(cfg.get("gemini_api_key")),
                   "gemini_model": cfg.get("gemini_model", ""), "drafts": len(WRITER.index())},
            "scale": cfg["scale"], "scales": list(SCALES), "keys": {"searchad": has_searchad(cfg), "naver": has_naver(cfg),
                                                                    "kakao": bool(cfg.get("kakao_rest_key"))},
            "level": stage, "usage": usage_today(), "limits": DAILY_LIMITS,
            "masked": {k: mask(cfg.get(k, "")) for k in SECRET_KEYS},
            "wp": {"site": cfg.get("wp_site", ""), "user": cfg.get("wp_user", ""), "has_pw": bool(cfg.get("wp_app_pw")),
                   "status": cfg.get("wp_status", "publish"), "auto": bool(cfg.get("wp_auto", True)), "lead": i_lead(need_ai=True), "since": cfg.get("wp_since", "")},
            "watchlist": cfg.get("watchlist", []), "site": cfg.get("site", {}), "site_tools": cfg.get("site_tools", []), "site_boost": cfg.get("site_boost", True),
            "offer_options": list(OFFER_TRIGGERS)}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if not isinstance(body, (bytes, bytearray)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html"):
            html = (STATIC / "index.html").read_text(encoding="utf-8")
            html = html.replace("/static/app.css", f"/static/app.css?v={APP_VERSION}").replace(
                "/static/app.js", f"/static/app.js?v={APP_VERSION}").replace("/static/table_png.js", f"/static/table_png.js?v={APP_VERSION}")
            return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/api/version":
            return self._send(200, {"version": APP_VERSION})
        if path.startswith("/static/"):
            name = path[len("/static/"):]
            f = STATIC / name
            types = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
                     ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2"}
            if not re.fullmatch(r"(fonts/|vendor/pdfjs/)?[\w.-]+", name) or not f.exists() or f.suffix not in types:  # vendor/pdfjs: PDF 글자 읽기(12/2)
                return self._send(404, {"error": "not found"})
            return self._send(200, f.read_bytes(), types[f.suffix])
        m = re.fullmatch(r"/api/visit/([\w\-]{4,60})/(\d{2}\.(?:jpg|png))", path)
        if m:
            f = DATA / "visits" / m.group(1) / m.group(2)
            if not f.exists():
                return self._send(404, {"error": "not found"})
            return self._send(200, f.read_bytes(), "image/png" if f.suffix == ".png" else "image/jpeg")
        if path == "/api/index/topics":
            return self._send(200, index_topics())
        if path == "/api/overlap":  # 기획안 화면: 이 키워드와 같은 대상 글(최근 7일·그 전)
            kw = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("kw", [""])[0].strip()[:60]
            cfg = load_config()
            rows = overlap_rows(cfg)
            hits = ledger_hits(kw, rows) if kw else []
            led = len(public_ledger()) or len(load_ledger().get("rows") or [])
            return self._send(200, {"recent": [h for h in hits if h["recent"]][:5], "older": [h for h in hits if not h["recent"]][:3],
                                    "checked": len(rows), "blog_posts": len(_myblog_cache["posts"]) if _myblog_cache["id"] else 0, "ledger": led,
                                    "blog_id": bool((cfg.get("blog_id") or "").strip())})
        if path == "/api/ledger":
            d = load_ledger()
            return self._send(200, {"imported_at": d.get("imported_at", ""), "n": len(d.get("rows") or []), "public": len(public_ledger()), "public_error": _public_ledger["error"],
                                    "latest": max((r.get("date", "") for r in d.get("rows") or []), default="")})
        if path == "/api/state":
            return self._send(200, app_state())
        if path == "/api/status":
            with _lock:
                return self._send(200, {"running": JOB["running"], "log": JOB["log"][-30:], "error": JOB["error"],
                                        "stage": JOB["stage"], "pct": JOB["pct"],
                                        "result_id": (JOB["result"] or {}).get("id")})
        if path == "/api/history":
            return self._send(200, list_history())
        if path.startswith("/api/history/"):
            rid = path.rsplit("/", 1)[-1]
            p = HISTORY / f"{rid}.json"
            if not re.fullmatch(r"[\d_-]+", rid) or not p.exists():
                return self._send(404, {"error": "not found"})
            d = json.loads(p.read_text(encoding="utf-8"))
            d["id"] = rid
            return self._send(200, freshen(d))
        if path == "/api/saved":
            _sync_saved_now()  # 초안·발행과 상태 맞춤(내 블로그 목록은 캐시만 — 켤 때 한 번 받아 옴)
            return self._send(200, load_saved())
        if path == "/api/ideas":
            k = norm(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("keyword", [""])[0])
            st = IDEAS.get(k) or {}
            return self._send(200, {"running": bool(st.get("running")), "ideas": st.get("ideas", []), "error": st.get("error", ""),
                                    "seconds": round(time.time() - st["started"]) if st.get("started") else 0})
        if path == "/api/agy/install":
            return self._send(200, AGY_JOB)
        m = re.fullmatch(r"/api/entphoto/([\w\-]{4,100})/(\d\.(?:png|jpg))", path)
        if m:
            f = entphoto_dir(m.group(1)) / m.group(2)
            if not f.exists():
                return self._send(404, {"error": "not found"})
            return self._send(200, f.read_bytes(), "image/png" if f.suffix == ".png" else "image/jpeg")
        if path == "/api/entnews":
            return self._send(200, ent_news_state())
        m = re.fullmatch(r"/api/entphoto/([\w\-]{4,100})", path)
        if m:
            st = ENT_JOBS.get(m.group(1)) or {}
            rec = WRITER.get(m.group(1)) or {}
            ph = rec.get("ent_photos") or st.get("photos") or []
            return self._send(200, {"running": bool(st.get("running")), "error": st.get("error", ""), "photos": ph,
                                    "dropped": next((p.get("dropped") for p in ph if p.get("dropped")), "")})
        m = re.fullmatch(r"/api/genimg/([\w\-]{4,100})/(\d{2}\.(?:png|jpe?g|webp))", path)
        if m:
            f = genimg_dir(m.group(1)) / m.group(2)
            if not f.exists():
                return self._send(404, {"error": "not found"})
            return self._send(200, f.read_bytes(), {".png": "image/png", ".webp": "image/webp"}.get(f.suffix.lower(), "image/jpeg"))
        m = re.fullmatch(r"/api/genimg/([\w\-]{4,100})", path)
        if m:
            return self._send(200, genimg_state(m.group(1)))
        if path == "/api/agy/imagetest":
            return self._send(200, {**IMGTEST_JOB, "seconds": round(time.time() - IMGTEST_JOB["started"]) if IMGTEST_JOB["running"] else 0})
        if path == "/api/plan":
            if not PLAN_JOB["text"]:
                try:
                    PLAN_JOB["text"] = (WRITER.mem_dir / "오늘의_글_계획_최근.md").read_text(encoding="utf-8")
                except Exception:
                    pass
            return self._send(200, {**PLAN_JOB, "seconds": round(time.time() - PLAN_JOB["started"]) if PLAN_JOB["running"] else 0,
                                    "guide": _writer.plan_guide(WRITER)})
        if path == "/api/voice":
            return self._send(200, {"profile": WRITER.voice(), "path": str(WRITER.voice_path), "job": {**VOICE_JOB,
                                    "seconds": round(time.time() - VOICE_JOB["started"]) if VOICE_JOB["running"] else 0}})
        if path == "/api/update/check":
            u = check_update(force=True)
            auto, busy = bool(load_config().get("auto_update", True)), update_busy()
            if u.get("available") and auto and busy:
                _update["want"] = True  # 쓰던 글이 끝나면 update_loop가 적용
            return self._send(200, {**u, "current": APP_VERSION, "auto": auto, "busy": busy})
        if path == "/api/draft/status":
            return self._send(200, draft_status())
        if path == "/api/drafts":
            return self._send(200, WRITER.index())
        m = re.fullmatch(r"/api/drafts/([\w\-]+)(/docx)?", path)
        if m:
            rec = WRITER.get(m.group(1))
            if not rec:
                return self._send(404, {"error": "초안을 찾지 못했어요"})
            if not m.group(2) and _writer.DDU_HEAD not in (rec.get("text") or "") and _writer.is_ddu_post(rec.get("text", ""), rec):  # 저장돼 있던 국내 여행·맛집 초안에도 떠나셈 안내를 한 번(허브 12/2)
                WRITER.update(rec["id"], text=_writer.add_ddu(rec["text"], rec))
                rec = WRITER.get(rec["id"]) or rec
            if rec.get("img_state") == "pending" and not m.group(2):
                try:
                    if _writer.reframe_offline_and_save(WRITER, rec["id"]):  # 열자마자 새 틀로(AI 없이, 내용 그대로)
                        rec = WRITER.get(rec["id"])
                    elif ai_ready(load_config()):  # 그걸로 안 되는 초안만 AI가 바로 다음 차례로
                        prioritize_img(rec["id"])
                        rec["img_wait"] = img_wait(rec["id"])
                except Exception:
                    traceback.print_exc()
            if m.group(2):
                data = _writer.build_docx(rec["text"], rec.get("title") or rec["keyword"])
                name = _writer.docx_filename(rec)
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                self.send_header("Content-Disposition", "attachment; filename=\"draft.docx\"; filename*=UTF-8''" + urllib.parse.quote(name))
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            return self._send(200, rec)
        if path == "/api/memory":
            return self._send(200, {"guide": WRITER.guide(), "guide_copy": _writer.fill_palette(WRITER.guide()) + "\n\n---\n\n" + _writer.image_rules(), "guide_essay": WRITER.guide("essay"), "guide_deal": WRITER.guide("deal"),
                                    "guide_deal_path": str(WRITER.guide_file("deal")),
                                    "memory": _writer.build_memory(WRITER, load_config(), load_saved()),
                                    "guide_path": str(WRITER.guide_path), "guide_essay_path": str(WRITER.guide_file("essay")),
                                    "memory_path": str(WRITER.memory_path)})
        if path == "/api/hot":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            return self._send(200, hot_now(refresh=q.get("refresh") == ["1"]))
        if path == "/api/evergreen":
            chk = load_eg_check()
            return self._send(200, {"topics": EVERGREEN, "meta": EVERGREEN_META, "results": chk.get("results", {}), "checked_at": chk.get("checked_at"),
                                    "level": chk.get("level"), "job": EG_JOB,
                                    "count": sum(len(v) for v in EVERGREEN.values())})
        if path == "/api/news":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            data = news_cached(refresh=q.get("refresh") == ["1"])
            return self._send(200, {"sections": data, "dropped": NEWS_DROPPED,
                                    "fetched_at": datetime.fromtimestamp(_news_cache["at"], KST).isoformat(timespec="seconds")})
        if path == "/api/preempt":
            try:
                return self._send(200, freshen(json.loads(PREEMPT_PATH.read_text(encoding="utf-8"))))
            except Exception:
                return self._send(200, {"items": None, "calendar": upcoming_calendar(datetime.now(KST).date())})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        # 설정을 바꾸는 요청은 한 번에 하나씩: 동시에 들어와도 서로 덮어쓰지 않게
        if urllib.parse.urlparse(self.path).path in ("/api/prefs", "/api/keys", "/api/autostart"):
            with _cfg_lock:
                return self._do_post()
        return self._do_post()

    def _do_post(self):
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}") if length else {}
        except ValueError:
            return self._send(400, {"error": "잘못된 요청"})
        if path == "/api/ledger/import":  # 통합 허브 콘텐츠 장부(content/ledger.csv) → 이 PC에만 저장, 추천에서 겹침을 거름
            try:
                out = parse_ledger_csv(str(body.get("csv") or ""))
            except Exception:
                return self._send(400, {"error": "CSV를 읽지 못했어요"})
            if not out:
                return self._send(400, {"error": "콘텐츠 장부 형식(날짜·상태·섹션·채널·제목·대상·주소)이 아니에요"})
            (DATA / "ledger.json").write_text(json.dumps({"imported_at": datetime.now(KST).isoformat(timespec="seconds"), "rows": out}, ensure_ascii=False), encoding="utf-8")
            return self._send(200, {"imported_at": datetime.now(KST).isoformat(timespec="seconds"), "n": len(out), "latest": max(r["date"] for r in out)})
        if path == "/api/index/import":  # INDEX MASTER 목록(index_master.csv) 불러오기 → 이 PC에만 저장
            import csv as _csv, io as _io
            text = str(body.get("csv") or "").lstrip("\ufeff")
            try:
                rows = list(_csv.DictReader(_io.StringIO(text)))
            except Exception:
                return self._send(400, {"error": "CSV를 읽지 못했어요"})
            # 열 이름은 띄어쓰기·밑줄을 빼고 비교(INDEX MASTER가 11/29 표 머리를 '국문_지수명'→'지표명'처럼 바꿈). 옛 이름·새 이름을 한 표에 둠
            key = lambda k: re.sub(r"[\s_]", "", str(k or "").lstrip("\ufeff"))
            COLS = {"id": ("ID", "id"), "name": ("국문지수명", "지수명", "지표명", "name"), "name_en": ("영문공식명", "영문명"),
                    "cat": ("대분류",), "sub": ("세부분류",), "org": ("발표기관",), "scope": ("측정대상범위", "측정대상"), "cycle": ("갱신주기",),
                    "summary": ("핵심요약", "내용"), "url": ("원본링크", "출처"), "conf": ("신뢰도(높음/추정)", "신뢰도"), "tags": ("태그",),
                    "hook": ("블로그소재", "소재"), "posted": ("블로그발행일", "발행일"), "state": ("운영상태", "상태")}
            items = []
            for r in rows:
                r = {key(k): str(v or "").strip() for k, v in r.items()}
                it = {f: next((r[k] for k in ks if r.get(k)), "") for f, ks in COLS.items()}
                if not it["name"]:
                    continue
                it["id"] = it["id"] or it["name"]
                items.append(it)
            if not items:
                return self._send(400, {"error": "INDEX MASTER 목록 형식(지표명 열)이 아니에요"})
            (DATA / "index_topics.json").write_text(json.dumps({"imported_at": datetime.now(KST).isoformat(timespec="seconds"), "items": items}, ensure_ascii=False), encoding="utf-8")
            return self._send(200, index_topics())
        if path == "/api/visit/photo":  # 방문 후기 사진 1장 (화면에서 방향·크기·살짝 보정까지 마친 JPG)
            import base64
            vid, idx, data = str(body.get("vid") or ""), body.get("idx"), str(body.get("data") or "")
            if not re.fullmatch(r"[\w\-]{4,60}", vid) or not isinstance(idx, int) or not 1 <= idx <= 60:
                return self._send(400, {"error": "사진 정보가 잘못됐어요"})
            try:
                raw = base64.b64decode(data.split(",", 1)[-1], validate=False)
            except Exception:
                return self._send(400, {"error": "사진을 읽지 못했어요"})
            if not raw.startswith(b"\xff\xd8") or len(raw) > 8_000_000:
                return self._send(400, {"error": "JPG 사진만, 8MB 이하로 올릴 수 있어요"})
            d = DATA / "visits" / vid
            d.mkdir(parents=True, exist_ok=True)
            name = f"{idx:02d}.jpg"
            (d / name).write_bytes(raw)
            return self._send(200, {"file": name})
        if path == "/api/visit/open":  # 블로그에 올릴 사진 폴더 열기 (01, 02 … 순서 = 글 속 사진 번호)
            vid = str(body.get("vid") or "")
            d = DATA / "visits" / vid
            if not re.fullmatch(r"[\w\-]{4,60}", vid) or not d.exists():
                return self._send(404, {"error": "사진 폴더가 없어요"})
            opened = False
            try:
                if os.name == "nt":
                    os.startfile(str(d))
                    opened = True
            except Exception:
                pass
            return self._send(200, {"opened": opened, "path": str(d)})
        if path == "/api/generate":
            ok = start_job()
            return self._send(200 if ok else 409, {"started": ok})
        if path == "/api/prefs":
            cfg = load_config()
            if isinstance(body.get("topics"), list):
                cfg["topics"] = [t for t in body["topics"] if t in TOPICS]
            if "include_issues" in body:
                cfg["include_issues"] = bool(body["include_issues"])
            if isinstance(body.get("my_keywords"), list):
                cfg["my_keywords"] = [str(k).strip()[:40] for k in body["my_keywords"] if str(k).strip()][:30]
            if body.get("scale") in SCALES:
                cfg["scale"] = body["scale"]
            if isinstance(body.get("watchlist"), list):
                cfg["watchlist"] = [str(k).strip()[:30] for k in body["watchlist"] if str(k).strip()][:20]
            if isinstance(body.get("site"), dict):
                st = body["site"]
                cfg["site"] = {"name": str(st.get("name", "")).strip()[:30], "url": str(st.get("url", "")).strip()[:200],
                               "offers": [o for o in st.get("offers", []) if o in OFFER_TRIGGERS]}
            if isinstance(body.get("site_tools"), list):
                tools = []
                for t in body["site_tools"][:50]:
                    if isinstance(t, dict) and str(t.get("name", "")).strip():
                        tools.append({"name": str(t["name"]).strip()[:40], "url": str(t.get("url", "")).strip()[:300],
                                      "keywords": [str(w).strip()[:30] for w in (t.get("keywords") or []) if str(w).strip()][:12],
                                      "desc": str(t.get("desc", "")).strip()[:200]})
                cfg["site_tools"] = tools
            if "site_boost" in body:
                cfg["site_boost"] = bool(body["site_boost"])
            if "blog_id" in body:
                cfg["blog_id"] = re.sub(r"[^\w\-./:]", "", str(body["blog_id"]))[:80]
                _myblog_cache["at"] = 0
            if "morning_drafts" in body:
                cfg["morning_drafts"] = bool(body["morning_drafts"])
            if "morning_time" in body and re.fullmatch(r"([01]\d|2[0-2]):[0-5]\d", str(body["morning_time"])):
                cfg["morning_time"] = str(body["morning_time"])
            if "auto_draft_per_day" in body:
                try:
                    cfg["auto_draft_per_day"] = max(0, min(5, int(body["auto_draft_per_day"])))
                except Exception:
                    pass
            if "auto_refresh_hours" in body:
                try:
                    cfg["auto_refresh_hours"] = max(0, min(24, float(body["auto_refresh_hours"])))
                except Exception:
                    pass
            if isinstance(body.get("dislike"), str) and body["dislike"].strip():
                d = body["dislike"].strip()[:60]
                cfg["dislikes"] = [x for x in cfg.get("dislikes", []) if x != d][-99:] + [d]
            if isinstance(body.get("undislike"), str):
                cfg["dislikes"] = [x for x in cfg.get("dislikes", []) if x != body["undislike"]]
            if "claude_code_path" in body:
                cfg["claude_code_path"] = str(body["claude_code_path"]).strip().strip('"')[:300]
            if "agy_path" in body:
                cfg["agy_path"] = str(body["agy_path"]).strip().strip('"')[:300]
            if "wp_site" in body:
                u = str(body["wp_site"]).strip().rstrip("/")[:200]
                cfg["wp_site"] = ("https://" + u) if u and not re.match(r"https?://", u) else u
            if "wp_user" in body:
                cfg["wp_user"] = str(body["wp_user"]).strip()[:100]
            if body.get("wp_status") in ("publish", "draft"):
                cfg["wp_status"] = body["wp_status"]
            if "wp_auto" in body:
                cfg["wp_auto"] = bool(body["wp_auto"])
            if "agy_model" in body:
                cfg["agy_model"] = re.sub(r"[^\w.\- ]", "", str(body["agy_model"]))[:60].strip()
            if "gemini_cli_path" in body:
                cfg["gemini_cli_path"] = str(body["gemini_cli_path"]).strip().strip('"')[:300]
            if body.get("ai_provider") in ("antigravity", "manual", "claude_code"):  # 유료 API 방식은 선택 불가
                cfg["ai_provider"] = body["ai_provider"]
            if "ai_web_check" in body:
                cfg["ai_web_check"] = bool(body["ai_web_check"])
            if "gemini_model" in body:
                cfg["gemini_model"] = re.sub(r"[^\w.\-]", "", str(body["gemini_model"]))[:60]
            save_config(cfg)
            return self._send(200, app_state())
        if path == "/api/preempt":
            try:
                return self._send(200, run_preempt())
            except Exception as e:
                traceback.print_exc()
                return self._send(500, {"error": f"선제 글감을 찾지 못했어요: {e}"})
        if path == "/api/autostart":
            ok, msg = set_autostart(bool(body.get("on")))
            return self._send(200 if ok else 400, {"ok": ok, "message": msg, "state": app_state()} if ok else {"error": msg})
        if path == "/api/myblog":
            posts = my_blog_posts(load_config(), refresh=True)
            return self._send(200, {"posts": posts, "error": _myblog_cache["error"]})
        if path == "/api/ai/check":
            return self._send(200, _writer.check_ai(load_config()))
        if path == "/api/draft/prompt":
            item = body.get("item") or {}
            return self._send(200, _writer.manual_prompt(WRITER, cfg_with_posts(), item, load_saved(), datetime.now(KST).date()))
        if path == "/api/draft/import_zip":  # 자료 묶음(zip): mode=inspect(살펴보기) · as_is(완성 원고 그대로) · write(AI가 자료로 글쓰기)
            try:
                pack = read_zip_pack(str(body.get("data") or ""))
            except ValueError as e:
                return self._send(400, {"error": str(e)})
            mode = body.get("mode") or "inspect"
            if mode == "inspect":
                return self._send(200, {k: v for k, v in pack.items() if k != "_zip"})
            style = body.get("style") if body.get("style") in ("info", "essay", "deal", "culture", "ent", "wp") else ""
            vid = "imp" + datetime.now(KST).strftime("%Y%m%d-%H%M%S")
            if mode == "as_is":
                doc = next((d for d in pack["docs"] if d["kind"] == "완성 원고"), None)
                if not doc:
                    return self._send(400, {"error": "zip 안에 완성 원고가 없어요. 'AI가 자료로 글쓰기'를 골라 주세요"})
                text, photos = place_pack_images(pack, vid, doc["text"])
                kw = (re.search(r"메인 키워드\s*[:：]\s*([^\n]+)", text) or re.search(r"^#\s+(.+)$", text, re.M))
                kw = (kw.group(1).strip() if kw else pack["name"])[:40]
                item = {"id": "imp-" + vid, "keyword": kw, "topic": "가져온 원고", "style": style or "info", "brief": {}, "metrics": {}, "src": {},
                        "visit": {"vid": vid, "name": kw, "photos": photos, "imported": True}}
                try:
                    rec = _writer.save_draft(WRITER, load_config(), item, load_saved(), _writer.local_fix(text), "manual", "원고 가져오기(zip)", None)
                    _writer.conform_img_format(WRITER, rec["id"])  # 밖에서 쓴 그림 지시문 → 그 글 포맷 틀로(들어오는 길 공통)
                except _writer.WriterError as e:
                    return self._send(400, {"error": str(e)})
                return self._send(200, {**rec, "imported_images": len(photos)})
            # write: 자료(글·표·이미지)를 AI에게 주고 작가 지침대로 초안을 쓰게 함
            cfg = load_config()
            if cfg.get("ai_provider") == "manual":
                return self._send(400, {"error": "붙여넣기 방식에서는 AI가 자료를 직접 읽을 수 없어요. 설정 → AI 글쓰기에서 Antigravity나 Claude를 골라 주세요"})
            if not ai_ready(cfg):
                return self._send(400, {"error": "글을 쓸 AI가 연결되지 않았어요. 설정 → AI 글쓰기를 확인해 주세요"})
            _, photos = place_pack_images(pack, vid, "")
            kw = str(body.get("keyword") or "").strip() or pack["topic_guess"] or pack["name"]
            item = {"id": "mat-" + vid, "keyword": kw[:40], "topic": "자료로 쓰기", "brief": {}, "metrics": {}, "src": {},
                    "style": style or _writer.pick_style({"keyword": kw, "topic": ""}),
                    "user_note": str(body.get("note") or "").strip(),
                    "materials": {"name": pack["name"], "docs": [{"name": d["name"], "kind": d["kind"], "text": d["text"][:12000]} for d in pack["docs"]],
                                  "tables": pack["tables"], "skipped": pack["skipped"]},
                    "visit": {"vid": vid, "name": kw, "photos": photos, "imported": True}}
            job = enqueue_draft(item)
            return self._send(200, {"queued": True, "job": abs(job), "keyword": item["keyword"], "status": draft_status()})
        if path == "/api/doc_text":  # Word(.docx) → 글자(새 글 창 '붙여 넣기' 파일 불러오기 · 호규상 12/2 "docx, PDF 파일도 포함시킬 것") — PDF는 화면에서 읽음
            try:
                return self._send(200, {"text": _import_text({"docx": body.get("docx")})[0]})
            except _writer.WriterError as e:
                return self._send(400, {"error": str(e)})
        if path == "/api/draft/import_preview":  # 원고 가져오기 '고르기·확인' 화면: AI 없이 계산(만들기와 같은 함수 · 허브 설계 2026-12-01)
            try:
                text, prompts = _import_text(body)
                if _writer.is_prompts_only(text + "\n" + prompts) and not re.search(r"[가-힣]{20}", re.sub(r"\[📸[^\]]*\]|'[^']*'", "", text)):
                    tid = str(body.get("target_id") or "")
                    cur = WRITER.get(tid) if tid else None
                    return self._send(200, {"prompts_only": True, "target": ({"id": tid, "title": cur.get("title") or cur.get("keyword")} if cur else None),
                                            "count": len(_writer.prompt_blocks("■ Gemini 이미지 프롬프트\n\n" + text)) or len(re.findall(r"(?m)^\[📸", text)), "ai": ai_ready(load_config())})
                info = _writer.import_preview(text, prompts, str(body.get("title", "")), str(body.get("tags", "")), str((body.get("item") or {}).get("keyword", "")),
                                              body.get("opts") or {}, body.get("item") or {}, is_docx=bool(body.get("docx")))
                info.pop("text", None)
                info["ai"] = ai_ready(load_config())
                return self._send(200, info)
            except _writer.WriterError as e:
                return self._send(400, {"error": str(e)})
            except Exception as e:
                traceback.print_exc()
                return self._send(400, {"error": f"원고를 읽지 못했어요({type(e).__name__})"})
        if path == "/api/draft/import":
            item = body.get("item") or {}
            try:
                where = str(body.get("where", "붙여넣기"))[:30]
                text, prompts = _import_text(body)
                opts = body.get("opts")  # 새 가져오기 창만 보냄(붙여넣기로 초안 만들기 창은 KP 꼴 그대로 넣음)
                ai = ai_ready(load_config())
                if body.get("prompts_only"):  # 지시문만: 열린 초안의 그림 지시문 칸을 바꿈(되돌리기 가능 · 허브 2026-12-01 여쭙기 ①)
                    tid = str(body.get("target_id") or "")
                    cur = WRITER.get(tid) if tid else None
                    if not cur:
                        return self._send(400, {"error": "열린 초안이 없어 지시문을 넣을 곳이 없어요"})
                    rec = _writer.replace_img_section(WRITER, tid, text)
                    done = _writer.conform_img_format(WRITER, tid)
                    rec = dict(WRITER.get(tid) or rec, reframed=done, prompts_replaced=True)
                    if (opts or {}).get("prompts") == "ai" and ai:
                        rec["img_job"] = abs(enqueue_draft({"imgframe": True, "target_id": tid, "keyword": cur.get("keyword") or tid}))
                    return self._send(200, rec)
                if opts is None:
                    text = _writer.txt_to_markdown(text, prompts, str(body.get("title", "")), str(body.get("tags", "")), item.get("keyword", ""))
                    info = {"facts": _writer.extract_facts(text)}
                    opts = {"body": "keep", "prompts": "conform", "spots": "auto"}
                else:
                    opts = {**_writer.IMPORT_DEFAULTS, **opts}
                    text, info = _writer.import_pipeline(text, prompts, str(body.get("title", "")), str(body.get("tags", "")), item.get("keyword", ""), opts, is_docx=bool(body.get("docx")))
                if item.get("style") not in ("info", "essay", "deal", "culture", "ent", "visit", "wp"):  # 고르지 않았으면 글 내용으로 판정(키워드만 보지 않음)
                    item["style"] = _writer.style_from_text(text, item.get("keyword", ""))
                # 붙여 넣은 원고도 AI가 쓴 초안과 똑같이 정리(태그 위치·제목 말투·소제목 모양 등)한 뒤 저장
                rec = _writer.save_draft(WRITER, load_config(), item, load_saved(), _writer.local_fix(text), "manual", where, None)
                WRITER.set_meta(rec["id"], src_facts=info.get("facts", [])[:300], import_opts=opts)
                # 그림 지시문: 원문 장면 살려 틀 맞추기(AI 없이) — 'AI가 새로 쓰기'를 골라도 AI 작업 전까지 틀은 맞춰 둠
                done = _writer.conform_img_format(WRITER, rec["id"])
                if done:
                    rec = dict(WRITER.get(rec["id"]) or rec, reframed=done)
                if opts.get("body") == "reformat":
                    if ai:  # 본문을 그 글 포맷 꼴로 AI가 다시 짬(사실·장소·숫자 그대로, 되돌리기 가능 · 호규상 12/1 "왜 기존의 여행/맛집 포맷으로 글을 쓰지 않았어?")
                        cur = WRITER.get(rec["id"]) or rec
                        nm = _writer.reformat_name(cur)
                        rj = enqueue_draft({"target_id": rec["id"], "keyword": cur.get("keyword") or rec["id"], "style": cur.get("style") or "info",
                                            "img_format": cur.get("img_format") or "", "lead_style": cur.get("lead_style") or "",
                                            "revise_instruction": _writer.reformat_instruction(nm), "reformat": nm})
                        rec = dict(rec, reformat_job=abs(rj), reformat=nm)
                    else:
                        rec = dict(rec, reformat_skipped=True)
                if ai and _writer.img_section_span((WRITER.get(rec["id"]) or {}).get("text", "")) and (opts.get("prompts") == "ai" or opts.get("body") == "reformat" or body.get("opts") is None):
                    # 들어온 글의 대표 문구·칩은 AI가 글 제목 전체를 읽고 새로 씀(호규상 12/1 "제목이 저게 뭐야") — 본문을 다시 짠 뒤에 돌도록 그 뒤에 넣음
                    job = enqueue_draft({"imgframe": True, "target_id": rec["id"], "keyword": rec.get("keyword") or rec["id"]})
                    rec = dict(rec, img_job=abs(job))
                return self._send(200, rec)
            except _writer.WriterError as e:
                return self._send(400, {"error": str(e)})
        if path == "/api/datadir":
            if body.get("reset"):
                ok, msg = reset_data_dir()
            else:
                target = str(body.get("path") or "")
                if body.get("gdrive"):
                    gd = gdrive_dir()
                    if not gd:
                        return self._send(400, {"error": "이 PC에서 구글 드라이브(내 드라이브) 폴더를 찾지 못했어요. 'Google Drive 데스크톱'을 설치·로그인하거나 폴더 경로를 직접 적어 주세요."})
                    target = str(gd / "KeywordPlanner_data")
                try:
                    ok, msg = set_data_dir(target)
                except Exception as e:
                    ok, msg = False, f"폴더를 바꾸지 못했어요: {e}"
            if ok and body.get("restart", True):
                threading.Timer(0.5, restart_self).start()
            return self._send(200 if ok else 400, {"ok": ok, "message": msg} if ok else {"error": msg})
        if path == "/api/update/apply":
            ok, msg = apply_update()
            return self._send(200 if ok else 400, {"ok": ok, "message": msg} if ok else {"error": msg})
        if path == "/api/draft/cancel":
            j = body.get("job")
            ok = cancel_draft(int(j) if isinstance(j, (int, float, str)) and str(j).isdigit() else None)
            return self._send(200, {"ok": ok, "status": draft_status()})
        if path == "/api/draft":
            item = body.get("item")
            if not isinstance(item, dict) or not item.get("keyword"):
                return self._send(400, {"error": "어떤 글감으로 쓸지 정보가 없어요"})
            cfg = load_config()
            if cfg.get("ai_provider") == "manual":
                return self._send(400, {"error": "붙여넣기 방식에서는 요청문을 복사해 붙여 넣어 주세요."})
            if not ai_ready(cfg):
                return self._send(400, {"error": "글을 쓸 AI가 연결되지 않았어요. 설정 → AI 글쓰기에서 Gemini CLI 설치·로그인을 확인해 주세요."})
            job = enqueue_draft(item)
            return self._send(200, {"queued": True, "job": abs(job), "already": job < 0, "status": draft_status()})
        m = re.fullmatch(r"/api/drafts/([\w\-]+)", path)
        if m:
            act = body.get("action")
            if act == "delete":
                WRITER.delete(m.group(1))
                return self._send(200, WRITER.index())
            if act == "lead_style":  # 대표 그림 스타일(표지 / 가로 일러스트 지도) — 바꾸면 그 초안 그림 지시문을 다시 씀
                ls = body.get("lead") or ""
                if ls not in ("",) + tuple(_writer.LEAD_STYLES):
                    return self._send(400, {"error": "알 수 없는 대표 그림 스타일이에요"})
                if not ai_ready(load_config()):
                    return self._send(400, {"error": "대표 그림 스타일을 바꾸려면 설정 → AI 글쓰기에서 자동 작성 AI가 연결돼 있어야 해요"})
                WRITER.set_meta(m.group(1), lead_style=ls or None, img_redo_try=0, img_redo_undone=False)
                cur = WRITER.get(m.group(1)) or {}
                job = enqueue_draft({"imgframe": True, "target_id": m.group(1), "keyword": cur.get("title") or cur.get("keyword") or m.group(1)})
                return self._send(200, {"queued": True, "job": abs(job), "status": draft_status()})
            if act == "img_format":  # 초안 화면에서 그림 포맷을 바꿈(호규상 11/30 "어떤 경우에 내가 이미지 프롬프트 옵션을 선택할 수 있는 거야?")
                fmt = body.get("fmt") or ""
                if fmt not in ("",) + tuple(_writer.IMG_FORMATS):
                    return self._send(400, {"error": "알 수 없는 그림 포맷이에요"})
                WRITER.set_meta(m.group(1), img_format=fmt or None, img_redo_try=0, img_redo_undone=False)
                cur = WRITER.get(m.group(1)) or {}
                if _writer.frame_issues(cur, cur.get("text", "")) and _writer.reframe_offline_and_save(WRITER, m.group(1)):  # 지금 틀과 다른 지시문만 AI 없이 옮겨 담음 · 같은 포맷을 다시 눌러도 '이 포맷으로 다시 맞추기'(호규상 12/1 고성 초안: 자동=여행·맛집인데 Gemini 지시문 그대로)
                    return self._send(200, dict(WRITER.get(m.group(1)) or {}, reframed=_writer.IMG_FORMATS.get(fmt or ("travel" if _writer.is_travel_fmt(cur.get("text", ""), None) else ""), "자동 판정")))
                if ai_ready(load_config()):
                    job = enqueue_draft({"imgframe": True, "target_id": m.group(1), "keyword": cur.get("title") or cur.get("keyword") or m.group(1)})
                    return self._send(200, {"queued": True, "job": abs(job), "status": draft_status()})
                _writer.reframe_offline_and_save(WRITER, m.group(1))  # AI 없는 PC: 그 포맷 문장으로 바로
                return self._send(200, WRITER.get(m.group(1)))
            if act == "photo_caps":  # 내 사진 글: 사진마다 흰 테두리 아래 설명 줄(사용자가 고친 것) 저장(호규상 12/9)
                cur = WRITER.get(m.group(1)) or {}
                v = dict(cur.get("visit") or {})
                caps = body.get("caps") if isinstance(body.get("caps"), list) else []
                if not v.get("photos"):
                    return self._send(404, {"error": "사진이 있는 초안이 아니에요"})
                v["photos"] = [dict(p, cap=str(caps[i])[:60]) if i < len(caps) and caps[i] is not None else p for i, p in enumerate(v["photos"])]
                WRITER.set_meta(m.group(1), visit=v)
                return self._send(200, {"ok": True})
            if act == "undo":
                if not WRITER.undo(m.group(1)):
                    return self._send(400, {"error": "되돌릴 이전 버전이 없어요"})
                return self._send(200, WRITER.get(m.group(1)))
            rec = WRITER.update(m.group(1), text=body.get("text") if act == "save" else None,
                                status=body.get("status") if act == "status" else None)
            if not rec:
                return self._send(404, {"error": "초안을 찾지 못했어요"})
            if act == "save":  # 편집에서 지시문 칸을 통째로 바꿔 넣어도 그 글 포맷 틀로(들어오는 길 공통)
                _writer.conform_img_format(WRITER, m.group(1))
            _writer.build_memory(WRITER, load_config(), load_saved())
            return self._send(200, WRITER.get(m.group(1)))
        if path == "/api/memory":
            st = body.get("style") if body.get("style") in ("essay", "deal") else "info"
            if body.get("reset_guide"):
                WRITER.save_guide(WRITER.default_guide(st), st)
            elif isinstance(body.get("guide"), str) and body["guide"].strip():
                WRITER.save_guide(body["guide"][:60000], st)
            return self._send(200, {"guide": WRITER.guide(st), "style": st})
        if path == "/api/evergreen/check":
            start_evergreen_check()
            return self._send(200, {"job": EG_JOB})
        if path == "/api/measure":
            kw = str(body.get("keyword", "")).strip()[:60]
            if not kw:
                return self._send(400, {"error": "키워드가 없어요"})
            try:
                return self._send(200, measure_one(kw))
            except Exception as e:
                traceback.print_exc()
                return self._send(500, {"error": f"측정하지 못했어요: {e}"})
        if path == "/api/analyze":
            kw = str(body.get("keyword", "")).strip()
            if not kw:
                return self._send(400, {"error": "키워드를 입력해 주세요"})
            try:
                ctx = None
                if body.get("section"):
                    ctx = {"section": str(body.get("section"))[:20], "title": str(body.get("title", "")),
                           "source": str(body.get("source", "")), "link": str(body.get("link", ""))}
                return self._send(200, analyze_keyword(kw, ctx))
            except Exception as e:
                traceback.print_exc()
                return self._send(500, {"error": f"분석하지 못했어요: {e}"})
        if path == "/api/plan":
            if "guide" in body:
                _writer.save_plan_guide(WRITER, str(body.get("guide") or "")[:30000])
                return self._send(200, {"ok": True, "guide": _writer.plan_guide(WRITER)})
            if body.get("prompt"):  # 붙여넣기 방식용 요청문
                cfg = cfg_with_posts()
                g = _writer.plan_guide(WRITER).replace("{블로그 이름}", cfg.get("blog_name") or cfg.get("blog_id") or "내 블로그")
                now = datetime.now(KST); ctx = plan_context(cfg)
                user = (f"# 실행 기준 시각\n{now.strftime('%Y-%m-%d')} ({_writer.WEEKDAYS[now.weekday()]}) {now.strftime('%H:%M')} KST\n\n"
                        + ("# 최근 블로그 발행 글\n" + "\n".join("- " + t for t in ctx["my_posts"]) + "\n\n" if ctx["my_posts"] else "")
                        + ("# 블로그 유입 검색어\n" + ", ".join(ctx["my_keywords"]) + "\n\n" if ctx["my_keywords"] else ""))
                return self._send(200, {"prompt": g + "\n\n---\n\n" + user})
            if not ai_ready(load_config()):
                return self._send(400, {"error": "AI 자동 작성이 연결되지 않았어요. 설정 → AI 글쓰기를 확인하거나 [요청문 복사]로 Gemini에 붙여 넣으세요."})
            start_daily_plan()
            return self._send(200, {"ok": True})
        if path == "/api/morning/run":
            if not ai_ready(load_config()):
                return self._send(400, {"error": "AI 자동 작성이 연결되지 않았어요"})
            threading.Thread(target=run_morning, args=(True,), daemon=True).start()
            return self._send(200, {"ok": True})
        if path == "/api/agy/install":
            start_agy_install()
            return self._send(200, {"ok": True})
        if path == "/api/agy/imagetest":
            start_agy_imgtest()
            return self._send(200, {"ok": True})
        if path == "/api/entnews":
            if not ENT_NEWS["running"]:
                threading.Thread(target=collect_ent_news, daemon=True).start()
            return self._send(200, {"running": True})
        m = re.fullmatch(r"/api/entphoto/([\w\-]{4,100})", path)
        if m:
            st = start_ent_photos(m.group(1))
            return self._send(200, {"running": bool(st.get("running")), "error": st.get("error", "")})
        m = re.fullmatch(r"/api/genimg/([\w\-]{4,100})", path)
        if m:
            try:
                if isinstance(body.get("redo_one"), int):  # 워터마크 자리를 자르지 못한 그림 한 장만 다시(자동 올리기)
                    for f in genimg_dir(m.group(1)).glob(f"{body['redo_one'] + 1:02d}.*"):
                        f.unlink()
                start_genimg(m.group(1), redo=bool(body.get("redo")))
                return self._send(200, genimg_state(m.group(1)))
            except Exception as e:
                return self._send(400, {"error": str(e)})
        if path == "/api/precheck":  # 올리기 전 확인(COMMON_RULES 21번): 워드프레스는 사이트에서, 네이버는 내 블로그 목록·초안에서
            cfg, did = load_config(), str(body.get("draft_id", ""))
            if not WRITER.get(did):
                return self._send(400, {"error": "초안을 찾지 못했어요"})
            try:
                return self._send(200, {"issues": wp_precheck(cfg, did, body) if body.get("wp") else naver_precheck(cfg, did)})
            except Exception as e:
                return self._send(200, {"issues": [], "error": f"올리기 전 확인을 하지 못했어요: {e}"})
        if path in ("/api/wp/test", "/api/wp/media", "/api/wp/post", "/api/wp/image"):
            cfg = load_config()
            try:
                if path == "/api/wp/test":
                    me = wp_call(cfg, "GET", "/wp/v2/users/me", query={"context": "edit"})
                    cats = wp_call(cfg, "GET", "/wp/v2/categories", query={"per_page": 100}) or []
                    return self._send(200, {"ok": True, "name": me.get("name", ""), "can_publish": "publish_posts" in (me.get("capabilities") or {}),
                                            "categories": [strip_tags(c.get("name", "")) for c in cats]})
                if path == "/api/wp/media":
                    return self._send(200, wp_upload_media(cfg, body.get("data", ""), str(body.get("name", "")), str(body.get("alt", ""))))
                if path == "/api/wp/image":
                    return self._send(200, wp_image_upload(cfg, str(body.get("draft_id", "")), body))
                did = str(body.get("draft_id", ""))
                if not WRITER.get(did):
                    return self._send(400, {"error": "초안을 찾지 못했어요"})
                return self._send(200, wp_publish(cfg, did, body))
            except WPError as e:
                return self._send(400, {"error": str(e)})
            except Exception as e:
                traceback.print_exc()
                return self._send(400, {"error": f"워드프레스에 올리지 못했어요: {e}"})
        if path == "/api/agy/login":
            try:
                return self._send(200, {"ok": True, "path": open_agy_login()})
            except Exception as e:
                return self._send(400, {"error": str(e)})
        if path == "/api/voice":
            if body.get("learn"):
                samples = [str(s) for s in (body.get("samples") or []) if str(s).strip()][:6]
                stats = []
                for u in (body.get("urls") or [])[:6]:  # 내 블로그 글을 직접 읽어 옴
                    try:
                        p = fetch_naver_post(u)
                        samples.append(f"제목: {p['title']}\n\n{p['text']}")
                        stats.append(p["stats"])
                    except Exception as e:
                        print("글 읽기 실패:", u, e)
                if stats:
                    fs = {}
                    for s_ in stats:
                        for k, v in s_["font_sizes"].items():
                            fs[k] = fs.get(k, 0) + v
                    body_fs = max((k for k in fs if k in ("15", "16", "17")), key=lambda k: fs[k], default="16")  # 본문 크기: 내가 실제로 가장 많이 쓴 크기
                    cfg_ = load_config()
                    cfg_["editor_fs"] = {"body": int(body_fs), "heading": 19, "small": 13}
                    save_config(cfg_)
                    samples.append("[편집 통계 · 원문 HTML에서 측정] 글자 크기 사용 횟수: " + ", ".join(f"{k}={v}" for k, v in sorted(fs.items(), key=lambda x: -x[1]))
                                   + f" · 글당 평균 이미지 {sum(s_['images'] for s_ in stats) / len(stats):.1f}장, 표 {sum(s_['tables'] for s_ in stats) / len(stats):.1f}개, 인용 박스 {sum(s_['quotes'] for s_ in stats) / len(stats):.1f}개, 본문 {sum(s_['chars'] for s_ in stats) // len(stats):,}자(공백 제외)")
                if not ai_ready(load_config()):
                    return self._send(400, {"error": "AI가 연결되지 않았어요. 설정 → AI 글쓰기를 먼저 연결해 주세요."})
                if sum(len(s) for s in samples) < 800:
                    return self._send(400, {"error": "내 글을 2편 이상(각 1,000자 이상) 붙여 넣어 주세요."})
                start_voice_learn(samples)
                return self._send(200, {"ok": True})
            if "profile" in body:
                WRITER.save_voice(str(body.get("profile") or "")[:30000])
                return self._send(200, {"ok": True, "profile": WRITER.voice()})
            return self._send(400, {"error": "요청을 이해하지 못했어요"})
        if path == "/api/naver/post":
            try:
                return self._send(200, fetch_naver_post(str(body.get("url", ""))))
            except Exception as e:
                return self._send(400, {"error": f"글을 읽지 못했어요: {e}"})
        if path == "/api/ideas":
            kw = str(body.get("keyword", "")).strip()[:40]
            if not kw:
                return self._send(400, {"error": "키워드가 없어요"})
            cfg = load_config()
            if not ai_ready(cfg):
                return self._send(400, {"error": "AI가 연결되지 않았어요. 설정 → AI 글쓰기에서 Antigravity(또는 Claude Max)를 연결해 주세요."})
            items = body.get("items") if isinstance(body.get("items"), list) else []
            start_ideas(kw, items)
            return self._send(200, {"ok": True})
        if path == "/api/saved":
            saved = load_saved()
            act = body.get("action")
            if act == "add" and isinstance(body.get("item"), dict):
                it = body["item"]
                if not any(s["item"]["keyword"] == it.get("keyword") for s in saved):
                    saved.insert(0, {"item": it, "status": "쓸 예정",
                                     "saved_at": datetime.now(KST).isoformat(timespec="seconds")})
            elif act == "status":
                for s in saved:
                    if s["item"]["keyword"] == body.get("keyword"):
                        s["status"] = body.get("status", "쓸 예정")
            elif act == "remove":
                saved = [s for s in saved if s["item"]["keyword"] != body.get("keyword")]
            write_saved(saved)
            return self._send(200, saved)
        if path == "/api/keys":
            cfg = load_config()
            for k in SECRET_KEYS:  # 비워 두면 기존 값 유지, 지우려면 clear 목록에
                v = str(body.get(k, "")).strip()
                if v and "•" not in v:
                    cfg[k] = v
                    if k == "wp_app_pw":  # 자동 올리기는 비밀번호를 넣은 뒤 새로 쓴 초안부터(전에 쓴 초안은 '올리기' 버튼으로)
                        cfg["wp_since"] = datetime.now(KST).isoformat(timespec="seconds")
            for k in body.get("clear", []):
                if k in SECRET_KEYS:
                    cfg[k] = ""
            save_config(cfg)
            _naver_mode["mode"] = None
            return self._send(200, app_state())
        if path == "/api/shutdown":
            # 새 버전이 실행되면서 예전 버전을 끌 때 사용 (이 PC 안에서만 접근 가능)
            if self.client_address[0] != "127.0.0.1":
                return self._send(403, {"error": "forbidden"})
            self._send(200, {"ok": True, "version": APP_VERSION})
            threading.Timer(0.3, lambda: os._exit(0)).start()
            return
        if path == "/api/keys/check":
            _naver_mode["mode"] = None
            return self._send(200, check_keys(load_config()))
        self._send(404, {"error": "not found"})


def find_old_data():
    """예전 버전처럼 프로그램 폴더 안 data 폴더에 키가 있으면 찾아냄 (이 폴더 → 다운로드·바탕화면·문서 순)."""
    found = []
    here = BASE / "data" / "config.json"
    if here.exists():
        found.append(here)
    home = Path.home()
    roots = [home / n for n in ("Downloads", "Desktop", "Documents", "다운로드", "바탕 화면", "문서")]
    roots += [home / "OneDrive" / n for n in ("Desktop", "Documents", "바탕 화면", "문서")]
    for root in roots:
        if not root.is_dir():
            continue
        for pattern in ("*/data/config.json", "*/*/data/config.json", "*/*/*/data/config.json"):
            try:
                for cfgp in root.glob(pattern):
                    if (cfgp.parent.parent / "app.py").exists():
                        found.append(cfgp)
            except OSError:
                pass
    return max(found, key=lambda x: x.stat().st_mtime).parent if found else None


def migrate_old_data():
    if (DATA / "config.json").exists():
        return None
    old = find_old_data()
    if not old:
        return None
    DATA.mkdir(parents=True, exist_ok=True)
    for item in old.iterdir():
        dst = DATA / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dst)
    return old


def port_free(port):
    try:
        t = ThreadingHTTPServer(("127.0.0.1", port), BaseHTTPRequestHandler)
        t.server_close()
        return True
    except OSError:
        return False


def stop_old_version(port):
    """포트를 차지한 예전 키워드 플래너를 끔. 우리 프로그램(/api/version 응답)일 때만 시도."""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/shutdown", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2).read()
    except Exception:
        pass
    for _ in range(10):
        if port_free(port):
            return True
        time.sleep(0.3)
    if sys.platform.startswith("win"):  # 종료 요청을 모르는 예전 버전: 그 포트를 듣는 프로세스를 직접 종료
        try:
            out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=10).stdout
            pids = set()
            for line in out.splitlines():  # 예: TCP  127.0.0.1:8765  0.0.0.0:0  LISTENING  12345 (상태 글자는 언어별로 다를 수 있어 주소로 판별)
                parts = line.split()
                if len(parts) >= 4 and parts[1] == f"127.0.0.1:{port}" and parts[2] in ("0.0.0.0:0", "[::]:0", "*:*"):
                    pids.add(parts[-1])
            for pid in pids:
                if pid.isdigit() and int(pid) != os.getpid():
                    subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, timeout=10)
        except Exception:
            pass
        for _ in range(10):
            if port_free(port):
                return True
            time.sleep(0.3)
    return False


def cfg_with_posts():
    cfg = load_config()
    try:
        cfg["_my_posts"] = my_blog_posts(cfg)
    except Exception:
        cfg["_my_posts"] = []
    return cfg


# ---------- 초안 작성 큐: 프로그램이 직접 씀 (누른 글감 + 자동으로 미리 쓰는 글감) ----------
DRAFT_Q = {"queue": [], "current": None, "events": [], "seq": 0}
_dq_lock = threading.Lock()
_dq_wake = threading.Event()


def read_zip_pack(data_url):
    """zip을 풀어 파일마다 성격을 가림: 완성 원고 / 자료 글 / 표(CSV) / 이미지 / 읽지 못하는 파일."""
    import base64, io as _io, zipfile, csv as _csv
    try:
        zf = zipfile.ZipFile(_io.BytesIO(base64.b64decode(data_url.split(",", 1)[-1])))
    except Exception:
        raise ValueError("zip 파일을 열지 못했어요")
    for zi in zf.infolist():  # UTF-8 표시가 없는 이름(윈도 탐색기·리눅스 zip)은 파이썬이 cp437로 읽음 → 원래 바이트로 되돌려 UTF-8, 안 되면 cp949(윈도 한글)
        if not zi.flag_bits & 0x800:
            raw = zi.filename.encode("cp437", "replace")
            for enc in ("utf-8", "cp949"):
                try:
                    zi.filename = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    pass
    zf.NameToInfo = {zi.filename: zi for zi in zf.infolist()}
    names = [n for n in zf.namelist() if not n.endswith("/") and "__MACOSX" not in n and not n.rsplit("/", 1)[-1].startswith(".")]
    docs, tables, images, skipped = [], [], [], []
    for n in names:
        base, low = n.rsplit("/", 1)[-1], n.lower()
        if low.endswith((".md", ".txt")):
            t = re.sub(r"<!--.*?-->\s*", "", zf.read(n).decode("utf-8", "replace").lstrip("\ufeff"), flags=re.S).strip()
            if "사용법" in base or base.lower().startswith("readme"):
                kind = "안내문"
            elif "[본문 시작]" in t or (len(re.findall(r"(?m)^##\s", t)) >= 3 and len(t) >= 1500):
                kind = "완성 원고"
            else:
                kind = "자료 글"
            docs.append({"name": base, "kind": kind, "chars": len(t), "text": t})
        elif low.endswith((".csv", ".tsv")):
            raw = zf.read(n).decode("utf-8-sig", "replace")
            rows = list(_csv.reader(_io.StringIO(raw), delimiter="\t" if low.endswith(".tsv") else ","))
            tables.append({"name": base, "rows": len(rows), "text": "\n".join(" | ".join(r) for r in rows[:80])})
        elif low.endswith((".png", ".jpg", ".jpeg")):
            images.append({"name": base, "path": n, "size": zf.getinfo(n).file_size})
        else:
            skipped.append(base)
    if not docs and not tables and not images:
        raise ValueError("zip 안에 쓸 수 있는 파일(글·표·이미지)이 없어요")
    docs.sort(key=lambda d: ({"완성 원고": 0, "자료 글": 1, "안내문": 2}[d["kind"]], d["name"]))
    images.sort(key=lambda i: i["name"])
    first = next((d["text"] for d in docs if d["kind"] != "안내문"), "")
    guess = (re.search(r"메인 키워드\s*[:：]\s*([^\n]+)", first) or re.search(r"^#\s+(.+)$", first, re.M))
    return {"name": (names[0].split("/")[0] if "/" in names[0] else "자료")[:40], "docs": docs, "tables": tables, "images": images, "skipped": skipped,
            "topic_guess": guess.group(1).strip()[:40] if guess else "", "has_manuscript": any(d["kind"] == "완성 원고" for d in docs), "_zip": zf}


def place_pack_images(pack, vid, text):
    """이미지를 이미지 폴더에 01·02… 번호로 넣고, 글 속 [대표 이미지: 파일]·[이미지: 파일] 자리를 [📷 사진 N]으로 바꿈."""
    zf, by = pack["_zip"], {i["name"]: i["path"] for i in pack["images"]}
    d = DATA / "visits" / vid
    photos, seen = [], {}
    def put(fname, note):
        if fname in seen:
            return seen[fname]
        d.mkdir(parents=True, exist_ok=True)
        ext = "png" if fname.lower().endswith(".png") else "jpg"
        n = len(photos) + 1
        (d / f"{n:02d}.{ext}").write_bytes(zf.read(by[fname]))
        photos.append({"file": f"{n:02d}.{ext}", "note": note})
        seen[fname] = n
        return n
    def sub(m):
        fname = m.group(2).strip()
        return f"[📷 사진 {put(fname, ('대표 이미지 · ' if m.group(1) else '') + fname)}]" if fname in by else m.group(0)
    text = re.sub(r"\[(대표\s*)?이미지\s*[:：]\s*([^\]\n]+)\]", sub, text)
    for fname in sorted(by):  # 글에 자리가 없는 이미지도 번호를 붙여 폴더에 넣음
        put(fname, fname)
    return text, photos


def index_topics():
    """불러온 INDEX MASTER 목록 + 이 프로그램에서 이미 초안을 쓴 글감 표시."""
    p = DATA / "index_topics.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        d = {"imported_at": "", "items": []}
    used = {i for r in WRITER.index() for i in ([r.get("index_id")] + (r.get("index_ids") or [])) if i}
    for it in d.get("items", []):
        it["drafted"] = it.get("id") in used
    return d


def _import_text(body):
    """가져오기 요청의 글: docx(base64)면 글자로 바꿈. (본문, 지시문)"""
    if body.get("docx"):
        import base64
        try:
            text = _writer.docx_to_text(base64.b64decode(str(body["docx"])))
        except Exception:
            raise _writer.WriterError("Word 파일(.docx)을 읽지 못했어요")
    else:
        text = str(body.get("text", ""))
    return text, str(body.get("prompts", ""))


def enqueue_draft(item, auto=False):
    with _dq_lock:
        k = norm(item.get("keyword", ""))
        same = [j for j in ([DRAFT_Q["current"]] if DRAFT_Q["current"] else []) + DRAFT_Q["queue"]
                if norm(j["item"]["keyword"]) == k and j["item"].get("target_id") == item.get("target_id")
                and bool(j["item"].get("imgframe")) == bool(item.get("imgframe"))  # 그림 칸만 다시 쓰기와 '처음부터 다시 쓰기'는 다른 일(합치면 사람이 시킨 일이 사라졌음)
                and not item.get("revise_instruction")]
        if same:  # 이미 쓰는 중(자동 포함)이면 그 작업을 그대로 기다림
            if not auto:
                same[0]["auto"] = False
            return -same[0]["job"]
        DRAFT_Q["seq"] += 1
        job = {"job": DRAFT_Q["seq"], "item": item, "auto": auto, "keyword": item.get("keyword", "")}
        bg = lambda q: q["auto"] and q["item"].get("imgframe")  # 화면에 안 보이는 뒤 작업(옛 그림 지시문 정리)
        if auto and item.get("imgframe"):
            DRAFT_Q["queue"].append(job)
        else:  # 글 쓰기(직접 누른 글감은 자동 초안보다 먼저, 아침 글 등 자동 초안은 뒤 작업보다 먼저 · 호규상 12/12 '곧 시작'에서 아침 글이 멈춤)
            n = next((i for i, q in enumerate(DRAFT_Q["queue"]) if (q["auto"] if not auto else bg(q))), len(DRAFT_Q["queue"]))
            DRAFT_Q["queue"].insert(n, job)
            cur = DRAFT_Q["current"]
            if cur and bg(cur):  # 뒤에서 도는 옛 그림 지시문 작업은 비켜섬: 끊고 맨 뒤로(글 쓰기가 먼저)
                cur["yield"] = True
                _writer.CANCEL.set()
    _dq_wake.set()
    return job["job"]


def fix_coined_saved():
    """시작할 때 한 번: 초안·저장함·아침 제안에 남은 '돈 일정' 같은 지어낸 묶음말을 바른 말로(허브 2026-11-30)."""
    n = 0
    try:
        n += WRITER.fix_coined_all()
        for p in (SAVED_PATH, MORNING_PATH):
            if p.exists():
                raw = p.read_text(encoding="utf-8")
                d = json.loads(raw)

                def walk(x):
                    if isinstance(x, dict):
                        return {k: (_writer.fix_coined(v, k == "keyword") if k in ("keyword", "title", "topic", "name") and isinstance(v, str) else walk(v)) for k, v in x.items()}
                    if isinstance(x, list):
                        return [walk(v) for v in x]
                    return x
                d2 = walk(d)
                if d2 != d:
                    p.write_text(json.dumps(d2, ensure_ascii=False, indent=1), encoding="utf-8")
                    n += 1
        if n:
            print(f"[{datetime.now(KST):%H:%M}] 지어낸 묶음말('돈 일정' 등)을 바른 말로 고침: {n}곳")
    except Exception:
        traceback.print_exc()


def enqueue_img_redo():
    """켤 때: 옛 그림 규칙으로 쓴 초안의 그림 지시문을 바로 새 그림 틀로(호규상 "프레임 업데이트에 지나지 않는 거 아니었어?").
    먼저 AI 없이 옛 색·서체·서명 문장만 지금 값으로 바꿈(1편 0.01초, 내용 그대로). 그걸로 안 되는 초안만 AI가 다시 씀."""
    time.sleep(3)
    try:
        ids = WRITER.img_redo_ids()
        left = [d for d in ids if not _writer.reframe_offline_and_save(WRITER, d)]
        if len(ids) - len(left):
            print(f"[{datetime.now(KST):%H:%M}] 옛 그림 지시문 {len(ids) - len(left)}편을 새 그림 틀로 바로 바꿈(AI 없이)")
        if left and ai_ready(load_config()) and i_lead(need_ai=True):
            for did in left:
                rec = next((r for r in WRITER.index() if r["id"] == did), {})
                enqueue_draft({"imgframe": True, "target_id": did, "keyword": rec.get("title") or rec.get("keyword") or did}, auto=True)
            print(f"[{datetime.now(KST):%H:%M}] 남은 {len(left)}편은 AI가 새 그림 틀로 다시 씀")
    except Exception:
        traceback.print_exc()


IMG_DUR = []  # 이 PC에서 그림 지시문 하나를 새 틀로 쓰는 데 걸린 초


def img_wait(did):
    """뒤 작업 대기열에서 이 초안 앞에 몇 편, 약 몇 분(이 PC 실측 중앙값, 없으면 1.5분)."""
    with _dq_lock:
        jobs = ([DRAFT_Q["current"]] if DRAFT_Q["current"] else []) + DRAFT_Q["queue"]
        pos = next((i for i, j in enumerate(jobs) if j["item"].get("imgframe") and j["item"].get("target_id") == did), None)
    if pos is None:
        return None
    if not IMG_DUR:  # 이 PC에서 잰 값이 없으면 시간을 어림하지 않음(근거 없는 '약 2분'을 보이지 않게)
        return {"ahead": pos}
    per = sorted(IMG_DUR)[len(IMG_DUR) // 2]
    return {"ahead": pos, "minutes": max(1, round((pos + 1) * per / 60))}


def prioritize_img(did):
    """호규상이 연 초안이 뒤 작업 대기 중이면 바로 다음 차례로(사람이 누른 작업 다음). 대기열에 없으면 넣음."""
    rec = next((r for r in WRITER.index() if r["id"] == did), {})
    with _dq_lock:
        q = DRAFT_Q["queue"]
        cur = DRAFT_Q["current"]
        if cur and cur["item"].get("imgframe") and cur["item"].get("target_id") == did:
            return
        j = next((x for x in q if x["item"].get("imgframe") and x["item"].get("target_id") == did), None)
        if j:
            q.remove(j)
        else:
            DRAFT_Q["seq"] += 1
            j = {"job": DRAFT_Q["seq"], "item": {"imgframe": True, "target_id": did, "keyword": rec.get("title") or rec.get("keyword") or did}, "auto": True,
                 "keyword": rec.get("title") or rec.get("keyword") or did}
        n = next((i for i, x in enumerate(q) if x["auto"]), len(q))
        q.insert(n, j)
    _dq_wake.set()


def img_redo_soon(rec):
    """켤 때 바로 다시 쓸 초안: 최근 7일에 만든 것이나 아직 발행하지 않은 것. 나머지는 열 때(허브 2026-11-30)."""
    if rec.get("status") != "발행 완료":
        return True
    try:
        return (datetime.now(KST) - datetime.fromisoformat(str(rec.get("created_at"))[:19]).replace(tzinfo=KST)).days < 7
    except Exception:
        return True


def other_ai_alive():
    """같은 데이터 폴더를 쓰는 다른 PC 중 AI가 연결돼 켜져 있는 PC가 있나(3분 안 심장박동)."""
    try:
        for f in (DATA / "running").glob("*.json"):
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("host") != HOST and d.get("ai") and time.time() - float(d.get("at", 0)) < 180:
                return True
    except Exception:
        pass
    return False


def cancel_draft(job=None):
    """job이 없으면 쓰는 중인 것 + 대기 중인 것 모두 취소."""
    with _dq_lock:
        cur = DRAFT_Q["current"]
        hit = False
        if job is None or (cur and cur["job"] == job):
            if cur:
                _writer.CANCEL.set()
                hit = True
        before = len(DRAFT_Q["queue"])
        gone = [q["item"].get("id") for q in DRAFT_Q["queue"] if job is None or q["job"] == job]
        DRAFT_Q["queue"] = [q for q in DRAFT_Q["queue"] if job is not None and q["job"] != job]
        removed = before - len(DRAFT_Q["queue"])
    for i in gone:
        morning_mark(i, "cancelled")
    return hit or removed > 0


def draft_status():
    with _dq_lock:
        cur = DRAFT_Q["current"]
        hid = lambda j: j["auto"] and j["item"].get("imgframe")  # 뒤에서 도는 옛 그림 지시문 작업만 숨김(사람이 누른 그림 작업은 보임)
        return {"current": {k: cur[k] for k in ("job", "keyword", "auto", "stage", "started")} if cur and not hid(cur) else None,
                "queue": [{"job": q["job"], "keyword": q["keyword"], "auto": q["auto"]} for q in DRAFT_Q["queue"] if not hid(q)],
                "bg": sum(1 for j in ([cur] if cur else []) + DRAFT_Q["queue"] if hid(j)),  # 숨긴 뒤 작업 수(화면이 상태 확인을 멈추지 않게)
                "bg_running": bool(cur and hid(cur)),  # 띠: '곧 시작' 대신 지금 하는 뒤 작업을 보여 줌
                "events": DRAFT_Q["events"][-15:]}


def draft_worker():
    """글 쓰는 일꾼: 어떤 오류가 나도 꺼지지 않고 다시 돎(호규상 12/12 아침 글이 '곧 시작'에서 멈춤 — 꺼진 일꾼은 다시 켜지지 않았음)."""
    while True:
        try:
            _draft_worker_loop()
        except BaseException:
            traceback.print_exc()
            with _dq_lock:
                cur = DRAFT_Q["current"]
                DRAFT_Q["current"] = None
                if cur and cur["auto"] and cur["item"].get("imgframe"):
                    cur.pop("yield", None)
                    DRAFT_Q["queue"].append(cur)  # 끊긴 뒤 작업은 맨 뒤로
                elif cur:
                    DRAFT_Q["events"] = (DRAFT_Q["events"] + [{"job": cur["job"], "keyword": cur["keyword"], "auto": cur["auto"], "ok": False,
                                                                "error": "초안을 쓰다 멈췄어요 · 다시 눌러 주세요", "at": datetime.now(KST).isoformat(timespec="seconds")}])[-30:]
            if cur:
                morning_mark(cur["item"].get("id"), "failed", "쓰다 멈춤")
            print(f"[{datetime.now(KST):%H:%M}] 글 쓰는 일꾼이 오류로 멈춰 다시 켬")
            time.sleep(3)


def _draft_worker_loop():
    while True:
        _dq_wake.wait(30)
        _dq_wake.clear()
        while True:
            with _dq_lock:
                if not DRAFT_Q["queue"]:
                    break
                job = DRAFT_Q["queue"].pop(0)
                job.update(stage="준비 중", started=time.time())
                _writer.CANCEL.clear()
                DRAFT_Q["current"] = job
            ev = {"job": job["job"], "keyword": job["keyword"], "auto": job["auto"], "item_id": job["item"].get("id"), "at": datetime.now(KST).isoformat(timespec="seconds")}
            try:
                cfg = cfg_with_posts()
                cfg["_auto"] = job["auto"]

                def say(msg, job=job):
                    job["stage"] = msg
                if job["item"].get("imgframe"):  # 옛 초안의 그림 지시문만 새 그림 틀로(본문 그대로 · 허브 2026-11-30)
                    rec = _writer.redo_image_prompts(WRITER, cfg, job["item"]["target_id"], progress=say)
                    IMG_DUR.append(time.time() - job.get("started", time.time()))  # '약 N분' 어림에 씀
                    ev.update(ok=True, id=rec["id"], title=rec.get("title", ""), quiet=bool(job["auto"]), imgframe=True)  # 직접 누른 것은 알림
                    print(f"[{datetime.now(KST):%H:%M}] 그림 지시문 새 틀로: {job['keyword']}")
                else:
                    if job["item"].get("target_id") and job["item"].get("revise_instruction"):
                        cur = WRITER.get(job["item"]["target_id"]) or {}
                        job["item"]["revise_source"] = cur.get("text", "")
                        job["item"].setdefault("style", cur.get("style") or "info")
                    if not job["item"].get("enrich") and not job["item"].get("tool") and not job["item"].get("rewrite_source") and not job["item"].get("revise_instruction"):
                        t = tool_fit(job["item"].get("keyword", ""), cfg)  # 어느 루트로 와도 내 사이트 도구는 자동 연결
                        if t:
                            job["item"]["tool"] = t
                    if job["item"].get("enrich"):  # '새 글' 창: 키워드만 받았으면 검색 데이터(연관 검색어·수치·도구 연결)를 먼저 모음
                        say("검색 데이터 모으는 중")
                        try:
                            main = analyze_keyword(job["item"]["keyword"])["items"][0]
                            keep = {k: job["item"][k] for k in ENRICH_KEEP if job["item"].get(k)}
                            if job["item"].get("index_topic"):  # 지수 글감: 분야는 「지수」 그대로
                                keep["topic"] = job["item"].get("topic") or "지수"
                            elif job["item"].get("cat_pick") and job["item"].get("topic"):  # 새 글 창에서 고른 카테고리(지수·교육·문화·원고가 적은 카테고리)
                                keep["topic"] = job["item"]["topic"]
                            job["item"] = {**main, **keep}
                        except Exception:
                            traceback.print_exc()
                    rec = _writer.make_draft(WRITER, cfg, job["item"], load_saved(), datetime.now(KST).date(), progress=say)
                    if rec and rec.get("id") and job["item"].get("auto_pre"):  # 미리 써 두기로 쓴 초안 표시(하루 편수는 이것으로 셈 — 전에는 다 쓴 자동 초안을 세지 못해 분석이 다시 돌면 더 썼음)
                        WRITER.set_meta(rec["id"], auto_pre=True)
                    if rec and rec.get("id"):
                        # 우리 AI가 지금 규칙으로 쓴 초안은 AI 없는 '옮겨 담기'로 덮지 않음 — 그림 규칙에 어긋난 곳이 남았으면 AI가 본문을 읽고 그림 지시문만 다시 씀
                        # (2026-12-01 「소상공인 AI 도우미」: 저장 직후 옮겨 담기가 AI 지시문 다섯 개를 소제목 이름뿐인 틀 문장으로 바꿔 내용이 빠졌음 — 옮겨 담기는 밖에서 들어온 글 전용)
                        cur = WRITER.get(rec["id"]) or {}
                        if _writer.frame_issues(cur, cur.get("text", "")) and not job["item"].get("imgframe"):
                            enqueue_draft({"imgframe": True, "target_id": rec["id"], "keyword": rec.get("title") or rec.get("keyword") or rec["id"]}, auto=job["auto"])
                    ev.update(ok=True, id=rec["id"], title=rec.get("title", ""), check=f"{rec['check']['passed']}/{rec['check']['total']}")
                    if job["item"].get("reformat"):
                        ev["reformat"] = job["item"]["reformat"]  # 화면: '○○ 포맷으로 다시 짰어요(되돌리기 가능)'
                        cur = WRITER.get(rec["id"]) or {}
                        if (cur.get("import_opts") or {}).get("spots", "auto") == "auto":  # 다시 짠 뒤 그림 자리를 한 번 더 소제목마다(새로 생긴 소제목 포함 · 허브 설계 ③-4)
                            t2 = _writer.fill_heading_spots(_writer.spread_img_spots(cur.get("text", ""), force=True))
                            if t2 != cur.get("text", ""):
                                WRITER.overwrite(rec["id"], t2)
                                _writer.conform_img_format(WRITER, rec["id"])
                        src = (WRITER.get(rec["id"]) or {}).get("src_facts") or []
                        miss, new = _writer.compare_facts(src, (WRITER.get(rec["id"]) or {}).get("text", ""))  # 사실 보존 대조(허브 설계 ④)
                        WRITER.set_meta(rec["id"], fact_check={"missing": miss[:40], "new": new[:40], "at": datetime.now(KST).isoformat(timespec="seconds")})
                        ev["facts"] = {"missing": len(miss), "new": len(new)}
                        if miss and not job["item"].get("fact_retry"):  # 빠진 사실이 있으면 한 번만 다시 짬
                            enqueue_draft({**{k: v for k, v in job["item"].items() if k not in ("revise_source",)}, "fact_retry": True,
                                           "revise_instruction": job["item"]["revise_instruction"] + " 앞서 다시 짠 글에서 원문의 다음 사실이 빠졌습니다. 모두 원문 그대로 넣어 주세요: " + ", ".join(miss[:40])})
                    print(f"[{datetime.now(KST):%H:%M}] 초안 완성{' (자동)' if job['auto'] else ''}: {job['keyword']} · 양식 {ev['check']}")
            except _writer.DraftCancelled if job.get("yield") else ():  # 사람이 누른 일 때문에 비켜선 뒤 작업: 시도 횟수 되돌리고 맨 뒤로
                tid = job["item"].get("target_id")
                try:
                    cur = WRITER.get(tid) or {}
                    WRITER.set_meta(tid, img_redo_try=max(0, _writer._img_try(cur) - 1))
                except Exception:
                    traceback.print_exc()
                with _dq_lock:
                    job.pop("yield", None)
                    DRAFT_Q["current"] = None
                    DRAFT_Q["queue"].append(job)
                print(f"[{datetime.now(KST):%H:%M}] 뒤 작업 잠시 멈춤(사람이 누른 작업 먼저): {job['keyword']}")
                continue
            except _writer.DraftCancelled:
                ev.update(ok=False, cancelled=True, error="취소했어요")
                print(f"[{datetime.now(KST):%H:%M}] 초안 취소: {job['keyword']}")
            except _writer.WriterError as e:
                ev.update(ok=False, error=str(e), quiet=bool(job["item"].get("imgframe") and job["auto"]))
                if job["item"].get("imgframe"):  # AI가 새 틀로 못 쓰면 틀 문장으로 옮겨 담음(옛 지시문이 남지 않게)
                    try:
                        cur = WRITER.get(job["item"]["target_id"]) or {}
                        if _writer._img_try(cur) >= _writer.IMG_REDO_MAX and _writer.reframe_offline_and_save(WRITER, job["item"]["target_id"]):
                            ev.update(ok=True, id=job["item"]["target_id"], error="")
                    except Exception:
                        traceback.print_exc()
            except Exception as e:
                traceback.print_exc()
                ev.update(ok=False, error=f"초안을 쓰지 못했어요: {e}")
            morning_mark(ev.get("item_id"), "done" if ev.get("ok") else "cancelled" if ev.get("cancelled") else "failed", ev.get("error", ""))
            with _dq_lock:
                DRAFT_Q["current"] = None
                DRAFT_Q["events"] = (DRAFT_Q["events"] + [ev])[-30:]


def ai_ready(cfg):
    p = cfg.get("ai_provider", "antigravity")
    if p == "antigravity":
        return bool(_writer.find_agy(cfg.get("agy_path", "")))
    if p == "gemini_cli":
        return bool(_writer.find_gemini_cli(cfg.get("gemini_cli_path", "")))
    if p == "claude_code":
        return bool(_writer.find_claude_code(cfg.get("claude_code_path", "")))
    return False  # 붙여넣기·유료 API는 자동으로 쓰지 않음  # 붙여넣기는 자동으로 쓸 수 없음


def auto_drafts(result):
    """분석이 끝나면 오늘의 추천 상위 글감으로 초안을 미리 써 둠(하루 N편, 이미 쓴 글감·관심 없음·내 블로그에 있는 주제는 건너뜀).
    주제는 섞어서(호규상 12/1 "단 주제는 섞어서"): 서로 다른 분야에서 하나씩, 같은 날 아침 글·이미 써 둔 글과 겹치는 분야·대상은 피함. 분야가 모자라면 다음 순위로."""
    cfg = load_config()
    try:
        per_day = int(float(cfg.get("auto_draft_per_day", 0) or 0))
    except Exception:
        per_day = 0
    if per_day <= 0 or not ai_ready(cfg) or not result or not i_lead(need_ai=True):
        return
    picks = pick_auto_drafts(result, per_day, WRITER.index(), _queued_auto(), _morning_state())
    for c in picks:
        if (enqueue_draft({**c, "auto_pre": True}, auto=True) or 0) > 0:
            print(f"  → 자동 초안 예약: {c['keyword']} ({c.get('topic', '')})")


def _queued_auto():
    """대기·작성 중인 '미리 써 두기' 작업의 글감(그림 지시문 작업·아침 글은 세지 않음)."""
    with _dq_lock:
        jobs = ([DRAFT_Q["current"]] if DRAFT_Q["current"] else []) + DRAFT_Q["queue"]
        return [dict(j["item"]) for j in jobs if j.get("auto") and j["item"].get("auto_pre")]


def pick_auto_drafts(result, per_day, idx, queued, morning):
    """미리 써 두기 고르기(시험할 수 있게 따로): 오늘 이미 쓴·쓰는 중인 미리 써 두기 편수만큼 빼고, 서로 다른 분야에서 하나씩.
    오늘 아침 글(대상·분야)과 오늘 써 둔 글의 분야는 먼저 피하고, 분야가 모자라면 남은 칸은 다음 순위로 채움."""
    today = datetime.now(KST).date().isoformat()
    mine_today = [r for r in idx if r.get("auto_pre") and (r.get("created_at") or "").startswith(today)]
    room = per_day - len(mine_today) - len(queued)
    if room <= 0:
        return []
    written = {norm(r.get("keyword", "")) for r in idx}
    items = {c["id"]: c for t in result.get("topics", []) for c in t.get("items", [])}
    by_kw = {norm(c.get("keyword", "")): c for c in items.values()}
    m = morning or {}
    m_kw = [norm(re.sub(r"^\(이슈\)\s*", "", k)) for k in [m.get("evergreen") or "", m.get("today") or ""] + [p.get("keyword", "") for p in m.get("picks") or []] if k] if m.get("date") == today else []
    used_topics = {r.get("topic") for r in mine_today} | {q.get("topic") for q in queued} | {by_kw[k].get("topic") for k in m_kw if k in by_kw}
    used_topics -= {None, ""}
    cands = [c for cid in result.get("top", []) for c in [items.get(cid)]
             if c and c.get("learned") not in ("dislike", "written") and norm(c["keyword"]) not in written and norm(c["keyword"]) not in m_kw and not broadcast_info(c["keyword"])]
    picks, topics = [], set(used_topics)
    for c in cands:  # 1차: 서로 다른 분야(아침 글·이미 써 둔 분야 피함)
        if len(picks) < room and c.get("topic") not in topics:
            picks.append(c); topics.add(c.get("topic"))
    for c in cands:  # 2차: 분야가 모자라면 다음 순위로
        if len(picks) < room and c not in picks:
            picks.append(c)
    return picks


# ---------- 매일 아침 글 5편: 네이버 3(상시 2·생활 정보, 정한 주제만 12/28) + 워드프레스 2(상시·이슈 심층) · 기본 06:40 · PC가 꺼져 있었으면 켜진 뒤 그날 한 번) ----------
MORNING_PATH = DATA / "morning.json"
MORNING = {"running": False, "last": {}}
# 고르는 법을 바꾼 판: 오늘 이미 돌았어도 이 판으로 한 번 더 씀(호규상 2026-12-10 "고쳐. 그리고 글 다시 작성해 6개." — v308이 고른 이미 쓴 주제를 다시 고름)
MORNING_REV = 2


def _morning_state():
    try:
        return json.loads(MORNING_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


# 고른 글감은 다 쓸 때까지 morning.json의 jobs에 남김(호규상 12/30 "왜 플래너 아무 글도 안 올라와 있니?").
# 전에는 고르는 순간 '오늘 끝'으로 적고 쓸 목록은 메모리에만 둬서, 쓰는 도중 PC·프로그램이 꺼지거나 AI가 실패하면 그날 글이 말없이 사라졌음.
MORNING_TRIES = 4        # 한 편을 다시 써 보는 횟수(처음 포함)
MORNING_WAIT = 20 * 60   # AI가 실패한 글은 20분 뒤 다시
_morning_lock = threading.RLock()


def morning_save(st):
    with _morning_lock:
        MORNING["last"] = st
        try:
            tmp = MORNING_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
            tmp.replace(MORNING_PATH)
        except Exception:
            traceback.print_exc()


def morning_mark(item_id, state, error=""):
    """아침 글 한 편의 결과: done(다 씀) · cancelled(호규상이 취소) · failed(까닭을 남기고 20분 뒤 다시)."""
    if not str(item_id or "").startswith("am-"):
        return
    with _morning_lock:
        st = _morning_state()
        j = (st.get("jobs") or {}).get(item_id)
        if j and j["state"] != "done":  # 다 쓴 글을 나중에 고치다 실패한 것은 상관없음
            j.update(state=state, error=str(error)[:200], at=time.time())
            morning_save(st)


def morning_resume(today_s):
    """오늘 고른 글 중 아직 못 쓴 것을 다시 줄 세움(껐다 켠 뒤, AI가 실패한 뒤). 돌려줌: 다시 넣은 키워드."""
    with _dq_lock:
        busy = {j["item"].get("id") for j in ([DRAFT_Q["current"]] if DRAFT_Q["current"] else []) + DRAFT_Q["queue"]}
    with _morning_lock:
        st, again = _morning_state(), []
        if st.get("date") != today_s:
            return again
        if st.get("host", HOST) != HOST:  # 다른 PC가 맡은 아침 글: 그 PC가 켜져 있으면 두고, 꺼졌으면 이 PC가 이어받음
            if st["host"] in other_hosts() or not i_lead(need_ai=True):
                return again
            st["host"] = HOST
        have = {r.get("item_id") for r in WRITER.index()}
        for i, j in (st.get("jobs") or {}).items():
            if i in busy or j["state"] in ("done", "cancelled"):
                continue
            if i in have:
                j.update(state="done", error="")
            elif j["tries"] < MORNING_TRIES and (j["state"] == "wait" or time.time() - j.get("at", 0) >= MORNING_WAIT):
                j.update(state="wait", tries=j["tries"] + 1)
                again.append(j["item"])
            else:
                continue
            morning_save(st)
    for item in again:
        enqueue_draft(dict(item), auto=True)
    return [x["keyword"] for x in again]


def pick_evergreen_topic(cfg):
    """상시 키워드 중 아직 안 쓴 것: 검증 결과 '상시'이면서 검색량 큰 순 → 없으면 목록 순."""
    written = {norm(r.get("keyword", "")) for r in WRITER.index()}
    mine = " ".join(norm(p.get("title", "")) for p in (cfg.get("_my_posts") or []))
    dis = {norm(x) for x in cfg.get("dislikes", [])}
    ok = lambda k: k and norm(k) not in written and norm(k) not in dis and norm(k) not in mine
    res = (load_eg_check() or {}).get("results", {}) or {}
    ranked = sorted(((k, r) for k, r in res.items() if (r.get("verdict") or "").startswith("상시")),
                    key=lambda kr: -(kr[1].get("volume") or 0))
    for k, r in ranked:
        if ok(k):
            return k, r
    for t, ks in EVERGREEN.items():
        for k in ks:
            if ok(k):
                return k, {}
    return None, {}


# 아침 6편(호규상 2026-12-09 "매일 아침 7:30분 지역 가볼만한 곳 및 여행 주제 관련 글 2개 상시 키워드 중 2개 + 경제/사회/혜택 분야 등 관련 2개
# 합이 6개 글 제미나이 통해 자동 생성해둘 것. (1세트는 네이버 블로그용 + 나머지 1세트는 워드프레스용)") — 분야마다 첫 편은 네이버, 둘째 편은 워드프레스(style wp)
MORNING_CATS = (("travel", "지역 가볼만한 곳·여행"), ("evergreen", "상시 키워드"), ("life", "생활 정보"), ("issue", "이슈 심층"))
MORNING_CHANNELS = (("naver", "네이버 블로그"), ("wp", "워드프레스"))
TRAVEL_TOPICS = ("국내여행", "세계여행")
TRAVEL_WORDS = ("가볼만한곳", "가볼만한 곳", "갈만한곳", "갈 만한 곳", "여행", "명소", "당일치기", "나들이", "드라이브 코스", "축제")
# 분석에 여행 글감이 없을 때 돌아가며 쓰는 지역(날짜로 시작점을 옮겨 매일 다른 곳부터)
TRAVEL_REGIONS = ["강릉", "속초", "양양", "춘천", "가평", "양평", "인천", "수원", "파주", "제주", "서귀포", "부산", "경주", "포항", "안동",
                  "대구", "전주", "군산", "여수", "순천", "목포", "담양", "통영", "거제", "남해", "대전", "공주", "부여", "단양", "충주", "태안", "보령"]


EG_TOPIC_OF = {norm(k): t for t, ks in EVERGREEN.items() for k in ks}
MORNING_BAN = ("법률", "소송", "이혼", "파산", "회생", "변호사")  # 법률 주제는 글로 쓰지 않음(naver-blog 글 원칙 '법률·의료 주제 제외')
MORNING_EG_SKIP = ("건강·의학",)  # 의료 주제는 글로 쓰지 않음(naver-blog 글 원칙 '법률·의료 주제 제외')
# 워드프레스는 하루 2편, 전기·문학·책·경제·여행 글만(호규상 2026-12-20 "앞으로 워드프레스에는 전기, 문학, 책, 경제, 여행 관련 얘기 이외의 블로그 글은 생성하지 말 것",
# "그리고 2개만 생성할 것. 워드프레스용으로는.", "왜냐면 이미 다른 주제로 많이 글을 올리고 있음", "네이버 블로그 글을 위주로 생성할 것. 네이버 4개, 워드프레스 2개", "내일부터.")
# 구성은 호규상 2026-12-28 "아침 글 구성 바꾸기"(상시 3 · 생활 정보 1 · 여행 1 · 이슈 심층 1 — "시류에 편승한 단기적 글은 최소한 줄이고, 상시적이고 항구적이며 좋은 글은 늘리자")
# → 네이버(상시 2 = 홈페이지 글 1 + 일반 글 1 · 생활 정보 1) + 워드프레스 2(상시 1 = 경제·문학 주제 · 이슈 심층 1 = 경제) = 5편. 네이버 편은 naver_topics() 주제 안에서만.
# 여행 칸은 naver_topics.json에 '여행'이 있을 때만 씀 — 호규상 12/28 "여행은 쓰지 말자"로 지금은 쉼(그 자리를 다른 글로 채우라는 지시는 없어 비워 둠)
MORNING_SLOTS = (("travel", ("naver",)), ("evergreen", ("naver", "naver", "wp")), ("life", ("naver",)), ("issue", ("wp",)))
EG_WP_CATS = ("경제", "금융 상식", "세금 원리", "창업·자영업", "문학")  # 허브 워드프레스용 상시 주제 가운데 호규상이 정한 분야(전기·문학·책·경제·여행)에 드는 것만
WP_TOPICS = TRAVEL_TOPICS + ("비즈니스·경제", news_topic("경제"), "문학·책") + EG_WP_CATS
# 생활 정보 칸: 실생활에 바로 쓰는 혜택·세금·제도(호규상 12/28 "실생활에 도움이 되는 것은 언제나 환영") — 광고 단가로 뽑은 '고단가 중점'과 시황 뉴스는 넣지 않음
LIFE_TOPICS = (CIVIC_TOPIC, news_topic("생활·제도"), "사회·정치", "비즈니스·경제", news_topic("사회"), news_topic("경제"))
LIFE_RX = re.compile(r"신청|지원금|보조금|환급|세금|세액|공제|바우처|급여|수당|연금|장학금|납부|연납|감면|발급|재발급|조회|등록|신고|교체|갱신|할인|요금|계산|검진|검사|보험료|정책자금|장려금")


# 분석 글감도 PC의 상시 사전(evergreen.json, 공개 저장소에 없음)도 없을 때 쓰는 연중 생활 정보(호규상 12/28 "실생활에 도움이 되는 것은 언제나 환영")
LIFE_BASE = """자동차세 연납 신청|전입신고 인터넷 신청|확정일자 받는 방법|주민등록등본 발급|가족관계증명서 발급|인감증명서 발급|본인서명사실확인서 발급|여권 재발급 신청|운전면허증 갱신|국제운전면허증 발급
자동차 정기검사 예약|자동차 명의이전 등록|과태료 조회 납부|교통범칙금 조회|하이패스 미납요금 조회|재산세 납부 기간|지방세 환급금 조회|국세 환급금 조회|종합소득세 신고 방법|부가가치세 신고 방법
현금영수증 등록 방법|월세 세액공제 조건|의료비 세액공제 기준|기부금 세액공제 계산|건강보험료 계산 방법|건강보험 피부양자 등록|건강보험료 환급금 조회|국민연금 예상 수령액 조회|국민연금 추후납부 신청|기초연금 수급 자격
실업급여 신청 방법|육아휴직 급여 신청|출산급여 신청|부모급여 신청|아동수당 신청|첫만남이용권 신청|근로장려금 신청 자격|자녀장려금 신청 자격|주거급여 신청 자격|긴급복지 생계지원 신청
국민내일배움카드 신청|K패스 신청 방법|문화누리카드 신청|에너지바우처 신청|전기요금 할인 신청|도시가스 요금 할인 신청|통신비 감면 신청|휴면예금 조회|카드포인트 현금 전환 신청|숨은 보험금 조회
미지급 퇴직금 신고|주휴수당 계산|연차수당 계산|퇴직금 계산 방법|최저시급 월급 계산|중개수수료 계산|대형폐기물 배출 신고|폐가전 무상수거 신청|층간소음 상담 신청|분실물 조회 방법
국가건강검진 대상 조회|민방위 교육 일정 조회|예비군 훈련 일정 조회|우체국 등기 조회|택배 분실 보상 신청|정부24 보조금24 조회|고향사랑기부제 세액공제|주택청약통장 납입 인정|무주택 확인서 등록|임대차 신고 방법
국가장학금 신청 방법|국가근로장학금 신청|학자금 대출 신청|학자금 대출 상환 방법|교육급여 신청 자격|방과후학교 자유수강권 신청|유아학비 신청 방법|양육수당 신청|아이돌봄서비스 지원금 신청|한부모가족 지원금 신청
청년월세 지원금 신청|버팀목 전세자금 대출 신청|디딤돌 대출 신청 조건|대출 금리인하요구권 신청|신용점수 조회 방법|예금 이자 계산|대출 이자 계산|주택담보대출 상환액 계산|취득세 계산 방법|양도소득세 신고 방법
증여세 신고 방법|상속세 신고 방법|주민세 납부 기간|교육비 세액공제 기준|보험료 세액공제 기준|신용카드 소득공제 계산|연금저축 세액공제 한도|국세 납부 카드 수수료|지방세 납부 확인서 발급|소득금액증명원 발급
검정고시 원서접수 방법|컴활 시험 접수 등록|토익 성적표 발급|한국사능력검정시험 접수 방법|국가자격증 재발급 신청|자격증 취득 확인서 발급|수능 성적증명서 발급|대학 졸업증명서 발급|고등학교 생활기록부 발급|평생교육바우처 신청""".replace("\n", "|").split("|")


def wp_topic_ok(c):
    """워드프레스에 써도 되는 글감: 여행·경제·문학·책 분야이거나 전기(전기차 제외) 낱말이 든 키워드."""
    kw = c.get("keyword", "")
    return c.get("topic") in WP_TOPICS or _is_travel(c) or ("전기" in kw and "전기차" not in kw)


def _is_travel(c):
    k = c.get("keyword", "")
    return c.get("topic") in TRAVEL_TOPICS or any(w in k for w in TRAVEL_WORDS)


# 이미 쓴 주제 대조(호규상 2026-12-10 "글을 쓰기 전에 내 블로그 좀 검색해줄 수 있니? 대부분 기존에 이미 쓴 것들이야 주제가." → "고쳐")
# 원인: 키워드 문장 전체가 제목에 그대로 있을 때만 걸렀음 → '종합부동산세 고지서'가 '종부세 분납' 글을, '2027 달라지는 것'이 '2027년 달라지는 제도' 글을 통과.
# 그래서 키워드에서 때·동작 낱말을 뺀 '주제 이름'(첫 낱말 + 나머지 절반 이상)이 블로그 전체 글·장부 제목에 있는지로 봄(날짜 상관없이). 여행은 여행 글 제목끼리만.
TOPIC_ALIASES = {"종부세": "종합부동산세", "주담대": "주택담보대출", "전세대출": "전세자금대출", "실비보험": "실손보험",
                 "근장": "근로장려금", "종소세": "종합소득세", "양도세": "양도소득세", "건보료": "건강보험료", "가볼만한곳": "", "갈만한곳": ""}
TOPIC_STOP = {"신청", "방법", "기간", "일정", "마감", "조회", "계산", "계산기", "조건", "대상", "자격", "총정리", "정리", "추천", "후기", "뜻", "고지서", "납부",
              "가볼만한곳", "갈만한곳", "가볼만한", "명소", "코스", "여행지", "당일치기", "나들이", "것", "법", "하는법", "꿀팁", "팁", "비교", "순위", "best",
              "봄", "여름", "가을", "겨울", "올해", "이번", "이번주", "주말", "최신", "완벽", "한눈에", "안내", "확인", "가이드"}
TRAVEL_TITLE = ("가볼만한", "가 볼 만한", "갈만한", "여행", "명소", "코스", "나들이", "당일치기", "축제", "핫플")


def _tnorm(t):
    t = re.sub(r"[\s\W_]+", "", (t or "").lower())
    t = re.sub(r"(\d{4})년", r"\1", t)
    for a, b in TOPIC_ALIASES.items():
        t = t.replace(a, b)
    return t


def topic_core(kw):
    """키워드의 주제 이름 낱말들: 때(달·해·계절)·동작 낱말을 뺌. 예) '종합부동산세 고지서' → ['종합부동산세'], '거제 겨울 가볼만한곳' → ['거제']"""
    out = []
    for w in re.split(r"\s+", (kw or "").strip()):
        n = _tnorm(w)
        if not n or n in TOPIC_STOP or re.fullmatch(r"\d{1,2}월|\d{4}|\d+", n):
            continue
        out.append(n)
    return out


# 낱말 가운데에 걸린 글자·날마다 올리는 글까지 같은 주제로 세면 안 쓴 주제가 빠짐(2026-12-28 상시 목록 1,852개를 대조해 확인: '조선 왕 순서' ↔ '유조선 피격', '한국 폭포' ↔ '기후변화대응지수 한국 평가').
SERIES_TITLE = re.compile(r"\[Energy Daily\]|WORLD INDEX", re.I)
_JOSA = r"(?:은|는|이|가|을|를|의|과|와|도|에|로|으로|에서|부터|까지)?"
TOPIC_WIDE = {"한국", "조선", "서울", "제주", "부산", "강원도", "일본", "중국", "미국", "국내", "세계", "숫자", "음식", "영화", "문학", "보험", "개인사업자", "대학", "세대", "학교"}  # 넓은 말: 이것만 같아서는 같은 주제가 아님


def _in_title(w, title, whole=False):
    """주제 낱말이 제목에 있는지. 세 글자부터는 붙여 쓴 제목도 잡고, 한두 글자는 낱말 첫머리(한 글자·whole은 낱말 그대로 + 조사)에서만."""
    words = [_tnorm(x) for x in re.split(r"[\s\W_]+", title or "") if x]
    if len(w) == 1 or (whole and len(w) == 2):
        return any(re.fullmatch(re.escape(w) + _JOSA, x) for x in words)
    return any(x.startswith(w) for x in words) if len(w) == 2 else w in _tnorm(title)


def already_written(kw, titles, travel=False):
    """같은 주제의 글 제목(없으면 None). 첫 주제 낱말은 꼭, 나머지는 절반 이상 들어 있어야 같은 주제로 봄."""
    core = topic_core(kw)
    if not core:
        return None
    first, rest = core[0], core[1:]
    need = (len(rest) + 1) // 2
    same_first = []
    for t in titles:
        if SERIES_TITLE.search(t or "") or (travel and not any(w in (t or "") for w in TRAVEL_TITLE)):
            continue
        if _in_title(first, t, whole=not rest and not travel):
            if sum(1 for w in rest if _in_title(w, t)) >= need:
                return t
            same_first.append(t)
    # 같은 주제 이름으로 이미 2편 넘게 썼으면(예: 연말정산 3편) 그 주제는 쉼. 짧거나 넓은 말은 이름으로 보지 않음
    return same_first[0] if len(same_first) >= 2 and (travel or (len(first) >= 3 and first not in TOPIC_WIDE)) else None


def pick_morning(result, idx, rows, today, egs, my_titles=(), dislikes=(), hub=(), issues=(), naver=None, sites=None, site_last=None, volumes=None):
    """아침 글 고르기(시험할 수 있게 따로). naver=네이버 새 글 주제 설정(없으면 naver_topics()). result=오늘 분석 기록(없으면 {}), idx=초안 목록, rows=겹침 장부(overlap_rows),
    egs=상시 키워드 후보 [(키워드, 검증)] 순서대로, issues=많이 보도된 이슈 순(rank_issues), sites=살릴 홈페이지(data/naver_sites.json), site_last={사이트: 마지막으로 쓴 날}, volumes={norm(키워드): 월간 검색수}(잰 것만). 돌려줌: [{cat, channel, keyword, item}] + 못 고른 칸 목록."""
    written = {norm(r.get("keyword", "")) for r in idx}
    titles = list(my_titles) + [r.get("title", "") for r in rows] + [r.get("title") or "" for r in idx]  # 블로그 전체 글 + 장부(다른 섹션·예정) + 초안
    dis = {norm(x) for x in dislikes}
    used, used_titles = set(), []

    def ok(kw, cat=""):
        k = norm(kw)
        return (k and k not in written and k not in used and k not in dis and not broadcast_info(kw) and not any(w in kw for w in MORNING_BAN)
                and not already_written(kw, titles + used_titles, travel=cat == "travel")
                and not any(h.get("recent") for h in ledger_hits(kw, rows, today)))

    conf = naver_topics() if naver is None else naver
    sites, site_last = _repo_json(NAVER_SITES_FILE) if sites is None else sites, site_last or {}
    turn = [s["name"] for s in sites.get("sites") or []]
    site_only = {x["name"] for x in conf.get("topics") or [] if x.get("site_only")}  # 홈페이지 글에만 쓰는 주제
    turn.sort(key=lambda n: site_last.get(n, ""))  # 가장 오래 쉰 홈페이지부터(같으면 설정 순서)
    items = {c["id"]: c for t in (result or {}).get("topics", []) for c in t.get("items", []) if c.get("id")}
    ranked = [items[i] for i in (result or {}).get("top", []) if i in items]
    ranked += sorted((c for c in items.values() if c not in ranked), key=lambda c: -(c.get("score") or 0))
    ranked = [c for c in ranked if c.get("learned") not in ("dislike", "written")]
    s, m = season_of(today.month), today.month
    start = today.toordinal() * 7
    r0 = today.toordinal() % len(TRAVEL_REGIONS)
    regions = TRAVEL_REGIONS[r0:] + TRAVEL_REGIONS[:r0]
    fallback = {
        "travel": [{"keyword": f"{r} {s} 가볼만한곳", "topic": "국내여행"} for r in regions],
        "evergreen": [{"keyword": k, "topic": EG_TOPIC_OF.get(norm(k), ""), "src": {"evergreen": r}} for k, r in egs
                      if EG_TOPIC_OF.get(norm(k)) not in MORNING_EG_SKIP],
        "life": [{"keyword": sd.format(m=m, s=s, y=today.year, y2=today.year + (1 if m >= 10 else 0)), "topic": c.get("topic", "")} for c in civic_active(today) if c.get("topic") in ("비즈니스·경제", "사회·정치") for sd in c.get("seeds", [])[:1]]  # 제도마다 한 개(네이버·워드프레스가 같은 제도를 쓰지 않게)
                + [{"keyword": k, "topic": t, "src": {"evergreen": {}}} for t in sorted(EVERGREEN, key=lambda t: t not in ("비즈니스·경제", "사회·정치")) if t not in MORNING_EG_SKIP + TRAVEL_TOPICS
                   for k in EVERGREEN[t] if LIFE_RX.search(k) or (EVERGREEN_META.get(norm(k)) or {}).get("type") == "생활해결"]
                + [{"keyword": k, "topic": "생활 정보"} for k in LIFE_BASE[start % len(LIFE_BASE):] + LIFE_BASE[:start % len(LIFE_BASE)]]  # 날마다 다른 곳부터
                + [{"keyword": sd.format(m=m, s=s, y=today.year), "topic": t} for t in ("사회·정치", "비즈니스·경제") for sd in TOPICS.get(t, []) if LIFE_RX.search(sd)],
    }
    from_result = {"travel": [c for c in ranked if _is_travel(c)],
                   "evergreen": [],  # 상시는 상시 사전·검증 결과에서만
                   "life": [c for c in ranked if (c.get("topic") in LIFE_TOPICS or naver_topic_of(c, conf) in ("교육", "시험")) and not _is_travel(c) and LIFE_RX.search(c.get("keyword", ""))],
                   "issue": list(issues)}
    fallback["issue"] = []  # 보도가 확인된 이슈가 없으면 채우지 않고 '고르지 못함'
    hub_pool = {ch: eg_hub_pool([t for t in hub if (t.get("ch") or "naver") == ch], today) for ch, _ in MORNING_CHANNELS}
    long_first = lambda c: (-lasting(c), -(volumes or {}).get(norm(c["keyword"]), 0))  # 항속성 → 잰 검색량 → (그대로) 목록 점수 순
    picks, missing = [], []
    cat_names, ch_names = dict(MORNING_CATS), dict(MORNING_CHANNELS)
    for cat, chs in MORNING_SLOTS:
        cat_name = cat_names[cat]
        for ch in chs:
            if cat == "travel" and ch == "naver" and not any(x["name"] == "여행" for x in conf.get("topics") or []):
                continue  # 여행 칸은 주제에 있을 때만
            ch_name = ch_names[ch]
            pool = (hub_pool[ch] if cat == "evergreen" else []) + from_result[cat] + fallback[cat]

            def ok_c(c, cat=cat, ch=ch):
                if ch == "wp" and not wp_topic_ok(c):
                    return False
                if ch == "naver" and not naver_topic_of(c, conf):  # 네이버는 정한 주제만(호규상 12/28)
                    return False
                if cat == "issue":  # 이슈는 관점이 다른 글이라 예전 정보 글과는 겹쳐도 되고, 오늘 다른 편·7일 안 같은 대상만 피함(같은 이슈 되풀이는 rank_issues가 거름)
                    kw = c.get("keyword", "")
                    return norm(kw) not in used and norm(kw) not in dis and not already_written(kw, used_titles) and not any(h.get("recent") for h in ledger_hits(kw, rows, today))
                return ok(c.get("keyword", ""), cat)
            kinds = lambda c: {c.get("topic"), naver_topic_of(c, conf)} - {None, ""}
            prev = {k for p in picks if p["cat"] == "evergreen" for k in kinds(p["item"])} if cat == "evergreen" else set()
            c = link = None
            if cat == "evergreen" and ch == "naver":
                if not any(p["cat"] == cat for p in picks):  # 상시 첫 편 = 홈페이지 글: 가장 오래 쉰 곳에서, 항속성 → 잰 검색량 → 목록 점수 순
                    own = sorted(((naver_site_link(c, sites), c) for c in hub_pool[ch] if naver_site_link(c, sites)), key=lambda lc: long_first(lc[1]))
                    link, c = next(((l, c) for n in turn for l, c in own if l["site"] == n and ok_c(c)), (None, None))
                    if not c:
                        missing.append("홈페이지 글·네이버 블로그")  # 일반 글로 채워 두되 알림에 남김
                pool = [c for c in pool if not naver_site_link(c, sites)]  # 둘째 편은 일반 글(홈페이지 글감은 남겨 둠)
            if ch == "naver":
                pool = [c for c in pool if naver_topic_of(c, conf) not in site_only]
            if ch == "naver" and cat in ("evergreen", "life"):
                pool = sorted((c for c in pool if c.get("eg_hub")), key=long_first) + sorted((c for c in pool if not c.get("eg_hub")), key=lambda c: -lasting(c))  # 오래 찾는 주제 먼저(호규상 12/29 "그리고 항속성.")
            c = c or next((c for c in pool if ok_c(c) and not kinds(c) & prev), None) \
                or next((c for c in pool if ok_c(c)), None)  # 상시 글은 서로 다른 분야 먼저
            if not c:
                missing.append(f"{cat_name}·{ch_name}")
                continue
            used.add(norm(c["keyword"]))
            used_titles.append(c["keyword"] + (" 여행" if cat == "travel" else ""))  # 같은 날 두 편이 같은 주제가 되지 않게
            picks.append({"cat": cat, "cat_name": cat_name, "channel": ch, "channel_name": ch_name, "keyword": c["keyword"], "item": c, **({"site_link": link} if link else {})})
    return picks, missing


# 상시 2편은 허브 지속형 지식 주제 목록에서(호규상 2026-12-15 "지속 가능한 … 지식과 정보 들에 대한 블로그 글 리스트업을 수천가지 해서 우선순위를 두되",
# 2026-12-21 "확인 후 리스트업해서 매일 2개씩 그런 주제를 섞도록 할 것", "컨셉을 그렇게 가기로 한거잖아") — 사본 data/evergreen_naver.json(dev/make_evergreen.py), 저장소 최신을 먼저 읽음
EG_HUB_FILES = {"naver": "data/evergreen_naver.json", "wp": "data/evergreen_wp.json"}


def _repo_json(name):
    """저장소 최신(못 받거나 깨졌으면 프로그램에 든 사본)."""
    for get in (lambda: _writer._fetch_repo_bytes(name), lambda: (Path(__file__).parent / name).read_bytes()):
        try:
            d = json.loads(get().decode("utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            continue
    return {}


def load_eg_hub():
    return [{**t, "ch": ch} for ch, name in EG_HUB_FILES.items() for t in _repo_json(name).get("topics", [])]


# ---------- 이슈 심층 1편(호규상 2026-12-28 "시류의 주요한 이슈에 대해서 다른 관점에서 글을 써보거나 심도깊게 글을 쓰는 것은 찬성") ----------
# 기사 제목에서 낱말을 뽑으면 지자체·회사·사람 이름이 글감이 됨(12/28 실제 뉴스로 확인) → 깊이 다룰 만한 이슈 목록(data/issue_themes.json)을 두고, 최근 이틀 실제로 많은 언론사가 다룬 것부터 고름.
ISSUE_FILE = "data/issue_themes.json"
ISSUE_REST_DAYS = 60   # 같은 이슈는 60일 쉼
ISSUE_MIN_OUTLETS = 5  # 언론사 다섯 곳 넘게 다룬 것만 '주요 이슈'


def _issue_news(theme):
    q = urllib.parse.urlencode({"q": f"({theme['q']}) when:2d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    root = ET.fromstring(_open(urllib.request.Request("https://news.google.com/rss/search?" + q, headers={"User-Agent": UA}), timeout=10, retries=2))
    out, rx = [], re.compile(theme["rx"])
    for it in root.iter("item"):
        title, _, src = strip_tags(it.findtext("title") or "").rpartition(" - ")
        if title and rx.search(title) and not is_blocked(title) and not _writer.ENT_NEWS_SKIP.search(title):
            out.append({"title": title.strip(), "source": src.strip(), "link": (it.findtext("link") or "").strip()})
    return out


def rank_issues(themes, done, today, fetch=None):
    """이슈 목록 → 최근 이틀 다룬 언론사 수가 많은 순. done={키워드: 마지막으로 쓴 날}. 60일 안에 쓴 것·언론사 5곳 미만은 뺌."""
    def rested(kw):
        try:
            return (today - date.fromisoformat(done[kw])).days >= ISSUE_REST_DAYS
        except (KeyError, ValueError, TypeError):
            return True

    def one(t):
        try:
            return t, (fetch or _issue_news)(t)
        except Exception:
            return t, []
    live = [t for t in themes if t.get("kw") and rested(t["kw"])]
    with ThreadPoolExecutor(max_workers=6) as ex:
        got = list(ex.map(one, live))
    out = []
    for t, news in got:
        outlets = {n["source"] for n in news}
        if len(outlets) >= ISSUE_MIN_OUTLETS:
            seen, uniq = set(), []
            for n in news:  # 같은 언론사 기사는 하나씩만 근거로
                if n["source"] not in seen:
                    seen.add(n["source"]); uniq.append(n)
            out.append({"keyword": t["kw"], "topic": "비즈니스·경제", "issue": {**t, "outlets": len(outlets)},
                        "src": {"news": uniq[0]["title"], "news_source": uniq[0]["source"], "news_list": uniq[:5]}})
    return sorted(out, key=lambda c: -c["issue"]["outlets"])


def issue_done(idx, today_s):
    """이슈별 마지막으로 쓴 날: 아침 기록(morning.json) + 초안 목록. 오늘 것은 다시 쓰는 대상이라 뺌."""
    done = dict(_morning_state().get("issues") or {})
    for r in idx:
        if str(r.get("item_id") or "").startswith("am-issue-"):
            k, d = r.get("keyword", ""), (r.get("created_at") or "")[:10]
            done[k] = max(d, done.get(k, ""))
    return {k: d for k, d in done.items() if d and d != today_s}


def site_done(idx, today_s):
    """홈페이지별 마지막으로 상시 글을 쓴 날(+그날 몇째 편 — 세 곳만 남아도 고르게 돌아가도록 '날짜.순서'): 아침 기록(morning.json) + 초안 목록. 오늘 것은 다시 쓰는 대상이라 뺌."""
    done = dict(_morning_state().get("sites") or {})
    for r in idx:
        n, d = (r.get("site_link") or {}).get("site"), (r.get("created_at") or "")[:10]
        if n and str(r.get("item_id") or "").startswith("am-evergreen-"):
            done[n] = max(d, done.get(n, ""))
    return {n: d for n, d in done.items() if d and d[:10] != today_s}


def site_note(link, sites):
    """작가에게: 링크는 프로그램이 글 끝에 넣으므로 본문은 글감 설명만(홈페이지 문단을 베끼지 않음)."""
    extra = next((s.get("note") or "" for s in sites.get("sites") or [] if s["name"] == link["site"]), "")
    return (f"\n- {extra}" if extra else "") + ("\n- 링크를 누르지 않아도 이 글만으로 독자의 궁금증이 풀리게 씁니다."
            f"\n- 글 끝에 {link['site']}({link['host']}) 관련 쪽 링크 1개를 프로그램이 넣습니다. 본문·참고 자료에는 {link['site']} 주소·소개·홍보 문장을 쓰지 말고, 그곳에 실린 문단을 옮겨 쓰지도 않습니다. 사실은 공식 자료로 확인해 새로 씁니다.")


LAST_NOTE = ("\n- 날짜가 지나도 계속 찾는 글로 씁니다(호규상 12/29 '항속성'). 제도의 뜻·계산 원리·구조를 본문의 뼈대로 두고, 해마다 바뀌는 금액·일정은 기준일을 적은 표나 칸 하나에만 모아 그 칸만 고치면 되게 합니다."
             " 제목에 '오늘·이번 주·마감 임박'을 넣지 않습니다.")
LIFE_DAILY_RX = re.compile(r"오늘|내일|이번 ?주|임박|속보|발표일|등급컷|가채점|\d+월|20\d\d")   # 하루·한철 소식
LIFE_YEARLY_RX = re.compile(r"기간|일정|마감|접수일")                                          # 해마다 날짜가 바뀌는 것
LIFE_RULE_RX = re.compile(r"계산|차이|기준|조건|자격(?!증)|구조|종류|뜻|공제")                     # 제도·계산·구조


def lasting(c):
    """항속성 1~5(추정): 상시 목록은 적힌 값, 생활 정보는 검색어 꼴로. 5 제도·계산·구조 / 4 신청·발급 방법 / 3 해마다 날짜가 바뀜 / 2 하루·한철 소식."""
    v = (c.get("eg_hub") or {}).get("lasting")
    kw = c.get("keyword", "")
    return v or (2 if LIFE_DAILY_RX.search(kw) else 3 if LIFE_YEARLY_RX.search(kw) else 5 if LIFE_RULE_RX.search(kw) else 4)


def site_volumes(cfg, hub, results, state):
    """네이버 상시 목록 글감의 월간 검색수: 상시 검증 결과에 있으면 그 값, 없으면 검색광고로 재고 30일 동안 다시 씀(키가 없거나 못 재면 빈칸 → 목록 점수 순). 돌려줌: (고르는 데 쓸 값, 저장할 값, 잰 날)."""
    kws = [t["kw"] for t in hub if t.get("focus")]
    known = {norm(k): r["volume"] for k, r in results.items() if r.get("volume") is not None}
    vols, at = state.get("volumes") or {}, state.get("volumes_at") or ""
    today = datetime.now(KST).date()
    try:
        fresh = (today - date.fromisoformat(at)).days < 30 and all(norm(k) in vols for k in kws)
    except ValueError:
        fresh = False
    if not fresh and has_searchad(cfg):
        try:
            got = searchad_volumes(cfg, kws)
            vols, at = {norm(k): (got.get(norm(k)) or {}).get("total", 0) for k in kws}, today.isoformat()
        except Exception:
            traceback.print_exc()
    return {**vols, **known}, vols, at


def issue_note(c, guide):
    return "\n" + guide + f"\n- 이번 이슈: {c['keyword']} (최근 이틀 언론사 {c['issue']['outlets']}곳이 다룸)\n- 관점의 실마리(하나를 골라 깊이 파고들고, 자료가 뒷받침하지 않으면 다른 관점으로 바꿈): {c['issue']['view']}"


def eg_hub_pool(topics, today):
    """점수 순 그대로, 절기·기념일 주제(season MM-DD)는 그날 3일 뒤 ~ 30일 앞일 때만."""
    def season_ok(sv):
        if not sv:
            return True
        try:
            m, d = map(int, sv.split("-"))
            return any(-3 <= (date(y, m, d) - today).days <= 30 for y in (today.year, today.year + 1))
        except Exception:
            return False
    return [{"keyword": t["kw"], "topic": t.get("cat", ""), "eg_hub": t} for t in topics
            if t.get("kw") and season_ok(t.get("season") or "") and not any(w in (t.get("title") or "") for w in MORNING_BAN)]


def eg_hub_note(t):
    return (f" 이 글은 허브 지속형 지식 주제 {t.get('id', '')}입니다 — 제목 방향: {t.get('title', '')}"
            + (f" / 본론에서 다룰 내용: {' → '.join(t.get('outline') or [])}(소제목 모양은 '이번 글 짜임'을 따름 · 이 내용 앞 서론에서 먼저 독자가 왜 이 지식을 알아야 하는지 — 마주치는 장면과 모르면 생기는 일·알면 달라지는 것 — 를 씁니다 · 호규상 12/22)" if t.get("outline") else "")
            + (f" / 확인할 출처: {', '.join(t.get('src') or [])}" if t.get("src") else "")
            + (f" / 보조 검색어: {', '.join(t.get('kws') or [])}" if t.get("kws") else "")
            + ". 시간이 지나도 읽히는 기초 지식 글로, 연도·뉴스에 묶인 말 없이 쓰세요.")


MORNING_NOTES = {
    "travel": "지역 가볼만한 곳·여행 글입니다. 장소마다 위치·운영 시간·요금·주차·가는 길을 공식 누리집·지자체 관광 안내로 확인하고 확인일을 적으세요. 가 보지 않은 곳이라 1인칭 방문기로 쓰지 않습니다.",
    "evergreen": "1년 내내 검색되는 상시 주제입니다. 연도·기준이 바뀌어도 오래 읽히도록 최신 공식 기준으로 확인해 쓰세요.",
    "life": "실생활에 바로 쓰는 생활 정보 글입니다. 금액·대상·기간·신청처는 정부·기관 공식 발표로 확인하고 출처와 기준일을 적으세요. 확인 못 한 수치는 쓰지 마세요.",
    "issue": "",  # data/issue_themes.json의 guide + issue_note
}


def run_morning(force=False):
    if MORNING["running"]:
        return {"ok": False, "error": "이미 진행 중이에요"}
    MORNING["running"] = True
    now = datetime.now(KST)
    out = {"date": now.date().isoformat(), "at": now.strftime("%H:%M"), "rev": MORNING_REV, "picks": [], "errors": [],
           **{k: v for k, v in _morning_state().items() if k in ("issues", "sites", "volumes", "volumes_at")}}  # 도중에 멈춰도 쉬는 날짜 기록은 남김
    try:
        cfg = cfg_with_posts()
        if not ai_ready(cfg):
            out["errors"].append("AI 자동 작성이 연결되지 않아 건너뜀")
            return out
        result = {}
        try:
            files = sorted(HISTORY.glob("*.json"), reverse=True) if HISTORY.exists() else []
            d = json.loads(files[0].read_text(encoding="utf-8")) if files else {}
            if {d.get("date"), (d.get("generated_at") or "")[:10]} & {out["date"], (now.date() - timedelta(1)).isoformat()}:  # 분석은 7시부터라 06:40에는 어제 저녁 것
                result = d
        except Exception:
            result = {}
        res = (load_eg_check() or {}).get("results", {}) or {}
        egs = sorted(((k, r) for k, r in res.items() if (r.get("verdict") or "").startswith("상시")), key=lambda kr: -(kr[1].get("volume") or 0))
        egs += [(k, {}) for ks in EVERGREEN.values() for k in ks]
        today_s = out["date"]
        idx = [r for r in WRITER.index()  # 오늘 아침에 먼저 쓴 6편은 다시 쓰는 대상이라 '이미 쓴 글'로 세지 않음
               if not (str(r.get("item_id") or "").startswith("am-") and (r.get("created_at") or "").startswith(today_s))]
        naver_topics(refresh=True)
        iss, done = _repo_json(ISSUE_FILE), issue_done(idx, today_s)
        sites, last, hub = _repo_json(NAVER_SITES_FILE), site_done(idx, today_s), load_eg_hub()
        vols, out["volumes"], out["volumes_at"] = site_volumes(cfg, hub, res, _morning_state())
        picks, missing = pick_morning(result, idx, overlap_rows(cfg), now.date(), egs,
                                      [p.get("title", "") for p in (cfg.get("_my_posts") or [])], cfg.get("dislikes", []), hub, rank_issues(iss.get("themes", []), done, now.date()), sites=sites, site_last=last, volumes=vols)
        stamp = int(time.time())
        jobs, out["host"] = out.setdefault("jobs", {}), HOST
        for n, p in enumerate(picks):
            c = p["item"]
            item = {**{k: c[k] for k in ("topic", "brief", "metrics", "src", "kind", "score", "intent", "event") if k in c},
                    "id": f"am-{p['cat']}-{p['channel']}-{stamp}-{n}", "keyword": p["keyword"],
                    "user_note": f"[아침 자동 · {p['cat_name']} · {p['channel_name']}용] " + MORNING_NOTES[p["cat"]] + (eg_hub_note(c["eg_hub"]) if c.get("eg_hub") else "") + (issue_note(c, iss.get("guide", "")) if c.get("issue") else "") + (LAST_NOTE if p["channel"] == "naver" and p["cat"] in ("evergreen", "life") else "") + (site_note(p["site_link"], sites) if p.get("site_link") else "")}
            if p.get("site_link"):
                item["site_link"] = p["site_link"]
            if c.get("eg_hub"):
                item["eg_type"], item["eg_title"] = c["eg_hub"].get("type", ""), c["eg_hub"].get("title", "")  # 글 짜임을 고르는 데 씀(writer.pick_layout)
            item.setdefault("brief", {}); item.setdefault("metrics", {}); item.setdefault("src", {})
            if p["channel"] == "wp":
                item["style"] = "wp"
            jobs[item["id"]] = {"item": item, "state": "wait", "tries": 1, "error": "", "at": time.time()}
            out["picks"].append({"id": item["id"], **{k: p[k] for k in ("cat", "cat_name", "channel", "channel_name", "keyword")}})
        out["sites"] = {**last, **{p["site_link"]["site"]: f"{today_s}.{n}" for n, p in enumerate(picks) if p["cat"] == "evergreen" and p.get("site_link")}}
        out["issues"] = {**done, **{p["keyword"]: today_s for p in picks if p["cat"] == "issue"}}
        if missing:
            out["errors"].append("고르지 못함: " + ", ".join(missing))
        morning_save(out)  # 줄 세우기 전에 먼저 남김(쓰다가 꺼져도 이어 쓰게)
        for j in jobs.values():
            enqueue_draft(dict(j["item"]), auto=True)
        return out
    except Exception as e:  # 고르다 오류: 까닭을 남기고 하루 세 번까지 다시(전에는 오류가 나도 '오늘 끝'으로 적혔음)
        old = _morning_state()
        n = (old.get("crash") or 0) + 1 if old.get("date") == out["date"] else 1
        out["jobs"], out["picks"], out["crash"] = {}, [], n
        out["errors"].append(f"글감을 고르다 오류: {type(e).__name__}: {e}"[:200])
        morning_save(out)
        raise
    finally:
        MORNING["running"] = False
        if MORNING["last"].get("at") != out["at"] or MORNING["last"].get("date") != out["date"]:
            morning_save(out)


# ---------- 연예 소식: 매일 07:00 한 번(호규상 2026-12-22 "네이트온, 네이버 등 모든 뉴스에서 연애뉴스를 빠르게 캐치해서", "플래너가 그런 것을 하도록 설정할 것", "매 순간 못하니 오전 7시에 한 번 할 것") ----------
# 구글 뉴스 연예 + 네이트 연예 랭킹을 모아, 법적·사생활 주제(writer.ENT_NEWS_SKIP)를 빼고, 위키미디어 공용에 그 이름의 이용 허락 사진이 있는 소식만 남김.
# 글은 쓰지 않음(목록만) — '글 쓰기'를 누르면 연예 글 한 편(12/6 "시키지 않으면 작성하지 말 것").
ENT_NEWS_PATH = DATA / "ent_news.json"
ENT_NEWS_TIME = "07:00"
ENT_NEWS = {"running": False, "error": ""}


def _ent_news_raw():
    rows = []
    try:  # 구글 뉴스 연예
        root = ET.fromstring(_open(urllib.request.Request("https://news.google.com/rss/headlines/section/topic/ENTERTAINMENT?hl=ko&gl=KR&ceid=KR:ko", headers={"User-Agent": UA}), timeout=15, retries=2))
        for i, it in enumerate(root.iter("item")):
            title, src = strip_tags(it.findtext("title") or ""), ""
            if " - " in title:
                title, src = title.rsplit(" - ", 1)
            rows.append({"title": title.strip(), "source": src.strip(), "link": (it.findtext("link") or "").strip(), "from": "구글 뉴스 연예", "rank": i + 1})
    except Exception as e:
        ENT_NEWS["error"] = f"구글 뉴스: {e}"[:200]
    try:  # 네이트 연예 랭킹(모바일)
        raw = urllib.request.urlopen(urllib.request.Request("https://m.news.nate.com/rank/list?section=ent", headers={"User-Agent": UA}), timeout=15).read()
        html_t = raw.decode("euc-kr" if b"euc-kr" in raw[:4000].lower() else "utf-8", "replace")
        k = 0
        for href, inner in re.findall(r'<a[^>]+href="([^"]*/view/\d+[^"]*)"[^>]*>(.*?)</a>', html_t, re.S):
            t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", inner))).strip()
            t = re.sub(r"^\d+\s+", "", t)
            if len(t) < 8 or not has_hangul(t):
                continue
            k += 1
            rows.append({"title": t[:120], "source": "네이트", "link": ("https:" + href) if href.startswith("//") else urllib.parse.urljoin("https://m.news.nate.com/", href), "from": "네이트 연예 랭킹", "rank": k})
    except Exception as e:
        ENT_NEWS["error"] = (ENT_NEWS["error"] + " · " if ENT_NEWS["error"] else "") + f"네이트: {e}"[:200]
    return rows


def collect_ent_news():
    """연예 소식 모으기 → ent_news.json. 같은 소식(제목 낱말 겹침)은 하나로, 랭킹 위쪽 먼저."""
    ENT_NEWS.update(running=True, error="")
    try:
        rows, kept, seen = _ent_news_raw(), [], []
        thin = re.compile(r"출연 확정|합류|축하 무대|MC 발탁|MC 확정|진행 확정|라인업|출격|캐스팅 확정|참석")  # 한 줄로 끝나는 소식은 뒤로(호규상 12/22 허경환 초안 "글이 너무 재미없어")
        for r in sorted(rows, key=lambda x: (bool(thin.search(x["title"])), x["rank"])):
            if _writer.ENT_NEWS_SKIP.search(r["title"]) or _writer.ENT_BAN.search(r["title"]):
                continue
            key = set(_writer.ent_news_subjects(r["title"])[:2])
            if key and any(key & s for s in seen):
                continue
            seen.append(key)
            kept.append(r)
        out = []
        fails = 0
        for r in kept[:15]:  # 위키미디어 요청은 소식 15개 · 이름 3개까지
            for name in _writer.ent_news_subjects(r["title"])[:3]:
                try:
                    c = [x for x in commons_search(name, limit=10, waits=(3,)) if _writer.ent_relevant(x["about"], name, x.get("ctx", ""))]
                except Exception as e:
                    c, fails = [], fails + 1
                    ENT_NEWS["error"] = f"위키미디어: {e}"[:200]
                time.sleep(1)
                if fails >= 3:
                    break
                if c:
                    out.append({**r, "photo_query": name, "photos": len(c), "photo_sample": c[0]["title"], "photo_page": c[0]["page"]})
                    break
            if fails >= 3:  # 위키미디어가 계속 막으면 그만(다음 날 07:00 또는 '지금 모으기')
                break
        now = datetime.now(KST)
        data = {"date": now.date().isoformat(), "at": now.strftime("%Y-%m-%d %H:%M"), "items": out[:10], "seen": len(rows), "skipped": len(rows) - len(kept), "error": ENT_NEWS["error"]}
        ENT_NEWS_PATH.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data
    finally:
        ENT_NEWS["running"] = False


def ent_news_state():
    try:
        d = json.loads(ENT_NEWS_PATH.read_text(encoding="utf-8"))
    except Exception:
        d = {"items": []}
    try:
        dropped = json.loads(ENT_DROPPED_PATH.read_text(encoding="utf-8"))
    except Exception:
        dropped = []
    gone = {w for x in dropped for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", x.get("keyword", "")) if not w.isdigit()}
    items = [it for it in d.get("items") or [] if it.get("photo_query") not in gone]  # 지운 글과 같은 주인공 소식은 다시 제안하지 않음
    return {**d, "items": items, "dropped": dropped[:1], "running": ENT_NEWS["running"], "time": ENT_NEWS_TIME}


def ent_news_loop():
    time.sleep(120)
    while True:
        try:
            now = datetime.now(KST)
            hh, mm = ENT_NEWS_TIME.split(":")
            if now >= now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0) and now.hour < 23 \
                    and ent_news_state().get("date") != now.date().isoformat() and not ENT_NEWS["running"] and i_lead():
                print("  → 연예 소식 모으기(07:00)")
                collect_ent_news()
        except Exception:
            traceback.print_exc()
        time.sleep(60)


def morning_loop():
    time.sleep(90)  # 켜진 직후 분석·업데이트와 겹치지 않게
    while True:
        try:
            cfg = load_config()
            now = datetime.now(KST)
            hh, mm = (cfg.get("morning_time") or "06:40").split(":")
            due = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
            st = _morning_state()
            if (cfg.get("morning_drafts", False) and now >= due and now.hour < 23 and (st.get("date") != now.date().isoformat() or (st.get("rev") or 1) < MORNING_REV or 0 < (st.get("crash") or 0) < 3)
                    and i_lead(need_ai=True) and ai_ready(cfg)):
                print("  → 아침 글 시작 (네이버 3: 상시 2·생활 정보 + 워드프레스 2: 상시·이슈 심층)")
                run_morning()
            elif cfg.get("morning_drafts", False) and st.get("jobs") and now.hour < 23 and ai_ready(cfg):
                again = morning_resume(now.date().isoformat())
                if again:
                    print(f"  → 못 쓴 아침 글 이어 쓰기: {', '.join(again)}")
        except Exception:
            traceback.print_exc()
        time.sleep(60)


# ---------- 자동 업데이트: GitHub 공개 저장소에서 새 버전을 받아 스스로 교체 (키·초안·설정은 AppData에 있어 그대로) ----------
UPDATE_REPO = "mielle3/keyword-planner"
UPDATE_FILES = ("app.py", "writer.py", "writer_guide.md", "writer_guide_essay.md", "writer_guide_deal.md", "writer_guide_wp.md", "writer_guide_ent.md", "daily_plan_guide.md", "README.md", "실행_윈도우.bat",
                "START_windows.bat", "실행_맥.command", "STOP_keywordplanner.bat")
_update = {"checked": 0, "latest": "", "notes": "", "available": False, "error": "", "applying": False}


def _ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or ""))


def check_update(force=False):
    if not force and time.time() - _update["checked"] < 3600:
        return dict(_update)
    try:
        try:  # GitHub API: 캐시 없이 바로 최신 (실패하면 raw 주소로)
            raw = http_get(f"https://api.github.com/repos/{UPDATE_REPO}/contents/version.json?ref=main",
                           headers={"Accept": "application/vnd.github.raw+json"}, timeout=10)
        except Exception:
            raw = http_get(f"https://raw.githubusercontent.com/{UPDATE_REPO}/main/version.json?t={int(time.time())}", timeout=10)
        info = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
        latest = str(info.get("version", ""))
        _update.update(checked=time.time(), latest=latest, notes=str(info.get("notes", ""))[:300], error="",
                       available=_ver_tuple(latest) > _ver_tuple(APP_VERSION))
    except Exception as e:
        _update.update(checked=time.time(), error=f"새 버전 확인 실패({type(e).__name__})")
    return dict(_update)


def apply_update():
    """새 버전 zip을 받아 → 문법 검사 → 지금 파일을 백업 → 교체 → 새 버전을 띄움(새 버전이 이 창을 끄고 이어받음)."""
    import io, py_compile, shutil, zipfile
    if _update["applying"]:
        return False, "이미 업데이트 중이에요."
    _update["applying"] = True
    try:
        data = urllib.request.urlopen(urllib.request.Request(
            f"https://codeload.github.com/{UPDATE_REPO}/zip/refs/heads/main", headers={"User-Agent": "KeywordPlanner"}), timeout=60).read()
        tmp = DATA / "update_tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(tmp)
        roots = [p for p in tmp.iterdir() if p.is_dir()]
        if not roots or not (roots[0] / "app.py").exists():
            raise RuntimeError("받은 파일에 app.py가 없어요")
        src = roots[0]
        for f in ("app.py", "writer.py"):  # 깨진 파일로 바꾸지 않게
            py_compile.compile(str(src / f), doraise=True, cfile=str(tmp / (f + "c")))
        here = Path(__file__).parent
        bak = DATA / "backup" / APP_VERSION
        bak.mkdir(parents=True, exist_ok=True)
        files = sorted({p.name for p in src.iterdir() if p.is_file() and not p.name.startswith(".") and p.name != "version.json"} | set(UPDATE_FILES))
        for f in files:  # 새로 생긴 파일도 빠짐없이 (예전 목록 방식은 새 파일을 놓칠 수 있었음)
            if (here / f).exists():
                shutil.copy2(here / f, bak / f)
            if (src / f).exists():
                shutil.copy2(src / f, here / f)
        if (src / "static").is_dir():
            if (here / "static").is_dir():
                shutil.copytree(here / "static", bak / "static", dirs_exist_ok=True)
            shutil.copytree(src / "static", here / "static", dirs_exist_ok=True)
        shutil.rmtree(tmp, ignore_errors=True)
        upd_log(f"교체 완료 {APP_VERSION} → {_update.get('latest')}")
        bat = here / "START_windows.bat"
        if os.name == "nt" and bat.exists():
            # 손으로 실행할 때와 같은 방식: 실행 파일이 예전 창(포트)을 정리하고 새 버전을 새 검은 창으로 띄움
            subprocess.Popen(["cmd", "/c", "start", "", str(bat), "--no-browser"], cwd=str(here), creationflags=0x08000000)
        else:
            subprocess.Popen([sys.executable, str(here / "app.py"), "--no-browser"], cwd=str(here),
                             creationflags=0x00000010 if os.name == "nt" else 0, start_new_session=(os.name != "nt"))
        return True, f"업데이트를 받았어요. 새 버전으로 다시 시작합니다. (예전 파일 백업: {bak})"
    except Exception as e:
        traceback.print_exc()
        upd_log(f"실패: {e!r}")
        return False, f"업데이트하지 못했어요: {e}"
    finally:
        _update["applying"] = False


def upd_log(msg):
    try:
        with open(DATA / "update.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now(KST):%Y-%m-%d %H:%M:%S} {msg}\n")
    except Exception:
        pass


def heal_missing_files():
    """예전 버전의 업데이트로 새 파일이 빠졌으면 저장소에서 받아 채움."""
    here = Path(__file__).parent
    for f in ("writer_guide.md", "writer_guide_essay.md", "writer_guide_deal.md", "writer_guide_wp.md"):
        if not (here / f).exists():
            ok = _writer.fetch_repo_file(f)
            upd_log(f"빠진 파일 {f} 복구 {'성공' if ok else '실패'}")


# 새 판은 켤 때 + 하루 두 번 + 화면을 새로 열 때(F5) 받음(호규상 12/30 "1시간 마다 할 것도 없어 그냥 하루에 두 번만 하더라도 내가 F5 누르면 업댓 되겠지")
UPDATE_TIMES = ("06:30", "18:30")   # 아침 글(06:40) 전에 한 번, 저녁에 한 번


def update_slot(now):
    """지금까지 지난 마지막 확인 시각의 이름. 이름이 바뀌면 새로 확인할 때."""
    return f"{now.date()} {sum(now.strftime('%H:%M') >= t for t in UPDATE_TIMES)}" if now.strftime("%H:%M") >= UPDATE_TIMES[0] else f"{now.date() - timedelta(1)} {len(UPDATE_TIMES)}"


def update_busy():
    """글·그림 지시문을 쓰거나 아침 글을 고르는 중이면 다시 시작하지 않음."""
    with _dq_lock:
        return bool(DRAFT_Q["current"] or DRAFT_Q["queue"] or MORNING["running"])


def update_step(slot):
    """1분마다 한 번: 확인할 때가 됐으면 확인하고, 받을 새 판이 있으면(want) 쓰던 글이 끝난 뒤 적용. 돌려줌: 이번에 확인한 때."""
    cur = update_slot(datetime.now(KST))
    if cur != slot:
        _update["want"] = bool(check_update(force=True).get("available"))
        if _update["error"]:
            return slot  # 인터넷이 안 되면 다음 분에 다시
    if _update.get("want") and load_config().get("auto_update", True) and not update_busy():
        _update["want"] = False
        print(f"[{datetime.now(KST):%H:%M}] 새 판 {_update.get('latest')} 자동 업데이트")
        apply_update()
    return cur


def update_loop():
    """설정에서 auto_update를 false로 두면 예전처럼 알림만."""
    time.sleep(15)
    slot = ""
    while True:
        try:
            slot = update_step(slot)
        except Exception:
            traceback.print_exc()
        time.sleep(60)


# ---------- 집·회사 같이 쓰기: 데이터 폴더를 동기화 폴더(구글 드라이브 등)로 ----------
import socket as _socket
HOST = _socket.gethostname()


def set_data_dir(target):
    """target으로 데이터 폴더를 바꿈. target에 이미 키워드 플래너 데이터가 있으면 그대로 이어 쓰고(다른 PC에서 먼저 옮긴 경우),
    없으면 지금 데이터를 복사. 바뀐 위치는 다음 실행부터 적용."""
    import shutil
    t = Path(str(target).strip().strip('"')).expanduser()
    if not str(t) or str(t) in (".", "/"):
        return False, "폴더 경로가 올바르지 않아요."
    if t.resolve() == DATA.resolve():
        return True, "이미 이 폴더를 쓰고 있어요."
    t.mkdir(parents=True, exist_ok=True)
    adopted = (t / "config.json").exists()
    if not adopted:
        for p in DATA.iterdir():
            if p.name in ("update_tmp", "data_location.txt"):
                continue
            dst = t / p.name
            if p.is_dir():
                shutil.copytree(p, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(p, dst)
    loc = local_data_dir()
    loc.mkdir(parents=True, exist_ok=True)
    (loc / "data_location.txt").write_text(str(t), encoding="utf-8")
    return True, ("다른 PC에서 쓰던 데이터를 찾았어요. 이 PC도 그 데이터로 이어서 씁니다." if adopted
                  else "지금 데이터를 복사했어요. 다른 PC에서도 같은 폴더를 고르면 똑같이 쓸 수 있어요.")


def reset_data_dir():
    try:
        (local_data_dir() / "data_location.txt").unlink()
    except FileNotFoundError:
        pass
    return True, "이 PC 전용 폴더(AppData)로 되돌렸어요. 다시 시작하면 적용돼요."


def heartbeat_loop():
    """공유 폴더를 쓸 때: 지금 켜져 있는 PC를 기록 (다른 PC가 동시에 켜져 있으면 알려 주고, 자동 작업은 한 PC만)."""
    while True:
        try:
            p = DATA / "running"
            p.mkdir(exist_ok=True)
            try:
                ai = bool(ai_ready(load_config()))
            except Exception:
                ai = False
            (p / f"{re.sub(r'[^\w.-]', '_', HOST)}.json").write_text(json.dumps({"host": HOST, "at": time.time(), "ai": ai}), encoding="utf-8")
        except Exception:
            pass
        time.sleep(60)


def lead_host(need_ai=False):
    """집·회사 PC가 같은 폴더를 쓸 때 자동 작업을 맡을 PC 이름.
    켜져 있는 PC 중(AI 작업이면 AI가 연결된 PC 중) 이름순 첫 PC가 맡음 → 둘 다 켜져 있어도 한 대는 반드시 실행. 맡을 PC가 없으면 ""."""
    hosts = {}
    try:
        for f in (DATA / "running").glob("*.json"):
            d = json.loads(f.read_text(encoding="utf-8"))
            if time.time() - float(d.get("at", 0)) < 180 and d.get("host"):
                hosts[d["host"]] = bool(d.get("ai"))
    except Exception:
        pass
    hosts[HOST] = bool(ai_ready(load_config())) if need_ai else True  # 이 PC는 지금 상태로
    cands = sorted(h for h, ai in hosts.items() if ai or not need_ai)
    return cands[0] if cands else ""


def i_lead(need_ai=False):
    return lead_host(need_ai) == HOST


def other_hosts():
    out = []
    try:
        for f in (DATA / "running").glob("*.json"):
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("host") != HOST and time.time() - float(d.get("at", 0)) < 180:
                out.append(d["host"])
    except Exception:
        pass
    return out


def restart_self():
    here = Path(__file__).parent
    bat = here / "START_windows.bat"
    if os.name == "nt" and bat.exists():
        subprocess.Popen(["cmd", "/c", "start", "", str(bat), "--no-browser"], cwd=str(here), creationflags=0x08000000)
    else:
        subprocess.Popen([sys.executable, str(here / "app.py"), "--no-browser"], cwd=str(here),
                         creationflags=0x00000010 if os.name == "nt" else 0, start_new_session=(os.name != "nt"))


def startup_shortcut_path():
    appdata = os.environ.get("APPDATA")
    if os.name != "nt" or not appdata:
        return None
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "KeywordPlanner.lnk"


def set_autostart(on):
    """윈도우 시작프로그램에 바로가기를 만들거나 지움. 켜질 때는 창을 최소화하고 브라우저는 열지 않음."""
    lnk = startup_shortcut_path()
    if not lnk:
        return False, "윈도우에서만 쓸 수 있어요."
    if not on:
        try:
            lnk.unlink()
        except FileNotFoundError:
            pass
        return True, "자동 실행을 껐어요."
    bat = Path(__file__).parent / "START_windows.bat"
    if not bat.exists():
        bat = Path(__file__).parent / "실행_윈도우.bat"
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
          "$s.TargetPath=$env:BAT;$s.Arguments='--no-browser';$s.WorkingDirectory=$env:DIR;$s.WindowStyle=7;"
          "$s.Description='KeywordPlanner auto start';$s.Save()")
    env = dict(os.environ, LNK=str(lnk), BAT=str(bat), DIR=str(bat.parent))
    try:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env,
                       capture_output=True, timeout=30, creationflags=0x08000000)
    except Exception as e:
        return False, f"바로가기를 만들지 못했어요: {e}"
    return (lnk.exists(), "컴퓨터를 켜면 자동으로 실행돼요(창은 최소화, 브라우저는 안 열림)." if lnk.exists()
            else "바로가기를 만들지 못했어요. 이 폴더를 옮겼다면 다시 켜 주세요.")


_PREEMPT_AUTO = {"running": False, "day": ""}


def auto_refresh_loop():
    """프로그램이 켜져 있는 동안 스스로 다시 분석: 마지막 분석 후 N시간(기본 4)이 지나면, 오전 7시~밤 11시 사이에."""
    time.sleep(20)
    while True:
        try:
            cfg = load_config()
            hours = float(cfg.get("auto_refresh_hours", 4) or 0)
            now = datetime.now(KST)
            if hours > 0 and 7 <= now.hour < 23 and cfg.get("topics") and not JOB["running"] and i_lead():
                files = sorted(HISTORY.glob("*.json"), reverse=True) if HISTORY.exists() else []
                last = None
                if files:
                    try:
                        last = datetime.fromisoformat(json.loads(files[0].read_text(encoding="utf-8"))["generated_at"])
                    except Exception:
                        last = None
                if last is None or (now - last).total_seconds() > hours * 3600:
                    print(f"[{now:%H:%M}] 자동 업데이트: 마지막 분석 후 {hours:g}시간이 지나 새로 분석합니다.")
                    start_job()
            # 미리 쓸 글감도 하루 한 번(오전 7시 이후 처음) 새로 고침
            if 7 <= now.hour < 23 and i_lead() and not _PREEMPT_AUTO["running"]:
                try:
                    pg = json.loads(PREEMPT_PATH.read_text(encoding="utf-8")).get("generated_at", "")[:10]
                except Exception:
                    pg = ""
                if pg != now.date().isoformat() and _PREEMPT_AUTO["day"] != now.date().isoformat():
                    _PREEMPT_AUTO.update(running=True, day=now.date().isoformat())
                    def _pre():
                        try:
                            print(f"[{datetime.now(KST):%H:%M}] 자동 업데이트: 미리 쓸 글감을 오늘 기준으로 새로 찾습니다.")
                            run_preempt()
                        except Exception:
                            traceback.print_exc()
                        finally:
                            _PREEMPT_AUTO["running"] = False
                    threading.Thread(target=_pre, daemon=True).start()
        except Exception:
            traceback.print_exc()
        time.sleep(600)


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        moved = migrate_old_data()
        if moved:
            print(f"※ 예전 버전의 키와 기록을 가져왔어요: {moved}")
    except Exception as e:
        print(f"※ 예전 키를 가져오지 못했어요 ({e}). 설정에서 다시 넣어 주세요.")
    print(f"  키·기록 저장 위치: {DATA}")
    cfg = load_config()
    base_port = int(cfg.get("port", 8765))
    srv, port, old_running = None, base_port, False
    for port in range(base_port, base_port + 10):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            # 이 포트에 이미 무언가 떠 있음: 같은 버전이면 그 창을 그대로 열고, 예전 버전이면 다음 포트로
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2) as r:
                    running = json.loads(r.read().decode("utf-8")).get("version")
            except Exception:
                running = None
            if running == APP_VERSION:
                print(f"이미 실행 중이에요. 브라우저에서 http://127.0.0.1:{port} 을 열게요.")
                webbrowser.open(f"http://127.0.0.1:{port}")
                return
            if running and stop_old_version(port):  # 예전 버전이면 끄고 이 자리를 이어받음
                print(f"※ 예전 버전({running})을 끄고 새 버전으로 바꿨어요.")
                try:
                    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
                    break
                except OSError:
                    pass
            old_running = True
    if srv is None:
        print("빈 포트를 찾지 못했어요. 열려 있는 검은 창을 모두 닫고 다시 실행해 주세요.")
        input("엔터를 누르면 닫힙니다.")
        return
    url = f"http://127.0.0.1:{port}"
    if old_running:
        print("※ 예전 버전의 키워드 플래너 창이 아직 켜져 있어요. 그 검은 창은 닫아도 됩니다.")
    print("=" * 56)
    print(f"  키워드 플래너 {APP_VERSION} 실행 중  →  {url}")
    print("  이 창을 닫으면 프로그램이 종료됩니다.")
    print("=" * 56)
    threading.Thread(target=auto_refresh_loop, daemon=True).start()
    threading.Thread(target=draft_worker, daemon=True).start()
    fix_coined_saved()
    threading.Thread(target=enqueue_img_redo, daemon=True).start()
    threading.Thread(target=_sync_saved_now, args=(True,), daemon=True).start()  # 켤 때 저장함 전체를 초안·내 블로그 글과 맞춤(허브 12/2)
    threading.Thread(target=update_loop, daemon=True).start()
    threading.Thread(target=heal_missing_files, daemon=True).start()
    threading.Thread(target=heartbeat_loop, daemon=True).start()
    threading.Thread(target=morning_loop, daemon=True).start()
    threading.Thread(target=ent_news_loop, daemon=True).start()
    if "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("종료합니다.")


class _QueuedWriter:
    """print가 검은 창 때문에 멈춰도(윈도우 '선택' 모드 등) 분석은 계속되도록, 실제 출력은 뒤에서 따로 함."""

    def __init__(self, real):
        import queue
        self.real, self.q = real, queue.Queue()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            txt = self.q.get()
            try:
                self.real.write(txt)
                self.real.flush()
            except Exception:
                pass

    def write(self, txt):
        self.q.put(txt)
        return len(txt)

    def flush(self):
        pass

    def isatty(self):
        return False


def disable_quick_edit():
    """윈도우 명령 창의 '빠른 편집(선택) 모드'를 끔: 창을 클릭해도 프로그램이 멈추지 않게."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.GetStdHandle(-10)  # 입력 핸들
        mode = ctypes.c_uint32()
        if k32.GetConsoleMode(h, ctypes.byref(mode)):
            k32.SetConsoleMode(h, (mode.value & ~0x0040) | 0x0080)  # QUICK_EDIT 끄고 EXTENDED_FLAGS 켬
    except Exception:
        pass


if __name__ == "__main__":
    # 윈도우 콘솔에서 이모지·특수문자 때문에 멈추지 않게
    for _st in (sys.stdout, sys.stderr):
        try:
            _st.reconfigure(errors="replace")
        except Exception:
            pass
    disable_quick_edit()
    sys.stdout, sys.stderr = _QueuedWriter(sys.stdout), _QueuedWriter(sys.stderr)
    print(f"  Python {sys.version.split()[0]} · 키워드 플래너 {APP_VERSION}")
    try:
        main()
    except Exception:
        err = traceback.format_exc()
        print("\n[오류] 프로그램이 멈췄어요. 아래 내용을 캡처해서 보내 주세요.\n")
        print(err)
        for d in (DATA, Path(__file__).parent):
            try:
                (d / "오류기록.txt").write_text(f"{datetime.now(KST).isoformat()} {APP_VERSION}\n{err}", encoding="utf-8")
                print(f"오류 내용을 저장했어요: {d / '오류기록.txt'}")
                break
            except Exception:
                pass
        try:
            input("엔터를 누르면 닫힙니다.")
        except Exception:
            pass
