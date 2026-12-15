"""초안 목록: 집·회사 PC가 같은 공유 폴더를 함께 켜 두어도 서로의 초안 줄을 지우지 않음(호규상 12/15 "초안 목록이 최근 것이 아니잖아", v324).
두 PC = 같은 폴더를 보는 Store 두 개. 예전 판(index.json 한 파일)에서는 1번 시험이 실패한다."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import writer

TXT = "[블로그 포스팅 기획]\n■ 메인 키워드: {kw}\n■ 추천 제목\n1. {kw} 정리\n\n[본문 시작]\n" + "본문 문장입니다. " * 40
fail = []
def ok(cond, msg):
    print(("  ok  " if cond else "  FAIL ") + msg)
    if not cond: fail.append(msg)
def rec(i, kw, t):
    return {"id": i, "keyword": kw, "title": kw + " 정리", "status": "초안", "created_at": t, "style": "info"}

d = tempfile.mkdtemp()
home, work = writer.Store(d), writer.Store(d)
home.add(rec("a", "가", "2026-12-15T09:00:00+09:00"), TXT.format(kw="가"))
stale = work.index()                                   # 회사 PC가 목록을 읽어 둔 뒤
home.add(rec("b", "나", "2026-12-15T10:00:00+09:00"), TXT.format(kw="나"))  # 집 PC가 새 초안
for r in stale:                                        # 회사 PC가 옛 목록으로 다른 초안 정보를 고쳐 씀
    if r["id"] == "a": r["status"] = "발행 완료"
work._write_index(stale)
ids = [r["id"] for r in home.index()]
ok(ids == ["b", "a"], f"1. 다른 PC가 옛 목록으로 써도 새 초안이 남음 (목록 {ids})")
ok(home.get("a")["status"] == "발행 완료", "2. 고친 정보도 남음")
ok(not (writer.Path(d) / "drafts" / "index.json").exists(), "3. 목록 한 파일(index.json)을 더는 쓰지 않음")

d2 = tempfile.mkdtemp(); dd = writer.Path(d2) / "drafts"; dd.mkdir()
(dd / "old.md").write_text(TXT.format(kw="옛글"), encoding="utf-8")
(dd / "gone.json").parent.mkdir(exist_ok=True)
(dd / "index.json").write_text(json.dumps([rec("old", "옛글", "2026-12-01T09:00:00+09:00"), rec("gone", "지운 글", "2026-12-02T09:00:00+09:00")], ensure_ascii=False), encoding="utf-8")
(dd / "lost.md").write_text(TXT.format(kw="빠진글"), encoding="utf-8")
(dd / "x (1).json").write_text(json.dumps(rec("x", "충돌", "2026-12-03T09:00:00+09:00"), ensure_ascii=False), encoding="utf-8")
s = writer.Store(d2); idx = {r["id"]: r for r in s.index()}
ok("old" in idx and idx["old"]["keyword"] == "옛글", "4. 예전 index.json의 초안을 읽어 옴")
ok("gone" not in idx, "5. 초안 파일이 없는 예전 줄(지운 초안)은 되살리지 않음")
ok("lost" in idx and idx["lost"]["keyword"] == "빠진글", "6. 목록에서 빠진 초안 파일을 되살림")
ok("x" in idx, "7. 드라이브 충돌 사본 정보도 읽음")
ok((dd / "old.json").exists() and (dd / "lost.json").exists(), "8. 되살린 초안은 정보 파일로 저장")
s.delete("old")
ok("old" not in {r["id"] for r in writer.Store(d2).index()}, "9. 지운 초안이 예전 index.json 때문에 다시 나오지 않음")
s.update("lost", status="발행 완료")
ok(writer.Store(d2).get("lost")["status"] == "발행 완료", "10. 다른 Store(다른 PC)에서도 바뀐 상태가 보임")
print("초안 목록 시험:", "실패 " + str(len(fail)) if fail else "모두 통과")
sys.exit(1 if fail else 0)
