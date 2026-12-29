"""아침 6편 시험(호규상 2026-12-09 "매일 아침 7:30분 지역 가볼만한 곳 및 여행 주제 관련 글 2개 상시 키워드 중 2개 + 경제/사회/혜택 분야 등 관련 2개
합이 6개 글 제미나이 통해 자동 생성해둘 것. (1세트는 네이버 블로그용 + 나머지 1세트는 워드프레스용)").
① 구성(호규상 2026-12-28 "아침 글 구성 바꾸기"): 상시 3 · 생활 정보 1 · 여행 1 · 이슈 심층 1 → 같은 날 "여행은 쓰지 말자"로 여행 칸을 쉼 = 네이버 3 + 워드프레스 2, 네이버는 금리·세금·혜택·지원금·교육·시험만(data/naver_topics.json) ② 이미 쓴 글·내 블로그 글·7일 안 같은 대상·방송 안내는 건너뜀 ③ 분석 글감이 없어도 6편
④ 워드프레스 편만 style=wp로 넣음 ⑤ 설정 기본 켬·06:40.
실행: python3 dev/check_morning.py"""
import datetime, json, os, sys, tempfile
os.environ.setdefault("KEYWORD_PLANNER_DATA", tempfile.mkdtemp())
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app  # noqa: E402
app._repo_json = lambda n: json.loads((app.Path(app.__file__).parent / n).read_text(encoding="utf-8"))  # 이 폴더의 설정·목록으로 시험(저장소에 올라간 옛 판이 아니라)

fail = 0
def say(ok, msg):
    global fail
    fail += not ok
    print(("✓ " if ok else "✗ ") + msg)

today = datetime.date(2026, 12, 9)
NOHOME = ["홈페이지 글·네이버 블로그"]  # 상시 목록을 넣지 않은 시험에서는 홈페이지 글을 못 골랐다고 알리고, 일반 글로 채움
app.EVERGREEN = {"사회·정치": ["주민등록등본 인터넷 발급", "여권 재발급"], "요리·레시피": ["김치찌개 맛있게 끓이는법"], "건강·의학": ["혈압 정상 수치"], "자동차": ["자동차 검사 예약"], "비즈니스·경제": ["복리 계산", "대출 이자 계산", "월세 세액공제"], "교육·학문": ["검정고시 일정"], "문학·책": ["단편소설 추천"]}
app.EG_TOPIC_OF = {app.norm(k): t for t, ks in app.EVERGREEN.items() for k in ks}
egs = [("혈압 정상 수치", {})] + [(k, {}) for ks in app.EVERGREEN.values() for k in ks]
res = {"topics": [{"name": "국내여행", "items": [{"id": "a", "keyword": "12월 국내여행", "topic": "국내여행", "score": 80},
                                               {"id": "b", "keyword": "강릉 겨울 가볼만한곳", "topic": "국내여행", "score": 70}]},
                  {"name": "경제 뉴스", "items": [{"id": "c", "keyword": "청년도약계좌 신청", "topic": "경제 뉴스", "score": 75},
                                                {"id": "g", "keyword": "삼성전자 주가 전망", "topic": "경제 뉴스", "score": 90},
                                                {"id": "h", "keyword": "대출 한도 금리 비교", "topic": "고단가 중점", "score": 95},
                                                {"id": "d", "keyword": "에너지바우처 신청", "topic": "경제 뉴스", "score": 60}]},
                  {"name": "영화", "items": [{"id": "e", "keyword": "12월 개봉 영화", "topic": "영화", "score": 99}]}], "top": ["e", "h", "g", "a", "c"]}
ISS = [{"keyword": "기준금리 전망", "topic": "비즈니스·경제", "issue": {"view": "v", "outlets": 30}, "src": {}}]
idx = [{"keyword": "강릉 겨울 가볼만한곳"}]
rows = [{"date": "2026-12-07", "state": "발행", "title": "청년도약계좌 신청 방법 정리", "targets": "청년도약계좌"}]
picks, miss = app.pick_morning(res, idx, rows, today, egs, ["여권 재발급 준비물 총정리"], [], (), ISS)
got = [(p["cat"], p["channel"], p["keyword"]) for p in picks]
for g in got:
    print("   ", *g)
slots = sorted((p["cat"], p["channel"]) for p in picks)
want = sorted([("evergreen", "naver"), ("evergreen", "naver"), ("evergreen", "wp"), ("life", "naver"), ("issue", "wp")])
say(slots == want and miss == NOHOME, f"네이버 3(상시 2·생활 정보) + 워드프레스 2(상시·이슈 심층)(호규상 12/28): {slots}, 빈칸 {miss}")
wp = [p for p in picks if p["channel"] == "wp"]
say(len(wp) == 2 and all(app.wp_topic_ok(p["item"]) for p in wp), f"워드프레스 2편은 전기·문학·책·경제·여행만: {[(p['keyword'], p['item'].get('topic')) for p in wp]}")
say(not app.wp_topic_ok({"keyword": "태교 방법", "topic": "육아·결혼"}) and not app.wp_topic_ok({"keyword": "실업급여 신청", "topic": "사회·정치"})
    and app.wp_topic_ok({"keyword": "전기요금 누진제", "topic": ""}) and app.wp_topic_ok({"keyword": "12월 신간 소설", "topic": "문학·책"}), "워드프레스 주제 판정: 육아·사회 막음, 전기·문학 허용")
kws = [p["keyword"] for p in picks]
say(len(set(map(app.norm, kws))) == 5, "5편 키워드가 모두 다름")
nv = [(p["keyword"], app.naver_topic_of(p["item"])) for p in picks if p["channel"] == "naver"]
say(all(t for _, t in nv) and not any(app._is_travel({"keyword": k}) or "맛집" in k for k, _ in nv), f"네이버 편은 모두 여섯 주제 안·여행·맛집 0편: {nv}")
nt = app.naver_topics()
say([x["name"] for x in nt["topics"]] == ["금리", "세금", "혜택", "지원금", "교육", "시험", "떠나셈 장소 이야기", "창업·자영업"], "네이버 주제는 설정 한 곳(data/naver_topics.json)에 여덟 개(호규상 12/28·12/29)")
T6 = lambda k: app.naver_topic_of({"keyword": k}, nt)
no6 = [k for k in ("강릉 가볼만한곳", "성수 맛집", "대학로 연극", "임상시험 결과", "정시 퇴근", "청주대학교", "유치원 크리스마스 선물", "삼성전자 주가", "주민등록등본 발급") if T6(k)]
yes6 = [k for k in ("주택담보대출 금리", "연말정산 환급", "에너지바우처 신청", "실업급여 조건", "국가장학금 신청", "자격증 시험 일정") if not T6(k)]
say(not no6 and not yes6, f"여섯 주제 판정 · 잘못 넣은 것 {no6}, 못 넣은 것 {yes6}")
wide = {**nt, "topics": nt["topics"] + [{"name": "여행"}]}
pw, _ = app.pick_morning(res, idx, rows, today, egs, [], [], (), ISS, naver=wide)
say([p["keyword"] for p in pw if p["cat"] == "travel"] == ["12월 국내여행"], "설정에 '여행' 한 줄을 더하면 여행 칸이 다시 켜짐(나중에 늘리기)")
h = app.naver_first([{"keyword": "삼성전자 주가"}, {"keyword": "실업급여 조건"}, {"keyword": "아이유"}, {"keyword": "기준금리 동결"}])
say([x["keyword"] for x in h] == ["실업급여 조건", "기준금리 동결", "삼성전자 주가", "아이유"], "오늘의 이슈는 여섯 주제를 앞에, 나머지 순서는 그대로")
bad = [k for k in ("강릉 겨울 가볼만한곳", "청년도약계좌 신청", "여권 재발급", "12월 개봉 영화", "혈압 정상 수치", "삼성전자 주가 전망", "대출 한도 금리 비교") if k in kws]
say(not bad, f"이미 쓴 글·7일 안 같은 대상·내 블로그 글·다른 분야·의료 주제·시황·고단가 중점 건너뜀: 걸린 것 {bad}")
r5 = json.loads(json.dumps(res, ensure_ascii=False).replace("에너지바우처 신청", "에너지바우처 자격"))
p5, _ = app.pick_morning(r5, idx, rows, today, egs, [], [], (), ISS)
say("12월 국내여행" not in kws and "에너지바우처 자격" in [p["keyword"] for p in p5] and all(app.lasting(p["item"]) == 5 for p in p5 if p["cat"] == "life"), "생활 정보는 항속성 높은 것 먼저, 같으면 오늘 분석에 나온 글감 먼저, 여행 글감은 쓰지 않음")
eg = [p["item"].get("topic") for p in picks if p["cat"] == "evergreen"]
say(len(set(eg)) == 3, f"상시 3편은 서로 다른 분야: {eg}")
p2, m2 = app.pick_morning({}, [], [], today, egs, [], [], (), ISS)
say(len(p2) == 5 and m2 == NOHOME, f"분석 기록이 없어도 5편(생활 정보는 생활 제도 일정): {[p['keyword'] for p in p2]}")
sv = app.EVERGREEN; app.EVERGREEN = {}
seq = []
for n in range(20):
    pp, _ = app.pick_morning({}, [{"keyword": k} for k in seq], [], today + datetime.timedelta(n), [], [], [])
    seq += [p["keyword"] for p in pp if p["cat"] == "life"]
app.EVERGREEN = sv
say(len(seq) == 20 and len(set(seq)) == 20, f"분석도 상시 사전도 없어도 생활 정보 칸이 20일 연속 채워지고 겹치지 않음: {seq[:6]}…")
# 이미 쓴 주제 대조(호규상 12/10 "대부분 기존에 이미 쓴 것들이야 주제가." → "고쳐") — 실제 블로그 제목(2026. 12. 10. 공개 목록)으로
T = ["종부세 납부 분납 방법과 250만 원·300만 원 기준 차이, 홈택스 신청 순서 정리", "2027년 달라지는 제도 총정리 - 결혼·출산·청년·세금·연금 한 번에 보기",
     "홈택스 연말정산 미리보기 4단계 진행 방법과 12월 체크카드 전환 기준", "[연말정산] 2026년 달라진 카드 소득공제 한도와 12월 절세 전략",
     "12월 경주 가볼만한곳 6선: 야경 명소부터 숨은 골목과 영화 속 찻집까지", "겨울 국내 여행지 추천 6곳: 조용한 연말과 한겨울 여행을 찾는 분을 위한 숨은 명소",
     "남해 감성 숙소 추천 선택 기준: 독일마을·다랭이마을·서면 노을 숙소 비교", "2026 에너지바우처 신청방법 총정리: 최대 701,300원, 12월 31일 마감 전 확인 사항"]
dup = {"종합부동산세 고지서": False, "2027 달라지는 것": False, "연말정산 환급": False, "경주 겨울 가볼만한곳": True, "12월 국내여행": True, "에너지바우처 신청": False}
new = {"남해 겨울 가볼만한곳": True, "통영 겨울 가볼만한곳": True, "소상공인 정책자금": False, "김치찌개 맛있게 끓이는법": False}
miss_d = [k for k, tr in dup.items() if not app.already_written(k, T, travel=tr)]
wrong_n = [k for k, tr in new.items() if app.already_written(k, T, travel=tr)]
say(not miss_d and not wrong_n, f"줄임말·다른 표현·같은 주제 2편 이상도 이미 쓴 주제로 봄(종부세=종합부동산세, 2027년 달라지는 제도, 연말정산 2편, 경주 가볼만한곳) · 걸러야 하는데 못 거른 것 {miss_d}, 새 주제인데 막은 것 {wrong_n}")
# 낱말 가운데 글자·날마다 올리는 글 때문에 안 쓴 상시 주제가 빠지지 않는지(2026-12-28 실제 블로그 제목으로 확인한 잘못)
F = ["[Energy Daily] ESS·2차전지 뉴스 12월 23일 | 사우디 시설·유조선 피격 유가 3% 급등, 산업용 전기요금 4월 지역 차등", "기후변화대응지수 2027, 한국 평가 네 항목과 주요국 14곳 순위 정리",
     "기후 대응 한국 성적 정리", "미술관 추천 선택지 비교: 제주에서 도쿄까지 9곳 정리", "엔화 환전 방법과 은행 환전 방법 비교, 4대 은행·트래블카드 수수료 정리", "되 돼 구별법 2가지 원리, '하·해' 대입과 자주 틀리는 6가지 표기 정리", "중앙값 뜻과 구하는 법, 평균·최빈값 차이부터 중위소득 기준까지"]
wrong_f = [k for k in ("조선 왕 순서", "한국 폭포", "한국 세계유산", "제주 해녀", "4대 문명", "비 내리는 원리", "은 변색", "만 나이 계산") if app.already_written(k, F)]
miss_f = [k for k in ("되 돼", "중앙값", "환전 수수료") if not app.already_written(k, F)]
say(not wrong_f and not miss_f, f"글자만 겹친 상시 주제는 막지 않고 쓴 주제만 막음 · 잘못 막은 것 {wrong_f}, 못 막은 것 {miss_f}")
p3, _ = app.pick_morning({}, [], [], today, egs, T, [])
say(not [p["keyword"] for p in p3 if app.already_written(p["keyword"], T, travel=p["cat"] == "travel")], f"블로그에 있는 주제는 6편에 없음: {[p['keyword'] for p in p3]}")
say(all(not any(w in p["keyword"] for w in app.MORNING_BAN) for p in p3) and "생활 법률" not in [p["keyword"] for p in app.pick_morning({}, [], [], today, [], [], [])[0]], "법률 주제(생활 법률 등)는 고르지 않음")
# 상시 2편 = 허브 지속형 지식 주제 목록(호규상 12/15·12/21 "매일 2개씩 그런 주제를 섞도록 할 것")
hub = [{"id": "E9001", "cat": "절기·세시풍속", "title": "정월대보름 풍속", "kw": "정월대보름", "season": "02-15", "score": 100},
       {"id": "E9002", "cat": "세금 원리", "focus": "세금", "title": "누진세 원리", "kw": "누진세", "season": "", "score": 100, "outline": ["뜻", "예문"], "src": ["국립국어원"]},
       {"id": "E9003", "cat": "세금 원리", "focus": "세금", "title": "과세표준", "kw": "과세표준", "season": "", "score": 99},
       {"id": "E9004", "cat": "제도 상식", "title": "기본권 종류", "kw": "기본권 종류", "season": "", "score": 98},
       {"id": "E9007", "cat": "제도 상식", "focus": "혜택·지원금", "title": "차상위계층", "kw": "차상위계층", "season": "", "score": 97},
       {"id": "E9005", "cat": "과학", "title": "블랙홀", "kw": "블랙홀", "season": "", "score": 100, "ch": "wp"},
       {"id": "E9006", "cat": "경제", "title": "죄수의 딜레마", "kw": "죄수의 딜레마", "season": "", "score": 91, "ch": "wp"}]
ph, _ = app.pick_morning({}, [], [], today, egs, [], [], hub, ISS)
egk = [p["keyword"] for p in ph if p["cat"] == "evergreen" and p["channel"] == "naver"]
say([p["keyword"] for p in ph if p["cat"] == "evergreen" and p["channel"] == "wp"] == ["죄수의 딜레마"], "워드프레스 상시 1편은 허브 워드프레스 목록에서 경제·문학 분야만(과학은 건너뜀)")
say(egk == ["누진세", "차상위계층"], f"상시 2편은 목록 점수 순·서로 다른 주제·여섯 주제 밖(정월대보름·기본권) 건너뜀: {egk}")
say("E9002" in app.eg_hub_note(hub[1]) and "국립국어원" in app.eg_hub_note(hub[1]), "작가 안내에 허브 주제 번호·소제목·출처를 붙임")
fo = [t for t in app.load_eg_hub() if t["ch"] == "naver" and app.naver_topic_of({"keyword": t["kw"], "eg_hub": t}, nt)]
say(len(fo) == 308, f"네이버 상시 후보는 naver-blog 주제목록 308개만: {len(fo)}개")
# 홈페이지 글은 네 곳 통틀어 하루 1편, 그 주제를 다루는 쪽이 확인된 글감만(호규상 12/29 "모든 사이트를 통틀어서 1개고 너무 자주 넣으면 역효과가 있을 것. 문제는 글들의 퀄리티와 주제성.")
SITES = app._repo_json(app.NAVER_SITES_FILE)
four = [s["name"] for s in SITES["sites"]]
say(four == ["떠나셈", "배우셈", "장사하셈", "북앤스터디"], f"돌아가는 홈페이지 네 곳: {four}")
place = [t for t in fo if t.get("site") == "떠나셈"]
say(len(place) >= 60 and not [t["title"] for t in place if any(w in t["title"] + t["kw"] for w in ("맛집", "여행 코스", "가볼만한", "숙소", "당일치기"))], f"떠나셈 글감 {len(place)}개에 맛집·여행 코스·숙소 없음")
by = {t["id"]: t for t in fo}
pages = [(s["name"], i, p) for s in SITES["sites"] for p in s["pages"] for i in p["ids"]]
say(len({i for _, i, _ in pages}) == len(pages) and all(by.get(i, {}).get("site") == n for n, i, _ in pages) and all(p["url"].split("/", 3)[3] for _, _, p in pages), f"홈페이지 글감 {len(pages)}개: 한 글감에 쪽 하나, 목록의 사이트와 같음, 첫 화면으로 가는 것 없음")
lk = lambda k: app.naver_site_link({"keyword": k, "eg_hub": next(t for t in fo if t["kw"] == k)}, SITES)
say(lk("종묘")["url"].endswith("/pick/h/11110") and lk("간이과세자")["url"].endswith("/guide/tax/vat-type") and lk("표준점수") is None and lk("재무제표") is None and app.naver_site_link({"keyword": "부가세 신고 기간"}, SITES) is None, "쪽에 그 내용이 없는 글감(표준점수·재무제표)·생활 정보에는 링크 없음")
seq, last, cnt, bad, las = [], {}, {}, [], []
real, only = app.load_eg_hub(), {x["name"] for x in nt["topics"] if x.get("site_only")}
for n in range(60):
    d = today + datetime.timedelta(n)
    pp, _ = app.pick_morning({}, [{"keyword": k, "title": k} for k in seq], [], d, [], [], [], real, ISS, site_last=last)
    seq += [p["keyword"] for p in pp]
    nvp = [p for p in pp if p["channel"] == "naver"]
    own = [p for p in nvp if p.get("site_link")]
    las += [app.lasting(p["item"]) for p in nvp]
    if len(own) != 1 or own[0]["cat"] != "evergreen" or [p for p in nvp if p not in own and app.naver_topic_of(p["item"], nt) in only]:
        bad.append(str(d))
    for p in own:
        last[p["site_link"]["site"]] = str(d)
        cnt[p["site_link"]["site"]] = cnt.get(p["site_link"]["site"], 0) + 1
say(not bad, f"60일 모의: 홈페이지 글이 날마다 정확히 1편, 나머지 네이버 글은 여섯 주제·링크 0개 · 어긋난 날 {bad}")
say(all(t.get("lasting") in (1, 2, 3, 4, 5) for t in fo) and min(las) >= 3 and las.count(5) >= len(las) * 0.6, f"항속성(추정) 높은 것 먼저: 모의 {len(las)}편 = " + " · ".join(f"{v}점 {las.count(v)}" for v in (5, 4, 3, 2, 1)))
say([app.lasting({"keyword": k}) for k in ("예금 이자 계산", "여권 재발급 신청", "재산세 납부 기간", "수능 등급컷")] == [5, 4, 3, 2], "생활 정보 항속성: 계산·기준 > 신청 방법 > 해마다 날짜 > 한철 소식")
tl = lambda t, i="am-life-naver-1-3": W1.issue_check({"items": []}, f"■ 추천 제목\n1. {t}\n2. 나\n3. 다\n\n본문", i)
W1 = app._writer
say(not tl("이번 주 마감 임박 환급금")["ok"] and tl("환급금 계산 원리")["ok"] and not tl("오늘", "x")["items"], "제목의 '오늘·이번 주·마감 임박'은 아침 네이버 글에서 걸림(직접 넣은 주제는 그대로)")
say(cnt.get("북앤스터디") == 8 and min(cnt[n] for n in four[:3]) >= 13, f"네 곳을 돌아감: {cnt}")
hv, _ = app.pick_morning({}, [], [], today, [], [], [], real, ISS, volumes={app.norm("울릉도"): 90000, app.norm("종묘"): 500})
say(next(p["keyword"] for p in hv if p.get("site_link")) == "울릉도", "홈페이지 글감은 잰 검색량이 많은 것 먼저(없으면 목록 점수 순)")
W0 = app._writer
raw = "[본문 시작]\n# 종묘 명소 이야기\n\n본문\n\n■ 참고한 공식 자료\n- 국가유산청 https://a.kr\n\n■ Gemini 이미지 프롬프트\n~~~\nx\n~~~\n\n■ 네이버 블로그 태그\n#종묘"
rec = {"keyword": "종묘 명소", "style": "info", "site_link": lk("종묘")}
one = W0.add_ddu(W0.add_site_link(raw, rec), rec)
say(one.count(W0.SITE_HEAD) == 1 and one.count("https://ddunasem.com") == 1 and W0.DDU_HEAD not in one and one.index("a.kr") < one.index(W0.SITE_HEAD) < one.index("■ Gemini") and W0.add_ddu(W0.add_site_link(one, rec), rec) == one
    and W0.add_site_link(raw, {}) == raw and W0.add_ddu(raw, {"item_id": "am-life-naver-1-3"}) == raw and W0.DDU_HEAD in W0.add_ddu(raw, {"item_id": "x"}), "글 끝 링크는 1개(떠나셈 안내 4개는 안 붙음), 다시 저장해도 1개, 기록이 없는 글은 그대로, 아침 일반 글에는 떠나셈 안내도 안 붙음")
say(len(app.load_eg_hub()) > 1000, f"저장소 사본 data/evergreen_*.json을 읽음: {len(app.load_eg_hub())}개")
say(any(t["ch"] == "wp" for t in app.load_eg_hub()) and all(t["cat"] in app.EG_WP_CATS for t in app.load_eg_hub() if t["ch"] == "wp"), "워드프레스 상시 목록은 경제·금융·세금·창업·문학만")
# 이슈 심층(호규상 12/28 "시류의 주요한 이슈에 대해서 다른 관점에서 글을 써보거나 심도깊게 글을 쓰는 것은 찬성")
iss = json.loads((app.Path(app.__file__).parent / app.ISSUE_FILE).read_text(encoding="utf-8"))
themes = iss["themes"]
import re
say(len(themes) >= 30 and len({t["kw"] for t in themes}) == len(themes) and all(t["view"] and t["q"] and re.compile(t["rx"]) for t in themes), f"이슈 목록 {len(themes)}개: 검색어·제목 조건·관점의 실마리 모두 있음")
news = lambda n: [{"title": f"제목{i}", "source": f"언론{i}", "link": ""} for i in range(n)]
cnt = {themes[0]["kw"]: 40, themes[1]["kw"]: 20, themes[2]["kw"]: 4, themes[3]["kw"]: 9}
rk = app.rank_issues(themes, {themes[0]["kw"]: "2026-11-20", themes[3]["kw"]: "2026-09-01"}, today, fetch=lambda t: news(cnt.get(t["kw"], 0)))
say([c["keyword"] for c in rk] == [themes[1]["kw"], themes[3]["kw"]], f"이슈는 다룬 언론사 많은 순, 60일 안에 쓴 이슈·언론사 5곳 미만은 뺌: {[c['keyword'] for c in rk]}")
say(len(app.rank_issues(themes, {}, today, fetch=lambda t: news(3) * 20)) == 0, "같은 언론사가 여러 번 쓴 것은 한 곳으로 셈")
_, mi = app.pick_morning({}, [], [], today, egs, [], [], hub, [])
say(mi == NOHOME + ["이슈 심층·워드프레스"], f"보도가 확인된 이슈가 없으면 지어내지 않고 비움: {mi}")
old = [p for p in app.pick_morning({}, [], [], today, egs, ["기준금리 인상 뜻", "기준금리 대출 이자"], [], hub, ISS)[0] if p["cat"] == "issue"]
say(len(old) == 1, "예전 정보 글과 겹치는 이슈도 다른 관점이라 씀")
W = app._writer
deep = "## 다른 관점: 가\n\n## 반론과 한계\n\n■ 참고한 공식 자료\n- a https://a.kr\n- b https://b.kr\n- c https://c.kr\n\n■ 태그\n"
f = lambda t, i="am-issue-wp-1-5": W.issue_check({"items": []}, t, i)
say(f(deep)["ok"] and not f("## 무슨 일인가\n\n■ 참고한 공식 자료\n- a https://a.kr\n")["ok"] and not f(deep, "am-life-naver-1-4")["items"], "이슈 심층 검사: 깊이 쓴 글 통과, 소식 요약은 걸림, 다른 글에는 안 붙음")
app.load_eg_hub = lambda: hub
app.rank_issues = lambda *a, **k: list(ISS)
q = []
app.ai_ready = lambda c: True
app.enqueue_draft = lambda item, auto=False: q.append((item, auto))
app.cfg_with_posts = lambda: {**app.load_config(), "_my_posts": []}
app.overlap_rows = lambda cfg: []
app.load_eg_check = lambda: {"results": {}}
out = app.run_morning()
say(len(q) == 5 and all(a for _, a in q), f"run_morning이 자동 작업 5개를 넣음: {len(q)}개")
say(sorted(i.get("style") or "" for i, _ in q) == ["", "", "", "wp", "wp"], "워드프레스 2편만 style=wp(네이버 3편은 글 종류 자동)")
iq = [i for i, _ in q if i["id"].startswith("am-issue-")]
sq = [i for i, _ in q if i["id"].startswith("am-evergreen-naver-") and i.get("site_link")]
say(all("글 끝에" in i["user_note"] and "링크를 누르지 않아도" in i["user_note"] for i in sq) and not any(i.get("site_link") for i, _ in q if i.get("style") == "wp") and isinstance(out.get("sites"), dict), "링크가 있는 글만 작가에게 '본문에 주소·홍보를 쓰지 않음' 안내, 워드프레스는 그대로")
say(len(iq) == 1 and "반론과 한계" in iq[0]["user_note"] and "관점의 실마리" in iq[0]["user_note"] and out.get("issues", {}).get("기준금리 전망") == out["date"], "이슈 글에 심층 글 지침·관점을 붙이고 쓴 날을 기록")
say(all(i["user_note"].startswith("[아침 자동 · ") for i, _ in q), "작가에게 분야·채널 안내를 붙임")
say(len(out.get("picks") or []) == 5 and json.loads(app.MORNING_PATH.read_text(encoding="utf-8")).get("picks"), "morning.json에 고른 5편 기록")
# 오늘 이미 돈(옛 판) 아침 글은 이 판으로 한 번 더(호규상 12/10 "글 다시 작성해 6개") — 오늘 아침 6편은 '이미 쓴 글'로 세지 않음
st = json.loads(app.MORNING_PATH.read_text(encoding="utf-8"))
say(st.get("rev") == app.MORNING_REV >= 2, f"아침 기록에 고르는 법 판(rev {st.get('rev')}) — 옛 판 기록(rev 없음)이면 그날 한 번 더 돎")
app.WRITER.index = lambda: [{"keyword": i["keyword"], "title": i["keyword"], "item_id": i["id"], "created_at": app.datetime.now(app.KST).isoformat()} for i, _ in q]
q2 = list(q); q.clear()
app.run_morning()
say(sorted(i["keyword"] for i, _ in q) == sorted(i["keyword"] for i, _ in q2), "다시 쓸 때 오늘 아침 초안은 '이미 쓴 글'로 세지 않아 6편을 다시 고름")
c = app.load_config()
say(c.get("morning_drafts") is True and c.get("morning_time") == "06:40" and not c.get("auto_draft_per_day"), "설정: 아침 글 켬·06:40, '미리 써 두기'(하루 N편)는 꺼 둔 그대로")
for old, want in (("07:30", "06:40"), ("09:10", "09:10")):
    app.CONFIG_PATH.write_text(json.dumps({"auto_draft_v": 5, "morning_drafts": True, "morning_time": old}), encoding="utf-8")
    say(app.load_config()["morning_time"] == want and app.load_config()["morning_time"] == want, f"쓰던 설정 {old} → {want}(8시 전에 보이게, 직접 바꾼 시각은 그대로 · 호규상 12/30)")
print("실패", fail) if fail else print("모두 통과")
sys.exit(1 if fail else 0)
