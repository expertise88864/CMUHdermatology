# -*- coding: utf-8 -*-
"""戀愛養成遊戲《白袍之下》(使用者 2026-12-04 定案:顧言澈線 7 章、8 種結局、可選性別)回歸測試。"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.romance import engine, script  # noqa: E402

# 走到真結局的一條固定路線(c = 選項原始序號,q = 問答選第幾個)
# 小問答還沒核可(預設,問答節點會跳過)時的真結局路線
TRUE_PATH_NO_QUIZ = [("c", 1), ("c", 1), ("c", 0), ("c", 2), ("c", 1), ("c", 0), ("c", 0), ("c", 1), ("c", 0),
                     ("c", 1), ("c", 1), ("c", 0), ("c", 0), ("c", 3), ("c", 1)]
TRUE_PATH = [("c", 1), ("c", 0), ("c", 2), ("q", 1), ("c", 0), ("c", 0), ("c", 0), ("q", 1), ("c", 0), ("c", 1),
             ("c", 0), ("c", 1), ("c", 2), ("c", 0), ("q", 1), ("c", 1), ("c", 3), ("c", 1)]


def _play(story, picks):
    picks = list(picks)
    while True:
        v = story.view()
        if v.kind in ("say", "title", "quiz_result"):
            story.advance()
            continue
        if v.kind == "ending":
            return v.ending["id"]
        kind, i = picks.pop(0)
        assert kind == ("c" if v.kind == "choice" else "q"), (kind, v.kind, story.ch, story.pos)
        if kind == "c":
            assert i in [k for k, _t in v.options]
            story.choose(i)
        else:
            story.answer(i)


def _random_run(rng):
    s = engine.Story(engine.Profile(me=rng.choice("fm"), li=rng.choice("fm")))
    while True:
        v = s.view()
        if v.kind in ("say", "title", "quiz_result"):
            s.advance()
        elif v.kind == "ending":
            return v.ending["id"], s
        elif v.kind == "choice":
            assert v.options, (s.ch, s.pos)                  # 永遠至少有一個可選
            s.choose(rng.choice(v.options)[0])
        else:
            q = script.QUIZZES[s._nodes()[s.pos][1]]
            s.answer(q["answer"] if rng.random() < .8 else 0)


# ── 劇本完整性 ────────────────────────────────────────────────────────

def test_script_is_well_formed():
    from cmuh_common.romance import photos, portrait, ui
    assert len(script.CHAPTERS) == 7 and len(script.ENDINGS) == 8
    chapters = [(c, mod) for mod in engine.ROUTES.values() for c in mod.CHAPTERS]
    for ci, (ch, mod) in enumerate(chapters):   # 每條路線都檢查
        stats = set(mod.START_STATS)            # 第二季是每個人各自的累積(使用者 2026-12-09)
        labels = [n[1] for n in ch if n[0] == "label"]
        assert len(labels) == len(set(labels)), ci
        assert ch[0][0] == "t"                                # 每章先出標題卡
        for n in ch:
            kind = n[0]
            assert kind in ("t", "bg", "n", "s", "choice", "quiz", "label", "goto", "if", "set", "ending", "lean"), n
            if kind == "goto":
                assert n[1] in labels, (ci, n)
            elif kind == "if":
                assert n[2] in labels, (ci, n)
            elif kind == "bg":
                assert n[1] in ui.SCENES, n
            elif kind == "s":
                assert n[1] in script.CAST and (n[1] == "me" or n[1] in portrait.STYLES
                                                or portrait.has_art(n[1], "m", n[2]) or portrait.has_art(n[1], "f", n[2])
                                                or photos.has_photo(n[1])), n
                assert n[2] in portrait.EXPRESSIONS, n
            elif kind == "quiz":
                q = script.QUIZZES[n[1]]
                assert 0 <= q["answer"] < len(q["options"]) and q["explain"]
            elif kind == "choice":
                leans = sum(1 for o in n[1] if str((o.get("need") or {}).get("flag", "")).startswith("lean_"))
                shown = len(n[1]) - max(0, leans - getattr(mod, "LEAN_MAX", leans))   # 第二季:同時傳訊息的最多 LEAN_MAX 位
                assert 1 <= shown <= (5 if mod is engine.ROUTES[engine.SEASON2] else 4), n
                assert any(not o.get("need") for o in n[1]), (ci, n)   # 至少一個不用條件
                for o in n[1]:
                    assert o["text"] and (not o.get("goto") or o["goto"] in labels), (ci, o)
                    assert set(o.get("fx", {})) <= stats | {"flag"}
    for mod in engine.ROUTES.values():
        assert mod.CHAPTERS[-1][-1] == ("ending",) and mod.ENDINGS[-1]["need"] == {}
    assert script.ENDINGS[-1]["need"] == {}                    # 最後一個一定接得住
    assert len(script.QUIZZES) <= 4                            # 使用者:只穿插少部分


def test_every_line_renders_for_every_gender_combo():
    for me in engine.GENDERS:
        for li in engine.GENDERS:
            prof = engine.Profile(name="測試", me=me, li=li)
            texts = []
            for ch in [c for mod in engine.ROUTES.values() for c in mod.CHAPTERS]:
                for n in ch:
                    if n[0] in ("n", "t"):
                        texts.append(n[1])
                    elif n[0] == "s":
                        texts.append(n[3])
                    elif n[0] == "choice":
                        texts += [o["text"] for o in n[1]]
            texts += [t for e in engine.ALL_ENDINGS.values() for t in e["text"]]
            texts += [n[3] if n[0] == "s" else n[1] for e in engine.ALL_ENDINGS.values() for n in e.get("after", [])
                      if n[0] in ("n", "s", "t")]          # 最後可能是 {"cg": ...},不是文字
            for t in texts:
                out = engine.fmt(t, prof)
                assert "{" not in out and "}" not in out, t
    f = engine.Profile(me="m", li="f").tokens()
    assert f["gu"] == "顧言汐" and f["ta"] == "她" and f["jr"] == "學弟" and f["sr"] == "學長"
    m = engine.Profile(me="f", li="m").tokens()
    assert m["gu"] == "顧言澈" and m["ta"] == "他" and m["jr"] == "學妹" and m["looks"] == "好漂亮"


def test_no_supervisor_power_over_player():
    """使用者定案:顧言澈是「沒有考核權的客座顧問兼企業執行長」。"""
    lines = " ".join(n[3] for ch in script.CHAPTERS for n in ch if n[0] == "s" and n[1] == "gu")
    assert "不評分" in lines and "考核" in lines and "不是你的主管" in lines


# ── 引擎 ──────────────────────────────────────────────────────────────

def test_true_ending_path(monkeypatch):
    monkeypatch.setattr(script, "QUIZZES_APPROVED", True)
    s = engine.Story(engine.Profile(name="小芸"))
    assert _play(s, TRUE_PATH) == "true"
    assert {"confessed", "research_saved"} <= s.flags


def test_true_ending_path_without_quizzes():
    assert script.QUIZZES_APPROVED is False
    assert _play(engine.Story(), TRUE_PATH_NO_QUIZ) == "true"


def test_all_endings_reachable_by_play():
    """問答還沒核可(預設)時,八個結局也都走得到。"""
    assert script.QUIZZES_APPROVED is False
    rng = random.Random(1)
    got = set()
    for _ in range(9000):
        e, _s = _random_run(rng)
        got.add(e)
        if len(got) == len(script.ENDINGS):
            break
    assert got == set(script.ENDING_BY_ID)


def test_quizzes_are_skipped_until_approved(monkeypatch):
    for approved in (False, True):
        monkeypatch.setattr(script, "QUIZZES_APPROVED", approved)
        rng = random.Random(2)
        seen = set()
        for _ in range(30):
            s = engine.Story()
            while True:
                v = s.view()
                seen.add(v.kind)
                if v.kind == "ending":
                    break
                if v.kind == "choice":
                    s.choose(rng.choice(v.options)[0])
                elif v.kind == "quiz":
                    s.answer(0)
                else:
                    s.advance()
        assert ("quiz" in seen) is approved


def test_locked_option_cannot_be_chosen_and_quiz_effects(monkeypatch):
    monkeypatch.setattr(script, "QUIZZES_APPROVED", True)
    s = engine.Story()
    s.ch, s.pos = 4, 0                                         # 第五章:第一個選項要 noticed_data 或醫術 7
    while s.view().kind != "choice":
        s.advance()
    ids = [i for i, _t in s.view().options]
    assert 0 not in ids
    s.choose(0)                                                # 選不到的不生效
    assert "research_saved" not in s.flags and s.view().kind == "choice"
    s.flags.add("noticed_data")
    assert 0 in [i for i, _t in s.view().options]
    s2 = engine.Story()
    s2.ch, s2.pos = 1, 0
    while s2.view().kind != "quiz":
        v = s2.view()
        s2.choose(v.options[0][0]) if v.kind == "choice" else s2.advance()
    skill = s2.stats["skill"]
    assert s2.answer(1) is True and s2.stats["skill"] == skill + 1
    assert s2.view().kind == "quiz_result" and s2.view().correct


def test_save_roundtrip_and_bad_saves(monkeypatch):
    monkeypatch.setattr(script, "QUIZZES_APPROVED", True)
    s = engine.Story(engine.Profile(name="阿哲", me="m", li="f"))
    for _ in range(25):
        v = s.view()
        if v.kind == "choice":
            s.choose(v.options[0][0])
        elif v.kind == "quiz":
            s.answer(0)
            break
        else:
            s.advance()
    d = json.loads(json.dumps(s.to_dict(), ensure_ascii=False))
    again = engine.Story.from_dict(d)
    assert again is not None and again.to_dict() == s.to_dict()
    assert again.view().kind == s.view().kind
    assert engine.Story.from_dict(None) is None
    assert engine.Story.from_dict({"ch": 99}) is None
    assert engine.Story.from_dict({"ch": 0, "pos": 9999}) is None
    bad = engine.Story.from_dict({"profile": {"name": "x" * 50, "me": "?", "li": 3}, "stats": {"aff": -5}})
    assert bad.profile.name == "x" * engine.NAME_MAX and bad.profile.me == "f" and bad.profile.li == "m"
    assert bad.stats["aff"] == 0


def test_save_file_keeps_endings(tmp_path):
    p = str(tmp_path / "romance_save.json")
    data, ok = engine.load_file(p)
    assert ok and data == {"save": None, "endings": [], "settings": {}}
    engine.save_file(p, {"save": None, "endings": ["sweet", "bogus"]})
    data, ok = engine.load_file(p)
    assert data["endings"] == ["sweet"]
    engine.save_file(p, {"save": None, "endings": [{}, ["x"], "true"]})   # 外審:壞掉的項目不能讓遊戲打不開
    assert engine.load_file(p)[0]["endings"] == ["true"]
    engine.save_file(p, {"save": None, "endings": {"a": 1}})
    assert engine.load_file(p)[0]["endings"] == []


# ── 視窗 ──────────────────────────────────────────────────────────────

def test_window_plays_hides_and_resumes(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    path = str(tmp_path / "romance_save.json")
    w = RomanceWindow(tk_root, save_path=path)
    try:
        w.start_new(engine.Profile(name="小芸", me="f", li="f"))
        assert w.view.kind == "title"
        for _ in range(200):
            if w.view.kind == "choice":
                break
            w.next()
        assert w.view.kind == "choice"
        x1, y1, x2, y2, _cb = w._buttons[1]                    # 點第 2 個選項(用畫面座標)

        class _E:
            pass
        e = _E()
        e.x, e.y = (x1 + x2) / 2 * w.k, (y1 + y2) / 2 * w.k
        w._click(e)
        assert "frank" in w.story.flags
        w.hide()                                              # 老闆鍵
        tk_root.update()
        assert w.win.state() == "withdrawn"
        saved = json.loads(open(path, encoding="utf-8").read())["save"]
        assert saved["profile"]["li"] == "f" and "frank" in saved["flags"]
        w.present()
        assert w.win.state() == "normal"
    finally:
        w.close()
    w2 = RomanceWindow(tk_root, save_path=path)                # 重開:主畫面有「舊版故事」,進去可以繼續(使用者 2026-12-09 第二季)
    try:
        texts = [w2.cv.itemcget(i, "text") for i in w2.cv.find_all() if w2.cv.type(i) == "text"]
        assert any("舊版故事" in t for t in texts)
        w2.show_legacy_title()
        assert any("繼續" in w2.cv.itemcget(i, "text") for i in w2.cv.find_all()
                   if w2.cv.type(i) == "text")
    finally:
        w2.close()


def test_window_records_ending(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    path = str(tmp_path / "romance_save.json")
    w = RomanceWindow(tk_root, save_path=path)
    try:
        s = engine.Story()
        s.ch, s.pos = 6, len(script.CH7) - 1
        w._start(s)
        assert w.story is not None and w.story.ending == "missed"   # 結局畫面(保留,後日談要用)
        data = json.loads(open(path, encoding="utf-8").read())
        assert data["endings"] == ["missed"] and data["save"] is None
    finally:
        w.close()


def test_escape_in_a_dialog_hides_game_and_dialogs(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.start_new(engine.Profile())
        w.show_log()
        d = w._dialogs[-1]
        tk_root.update()
        d.focus_force()
        tk_root.update()
        d.event_generate("<Escape>", when="now")
        tk_root.update()
        assert w.win.state() == "withdrawn" and not d.winfo_exists()
    finally:
        w.close()


def test_old_save_with_quiz_result_hides_quiz_when_not_approved(monkeypatch):
    """外審:在問答開放的版本存檔(剛答完),回到還沒核可的版本接續,不能再看到題目與解說。"""
    monkeypatch.setattr(script, "QUIZZES_APPROVED", True)
    s = engine.Story()
    s.ch, s.pos = 1, 0
    while s.view().kind != "quiz":
        v = s.view()
        s.choose(v.options[0][0]) if v.kind == "choice" else s.advance()
    s.answer(1)
    d = json.loads(json.dumps(s.to_dict(), ensure_ascii=False))
    assert d["quiz_result"] and any(x.startswith(engine.QUIZ_LOG_PREFIX) for x in d["log"])
    monkeypatch.setattr(script, "QUIZZES_APPROVED", False)
    again = engine.Story.from_dict(d)
    assert again.quiz_result is None and again.view().kind != "quiz_result"
    assert not any(x.startswith(engine.QUIZ_LOG_PREFIX) for x in again.log)
    assert again.view().kind in ("say", "choice", "title")


# ── 立繪(使用者 2026-12-04:要帥、要漂亮的畫風) ──────────────────────

def test_every_portrait_draws_for_every_expression_and_gender(tk_root, tmp_path, monkeypatch):
    import tkinter as tk
    from cmuh_common.romance import portrait
    monkeypatch.setattr(portrait, "ART_DIR", str(tmp_path))     # 外審:art/ 放了圖也只測程式畫的版本
    monkeypatch.setattr(portrait, "pack_name", lambda *a: None)  # 打包的立繪也不用
    cv = tk.Canvas(tk_root, width=820, height=520)
    try:
        for who in portrait.STYLES:
            for g in ("m", "f"):
                for e in portrait.EXPRESSIONS:
                    assert portrait.draw(cv, who, e, g, 600, 30, "p") == "vector"
                    assert len(cv.find_withtag("p")) > 30          # 是一張有細節的圖,不是幾個圓
                    cv.delete("p")
    finally:
        cv.destroy()


def _write_png(path, w: int, h: int, rgb: tuple) -> None:
    """用純 Python 寫一張單色 PNG。不用 Tk 的 PhotoImage.write:CI 上 Tk 的 PNG 編碼器偶爾
    直接 panic(0x80000003)讓整個 worker 當掉,或寫出讀不回來的檔(2026-12-08 兩次 CI 失敗)。"""
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def test_art_png_replaces_vector_portrait(tk_root, tmp_path, monkeypatch):
    import tkinter as tk
    from cmuh_common.romance import portrait
    monkeypatch.setattr(portrait, "ART_DIR", str(tmp_path))
    monkeypatch.setattr(portrait, "_photo_cache", {})
    monkeypatch.setattr(portrait, "pack_name", lambda *a: None)  # 只測 art/ 的 PNG
    _write_png(tmp_path / "gu_f.png", 20, 30, (255, 0, 0))
    assert portrait.art_path("gu", "f", "blush") == str(tmp_path / "gu_f.png")   # 這個性別共用一張
    assert portrait.art_path("gu", "m", "blush") is None
    cv = tk.Canvas(tk_root, width=820, height=520)
    try:
        assert portrait.draw(cv, "gu", "blush", "f", 600, 30, "p") == "image"
        assert portrait.draw(cv, "gu", "blush", "m", 600, 30, "q") == "vector"
        (tmp_path / "gu_f.png").write_bytes(b"not a png")                    # 壞掉的圖:退回程式畫的
        monkeypatch.setattr(portrait, "_photo_cache", {})
        assert portrait.draw(cv, "gu", "blush", "f", 600, 30, "r") == "vector"
    finally:
        cv.destroy()


def test_art_png_scales_to_actual_display_scaling(tk_root, tmp_path, monkeypatch):
    """外審:150% 縮放時圖檔要剛好放大 1.5 倍,340 像素高的立繪不能被切掉頭。"""
    import tkinter as tk
    from cmuh_common.romance import portrait
    assert portrait._ratio(1.0) == (1, 1) and portrait._ratio(1.5) == (3, 2)
    assert portrait._ratio(1.25) == (5, 4) and portrait._ratio(2.0) == (2, 1)
    monkeypatch.setattr(portrait, "ART_DIR", str(tmp_path))
    monkeypatch.setattr(portrait, "_photo_cache", {})
    _write_png(tmp_path / "gu.png", 40, 340, (0x33, 0x66, 0x99))
    for k in (1.0, 1.25, 1.5, 2.0):
        cv = tk.Canvas(tk_root, width=int(820 * k), height=int(520 * k))
        try:
            assert portrait.draw(cv, "gu", "normal", "m", 612, 30, "p", k=k) == "image", (k, portrait.last_art_error)
            x1, y1, x2, y2 = cv.bbox("p")
            assert abs((y2 - y1) - 340 * k) <= 2 and y1 >= 0 and abs(y2 - 368 * k) <= 1
        finally:
            cv.destroy()



# ── BL 線:陸星野篇(使用者 2026-12-08) ────────────────────────────────

def test_no_bl_label_anywhere_players_can_see():
    """使用者 2026-12-09:不要讓玩的人知道是 BL —— 路線名稱、劇本、結局、後日談都不出現「BL」。"""
    import inspect
    from cmuh_common.romance import script_bl, ui
    assert all("BL" not in n for n in engine.ROUTE_NAMES.values())
    for mod in engine.ROUTES.values():
        strings = json.dumps([mod.CHAPTERS, mod.ENDINGS, getattr(mod, "AFTER", {})], ensure_ascii=False)
        assert "BL" not in strings and "耽美" not in strings, mod.__name__
    src = inspect.getsource(ui)
    for lit in __import__("re").findall(r'text=f?"([^"]*)"', src):
        assert "BL" not in lit, lit
    assert "BL" not in script_bl.ROUTE_NAME


def test_bl_route_fixed_genders_and_save_roundtrip():
    p = engine.Profile(name="阿哲", me="f", li="f", route="lu")
    assert (p.me, p.li) == ("m", "m")                            # BL 線兩個人都固定是男生
    s = engine.Story(p)
    assert s.mod is engine.ROUTES["lu"] and s.view().kind == "title"
    for _ in range(12):
        v = s.view()
        s.choose(v.options[0][0]) if v.kind == "choice" else s.advance()
    again = engine.Story.from_dict(json.loads(json.dumps(s.to_dict(), ensure_ascii=False)))
    assert again is not None and again.profile.route == "lu" and again.to_dict() == s.to_dict()
    assert engine.Story.from_dict({**s.to_dict(), "ch": 99}) is None
    bad_route = engine.Story.from_dict({**s.to_dict(), "profile": {"name": "x", "route": "??"}})
    assert bad_route is None or bad_route.profile.route == "gu"


def test_bl_all_endings_reachable_and_ids_unique():
    from cmuh_common.romance import script_bl
    assert not set(script_bl.ENDING_BY_ID) & set(script.ENDING_BY_ID)
    assert engine.ALL_ENDING_COUNT == sum(len(m.ENDINGS) for m in engine.ROUTES.values())   # 各路線結局 id 不重複
    rng = random.Random(1)
    got = set()
    for _ in range(3000):
        s = engine.Story(engine.Profile(route="lu"))
        while True:
            v = s.view()
            if v.kind == "ending":
                got.add(v.ending["id"])
                break
            if v.kind == "choice":
                assert v.options
                s.choose(rng.choice(v.options)[0])
            else:
                s.advance()
        if got == set(script_bl.ENDING_BY_ID):
            break
    assert got == set(script_bl.ENDING_BY_ID)


def test_bl_route_is_peers_and_stays_non_explicit():
    """陸星野是平輩同屆、沒有考核權;純愛向,不寫露骨內容。"""
    from cmuh_common.romance import script_bl
    text = " ".join(str(x) for ch in script_bl.CHAPTERS for n in ch for x in n[1:] if isinstance(x, str))
    assert "同屆" in text or "同期" in text
    for word in ("床上", "脫掉", "裸", "做愛"):
        assert word not in text



# ── 後日談(使用者 2026-12-08:後續銜接) ────────────────────────────────

def test_epilogue_plays_after_ending_and_returns(monkeypatch):
    assert all(e.get("after") for k, e in engine.ALL_ENDINGS.items()
               if k in ("true", "mite", "abroad", "sweet", "lu_true", "lu_together", "lu_wait", "lu_sweet"))
    for e in engine.ALL_ENDINGS.values():                     # 後日談沒有選項：台詞/旁白/背景，和依先前的選擇換句話
        assert all(n[0] in ("t", "bg", "n", "s", "if", "goto", "label") for n in e.get("after", []))
    s = engine.Story()
    assert _play(s, TRUE_PATH_NO_QUIZ) == "true"
    v = s.view()
    assert v.kind == "ending" and v.after
    assert s.start_epilogue() and s.view().kind == "title"
    n = 0
    while s.view().kind != "ending":
        s.advance()
        n += 1
        assert n < 100
    assert n >= 5 and not s.view().after and not s.start_epilogue()   # 看完就不再出現按鈕
    miss = engine.Story()
    miss.ch, miss.pos = 6, len(script.CH7) - 1
    assert miss.view().ending["id"] == "missed" and not miss.view().after


def test_window_epilogue_button(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        s = engine.Story()
        _play(s, TRUE_PATH_NO_QUIZ)
        w._start(s)
        labels = [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]
        assert "看後日談" in labels
        w.play_epilogue()
        assert w.view.kind == "title" and "後日談" in w.view.text
    finally:
        w.close()


def test_legacy_gu_save_resumes_on_the_same_node():
    """外審:第一版存檔(沒有 rev)停在新橋段之後,升級後要落在同一個節點,不能重播選項。"""
    # 第一版第 6 章位置 16 是「三個月來…」那句;這一版前面插了 3 個節點(披外套),同一句在 19
    old = {"profile": {"name": "小芸", "me": "f", "li": "m"}, "ch": 5, "pos": 16,
           "stats": {}, "flags": ["asked_stay"], "bg": "rooftop_night", "log": []}
    s = engine.Story.from_dict(old)
    assert s is not None and s.pos == 19
    v = s.view()
    assert v.kind != "choice" and "三個月來" in v.text
    old["pos"] = 9                                                # 插入點之前的台詞不動
    s = engine.Story.from_dict(old)
    assert s is not None and s.pos == 9
    again = engine.Story.from_dict(s.to_dict())                   # 新版存檔(有 rev)不再換算
    assert again is not None and again.pos == 9
    assert script.legacy_pos(6, 32) == 32 and script.legacy_pos(6, 33) == 39   # 第 7 章「好」之後插了擁抱場景
    mid = {"profile": {"name": "小芸", "me": "f", "li": "m", "route": "gu"}, "ch": 1, "pos": 35,
           "stats": {}, "flags": [], "bg": "meeting", "log": []}           # 候選版(有 route、沒有 rev)已是新劇本
    s = engine.Story.from_dict(mid)
    assert s is not None and s.pos == 35
    assert script.legacy_pos(0, 10) == 10


def test_new_game_dialog_shows_lu_on_bl_route(tk_root, tmp_path):
    """選陸星野篇時不顯示性別選項(使用者 2026-12-09:不標示 BL),切回來還原顧言澈／顧言汐與原本的選擇。"""
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.new_game_dialog()
        ng = w._new_game
        ng["li"].set("f")
        ng["on_route"]()                                          # 再點一次已選的顧言澈篇:選擇不能被重設
        assert ng["li"].get() == "f"
        ng["route"].set("lu")
        ng["on_route"]()
        tk_root.update()
        assert ng["li"].get() == "m" and ng["me"].get() == "m"
        assert not any(b.winfo_ismapped() for b in ng["li_btns"])
        texts = [c.cget("text") for c in ng["dialog"].winfo_children()[0].winfo_children() if "text" in c.keys()]
        assert not any("BL" in str(t) for t in texts) and not any(b.winfo_ismapped() for b in ng["me_btns"])
        ng["route"].set("gu")
        ng["on_route"]()
        tk_root.update()
        assert ng["li_btns"][0].cget("text") == "顧言澈（男）" and ng["li"].get() == "f"
        assert all(b.winfo_ismapped() for b in ng["li_btns"] + ng["me_btns"])
        ng["route"].set("lu")
        ng["on_route"]()
        ng["go"]()
        assert w.story is not None and w.story.profile.route == "lu" and w.story.profile.li == "m"
    finally:
        w.close()
