# -*- coding: utf-8 -*-
"""戀愛遊戲劇情演出圖(使用者 2026-12-09 交付 32 張)與白芷、程遠的立繪。"""
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.romance import cg_pack, engine, portrait  # noqa: E402


def _story(route, li="m"):
    return engine.Story(engine.Profile(name="測試", me="f", li=li, route=route))


def _at(route, cg, li="m"):
    """停在劇本中第一句標了這張演出圖的台詞。"""
    s = _story(route, li)
    for ci, ch in enumerate(s.mod.CHAPTERS):
        for pi, n in enumerate(ch):
            if n[0] in ("n", "s") and isinstance(n[-1], dict) and n[-1].get("cg") == cg:
                s.ch, s.pos = ci, pi
                return s
    raise KeyError(cg)


def test_every_cg_in_the_scripts_is_packed_and_every_pack_is_used():
    # 演出圖 32 + 入戲細節集 23 + 成熟向 54(顧兩版共用 id)+ 第二季交接:顧言汐情境 4、白芷與映禾情境 8
    # + 第二季約會事件圖 12、補圖清單 34、新劇情候選圖 2、親密分鏡加筆 5(使用者 2026-12-10;過度親密的不接)
    assert len(engine.CG_IDS) == 164
    only_f = {"gu_listen", "gu_gaze", "gu_cup", "gu_laugh"}   # 只交了顧言汐的版本:顧言澈線等於收起
    used = set()
    for cg in engine.CG_IDS:
        for li in engine.GENDERS:
            name = cg_pack.resolve(cg, li)
            if cg in only_f and li == "m":
                assert name is None, cg
                continue
            assert name is not None, (cg, li)
            used.add(name)
    assert cg_pack.resolve("gu1_cocoa", "m") == "gu1_cocoa_m" and cg_pack.resolve("gu1_cocoa", "f") == "gu1_cocoa_f"
    backgrounds = {n for n in cg_pack.names() if n.startswith("bg_")}      # 手繪背景,由 paint 使用
    photos_ = {n for n in cg_pack.names() if n.startswith("ph_")}          # 寫實人物照,由 ui 的相片卡片使用
    from cmuh_common.romance import scenes
    assert backgrounds == {f"bg_{k}" for k in scenes.SCENES}               # 每個場景都有手繪背景
    assert len(photos_) == 18 * 3 + 15                                   # + 第二季 15 位的害羞照
    assert used == set(cg_pack.names()) - backgrounds - photos_ and len(used) == 174
    assert cg_pack.resolve("nope", "m") is None and not cg_pack.has("../x") and cg_pack.load("nope") is None


def test_cg_pack_ships_only_its_index_through_the_updater():
    """[2026-12-16] 線上更新只送索引與程式;演出圖不在 manifest 裡(由 romance/assets.py 背景下載)。"""
    import importlib.util
    root = os.path.join(os.path.dirname(__file__), "..")
    spec = importlib.util.spec_from_file_location("sync_manifest", os.path.join(root, "scripts", "sync_manifest.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    shipped = {e["remote_path"] for e in mod.collect_entries("test")}
    assert "src/cmuh_common/romance/cg_pack/__init__.py" in shipped
    assert "src/cmuh_common/romance/asset_index.py" in shipped
    assert not [p for p in shipped if "cg_pack/" in p and not p.endswith("__init__.py")] and cg_pack.names()


def test_cg_pack_decodes_to_reasonable_images():
    from PIL import Image
    for name in cg_pack.names():
        data = cg_pack.load(name)
        assert data
        with Image.open(io.BytesIO(data)) as im:
            assert im.format == "WEBP" and 400 <= min(im.size) and max(im.size) <= 900, (name, im.size)


def test_bai_and_cheng_now_have_delivered_portraits():
    for who, g in (("bai", "f"), ("cheng", "m")):
        for expr in portrait.EXPRESSIONS:
            assert portrait.has_art(who, g, expr), (who, expr)


def test_cg_spans_start_on_their_line_and_close_on_marker_choice_or_scene():
    s = _at("bai", "bai4_light")
    assert s.view().cg == "bai4_light"
    s.advance()
    assert s.view().cg == "bai4_light"              # 下一句還在同一段
    s.advance()
    assert s.view().cg == ""                        # 「緊急照明終於亮了」標了 {"cg": ""}
    s = _at("bai", "bai4_sleeve")
    assert s.view().cg == "bai4_sleeve"
    s.advance()
    assert s.view().cg == "bai4_sleeve"             # 「我怕黑」
    s.advance()
    v = s.view()
    assert v.kind == "choice" and v.cg == ""        # 選項一律收起
    s = _at("lu", "lu2_coffee")
    while s.view().kind != "choice":
        assert s.view().cg == "lu2_coffee"
        s.advance()
    assert s.view().cg == ""                         # 每週的選項
    s = _at("gu", "gu1_cocoa", li="f")
    assert s.view().cg == "gu1_cocoa"
    while s.view().kind == "say" and s.ch == 0 and s.bg != "oncall_night":
        s.advance()
    assert s.bg == "oncall_night" and s.view().cg == "lin_gu1_msg"   # 換背景收起舊的,新場景的第一句開新的
    s = _at("bai", "bai4_lean")
    while s.view().kind != "choice":
        s.advance()
    assert s.view().cg == ""
    s.choose(s.view().options[0][0])
    assert s.view().cg == "" and s.ch == 4            # 換章


def test_cg_survives_save_and_load_and_bad_values_are_dropped():
    s = _at("cheng", "cheng5_card")
    assert s.view().cg == "cheng5_card"
    s.advance()                                     # 停在同一段的下一句(本身沒有標記)
    d = s.to_dict()
    assert d["cg"] == "cheng5_card"
    t = engine.Story.from_dict(d)
    assert t is not None and t.view().cg == "cheng5_card"
    for bad in ("nope", 3, ["x"], None):
        t = engine.Story.from_dict({**d, "cg": bad})
        assert t is not None and t.view().cg == ""
    old = dict(d)
    del old["cg"]                                   # 這一版以前的存檔
    assert engine.Story.from_dict(old).view().cg == ""


def test_ending_and_epilogue_never_show_a_cg():
    s = _at("shen", "shen5_window")
    s.flags.update({"window", "tape_close"})
    while s.view().kind != "ending":
        v = s.view()
        if v.kind == "choice":
            s.choose(v.options[0][0])
        else:
            s.advance()
    assert s.view().cg == "" and s.cg == ""


def test_window_shows_cg_instead_of_portrait_then_brings_portrait_back(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.settings["speed"] = "instant"
        w._start(_at("bai", "bai4_light"))
        assert w._cg_drawn == "bai4_light" and w.cv.find_withtag("cg")
        assert not w.cv.find_withtag("char")         # 演出圖時不畫立繪
        tk_root.update()
        w.next()                                    # 「不准笑」:同一張,不重畫
        assert w._cg_drawn == "bai4_light"
        w.next()                                    # 收起
        assert w._cg_drawn is None and not w.cv.find_withtag("cg")
        for _ in range(5):
            if w.view.kind == "say" and w.view.speaker == "bai":
                break
            w.next()
        assert w.view.speaker == "bai" and w.cv.find_withtag("char")   # 立繪回來
        w._start(_at("gu", "gu3_gift", li="f"))
        assert w._cg_drawn == "gu3_gift_f"          # 顧言汐版
        w.hide()                                    # 淡入途中按 Esc:回到完整的圖
        assert w.cv.itemcget(w.cv.find_withtag("cg")[0], "image") == str(w._photos["cg"])
    finally:
        w.close()


def test_broken_cg_falls_back_to_the_portrait(tk_root, tmp_path, monkeypatch):
    from cmuh_common.romance.ui import RomanceWindow
    monkeypatch.setattr(cg_pack, "load", lambda _name: b"not an image")
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.settings["speed"] = "instant"
        s = _at("cheng", "cheng5_card")
        s.advance()
        s.advance()                                 # 「我追蹤過很多人」:程遠說話
        w._start(s)
        assert w.view.cg == "cheng5_card" and w.view.speaker == "cheng"
        assert w._cg_drawn is None and w.cv.find_withtag("char")
    finally:
        w.close()


def test_loader_exception_does_not_stop_the_story(tk_root, tmp_path, monkeypatch):
    """外審第 1 輪:打包檔的 DATA 壞掉時 load() 自己會丟例外,也要退回立繪、照常顯示台詞。"""
    import binascii
    from cmuh_common.romance.ui import RomanceWindow

    def boom(_name):
        raise binascii.Error("Incorrect padding")
    monkeypatch.setattr(cg_pack, "load", boom)
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.settings["speed"] = "instant"
        w._start(_at("bai", "bai4_light"))
        assert w._cg_drawn is None and w.view.cg == "bai4_light"
        assert w.cv.find_withtag("ui")                   # 對話框照常畫出來
    finally:
        w.close()


def test_portrait_returns_when_cg_closes_on_narration(tk_root, tmp_path):
    """外審第 1 輪:顧線一章吳主任介紹的圖在旁白句收起,剛剛說話的人要回到畫面上。"""
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.settings["speed"] = "instant"
        s = _at("gu", "boss_gu1_intro")
        s.bg = "meeting"
        w._start(s)
        assert w._cg_drawn == "boss_gu1_intro"
        while w._cg_drawn:                                       # 顧言澈線沒有「翻名單」的顧言汐情境圖:等於收起
            w.next()
        assert w.view.kind == "say" and w.view.speaker == ""   # 「{ta}翻開手上的名單。」
        assert w._portrait == ("gu", "normal") and w.cv.find_withtag("char")
    finally:
        w.close()


def test_mature_epilogue_shows_night_and_morning_cgs():
    """成熟向(使用者 2026-12-09):真結局後日談的夜晚、早上各有情境 → 特寫,換背景時收起。"""
    for route, end, li in (("bai", "bai_true", "m"), ("gu", "true", "f")):
        s = _story(route, li)
        s.ending = end
        assert s.start_epilogue()
        seen = []
        while s.epilogue is not None:
            v = s.view()
            if s.epilogue is None:
                break
            if v.cg and (not seen or seen[-1] != v.cg):
                seen.append(v.cg)
            s.advance()
        who = "bai" if route == "bai" else "gu"
        assert seen == [f"{who}_night", f"{who}_night_close", f"{who}_morning", f"{who}_morning_close"], seen
        assert s.view().kind == "ending" and s.cg == ""
    # 外審第 1 輪:顧的求婚要先回答、戴上戒指,才進到那天晚上
    nodes = engine.ALL_ENDINGS["true"]["after"]
    ring = next(i for i, n in enumerate(nodes) if n[0] == "n" and "戴上戒指" in n[1])
    night = next(i for i, n in enumerate(nodes) if n[0] == "bg" and n[1] == "home_night")
    assert ring < night
    from cmuh_common.romance import scenes
    assert all("他" not in scenes.SCENES[k]["name"] and "她" not in scenes.SCENES[k]["name"] for k in scenes.SCENES)


def test_painted_backgrounds_replace_the_drawn_ones():
    from cmuh_common.romance import paint, scenes
    for scene in ("home_night", "home_morning"):
        assert scene in scenes.SCENES
        img, texts = paint._painted_scene(scene, 1.0)
        assert img.size == (scenes.W, scenes.H) and texts[0][2]["text"] == scenes.SCENES[scene]["name"]
    assert paint._painted_scene("clinic", 1.0) is not None      # 第二季交接:原本程式畫的場景也有手繪版
    assert paint._painted_scene("nope", 1.0) is None             # 沒有手繪的照舊用程式畫
