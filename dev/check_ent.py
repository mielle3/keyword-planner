"""연예 섹션 시험(호규상 2026-12-22 "문화가 아닌 연예 글 섹션 … 이미지도 법적 이슈 없는 방식으로 쓸 것들을 찾도록").
실행: python3 dev/check_ent.py — 글 종류 판정·요청문(AI 그림 규칙 없음·연예 칸)·검사(짧은 분량·사진 3장·쓰지 않는 사진·출처 줄·추측 낱말)."""
import datetime, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer  # noqa: E402

fail = 0
def ok(c, name):
    global fail
    print(("✓ " if c else "✗ ") + name)
    fail += 0 if c else 1

ok(writer.pick_style({"keyword": "아이돌 컴백 일정"}) == "ent" and writer.pick_style({"keyword": "x", "topic": "스타·연예인"}) == "ent"
   and writer.pick_style({"keyword": "영화 개봉"}) == "culture", "글 종류: 컴백·스타·연예인 → 연예, 영화 → 문화 그대로")
st = writer.Store(tempfile.mkdtemp())
r = writer.manual_prompt(st, {}, {"keyword": "아이돌 컴백", "topic": "연예", "id": "x", "brief": {}, "metrics": {}, "src": {}}, [], datetime.date(2026, 12, 22))
req = r["full"][r["full"].find("# 이번 요청"):]
ok(r["style"] == "ent" and writer.ENT_RULES in r["full"] and writer.ENT_RULES in r["short"] and "그림 틀(고정)" not in r["short"] and "Gemini 이미지 프롬프트'에 대표 1장" not in r["short"],
   "요청문: 연예 칸 있음 · AI 그림 규칙(그림 틀) 없음")
ok(all(w in writer.ENT_RULES for w in ("설명조", "800~1,500자", "위키미디어", "CC BY", "TV 화면 캡처", "최대 3장", "출처 줄", "루머")), "연예 칸: 짧고 설명조 없음·위키미디어 이용 허락 사진·최대 3장·출처·법적 주제 제외")
g0 = writer.Store(tempfile.mkdtemp()).guide("ent")
ok("연예형" in g0 and "설명하지 말고" in g0 and "읽을거리형" not in g0.split("\n")[0] and "연예형 지침" in r["full"] and "읽을거리형 지침을 따르되" not in r["full"],
   "연예 전용 작가 지침(writer_guide_ent.md)을 쓰고 읽을거리형 틀을 빌리지 않음")

HEAD = "[블로그 포스팅 기획]\n■ 메인 키워드: 아이돌 컴백\n■ 추천 제목\n1. 가\n2. 나\n3. 다\n\n[본문 시작]\n# 제목\n\n"
PARAS = ['막이 오르자 첫 소절부터 객석이 일어났습니다. 아이유가 새 앨범으로 돌아옵니다. 공연장 앞에는 이른 아침부터 굿즈 줄이 길게 늘어섰다고 하네요.', '데뷔곡이 나온 지 열일곱 해째입니다. 열다섯 살 소녀가 부르던 노래는 이제 공연장 전체가 따라 부르는 곡이 됐죠. 그 시절 영상을 다시 찾아보는 팬들도 늘었습니다.', "이번 앨범은 여섯 곡짜리입니다. 그중 네 곡은 본인이 직접 노랫말을 썼다고 소속사가 밝혔네요. 앨범 소개 글에는 '지금의 나에게 쓰는 편지'라는 한 줄이 붙었습니다.", '표는 공지 하루 만에 모두 팔렸습니다. 사흘 공연, 좌석 수만 3만 석이 넘습니다. 매진 속도만 보면 지난 투어보다 빨랐죠.', '무대 위 그는 늘 맨발로 섭니다. 첫 단독 공연 때부터 이어 온 습관이라고 인터뷰에서 웃으며 말한 적이 있죠. 무대 바닥에 깐 천도 그래서 늘 같은 색을 쓴다고 합니다.', '이번에도 맨발일지가 팬들의 작은 내기거리입니다. 작은 습관 하나가 공연의 상징이 된 셈이죠.', '공연 마지막 곡을 무엇으로 고를지도 관심입니다. 지난 투어에서는 데뷔곡을 편곡해 불렀거든요. 그때 객석에서 울음이 터졌다는 후기가 많았습니다.', '새 수록곡 가운데 하나가 그 자리를 차지할지 지켜볼 만합니다. 공연이 끝나면 답이 나옵니다.']
PARA = PARAS[0]
def doc(photos, rows, extra="", heads=("열일곱 해 걸린 노래", "맨발의 무대", "마지막 곡은")):
    body = "".join(f"[🖼 사진 {n}]\n사진: 홍길동, CC BY-SA 4.0, 위키미디어 공용\n\n" for n in photos[:1]) + PARAS[0] + "\n\n"
    for k, h in enumerate(heads, 1):
        body += f"## {h}\n" + PARAS[(2 * k - 1) % 8] + "\n\n" + PARAS[(2 * k) % 8] + "\n\n" + "".join(f"[🖼 사진 {n}]\n사진: 홍길동, CC BY-SA 4.0, 위키미디어 공용\n\n" for n in photos[k:k + 1])
    body += "첫 공연은 1월 9일입니다." + extra + "\n\n■ 관련 기사\n- 매체 · 12월 21일 · 제목 · https://n.example/a\n\n■ 참고한 공식 자료\n- 소속사 공지 https://a.example/notice\n\n■ 사진 목록\n" + "\n".join(rows)
    return HEAD + body + "\n\n■ 네이버 블로그 태그\n" + " ".join(f"#태그{i}" for i in range(10)) + "\n"
good_rows = [f"사진 {n} | 도입 | IU singer | 무대 위 가수" for n in (1, 2, 3)]
g = writer.check_ent(doc([1, 2, 3], good_rows))
ok(g["ok"], "좋은 연예 글 통과 " + str(g["chars"]) + str([(x["name"], x["note"]) for x in g["items"] if not x["ok"]]))
b = writer.check_ent(doc([1, 2, 3, 4], good_rows + ["사진 4 | 2 | 무대 | 무대 | https://b.example | TV 화면 캡처 | 사진: KBS 화면 갈무리"]))
ok(any(x["name"].startswith("사진 1~3장") and not x["ok"] for x in b["items"]) and any(x["name"].startswith("쓰지 않는 사진") and not x["ok"] for x in b["items"]), "사진 4장·TV 캡처 → 실패")
c = writer.check_ent(doc([1, 2, 3], good_rows, " 열애설과 의혹이 이어졌습니다."))
ok(any(x["name"].startswith("추측·자극") and not x["ok"] for x in c["items"]), "열애설·의혹 낱말 → 실패")
d = writer.check_ent(doc([1, 2, 3], good_rows).replace("[🖼 사진 2]\n사진: 홍길동, CC BY-SA 4.0, 위키미디어 공용", "[🖼 사진 2]", 1))
ok(any(x["name"].startswith("사진 바로 아래 출처") and not x["ok"] for x in d["items"]), "출처 줄 없는 사진 → 실패")
e = writer.check_ent(doc([1, 2, 3], good_rows) + "\n■ Gemini 이미지 프롬프트\n[📸 이미지 #1: 대표 (1:1)]\n~~~\nSquare 1:1 image.\n~~~\n")
ok(any(x["name"].startswith("AI 그림 없음") and not x["ok"] for x in e["items"]), "Gemini 지시문 있으면 실패")
f = writer.check_ent(doc([1, 2, 3], good_rows, heads=("1. 개요", "2. 일정", "3. 정리", "## 마무리")))
ok(any(x["name"].startswith("짧은 소제목") and not x["ok"] for x in f["items"]), "번호 소제목·네 개 이상(설명조 틀) → 실패")
ok(writer.style_from_text(doc([1], good_rows[:1]), "아이돌 컴백") == "ent" and writer.draft_img_issues({"style": "ent"}, doc([1], good_rows[:1])) is None, "사진 목록 원고 → 연예로 판정 · 그림 지시문 검사 대상 아님")

# 보도문·안내문 꼴은 걸림(호규상 12/22 허경환 초안 "글이 너무 재미없어", "연예 기사는 말투나 기사의 분위기나 틀려야")
hk = writer.check_ent(open(os.path.join(ROOT, "dev/ent_bad_1222.md"), encoding="utf-8").read())
bad_names = {x["name"].split(":")[0].split("(")[0] for x in hk["items"] if not x["ok"]}
ok({"보도문 아님", "안내 소제목·목록 없음", "같은 사실 되풀이 없음"} <= {n.strip() for n in bad_names} and not hk["ok"], f"12/22 허경환 초안(보도문·방송 안내 목록·같은 사실 반복) → 실패 {sorted(bad_names)}")
ok(sum(1 for x in hk["items"] if not x["ok"] and any(x["name"].startswith(m) for m in writer.MAJOR)) >= 3, "그 실패는 고쳐 쓰기 대상(MAJOR)")
ent_full = writer.manual_prompt(writer.Store(tempfile.mkdtemp()), {}, {"keyword": "허경환 연예대상", "style": "ent", "topic": "연예", "id": "e", "brief": {}, "metrics": {}, "src": {}}, [], datetime.date(2026, 12, 22))["full"]
ok(not any(w in ent_full for w in ("해요체(~해요·~예요·~거든요·~죠) 금지", "글의 흐름 — 기승전결'대로", "'■ Gemini 이미지 프롬프트'에 대표 1장", "# 내 문체 프로필"))
   and all(w in ent_full for w in ("친구에게 들려주듯", "이야기 거리", "보도문", "정보 글의 규칙")), "연예 요청문: 정보 글 규칙(해요체 금지·기승전결 서론·그림 지시문·문체 프로필) 없이 연예 전용 말투만")

# 사진 찾기 결과를 원고에 적기(목록 줄 · 본문 출처 줄)
t0 = doc([1, 2], good_rows[:2]).replace("사진: 홍길동, CC BY-SA 4.0, 위키미디어 공용", "사진: (플래너가 채움)")
t1 = writer.ent_apply_photos(t0, {1: {"url": "https://commons.wikimedia.org/wiki/File:A.jpg", "license": "CC BY 2.0", "credit": "사진: 김작가, CC BY 2.0, 위키미디어 공용"}})
ok("[🖼 사진 1]\n사진: 김작가, CC BY 2.0, 위키미디어 공용\n" in t1 and "사진 1 | 도입 | IU singer | 무대 위 가수 | https://commons.wikimedia.org/wiki/File:A.jpg | CC BY 2.0 | 사진: 김작가" in t1
   and "[🖼 사진 2]\n사진: 쓸 수 있는 사진을 찾지 못함 — 직접 확인 필요\n" in t1 and t1.count("사진: (플래너가 채움)") == 0, "찾은 사진의 저작자·이용 조건을 출처 줄·목록 줄에 적고, 못 찾은 사진은 '직접 확인 필요'")
ok(writer.ent_apply_photos(t1, {1: {"url": "u", "license": "CC0", "credit": "사진: 다른이, CC0, 위키미디어 공용"}}).count("[🖼 사진 1]\n사진:") == 1, "다시 찾아도 출처 줄이 겹치지 않음")
ok(all(writer.ENT_LICENSE_OK.match(x) for x in ("CC BY-SA 4.0", "CC BY 2.0", "CC0", "Public domain", "CC BY 3.0 kr"))
   and not any(writer.ENT_LICENSE_OK.match(x) for x in ("CC BY-NC 2.0", "CC BY-ND 4.0", "Fair use", "All rights reserved", "")), "쓸 수 있는 이용 조건: CC0·CC BY·CC BY-SA·퍼블릭 도메인만(NC·ND·공정 이용 제외)")
# 다시 찾기 전에 원고의 예전 사진 주소·출처를 비움(호규상 12/22 "이 내용 자체가 틀리잖아")
bad = (doc([1, 2], ["사진 1 | 도입 끝 | 40주년 2026 KBS 연예대상 공식 포스터 | 확인 필요(KBS) | https://commons.wikimedia.org/wiki/File:롯데_엠블럼.png | CC BY-SA 4.0 | 사진: JuuNyeong, CC BY-SA 4.0, 위키미디어 공용",
                       "사진 2 | 2 | 후보 7명 | 확인 필요 | https://commons.wikimedia.org/wiki/File:양평소방서.jpg | CC BY-SA 4.0 | 사진: Rlatjdrms, CC BY-SA 4.0, 위키미디어 공용"])
       .replace("사진: 홍길동, CC BY-SA 4.0, 위키미디어 공용", "사진: JuuNyeong, CC BY-SA 4.0, 위키미디어 공용"))
cl = writer.ent_reset_photos(bad)
ok("엠블럼" not in cl and "소방서" not in cl and "JuuNyeong" not in cl and "Rlatjdrms" not in cl and cl.count("사진: (플래너가 채움)") == 2
   and "사진 1 | 도입 끝 | 40주년 2026 KBS 연예대상 공식 포스터 | 확인 필요(KBS)" in cl, "다시 찾기 전 원고의 예전 사진 주소·출처(롯데 엠블럼·소방서)를 지움")

pp = writer.check_ent(doc([1], ["사진 1 | 도입 | 40주년 2026 KBS 연예대상 공식 포스터 | 포스터"]))
ok(any(x["name"].startswith("사진 목록에 포스터") and not x["ok"] for x in pp["items"]), "사진 목록에 '공식 포스터'를 적으면 검사 실패")
ok("홍보 이미지" in writer.ENT_RULES and "포스터" in writer.ENT_RULES, "요청문: 포스터·홍보 이미지는 사진 목록에 적지 않음")

# 관련 사진만(호규상 12/22 "연애대상에 저게 왜 나오는데?" — 롯데 엠블럼·소방서 사진)
R = writer.ent_relevant
ok(R("File:230428 백상예술대상 IU (5).jpg IU at Baeksang Arts Awards", "IU singer") and R("File:NewJeans at KCON.jpg", "NewJeans")
   and R("MBC 연예대상 2023 red carpet", "MBC 연예대상"),
   "사진 제목·설명에 주인공 이름이 있으면 관련 사진")
ok(not R("File:안산소방서.jpg 119 안전센터 소방차", "MBC Entertainment Awards") and not R("File:롯데IT캐슬.jpg", "Lotte Giants") and not R("anything", "singer 2024"),
   "주인공 이름이 없는 사진(소방서·다른 롯데 사진)·이름 없는 검색어 → 쓰지 않음")
ok(all(writer.ENT_NOT_PHOTO.search(x) for x in ("File:2024 롯데자이언츠 엠블럼.png", "Lotte Giants logo", "Movie poster", "드라마 캡처 화면", "album cover art"))
   and not writer.ENT_NOT_PHOTO.search("File:IU at Baeksang Arts Awards.jpg"), "로고·엠블럼·포스터·캡처·앨범 표지 → 쓰지 않음")
ok("사진이 있는 주제만" in g0, "작가 지침: 사진이 있는 주제만 고름(없으면 다른 주제로 다시 씀)")
# 관련 사진이 없으면 그 초안을 다른 주제로 다시 씀(바깥 연결 없이: 검색을 가짜로 바꿈)
os.environ["KEYWORD_PLANNER_DATA"] = tempfile.mkdtemp()
import app  # noqa: E402
fake = [{"title": "File:안산소방서.jpg", "page": "https://commons.wikimedia.org/wiki/File:x.jpg", "src": "https://upload.wikimedia.org/x.jpg", "orig": "", "w": 1600, "h": 1067,
         "license": "CC BY-SA 4.0", "artist": "x", "index": 1, "about": "File:안산소방서.jpg 119 안전센터", "ctx": "소방서"}]
app.commons_search = lambda q, limit=20: fake
queued = []
app.enqueue_draft = lambda item, auto=False: queued.append(item) or 1
_writer_hook, writer.ON_ENT_SAVED = writer.ON_ENT_SAVED, None
md = doc([1, 2], ["사진 1 | 도입 | MBC Entertainment Awards | 시상식 무대", "사진 2 | 2 | Kim Gu-ra | 진행자"])
rec = writer.save_draft(app.WRITER, {}, {"keyword": "MBC 연예대상", "topic": "연예", "id": "t"}, [], md, "manual", "시험", None, style="ent")
import json as _json
app.ENT_NEWS_PATH.write_text(_json.dumps({"date": "2026-12-22", "items": [
    {"title": "아이유 새 앨범", "photo_query": "아이유", "photos": 5, "link": "l", "from": "구글 뉴스 연예", "rank": 1},
    {"title": "MBC 연예대상 후보", "photo_query": "MBC", "photos": 2, "link": "l", "from": "구글 뉴스 연예", "rank": 2}]}, ensure_ascii=False), encoding="utf-8")
res = app.ent_find_photos(rec["id"])
st2 = app.ent_news_state()
ok(app.WRITER.get(rec["id"]) is None and not queued and res and res[0].get("dropped") == "MBC 연예대상" and not app.entphoto_dir(rec["id"]).exists(),
   "관련 사진이 없으면(소방서만 나옴) 초안을 지움 · 다른 주제로 고쳐 쓰지 않음")
ok(st2["dropped"] and st2["dropped"][0]["keyword"] == "MBC 연예대상" and [x["photo_query"] for x in st2["items"]] == ["아이유"],
   "지운 기록을 남기고, 연예 소식에서 지운 글과 같은 주인공 소식(MBC)은 빼고 새 소식(아이유)을 제안")
writer.ON_ENT_SAVED = _writer_hook
print("✓ 연예 섹션 시험 모두 통과" if not fail else f"✗ 연예 섹션 시험 {fail}곳 실패")
sys.exit(1 if fail else 0)
