# -*- coding: utf-8 -*-
"""戀愛遊戲介面與手感(使用者 2026-12-09):打字機、自動、快進、隱藏對話框、按鈕發亮、數值提示、設定。"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.romance import engine  # noqa: E402


def _win(tk_root, tmp_path, **profile):
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    w.start_new(engine.Profile(name="測試", **profile))
    return w


def _pump(tk_root, seconds):
    end = time.time() + seconds
    while time.time() < end:
        tk_root.update()
        time.sleep(.01)


def _to_say(w):
    for _ in range(40):
        if w.view.kind == "say" and len(w.view.text) > 8:
            return
        w.next()


def test_typewriter_first_click_completes_second_advances(tk_root, tmp_path):
    w = _win(tk_root, tmp_path)
    try:
        _to_say(w)
        assert w._typing is not None                               # 字是一個一個跑出來的
        item, full = w._typing["item"], w._typing["text"]
        assert w.cv.itemcget(item, "text") == ""
        pos = (w.story.ch, w.story.pos)
        w.next()                                                  # 第一下:整句顯示
        assert w._typing is None and w.cv.itemcget(item, "text") == full
        assert (w.story.ch, w.story.pos) == pos
        w.next()                                                  # 第二下:下一句
        assert (w.story.ch, w.story.pos) != pos
    finally:
        w.close()


def test_typing_runs_on_its_own_and_instant_speed_skips_it(tk_root, tmp_path):
    w = _win(tk_root, tmp_path)
    try:
        w.settings["speed"] = "fast"
        _to_say(w)
        end = time.time() + 30
        while w._typing is not None and time.time() < end:        # 電腦忙的時候慢一點
            _pump(tk_root, .1)
        assert w._typing is None                                  # 自己打完
        assert w.cv.itemcget(w._indicator, "text") == "▼"
        w.settings["speed"] = "instant"
        w.next()
        _to_say(w)
        assert w._typing is None                                  # 瞬間:不打字
    finally:
        w.close()


def test_skip_runs_to_the_next_choice_and_auto_advances(tk_root, tmp_path):
    w = _win(tk_root, tmp_path)
    try:
        w.settings["skip"] = "all"                              # 2026-12-27 起預設只跳讀過的；這裡測的是跳到選項
        w.toggle_skip()
        for _ in range(400):
            if w.view.kind == "choice":
                break
            _pump(tk_root, .05)
        assert w.view.kind == "choice"                            # 快進停在選項
        w.toggle_skip()
        w.pick(w.view.options[0][0])
        w.settings["speed"] = "instant"
        w.next()
        pos = (w.story.ch, w.story.pos)
        w.toggle_auto()
        _pump(tk_root, 4.5)
        assert (w.story.ch, w.story.pos) != pos                   # 自動播放會自己往下
        w.toggle_auto()
    finally:
        w.close()


def test_hide_ui_then_click_brings_it_back_without_advancing(tk_root, tmp_path):
    w = _win(tk_root, tmp_path)
    try:
        _to_say(w)
        w.next()
        pos = (w.story.ch, w.story.pos)
        w.toggle_ui()
        assert all(w.cv.itemcget(i, "state") == "hidden" for i in w.cv.find_withtag("ui"))
        w.next()                                                  # 點一下:只是叫回對話框
        assert not w._ui_hidden and (w.story.ch, w.story.pos) == pos
        assert any(w.cv.itemcget(i, "state") != "hidden" for i in w.cv.find_withtag("ui"))
    finally:
        w.close()


def test_choice_hover_glows_and_pick_shows_stat_toast(tk_root, tmp_path):
    w = _win(tk_root, tmp_path)
    try:
        w.settings["speed"] = "instant"
        for _ in range(200):
            if w.view.kind == "choice":
                break
            w.next()
        x1, y1, x2, y2, _cb = w._buttons[0]
        art = w._btn_art.get(0)
        if art is not None:                                       # 有 Pillow:按鈕是圖,移上去換發亮的圖

            class _E:
                pass
            e = _E()
            e.x, e.y = (x1 + x2) / 2 * w.k, (y1 + y2) / 2 * w.k
            w._motion(e)
            assert str(w.cv.itemcget(art[0], "image")) == str(art[2])
        w.pick(w.view.options[0][0])
        texts = [w.cv.itemcget(i, "text") for i in w.cv.find_withtag("toast") if w.cv.type(i) == "text"]
        assert texts and any("+" in t for t in texts)              # 「好感 +3」之類的提示
        end = time.time() + 30                                    # 電腦忙的時候飄得慢一點
        while w.cv.find_withtag("toast") and time.time() < end:
            _pump(tk_root, .1)
        assert not w.cv.find_withtag("toast")                     # 飄走消失
    finally:
        w.close()


def test_speed_setting_is_saved_and_loaded(tk_root, tmp_path):
    from cmuh_common.romance.ui import RomanceWindow
    w = _win(tk_root, tmp_path)
    try:
        w.show_settings()
        w._new_settings["speed"].set("slow")
        w._new_settings["apply"]()
    finally:
        w.close()
    data = json.loads(open(tmp_path / "romance_save.json", encoding="utf-8").read())
    assert data["settings"] == {"speed": "slow"}
    w2 = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        assert w2.settings["speed"] == "slow"
    finally:
        w2.close()
    (tmp_path / "romance_save.json").write_text(json.dumps({"settings": {"speed": "warp"}}), encoding="utf-8")
    assert engine.load_file(str(tmp_path / "romance_save.json"))[0]["settings"] == {}   # 不認得的值丟掉


def test_hide_boss_key_stops_auto_and_typing(tk_root, tmp_path):
    w = _win(tk_root, tmp_path)
    try:
        _to_say(w)
        w.toggle_auto()
        w.hide()
        assert not w._auto and w._typing is None and not w._jobs
    finally:
        w.close()


def test_interrupted_fade_or_hop_settles_the_portrait(tk_root, tmp_path):
    """點太快:淡入/換表情彈跳還沒跑完就重畫,立繪要回到完整、原位,不能卡在半透明或偏移。"""
    w = _win(tk_root, tmp_path, route="qiao")
    try:
        w._draw_portrait("qiao", "normal")
        item = w.cv.find_withtag("char")[0]
        full, xy = w._photos["char"], tuple(w.cv.coords(item))
        assert str(w.cv.itemcget(item, "image")) != str(full)     # 正在淡入(第一格)
        w._cancel_jobs()                                         # 下一次重畫會取消動畫
        w._draw_portrait("qiao", "normal")
        assert str(w.cv.itemcget(item, "image")) == str(full)
        w._draw_portrait("qiao", "smile")                        # 同一人換表情:彈一下
        item = w.cv.find_withtag("char")[0]
        xy = tuple(w.cv.coords(item))
        w._cancel_jobs()
        w._draw_portrait("qiao", "smile")
        assert tuple(w.cv.coords(item)) == tuple(w._char_xy) and tuple(w._char_xy) != xy
    finally:
        w.close()


def test_back_to_title_while_ui_hidden_keeps_title_buttons_clickable(tk_root, tmp_path):
    """外審第 1 輪:按 H 藏起對話框後按「回標題」,標題的按鈕要點得到。"""
    w = _win(tk_root, tmp_path)
    try:
        w.toggle_ui()
        w.show_title()
        assert not w._ui_hidden
        x1, y1, x2, y2, _cb = next(b for b in w._buttons)
        opened = []
        w.new_game_dialog = lambda: opened.append(1)
        w._buttons = [(x1, y1, x2, y2, w.new_game_dialog)]

        class _E:
            pass
        e = _E()
        e.x, e.y = (x1 + x2) / 2 * w.k, (y1 + y2) / 2 * w.k
        w._click(e)
        assert opened == [1]
    finally:
        w.close()


def test_bad_speed_value_does_not_block_the_game(tk_root, tmp_path):
    """外審第 1 輪:settings.speed 是 [] 之類不可雜湊的值,遊戲照樣打得開、進度保留。"""
    p = tmp_path / "romance_save.json"
    for bad in ([], {}, 3, None):
        p.write_text(json.dumps({"save": None, "endings": ["true"], "settings": {"speed": bad}}), encoding="utf-8")
        data, ok = engine.load_file(str(p))
        assert ok and data["settings"] == {} and data["endings"] == ["true"]
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(p))
    try:
        assert w.settings["speed"] == "normal"
    finally:
        w.close()


def test_slow_and_normal_speeds_really_differ(tk_root, tmp_path):
    """外審第 1 輪:慢(22 字/秒)和普通(45 字/秒)在 30ms 一格時不能一樣快。"""
    shown = {}
    for speed in ("slow", "normal", "fast"):
        w = _win(tk_root, tmp_path)
        try:
            w.settings["speed"] = speed
            _to_say(w)
            w._typing = {"item": w._typing["item"], "text": "字" * 200, "n": 0}
            for _ in range(20):
                w._type_tick()
            shown[speed] = w._typing["n"] if w._typing else 200
        finally:
            w.close()
    assert shown["slow"] < shown["normal"] < shown["fast"]


def test_title_petals_do_not_pile_up_timer_ids(tk_root, tmp_path):
    """外審第 1 輪:標題畫面花瓣每 50ms 重排,跑完的 after id 要移掉,不能一直累積。"""
    from cmuh_common.romance.ui import RomanceWindow
    w = RomanceWindow(tk_root, save_path=str(tmp_path / "romance_save.json"))
    try:
        _pump(tk_root, 1.0)
        assert len(w._jobs) <= 2
    finally:
        w.close()


def test_focus_loss_releases_held_skip_but_keeps_menu_skip(tk_root, tmp_path):
    """外審第 2 輪:按住 Ctrl 時切到別的視窗放開,快進要停;用選單開的快進不受影響。"""
    w = _win(tk_root, tmp_path)
    try:
        w.settings["skip"] = "all"
        w._hold_skip(True)
        assert w._skip
        w.win.event_generate("<FocusOut>")
        tk_root.update()
        assert not w._skip and not w._skip_held
        w.toggle_skip()
        w.win.event_generate("<FocusOut>")
        tk_root.update()
        assert w._skip
    finally:
        w.close()


def test_switching_to_instant_mid_sentence_finishes_the_line(tk_root, tmp_path):
    """外審第 2 輪:字打到一半改成「瞬間」,不能卡住。"""
    w = _win(tk_root, tmp_path)
    try:
        _to_say(w)
        assert w._typing is not None
        w.show_settings()
        w._new_settings["speed"].set("instant")
        w._new_settings["apply"]()
        assert w._typing is None
        _to_say(w)
        w.settings["speed"] = "normal"
        w.next()
        _to_say(w)
        if w._typing is not None:
            w.settings["speed"] = "instant"
            w._type_tick()
            assert w._typing is None
    finally:
        w.close()


def test_auto_resumes_after_revealing_hidden_ui(tk_root, tmp_path):
    """外審第 2 輪:自動播放時藏起對話框、等過了該前進的時間再叫回來,要繼續自動往下。"""
    w = _win(tk_root, tmp_path)
    try:
        w.settings["speed"] = "instant"
        _to_say(w)
        w.toggle_auto()
        w.toggle_ui()
        pos = (w.story.ch, w.story.pos)
        _pump(tk_root, 4.0)
        assert (w.story.ch, w.story.pos) == pos            # 藏著的時候不往下
        w.toggle_ui()
        _pump(tk_root, 4.5)
        assert (w.story.ch, w.story.pos) != pos            # 叫回來之後繼續
    finally:
        w.close()


def test_boss_key_during_fade_removes_the_veil(tk_root, tmp_path):
    """外審第 2 輪:換場景淡入途中按 Esc,再打開不能還蓋著黑幕。"""
    w = _win(tk_root, tmp_path)
    try:
        w._fade_in()
        assert w.cv.find_withtag("veil")
        w.hide()
        w.present()
        assert not w.cv.find_withtag("veil")
    finally:
        w.close()


def test_art_only_character_stays_empty_when_its_image_fails(tk_root, tmp_path, monkeypatch):
    """外審第 2 輪:沈岸等只有圖檔的角色,圖讀不了不能畫成顧言澈的臉。"""
    from cmuh_common.romance import portrait
    monkeypatch.setattr(portrait, "art_image", lambda *a: None)
    from cmuh_common.romance import cg_pack
    monkeypatch.setattr(cg_pack, "load", lambda *a: None)        # 寫實人物照也讀不到
    w = _win(tk_root, tmp_path, route="shen")
    try:
        w._draw_portrait("shen", "smile")
        assert not w.cv.find_withtag("char")
        import tkinter as tk
        cv = tk.Canvas(tk_root, width=820, height=520)
        try:
            monkeypatch.setattr(portrait, "_photo_cache", {})
            assert portrait.draw(cv, "shen", "smile", "m", 600, 30, "p") == "none"
            assert not cv.find_withtag("p")
        finally:
            cv.destroy()
    finally:
        w.close()


def test_revealing_ui_during_fade_finishes_the_fade(tk_root, tmp_path):
    """外審第 3 輪:淡入還沒跑完就藏起再叫回對話框,不能把黑幕留在畫面上。"""
    w = _win(tk_root, tmp_path)
    try:
        w.settings["speed"] = "instant"
        _to_say(w)
        w._fade_in()
        assert w.cv.find_withtag("veil")
        w.toggle_ui()
        w.toggle_ui()
        assert not w.cv.find_withtag("veil")
    finally:
        w.close()


def test_art_only_character_uses_local_png_through_tk_without_pillow(tk_root, tmp_path, monkeypatch):
    """外審第 3 輪:沒有 Pillow 時,art/ 裡自己放的 PNG 仍要用 Tk 顯示(沈岸不能消失)。"""
    from cmuh_common.romance import portrait
    from test_romance_2026_12_04 import _write_png
    monkeypatch.setattr(portrait, "ART_DIR", str(tmp_path))
    monkeypatch.setattr(portrait, "_photo_cache", {})
    monkeypatch.setattr(portrait, "art_image", lambda *a: None)          # 模擬 Pillow 讀不了
    _write_png(tmp_path / "shen_m_smile.png", 30, 40, (10, 120, 200))
    w = _win(tk_root, tmp_path, route="shen")
    try:
        monkeypatch.setattr(w, "_portrait_pil", lambda *a: None)
        w._draw_portrait("shen", "smile")
        items = w.cv.find_withtag("char")
        assert items and w.cv.type(items[0]) == "image"
    finally:
        w.close()
