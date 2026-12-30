#!/usr/bin/env python3
"""그림 지시문·글 검사 시험 묶음 (Stop 훅과 배포 전에 돌림 · 허브 @all 2026-11-30 "불완전한 결과를 대충 토스하는 프로세스를 원천적으로 막는 해법").

실패하면 종료 코드 1과 실패 항목을 출력한다. 자료는 이 파일 안에 고정(호규상 PC 데이터 없이 돌아감).
"""
import os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import writer  # noqa: E402
writer.REMOTE["checked"] = __import__("time").time()  # 시험 중엔 저장소에 접속하지 않음(원격 규칙은 아래에서 따로 시험)

FAIL = []


def ok(cond, name):
    if not cond:
        FAIL.append(name)


H = "■ Gemini 이미지 프롬프트\n\n"
NAVY = ("Aspect ratio 4:5. Present the whole image as a single instant-film print (Polaroid style) on a desk. Background deep navy (#111D35) gradient, "
        "accent orange (#E85D04). A desk calendar and a brass fountain pen beside it. Handwritten caption '11월 30일 종소세부터 12월 31일 바우처까지 한눈에'.")
# 호규상 승인 본보기(에너지캐시백 대표)를 지금 규칙(배색 4번·밝은 겨자는 면·그 위 글자 차콜·서명 없음)으로 쓴 대표 지시문
GOOD = ("정사각형 그림, 테두리·흰 띠 없음. 배색 4번 — 바탕 밝은 크림 #FFFFFF, 글자 차콜 #2B2B2B, 강조 밝은 겨자 #E2A72A(띠·막대·도형 같은 면으로만 쓰고 그 위 글자는 차콜), 보조 #F3F4F6. "
        "잡지 수준의 에디토리얼 편집·조판, 넉넉한 여백, 같은 성격의 덩어리는 끝선·열을 맞춤, 한글은 Noto Sans KR(제목 SemiBold·주인공 숫자 Bold·본문 Regular까지). "
        "맨 위에 그림 너비 약 10%의 겨자 띠, 그 가운데에 차콜 글씨 '일상 정보 · 에너지캐시백'. 가운데 정렬 큰 SemiBold 차콜 제목 '1%만 줄여도 에너지캐시백'. "
        "그 아래 같은 좌우 끝선의 보조색 둥근 카드 하나 안 가운데에 밝은 톤의 사실적인 전기 계량기 숫자판 그림과, 겨자 둥근 면 위 Bold 차콜 '−1% 절감'을 그림에서 가장 크게 둡니다. "
        "그 아래 한 줄 'kWh당 최대 120원 · 12월 검침분까지'. 달력·만년필·계산기 같은 소품은 그리지 않음. 아래 왼쪽 작은 차콜 Light 글씨 '자료: 기후에너지환경부(2026. 6. 28.)'. "
        "서명·로고·워터마크 글자, 실존 인물, 본문에 없는 숫자는 넣지 않음.")
BODY = ("# 12월 세금 납부 마감\n\n## 1. 12월 세금 납부 일정\n\n본문 문장입니다. 12. 15.까지 종부세를 냅니다.\n\n[📸 이미지 #1 삽입 위치: 대표]\n\n"
        "## 2. 종합부동산세 납부 기간\n\n본문.\n\n[📸 이미지 #2 삽입 위치: 섹션 끝]\n\n## 3. 자동차세 2기분\n\n본문.\n\n[📸 이미지 #3 삽입 위치: 섹션 끝]\n\n")
TAGS = "\n■ 네이버 블로그 태그\n#세금 #종부세\n"


def sec(blocks, fmt="fence", wm=True):
    out = []
    for i, b in enumerate(blocks, 1):
        if i == 1:  # 대표(#1)는 모든 포맷에서 맨 위 띠 없음(호규상 12/1) — 견본의 띠 구절을 대표용 꼬리표로
            b = re.sub(r"At the top, a slim full-width mustard band in bright mustard #F4C430, about 10% of the image width, with the dark charcoal #1F1A0E label '([^']*)' centered; below it a large", r"Cover image: no full-width band at the top in any color. Render the full title text exactly, on one or two lines, never cut off or truncated. A large", b)
            b = re.sub(r"At the top, a slim full-width mustard band in bright mustard #F4C430, about 10% of the image width, with the dark charcoal #1F1A0E label '([^']*)' centered in it\.", r"Cover image: no full-width band at the top in any color. Render the full title text exactly, on one or two lines, never cut off or truncated.", b)
            if "Cover image:" in b:  # 띠 구절을 바꾼 대표 앞 문장에서만 배색 구절도(공통 앞(모든 그림)은 그대로 두어야 틀 문장으로 알아봄)
                b = b.replace("for the full-width top band plus at most one or two small key highlights", "only for one or two small key highlights")
                b = b.replace("bright mustard #F4C430 for the full-width top band with dark charcoal #1F1A0E text in it, plus mustard accent #E2A72A for at most one or two small key highlights", "mustard accent #E2A72A only for one or two small key highlights")
            b = re.sub(r"맨 위에 그림 너비 약 10%의 겨자 띠, 그 가운데에 차콜 글씨 '([^']*)'\.", "", b)
            # 대표는 본문 구체 내용(금액·카드·출처 줄) 없이 제목 문구 + 실사 사진 큰 몫(호규상 12/1, 허브 38f811e) — 본보기의 본문 그림 구절을 대표용으로
            b = re.sub(r"그 아래 같은 좌우 끝선의 보조색 둥근 카드 하나 안 가운데에 .*?그림에서 가장 크게 둡니다\. ", "그 아래 지면의 큰 몫을 차지하는 밝은 실사 사진: 거실 벽의 전기 계량기와 따뜻한 조명. ", b)
            b = re.sub(r"그 아래 한 줄 '[^']*'\. |아래 왼쪽 작은 차콜 Light 글씨 '자료:[^']*'\. ", "", b)
        wm_ = wm and "white mat" not in b and "traditional-market" not in b and "16:9" not in b[:40]  # 워터마크 흰 띠(허브 3a940c9): 견본도 지금 틀처럼 — 비율 한 칸 길게 + 끝에 흰 띠 문장
        if wm_ and writer.WHITE not in b:
            r_, b = writer._wm_ratio(b)
            b = writer._with_white(r_ + writer._SNAP_RATIO.sub("", b, count=1) if writer._SNAP_RATIO.match(b) else b, r_, bottom_note="no letters" not in b.lower())  # 그림만 견본은 아래 요소 말 없이(실제 그림만 길과 같게)
        out.append(f"[📸 이미지 #{i}: {'대표' if i == 1 else '섹션'}]")
        out += (["~~~", b, "~~~", ""] if fmt == "fence" else ["Prompt: " + b, ""] if fmt == "prompt" else [b, ""])
    return H + "\n".join(out)


def issues(t, style="info"):
    return writer.image_prompt_issues(t, style) or []


# 1. 지시문 읽기: 화면(app.js imagePrompts)과 같은 규칙 — 울타리·Prompt:·단락·굵은 번호·울타리만, 빈 칸
fmts = {"fence": sec([NAVY, "남색 카드"]), "prompt": sec([NAVY, "남색 카드"], "prompt"), "para": sec([NAVY, "남색 카드"], "para"),
        "bold": H + f"**1. 대표**\n\n{NAVY}\n\n**2. 자동차세**\n\n남색 카드\n", "fenceonly": H + f"~~~\n{NAVY}\n~~~\n\n~~~\n남색 카드\n~~~\n"}
for k, t in fmts.items():
    ok(len(writer.prompt_blocks(t)) == 2, f"지시문 읽기 {k}: 2장")
    ok(any("배색 코드" in x for x in issues(t)), f"남색 지시문 잡기 {k}")
ok(issues(H + "(그림 없음)\n") and "읽지 못함" in issues(H + "(그림 없음)\n")[0], "칸은 있는데 지시문 없음 → 실패로 표시")

# 2. 본보기는 통과, 금지 구절은 오탐 없음, 다른 색·필름·카메라는 잡음
good3 = sec([GOOD, GOOD, GOOD])
ok(issues(good3) == [], "승인 본보기 꼴 통과: " + " · ".join(issues(good3)[:3]))
for extra, want in (("남색 바탕은 쓰지 않음.", False),
                    ("탁상 달력은 그리지 않음.", False), ("풀프레임 DSLR 35mm, 따뜻한 필름 톤(Kodak Portra 400 look), 글자 없음.", True),
                    ("큰 숫자를 약 6도 살짝 기울여 놓음.", False), ("작은 흰 카드 두 장이 대각선으로 살짝 겹쳐 따라옴.", False),
                    ("겨자 띠 '오늘 마감'.", True), ("'긴급' 꼬리표.", True), ("엇갈림·겹침 없이 같은 열에 맞춤.", False),
                    ("겨자 띠와 흰 글씨 '분류'.", True), ("큰 머스터드 숫자 '12. 15.'.", True), ("겨자색 글자로 부제.", True),
                    ("오른쪽 아래 아주 작은 파란 글자 \"cat people\".", True), ("cat people 같은 서명은 넣지 않음.", False)):
    got = issues(sec([GOOD + " " + extra, GOOD, GOOD]))
    ok(bool(got) == want, f"구절 '{extra}' → {'잡아야' if want else '통과해야'} 함 (지금 {got[:2]})")

ok(any("숫자 많은 물건" in x for x in issues(sec([GOOD, GOOD + " 책상 위 탁상 달력, 글자 없음.", GOOD]))), "본문 그림의 탁상 달력 → 잡음(대표 표지는 날짜 표시 달력 허용 · 12/2 본보기)")
for extra in ("남색 그라데이션 바탕 위에.", "글자 없음, navy background, 크게."):  # 본문 그림은 배색 4번(대표는 주제 톤 우선 · IMAGE_CONCEPT 10절)
    ok(bool(issues(sec([GOOD, GOOD + " " + extra, GOOD]))), f"본문 구절 '{extra}' → 잡음")
# 옛 강조색(#C98A12)으로 쓴 지시문은 배색 코드 빠짐으로 실패(새 틀로 다시 씀)
ok(any("배색 코드" in x for x in issues(sec([GOOD.replace("#E2A72A", "#C98A12")] * 3))), "옛 강조색 #C98A12 → 실패")
ok(any("옛 배색" in x for x in issues(sec([GOOD + " 보조 #CFC6AA 가는 선."] * 3))), "옛 배색 값(#CFC6AA 등) → 실패")
# 맛집·여행만 바깥 얇은 흰 테두리 + 네 변 같은 굵기 실선(호규상 11/30), 그 밖의 글은 테두리 금지
TRAVB = "# 성수동 맛집 추천\n\n## 1. 첫 번째 가게\n\n[📸 이미지 #1 삽입 위치: 대표]\n\n"
LEADT = writer._frame_piece("T2 대표 앞") + " The chip reads '3곳'. The title reads '성수동 칼국수 맛집'. The photograph: a photorealistic steaming bowl of knife-cut noodle soup on a wooden table in soft daylight. In the bottom white margin, the short caption '성수동 칼국수 맛집'. " + writer._frame_piece("공통 뒤(모든 꼴)")  # 여행·맛집 대표 = 흰 매트 표지(호규상 12/1)
tp = writer._frame_piece("T2 공통 앞") + " The photograph: a steaming bowl of Korean knife-cut noodle soup seen from above in soft daylight. Caption: '성수동 칼국수'. " + writer._frame_piece("공통 뒤(모든 꼴)")
ok(issues(TRAVB + sec([LEADT, tp, tp]) + TAGS, "essay") == [], "맛집: 흰 테두리(아래만 두껍게)·네 면 그림자·사진만 → 통과 " + str(issues(TRAVB + sec([LEADT, tp, tp]) + TAGS, "essay")[:2]))
tp2 = tp.replace("A very thin soft shadow along the photo edges.", "A shadow on the left and right.")
ok(not any("그림자" in x for x in issues(TRAVB + sec([LEADT, tp2, tp2]) + TAGS, "essay")), "맛집: 그림자 문장 없어도 통과(12/8 그림자 문장 제거)")
tp3 = tp.replace("Inside the photo area there is only the photograph — no text, no labels, no badges, no bands, no graphics.", "Inside the border, the photo with a title card.")
tp5 = tp.replace("The white border reaches the edges of the image.", "Designed as a photograph on a white mat.")
ok(any("한 겹" in x for x in issues(TRAVB + sec([LEADT, tp5, tp5]) + TAGS, "essay")), "맛집: 한 겹 지정 없음(인화지 카드 겹) → 실패")
ok(any("사진만" in x for x in issues(TRAVB + sec([LEADT, tp3, tp3]) + TAGS, "essay")), "맛집: 테두리 안에 글자 카드 → 실패")
# 옛 판(v220) 여행 문장은 켤 때 승인 본보기 비율 문장으로(내용 그대로)
t4 = TRAVB + sec([writer.OLD_T2_V220 + " The photograph: a steaming bowl of Korean knife-cut noodle soup. " + writer._frame_piece("공통 뒤(모든 꼴)")] * 3) + TAGS
s4 = writer.reframe_prompts_offline({"style": "essay", "keyword": "성수동 맛집"}, t4) or ""
ok("of the same thin width on all four sides (about 2% of the width, never more than 3%)" in s4 and "noodle soup" in s4 and issues(t4[:writer.img_section_span(t4)[0]] + s4 + TAGS, "essay") == [], "옛 v220 여행 문장 → 지금 흰 매트 문장(사진 폭 약 97%·안쪽 선 없음)으로, 내용 그대로")
# 흰 매트 안쪽 선·사진 크기(호규상 12/1 "테두리가 왜 2개야?", "왜 저렇게 넓어??", 허브 715e2e7)
ok(any("안쪽 선" in x for x in issues(TRAVB + sec([LEADT, tp + " A hairline light-gray line runs about 1.8% inside the canvas edge.", tp]) + TAGS, "essay")), "흰 매트: 1.8% 안쪽 선·hairline → 실패")
ok(any("얇은 테두리" in x for x in issues(TRAVB + sec([LEADT, tp.replace(" of the same thin width on all four sides (about 2% of the width, never more than 3%)", ""), tp]) + TAGS, "essay")), "흰 매트: 사진 크기 문구 없음 → 실패")
ok(not any(x in writer.image_rules() + "".join(writer.IMG_FORMAT_NOTE.values()) for x in ("아래 8%", "아래만 8%", "아래 6%", "아래 설명 한 줄", "아래만 좀 더 두꺼운", "남색 알약 칩(", "왼쪽 정렬로 작은")), "그림 규칙에 옛 여행 테두리·알약 칩·왼쪽 정렬 고정 문장이 없음(호규상 12/28 \"옛 테두리 문장 지우기\")")
ok(not any("(1:1)]" in open(os.path.join(ROOT, g), encoding="utf-8").read() or "1:1 그림 틀" in open(os.path.join(ROOT, g), encoding="utf-8").read() for g in ("writer_guide.md", "writer_guide_essay.md", "writer_guide_deal.md")), "작가 지침이 모든 그림을 1:1로 못 박지 않음")
ok(writer.NEW_T2_BORDER in writer._frame_piece("T2 공통 앞") and "line" not in writer.NEW_T2_BORDER and "1.8%" not in writer._frame_piece("T2 공통 앞") and "hairline" not in writer._frame_piece("T2 공통 앞"), "T2 공통 앞: 바깥 선·테두리 선 없음, 안쪽 선 구절 0곳")
t9 = TRAVB + sec([LEADT] + [writer.OLD_T2_V219 + " The photograph: a steaming bowl of Korean knife-cut noodle soup. " + writer._frame_piece("공통 뒤(모든 꼴)")] * 2) + TAGS
ok(any("안쪽 선" in x for x in issues(t9, "essay")), "가평 본보기 판(1.8% 선) 초안 → 바꿀 대상")
s9 = writer.reframe_prompts_offline({"style": "essay", "keyword": "성수동 맛집"}, t9) or ""
_i9 = issues(t9[:writer.img_section_span(t9)[0]] + s9 + TAGS, "essay")
ok("of the same thin width on all four sides (about 2% of the width, never more than 3%)" in s9 and "1.8%" not in s9 and "noodle soup" in s9 and _i9 == [], "가평 본보기 판 → AI 없이 새 흰 매트 문장, 내용 그대로 " + str(_i9[:2]))
# 대표(#1)는 모든 포맷에서 맨 위 띠 없음 · 흰 매트는 얇은 테두리 97%·1.5%(호규상 12/1 "대표이미지의 포맷이 언제 위에 차콜 띠를…", "언제부터 … 테두리가 저렇게 두꺼웠어???")
_bandlead = writer._frame_piece("A 공통 앞") + " Title '12월 세금' with a bar chart. Source '자료: 국세청(2026. 12. 1.)'. " + writer._frame_piece("공통 뒤(모든 꼴)")
_bl1 = H + "[📸 이미지 #1: 대표]\n~~~\n" + _bandlead + "\n~~~\n\n" + "".join(f"[📸 이미지 #{k}: 섹션]\n~~~\n{GOOD}\n~~~\n\n" for k in (2, 3))
ok(any("맨 위 전폭 띠" in x for x in writer.image_prompt_issues(_bl1, "info") or []), "대표에 맨 위 띠 → 실패")
ok("full-width mustard band" not in writer._frame_piece("A 대표 앞") and "full-width mustard band" not in writer._frame_piece("G 대표 앞") and "full-width mustard band" in writer._frame_piece("A 공통 앞"), "대표 앞 문장엔 띠 없음, 후속 공통 앞엔 띠 그대로")
_s1 = writer.reframe_prompts_offline({"style": "info", "keyword": "12월 세금"}, BODY + _bl1[len(H):].join([H, ""]) + TAGS) or ""
ok(_s1 and "full-width mustard band" not in writer.prompt_blocks(_s1)[0], "옛 대표(띠 있음) → AI 없이 띠 없는 대표 문장으로")
t10 = TRAVB + sec([LEADT] + [writer.OLD_T2_V233 + " The photograph: a steaming bowl of Korean knife-cut noodle soup. " + writer._frame_piece("공통 뒤(모든 꼴)")] * 2) + TAGS
ok(any("92%" in x or "얇은 테두리" in x for x in issues(t10, "essay")), "v233 판(사진 92%) 초안 → 바꿀 대상")
s10 = writer.reframe_prompts_offline({"style": "essay", "keyword": "성수동 맛집"}, t10) or ""
ok("of the same thin width on all four sides (about 2% of the width, never more than 3%)" in s10 and "about 2% of the width" in s10 and "never more than 3%" in s10
   and "thicker at the bottom" not in s10 and "92%" not in s10 and "noodle soup" in s10, "v233 판 → 얇은 테두리 문장(96%·네 면 같은 2%), 내용 그대로")
t11 = TRAVB + sec([LEADT] + [writer.OLD_T2_V244 + " The photograph: a steaming bowl of Korean knife-cut noodle soup. " + writer._frame_piece("공통 뒤(모든 꼴)")] * 2) + TAGS
ok(any("옛 여백" in x or "얇은 테두리" in x for x in issues(t11, "essay")), "v244 판(아래 6%) 초안 → 바꿀 대상(호규상 12/1 \"아래만 8%로\")")
s11 = writer.reframe_prompts_offline({"style": "essay", "keyword": "성수동 맛집"}, t11) or ""
ok("of the same thin width on all four sides (about 2% of the width, never more than 3%)" in s11 and "about 2% of the width" in s11 and "never more than 3%" in s11
   and "thicker at the bottom" not in s11 and "about 6% of the height" not in s11 and "noodle soup" in s11, "v244 판 → 네 면 같은 2% 문장(96% 그대로), 내용 그대로")
# 대표 문구·칩(호규상 12/1 "제목이 저게 뭐야": 남이 쓴 잘린 제목 '…동해의'·순번 '01'이 대표에 들어감)
_cut = LEADT.replace("The chip reads '3곳'. The title reads '성수동 칼국수 맛집'.", "The chip reads '01'. The title reads '북적임은 두고 떠나는 동해의'.")
_ci = issues(TRAVB + sec([_cut, tp, tp]) + TAGS, "essay")
ok(any("조사로 끝남" in x for x in _ci) and any("순번" in x for x in _ci), "대표 문구가 조사로 끝남·칩이 순번 → 실패 " + str(_ci[:2]))
# 설명 줄 = 아래 흰 띠 정가운데(호규상 12/1 "바깥 테두리쪽에 더 붙어 있다", 허브 05f3ee4): 옛 '가운데'만 문장은 실패, 옛 판은 새 문장으로
_old_mid = writer.OLD_T2_V237 + " The photograph: a steaming bowl of Korean knife-cut noodle soup. " + writer._frame_piece("공통 뒤(모든 꼴)")
ok(any("설명 줄" in x or "얇은 테두리" in x for x in issues(TRAVB + sec([LEADT, _old_mid, _old_mid]) + TAGS, "essay")), "옛 흰 매트(아래 설명 줄) → 바꿀 대상")
_mid = writer.reframe_prompts_offline({"style": "essay", "keyword": "성수동 맛집"}, TRAVB + sec([LEADT, _old_mid, _old_mid]) + TAGS) or ""
ok(all("same thin width on all four sides" in b and "short caption" not in b for b in writer.prompt_blocks(_mid)) and "noodle soup" in _mid, "v237 판 흰 매트·대표 → 네 면 같은 2%·그림 속 설명 줄 없음, 내용 그대로(호규상 12/17)")
# 대표 = 제목 문구 + 핵심 컨셉 + 실사 큰 몫, 본문 금액·단계·카드·칩·출처 없음(호규상 12/1 마운자로 글 대표 "너무 텍스트 위주의 부적절한 대표 이미지", 허브 38f811e)
_it = writer.txt_to_markdown(open(os.path.join(ROOT, "dev", "sample_gemini_info_cover.md"), encoding="utf-8").read(), keyword="에너지캐시백 신청 방법")
_ii = issues(_it, "info")
ok(not any("글자 덩어리" in x or "금액·단계" in x for x in _ii), "정보 대표는 핵심 정보 한 덩어리 허용(본문 내용 검사 없음 · IMAGE_CONCEPT 10절)")
_is = writer.reframe_prompts_offline({"style": "info", "keyword": "에너지캐시백 신청 방법"}, _it) or ""
_i1 = writer.prompt_blocks(_is)[0]
ok(_is and not [x for x in issues(_is, "info") if x.startswith("#1")] and "자료:" not in _i1 and "100원" not in _i1 and "A real photograph of" in _i1, "AI 없이 옮겨 담기: 정보 대표 = 제목 문구 + 실사 사진, 금액·출처 없음")
# 그림 자리: Gemini가 지시문을 본문 끝에 몰아 쓴 글 → 소제목 아래로 나눔(호규상 12/1 "이미지도 다 하단에 몰아넣고 뭐지?", 허브)
_dump = open(os.path.join(ROOT, "dev", "sample_gemini_travel_dump.md"), encoding="utf-8").read()
ok(writer.img_spot_issues(writer.ensure_img_section(_dump)[0]), "끝에 몰린 그림 자리 → 검사가 잡음 " + str(writer.img_spot_issues(writer.ensure_img_section(_dump)[0])))
_dt = writer.txt_to_markdown(_dump, keyword="강원 고성 가볼만한 곳")
_db = _dt[:_dt.find("■ 참고")]
_order = re.findall(r"^## (?:\d+\. )?(.+)$|^\[📸 이미지 #(\d+) 삽입 위치: ([^\]]+)\]", _db, re.M)
_seq = [("H:" + a_) if a_ else f"#{b_}" for a_, b_, c_ in _order]
ok(not writer.img_spot_issues(_dt) and _seq == ["#1", "H:통일전망대", "#2", "H:화진포", "#3", "H:송지호", "#4", "H:마무리"] and len(writer.prompt_blocks(_dt)) == 4,
   "가져오기: #1 도입 뒤, #2~ 이름 맞는 소제목 아래 " + " ".join(_seq))
# 원고 가져오기 네 견본(v245, 허브 설계 19dfc7d): 그림 자리 소제목마다 · 포맷 꼴 · 사실 빠짐 0 · 대표 규칙(FORMATS)
import tempfile
def _heads_have_spot(t):
    s_, e_ = writer._body_bounds(t); ls = t[s_:e_].split("\n"); hs = [i for i, x in enumerate(ls) if re.match(r"^##\s", x) and not writer._END_HEAD.match(x)]
    return all(any(writer._SPOT_LINE.match(ls[j]) for j in range(h + 1, (hs[k + 1] if k + 1 < len(hs) else len(ls)))) for k, h in enumerate(hs))
for _f, _kw, _st in (("sample_gemini_travel_dump.md", "강원 고성 가볼만한 곳", "essay"), ("sample_gemini_info_cover.md", "에너지캐시백 신청 방법", "info"), ("sample_chatgpt_us_stock.md", "미국 배당 ETF", "info")):
    _raw = open(os.path.join(ROOT, "dev", _f), encoding="utf-8").read()
    _md, _inf = writer.import_pipeline(_raw, keyword=_kw)
    _pv = writer.import_preview(_raw, keyword=_kw, item={"style": _st})
    _full = _pv["text"]
    _miss, _new = writer.compare_facts(writer.extract_facts(writer.txt_to_markdown(_raw, keyword=_kw, spread=False)), _full)
    ok(not writer.img_spot_issues(_full) and _heads_have_spot(_full) and _inf["heads"] >= 2, f"가져오기 {_f}: 소제목마다 그림 자리 " + " ".join(("#%d" % x["n"]) if x["kind"] == "img" else "H" for x in _inf["order"]))
    ok(not _miss, f"가져오기 {_f}: 원문 유지 경로 사실 빠짐 0 (빠짐 {_miss[:5]})")
    ok(not _pv["formats"]["lead"], f"가져오기 {_f}: 대표 규칙(FORMATS) 맞음 {_pv['formats']['lead'][:2]}")
    ok(re.search(r"(?m)^\[본문 시작\]", _full) and re.search(r"(?m)^■ 추천 제목", _full), f"가져오기 {_f}: 플래너 초안 꼴")
_us = writer.import_preview(open(os.path.join(ROOT, "dev", "sample_chatgpt_us_stock.md"), encoding="utf-8").read(), keyword="미국 배당 ETF")
ok(_us["kind"] == "ChatGPT 꼴" and _us["heads"] == 5 and "SCHD" in _us["facts"] and "0.35%" in _us["facts"], "ChatGPT 꼴 소제목(###·**마무리**)·표·사실 목록 읽기")
_po = open(os.path.join(ROOT, "dev", "sample_prompts_only.md"), encoding="utf-8").read()
ok(writer.is_prompts_only(_po) and not writer.is_prompts_only(_dump), "지시문만 붙여 넣기 판정")
_st0 = writer.Store(tempfile.mkdtemp()); _r0 = writer.save_draft(_st0, {}, {"keyword": "고성", "style": "essay"}, [], writer.txt_to_markdown(_dump, keyword="고성"), "manual", "x", None)
_o0 = writer.replace_img_section(_st0, _r0["id"], _po); writer.conform_img_format(_st0, _r0["id"]); _t0 = _st0.get(_r0["id"])["text"]
ok(len(writer.prompt_blocks(_t0)) == 4 and not writer.img_spot_issues(_t0) and "Hwajinpo" in _t0 and all(x.startswith("#4 본문 내용 없음") for x in writer.draft_img_issues(_st0.get(_r0["id"]), _t0)), "지시문만 → 열린 초안 그림 지시문 칸 교체·틀 맞춤(모자란 번호 채움)")
_tt = "[본문 시작]\n\n도입.\n\n[📸 이미지 #1 삽입 위치: 대표 이미지]\n\n## 핵심만 먼저 보기\n\n요약.\n\n## 1. 가\n\n문단.\n\n## 2. 나\n\n문단.\n\n## 자주 묻는 질문\n\nQ.\n\n---\n\n■ Gemini 이미지 프롬프트 (1장)\n\n[📸 이미지 #1: 대표 (1:1)]\n~~~\nA photo.\n~~~\n"
_tf = writer.fill_heading_spots(_tt)
ok(re.findall(r"삽입 위치: ([^\]]+)", _tf) == ["대표 이미지", "가", "나"] and len(writer.prompt_blocks(_tf)) == 3, "AI가 다시 짠 뒤 새 소제목에도 그림 자리(요약·질문 칸 제외) " + str(re.findall(r"삽입 위치: ([^\]]+)", _tf)))
# 자동 그림 포맷은 키워드·제목으로만(본문 '카페·음식점' 낱말로 여행·맛집이 되지 않음 · 12/1 「소상공인 AI 도우미」)
_sb = "[블로그 포스팅 기획]\n■ 메인 키워드: 소상공인 AI 도우미\n■ 추천 제목\n1. 소상공인 AI 도우미 12월 2일 무료 개시, 지원금 조회부터 상권분석까지 2가지 핵심 기능\n\n[본문 시작]\n\n카페·음식점 사장님도 매장 카운터에서 씁니다.\n"
ok(not writer.is_travel_fmt(_sb) and writer.is_travel_fmt(_dump), "자동 포맷: 본문 낱말(카페·음식점)로 여행·맛집 안 됨, 키워드·제목(가볼만한 곳)으로만")
# 본문 그림이 본문 내용을 싣는지(새 초안부터): 소제목 이름뿐인 틀 문장은 실패
_bd = _sb + "\n## 1. 지원금 조회\n\n사업자번호로 받을 수 있는 지원금 12종을 찾아 줍니다.\n\n[📸 이미지 #2 삽입 위치: 지원금 조회]\n\n## 2. 상권분석\n\n반경 500m 유동 인구를 보여 줍니다.\n\n---\n\n■ Gemini 이미지 프롬프트\n\n[📸 이미지 #1: 대표]\n~~~\nA photo.\n~~~\n\n"
_thin = _bd + "[📸 이미지 #2: 그림]\n~~~\nA photorealistic view of a shop counter, with the caption '매장 이용 모습'.\n~~~\n"
_rich = _bd + "[📸 이미지 #2: 그림]\n~~~\nA card titled '지원금 조회' with the number '12종' in Bold.\n~~~\n"
_new = {"style": "info", "created_at": "2026-12-01T18:00:00+09:00"}
ok(any("본문 내용 없음" in x for x in (writer.draft_img_issues(_new, _thin) or [])) and not any("본문 내용 없음" in x for x in (writer.draft_img_issues(_new, _rich) or [])), "본문 그림: 본문 소제목·숫자와 겹치는 글자가 없으면 실패, 있으면 통과")
ok(not any("본문 내용 없음" in x for x in (writer.draft_img_issues({**_new, "created_at": "2026-12-01T16:00:00+09:00"}, _thin) or [])), "이미 만든 초안은 이 검사로 저절로 다시 쓰지 않음")
# '자동' 포맷도 AI에 늘 알림: 소상공인(본문에 '동네 카페')은 정보 안내, 고성은 여행 안내 · 정보 글의 흰 매트 대표는 실패(12/1 「소상공인 AI 도우미」 대표가 흰 매트 표지로 나옴)
_note_s = writer.img_format_note("", "소상공인 AI 도우미 소상공인 AI 도우미 12월 2일 무료 개시, 지원금 조회부터 상권분석까지", "info")
_note_t = writer.img_format_note("", "강원 고성 가볼만한 곳", "essay")
ok("정보" in _note_s.split("\n")[0] and "자동 판정" in _note_s and "여행·맛집" in _note_t.split("\n")[0], "자동 포맷도 안내: " + _note_s.split("\n")[0][:40] + " / " + _note_t.split("\n")[0][:40])
_req = writer.draft_request({"keyword": "소상공인 AI 도우미", "style": "info", "brief": {"titles": ["소상공인 AI 도우미 12월 2일 무료 개시"]}, "metrics": {}, "src": {}}, {}, __import__("datetime").date(2026, 12, 1))
ok("그림 포맷 = 정보(키워드·제목으로 자동 판정" in _req, "초안 요청문에 자동 판정 포맷(정보)이 들어감")
_t2lead = _sb + "\n## 1. 지원금 조회\n\n문단.\n\n---\n\n■ Gemini 이미지 프롬프트\n\n[📸 이미지 #1: 대표]\n~~~\n" + writer._frame_piece("T2 대표 앞") + " The chip reads '무료'. The title reads '소상공인 AI 도우미'. The photograph: a neighborhood cafe counter.\n~~~\n"
ok(any("흰 매트 꼴이 정보" in x for x in (writer.draft_img_issues(_new, _t2lead) or [])), "정보 글에 여행·맛집 흰 매트 대표가 섞이면 실패(새 초안)")
_dx = writer.docx_to_text(writer.build_docx(writer.txt_to_markdown(_dump, keyword="고성"), "고성"))
ok("## " in _dx or "통일전망대" in _dx, "Word(.docx) 원고 읽기")
_gt = writer.txt_to_markdown(open(os.path.join(ROOT, "dev", "sample_gemini_travel_end.md"), encoding="utf-8").read(), keyword="강원 고성 가볼만한 곳")
_gs = writer.reframe_prompts_offline({"style": "essay", "keyword": "강원 고성 가볼만한 곳"}, _gt) or ""
_g1 = writer.prompt_blocks(_gs)[0]
ok("The title reads '강원 고성 가볼만한 곳 6곳'" in _g1 and re.search(r"The area label reads '[^']*· 6곳'", _g1) and "The chip reads" not in _g1, "AI 없이 옮겨 담기: 대표 문구 = 글 제목 쉼표 앞 첫 마디 통째로, 꼬리말 = 주제 · 제목 속 숫자+단위(B안, 호규상 12/10) " + _g1[_g1.find("The area label"):_g1.find("The area label") + 90])
# 띄어쓰기를 무시하고 여행·맛집 판정(호규상 예 '가평 가볼만한 곳')
ok(all(writer.is_travel_fmt(k) for k in ("가평 가볼 만한 곳", "가평 가 볼 만한 곳", "가평 가볼만한 곳", "서울 갈 만한 곳", "부산 볼거리", "성수 핫플", "홍대 데이트 코스", "성수 카페")) and not writer.is_travel_fmt("12월 세금 마감"), "여행·맛집 판정: 띄어쓰기 무시")
# 새로 쓰는 지시문이 한국어 위주면 실패(저장된 옛 초안 검사에는 걸지 않음)
KO = "정사각형 그림, 배색 #FFFFFF #E2A72A. 가운데에 사실적인 계량기 그림을 크게 두고 그 아래 한 줄 설명을 둡니다. 서명은 넣지 않음."
ok(any("한국어 위주" in x for x in writer.image_prompt_issues(sec([KO] * 3, wm=False), "info", None, lang=True) or []), "새 지시문 한국어 위주 → 실패")
ok(not any("한국어 위주" in x for x in writer.image_prompt_issues(sec([KO] * 3), "info") or []), "저장된 옛 초안 검사엔 언어 검사 안 함")
# 대표 그림 스타일 '가로 일러스트 지도'(호규상 11/30 "넣어"): #1은 16:9·일러스트·제목 글자만 보고, 후속은 그대로
MAP = "Wide horizontal illustration, 16:9 (1920×1080). A cheerful hand-drawn illustrated travel map of Gapyeong with labels '아침고요수목원', '자라섬'. At the top center, the large title '가평 가볼만한 곳' with the key phrase '5곳' in a round badge."
ok(not writer.image_prompt_issues(TRAVB + sec([writer._lead_white(MAP), tp, tp]) + TAGS, "essay", None, lead_style="map"), "대표 가로 일러스트 지도(+아래 흰 띠, 12/22) + 후속 흰 매트 → 통과")
ok(any("흰 띠" in x for x in writer.image_prompt_issues(TRAVB + sec([MAP, tp, tp]) + TAGS, "essay", None, lead_style="map") or []), "여행 지도 대표에 아래 흰 띠 없음 → 실패(호규상 12/22 워터마크)")
ok(any("가로 일러스트 지도" in x for x in writer.image_prompt_issues(TRAVB + sec([tp, tp, tp]) + TAGS, "essay", None, lead_style="map") or []), "가로 일러스트 지도를 골랐는데 대표가 아니면 실패")
ok("가로 일러스트 지도" in writer.draft_request({"keyword": "가평 가볼만한 곳", "lead_style": "map"}, {}, __import__("datetime").date(2026, 11, 30)), "요청문에 가로 일러스트 지도 지시")
# 이미지 포맷 선택이 키워드 판단보다 먼저(호규상 11/30 "이미지 포맷 → 여행/맛집/정보")
ok(any("사진만" in x for x in writer.image_prompt_issues(sec([GOOD] * 3), "info", "travel") or []), "포맷 '여행·맛집'을 고르면 정보 글 키워드여도 여행 기준")
ok(not writer.image_prompt_issues(TRAVB + sec([GOOD] * 3) + TAGS, "essay", "info"), "포맷 '정보'를 고르면 맛집 키워드여도 정보 기준")
ok(any("테두리" in x for x in issues(sec([GOOD + " 바깥에 흰 테두리(그림 폭의 1.5%).", GOOD, GOOD]))), "정보글 흰 테두리 → 실패")
# 맛집·여행은 견본 구성 고정: 띠·카드 구성(정보 글 꼴)이 섞이면 실패(호규상 "진짜 여러가지 한다")
ok(any("사진만" in x for x in issues(TRAVB + sec([LEADT, GOOD, GOOD]) + TAGS, "essay")), "맛집·여행 후속에 정보 글 꼴(띠·카드) → 실패")
ok(any("#1 대표" in x for x in issues(TRAVB + sec([tp, tp, tp]) + TAGS, "essay")), "맛집·여행 대표가 사진만 → 실패(표지로)")
# 구분색(호규상 11/30 "다른 계열의 색상(옅은 푸른색 등)으로 변별력"): 옅은 푸른 면·선은 통과, 바탕 전체를 푸른색으로는 실패
ok(not issues(sec([GOOD + " 세금 칸은 겨자 면, 지원금 칸은 옅은 푸른 #D6E7F5 면, 구분선은 #3F78B0.", GOOD, GOOD])), "옅은 푸른 구분색 면·선 → 통과")
ok(any("배색 4번 밖" in x for x in issues(sec([GOOD, GOOD + " 전체 푸른 바탕.", GOOD]))), "본문 그림 바탕 전체를 푸른색 → 실패")
ok(any("너무 굵은" in x for x in issues(sec([GOOD.replace("Bold 차콜", "아주 굵은 차콜")] * 3))), "'아주 굵게' → 실패")
ok(any("너무 굵은" in x for x in issues(sec([GOOD.replace("Noto Sans KR", "Pretendard")] * 3))), "옛 서체 Pretendard → 실패")
ok(not issues(sec([GOOD + " 옆에 black stone pot 사진 삽화.", GOOD, GOOD])), "색 낱말 black은 굵기로 잡지 않음")
# 레이아웃은 검사하지 않음(허브 4c70f57 "구성 방식은 통일하지 않는다"): 카드 구조·같은 크기·배치를 강제하지 않음
ok(not issues(sec([GOOD.replace("가운데 정렬 아주 큰 굵은 차콜 제목", "왼쪽 위 굵은 차콜 제목"), GOOD, GOOD])), "레이아웃이 달라도 통과")
# 글자뿐인 그림은 실패(그림 내용 0절 "큰 글자 몇 줄로 갈음하면 촌스럽고")
txt_only = writer._frame_piece("공통 앞(모든 그림)") + " 가운데 아주 큰 굵은 차콜 제목 '12월 세금 마감'과 그 아래 차콜 글씨 '3건'. " + writer._frame_piece("공통 뒤(모든 꼴)")
ok(any("시각 요소 없음" in x for x in issues(sec([txt_only, GOOD, GOOD]))), "글자뿐인 그림 → 실패")
# cat people이 들어간 v201~v208 판 지시문(그 밖엔 규칙에 맞음)도 이제 실패 → AI 없이 옮겨 담으면 서명 문장만 빠지고 새 공통 뒤로
OLDBACK = '오른쪽 아래 모서리에서 그림 폭 4%만큼 띄워 아주 작은 파란 Pretendard 글자 "cat people"(#2F6FE4), 글자 높이는 그림 높이의 약 2%로 그림에서 가장 작은 글자, 보통 굵기, 고양이 그림 없음. 로고·실존 인물·적지 않은 숫자는 넣지 않음.'
catd = BODY + sec([GOOD.replace("서명·로고·워터마크 글자, 실존 인물, 본문에 없는 숫자는 넣지 않음.", OLDBACK).replace("#FFFFFF", "#FBF8F2").replace("#F3F4F6", "#ECE5D3")] * 3) + TAGS  # v201~v208 판은 미색 바탕이었음
ok(any("cat people" in x for x in issues(catd)), "cat people 넣은 옛 지시문 → 실패")
csec = writer.reframe_prompts_offline({"style": "info", "keyword": "에너지캐시백"}, catd) or ""
ok("cat people" not in csec and "계량기" in csec and issues(catd[:writer.img_section_span(catd)[0]] + csec + TAGS) == [], "옮겨 담기: cat people 문장만 빠지고 내용 그대로")
ok("#FFFFFF" in csec and not re.search(r"#FBF8F2|#FEFDFA|#ECE5D3", csec), "옮겨 담기: 미색 바탕·베이지 칸 → 순백·옅은 회색(호규상 11/30 13:45 '배색 화이트로')")

# 3. AI 없이 새 틀로 옮겨 담기: 결과가 검사를 통과하고 본문·태그는 그대로
old = BODY + sec([NAVY, "Same instant-film style, navy background #111D35.", "Same instant-film style, navy background #111D35."], "prompt") + TAGS
new_sec = writer.reframe_prompts_offline({"style": "info", "keyword": "12월 세금 납부 마감"}, old)
a, b = writer.img_section_span(old)
new = old[:a] + (new_sec or "") + "\n\n" + old[b:].lstrip("\n")
ok(bool(new_sec) and issues(new) == [], "옮겨 담은 지시문 통과: " + " · ".join(issues(new)[:3]))
ok(new.startswith(old[:a]) and new.rstrip().endswith(TAGS.strip()), "옮겨 담기: 본문·태그 그대로")
ok("종합부동산세 납부 기간" in (new_sec or ""), "옮겨 담기: 글자 없는 그림은 본문 소제목을 제목으로")
# 새 틀 문장은 갖췄는데 옛 사진 구절(DSLR·필름 색감·영어 실사 꼬리)만 남은 지시문: 그 구절만 빼고 장면은 그대로(v202에서 한글 장면이 통째로 빠진 실수)
T2 = writer._frame_piece("T2 공통 앞") + (" 틀 안은 풀프레임 DSLR(Sony A7R V, 24-70mm)로 실제 찍은 여행 사진, 장소는 동궁과 월지(Donggung Palace and Wolji Pond, Gyeongju). "
     "연못가 전각이 노란 조명을 받아 수면에 비치는 장면이 틀의 절반 넘게 가장 크게 차지함, 따뜻한 필름 색감(Kodak Portra 400 look). 틀 아래 한 줄 왼쪽에 아주 굵은 차콜 제목 '겨울 경주'. "
     "Photorealistic photo, not an illustration, not a 3D render, not CGI. ") + writer._frame_piece("공통 뒤(모든 꼴)")
trav = "# 겨울 경주 여행 코스\n\n## 1. 동궁과 월지\n\n[📸 이미지 #1 삽입 위치: 대표]\n\n" + sec([T2, T2, T2]) + TAGS
tsec = writer.reframe_prompts_offline({"style": "essay", "keyword": "겨울 경주 여행 코스"}, trav) or ""
ok("동궁과 월지" in tsec and "노란 조명" in tsec, "옛 구절만 빼기: 장면 그대로")
ok(not re.search(r"DSLR|Sony|Kodak|필름|Photorealistic|not CGI", tsec), "옛 구절만 빼기: DSLR·필름·영어 실사 문장 없음")
ok(issues(trav[:writer.img_section_span(trav)[0]] + tsec + TAGS, "essay") == [], "옛 구절만 빼기: 검사 통과")
# 글자 없는 옛 본문 그림: 그 소제목 아래 표 행을 카드로
tbl = BODY.replace("## 2. 종합부동산세 납부 기간\n\n본문.", "## 2. 종합부동산세 납부 기간\n\n| 구분 | 기간 |\n| --- | --- |\n| 종부세 | 12. 15.(화)까지 |\n| 분납 | 2027. 6. 15.까지 |")
tsec2 = writer.reframe_prompts_offline({"style": "info", "keyword": "12월 세금"}, tbl + sec([NAVY, "navy card", "navy card"], "prompt") + TAGS) or ""
ok("종부세 | 12. 15.(화)까지" in tsec2, "글자 없는 그림: 본문 표 행을 카드로")

# 4. 저장된 초안: 상태(바꾸는 중 → 바꿈 → 되돌림), 되돌린 판은 다시 안 바꿈, 화면에 그림 검사 줄 없음
s = writer.Store(tempfile.mkdtemp())
s.add({"id": "x", "keyword": "2026년 12월 돈 일정", "title": "2026년 12월 돈 일정", "status": "초안", "style": "info",
       "check": {"items": [{"name": "그림 지시문: 배색", "ok": False}, {"name": "기획", "ok": True}], "total": 2, "passed": 1, "ok": False}}, old)
ok(s.get("x")["img_state"] == "pending" and s.img_redo_ids() == ["x"], "옛 초안 → 바꾸는 중")
ok(not any(i["name"].startswith("그림 지시문") for i in s.index()[0]["check"]["items"]) and s.index()[0]["check"]["total"] == 1, "저장된 검사의 그림 줄 감춤")
ok(not writer.reframe_offline_and_save(s, "x") and s.get("x")["text"] == old and s.img_redo_ids() == ["x"], "정보 옛 초안: AI 없이 다시 짓지 않음(장면 그대로) → AI 다시 쓰기 대기(허브 12/2)")
s.add({"id": "x", "keyword": "2026년 12월 돈 일정", "title": "2026년 12월 돈 일정", "status": "초안", "style": "info", "img_format": "travel"}, old)
ok(writer.reframe_offline_and_save(s, "x") and s.get("x")["img_state"] == "" and s.img_redo_ids() == [], "여행 옛 초안: 옮겨 담아 저장 → 정상")
s.undo("x")
ok(s.get("x")["img_state"] == "" and s.img_redo_ids() == [], "되돌린 초안은 다시 바꾸지 않고 그대로 보임")
ok(s.get("x")["text"] == writer.snap_frames(old, s.get("x")), "되돌리면 원래 글 그대로(저장 때 틀 맞춤만)")

# 5. '돈 일정': 검사가 본문까지 보고, 저장된 글감·제목을 바로잡음
ok(writer.coined_left("## 소제목\n이번 주 돈 일정을 정리합니다.") == ["돈 일정"], "'돈 일정' 본문도 잡기")
ok(s.fix_coined_all() == 1 and s.index()[0]["keyword"] == "2026년 12월 세금 일정" and s.index()[0]["title"] == "2026년 12월 세금 납부·지원금 신청 마감", "저장된 초안: 키워드는 검색어로, 제목은 바른 말로")
s2 = writer.Store(tempfile.mkdtemp())
s2.add({"id": "k", "keyword": "2026년 12월 세금 납부·지원금 신청 마감", "title": "t", "status": "초안", "style": "info"},
       "■ 기획\n■ 메인 키워드: 2026년 12월 돈 일정\n- 서브 키워드: 돈 일정 총정리, 12월 돈 일정\n# 2026년 12월 돈 일정 한눈에\n\n본문 돈 일정 그대로\n")
s2.fix_coined_all()
tx = s2.get("k")["text"]
ok(s2.index()[0]["keyword"] == "2026년 12월 세금 일정", "v202~v204가 키워드 자리에 넣은 제목용 말도 검색어로")
ok("■ 메인 키워드: 2026년 12월 세금 일정" in tx and "- 서브 키워드: 세금 일정 총정리, 12월 세금 일정" in tx and "# 2026년 12월 세금 납부·지원금 신청 마감 한눈에" in tx, "기획 칸 메인·서브 키워드 줄과 제목 줄 바로잡기")

# 6. 원천: 작가 지침 세 개·요청문에 옛 그림 문장 없음, 모든 요청문에 배색 4번·그림 틀·그림 내용, cat people 없음
OLDRX = r"teal (?:background|gradient)|Kodak|Portra|golden hour|DSLR|Photorealistic photo, not|모자이크|사진 연출 레시피|instant|Polaroid|디오라마|아래 줄 왼쪽 cat people|아직 정하지 않음"
for f in ("writer_guide.md", "writer_guide_essay.md", "writer_guide_deal.md", "daily_plan_guide.md"):
    hits = re.findall(OLDRX, open(os.path.join(ROOT, f), encoding="utf-8").read(), re.I)
    ok(not hits, f"{f} 옛 그림 문장 0 (지금 {sorted(set(hits))})")
st = writer.Store(tempfile.mkdtemp())
for style in ("info", "essay", "deal", "culture"):
    sp = writer.system_prompt(st.guide(style), "", True, style)
    ok(all(x in sp for x in ("#FFFFFF", "#E2A72A", "#2B2B2B", "#F3F4F6", "#D6E7F5", "구분색", "Noto Sans KR", "그림 틀 (고정", "그림 내용 (고정", "썸네일", "PPT")) and not re.search(OLDRX + r"|#C98A12|#F4EFE0|#CFC6AA|Pretendard", sp, re.I), f"요청문 {style}: 그림 틀 + 그림 내용")
    ok(not re.search(r'"cat people"\(|글자 "cat people"', sp), f"요청문 {style}: cat people 넣으라는 문장 없음")

# 틀/내용 나눔: 허브 rules/IMAGE_FRAME.md(틀)·IMAGE_CONCEPT.md(내용)과 같은 핵심 값(허브 rulecheck 대조 낱말)
ok(all(x in writer.image_frame() for x in ("#FFFFFF", "#2B2B2B", "#E2A72A", "#F3F4F6", "정사각 1080×1080", "3:2(1620×1080)", "4:5(1080×1350)", "Noto Sans KR", "너비의 약 10%", "자료:", "차콜")) and not re.search(r"#C98A12|#F4EFE0|#CFC6AA|Pretendard", writer.image_frame()), "IMAGE_FRAME: 고정 규격(밝은 판 배색·Noto Sans KR·슬림 띠 너비 10%·출처)")
ok(all(x in writer.image_concept() for x in ("대표 이미지", "후속 이미지", "썸네일", "확인한 값만", "강제하지 않", "PPT")) and "#FFFFFF" not in re.sub(r"(?m)^  BASE: `.*`$", "", writer.image_concept()), "IMAGE_CONCEPT: 구성·내용(배색 값 없음 · naver blog BASE 사본 줄만 예외, 값은 그림 틀과 같음)")
_bl = [l for l in writer.image_concept().splitlines() if l.startswith("  BASE: `")]
# 2026-12-17 호규상 지적 넷: ① 맨 위 띠 색(워드프레스 청록 제거 → 밝은 겨자 #F4C430 + 어두운 차콜 #1F1A0E) ② 띠 두께 슬림, 너비의 약 10%(px 없이 비율로) ③ 3~4행은 콤팩트 가로 3:2 ④ 자료 줄 아래 6~8% 여백·초선명 글자
_wp = writer.image_rules("wp")
ok("#F4C430" in _wp and "#1F1A0E" in _wp and "teal #1F7A8C for the full-width top band" not in _wp, "워드프레스 본문 띠 = 밝은 겨자 #F4C430 바탕 + 어두운 차콜 #1F1A0E 글자(청록 띠 없음)")
ok("bright mustard #F4C430" in writer.image_rules() and "#E2A72A for the full-width top band" not in writer.image_rules() and "teal #1F7A8C for the full-width top band" not in writer.image_rules("wp"), "네이버·워드프레스 본문 띠 = 같은 밝은 겨자 #F4C430·#1F1A0E 글자(호규상 12/17 \"네이버 블로그 글에도 반영\")")
ok(all(x in writer.image_frame() for x in ("너비의 약 10%", "6~8%", "3~4행", "고대비", "초선명")), "그림 틀: 슬림 띠 너비 10%·자료 줄 아래 6~8%·3~4행 콤팩트·초선명 글자")
for _b in ("A 공통 앞", "G 공통 앞"):
    _p = writer._frame_piece(_b)
    ok(all(x in _p for x in ("slim full-width mustard band in bright mustard #F4C430, about 10% of the image width", "at least 6–8% of the image width completely empty below the source line", "crisp, flat and razor-sharp")), f"{_b}: 띠 너비 6.5%·하단 여백 6~8%·초선명 문장")
for _b in ("A 공통 앞", "G 공통 앞"):
    _p = writer._frame_piece(_b); _o = _p.replace(writer.COMPARE_PICS, "")
    ok(_p.endswith(writer.COMPARE_PICS) and _o != _p, f"{_b}: 비교하는 것마다 그림, 높이는 막대 대신 실제 비율 그림(호규상 12/30)")
    ok("draw no bars at all" in _p and "drawn to true scale" in _p, f"{_b}: 높이·크기 비교에 막대 없음")
    _o1 = _p.replace(writer.COMPARE_PICS, writer._COMPARE_V1)
    for _a, _n in writer.OLD_STYLE_MAP:
        _o1 = re.sub(_a, lambda m, n=_n: n, _o1)
    ok(_o1.count(writer.COMPARE_PICS) == 1 and writer._COMPARE_V1 not in _o1, f"{_b}: 12/30 오전 판 문장도 새 문장으로")
    for _a, _n in writer.OLD_STYLE_MAP:
        _o = re.sub(_a, lambda m, n=_n: n, _o)
    ok(_o.count(writer.COMPARE_PICS) == 1, f"{_b}: 옛 틀 문장에도 비교 그림 문장이 한 번만 들어감")
ok("wide 3:2 layout" in writer._frame_piece("A 공통 앞"), "A 공통 앞: 3~4행은 가로 3:2 콤팩트")
# 여행·맛집 흰 매트(2026-12-17 호규상 "좌, 우, 상 테두리는 너무 두꺼워"): 위좌우 얇고 균일 2%(3% 넘지 않게)·사진 96%·아래 8%(10% 넘지 않게)·아래 설명 한 줄
for _n in ("T2 공통 앞", "T2 대표 앞"):
    _t2 = writer._frame_piece(_n)
    ok(all(x in _t2 for x in ("about 96% of the image width", "of the same thin width on all four sides (about 2% of the width, never more than 3%)",
                             )) and "short caption" not in _t2 and "thicker at the bottom" not in _t2, f"{_n}: 흰 테두리 네 면 같은 2%·사진 96%·그림 속 설명 줄 없음(호규상 12/17)")
ok(writer.NEW_T2_BORDER in writer._frame_piece("T2 공통 앞"), "NEW_T2_BORDER = 새 흰 테두리 문장")
_js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
ok("photo: 0.96, side: 0.02, bottom: 0.02" in _js, "app.js 흰 테두리 다시 붙이기 = 사진 96%·네 면 2%")
ok("너비의 약 10%의 슬림 띠" in writer.image_frame() and "120px" not in writer.image_frame() and "6~8% 이상 빈 여백" in writer.image_frame(), "띠·여백 지시는 px가 아니라 비율(%)로 적음")

ok(len(_bl) == 1 and all(h in _bl[0] for h in ("#FFFFFF", "#2B2B2B", "#E2A72A", "#1F4E79", "#1F7A8C", "#FFF4D6", "#C8C8C8", "about 10% of the image width")) and "about 11%" not in _bl[0], "BASE 사본: 배색이 그림 틀과 같고 띠는 슬림, 너비의 약 10%(호규상 12/17)")

# 붙여넣기 창은 '직접 붙여넣기' 방식에서만(자동 작성 모드에서 실패·미설치로 빠지지 않게 · 허브 2026-11-30)
js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
calls = [l.strip() for l in js.split("\n") if "openManual(" in l and "function openManual" not in l]
ok(len(calls) == 1 and 'provider === "manual"' in calls[0], "붙여넣기 창을 여는 곳은 '직접 붙여넣기' 한 곳뿐 (지금 %d곳)" % len(calls))
ok("대신 붙여넣기 방식으로 만들까요" not in js, "실패했을 때 붙여넣기로 넘기지 않음")

# 대기열: 뒤에서 도는 옛 그림 지시문 작업은 사람이 누른 작업에 비켜서고, 같은 초안이라도 종류가 다르면 합치지 않음(허브 2026-11-30 재현)
os.environ["KEYWORD_PLANNER_DATA"] = tempfile.mkdtemp()
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("kp_app_test", os.path.join(ROOT, "app.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
app._dq_wake.set = lambda: None  # 작업자 스레드 없이 대기열만 본다
app._writer.CANCEL.clear()
j_bg = app.enqueue_draft({"imgframe": True, "target_id": "d1", "keyword": "옛 초안"}, auto=True)
with app._dq_lock:
    app.DRAFT_Q["current"] = app.DRAFT_Q["queue"].pop(0)
j_img = app.enqueue_draft({"imgframe": True, "target_id": "d2", "keyword": "다른 초안"})
j_redo = app.enqueue_draft({"keyword": "옛 초안", "target_id": "d1"})
ok(j_redo > 0 and j_redo != j_bg, "같은 초안의 뒤 그림 작업과 '처음부터 다시 쓰기'를 합치지 않음")
ok(app._writer.CANCEL.is_set() and app.DRAFT_Q["current"].get("yield"), "사람이 작업을 넣으면 뒤 그림 작업은 비켜섬")
st = app.draft_status()
ok([q["job"] for q in st["queue"]] == [j_img, j_redo] and st["current"] is None, "대기 표시: 사람이 누른 그림 작업은 보이고 뒤 작업만 숨김")
app._writer.CANCEL.clear()
# 연 초안 당기기: 뒤 작업 d0이 도는 중에 대기열 맨 뒤 d3을 열면 바로 다음(앞에 1편), 대기 정보·숨긴 뒤 작업 수
with app._dq_lock:
    app.DRAFT_Q["queue"].clear()
    app.DRAFT_Q["current"] = {"job": 900, "item": {"imgframe": True, "target_id": "d0", "keyword": "d0"}, "auto": True, "keyword": "d0"}
for k in ("d1", "d2", "d3"):
    app.enqueue_draft({"imgframe": True, "target_id": k, "keyword": k}, auto=True)
ok(app.img_wait("d3")["ahead"] == 3, "열기 전: d3 앞에 3편")
app.prioritize_img("d3")
ok(app.img_wait("d3")["ahead"] == 1 and app.draft_status()["bg"] == 4, "연 초안은 바로 다음 차례(앞에 1편), 상태에 숨긴 뒤 작업 수")
ok(app.img_redo_soon({"status": "초안", "created_at": "2026-10-01T09:00:00"}) and not app.img_redo_soon({"status": "발행 완료", "created_at": "2026-10-01T09:00:00"}), "켤 때 자동 대상: 발행 전 초안, 발행 끝난 지난 초안은 열 때")

# 영어 지시문 검사 낱말(2026-11-30 이그노벨상 초안: 'pale blue accents'를 배색 밖 색으로, '3D object'를 글자뿐으로 잘못 봄)
EN = GOOD.split("배색 4번")[0] + " Color palette (fixed): near-white background #FFFFFF, mustard #E2A72A as filled shapes. "
pb = writer.image_prompt_issues(sec([EN + "Four soft 3D rendered objects on beige cards, mustard and pale blue accents alternating between objects."] * 3), "info") or []
ok(not any("배색 4번 밖" in x for x in pb), "옅은 푸른 강조(pale blue accents) → 배색 밖으로 보지 않음 " + str(pb[:2]))
ok(not any("시각 요소" in x for x in pb), "영어 '3D rendered objects' → 시각 요소로 봄 " + str(pb[:2]))
ok(any("배색 4번 밖" in x for x in writer.image_prompt_issues(sec([EN + "A photo of a desk on a blue background."] * 3), "info") or []), "blue background(바탕 전체 파랑) → 여전히 실패")
ok(any("시각 요소" in x for x in writer.image_prompt_issues(sec([EN + "Only the title text '안내' in large letters."] * 3), "info") or []), "글자뿐인 영어 지시문 → 여전히 실패")

# 원격 규칙(rules.json): 프로그램보다 새 판만 쓰고, 모양이 틀리면 쓰지 않음(호규상 11/30 "글을 쓸 때마다 업데이트할 수는 없어")
snap = writer.rules_snapshot()
keep = {k: getattr(writer, k) for k in writer.REMOTE_RULE_KEYS}
ok(not writer.apply_rules(dict(snap)), "원격 판이 프로그램 판과 같으면 쓰지 않음")
ok(not writer.apply_rules(dict(snap, rules_ver="2026-01-01-01")), "원격 판이 옛것이면 쓰지 않음")
ok(not writer.apply_rules(dict(snap, rules_ver="2099-01-01-01", IMAGE_FRAME="깨진 판")), "원격 규칙 모양이 틀리면 쓰지 않음")
newer = dict(snap, rules_ver="2099-01-01-01", PALETTE=dict(snap["PALETTE"], accent="#E2A72B"))
ok(writer.apply_rules(newer) and writer.PALETTE["accent"] == "#E2A72B" and "#E2A72B" in writer.image_frame(), "원격 판이 새것이면 배색·그림 틀에 바로 반영")
for k, v in keep.items():
    setattr(writer, k, v)
writer.REMOTE["rules_ver"] = writer.RULES_VER
ok(writer.PALETTE["accent"] == "#E2A72A", "시험 뒤 원래 규칙으로 되돌림")

# 읽을거리형 '여행 추천 글' 판정: 기획의 '■ 추천 제목' 머리말 때문에 모든 글을 추천 글로 보던 것(2026-11-30)
_ES = lambda kw, t1, n: (f"[블로그 포스팅 기획]\n■ 메인 키워드: {kw}\n■ 추천 제목\n1. {t1}\n2. 둘\n3. 셋\n\n---\n\n[본문 시작]\n\n"
                         + "".join(f"## {i}. 소제목\n\n본문 {i}.\n\n[📸 이미지 #{i} 삽입 위치: 그림]\n\n" for i in range(1, n + 1)) + "## 마무리\n\n끝.\n")
_it = lambda kw, t1, n: {x["name"].split(" (")[0]: x["ok"] for x in writer.check_draft(_ES(kw, t1, n), "essay", False)["items"]}
ok(_it("2026 이그노벨상", "2026 이그노벨상 수상 연구 10가지", 4).get("소제목 3~6개"), "여행 아닌 읽을거리형: 소제목 4개 → 통과")
ok(not _it("가평 가볼만한 곳", "가평 가볼만한 곳 5곳", 4).get("소제목 3~6개"), "여행 추천 글: 소제목 4개 → 여전히 5~6개 요구")

# 붙여 넣기 칸(v224): 지수 요청문이면 INDEX MASTER로, 아니면 '다른 섹션 요청문·원고'로 감쌈 · 검색 데이터를 모아도 고른 옵션 유지
import datetime as _dt
_rq = lambda it: writer.draft_request({"keyword": "가평 가볼만한 곳", **it}, {}, _dt.date(2026, 11, 30))
ok("다른 섹션이 넘긴 요청문·원고" in _rq({"index_request": "가평 원고 본문"}) and "INDEX MASTER 요청문" not in _rq({"index_request": "가평 원고 본문"}), "붙여 넣은 원고 → 다른 섹션 원고로 감쌈")
ok("INDEX MASTER 요청문" in _rq({"index_request": "[메인 키워드] 2026 이그노벨상", "topic": "지수"}), "카테고리 지수 → INDEX MASTER 요청문으로 감쌈")
import app as _app  # noqa: E402
ok({"img_format", "lead_style", "index_request", "style"} <= set(_app.ENRICH_KEEP), "키워드만 받은 글: 검색 데이터 모아도 이미지 포맷·대표 그림·붙여 넣은 글 유지")

# 본문.txt + 이미지프롬프트.txt 가져오기(다음 기능 판 · 허브 11/30): 번호 짧은 줄 → 소제목, (여기에 그림 N) → 그림 자리, 표 그대로, 글 종류는 내용으로
_B = "도입 문단입니다.\n\n(여기에 그림 1)\n\n| 가 | 나 |\n| :--- | :--- |\n| 1 | 2 |\n\n1. 첫 소제목\n\n본문입니다.\n\n이런 분께: 누구에게나.\n\n(여기에 그림 2)\n\n2. 둘째 소제목\n\n1. 이건 문장입니다.\n\n마무리\n\n끝입니다.\n"
_P = "[📸 이미지 #1: 대표 이미지 · G (1:1)]\n~~~\nA\n~~~\n\n[📸 이미지 #2: 둘째 그림 (1:1)]\n~~~\nB\n~~~\n"
_m = writer.txt_to_markdown(_B, _P, "제목입니다", "#a #b #c #d #e #f #g #h #i #j", "키워드")
ok(re.findall(r"(?m)^## .+", writer.body_part(_m)) == ["## 1. 첫 소제목", "## 2. 둘째 소제목", "## 마무리"], "txt: 번호 짧은 줄만 소제목(문장 끝 줄은 그대로) " + str(re.findall(r"(?m)^## .+", _m)))
ok("[📸 이미지 #2 삽입 위치: 둘째 그림]" in _m and len(writer.prompt_blocks(_m)) == 2, "txt: 그림 자리 번호를 프롬프트와 맞춤")
ok("| 1 | 2 |" in _m and writer.plan_ok(_m), "txt: 표 그대로 · 가져온 원고 기획(제목 1개) 인정")
ok(writer.txt_to_markdown(_B + "\n\n" + _P, keyword="키워드").count("~~~") == 4, "txt: 본문과 프롬프트를 이어 붙여도 나눠 읽음")
ok(writer.style_from_text(_m, "2026 이그노벨상") == "essay" and writer.style_from_text("✔ 핵심만 먼저 보기\n■ 목차\n자주 묻는 질문", "x") == "info", "글 종류: 키워드가 아니라 글 꼴로 판정")
ok(not writer.plan_ok("■ 메인 키워드: x\n■ 추천 제목\n1. 하나\n"), "AI 초안은 여전히 추천 제목 3개 요구")
ok("[📸 이미지 #1 삽입 위치: 대표 이미지]" in _m, "txt: 그림 자리 이름에서 꼴·비율 표시 뺌")
_tt = writer.text_tables_to_md("문장, 쉼표가 있는 문장입니다.\n\n분야\t연구\n화학\t젖\n\n가,나,다\n1,2,3\n4,5,6\n\n| 가 | 나 |\n| 1 | 2 |")
ok(len(re.findall(r"(?m)^\|( :--- \|)+$", _tt)) == 3 and "| 4 | 5 | 6 |" in _tt and "문장, 쉼표가 있는 문장입니다." in _tt, "글자 표(탭·쉼표·구분줄 없는 세로줄) → 표, 문장 속 쉼표는 그대로")

# 품질 문장: 3D 렌더·스튜디오 조명(v215~v226) → 보고서 슬라이드(호규상 11/30 "괴물 같은 이미지", 허브 IMAGE_CONCEPT 7절)
_NEWQ = "Style: production-quality, a polished professional report slide"
ok(_NEWQ in writer.image_frame() and "studio lighting" not in writer.image_frame() and "3D rendered" not in writer.image_frame(), "그림 틀: 새 품질 문장, 3D 렌더·스튜디오 조명 0곳")
_oldp = writer._frame_piece("A 공통 앞").replace([n_ for o_, n_ in writer.OLD_STYLE_MAP if o_ == re.escape(writer.OLD_QUALITY_R03)][0], writer.OLD_QUALITY_V215) + " Below the band, a clean bar chart of three values on white cards with source text '자료: 한국전력(2026. 11. 30.)'. " + writer._frame_piece("공통 뒤(모든 꼴)")
_od = BODY + sec([_oldp] * 3) + TAGS
ok(any("옛 품질 문장" in x for x in issues(_od)), "옛 품질 문장(3D 렌더) 초안 → 바꿀 대상")
_os = writer.reframe_prompts_offline({"style": "info", "keyword": "에너지캐시백"}, _od) or ""
ok(_NEWQ in _os and "studio lighting" not in _os and "bar chart" in _os, "옛 품질 문장 → AI 없이 새 문장, 내용 그대로")
_r3 = BODY + sec([_oldp.replace(writer.OLD_QUALITY_V215, writer.OLD_QUALITY_R03)] * 3) + TAGS
_r3s = writer.reframe_prompts_offline({"style": "info", "keyword": "에너지캐시백"}, _r3) or ""
ok(_NEWQ in _r3s and "no 3D objects" not in _r3s and "bar chart" in _r3s, "규칙판 03 문장(3D 금지) → 04 문장(2D·3D는 필요할 때만)")
ok("2D or 3D graphics only where the content needs them" in writer.image_frame() and "without excessive detail" in writer.image_frame() and "rich and three-dimensional" not in writer.image_frame(), "그림 틀: 규칙판 04 문장")

# 깔끔한 큰 시각 요소 하나(허브 cb346a3 '깔끔함이 먼저다'): 격자·원그래프·막대도 시각 요소
_g = writer._frame_piece("A 공통 앞") + " Below the band, the short title '98년 중 66년 상승' and one large grid of 98 squares with 66 filled in mustard, label attached; source '자료: S&P(2026. 11. 30.)'. " + writer._frame_piece("공통 뒤(모든 꼴)")
ok(not any("시각 요소" in x for x in writer.image_prompt_issues(sec([_g] * 3), "info", None, lang=True) or []), "큰 격자 하나 → 시각 요소로 봄")

# 카드 머리띠(진한 파랑·청록) 흰 글자는 허용, 겨자 위 흰 글자만 금지(허브 a3a12e2 기준 품질)
_c = writer._frame_piece("A 공통 앞").replace("[분류] · [주제]", "일상 정보 · 세금") + " Below the band, three equal rounded white cards in one row, each with a deep blue #1F4E79 header strip with white text and a white line icon, a small bar chart and a box in #FFF4D6; source '자료: 한국거래소(2026. 11. 30.)'. " + writer._frame_piece("공통 뒤(모든 꼴)")
ok(not writer.image_prompt_issues(sec([_c] * 3), "info", None, lang=True), "진한 파랑 머리띠 흰 글자 → 통과 " + str(writer.image_prompt_issues(sec([_c] * 3), "info", None, lang=True)[:1]))
ok(any("흰 글자" in x for x in writer.image_prompt_issues(sec([_c.replace("deep blue #1F4E79 header strip with white text", "mustard header strip with white text")] * 3), "info", None, lang=True) or []), "겨자 머리띠 흰 글자 → 여전히 실패")
# 흐림 낱말(호규상 12/17 Gemini 글 참고 "필요한 것만 취해"): 장면에 cinematic·bokeh·얕은 심도 → 걸림, 'no blur, no bokeh'처럼 막는 말·틀 문장은 안 걸림
_bl = writer.image_prompt_issues(sec([_c.replace("Below the band,", "Below the band, a cinematic misty photo with shallow depth of field and soft bokeh;")] * 3), "info", None, lang=True) or []
ok(any("흐림 낱말" in x and "cinematic" in x and "bokeh" in x for x in _bl), "장면에 흐림 낱말(cinematic·misty·shallow depth·bokeh) → 걸림 " + str([x for x in _bl if "흐림" in x][:1]))
ok(not any("흐림 낱말" in x for x in writer.image_prompt_issues(sec([_c.replace("Below the band,", "Below the band, a sharp photo with no blur, no bokeh, no blurred background and no soft focus or glow;")] * 3), "info", None, lang=True) or []), "막는 말(no blur·no bokeh·no soft focus) → 안 걸림")
ok(all(not writer.BLUR_WORDS.findall(writer.BLUR_NEG.sub(" ", writer._frame_piece(k))) for k in ("공통 앞", "A 공통 앞", "G 공통 앞", "A 대표 앞", "G 대표 앞", "T2 공통 앞", "T2 대표 앞")), "틀 문장에는 흐림 낱말 0곳")
ok(all("sharp focus from front to back" in writer._frame_piece(k) and "soft background" not in writer._frame_piece(k) and "real depth" not in writer._frame_piece(k) for k in ("A 대표 앞", "G 대표 앞", "T2 공통 앞", "T2 대표 앞")), "사진 문장 = 앞뒤 선명한 초점·배경 흐림 없음(real depth·soft background 0곳)")

# 남색: 카드 머리띠 같은 부분 면은 통과, 그림 바탕 전체만 실패(허브 a3a12e2)
_KO = GOOD + " 카드 머리띠는 남색 면에 흰 그림 기호."
ok(not any("배색 4번 밖" in x for x in issues(sec([_KO] * 3))), "남색 면(카드 머리띠) → 통과")
ok(any("배색 4번 밖" in x for x in issues(sec([GOOD + " 남색 바탕 전체."] * 3))), "남색 바탕 → 여전히 실패")

# Gemini 글 꼴(본문 중간에 대략적인 그림 지시문, 그림 칸 없음 · 호규상 11/30 '이미지 프롬프트 전체 새로 쓰기' 오류)
_gm = open(os.path.join(ROOT, "dev", "sample_gemini_inline.md"), encoding="utf-8").read()
_gc = writer.txt_to_markdown(_gm, keyword="미국 주식 주문 방법")
_gb = writer.body_part(_gc)
ok(len(re.findall(r"\[📸 이미지 #\d+ 삽입 위치", _gb)) == 4 and len(writer.prompt_blocks(_gc)) == 4 and not re.search(r"A clean financial|Prompt:|이미지 프롬프트:", _gb), "가져오기: 본문 속 지시문 4개 → 그림 자리 4·칸 4, 본문에 지시문 안 남음")
ok("| 시장가 | 바로 |" in _gb and _gc.rstrip().splitlines()[-1].startswith("#미국주식"), "가져오기: 표·태그(맨 끝) 그대로")
_ns = re.sub(r"\n\n(이미지: [^\n]+|A clean financial[^\n]+|\[이미지 프롬프트:[^\n]+|Prompt:[^\n]+)", "", _gm)
_nt, _ = writer.ensure_img_section(_ns, add_spots=True)
ok(re.findall(r"이미지 #(\d+) 삽입 위치: ([^\]]*)", writer.body_part(_nt)) == [("1", "대표 이미지"), ("2", "시장가 주문"), ("3", "지정가 주문"), ("4", "조건부 주문")] and writer.img_section_span(_nt), "칸·자리 없는 초안: 도입 뒤 대표 + 소제목마다 자리(마무리 빼고)와 칸")
ok(writer.ensure_img_section(_gc)[0] == _gc, "칸이 이미 있으면 그대로")

# 대표 '일러스트 코스'(허브 IMAGE_CONCEPT 8절): 16:9·일러스트·일차 칸, 장소가 아닌 이름표는 실패, #2부터는 흰 매트 그대로
_CO = ("Wide horizontal illustration, 16:9 (1920×1080), warm hand-drawn travel illustration. Left half: the large title '제주 2박 3일 코스' with key words in mustard, subtitle '동쪽에서 서쪽으로', two travellers and Jeju landscape. "
       "Right half: day panels '1일차' '성산일출봉' '섭지코지', '2일차' '우도', '3일차' '협재해수욕장' '한림공원', tip '꿀팁: 우도는 배 시간 확인'.")
ok(not writer.image_prompt_issues(TRAVB + sec([writer._lead_white(_CO), tp, tp]) + TAGS, "essay", None, lead_style="course"), "일러스트 코스 대표 + 흰 매트 후속 → 통과 " + str(writer.image_prompt_issues(TRAVB + sec([writer._lead_white(_CO), tp, tp]) + TAGS, "essay", None, lead_style="course")[:2]))
ok(any("장소가 아닌 이름표" in x for x in writer.image_prompt_issues(TRAVB + sec([_CO.replace("'섭지코지'", "'걷는 사람'").replace("'우도'", "'등대'"), tp, tp]) + TAGS, "essay", None, lead_style="course") or []), "일러스트 코스: '걷는 사람'·'등대' 이름표 → 실패")
ok(any("일러스트 코스" in x for x in writer.image_prompt_issues(TRAVB + sec([tp, tp, tp]) + TAGS, "essay", None, lead_style="course") or []), "일러스트 코스를 골랐는데 대표가 아니면 실패")
ok(writer.course_recommended("제주 2박 3일 여행 코스") and writer.course_recommended("1일차 성산") and not writer.course_recommended("가평 가볼만한 곳 5곳"), "일차·박/일 → 추천 표시")
ok("일러스트 코스" in writer.draft_request({"keyword": "제주 2박 3일", "lead_style": "course"}, {}, __import__("datetime").date(2026, 11, 30)), "요청문에 일러스트 코스 지시")

# '그림만' 포맷(허브 IMAGE_CONCEPT 9절): 띠·배색·서체·출처를 요구하지 않고 글자 금지 문구·글자 없음·톤 통일을 봄
_PN = " No text, no letters, no numbers, no logos, no watermark. No glass or chrome pedestals, no glow or lens flare, no cartoon scenes, no clip art, no decorative gimmicks, no real people's faces, no real brands."
_P1 = "Square 1:1 image (1080×1080). A photorealistic photograph of a smartphone on a clean white desk showing a stock trading screen, soft morning window light, shallow depth of field, the phone centered in the frame." + _PN
_P2 = "Wide 3:2 image (1620×1080). A photorealistic photograph of a hand pressing a large buy button on a tablet, bright clean tone, calm office background softly blurred." + _PN
ok(writer.image_prompt_issues(sec([_P1, _P2, _P2]), "info", "pure", lang=True) == [], "그림만: 장면·글자 금지 문구 → 통과 " + str(writer.image_prompt_issues(sec([_P1, _P2, _P2]), "info", "pure", lang=True)[:2]))
ok(any("글자 금지 문구" in x for x in writer.image_prompt_issues(sec([_P1.replace(_PN, ""), _P2, _P2]), "info", "pure") or []), "그림만: 글자 금지 문구 빠짐 → 실패")
ok(any("글자·띠" in x for x in writer.image_prompt_issues(sec([_P1 + " At the top, the title '주문 유형'.", _P2, _P2]), "info", "pure") or []), "그림만: 그림 속 한글 글자 → 실패")
ok(any("섞임" in x for x in writer.image_prompt_issues(sec([_P1, _P2.replace("A photorealistic photograph of", "A clean editorial illustration of"), _P2]), "info", "pure") or []), "그림만: 실사·일러스트 섞임 → 실패")
ok(writer.reframe_prompts_offline({"style": "info", "img_format": "pure"}, BODY + sec([_P1, _P2, _P2]) + TAGS) is None, "그림만: AI 없이 틀로 옮겨 담지 않음")
ok("그림만" in writer.draft_request({"keyword": "미국 주식 주문", "img_format": "pure"}, {}, __import__("datetime").date(2026, 12, 1)), "요청문에 그림만 지시")

# Gemini 꼴 여행 글(지시문이 끝에 모인 것·본문 사이에 섞인 것): 가져오면 그 글의 포맷 틀로 옮겨 담음 — #1 표지, #2부터 흰 매트(호규상 12/1 고성 초안)
for _nm in ("sample_gemini_travel_end.md", "sample_gemini_travel_inline.md"):
    _st = writer.Store(tempfile.mkdtemp())
    _tx = writer.txt_to_markdown(open(os.path.join(ROOT, "dev", _nm), encoding="utf-8").read(), keyword="강원 고성 가볼만한 곳")
    _rc = writer.save_draft(_st, {}, {"keyword": "강원 고성 가볼만한 곳", "style": "essay"}, [], _tx, "manual", "원고 가져오기", None)
    _had = bool(writer.draft_img_issues(_st.get(_rc["id"]), _st.get(_rc["id"])["text"]))
    _ok = writer.reframe_offline_and_save(_st, _rc["id"])
    _bl = writer.prompt_blocks(_st.get(_rc["id"])["text"])
    ok(_had and _ok and len(_bl) == 4 and "only the photograph" not in _bl[0] and all("only the photograph" in b and "white border reaches the edges" in b for b in _bl[1:])
       and not writer.draft_img_issues(_st.get(_rc["id"]), _st.get(_rc["id"])["text"]) and "sand bar" in _bl[1], f"{_nm}: 가져오면 #1 표지·#2부터 흰 매트(only the photograph), 장면 그대로, 검사 0건")
    _hd = writer._prompt_heads(_st.get(_rc["id"])["text"])
    ok(_bl[1].startswith("Square 1:1 image (1080×1080). Layout rule: the bottom 33%") and "(3:2)" in _hd[1] and _bl[2].startswith("Tall 2:3 image (1080×1620). Layout rule: the bottom 17%") and "(4:5)" in _hd[2], f"{_nm}: 옛 지시문 비율 이어받음(#2 3:2·#3 4:5 → Gemini용 한 칸 길게 + 아래 흰 띠, 12/22) " + str([b[:28] for b in _bl[:3]]))

# 밖에서 쓴 그림 지시문이 들어오는 다섯 길 — 모두 writer.conform_img_format 하나로 그 글 포맷 틀(여행·맛집: #2부터 흰 매트·옛 비율)로(호규상 12/1 "항상 … 여행 프롬프트 방식으로 변형")
_GE = open(os.path.join(ROOT, "dev", "sample_gemini_travel_end.md"), encoding="utf-8").read()
_GSEC = _GE[_GE.index("■ Gemini 이미지 프롬프트"):_GE.index("■ 네이버 블로그")].rstrip().rstrip("-").rstrip()
_GBODY = _GE[:_GE.index("■ Gemini 이미지 프롬프트")].rstrip().rstrip("-").rstrip()
_GTAG = _GE[_GE.index("■ 네이버 블로그"):]
PATH_HEADS = {}
def _path(name, make):
    st = writer.Store(tempfile.mkdtemp()); did = make(st); writer.conform_img_format(st, did)
    t = st.get(did)["text"]; bl = writer.prompt_blocks(t)
    PATH_HEADS[name] = bl[1][:60] if len(bl) > 1 else ""
    ok(len(bl) == 4 and all("only the photograph" in b and "white border reaches the edges" in b and b.rstrip().endswith(writer.WHITE) for b in bl[1:]) and bl[1].startswith("Square 1:1 image (1080×1080). Layout rule") and bl[2].startswith("Tall 2:3 image (1080×1620). Layout rule")
       and not writer.draft_img_issues(st.get(did), t), f"들어오는 길 '{name}': #2부터 흰 매트·비율 유지·검사 0건 " + str([b[:24] for b in bl[:3]]))
_sv = lambda st, txt, **kw: writer.save_draft(st, {}, {"keyword": "강원 고성 가볼만한 곳", "style": "essay", **kw}, [], txt, "manual", "시험", None)["id"]
_path("1 원고 가져오기(파일·zip)", lambda st: _sv(st, writer.txt_to_markdown(_GE, keyword="강원 고성 가볼만한 곳")))
_path("2 붙여 넣어 쓰기(작성 뒤 저장)", lambda st: _sv(st, _GE))
_path("3 TXT + 이미지프롬프트", lambda st: _sv(st, writer.txt_to_markdown(_GBODY.split("[본문 시작]")[1] + "\n\n" + _GTAG, _GSEC, "강원 고성 가볼만한 곳 6곳", "", "강원 고성 가볼만한 곳")))
def _edit(st):
    did = _sv(st, writer.txt_to_markdown(_GBODY + "\n\n---\n\n" + _GTAG, keyword="강원 고성 가볼만한 곳"))
    t = st.get(did)["text"]; sp = writer.img_section_span(t)
    st.update(did, text=(t[:sp[0]] + _GSEC + "\n\n" + t[sp[1]:]) if sp else (t.replace("■ 네이버 블로그", _GSEC + "\n\n---\n\n■ 네이버 블로그", 1)))
    return did
_path("4 초안 편집(지시문 칸 통째로)", _edit)
def _revise(st):
    did = _sv(st, writer.txt_to_markdown(_GBODY + "\n\n---\n\n" + _GTAG, keyword="강원 고성 가볼만한 곳"))
    return writer.save_draft(st, {}, {"keyword": "강원 고성 가볼만한 곳", "style": "essay", "target_id": did}, [], _GE, "manual", "부분 수정", None)["id"]
_path("5 부분 수정(새 지시문)", _revise)
import inspect as _insp  # 앱의 네 저장 자리(가져오기·zip·편집 저장·작성/부분 수정 작업)가 모두 같은 함수를 부르는지
ok(open(os.path.join(ROOT, "app.py"), encoding="utf-8").read().count("_writer.conform_img_format(WRITER") == 5, "밖에서 들어온 글 저장 자리 다섯 곳(가져오기·지시문만 넣기·zip·편집 저장·다시 짠 뒤 그림 자리)만 conform_img_format — 우리 AI가 쓴 초안은 옮겨 담기로 덮지 않음(12/1 소상공인 AI 도우미)")

# 포맷 고정표 대조(허브 rules/FORMATS.md 8d125eb · 호규상 12/1 "자꾸 뭐가 꼬여서 이상하게 바뀌어가"): 포맷마다 대표·본문 머리 문장의 필수 낱말·금지 요소
_FP = writer._frame_piece
FORMAT_TABLE = [
    ("정보·읽을거리·할인", _FP("A 대표 앞"), ["Wide 16:9 image", "Tone:", "attention-grabbing phrase", "contemporary editorial cover", "Place the type freely", "do not default to a text block in the upper-left corner", "Flat, clean letters", "never cut off", "exactly as written in the body", "central square"], ["small tag", "full-width mustard band about", "small mustard badge", "scene frame", "Square 1:1", "clean outline", "dense and energetic", "video thumbnail"],
                          _FP("A 공통 앞"), ["full-width mustard band", "#FFFFFF"], ["small tag"]),
    ("여행·맛집", _FP("T2 대표 앞"), ["white border reaches the edges", "of the same thin width on all four sides (about 2% of the width, never more than 3%)", "contemporary editorial cover", "Place the type freely", "do not default to a text block in the upper-left corner", "never cut off or truncated", "condenses the whole post title", "central square"], ["thicker at the bottom", "short caption", "small tag", "full-width mustard band about", "hairline", "1.8%", "92%", "deep navy pill", "Left-aligned magazine layout", "starting about 7% of the image width"],
                 _FP("T2 공통 앞"), ["white border reaches the edges", "only the photograph", "of the same thin width on all four sides (about 2% of the width, never more than 3%)", "Nothing is written on the white border"], ["thicker at the bottom", "short caption", "four outer edges", "shadow", "hairline", "1.8%", "92%", "small tag", "98%", "about 1% of the width", "about 6% of the height"]),
    ("문화·컨셉", _FP("G 대표 앞"), ["Wide 16:9 image", "Tone:", "attention-grabbing phrase", "contemporary editorial cover", "Place the type freely", "never cut off"], ["small tag", "full-width mustard band about", "small mustard badge", "Square 1:1", "clean outline", "dense and energetic"],
                 _FP("G 공통 앞"), ["full-width mustard band", "scene frame"], ["small tag"]),
    ("그림만", writer.IMG_FORMAT_NOTE["pure"], ["No text, no letters, no numbers, no logos, no watermark"], ["Noto Sans KR(", "띠를 넣"], writer.IMG_FORMAT_NOTE["pure"], ["No text, no letters"], []),
    ("일러스트 코스", writer.LEAD_STYLE_NOTE["course"], ["16:9", "1일차", "맨 위 전폭 띠(겨자·차콜)는 넣지 않습니다"], ["small tag"], _FP("T2 공통 앞"), ["only the photograph"], []),
]
FORMAT_ROWS = []
for _nm, _ld, _lneed, _lban, _bd, _bneed, _bban in FORMAT_TABLE:
    _l_ok = all(x in _ld for x in _lneed) and not any(x in _ld for x in _lban)
    _b_ok = all(x in _bd for x in _bneed) and not any(x in _bd for x in _bban)
    FORMAT_ROWS.append((_nm, _l_ok, _b_ok))
    ok(_l_ok and _b_ok, f"포맷 고정표 대조 '{_nm}': 대표 필수 {[x for x in _lneed if x not in _ld]} 금지 {[x for x in _lban if x in _ld]} / 본문 필수 {[x for x in _bneed if x not in _bd]} 금지 {[x for x in _bban if x in _bd]}")

# v257(허브 e6f0f56·3a5946b, 호규상 12/1 "취소, 고성 때 방식 그대로" · "매트 바깥 그림자 문장 빼기"): 흰 매트 한 겹 그대로, 매트 바깥 그림자 문장만 뺌
_SH = "shadow along its four outer edges"
ok(_SH not in writer._frame_piece("T2 공통 앞") and _SH not in writer._frame_piece("T2 대표 앞") and "shadow" not in writer._frame_piece("T2 공통 앞"), "v257·v302: T2 두 조각에 그림자 문장 없음(12/8 3겹 원인 제거)")
ok(all(x in writer._frame_piece("T2 공통 앞") for x in (writer.NEW_T2_BORDER,)) and "full-bleed" not in writer.IMAGE_FRAME, "흰 테두리 = 짧은 문장(네 면 같은 2%·그림 속 설명 없음, 호규상 12/17), full-bleed 없음")
_old_lead = writer.OLD_T2_V255
ok(any("매트 바깥 그림자" in x for x in writer.image_prompt_issues(sec([_old_lead + " Inside the photo area, Hwajinpo lagoon. In the bottom white margin, the short caption '화진포'.", writer._frame_piece("T2 공통 앞") + " Inside the photo area, a pine beach. In the bottom white margin, the short caption '송지호'."]), "essay", "travel")), "v257: 매트 바깥 그림자 문장(옛 v255) → 실패")
# 모든 길: Store 저장(add·update·overwrite) 한 곳에서 고정 틀 문장이 글자 그대로 맨 앞 + 부딪히는 말 빠짐
_bad_t2 = _old_lead + " Inside the photo area, the Hwajinpo lagoon on a white card with a soft drop shadow and a margin of about 10%, photorealistic. In the bottom white margin, the short caption '화진포 호수'."
_tv = BODY + "■ Gemini 이미지 프롬프트\n\n" + "".join(f"[📸 이미지 #{k}: 화진포 · T2 (1:1)]\n~~~\n{_bad_t2}\n~~~\n\n" for k in (1, 2, 3)) + TAGS
def _snapped(t, front_first, front_rest):
    bl = writer.prompt_blocks(t)
    _in = lambda b, f: b.startswith(writer.RATIO_FRONT["4:5"] + ". Layout rule: the bottom 20%") and ("Within that top part, " + f.split(", ", 1)[1]) in b and b.rstrip().endswith(writer.WHITE)  # 여행도 Gemini용 아래 흰 띠(12/22)
    return bl and _in(bl[0], front_first) and all(_in(b, front_rest) for b in bl[1:]) and not any(re.search(r"white card|drop shadow|about 10%|" + _SH, b) for b in bl) and not any("화진포 호수" in b for b in bl) and t.count("- 사진 설명: 화진포 호수") == 3  # 설명 줄은 머리 '- 사진 설명:'으로(호규상 12/17)
_ss = writer.Store(tempfile.mkdtemp())
_ra = writer.save_draft(_ss, {}, {"keyword": "강원 고성 가볼만한 곳", "style": "essay", "img_format": "travel"}, [], _tv, "manual", "x", None)
ok(_snapped(_ss.get(_ra["id"])["text"], writer._frame_piece("T2 대표 앞"), writer._frame_piece("T2 공통 앞")), "모든 길 ① 새 초안 저장(AI 첫 초안·가져오기): 틀 문장 글자 그대로·카드·그림자·여백 숫자 빠짐")
_ss.update(_ra["id"], text=_tv)
ok(_snapped(_ss.get(_ra["id"])["text"], writer._frame_piece("T2 대표 앞"), writer._frame_piece("T2 공통 앞")), "모든 길 ② 편집 저장(update)")
_ss.overwrite(_ra["id"], _tv)
ok(_snapped(_ss.get(_ra["id"])["text"], writer._frame_piece("T2 대표 앞"), writer._frame_piece("T2 공통 앞")), "모든 길 ③ 다시 쓰기·전체 새로 쓰기·옮겨 담기(overwrite)")
# 소상공인: 정보 글에 여행 흰 매트 대표가 들어와도 저장 때 정보 틀(A 대표 앞·A 공통 앞)로
_rs = writer.save_draft(_ss, {}, {"keyword": "소상공인 AI 도우미", "style": "info"}, [], _tv.replace("강원 고성", "소상공인"), "manual", "x", None)
_bs = writer.prompt_blocks(_ss.get(_rs["id"])["text"])
ok(_bs[0].startswith(writer.RATIO_FRONT["4:5"]) and all(writer.WHITE in b for b in _bs) and any("섞임" in x for x in writer.draft_img_issues(_ss.get(_rs["id"]), _ss.get(_rs["id"])["text"])), "소상공인(정보·자동): 여행 흰 매트 지시문은 끼우지 않고 그대로(비율·흰 띠만) → 검사가 '섞임'으로 잡아 AI 다시 쓰기")
# v256(취소된 사진만 꼴)으로 바뀐 초안 → 흰 매트로 되돌림(RULES_VER)
import importlib.util as _iu
_sp = _iu.spec_from_file_location("w256", "/tmp/claude-0/-home-user/3f464d88-7cd4-5942-873d-a0d672998ef2/scratchpad/v256keep/writer256.py")
if os.path.exists(_sp.origin):
    _w6 = _iu.module_from_spec(_sp); _sp.loader.exec_module(_w6)
    _g = writer.txt_to_markdown(open(os.path.join(ROOT, "dev", "sample_gemini_travel_dump.md"), encoding="utf-8").read(), keyword="강원 고성 가볼만한 곳")
    _n6 = _w6.reframe_prompts_offline({"style": "essay", "keyword": "강원 고성 가볼만한 곳"}, _g); _sp6 = writer.img_section_span(_g)
    _t6 = _g[:_sp6[0]] + _n6 + "\n\n" + _g[_sp6[1]:].lstrip("\n")
    _s6 = writer.Store(tempfile.mkdtemp()); _r6 = _s6.add({"id": "d256", "keyword": "강원 고성 가볼만한 곳", "style": "essay", "created_at": "2026-12-01T17:00:00+09:00"}, _t6)
    writer.conform_img_format(_s6, "d256"); _b6 = writer.prompt_blocks(_s6.get("d256")["text"])
    ok("full-bleed" in _n6 and _b6 and all("white border reaches the edges" in b and "full-bleed" not in b and _SH not in b for b in _b6) and not writer.draft_img_issues(_s6.get("d256"), _s6.get("d256")["text"]), f"v256 사진만 꼴 초안 → 흰 매트 한 겹으로 되돌림({len(_b6)}칸)")

# 띠 자리표시(2026-12-01 소상공인 본문 그림 띠에 '[분류] · [주제]'가 찍힘 — snap_frames가 AI가 채운 띠 문장을 날 틀 문장으로 바꿔 끼움): 모든 길에서 채움, 남으면 실패
_A = writer._frame_piece("A 공통 앞"); _AL = writer._frame_piece("A 대표 앞")
ok("[분류] · [주제]" in _A, "A 공통 앞 틀에는 자리표시가 있음(채우는 쪽 시험의 전제)")
ok(any("자리표시" in x for x in writer.image_prompt_issues(sec([_AL + " Title '소상공인 AI 도우미'.", _A + " Three cards '지원금 조회', '상권분석'.", _A + " A chart '매출'."]), "info", "info")), "검사: '[분류] · [주제]'가 남은 지시문 → 실패")
ok(any("자리표시" in x for x in writer.image_prompt_issues(sec([_AL + " Title '[제목]'.", _A.replace("[분류] · [주제]", "일상 정보 · 소상공인") + " Cards '지원금 조회'.", _A.replace("[분류] · [주제]", "일상 정보 · 소상공인") + " Chart '매출'."]), "info", "info")), "검사: 그림 글자 따옴표 안 '[제목]' → 실패")
_fill = _A.replace("[분류] · [주제]", "일상 정보 · 소상공인 AI 도우미")
_iv = ("# 소상공인 AI 도우미\n\n## 1. 지원금 조회\n\n본문 12. 2.부터.\n\n■ Gemini 이미지 프롬프트\n\n" + "".join(f"[📸 이미지 #{k}: x]\n~~~\n{b}\n~~~\n\n" for k, b in ((1, _AL + " Title '소상공인 AI 도우미'."), (2, _fill + " Three cards '지원금 조회', '상권분석'."), (3, _A + " A bar chart '지원금 조회'."))) + "■ 네이버 블로그 태그\n#a\n")
def _no_ph(t):
    bl = writer.prompt_blocks(t)
    return len(bl) == 3 and not any(writer._PLACEHOLDER_RX.search(b) for b in bl) and "label '일상 정보 · 소상공인 AI 도우미' centered" in bl[1] and "label '일상 정보 · 소상공인 AI 도우미' centered" in bl[2]
_sp2 = writer.Store(tempfile.mkdtemp())
_rp = writer.save_draft(_sp2, {}, {"keyword": "소상공인 AI 도우미", "style": "info"}, [], _iv, "manual", "x", None)
ok(_no_ph(_sp2.get(_rp["id"])["text"]), "자리표시 ① 새 초안 저장(AI 첫 초안·가져오기): AI가 채운 띠 글자 유지·날 자리표시는 분류·주제로")
_sp2.update(_rp["id"], text=_iv); ok(_no_ph(_sp2.get(_rp["id"])["text"]), "자리표시 ② 편집 저장")
_sp2.overwrite(_rp["id"], _iv); ok(_no_ph(_sp2.get(_rp["id"])["text"]), "자리표시 ③ 다시 쓰기·전체 새로 쓰기(overwrite)")
_o = writer.reframe_prompts_offline({"style": "info", "keyword": "소상공인 AI 도우미"}, _iv)
ok(_o and not writer._PLACEHOLDER_RX.search(_o), "자리표시 ④ 옮겨 담기(AI 없이)")
ok(not writer._PLACEHOLDER_RX.search(writer.snap_frames(_iv, {"style": "info"})) and all("full-width mustard band" not in b for b in writer.prompt_blocks(writer.snap_frames(_iv.replace("일상 정보 · 소상공인 AI 도우미", "x"), {"style": "info"}))[2:]), "자리표시 ⑤ 채울 주제가 없으면 띠 문장을 뺌")

# Gemini 워터마크(허브 3a940c9 · 호규상 12/2 "아래 하단의 프레임 크기를 통째로 하얗게 해서 … 네가 잘라내면", "기존 내용은 그대로 두고"): 정보·읽을거리·문화 = 비율 한 칸 길게 + 끝에 흰 띠 문장 하나, 내용 그대로
_Q5 = ["Below the band, three equal rounded white cards in one row, each with a deep blue #1F4E79 header strip carrying a white line icon and a white bold label '신청 대상', '지원 금액', '신청 기간'.",
       "A teal #1F7A8C header strip on the right card with a small bar chart of '월 100kWh 절감' and a very light yellow #FFF4D6 pros/cautions box below it.",
       "A small bar chart with thin light gray #C8C8C8 lines separates the rows, and pale blue #D6E7F5 chips mark '온라인' and '방문'.",
       "A clean real photograph of an electricity meter sits inside the first card, with the key number '최대 120원' in Bold charcoal on a mustard backing.",
       "A real photograph of a smartphone application screen, and at the bottom left a small charcoal Light source line '자료: 기후에너지환경부(2026. 6. 28.)'."]
_qa = writer._frame_piece("A 공통 앞").replace("[분류] · [주제]", "일상 정보 · 에너지캐시백")
_lead0 = writer._frame_piece("A 대표 앞") + " The title phrase '에너지캐시백' is the largest text over a real photograph of a living room meter."
_qt = ("# 에너지캐시백\n\n## 1. 신청 대상\n\n본문 120원.\n\n■ Gemini 이미지 프롬프트\n\n[📸 이미지 #1: 대표 · A (1:1)]\n~~~\n" + _lead0 + " " + writer._frame_piece('공통 뒤(모든 꼴)') + "\n~~~\n\n"
       + "".join(f"[📸 이미지 #{k}: 신청 대상 · A (3:2)]\n- 그림 글자: 신청 대상\n~~~\n{_qa.replace(writer.RATIO_FRONT['1:1'], writer.RATIO_FRONT['3:2'])} {x} {writer._frame_piece('공통 뒤(모든 꼴)')}\n~~~\n\n" for k, x in enumerate(_Q5, 2)) + "■ 네이버 블로그 태그\n#a\n")
_ob = writer.prompt_blocks(_qt)
def _only_wm(old, new, ext):  # v255 지시문과 다른 곳이 '첫머리 비율 + 흰 띠 규칙'과 '끝 흰 띠 문장'뿐인가(_unwhite로 되돌리면 비율만 다름)
    core = writer._unwhite(new)
    return (new.startswith(writer.RATIO_FRONT[ext] + ". Layout rule: the bottom ") and new.endswith(" " + writer.WHITE)
            and core[len(writer.RATIO_FRONT[ext]):] == writer._SNAP_RATIO.sub("", old, count=1))

def _wm_all(t):
    bl = writer.prompt_blocks(t)
    return len(bl) == 6 and _only_wm(_ob[0], bl[0], "4:3" if "16:9" in _ob[0][:40] else "4:5") and all(_only_wm(_ob[k], bl[k], "1:1") for k in range(1, 6)) and not writer.image_prompt_issues(t, "info", "info")
_sw = writer.Store(tempfile.mkdtemp())
_rw = writer.save_draft(_sw, {}, {"keyword": "에너지캐시백", "style": "info"}, [], _qt, "claude_code", "opus", None)
ok(_wm_all(_sw.get(_rw["id"])["text"]), "워터마크 ① 새 초안 저장: v255 지시문과 다른 곳은 비율 한 칸(1:1→4:5·3:2→1:1)과 끝 흰 띠 문장뿐, 장면 5개 글자 그대로, 검사 0")
_sw.update(_rw["id"], text=_qt); ok(_wm_all(_sw.get(_rw["id"])["text"]), "워터마크 ② 편집 저장")
_sw.overwrite(_rw["id"], _qt); ok(_wm_all(_sw.get(_rw["id"])["text"]), "워터마크 ③ 다시 쓰기·전체 새로 쓰기")
_t3 = _sw.get(_rw["id"])["text"]; ok(writer.snap_frames(_t3, {"keyword": "에너지캐시백", "style": "info"}) == _t3, "워터마크: 두 번 맞춰도 같음(비율이 두 번 늘지 않음)")
# 지난 판(v259 구석·그림 설명·대표 여분, v260 장면형 여분·색 코드 금지) 초안 → 그 문장을 걷어 내고 같은 꼴로
_v59 = (_qt.replace(_lead0, writer._frame_piece("A 대표 앞").replace(writer.RATIO_FRONT["1:1"], writer.RATIO_FRONT["4:5"]) + " Extra strip at the bottom (final cover 1:1): the canvas is 4:5, and its bottom 20% only continues the photograph or background, with no text, chip, badge, key object or important detail. Everything described above, including all text, stays inside the upper 1:1 area." + _lead0[len(writer._frame_piece("A 대표 앞")):])
        .replace(_Q5[0], _Q5[0] + " Leave the bottom-right corner (about 20% of the width and 20% of the height) as plain empty background with no text, shapes, lines or icons; keep the conclusion band, source line and cards outside that corner.")
        .replace("- 그림 글자: 신청 대상\n", "- 그림 글자: 신청 대상\n- 그림 설명: 신청 대상\n"))
ok(any("취소된 워터마크 문장" in x for x in writer.image_prompt_issues(_v59, "info", "info")), "검사: 지난 판 워터마크 문장(구석·대표 여분) → 실패")
_s59 = writer.snap_frames(_v59, {"keyword": "에너지캐시백", "style": "info"})
def _wm_old(t):  # 지난 판 대표는 1:1 대표(최종 1:1 → 4:5)였음 — 대표는 흰 띠 규칙·옛 문장 없음만, 본문은 원본 그대로
    bl = writer.prompt_blocks(t)
    return (len(bl) == 6 and writer.prompt_blocks(t)[0].startswith(writer.RATIO_FRONT["4:5"] + ". Layout rule") and not any(writer._OLD_WM_RX.search(b) or writer._STRIP_RX.search(b) or writer._OLD_STRIP_RX.search(b) for b in bl)
            and all(_only_wm(_ob[k], bl[k], "1:1") for k in range(1, 6)))
ok(_wm_old(_s59) and "- 그림 설명:" not in _s59, "지난 판(v259) 초안 → 구석·여분·그림 설명 걷어 내고 비율 + 흰 띠만")
_v60 = _qt.replace(_lead0, writer._frame_piece("A 대표 앞").replace(writer.RATIO_FRONT["1:1"], writer.RATIO_FRONT["4:5"]) + " All text sits in the upper part of the image; the lowest fifth shows only more of the same photograph or background (for example the ground, the base of the buildings or a table surface), with no text, objects of interest or second panel." + _lead0[len(writer._frame_piece("A 대표 앞")):]).replace(writer._frame_piece('공통 뒤(모든 꼴)'), writer._frame_piece('공통 뒤(모든 꼴)') + " Never draw color codes, hex values, font names, typography specs, swatches, style guides or design notes as visible text; they are instructions, not content.")
ok(_wm_old(writer.snap_frames(_v60, {"keyword": "에너지캐시백", "style": "info"})), "지난 판(v260) 초안 → 장면형 여분·색 코드 금지 문장 걷어 내고 비율 + 흰 띠만")
# 옮겨 담기로 지워진 초안 → 되돌리기 기록에서 되살림
_sr = writer.Store(tempfile.mkdtemp())
_rr = writer.save_draft(_sr, {}, {"keyword": "에너지캐시백", "style": "info"}, [], _qt, "claude_code", "opus", None)
_bt = writer.reframe_prompts_offline({"style": "info", "keyword": "에너지캐시백"}, _qt); _sp2 = writer.img_section_span(_qt)
_damaged = _qt[:_sp2[0]] + _bt + "\n\n" + _qt[_sp2[1]:].lstrip("\n")
(_sr.drafts_dir / f"{_rr['id']}.md").write_text(_damaged, encoding="utf-8"); _sr.set_meta(_rr["id"], img_redo_offline=True, versions=1)
(_sr.drafts_dir / f"{_rr['id']}.v1.md").write_text(_qt, encoding="utf-8")
ok(writer.needs_img_redo(_sr.get(_rr["id"]), _damaged) and writer.restore_scenes(_sr, _rr["id"]) and _wm_all(_sr.get(_rr["id"])["text"]), "옮겨 담기로 지워진 정보 초안 → 되돌리기 기록에서 장면 되살림(+ 비율·흰 띠)")
# 그림만·여행
_tp = writer.snap_frames("# a\n\n■ Gemini 이미지 프롬프트\n\n[📸 이미지 #1: 대표]\n~~~\nSquare 1:1 image (1080×1080). A photorealistic photograph of a desk.\n~~~\n\n■ 네이버 블로그 태그\n#a\n", {"img_format": "pure"})
ok(writer.prompt_blocks(_tp)[0] == writer.RATIO_FRONT["4:5"] + ". Layout rule: the bottom 20% of the image height is pure white #FFFFFF across the full width with nothing drawn in it (no background, shadow, line or object), and everything else fits in the top 80%. A photorealistic photograph of a desk. " + writer.WHITE, "그림만: 비율 한 칸 + 아래 순백 문장 + 흰 띠 문장만(내용 그대로)")
_tw = writer.snap_frames(_tv, {"keyword": "강원 고성 가볼만한 곳", "style": "essay", "img_format": "travel"})
ok(writer.prompt_blocks(_tw)[0].rstrip().endswith(writer.WHITE) and writer.prompt_blocks(_tw)[0].count(writer.WHITE) == 1 and writer._frame_piece("T2 대표 앞").split(", ", 1)[1] in writer.prompt_blocks(_tw)[0], "여행·맛집도 아래 흰 띠(워터마크 자리, 호규상 12/22 \"고쳐\"), 흰 매트 문장 그대로")

if FAIL:
    print("그림·글 검사 시험 실패 %d건:" % len(FAIL))
    for x in FAIL:
        print(" ✕", x)
    sys.exit(1)
print("✓ 그림·글 검사 시험 모두 통과")
if "--formats" in sys.argv:
    for nm, l, b in FORMAT_ROWS:
        print(f"| {nm} | {'같음' if l else '다름'} | {'같음' if b else '다름'} |")
if "--paths" in sys.argv:
    for k, v in PATH_HEADS.items():
        print(f"| {k} | writer.conform_img_format | {v}… |")
