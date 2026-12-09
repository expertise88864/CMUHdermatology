# -*- coding: utf-8 -*-
"""《白袍之下》第二季(使用者 2026-12-09 交接與定案):連續十二章、兩個存檔槽、寫實人物照、舊版故事保留。"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.romance import cg_pack, engine, photos, scenes, script, script_s2, slots  # noqa: E402

PEOPLE = script_s2.PEOPLE
MALE = {"lin", "xia", "cheng", "shen", "gu_m", "lu", "wen"}


def _nodes():
    out = [n for ch in script_s2.CHAPTERS for n in ch]
    return out + [n for e in script_s2.ENDINGS for n in e.get("after", [])]


def _texts():
    return " ".join(str(x) for n in _nodes() for x in n[1:] if isinstance(x, str)) + " ".join(
        o["text"] for n in _nodes() if n[0] == "choice" for o in n[1])


def _play(target, me, close=True):
    """朝一個人走:接受那個人的邀約、選累積最多的、第十一章回覆他/她;close=False 在最後選慢慢來。"""
    s = engine.Story(engine.Profile(name="測試", me=me, route=engine.SEASON2))
    from cmuh_common.romance.script_s2_end import GROUPS
    group = next(k for k, (_g, ppl) in enumerate(GROUPS) if target in [p for p, _n in ppl])
    for _ in range(5000):
        v = s.view()
        if v.kind == "ending":
            return v.ending["id"], s
        if v.kind != "choice":
            s.advance()
            continue
        raw = s._nodes()[s.pos][1]

        def score(i, raw=raw):
            o = raw[i]
            fx, goto = o.get("fx", {}), o.get("goto", "")
            flags = fx.get("flag", [])
            flags = flags if isinstance(flags, list) else [flags]
            if goto == f"c11_g{group}" or goto == f"c11_{target}":
                return 100
            if f"close_{target}" in flags or goto == f"e_{target}_ask":
                return 90 if close else -90
            if goto == f"e_{target}_slow":
                return -50 if close else 95
            return fx.get(target, 0) * 10 + (5 if f"inv_{target}" in flags else 0)
        s.choose(max((i for i, _t in v.options), key=score))
    raise AssertionError("走不完")


# ── 劇本 ──────────────────────────────────────────────────────────────

def test_twelve_continuous_chapters_with_fifteen_people():
    assert len(script_s2.CHAPTERS) == 12 == len(script_s2.CHAPTER_NAMES)
    assert all(ch[0] == ("t", f"第{'一二三四五六七八九十'[i] if i < 10 else '十' + '一二'[i - 10]}章　{script_s2.CHAPTER_NAMES[i]}")
               for i, ch in enumerate(script_s2.CHAPTERS))
    assert len(PEOPLE) == 15 and len(MALE) == 7
    ids = {e["id"] for e in script_s2.ENDINGS}
    assert len(ids) == 31 and script_s2.ENDINGS[-1]["need"] == {}
    for p in PEOPLE:
        assert {f"s2_{p}_true", f"s2_{p}_slow"} <= ids
        assert engine.ALL_ENDINGS[f"s2_{p}_true"].get("after"), p          # 真結局都有成熟向後日談
        after = engine.ALL_ENDINGS[f"s2_{p}_true"]["after"]
        assert [n[1] for n in after if n[0] == "bg"] == ["home_night", "home_morning"], p
    assert engine.SEASON2 in engine.ROUTES and engine.SEASON2 not in engine.LEGACY_ROUTES
    assert len(engine.LEGACY_ROUTES) == 8


def test_everyone_speaks_with_a_photo_and_every_scene_is_painted():
    for n in _nodes():
        if n[0] == "s" and n[1] != "me":
            assert n[1] in script.CAST and photos.has_photo(n[1]), n
        if n[0] == "bg":
            assert n[1] in scenes.SCENES and cg_pack.has(f"bg_{n[1]}"), n
        if n[0] in ("n", "s") and isinstance(n[-1], dict) and n[-1].get("cg"):
            assert cg_pack.has(n[-1]["cg"]), n
    assert script.CAST["boss"]["name"] == "吳主任"                      # 使用者 2026-12-09:不用周主任
    every = " ".join(str(x) for mod in engine.ROUTES.values() for ch in mod.CHAPTERS for n in ch for x in n[1:]
                     if isinstance(x, str))
    assert "周主任" not in every


def test_main_line_is_dermatology_and_mature_but_not_explicit():
    names = [scenes.SCENES[n[1]]["name"] for n in _nodes() if n[0] == "bg"]
    assert sum("皮膚科" in x for x in names) >= 4                         # 門診、切片室、照光室為主線
    text = _texts()
    for word in ("床上", "脫掉", "裸", "做愛", "上床", "周主任"):
        assert word not in text, word
    for word in ("吻", "解開", "那天晚上"):                              # 成熟向:親密寫到關鍵處淡出
        assert word in text, word


def test_no_route_picker_and_no_score_display():
    assert script_s2.STAT_NAMES == {} and "aff" not in script_s2.START_STATS
    assert set(script_s2.START_STATS) == set(PEOPLE)


# ── 走法 ──────────────────────────────────────────────────────────────

def test_every_person_has_a_true_and_slow_ending_for_both_player_genders():
    """不論主角選男生或女生,十五位(男女)都追得到;也都能在最後選慢慢來。"""
    for p in PEOPLE:
        for me in engine.GENDERS:
            end, s = _play(p, me)
            assert end == f"s2_{p}_true", (p, me, end)
            assert {f"inv_{p}", f"date_{p}", f"close_{p}"} <= s.flags
            end, s = _play(p, me, close=False)
            assert end == f"s2_{p}_slow", (p, me, end)
            assert f"close_{p}" not in s.flags


def test_true_ending_needs_a_private_invitation():
    """普通邀約不直接解鎖親密:沒接受過私人邀約,第十二章看不到親密選項。"""
    s = engine.Story(engine.Profile(route=engine.SEASON2))
    s.ch = 11
    s.pos = 0
    s.flags = {"date_bai"}
    s.stats["bai"] = 99
    for _ in range(50):
        v = s.view()
        if v.kind == "choice":
            break
        s.advance()
    assert len(v.options) == 1 and "焦的那面給妳" in v.options[0][1]
    s.choose(v.options[0][0])
    while s.view().kind != "ending":
        s.advance()
    assert s.ending == "s2_bai_slow"


def test_nobody_is_friendship_ending():
    import random
    rng = random.Random(7)
    s = engine.Story(engine.Profile(route=engine.SEASON2))
    for _ in range(5000):
        v = s.view()
        if v.kind == "ending":
            break
        if v.kind == "choice":
            raw = s._nodes()[s.pos][1]
            alone = [i for i, _t in v.options if raw[i].get("goto") in ("c11_g3", "c11_alone")]
            s.choose(alone[-1] if alone else rng.choice(v.options)[0])
        else:
            s.advance()
    assert s.ending == "s2_friends" and "alone" in s.flags


def test_save_roundtrip_in_the_middle_of_season_two():
    end, s = _play("cheng", "m")
    s2 = engine.Story(engine.Profile(route=engine.SEASON2, me="m"))
    s2.ch, s2.pos = 6, 3
    back = engine.Story.from_dict(json.loads(json.dumps(s2.to_dict())))
    assert back is not None and back.profile.route == "s2" and back.profile.me == "m"
    assert back.chapter_title() == "第 7 章　歌名只記得一半"


# ── 存檔槽 ────────────────────────────────────────────────────────────

def _story(ch=2, me="f", name="小芸"):
    s = engine.Story(engine.Profile(name=name, me=me, route=engine.SEASON2))
    s.ch, s.pos = ch, 1
    return s


def test_slots_are_independent_and_keep_a_backup(tmp_path):
    base = str(tmp_path / "romance_save.json")
    p1, p2 = slots.slot_path(base, 1), slots.slot_path(base, 2)
    assert slots.read(p1).state == "empty"
    st, seq = slots.write(p1, _story(2, "m", "阿哲"), 0)
    assert (st, seq) == ("ok", 1)
    st, seq2 = slots.write(p2, _story(8, "f", "小芸"), 0)
    st, seq = slots.write(p1, _story(3, "m", "阿哲"), seq)
    a, b = slots.read(p1), slots.read(p2)
    assert (a.story.ch, a.story.profile.me, b.story.ch, b.story.profile.me) == (3, "m", 8, "f")
    assert a.seq == 2 and os.path.isfile(p1 + ".bak")
    assert slots.summary(a)[:2] == ["阿哲（男生）", "第 4 章　差半張唱片"]


def test_newer_save_from_another_window_is_not_overwritten(tmp_path):
    p = slots.slot_path(str(tmp_path / "romance_save.json"), 1)
    _st, seq = slots.write(p, _story(2), 0)
    other = slots.read(p)
    slots.write(p, _story(5), other.seq)                     # 另一個視窗先存了
    st, kept = slots.write(p, _story(3), seq)                # 這個視窗還拿著舊的 seq
    assert (st, kept) == ("conflict", seq) and slots.read(p).story.ch == 5


def test_broken_slot_restores_from_backup_or_stays_aside(tmp_path):
    p = slots.slot_path(str(tmp_path / "romance_save.json"), 2)
    _st, seq = slots.write(p, _story(4), 0)
    slots.write(p, _story(6), seq)
    with open(p, "w", encoding="utf-8") as f:
        f.write("{壞掉")
    info = slots.read(p)
    assert info.state == "restored" and info.story.ch == 4   # 最近一次有效備份
    os.remove(p + ".bak")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"seq": 9, "story": {"profile": {"route": "s2"}, "ch": 99}}, f)   # 讀得到但看不懂(例如新版)
    info = slots.read(p)
    assert info.state == "broken" and info.seq == 9
    st, _seq = slots.write(p, _story(0), info.seq)
    assert st == "ok" and os.path.isfile(p + ".unreadable")   # 覆寫前原樣留一份


def test_unreadable_slot_is_busy_and_write_failure_keeps_the_file(tmp_path, monkeypatch):
    from cmuh_common import atomic_io
    p = slots.slot_path(str(tmp_path / "romance_save.json"), 1)
    _st, seq = slots.write(p, _story(1), 0)
    before = open(p, encoding="utf-8").read()
    monkeypatch.setattr(atomic_io, "safe_load_json_ex", lambda *a, **k: (None, "error"))
    assert slots.read(p).state == "busy"
    assert slots.write(p, _story(2), seq) == ("error", seq)
    monkeypatch.undo()

    def boom(*a, **k):
        raise PermissionError("唯讀")
    monkeypatch.setattr(atomic_io, "atomic_write_json", boom)
    assert slots.write(p, _story(2), seq) == ("error", seq)
    assert open(p, encoding="utf-8").read() == before


# ── 視窗 ──────────────────────────────────────────────────────────────

def _texts_on(w):
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]


def test_title_has_two_slot_cards_and_new_game_asks_only_name_and_gender(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    base = str(tmp_path / "romance_save.json")
    w = RomanceWindow(tk_root, save_path=base)
    try:
        t = _texts_on(w)
        assert "玩家一" in t and "玩家二" in t and t.count("空的存檔") == 2
        assert not any("舊版故事" in x for x in t)               # 新玩家:沒有舊進度就不顯示
        w.new_slot_dialog(2)
        ng = w._new_slot
        ng["name"].set("阿哲")
        ng["me"].set("m")
        ng["go"]()
        assert w.slot == 2 and w.story.profile.route == "s2" and w.story.profile.me == "m"
        assert w.view.kind == "title" and "八十二號" in w.view.text
        for _ in range(6):
            w.next()
        saved = slots.read(slots.slot_path(base, 2))
        assert saved.story is not None and saved.story.profile.name == "阿哲"
        assert not os.path.isfile(slots.slot_path(base, 1))
        w.show_title()
        t = _texts_on(w)
        assert "阿哲（男生）" in t and "空的存檔" in t and any(x == "繼續" for x in t)
        w.open_slot(2)
        assert w.story.profile.name == "阿哲" and w.slot == 2
    finally:
        w.close()


def test_restart_names_the_slot_and_legacy_progress_is_untouched(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    base = str(tmp_path / "romance_save.json")
    legacy = engine.Story(engine.Profile(name="舊", route="bai"))
    legacy.ch = 2
    with open(base, "w", encoding="utf-8") as f:
        json.dump({"save": legacy.to_dict(), "endings": ["bai_true"]}, f)
    slots.write(slots.slot_path(base, 1), _story(5, "f", "小芸"), 0)
    w = RomanceWindow(tk_root, save_path=base)
    try:
        assert any("舊版故事" in x for x in _texts_on(w))
        w.confirm_restart(1)
        labels = [c.cget("text") for c in w._restart["dialog"].winfo_children()[0].winfo_children()
                  if c.winfo_class() == "TLabel"]
        assert any("玩家一" in x for x in labels) and any("玩家二" in x for x in labels)
        w._restart["go"]()
        w._new_slot["name"].set("新的")
        w._new_slot["go"]()
        w.next()
        assert slots.read(slots.slot_path(base, 1)).story.profile.name == "新的"
        w.show_legacy_title()
        assert any("繼續" in x for x in _texts_on(w))
        data = json.load(open(base, encoding="utf-8"))
        assert data["save"]["profile"]["route"] == "bai" and data["save"]["ch"] == 2
    finally:
        w.close()


def test_slot_ending_keeps_the_slot_and_the_legacy_save(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    base = str(tmp_path / "romance_save.json")
    legacy = engine.Story(engine.Profile(name="舊", route="lu"))
    with open(base, "w", encoding="utf-8") as f:
        json.dump({"save": legacy.to_dict(), "endings": []}, f)
    _end, s = _play("wen", "f")
    w = RomanceWindow(tk_root, save_path=base)
    try:
        w.slot, w._slot_seq = 1, 0
        w._start_story(s)
        assert w.view.kind == "ending"
        data = json.load(open(base, encoding="utf-8"))
        assert "s2_wen_true" in data["endings"] and data["save"]["profile"]["route"] == "lu"
        info = slots.read(slots.slot_path(base, 1))
        assert info.story.ending == "s2_wen_true" and "已完結・休止符以後" in slots.summary(info)
        w.play_epilogue()
        assert w.story.epilogue == "s2_wen_true"
    finally:
        w.close()


def test_save_failure_and_conflict_show_a_banner(tk_root, tmp_path, monkeypatch):
    from cmuh_common.romance.ui import RomanceWindow
    base = str(tmp_path / "romance_save.json")
    w = RomanceWindow(tk_root, save_path=base)
    try:
        w.new_slot_dialog(1)
        w._new_slot["go"]()
        monkeypatch.setattr(slots, "write", lambda path, story, seq: ("error", seq))
        w.next()
        assert any("存檔失敗" in x for x in _texts_on(w))
        monkeypatch.setattr(slots, "write", lambda path, story, seq: ("conflict", seq))
        w._retry_save()
        assert any("較新的進度" in x for x in _texts_on(w))
    finally:
        monkeypatch.undo()
        w.close()


def test_speakers_are_shown_as_photo_cards(tk_root, tmp_path):
    from cmuh_common.romance.ui import CARD_BOTTOM, RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.slot = 1
        w._start_story(engine.Story(engine.Profile(route=engine.SEASON2)))
        for _ in range(30):
            if w.view.kind == "say" and w.view.speaker == "bai" and not w.view.cg:
                break
            w.next()
        assert w._portrait is not None and w._portrait[0] == "bai"
        items = w.cv.find_withtag("char")
        x1, y1, x2, y2 = w.cv.bbox(items[0])
        assert y2 <= (CARD_BOTTOM + 8) * w.k and (x2 - x1) > 200 * w.k
        assert photos.photo_name("bai", "f", "normal", "s2_bench") == "ph_bai_work"
        assert photos.photo_name("bai", "f", "normal", "s2_breakfast") == "ph_bai_off"
        assert photos.photo_name("bai", "f", "blush", "s2_bench") == "ph_bai_close"
        assert photos.photo_name("gu", "m", "normal", "meeting") == "ph_gu_m_work"
        assert photos.photo_name("qiao", "f", "normal", "clinic") is None      # 舊線沒有照片的照舊用插畫
    finally:
        w.close()


# ── 外審第 1 輪:存檔完整性 ────────────────────────────────────────────

def test_recovered_slot_still_continues_after_the_broken_file_was_moved(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    base = str(tmp_path / "romance_save.json")
    p = slots.slot_path(base, 1)
    _st, seq = slots.write(p, _story(4, "f", "小芸"), 0)
    slots.write(p, _story(6, "f", "小芸"), seq)
    with open(p, "w", encoding="utf-8") as f:
        f.write("{壞掉")
    assert slots.read(p).state == "restored"           # 第一次讀:壞檔被另存走,讀回備份
    assert slots.read(p).state == "restored"           # 第二次讀(按「繼續」時):主檔不在了,仍讀備份
    w = RomanceWindow(tk_root, save_path=base)
    try:
        w.open_slot(1)
        assert w.slot == 1 and w.story is not None and w.story.ch == 4
    finally:
        w.close()


def test_start_from_a_stale_card_does_not_overwrite_another_window(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    base = str(tmp_path / "romance_save.json")
    w = RomanceWindow(tk_root, save_path=base)             # 卡片上看到「空的存檔」
    try:
        slots.write(slots.slot_path(base, 1), _story(7, "m", "別人"), 0)   # 另一個視窗開始玩了
        w.new_slot_dialog(1)
        w._new_slot["go"]()
        assert w.story is None                              # 沒有開始,回到主畫面重新看卡片
        assert slots.read(slots.slot_path(base, 1)).story.profile.name == "別人"
        w.confirm_restart(1)                                # 卡片更新後,要按「重新開始」再確認才可以蓋
        w._restart["go"]()
        w._new_slot["go"]()
        assert w.slot == 1 and w.story is not None
    finally:
        w.close()


def test_slot_write_holds_a_cross_process_lock(tmp_path, monkeypatch):
    from contextlib import contextmanager
    p = slots.slot_path(str(tmp_path / "romance_save.json"), 1)
    held = []

    @contextmanager
    def busy(path):
        held.append(path)
        yield False                                         # 另一個程式拿著鎖、逾時
    monkeypatch.setattr(slots, "_lock", busy)
    assert slots.write(p, _story(1), 0) == ("error", 0) and not os.path.exists(p)
    assert held == [p]


def test_shared_file_keeps_newer_legacy_progress_and_merges_endings(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    base = str(tmp_path / "romance_save.json")
    old = engine.Story(engine.Profile(name="舊", route="bai"))
    old.ch = 1
    with open(base, "w", encoding="utf-8") as f:
        json.dump({"save": old.to_dict(), "endings": ["bai_true"]}, f)
    w = RomanceWindow(tk_root, save_path=base)
    try:
        newer = engine.Story(engine.Profile(name="舊", route="bai"))
        newer.ch = 3
        w.settings["speed"] = "instant"
        with open(base, "w", encoding="utf-8") as f:          # 另一個視窗玩舊版故事、又收集了結局
            json.dump({"save": newer.to_dict(), "endings": ["bai_true", "lu_true"]}, f)
        w.new_slot_dialog(1)
        w._new_slot["go"]()
        w.data["endings"] = sorted(set(w.data["endings"]) | {"s2_friends"})
        w.next()
        data = json.load(open(base, encoding="utf-8"))
        assert data["save"]["ch"] == 3                         # 沒有被這個視窗手上的舊進度蓋回去
        assert {"bai_true", "lu_true", "s2_friends"} <= set(data["endings"])
        w.show_title()
        w.close()
        data = json.load(open(base, encoding="utf-8"))
        assert data["save"]["ch"] == 3
    finally:
        if w.exists():
            w.close()


def test_failed_shared_save_is_retried(tk_root, tmp_path, monkeypatch):
    from cmuh_common.romance.ui import RomanceWindow
    base = str(tmp_path / "romance_save.json")
    w = RomanceWindow(tk_root, save_path=base)
    try:
        w.settings["speed"] = "instant"                       # 打字中的第一下只會補完整句,不會往下
        w.new_slot_dialog(1)
        w._new_slot["go"]()
        monkeypatch.setattr(engine, "save_file", lambda *a: False)    # 共用檔暫時被鎖
        w.data["endings"] = ["s2_friends"]
        w.next()
        assert w._shared_sig != w._shared_now()               # 沒寫成功,不能記成存過
        monkeypatch.undo()
        w.next()                                              # 鎖解開:下一步要再寫一次
        assert "s2_friends" in json.load(open(base, encoding="utf-8"))["endings"]
    finally:
        w.close()


# ── 外審第 2 輪 ───────────────────────────────────────────────────────

def test_lock_file_that_cannot_be_opened_fails_closed(tmp_path):
    import stat
    base = str(tmp_path / "romance_save.json")
    p = slots.slot_path(base, 1)
    _st, seq = slots.write(p, _story(2), 0)
    before = open(p, encoding="utf-8").read()
    os.chmod(p + ".lock", stat.S_IREAD)                    # 鎖檔變唯讀:開不起來
    try:
        assert slots.write(p, _story(5), seq) == ("error", seq)
        assert slots.read(p).state == "busy"
        assert open(p, encoding="utf-8").read() == before
        old = {"endings": []}
        open(base, "w", encoding="utf-8").write(json.dumps(old))
        open(base + ".lock", "w").close()
        os.chmod(base + ".lock", stat.S_IREAD)
        assert slots.save_shared(base, {"endings": ["s2_friends"]}, legacy=False) is False
    finally:
        for f in (p + ".lock", base + ".lock"):
            if os.path.exists(f):
                os.chmod(f, stat.S_IWRITE | stat.S_IREAD)


def test_reads_take_the_lock_and_an_unreadable_backup_is_busy(tmp_path, monkeypatch):
    from contextlib import contextmanager

    from cmuh_common import atomic_io
    p = slots.slot_path(str(tmp_path / "romance_save.json"), 1)
    _st, seq = slots.write(p, _story(4), 0)
    slots.write(p, _story(6), seq)
    taken = []

    @contextmanager
    def watch(path):
        taken.append(path)
        yield True
    monkeypatch.setattr(slots, "_lock", watch)
    slots.read(p)
    assert taken == [p]                                     # 讀檔也在鎖內(讀到壞檔會另存走)
    monkeypatch.undo()
    with open(p, "w", encoding="utf-8") as f:
        f.write("{壞掉")
    real = atomic_io.safe_load_json_ex

    def bak_locked(path, default=None, **k):
        if path.endswith(".bak"):
            return default, "error"
        return real(path, default, **k)
    monkeypatch.setattr(atomic_io, "safe_load_json_ex", bak_locked)
    assert slots.read(p).state == "busy"                   # 不可以顯示成空的存檔
    assert slots.read(p).state == "busy"                   # 主檔已被另存走,備份仍讀不到:還是 busy
    monkeypatch.undo()
    assert slots.read(p).state == "restored"
