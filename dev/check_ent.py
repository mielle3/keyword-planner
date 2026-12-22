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
PARA = "막이 오르자 첫 소절부터 객석이 일어났습니다. 새 앨범은 1월 8일 오후 6시에 나옵니다. 소속사는 12월 21일 공지로 일정을 알렸죠. 수록곡은 여섯 곡입니다. "
def doc(photos, rows, extra="", heads=("숫자가 말해 주는 것", "무대 위 그 장면", "다음 일정은")):
    body = "".join(f"[🖼 사진 {n}]\n사진: 홍길동, CC BY-SA 4.0, 위키미디어 공용\n\n" for n in photos[:1]) + PARA + "\n\n"
    for k, h in enumerate(heads, 1):
        body += f"## {h}\n" + PARA + "\n\n" + PARA + "\n\n" + "".join(f"[🖼 사진 {n}]\n사진: 홍길동, CC BY-SA 4.0, 위키미디어 공용\n\n" for n in photos[k:k + 1])
    body += "다음 무대는 1월 9일 첫 방송입니다." + extra + "\n\n■ 관련 기사\n- 매체 · 12월 21일 · 제목 · https://n.example/a\n\n■ 참고한 공식 자료\n- 소속사 공지 https://a.example/notice\n\n■ 사진 목록\n" + "\n".join(rows)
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
