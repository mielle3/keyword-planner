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
ok(all(w in writer.ENT_RULES for w in ("보도용", "공공누리 제1유형", "CC BY", "TV·영상 화면 캡처", "최대 3장", "출처 한 줄", "루머")), "연예 칸: 쓸 수 있는 사진·쓰지 않는 사진·최대 3장·출처·법적 주제 제외")

HEAD = "[블로그 포스팅 기획]\n■ 메인 키워드: 아이돌 컴백\n■ 추천 제목\n1. 가\n2. 나\n3. 다\n\n[본문 시작]\n# 제목\n\n"
PARA = "새 앨범은 2027년 1월 8일 오후 6시에 나옵니다. 수록곡은 모두 6곡입니다. 소속사는 12월 21일 공식 누리집에 이 일정을 올렸습니다. 첫 방송 무대는 1월 9일로 잡혔습니다. " * 2
def doc(photos, rows, extra=""):
    body = "".join(f"[🖼 사진 {n}]\n사진: ○○엔터테인먼트 제공\n\n" for n in photos[:1]) + PARA + "\n\n"
    for k in (1, 2, 3):
        body += f"## {k}. 소제목\n" + PARA + "\n\n" + "".join(f"[🖼 사진 {n}]\n사진: ○○엔터테인먼트 제공\n\n" for n in photos[k:k + 1])
    body += "## 마무리\n" + PARA + extra + "\n\n■ 참고한 공식 자료\n- 소속사 공지 https://a.example/notice\n\n■ 사진 목록\n" + "\n".join(rows)
    return HEAD + body + "\n\n■ 네이버 블로그 태그\n" + " ".join(f"#태그{i}" for i in range(12)) + "\n"
good_rows = [f"사진 {n} | 도입 | 앨범 콘셉트 사진 | https://a.example/press | 보도용 공식 배포 | 사진: ○○엔터테인먼트 제공" for n in (1, 2, 3)]
g = writer.check_ent(doc([1, 2, 3], good_rows))
ok(g["ok"], "좋은 연예 글 통과 " + str([(x["name"], x["note"]) for x in g["items"] if not x["ok"]]))
b = writer.check_ent(doc([1, 2, 3, 4], good_rows + ["사진 4 | 2 | 무대 | https://b.example | TV 화면 캡처 | 사진: KBS 화면 갈무리"]))
ok(any(x["name"].startswith("사진 최대 3장") and not x["ok"] for x in b["items"]) and any(x["name"].startswith("쓰지 않는 사진") and not x["ok"] for x in b["items"]), "사진 4장·TV 캡처 → 실패")
c = writer.check_ent(doc([1, 2, 3], good_rows, " 열애설과 의혹이 이어졌습니다."))
ok(any(x["name"].startswith("추측·자극") and not x["ok"] for x in c["items"]), "열애설·의혹 낱말 → 실패")
d = writer.check_ent(doc([1, 2, 3], good_rows).replace("[🖼 사진 2]\n사진: ○○엔터테인먼트 제공", "[🖼 사진 2]"))
ok(any(x["name"].startswith("사진 바로 아래 출처") and not x["ok"] for x in d["items"]), "출처 줄 없는 사진 → 실패")
e = writer.check_ent(doc([1, 2, 3], good_rows) + "\n■ Gemini 이미지 프롬프트\n[📸 이미지 #1: 대표 (1:1)]\n~~~\nSquare 1:1 image.\n~~~\n")
ok(any(x["name"].startswith("AI 그림 없음") and not x["ok"] for x in e["items"]), "Gemini 지시문 있으면 실패")
ok(writer.style_from_text(doc([1], good_rows[:1]), "아이돌 컴백") == "ent" and writer.draft_img_issues({"style": "ent"}, doc([1], good_rows[:1])) is None, "사진 목록 원고 → 연예로 판정 · 그림 지시문 검사 대상 아님")
print("✓ 연예 섹션 시험 모두 통과" if not fail else f"✗ 연예 섹션 시험 {fail}곳 실패")
sys.exit(1 if fail else 0)
