#!/usr/bin/env python3
"""keyword planner Stop 훅: 불완전한 결과를 넘기는 길을 막는다(허브 @all 2026-11-30, 본보기 허브 scripts/stop_gate.py e4148ee).

턴을 끝내려 할 때마다
 1) 시험: dev/check_images.py(그림·글 검사 묶음), dev/check_guides.py(지침 자동 교체 목록), writer.py·app.py 문법, static/app.js 문법.
 2) 증거: 마지막 답에 완료 말이 있는데 '증거:' 줄(직접 돌린 명령·센 수·측정값·커밋)이 없으면 막는다.
막으면(종료 코드 2) 이유가 Claude에게 돌아가고, 고치거나 증거를 붙여야 끝낼 수 있다.
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DONE = re.compile(r"됐습니다|되었습니다|고쳤습니다|끝났습니다|끝냈습니다|마쳤습니다|반영했습니다|반영됐|확인했습니다|배포했습니다|올렸습니다|"
                  r"통과했|통과입니다|모두 맞|완료했|완료됐|해결했|적용했습니다|들어갔습니다|바꿨습니다|없앴습니다")
EVID = re.compile(r"(?m)^\s*(\*\*)?증거(\*\*)?\s*[:：]")
TESTS = [([sys.executable, "dev/check_images.py"], "그림·글 검사 시험"),
         ([sys.executable, "dev/check_guides.py"], "지침 자동 교체 목록"),
         ([sys.executable, "dev/make_rules.py", "--check"], "원격 규칙(rules.json)과 writer.py 일치"),
         ([sys.executable, "dev/check_fixed.py"], "고정 규칙 시험(정해진 그림 규칙이 뒤 판에서 바뀌지 않음 · 허브 12/2)"),
         ([sys.executable, "dev/check_wp.py"], "워드프레스 글 종류(호규상 12/7)"),
         (["node", "dev/check_wp_html.js"], "워드프레스 본문 복사 = 블록 표기(호규상 12/7 \"편집을 안해도 되도록\")"),
         ([sys.executable, "dev/check_focus.py"], "고단가 중점 키워드 늘 우선(호규상 12/3)"),
         ([sys.executable, "dev/check_news.py"], "뉴스 제안: 기사와 맞는 검색어만(호규상 12/22 실업급여가 연예 제안으로 나옴)"),
         ([sys.executable, "dev/check_intro.py"], "서론: 바로 본론 아님 — 먼저 왜 이 글이 필요한지(호규상 12/22)"),
         ([sys.executable, "dev/check_heads.py"], "소제목: 명사형 표제 — '~모은다' 같은 문장 꼴 없음(호규상 2027-01-02)"),
         ([sys.executable, "dev/check_humanize.py"], "AI 말투 게이트: im-not-ai metrics_v2 low·문장 꼴 소제목 0, 남으면 윤문 한 번 더(허브 tools/humanize, 호규상 2027-01-02)"),
         ([sys.executable, "dev/check_precheck.py"], "올리기 전 확인: 분류·연재·겹침·되풀이·AI 말투(허브 COMMON_RULES 21번, 호규상 2027-01-02)"),
         ([sys.executable, "dev/check_korean.py"], "처음부터 한국어로: 지시문 맨 앞 본보기·영어 틀 금지, 번역투 지수 0.5·겹친 피동 → 고쳐 쓰기(허브 WRITING 8절 7항, 호규상 2027-01-02)"),
         ([sys.executable, "dev/check_polish.py"], "윤문: 걸린 문장만 고치고 사실·표·그림 자리 그대로(호규상 12/31)"),
         ([sys.executable, "dev/check_ent.py"], "연예 섹션: 연예 전용 지침·설명조 없음·AI 그림 없음·이용 허락 사진 최대 3장·출처 줄(호규상 12/22)"),
         (["node", "dev/check_entphoto.js"], "연예 사진: 찾은 사진을 3:2·4:5로 잘라 보여 줌·출처·내려받기(호규상 12/22)"),
         ([sys.executable, "dev/check_morning.py"], "아침 글: 네이버 3(여섯 주제만, 여행·맛집 없음) + 워드프레스 2(호규상 12/28)"),
         (["node", "dev/check_update.js"], "업데이트: 하루 두 번 + F5, 쓰는 중이면 기다림(호규상 12/30)"),
         (["node", "dev/check_egtag.js"], "초안 목록 '상시' 표시(호규상 12/28)"),
         ([sys.executable, "dev/check_layouts.py"], "글 짜임 7가지: 글 성격대로 고르고 돌려 씀·짜임마다 검사(호규상 12/28)"),
         ([sys.executable, "dev/check_worker.py"], "글 쓰는 일꾼: 아침 글이 뒤 작업보다 먼저·오류 나도 다시 돎(호규상 12/12)"),
         ([sys.executable, "dev/check_resume.py"], "아침 글: 꺼졌다 켜져도·AI가 실패해도 사라지지 않음(호규상 12/30)"),
         ([sys.executable, "dev/check_store.py"], "초안 목록: 두 PC가 함께 켜져 있어도 서로 지우지 않음(호규상 12/15)"),
         ([sys.executable, "dev/check_genimg.py"], "그림 한도(429): 추가 요금 없이 풀리면 이어서 만들기(호규상 12/16)"),
         ([sys.executable, "dev/check_wp_image.py"], "워드프레스 그림 카드: 넣은 그림 바로 올리기·다 모이면 발행(호규상 12/17)"),
         ([sys.executable, "-m", "py_compile", "writer.py", "app.py"], "파이썬 문법"),
         (["node", "--check", "static/app.js"], "app.js 문법"),
         (["node", "dev/check_paste.js"], "서식 복사에 인용 상자 없음·번호 소제목 모두 19(호규상 12/3)"),
         (["node", "dev/check_wm.js"], "그림 넣기: 흰 띠만 자르기·띠 두께·글자 크기(호규상 12/17)"),
         (["node", "dev/check_remat.js"], "여행·맛집 흰 테두리 다시 맞추기(호규상 12/17)"),
         (["node", "dev/check_real.js"], "실제 그림 고정 시험: 호규상이 보낸 그림으로 띠 10%·#F4C430·글자 크기·내용 그대로(호규상 12/17 \"고정 시험 추가\")")]


def last_assistant_text(path):
    if not path or not os.path.exists(path):
        return ""
    text = ""
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") == "user" and isinstance(d.get("message", {}).get("content"), str):
                text = ""  # 사람의 새 말 이후만 본다
            if d.get("type") != "assistant":
                continue
            for c in d.get("message", {}).get("content", []) or []:
                if isinstance(c, dict) and c.get("type") == "text":
                    text += c.get("text", "") + "\n"
    return text


def main():
    try:
        inp = json.load(sys.stdin)
    except ValueError:
        inp = {}
    again = bool(inp.get("stop_hook_active"))
    msg = last_assistant_text(inp.get("transcript_path"))
    reasons = []
    for cmd, name in TESTS:
        try:
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=180)
            bad = r.returncode != 0
            out = (r.stdout + r.stderr).strip()
        except FileNotFoundError:
            continue  # node가 없는 PC
        except subprocess.TimeoutExpired:
            bad, out = True, "시간 초과"
        if bad and not (again and "[시험]" in msg):  # 다시 막혔어도 실패를 '[시험] …' 줄로 그대로 보고했으면 끝낼 수 있음(무한 반복 방지)
            reasons.append(f"{name} 실패 — 고치거나, 실패 내용을 '[시험] …' 줄로 그대로 보고할 것:\n{out[-1500:]}")
    if DONE.search(msg) and not EVID.search(msg):
        reasons.append("완료를 말했는데 '증거:' 줄이 없다. 직접 돌린 확인(명령·센 수·측정값·커밋)을 '증거: …' 한 줄로 붙이고, "
                       "직접 확인하지 않은 것은 완료라고 쓰지 말 것.")
    if reasons:
        print("\n\n".join(reasons), file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
