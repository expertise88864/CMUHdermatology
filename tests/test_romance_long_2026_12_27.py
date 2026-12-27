# -*- coding: utf-8 -*-
"""長篇《先欠著》與閱讀上的改動（使用者 2026-12-27）：每一條路都走得完、選擇都有人記得、快進只跳讀過的、回到讀過的章。"""
import itertools
import json
import os
import re
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.romance import assets, engine, photos, scenes, script_long_bai as long_bai, script_s2, slots  # noqa: E402

FLAG_KEYS = ("flag", "noflag")


def _flags(cond, out):
    for key, value in (cond or {}).items():
        if key == "any":
            for sub in value:
                _flags(sub, out)
        elif key in FLAG_KEYS:
            out.update([value] if isinstance(value, str) else value)
    return out


def _as_set(fx):
    value = (fx or {}).get("flag", [])
    return {value} if isinstance(value, str) else set(value)


def _walk(chapter, stats, flags):
    """從一章的開頭走過每一種選法：[(走完時的累積, 旗標, 走過的節點, 讀到的字數)]"""
    labels = {node[1]: i for i, node in enumerate(chapter) if node[0] == "label"}
    out, todo = [], [(0, dict(stats), frozenset(flags), (), 0)]
    while todo:
        pos, st, fl, path, chars = todo.pop()
        assert len(path) < 2000, "繞圈了"
        if pos >= len(chapter):
            out.append((st, fl, path, chars))
            continue
        node, path = chapter[pos], (*path, pos)
        kind = node[0]
        if kind == "choice":
            shown = [o for o in node[1] if engine.check(o.get("need"), st, fl)]
            assert 2 <= len(shown) <= 4, node
            for o in shown:
                todo.append((labels[o["goto"]], st, fl | _as_set(o.get("fx")), path, chars + sum(len(x["text"]) for x in shown)))
        elif kind == "goto":
            todo.append((labels[node[1]], st, fl, path, chars))
        elif kind == "if":
            todo.append((labels[node[2]] if engine.check(node[1], st, fl) else pos + 1, st, fl, path, chars))
        elif kind == "set":
            st = {k: v + node[1].get(k, 0) for k, v in st.items()}
            todo.append((pos + 1, st, fl | _as_set(node[1]), path, chars))
        else:
            chars += len(node[1]) if kind == "n" else len(node[3]) if kind == "s" else 0
            todo.append((pos + 1, st, fl, path, chars))
    return out


@pytest.fixture(scope="module")
def every_path():
    """一章一章走完全部的組合；兩條路只要後面會讀的東西一樣，就當作同一條。"""
    later = [set() for _ in range(len(long_bai.CHAPTERS) + 1)]
    for e in long_bai.ENDINGS:
        _flags(e["need"], later[-1])
    for i in range(len(long_bai.CHAPTERS) - 1, -1, -1):
        later[i] = set(later[i + 1])
        for node in long_bai.CHAPTERS[i]:
            for o in node[1] if node[0] == "choice" else ():
                _flags(o.get("need"), later[i])
            if node[0] == "if":
                _flags(node[1], later[i])
    states = {(tuple(long_bai.START_STATS.items()), frozenset())}
    visited, lengths, reached = [], [], {}
    for i, chapter in enumerate(long_bai.CHAPTERS):
        nodes, sizes, after = set(), [], set()
        for stats, flags in states:
            for st, fl, path, chars in _walk(chapter, dict(stats), flags):
                nodes.update(path)
                sizes.append(chars)
                after.add((tuple(st.items()), frozenset(fl & later[i + 1])))
                if i == len(long_bai.CHAPTERS) - 1:
                    reached.setdefault(engine.ending_for(st, fl, long_bai)["id"], []).append((st, fl))
        visited.append(nodes)
        lengths.append(sizes)
        states = after
    return visited, lengths, reached


def test_every_line_and_every_ending_can_be_reached(every_path):
    visited, _lengths, reached = every_path
    for i, chapter in enumerate(long_bai.CHAPTERS):
        missed = [chapter[p] for p in range(len(chapter)) if p not in visited[i] and chapter[p][0] not in ("goto", "label")]
        assert not missed, (i + 1, missed)
    assert set(reached) == {e["id"] for e in long_bai.ENDINGS} and len(reached) == 5


def test_every_choice_is_remembered_somewhere():
    """選了會設旗標的，每一個選擇至少有一處讀它；沒有讀的旗標只能是那一組裡「其他都不是」的那一個。"""
    read = set()
    for e in long_bai.ENDINGS:
        _flags(e["need"], read)
    groups, made = [], set()
    for node in itertools.chain.from_iterable(long_bai.CHAPTERS):
        if node[0] == "choice":
            for o in node[1]:
                _flags(o.get("need"), read)
            groups.append([_as_set(o.get("fx")) for o in node[1]])
            made |= set().union(*groups[-1])
        elif node[0] == "if":
            _flags(node[1], read)
        elif node[0] == "set":
            made |= _as_set(node[1])
    assert read <= made, "讀了從來沒有設過的旗標"
    for group in groups:
        silent = [flags for flags in group if flags and not flags & read]
        assert len(silent) <= 1, group
        assert any(flags & read for flags in group) or not any(group), group


def test_pictures_and_places_exist():
    known = {key[3:] for key in assets.INDEX if key.startswith("cg/")}
    used = set()
    for node in itertools.chain.from_iterable([*long_bai.CHAPTERS, *long_bai.AFTER.values()]):
        if node[0] == "bg":
            used.add(node[1])
            assert node[1] in scenes.SCENES
        if node[0] in ("n", "s") and isinstance(node[-1], dict):
            for cg in (node[-1]["cg"], node[-1].get("f", "")):
                assert not cg or cg in known, cg
    assert set(long_bai.PLACES) <= used


def test_a_woman_does_not_see_herself_drawn_as_a_man():
    def shown(me):
        story = engine.Story(engine.Profile(name="小芸", me=me, route=engine.LONG_BAI))
        story.flags, seen = {"kiss"}, set()
        story.ch = 7                                     # 她家：背後抱住、留下來
        for _ in range(200):
            view = story.view()
            seen.add(story.cg)
            if story.ch != 7:
                return seen
            if view.kind == "choice":
                story.choose(view.options[0][0])
            else:
                story.advance()
        raise AssertionError("走不完")
    assert {"s2_bai_backhug", "s2_bai_night"} <= shown("m")
    assert not {"s2_bai_backhug", "s2_bai_night"} & shown("f")


def test_a_chapter_is_a_short_sitting(every_path):
    _visited, lengths, _reached = every_path
    assert len(long_bai.MINUTES) == len(long_bai.CHAPTERS) == len(long_bai.RECAPS) == len(long_bai.CHAPTER_NAMES)
    for i, sizes in enumerate(lengths):
        minutes = max(sizes) / 350 + 1.2                 # 每一下點擊也要時間，抓一分多鐘
        assert 1.5 <= minutes <= 5 and abs(minutes - long_bai.MINUTES[i]) <= 1.3, (i + 1, minutes)


def test_the_prose_keeps_to_the_owners_limits():
    """臉紅心動為止；不是每一句都用刪節號開頭；主角自己也講話；一句放得進對話框。"""
    nodes = [x for x in itertools.chain.from_iterable([*long_bai.CHAPTERS, *long_bai.AFTER.values()]) if x[0] in "ns"]
    lines = [x[1] if x[0] == "n" else x[3] for x in nodes]
    text = "".join(lines)
    for word in ("裸", "脫掉", "床上", "解開", "釦子", "扣子", "鎖骨", "喘", "紅印"):
        assert word not in text, word
    assert not [t for t in lines if t.startswith("……")] and "——" not in text
    assert sum(x[0] == "s" and x[1] == "me" for x in nodes) > 80
    assert max(map(len, lines)) <= 110
    assert not re.search(r"[A-Za-z]{3,}", re.sub(r"\{\w+\}", "", text))


def test_season_two_dates_stop_at_blushing():
    text = json.dumps([script_s2.CHAPTERS, script_s2.ENDINGS], ensure_ascii=False)
    for word in ("釦子", "紅印", "鎖骨", "解開他的領帶", "我想要你。", "膝窩慢慢往上"):
        assert word not in text, word


# ── 回到讀過的一章 ──
def _forward(story, chapter, pick=0):
    for _ in range(3000):
        view = story.view()
        if story.ch >= chapter or view.kind == "ending":
            return
        if view.kind == "choice":
            story.choose(view.options[min(pick, len(view.options) - 1)][0])
        else:
            story.advance()
    raise AssertionError("走不到")


def test_going_back_restores_what_was_true_then():
    story = engine.Story(engine.Profile(name="小芸", route=engine.LONG_BAI))
    _forward(story, 5)
    before = set(story.marks[2][1])
    assert before and before < story.flags and sorted(story.marks) == [0, 1, 2, 3, 4, 5]
    again = engine.Story.from_dict(json.loads(json.dumps(story.to_dict())))
    assert again.marks == story.marks and not again.go_to(9)
    assert again.go_to(2) and again.ch == 2 and again.flags == before
    assert again.view().kind == "title" and 5 in again.marks           # 後面讀過的還可以跳回去


def test_a_save_from_before_can_still_change_the_date():
    story = engine.Story(engine.Profile(name="小芸", route=engine.SEASON2))
    _forward(story, 11)
    old = story.to_dict()
    del old["marks"]
    again = engine.Story.from_dict(old)
    assert again is not None and again.ch == story.ch and again.pos == story.pos and again.flags == story.flags
    assert script_s2.FIRST_DATE_CH - 1 in again.marks and again.unmarked
    assert again.go_to(script_s2.FIRST_DATE_CH - 1)
    assert not [f for f in again.flags if f.startswith(("route_", "date_", "kiss_"))]
    _forward(again, 10)                                               # 第九章重走一次，選得到人
    assert [f for f in again.flags if f.startswith("route_")] or "alone" in again.flags


@pytest.mark.parametrize("marks", [[], {"x": 1}, {"2": None}, {"2": [1, 2]}, {"99": [{}, []]}, {"-1": [{}, []]}, "壞"])
def test_unreadable_marks_are_dropped(marks):
    data = engine.Story(engine.Profile(name="小芸", route=engine.LONG_BAI)).to_dict() | {"marks": marks}
    assert sorted(engine.Story.from_dict(data).marks) == [0]


# ── 讀過的句子 ──
def test_read_lines_survive_and_merge(tmp_path):
    path = str(tmp_path / "romance_read.json")
    assert engine.load_read(path) == set()
    assert engine.save_read(path, {1, 2 ** 32 - 1}) and engine.save_read(path, {7})
    assert engine.load_read(path) == {1, 7, 2 ** 32 - 1}
    (tmp_path / "romance_read.json").write_text('{"lines": "zz"}', encoding="utf-8")
    assert engine.load_read(path) == set()


@pytest.fixture
def window(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    made = []

    def make():
        w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
        w.settings["speed"] = "instant"
        made.append(w)
        return w
    yield make
    for w in made:
        w.close()


def _start_long(w):
    w.show_title()
    w.new_slot_dialog(slots.LONG_SLOT)
    w._new_slot["go"]()
    return w.story


def _pump(tk_root, until, seconds=8):
    end = time.time() + seconds
    while time.time() < end and not until():
        tk_root.update()
        time.sleep(.01)
    assert until()


def test_skip_stops_at_the_first_new_line(tk_root, window):
    w = window()
    _start_long(w)
    for _ in range(5):
        w.next()
    there = w.story.pos
    w.story.go_to(0)
    w.render()
    w.toggle_skip()
    _pump(tk_root, lambda: not w._skip)
    assert (w.story.ch, w.story.pos) == (0, there) and w.cv.find_withtag("toast")
    w.settings["skip"] = "all"
    w.toggle_skip()
    _pump(tk_root, lambda: w.view.kind == "choice", 15)
    assert w.story.pos > there


def test_read_lines_are_kept_for_the_next_time(window):
    w = window()
    _start_long(w)
    for _ in range(4):
        w.next()
    w.hide()
    assert len(window()._read) == 4


def test_the_long_story_has_its_own_save_and_bookmark(window, tmp_path):
    from cmuh_common import game_saves
    w = window()
    w.bookmarks = str(tmp_path / "saves.json")
    assert _start_long(w).profile.route == engine.LONG_BAI and w.slot == slots.LONG_SLOT
    _forward(w.story, 1)
    w.render()
    w.hide()
    assert slots.read(slots.slot_path(w.save_path, 1)).state == "empty"
    (slot, row), = game_saves.saved(w.bookmarks)
    assert slot == "romance:3" and row["note"].startswith("先欠著")
    again = window()
    again.switch_to("romance:3")
    assert again.story.ch == 1 and again.story.profile.route == engine.LONG_BAI


def test_a_new_chapter_waits_and_can_be_left_there(tk_root, window):
    w = window()
    _start_long(w)
    _forward(w.story, 1)
    w.render()
    assert w._at_break()
    w.toggle_auto()
    end = time.time() + 1.5
    while time.time() < end:
        tk_root.update()
        time.sleep(.01)
    assert w._at_break() and w._auto                                   # 自動播放也在這裡等
    w.next()
    assert not w._at_break()


def test_a_shared_background_is_named_for_this_story(window):
    w = window()
    _start_long(w)
    while w.story.bg != "vending_night":
        view = w.story.view()
        if view.kind == "choice":
            w.story.choose(view.options[0][0])
        else:
            w.story.advance()
    w.render()
    texts = [w.cv.itemcget(i, "text") for i in w.cv.find_withtag("bg") if w.cv.type(i) == "text"]
    assert "急診後門" in texts and scenes.SCENES["vending_night"]["name"] not in texts


def test_the_chapter_list_goes_back_and_forward(window):
    w = window()
    _start_long(w)
    _forward(w.story, 3)
    w.render()
    w.show_chapters()
    w._chapters["go"](1)
    assert w.story.ch == 1 and w.view.kind == "title"
    w.show_chapters()
    w._chapters["go"](3)
    assert w.story.ch == 3


def test_a_recap_after_some_days(window, monkeypatch):
    w = window()
    _start_long(w)
    _forward(w.story, 4)
    w.next()
    w.show_title()
    w.open_slot(slots.LONG_SLOT)
    assert w._recap == ""                                              # 剛剛才看過，不用提
    w.show_title()
    now = time.time()
    monkeypatch.setattr("cmuh_common.romance.ui.time.time", lambda: now + 5 * 86400)
    w.open_slot(slots.LONG_SLOT)
    pos = w.story.pos
    assert w._recap == long_bai.RECAPS[4]
    w.next()
    assert w._recap == "" and w.story.pos == pos                       # 看完前情，停在原來那一句


@pytest.mark.parametrize("percent", [100, 125, 150])
def test_the_bar_below_shows_every_button_whole(tk_root, window, percent):
    """下面那一列不可以比畫面寬，六顆按鈕都要有自己要的大小；視窗被擠小時，先縮的是說明。"""
    before = tk_root.tk.call("tk", "scaling")
    tk_root.tk.call("tk", "scaling", percent / 100 * 96 / 72)
    try:
        w = window()
        w.win.update()
        bar = w._foot_text.master
        buttons = [b for b in bar.winfo_children() if b.winfo_class() == "TButton"]
        assert [b.cget("text") for b in buttons] == ["回標題", "設定", "結局收集", "狀態", "對話紀錄", "章節"]
        assert bar.winfo_reqwidth() <= int(w.cv.cget("width"))
        assert w._foot_text.winfo_width() >= w._foot_text.winfo_reqwidth()
        w.win.geometry(f"{int(w.cv.cget('width')) - 120}x{w.win.winfo_reqheight() - 40}")
        w.win.update()
        for b in buttons:
            assert b.winfo_width() >= b.winfo_reqwidth() and b.winfo_height() >= b.winfo_reqheight(), b.cget("text")
            assert b.winfo_rooty() + b.winfo_height() <= w.win.winfo_rooty() + w.win.winfo_height()
    finally:
        tk_root.tk.call("tk", "scaling", before)


def test_serious_lines_do_not_borrow_a_smile(monkeypatch):
    monkeypatch.setattr(photos.cg_pack, "ready", lambda name: True)
    assert photos.borrowed(long_bai.FACES[("bai", "sad")], "clinic") == "s2_bai_chair"
    assert photos.borrowed(long_bai.FACES[("bai", "sad")], "home_bai") == "s2_bai_afterkiss"
    assert photos.borrowed(None, "clinic") is None
    monkeypatch.setattr(photos.cg_pack, "ready", lambda name: False)
    assert photos.borrowed(long_bai.FACES[("bai", "sad")], "clinic") is None     # 還沒下載好：照平常的規則挑
    assert all(name in photos.FACE_BOX for pair in long_bai.FACES.values() for name in pair if name)
