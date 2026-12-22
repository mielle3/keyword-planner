"""뉴스 블로그 제안 시험(호규상 2026-12-22 "자진퇴사, 실업급여가 연예분야 블로그 제안이니?", "뉴스 제안 고쳐").
dev/news_1222.json = 12/22 14:20 호규상 PC 분석에서 실제로 나온 뉴스 제안 124개와 근거 기사. 실행: python3 dev/check_news.py"""
import json, os, random, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app  # noqa: E402

fail = 0
def ok(c, name):
    global fail
    print(("✓ " if c else "✗ ") + name)
    fail += 0 if c else 1

rows = json.load(open(os.path.join(ROOT, "dev/news_1222.json"), encoding="utf-8"))
D = __import__("datetime").date(2026, 12, 22)
m = app.news_match
app.news_match = lambda kw, titles, section="", today=None: m(kw, titles, section, D)  # 해가 바뀌어도 같은 결과
keep = {x["kw"] for x in rows if app.news_match(x["kw"], x["titles"], x["sec"])}
GOOD = {"샘 올트먼", "유엔사무총장", "2027년 혼인지원금", "2026 혼인지원금 신청 방법", "국립고궁박물관 주차", "트리니팅", "토스인컴 환급", "농식품바우처 잔액조회", "치매 초기증상"}
FINE = GOOD | {"2026 혼인지원금 받는방법", "2027 혼인지원금 신청방법", "국립고궁박물관 주차장 이용방법", "토스인컴 환급 후기", "토스인컴 환급 수수료", "토스인컴 환급 기간",
               "토스인컴 수수료 환급", "연애의 조건", "치매 초기증상 치료", "미로데나필 효과시간"}
ok(not keep - FINE, f"12/22 실제 제안 {len(rows)}개 중 기사와 안 맞는 것이 하나도 안 남음 {sorted(keep - FINE)}")
ok(GOOD <= keep, f"기사와 맞는 제안은 남음 {sorted(GOOD - keep)}")

left = [(k, t) for k, t, s in (("내가", "디즈니+ '내가 죄인이오' 공개", "연예"), ("천천히", "‘천천히 강렬하게’ 송혜교·공유", "연예"), ("39세", "‘39세’ 유이", "연예"), ("호랑이", '"호랑이를 키웠다"', "IT·과학"),
        ("공연 일정", "국악 공연 ‘강강숲에 떨어진 달님’", "문화"), ("2010년 비트코인 가격", "애덤 백 비트코인 옮길 것", "IT·과학"), ("세르비아 시간", "러, 세르비아 폭발물 공장", "국제")) if app.news_match(k, [t], s)]
ok(not left, f"넓은 낱말 하나·잘린 작품 이름·지난 해 검색어도 빠짐 {left or ''}")
ok(app.news_match("천천히 강렬하게 공개일", ["‘천천히 강렬하게’ 송혜교·공유"], "연예"), "온전한 작품 이름은 남음")

yui = '유이, 공개 열애 2번 한 시기…"우울함에 결혼 급해, 조건 따져"'
unse = "[오늘의 운세] 2026년 12월22일 화요일"
bad_ac = {"조건": ["실업급여조건", "자진퇴사 실업급여 조건", "연애의 조건"], "호랑이": ["호랑이연고 효능"], "혼인지원금": ["2027년 혼인지원금", "혼인지원금 신청방법", "혼인지원금 대출이자"]}
app.naver_autocomplete = lambda q: bad_ac.get(q, [])
src = lambda sec, t: {"section": sec, "count": 1, "news": t, "news_source": "x", "news_list": [{"title": t, "source": "x", "link": ""}]}
plan = [("연예 뉴스", "연예 뉴스", "조건", "news", src("연예", yui)), ("IT·과학 뉴스", "IT·과학 뉴스", "호랑이", "news", src("IT·과학", '"호랑이를 키웠다" 세계 2위 스마트폰 생산국 된 인도')),
        ("사회 뉴스", "사회 뉴스", "혼인지원금", "news", src("사회", "내년 결혼하는 부부에 혼인지원금 100만원")), ("비즈니스·경제", "비즈니스·경제", "조건", "evergreen", {})]
got = {(c["cat"], c["keyword"]) for c in app.collect_candidates(plan, {"depth2": 2}, random.Random(1), set())[0]}
ok({k for c, k in got if c.endswith("뉴스")} == {"2027년 혼인지원금", "혼인지원금 신청방법"}, "수집: 뉴스 검색어는 기사와 맞는 것만 남음")
ok(("비즈니스·경제", "실업급여조건") in got, "수집: 실업급여는 경제·상시 주제에서는 그대로 나옴")

seeds = {t for t, _, _ in app.headline_terms([{"title": yui}, {"title": "조건 화요일 직후 관계"}], 9)}
ok(not seeds & {"조건", "화요일", "직후", "관계"}, "씨앗: 조건·화요일·직후·관계 같은 흔한 낱말은 씨앗이 안 됨")
it = lambda i, kw, sec, t: {"id": i, "keyword": kw, "kind": "news", "topic": sec + " 뉴스", "src": src(sec, t)}
r = app.freshen({"topics": [{"name": "연예 뉴스", "items": [it("a", "실업급여조건", "연예", yui), it("b", "화요일 드라마", "연예", unse)]},
                            {"name": "사회 뉴스", "items": [it("c", "2027년 혼인지원금", "사회", "내년 결혼하는 부부에 혼인지원금 100만원")]}], "top": ["a", "c"]})
ok([len(t["items"]) for t in r["topics"]] == [0, 1] and r["top"] == ["c"], "예전 판이 저장한 잘못된 제안도 화면·오늘의 추천에서 빠짐")
print("✓ 뉴스 제안 시험 모두 통과" if not fail else f"✗ 뉴스 제안 시험 {fail}곳 실패")
sys.exit(1 if fail else 0)
