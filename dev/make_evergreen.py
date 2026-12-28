"""허브 지속형 지식 주제 목록(command-center content/evergreen/topics.jsonl) → data/evergreen_naver.json · data/evergreen_wp.json.
아침 글 상시 2편(네이버)이 이 목록에서 점수 순으로 고름(호규상 2026-12-21 "확인 후 리스트업해서 매일 2개씩 그런 주제를 섞도록 할 것").
목록은 허브가 관리하고, 이 파일은 공개 사본(주제·검색어·소제목·확인할 출처만). 쓰는 법: python3 dev/make_evergreen.py [허브 topics.jsonl 경로]"""
import csv, json, sys
from pathlib import Path

src = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "command-center" / "content" / "evergreen" / "topics.jsonl")
keep = ("id", "cat", "sub", "title", "kw", "kws", "type", "outline", "src", "season", "score", "demand")
rows = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
WP_CATS = ("경제", "금융 상식", "세금 원리", "창업·자영업", "문학")  # app.py EG_WP_CATS와 같음(워드프레스 주제: 전기·문학·책·경제·여행, 호규상 12/20)
# Daily ops E칸과 같은 순서: 허브 schedule.json의 배치 날짜 순(같은 날은 점수 순), 배치되지 않은 주제는 그 뒤 점수 순.
# 단 사람들이 많이 찾는 주제(허브 demand 4~5)를 앞에 둠(호규상 12/28 "너무 시류를 벗어나지는 말자는거야", "사람들은 어차피 정보가 필요하니까")
sch = json.loads((src.parent / "schedule.json").read_text(encoding="utf-8")).get("days", {})
day = {x["id"]: d for d, xs in sch.items() for x in xs}
# 네이버 새 글 주제(호규상 12/28 여섯 주제): naver-blog ops/네이버_주제목록.csv에 있는 주제에 focus를 적고 그 목록 순서(점수 순)로 맨 앞에. 나머지는 남겨 두고 app.py가 data/naver_topics.json 주제만 고름(나중에 늘릴 수 있게)
nv = Path(__file__).resolve().parents[2] / "naver-blog" / "ops" / "네이버_주제목록.csv"
focus = {r["id"]: (n, r["주제"]) for n, r in enumerate(csv.DictReader(nv.open(encoding="utf-8-sig")))}
for ch in ("naver", "wp"):
    out = [{**{k: r.get(k) for k in keep}, "day": day.get(r["id"], ""), **({"focus": focus[r["id"]][1]} if ch == "naver" and r["id"] in focus else {})} for r in rows
           if r.get("ch") == ch and r.get("status") == "대기" and (ch == "naver" or r.get("cat") in WP_CATS)]
    out.sort(key=lambda r: (focus[r["id"]][0] if r.get("focus") else 9999, (r.get("demand") or 0) < 4, r["day"] or "9999", -(r.get("score") or 0), r.get("id") or ""))
    dst = Path(__file__).resolve().parents[1] / "data" / f"evergreen_{ch}.json"
    dst.write_text(json.dumps({"from": "command-center content/evergreen/topics.jsonl", "count": len(out), "topics": out}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst, len(out))
