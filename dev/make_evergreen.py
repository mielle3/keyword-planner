"""허브 지속형 지식 주제 목록(command-center content/evergreen/topics.jsonl) → data/evergreen_naver.json · data/evergreen_wp.json.
아침 글 상시 2편(네이버)이 이 목록에서 점수 순으로 고름(호규상 2026-12-21 "확인 후 리스트업해서 매일 2개씩 그런 주제를 섞도록 할 것").
목록은 허브가 관리하고, 이 파일은 공개 사본(주제·검색어·소제목·확인할 출처만). 쓰는 법: python3 dev/make_evergreen.py [허브 topics.jsonl 경로]"""
import csv, json, sys
from pathlib import Path
from urllib.parse import unquote, urlparse

src = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "command-center" / "content" / "evergreen" / "topics.jsonl")
keep = ("id", "cat", "sub", "title", "kw", "kws", "type", "outline", "src", "season", "score", "demand")
rows = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
for r in rows:  # 제목에 "한눈에"를 쓰지 않음(호규상 2026-12-31, 허브 COMMON_RULES 20번)
    r["title"] = r["title"].replace(" 한눈에", "")
WP_CATS = ("경제", "금융 상식", "세금 원리", "창업·자영업", "문학")  # app.py EG_WP_CATS와 같음(워드프레스 주제: 전기·문학·책·경제·여행, 호규상 12/20)
# Daily ops E칸과 같은 순서: 허브 schedule.json의 배치 날짜 순(같은 날은 점수 순), 배치되지 않은 주제는 그 뒤 점수 순.
# 단 사람들이 많이 찾는 주제(허브 demand 4~5)를 앞에 둠(호규상 12/28 "너무 시류를 벗어나지는 말자는거야", "사람들은 어차피 정보가 필요하니까")
sch = json.loads((src.parent / "schedule.json").read_text(encoding="utf-8")).get("days", {})
day = {x["id"]: d for d, xs in sch.items() for x in xs}
# 네이버 새 글 주제(호규상 12/28 여섯 주제): naver-blog ops/네이버_주제목록.csv에 있는 주제에 focus를 적고 그 목록 순서(점수 순)로 맨 앞에. 나머지는 남겨 두고 app.py가 data/naver_topics.json 주제만 고름(나중에 늘릴 수 있게)
nv = Path(__file__).resolve().parents[2] / "naver-blog" / "ops" / "네이버_주제목록.csv"
plan = list(csv.DictReader(nv.open(encoding="utf-8-sig")))
focus = {r["id"]: (n, r["주제"]) for n, r in enumerate(plan)}
# 살릴 홈페이지(호규상 12/28 "내 홈페이지 떠나셈, 배우셈, 장사하셈, 북앤스터디를 살리는 컨텐츠 위주로 가자"): 「사이트」 칸 → site, 「이을 쪽」에 안쪽 주소가 적혀 있으면 link(첫 화면이면 비워 두고 app.py가 data/naver_sites.json에서 고름)
# 항속성(호규상 12/29 "그리고 항속성."): 「항속성(1~5, 추정)」 칸 → lasting. app.py가 높은 것부터 고름
site = {r["id"]: {"lasting": int(r["항속성(1~5, 추정)"] or 0), **({"site": r["사이트"]} if r["사이트"] else {}), **({"link": unquote(r["이을 쪽"])} if urlparse(r["이을 쪽"]).path.strip("/") else {})} for r in plan}
have = {r.get("id") for r in rows}
split = lambda s: [x.strip() for x in s.split("/") if x.strip()]
rows += [{"id": r["id"], "ch": "naver", "status": "대기", "cat": r["주제"], "title": r["제목"], "kw": r["검색어"], "kws": [], "score": int(r["점수(추정)"] or 0), "season": r["시기"],
          "type": "비교" if "차이" in r["검색어"] else "방법" if "변환" in r["검색어"] else "목록", "outline": split(r["소제목"]), "src": split(r["확인할 출처"])}
         for r in plan if r["id"] not in have]  # 허브 목록에 없는 글감(북앤스터디 B001~)
for ch in ("naver", "wp"):
    out = [{**{k: r.get(k) for k in keep}, "day": day.get(r["id"], ""), **({"focus": focus[r["id"]][1], **site[r["id"]]} if ch == "naver" and r["id"] in focus else {})} for r in rows
           if r.get("ch") == ch and r.get("status") == "대기" and (ch == "naver" or r.get("cat") in WP_CATS)]
    out.sort(key=lambda r: (focus[r["id"]][0] if r.get("focus") else 9999, (r.get("demand") or 0) < 4, r["day"] or "9999", -(r.get("score") or 0), r.get("id") or ""))
    dst = Path(__file__).resolve().parents[1] / "data" / f"evergreen_{ch}.json"
    dst.write_text(json.dumps({"from": "command-center content/evergreen/topics.jsonl", "count": len(out), "topics": out}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(dst, len(out))
