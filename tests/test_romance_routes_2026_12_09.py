# -*- coding: utf-8 -*-
"""戀愛遊戲新四條路線(使用者 2026-12-09:依交付的立繪做更多故事線,要真正臉紅心跳)回歸測試。

沈岸篇、喬映篇、溫弦篇、寧夏篇:各 5 章、4 種結局,好結局有後日談;主角性別由玩家選,對象性別固定。
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest  # noqa: E402

from cmuh_common.romance import engine, scenes  # noqa: E402

NEW = {"shen": "m", "qiao": "f", "wen": "m", "ning": "f", "bai": "f", "cheng": "m"}   # 後兩條:護理師、個管師


def _play(route, me, rng):
    s = engine.Story(engine.Profile(name="測試", me=me, li="m" if me == "f" else "f", route=route))
    seen = []
    while True:
        v = s.view()
        if v.kind == "ending":
            return v.ending["id"], s, seen
        if v.kind == "choice":
            assert v.options
            s.choose(rng.choice(v.options)[0])
        else:
            seen.append(v)
            s.advance()


@pytest.mark.parametrize("route", sorted(NEW))
def test_new_route_shape_genders_and_endings(route):
    mod = engine.ROUTES[route]
    assert len(mod.CHAPTERS) == 5 and len(mod.ENDINGS) == 4
    assert mod.ENDINGS[0]["hint"] == "真結局" and mod.ENDINGS[-1]["need"] == {}
    assert all(e["id"].startswith(route + "_") for e in mod.ENDINGS)
    assert sum(1 for e in mod.ENDINGS if e.get("after")) == 2
    for me in ("f", "m"):                                         # 主角性別自選、對象固定
        p = engine.Profile(me=me, li="f" if NEW[route] == "m" else "m", route=route)
        assert (p.me, p.li) == (me, NEW[route])
    rng = random.Random(7)
    got = set()
    for _ in range(4000):
        got.add(_play(route, rng.choice("fm"), rng)[0])
        if got == set(mod.ENDING_BY_ID):
            break
    assert got == set(mod.ENDING_BY_ID)                           # 每個結局都玩得到


@pytest.mark.parametrize("route", sorted(NEW))
def test_new_route_lead_speaks_with_portraits_and_stays_pure(route):
    from cmuh_common.romance import portrait
    mod = engine.ROUTES[route]
    nodes = [n for ch in mod.CHAPTERS for n in ch] + [n for a in mod.AFTER.values() for n in a]
    lead_lines = [n for n in nodes if n[0] == "s" and n[1] == route]
    assert len(lead_lines) >= 40
    assert {n[2] for n in lead_lines} >= {"blush", "tender", "smirk", "surprised"}    # 用到心動的表情
    for n in nodes:
        if n[0] == "s" and n[1] != "me":
            assert portrait.art_path(n[1], NEW.get(n[1], "m"), n[2]) or n[1] in portrait.STYLES, n
        if n[0] == "bg":
            assert n[1] in scenes.SCENES, n
    text = " ".join(str(x) for n in nodes for x in n[1:] if isinstance(x, str))
    for word in ("床上", "脫掉", "裸", "做愛", "上床", "BL"):
        assert word not in text, word


def test_true_endings_need_the_key_moments():
    """真結局要靠關鍵選擇累積:同一條路線,只選『退一步』的選項一定到不了真結局。"""
    for route in NEW:
        mod = engine.ROUTES[route]
        s = engine.Story(engine.Profile(route=route))
        while True:
            v = s.view()
            if v.kind == "ending":
                break
            if v.kind == "choice":
                s.choose(v.options[-1][0])
            else:
                s.advance()
        assert v.ending["id"] != mod.ENDINGS[0]["id"], route


def test_new_scenes_draw(tk_root):
    import tkinter as tk
    from cmuh_common.romance import paint
    cv = tk.Canvas(tk_root, width=820, height=520)
    try:
        for sc in ("site_dusk", "vending_night", "darkroom", "concert_hall"):
            scenes.draw(cv, sc, sc)
            assert len(cv.find_withtag(sc)) > 20
            assert paint.scene_image(sc, 1.0) is not None, paint.last_error
    finally:
        cv.destroy()


def test_new_game_dialog_lists_all_routes_and_keeps_player_gender(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.new_game_dialog()
        ng = w._new_game
        ng["me"].set("m")
        for rid in ("qiao", "lu", "ning", "gu"):
            ng["route"].set(rid)
            ng["on_route"]()
            tk_root.update()
            me_shown = any(b.winfo_ismapped() for b in ng["me_btns"])
            li_shown = any(b.winfo_ismapped() for b in ng["li_btns"])
            if rid == "lu":
                assert not me_shown and not li_shown and ng["me"].get() == "m"
            elif rid == "gu":
                assert me_shown and li_shown
            else:
                assert me_shown and not li_shown and ng["li"].get() == NEW[rid]
            if rid != "lu":
                assert ng["me"].get() == "m"                     # 切路線不會把玩家選的性別洗掉
        ng["route"].set("ning")
        ng["on_route"]()
        ng["me"].set("f")
        ng["go"]()
        p = w.story.profile
        assert (p.route, p.me, p.li) == ("ning", "f", "f")
        w.render()
        assert any("寧夏" in w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text")
    finally:
        w.close()
