# -*- coding: utf-8 -*-
"""《白袍之下》第二季(使用者 2026-12-09 交接與定案;同日晚上改成「先認識全部人、再選定一人約會」):
認識 8 章 → 長椅之夜選定 → 4 次約會;兩個存檔槽、寫實人物照、舊版故事保留。"""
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


def _flags(o):
    f = o.get("fx", {}).get("flag", [])
    return f if isinstance(f, list) else [f]


def _gain(o, pid):
    return o.get("fx", {}).get(pid, 0)


def _play(target, me, *, close=True, bold=True, also=()):
    """朝一個人走:認識期對他/她心動、對別人冷淡(also 裡的人回一般);第九章回覆他/她、約會選大膽的;
    close=False 在最後選慢慢來。"""
    s = engine.Story(engine.Profile(name="測試", me=me, route=engine.SEASON2))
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
            goto, flags = o.get("goto", ""), _flags(o)
            if s.ch < 9 and not any(x.get("goto") == "c9_alone" for x in raw):
                who = _who(raw)
                if who == target:
                    return _gain(o, target)
                return -abs(_gain(o, who) - script_s2.PLAIN) if who in also else -_gain(o, who)
            if goto == f"c9_{target}":
                return 100
            if f"close_{target}" in flags:
                return 90 if close else -90
            if goto == f"{target}4n":
                return -50 if close else 95
            if f"slow_{target}" in flags:
                return -80
            if f"kiss_{target}" in flags:
                return 60 + _gain(o, target)
            return _gain(o, target) * (10 if bold else -10)
        s.choose(max((i for i, _t in v.options), key=score))
    raise AssertionError("走不完")


def _who(raw):
    """一次自然對話是對誰說的(選項裡有心動值的那個人)。"""
    return next(k for o in raw for k in o.get("fx", {}) if k != "flag")


def _to_menu(s):
    for _ in range(5000):
        v = s.view()
        if v.kind == "choice" and s.ch == 8 and any(o.get("goto") == "c9_alone" for o in s._nodes()[s.pos][1]):
            return v
        if v.kind == "choice":
            raw = s._nodes()[s.pos][1]
            s.choose(min((i for i, _t in v.options), key=lambda i, raw=raw: _gain(raw[i], _who(raw))))
        else:
            s.advance()
    raise AssertionError("到不了第九章")


# ── 劇本 ──────────────────────────────────────────────────────────────

def test_meet_everyone_then_four_dates_with_fifteen_people():
    assert len(script_s2.CHAPTERS) == 13 == len(script_s2.CHAPTER_NAMES)
    assert [ch[0][1].split("　")[1] for ch in script_s2.CHAPTERS] == script_s2.CHAPTER_NAMES
    assert len(PEOPLE) == 15 and len(MALE) == 7
    ids = {e["id"] for e in script_s2.ENDINGS}
    assert len(ids) == 31 and script_s2.ENDINGS[-1]["need"] == {}
    for p in PEOPLE:
        assert {f"s2_{p}_true", f"s2_{p}_slow"} <= ids
        assert [n[1] for n in engine.ALL_ENDINGS[f"s2_{p}_true"]["after"] if n[0] == "bg"] == ["home_morning"]
    assert engine.SEASON2 in engine.ROUTES and engine.SEASON2 not in engine.LEGACY_ROUTES
    assert len(engine.LEGACY_ROUTES) == 8


def test_meeting_chapters_read_answers_instead_of_asking_interest():
    """使用者 2026-12-10:不要直接問「感興趣/保持同事距離」——每個人兩次自然對話,
    回應分心動/一般/冷淡(選項上不標示),由故事暗中推估。"""
    seen: dict = {p: 0 for p in PEOPLE}
    first_warm = []
    for ch in script_s2.CHAPTERS[:9]:
        for n in ch:
            if n[0] != "choice" or any(o.get("goto", "").startswith("c9_") for o in n[1]):
                continue
            who = _who(n[1])
            gains = sorted(_gain(o, who) for o in n[1])
            assert len(n[1]) == 3 and gains == [0, script_s2.PLAIN, script_s2.WARM], n
            for o in n[1]:
                assert set(o.get("fx", {})) <= {who, "flag"}, o
                for word in ("感興趣", "有興趣", "同事距離"):
                    assert word not in o["text"], o["text"]
                assert not o["text"].endswith("）") or o["text"].startswith("（"), o["text"]   # 沒有括號標籤
            first_warm.append(max(range(3), key=lambda i, n=n, who=who: _gain(n[1][i], who)))
            seen[who] += 1
    assert seen == {p: 2 for p in PEOPLE}
    assert len(set(first_warm)) == 3                      # 心動的回應不會總在同一個位置
    text = _texts()
    assert "感興趣" not in text and "保持同事距離" not in text


def test_second_meeting_remembers_a_warm_first_answer():
    warm = engine.Story(engine.Profile(route=engine.SEASON2))
    cool = engine.Story(engine.Profile(route=engine.SEASON2))
    for s, pick in ((warm, max), (cool, min)):
        while s.ch < 1 or s.view().kind != "say" or s.view().speaker != "bai":
            v = s.view()
            if v.kind == "choice":
                raw = s._nodes()[s.pos][1]
                s.choose(pick((i for i, _t in v.options), key=lambda i, raw=raw: _gain(raw[i], _who(raw))))
            else:
                s.advance()
    assert "蘿蔔糕" in warm.view().text and "蘿蔔糕" not in cool.view().text
    assert warm.stats["bai"] == script_s2.WARM and cool.stats["bai"] == 0


def test_every_date_has_heart_racing_choices_for_every_person():
    """選定之後每個人都有四次約會,每次至少一個選擇;第三次有吻、第四次要雙方明確說要。"""
    for k, ch in enumerate(script_s2.CHAPTERS[9:], start=1):
        for p in PEOPLE:
            start = next(i for i, n in enumerate(ch) if n == ("label", f"d{k}_{p}"))
            end = next(i for i, n in enumerate(ch) if i > start and n[0] == "label" and n[1].startswith(f"d{k}_")
                       and not n[1].startswith(f"d{k}_{p}"))
            block = ch[start:end]
            assert any(n[0] == "choice" for n in block), (k, p)
            lines = [n for n in block if n[0] == "s" and n[1] == p]
            assert len(lines) >= 2, (k, p)
            if k == 3:
                assert any(f"kiss_{p}" in _flags(o) for n in block if n[0] == "choice" for o in n[1])
            if k == 4:
                assert any(f"close_{p}" in _flags(o) for n in block if n[0] == "choice" for o in n[1])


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
    for word in ("吻", "解開", "留下來", "今天晚上"):                      # 成熟向:親密寫到關鍵處淡出
        assert word in text, word


def test_no_route_picker_and_no_score_display():
    assert script_s2.STAT_NAMES == {} and "aff" not in script_s2.START_STATS
    assert set(script_s2.START_STATS) == set(PEOPLE)


# ── 走法 ──────────────────────────────────────────────────────────────

def test_every_person_has_a_true_and_slow_ending_for_both_player_genders():
    """不論主角選男生或女生,十五位(男女)都追得到;也都能在最後選慢慢來。
    只對一個人心動時,第九章就是他/她主動來約,別人不會被硬塞進來。"""
    for p in PEOPLE:
        for me in engine.GENDERS:
            end, s = _play(p, me)
            assert end == f"s2_{p}_true", (p, me, end)
            assert {f"lean_{p}", f"route_{p}", f"kiss_{p}", f"close_{p}"} <= s.flags
            assert not any(f.startswith(("lean_", "route_")) and not f.endswith(f"_{p}") for f in s.flags)
            end, s = _play(p, me, close=False)
            assert end == f"s2_{p}_slow" and f"close_{p}" not in s.flags, (p, me, end)


def test_slowing_down_at_the_first_kiss_means_no_night():
    s = engine.Story(engine.Profile(route=engine.SEASON2))
    s.flags = {"lean_lin", "route_lin", "slow_lin"}
    s.ch, s.pos = 12, 0
    seen = []
    while s.view().kind != "ending":
        v = s.view()
        assert v.kind != "choice", "慢慢來之後不再問要不要留下來"
        seen.append(v.text)
        s.advance()
    assert s.ending == "s2_lin_slow" and not any("留下來" in t for t in seen)


def test_the_strongest_feeling_writes_first_and_others_wait_in_the_inbox():
    """心動值最高的人主動傳訊息(排在最前面);其他心動過的人也能由你先開口;只是一般回應的人不會出現。"""
    s = engine.Story(engine.Profile(route=engine.SEASON2))
    s.stats.update({"bai": 4, "lin": 3, "zhu": 2, "xia": 1})
    s.ch, s.pos = 8, 0
    v = _to_menu(s)
    raw = s._nodes()[s.pos][1]
    gotos = [raw[i]["goto"] for i, _t in v.options]
    assert gotos == ["c9_bai", "c9_more", "c9_alone"]
    assert "lean_bai" in s.flags and "lean_lin" not in s.flags
    assert "回覆白芷" in v.options[0][1]
    s.choose(v.options[1][0])                                        # 其他對話框 → 門診與切片室 → 林煦
    assert [t for _i, t in s.view().options] == ["門診與切片室的人", "（回到最上面）"]
    s.choose(s.view().options[0][0])
    assert [t for _i, t in s.view().options] == ["點開和林煦的對話框", "（再想想）"]
    s.choose(s.view().options[0][0])
    s.view()
    assert {"route_lin", "date_lin"} <= s.flags and "route_bai" not in s.flags


def test_a_tie_means_both_write_and_you_decide():
    s = engine.Story(engine.Profile(route=engine.SEASON2))
    s.stats.update({"tao": 6, "he": 6, "lu": 3})
    s.ch, s.pos = 8, 0
    v = _to_menu(s)
    raw = s._nodes()[s.pos][1]
    assert [raw[i]["goto"] for i, _t in v.options] == ["c9_tao", "c9_he", "c9_more", "c9_alone"]
    assert {"lean_tao", "lean_he"} <= s.flags and "lean_lu" not in s.flags


def test_moved_by_everyone_still_fits_on_one_screen():
    """對每個人都心動:最多 LEAN_MAX 位同時傳訊息(較晚認識的優先),每一頁選項不超過 5 個。"""
    s = engine.Story(engine.Profile(route=engine.SEASON2))
    for _ in range(5000):
        v = s.view()
        if v.kind == "choice":
            raw = s._nodes()[s.pos][1]
            assert len(v.options) <= 5
            if any(o.get("goto") == "c9_alone" for o in raw):
                break
            s.choose(max((i for i, _t in v.options), key=lambda i, raw=raw: _gain(raw[i], _who(raw))))
        else:
            s.advance()
    assert all(s.stats[p] == 2 * script_s2.WARM for p in PEOPLE)
    assert {f for f in s.flags if f.startswith("lean_")} == {"lean_he", "lean_wen", "lean_fang"}
    assert len(v.options) == 5


def test_kind_to_everyone_but_never_moved_is_friendship():
    """每個人都只回一般(或冷淡):手機很安靜,只能收起來走友誼線。"""
    s = engine.Story(engine.Profile(route=engine.SEASON2))
    for _ in range(5000):
        v = s.view()
        if v.kind == "ending":
            break
        if v.kind == "choice":
            raw = s._nodes()[s.pos][1]
            if s.ch == 8 and any(o.get("goto") == "c9_alone" for o in raw):
                assert len(v.options) == 1 and "lean_none" in s.flags
            else:
                who = _who(raw) if s.ch < 9 else None
                if who:
                    s.choose(next(i for i, _t in v.options if _gain(raw[i], who) == script_s2.PLAIN))
                    continue
            s.choose(v.options[0][0])
        else:
            s.advance()
    assert s.ending == "s2_friends" and "alone" in s.flags
    assert max(s.stats.values()) == 2 * script_s2.PLAIN < script_s2.LEAN_AT


def test_old_season_two_saves_restart_their_chapter_and_keep_feelings():
    w, pl = script_s2.WARM, script_s2.PLAIN
    old = {"rev": 2, "profile": {"name": "舊", "me": "m", "li": "f", "route": "s2"}, "ch": 10, "pos": 57,
           "stats": {"bai": 3}, "flags": ["inv_bai", "date_bai", "breakfast"], "cg": "s2_bai_nod"}
    s = engine.Story.from_dict(old)                                  # 第 1 版(沒有 srev)
    assert s is not None and (s.ch, s.pos) == (8, 0) and s.cg == ""
    assert s.stats["bai"] == w + pl and "date_bai" not in s.flags and s.view().kind == "title"
    mid = {**old, "ch": 3, "pos": 12, "flags": ["inv_bai", "inv_liao"]}
    s = engine.Story.from_dict(mid)
    assert (s.ch, s.pos) == (3, 0)
    assert s.stats["bai"] == w + pl and s.stats["liao"] == 0          # 第 4 章的人:重玩時再決定(外審第 1 輪)
    first = engine.Story.from_dict({**old, "ch": 0, "pos": 30})
    assert first.stats["bai"] == 0                                   # 回到第一章:白芷的對話要重來
    assert engine.Story.from_dict({**old, "ch": 99}) is None          # 舊版也不可能的位置:壞檔,不當成第 9 章
    assert engine.Story.from_dict({**old, "ch": 0, "pos": 9999}) is None   # 章內位置超出舊版長度(外審第 2 輪)
    assert engine.Story.from_dict({**old, "ch": 11, "pos": 334}) is not None
    again = engine.Story.from_dict(json.loads(json.dumps(s.to_dict())))
    assert again.to_dict()["srev"] == script_s2.SCRIPT_REV and (again.ch, again.pos) == (3, 0)
    # 第 2 版(感興趣/保持同事距離):int_ 算成心動過;約會中的只回到這次約會的開頭
    v2 = {**old, "srev": 2, "ch": 4, "pos": 10, "stats": {"su": 1, "tao": 1}, "flags": ["int_su", "int_tao"]}
    s = engine.Story.from_dict(v2)
    assert (s.ch, s.pos) == (4, 0) and s.stats["su"] == w + pl and s.stats["tao"] == 0
    assert not any(f.startswith("int_") for f in s.flags)
    dating = engine.Story.from_dict({**v2, "ch": 11, "pos": 100, "stats": {"lin": 3},
                                     "flags": ["int_lin", "route_lin", "date_lin", "kiss_lin"]})
    assert (dating.ch, dating.pos) == (11, 0) and "route_lin" in dating.flags and "kiss_lin" not in dating.flags
    night = engine.Story.from_dict({**v2, "ch": 12, "pos": 300, "flags": ["route_lin", "kiss_lin", "close_lin"]})
    assert (night.ch, night.pos) == (12, 0) and "kiss_lin" in night.flags and "close_lin" not in night.flags
    while night.view().kind != "choice":                             # 外審第 1 輪:重來時改選慢慢來,不是真結局
        night.advance()
    raw = night._nodes()[night.pos][1]
    night.choose(next(i for i, o in enumerate(raw) if o.get("goto") == "lin4n"))
    while night.view().kind != "ending":
        night.advance()
    assert night.ending == "s2_lin_slow"
    kiss = engine.Story.from_dict({**v2, "ch": 11, "pos": 50, "flags": ["route_lin", "slow_lin", "kiss_lin"]})
    assert not {"slow_lin", "kiss_lin"} & kiss.flags
    assert engine.Story.from_dict({**v2, "ch": 0, "pos": 33}) is None  # 第 2 版第一章只有 32 個節點
    assert engine.Story.from_dict({**v2, "ch": 12, "pos": 334}) is not None
    assert engine.Story.from_dict({**v2, "srev": script_s2.SCRIPT_REV + 1}) is None


def test_save_roundtrip_in_the_middle_of_season_two():
    s2 = engine.Story(engine.Profile(route=engine.SEASON2, me="m"))
    s2.ch, s2.pos = 6, 2
    back = engine.Story.from_dict(json.loads(json.dumps(s2.to_dict())))
    assert back is not None and back.profile.route == "s2" and back.profile.me == "m"
    assert (back.ch, back.pos) == (6, 2) and back.chapter_title() == "第 7 章　歌名只記得一半"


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
        json.dump({"seq": 9, "story": {"profile": {"route": "s2"}, "ch": 99, "srev": 99}}, f)   # 讀得到但看不懂(較新版本)
    info = slots.read(p)
    assert info.state == "broken" and info.seq == 9
    st, _seq = slots.write(p, _story(0), info.seq)
    assert st == "ok" and os.path.isfile(p + ".unreadable")   # 覆寫前原樣留一份


def test_unversioned_broken_primary_still_restores_the_backup(tmp_path):
    """外審第 1 輪:沒有 srev、位置不可能的主檔(舊版也沒有第 99 章)不能被當成好檔、蓋掉備份。"""
    p = slots.slot_path(str(tmp_path / "romance_save.json"), 1)
    _st, seq = slots.write(p, _story(4), 0)
    slots.write(p, _story(6), seq)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"seq": 9, "story": {"profile": {"route": "s2"}, "ch": 99}}, f)
    info = slots.read(p)
    assert info.state == "restored" and info.story.ch == 4
    with open(p, "w", encoding="utf-8") as f:                          # 章節合理、章內位置不可能
        json.dump({"seq": 9, "story": {"profile": {"route": "s2"}, "ch": 0, "pos": 9999}}, f)
    info = slots.read(p)
    assert info.state == "restored" and info.story.ch == 4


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
        assert photos.photo_name("bai", "f", "blush", "s2_bench") == "ph_bai_blush"       # 害羞照(2026-12-10)
        assert photos.photo_name("bai", "f", "sad", "s2_bench") == "ph_bai_close"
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
