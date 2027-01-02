"""올리기 전 확인(허브 COMMON_RULES 21번, 호규상 2027-01-02 "좀 글을 게재할 때 카테고리와 모든 상황을 생각해보고 글을 올려.", "가치없는 사이트라는 말을 또 듣고 싶은거야?", "사람이 쓴 글이라는 인상을 줘야 한 단 말이야").
실제 일: booknstudy 17395 「영어 이디엄 12개」가 「관용구 1~25」 연재를 두고 딴 제목·딴 분류(ENGLISH)로 올라감, 17399가 사람만 올리는 「일일 학습 메모」에 올라감.
제목 목록은 2027-01-02 booknstudy에서 읽은 실제 제목(관용구 분류 일부)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer

fails = []
def ok(c, m):
    print(("✓ " if c else "✗ ") + m)
    c or fails.append(m)

idiom = [f"관용구 {n}. {w}에 관한 영어 관용구 — a, b, c" for n, w in ((25, "끝과 마무리"), (24, "확신과 의심"), (23, "곤경과 문제"), (22, "거짓말과 속임수"), (21, "운과 행운"))]
body = ("[본문 시작]\n# t\n\n회의 중에 상대가 'break the ice'라고 말하면 무슨 뜻인지 바로 떠오르지 않을 때가 있습니다. 관용구는 낱말 뜻을 더해도 전체 뜻이 나오지 않습니다.\n\n"
        "## 얼음을 깨다의 유래\n본문입니다.\n\n## 회의에서 쓰는 예문\n본문입니다.\n\n## 자주 묻는 질문\n본문입니다.\n")
d = {"keyword": "영어 이디엄", "text": body}

r = writer.publish_issues(d, "영어 이디엄 12개: add insult to injury의 어원", [], [], [], series_titles=[(t, "") for t in idiom])
ok(any(x.startswith("연재:") and "관용구 26." in x for x in r), "17395 꼴(딴 분류): 사이트의 「관용구 N.」 연재를 잇게 함")
ok(any("'이디엄' → '관용구'" in x for x in r), "제목의 '이디엄' → '관용구'(허브 WRITING 9절)")
r = writer.publish_issues(d, "영어 이디엄 12개", idiom, [], [])
ok(any("「관용구 N.」 연재입니다" in x and "관용구 26." in x for x in r), "같은 분류: 번호 연재 꼴이 아니면 걸림(다음 번호 26)")
r = writer.publish_issues({**d, "keyword": "날씨 영어 관용구"}, "관용구 26. 날씨에 관한 영어 관용구: rain check 뜻과 유래", idiom, [], [])
ok(not r, f"연재 꼴·다음 번호면 통과: {r}")
ok("이미 있습니다" in writer.series_issue("관용구 24. 또 다른 글", idiom), "이미 있는 연재 번호는 걸림")
memo = ["일일학습메모 : 전압강하", "일일학습메모 : 단락전류", "일일학습메모 : 역률", "기타"]
ok(bool(writer.series_issue("역률 개선 콘덴서 용량", memo)) and not writer.series_issue("일일학습메모 : 변압기 효율", memo), "머리말 연재('일일학습메모 : …') 꼴 잇기")
ok(bool(writer.person_only_issue("일일 학습 메모")) and not writer.person_only_issue("회로이론"), "사람만 올리는 분류(일일 학습 메모)는 걸림")

site = [("영어 이디엄 12개: add insult to injury의 어원", "https://booknstudy.com/english-idioms-origins-12/")]
ok(any(x.startswith("겹침:") for x in writer.publish_issues(d, "영어 이디엄 12개로 배우는 표현", [], site, [])), "사이트에 같은 주제 글이 있으면 걸림(새 글 대신 보강)")
ok(not writer.overlap_issue("역률 개선", "역률 개선 콘덴서 용량 구하는 법", [("전압강하 계산 공식 정리", "")]), "다른 주제는 겹침 아님")

other = [("다른 글", "<h2>얼음을 깨다의 유래</h2><p>x</p><h2>회의에서 쓰는 예문</h2><h2>자주 묻는 질문</h2>")]
ok(any(x.startswith("되풀이:") for x in writer.publish_issues(d, "관용구 26. 얼음", idiom, [], other)), "다른 글과 같은 소제목 2개면 걸림")
other2 = [("다른 글", "<h2>자주 묻는 질문</h2><h2>참고 자료</h2><h2>회의에서 쓰는 예문</h2>")]
ok(not any(x.startswith("되풀이:") for x in writer.publish_issues(d, "관용구 26. 얼음", idiom, [], other2)), "'자주 묻는 질문·참고 자료' 같은 틀 소제목은 안 셈")
same_open = [("다른 글", "<p>회의 중에 상대가 'break the ice'라고 말하면 무슨 뜻인지 바로 떠오르지 않을 때가 있습니다.</p><h2>다른</h2>")]
ok(any("첫머리" in x for x in writer.publish_issues(d, "관용구 26. 얼음", idiom, [], same_open)), "다른 글과 첫머리가 같으면 걸림")

js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
ok('api("/api/precheck", { draft_id: did, wp: true' in js and js.index("/api/precheck") < js.index('api("/api/genimg/" + did, {})'), "워드프레스 자동 올리기: 그림을 만들기 전에 확인하고 걸리면 멈춤")
ok('api("/api/precheck", { draft_id: d.id })' in js and "그래도 복사할까요?" in js, "네이버 붙여넣기: 걸린 이유를 보이고 묻기")
app = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
ok("issues = wp_precheck(cfg, did, b)" in app and "올리기 전 확인에서 걸려 올리지 않았어요" in app, "서버도 올리기 직전에 한 번 더 막음(손으로 올리기 포함)")

print("✓ 올리기 전 확인 시험 모두 통과" if not fails else f"✗ 올리기 전 확인 시험 {len(fails)}곳 실패")
sys.exit(1 if fails else 0)
