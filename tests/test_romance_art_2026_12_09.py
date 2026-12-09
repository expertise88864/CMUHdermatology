# -*- coding: utf-8 -*-
"""戀愛遊戲高畫質繪圖(使用者 2026-12-09:畫風改用 Pillow 抗鋸齒、柔光)回歸測試。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.romance import paint, portrait, scenes  # noqa: E402


def test_tk_style_smoothing_keeps_ends_and_passes_midpoints():
    line = paint.smooth_open([(0, 0), (10, 0), (10, 10), (20, 10)])
    assert line[0] == (0, 0) and line[-1] == (20, 10)
    tri = paint.smooth_open([(0, 0), (10, 10), (20, 0)])
    assert tri[0] == (0, 0) and tri[-1] == (20, 0)
    closed = paint.smooth_closed([(0, 0), (10, 0), (10, 10), (0, 10)])
    for mid in ((5.0, 0.0), (10.0, 5.0), (5.0, 10.0), (0.0, 5.0)):
        assert any(abs(x - mid[0]) < 1e-9 and abs(y - mid[1]) < 1e-9 for x, y in closed), mid


def test_every_scene_renders_at_screen_scale():
    for scene in scenes.SCENES:
        got = paint.scene_image(scene, 1.25)
        assert got is not None, (scene, paint.last_error)
        img, texts = got
        assert img.size == (round(820 * 1.25), round(520 * 1.25)) and img.mode == "RGB"
        lo, hi = img.convert("L").getextrema()
        assert hi - lo > 40, scene                                # 不是一片單色
        assert any(kw.get("text") == scenes.SCENES[scene]["name"] for _x, _y, kw in texts), scene


def test_every_character_renders_with_transparent_background():
    combos = [(who, "normal", g) for who in portrait.STYLES for g in ("m", "f")]
    combos += [(who, e, "m") for who in ("gu", "lu") for e in portrait.EXPRESSIONS]
    for who, expr, g in combos:
        got = paint.portrait_image(who, expr, g, 612, 30, 1.0)
        assert got is not None, (who, expr, g, paint.last_error)
        img, (x, y) = got
        assert img.mode == "RGBA" and (x, y) == (612 - 180, 30 - 60)
        alpha = img.getchannel("A")
        assert alpha.getpixel((0, 0)) == 0 and alpha.getpixel((img.width - 1, 0)) == 0   # 角落透明
        assert alpha.getextrema()[1] == 255                                             # 人有畫出來


def test_cached_portrait_uses_each_callers_position():
    a = paint.portrait_image("gu", "smile", "m", 612, 30, 1.0)
    b = paint.portrait_image("gu", "smile", "m", 400, 50, 1.0)      # 同一張圖從快取拿,位置要跟著變
    assert a is not None and b is not None and a[0] is b[0]
    assert a[1] == (432, -30) and b[1] == (220, -10)


def test_expressions_and_routes_look_different():
    def px(who, expr, g="m"):
        return paint.portrait_image(who, expr, g, 612, 30, 1.0)[0].tobytes()
    assert px("gu", "blush") != px("gu", "normal")
    assert px("gu", "normal") != px("lu", "normal")             # 兩位男主不是同一頂假髮換色
    assert px("gu", "normal", "f") != px("gu", "normal", "m")


def test_failure_falls_back_to_vector(monkeypatch):
    class Boom(paint.PilCanvas):
        def __init__(self, *a, **k):
            raise RuntimeError("no pillow")
    monkeypatch.setattr(paint, "PilCanvas", Boom)
    monkeypatch.setattr(paint, "_cache", {})
    monkeypatch.setattr(paint, "_painted_scene", lambda *a: None)   # 所有場景都有手繪背景了:模擬讀不到
    assert paint.scene_image("office", 1.0) is None and "no pillow" in (paint.last_error or "")
    assert paint.portrait_image("gu", "normal", "m", 612, 30, 1.0) is None


def test_window_uses_hifi_images(tk_root, tmp_path, monkeypatch):
    from cmuh_common.romance import engine
    from cmuh_common.romance.ui import RomanceWindow
    monkeypatch.setattr(portrait, "ART_DIR", str(tmp_path))     # 只測 Pillow 程式立繪(不用交付的圖檔)
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    w.start_new(engine.Profile(name="測試", route="lu"))
    for _ in range(40):
        if w.view is not None and w.view.kind == "say" and w.view.speaker == "lu":
            break
        if w.view is not None and w.view.kind == "choice":
            w.pick(w.view.options[0][0])
        else:
            w.next()
    tk_root.update()
    assert "bg" in w._photos and w.cv.find_withtag("bg")
    assert w.view.speaker == "lu" and "char" in w._photos
    assert any(w.cv.type(i) == "image" for i in w.cv.find_withtag("char"))
    w.hide()


# ── 使用者 2026-12-09 交付的立繪(11 位角色 × 8 種表情) ──
NEW_CAST = {"shen": "m", "qiao": "f", "wen": "m", "ning": "f"}


def test_delivered_portraits_cover_every_character_and_expression():
    from PIL import Image
    people = [("gu", "m"), ("gu", "f"), ("lu", "m"), ("lin", "m"), ("xia", "m"), ("boss", "m"), ("inv", "m")]
    people += list(NEW_CAST.items())
    for who, g in people:
        for e in portrait.EXPRESSIONS:
            assert portrait.pack_name(who, g, e) == f"{who}_{g}_{e}", (who, g, e)   # 打包成文字模組
            im = portrait.art_image(who, g, e)
            assert im is not None and im.size == (300, 340) and im.mode == "RGBA", (who, g, e)
            assert im.getchannel("A").getextrema() == (0, 255)                   # 透明背景
    assert Image is not None


def test_portraits_ship_as_text_modules_through_the_updater():
    """外審第 1 輪:診間電腦的更新器只送 manifest 裡的文字檔(*.py),PNG 送不到 → 立繪要打包成 .py。"""
    import importlib.util
    import json
    from cmuh_common.romance import art_pack
    names = art_pack.names()
    assert len(names) == 104                                          # 2026-12-09 下午再加白芷、程遠 16 張
    root = os.path.join(os.path.dirname(__file__), "..")
    pack_dir = os.path.join(root, "src", "cmuh_common", "romance", "art_pack")
    for n in names:
        with open(os.path.join(pack_dir, n + ".py"), "rb") as f:
            f.read().decode("utf-8")                                    # UTF-8 文字,更新器的 text 路徑讀得了
    art_dir = os.path.join(root, "src", "cmuh_common", "romance", "art")
    assert not [f for f in os.listdir(art_dir) if f.endswith(".png")]   # 不再放送不到的 PNG
    spec = importlib.util.spec_from_file_location("sync_manifest", os.path.join(root, "scripts", "sync_manifest.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    shipped = {e["remote_path"] for e in mod.collect_entries("test")}
    assert all(f"src/cmuh_common/romance/art_pack/{n}.py" in shipped for n in names)
    assert json is not None


def test_window_shows_delivered_portraits_for_old_and_new_characters(tk_root, tmp_path):
    from cmuh_common.romance import engine, script
    from cmuh_common.romance.ui import FIXED_GENDER, RomanceWindow
    assert all(FIXED_GENDER[k] == g for k, g in NEW_CAST.items()) and all(k in script.CAST for k in NEW_CAST)
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        w.start_new(engine.Profile(name="測試", li="f"))
        for who, expr in (("gu", "tender"), ("gu", "blush"), ("qiao", "smirk"), ("ning", "tender"), ("lin", "sad")):
            w._draw_portrait(who, expr)
            w.win.after(150)                                     # 換表情會輕輕彈一下,等它回到原位
            tk_root.update()
            items = w.cv.find_withtag("char")
            assert len(items) == 1 and w.cv.type(items[0]) == "image", (who, expr)
            x1, y1, x2, y2 = w.cv.bbox(items[0])
            if who in ("gu", "lin"):                             # 有寫實人物照:相片卡片,在對話框上方
                assert y2 <= 368 * w.k and abs((y2 - y1) - 330 * w.k) <= 3, (who, y1, y2)
            else:                                                # 喬映、寧夏沒有照片:插畫立繪站在對話框上緣
                assert abs((y2 - y1) - 340 * w.k) <= 2 and abs(y2 - 368 * w.k) <= 1
        w._draw_portrait("nobody", "normal")                     # 沒有圖、也沒有程式造型:不畫別人的臉
        assert w._portrait == ("lin", "sad")
    finally:
        w.close()


def test_tender_falls_back_to_smile_in_vector_art(tk_root, tmp_path, monkeypatch):
    import tkinter as tk
    monkeypatch.setattr(portrait, "ART_DIR", str(tmp_path))
    monkeypatch.setattr(portrait, "pack_name", lambda *a: None)
    cv = tk.Canvas(tk_root, width=820, height=520)
    try:
        assert portrait.draw(cv, "gu", "tender", "m", 600, 30, "a") == "vector"
        assert portrait.draw(cv, "gu", "smile", "m", 600, 30, "b") == "vector"
        assert len(cv.find_withtag("a")) == len(cv.find_withtag("b"))
    finally:
        cv.destroy()
