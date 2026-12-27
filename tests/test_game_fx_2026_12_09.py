# -*- coding: utf-8 -*-
"""小遊戲的勝負演出(使用者 2026-12-09:勝利與失敗的畫面要顯眼、夠特別,體驗要好)。"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common import game_fx, game_records  # noqa: E402


def _pump(tk_root, seconds):
    end = time.time() + seconds
    while time.time() < end:
        tk_root.update()
        time.sleep(.01)


def _canvas(tk_root, w=960, h=640):
    import tkinter as tk
    top = tk.Toplevel(tk_root)
    cv = tk.Canvas(top, width=w, height=h)
    cv.pack()
    tk_root.update()
    return top, cv


def _texts(cv):
    return [cv.itemcget(i, "text") for i in cv.find_withtag("fx") if cv.type(i) == "text"]


def test_win_overlay_buttons_minimize_and_again(tk_root, monkeypatch):
    monkeypatch.setattr(game_fx, "_calm", lambda: False)          # 關掉系統動畫的電腦（雲端測試機）不撒紙片
    top, cv = _canvas(tk_root)
    calls = []
    fx = game_fx.ResultFx(top, cv, on_again=lambda: calls.append("again"))
    seen, move = [0], fx._move_parts

    def counted(t):                                               # 很忙的電腦會在一次 update() 裡播完整段，要邊播邊數
        seen.append(len(fx._parts))
        move(t)

    fx._move_parts = counted
    try:
        fx.show("win", title="絕殺！", detail="第 34 回合", badges=["連勝 ×3"], delay_ms=0)
        _pump(tk_root, .3)
        deadline = time.monotonic() + 5
        while max(seen) < game_fx.PAPERS and time.monotonic() < deadline:
            _pump(tk_root, .05)
        assert fx.state == "full" and fx.active
        t = _texts(cv)
        assert "第 34 回合" in t and "連勝 ×3" in t and any("再來一局" in x for x in t)
        assert max(seen) == game_fx.PAPERS and len(cv.find_withtag("fx")) < 60    # 一小把紙片，不蓋整頁
        primary, secondary = fx._hits[0], fx._hits[1]
        assert fx.click(500, 5) and fx.state == "mini"            # 點空白處 = 看看盤面
        assert cv.find_withtag("fx") and not fx.active
        assert not fx.click(5, 600)                               # 小橫幅以外的點擊交給遊戲
        x1, y1, x2, y2, _a = fx._hits[0]
        assert fx.click((x1 + x2) / 2, (y1 + y2) / 2)             # 點小橫幅 = 再來一局
        assert calls == ["again"] and fx.state is None and not cv.find_withtag("fx")
        fx.show("loss", delay_ms=0)
        _pump(tk_root, .1)
        x1, y1, x2, y2, _a = fx._hits[1]                          # 「看看盤面」按鈕
        fx.click((x1 + x2) / 2, (y1 + y2) / 2)
        assert fx.state == "mini"
        assert primary != secondary
    finally:
        fx.dismiss()
        top.destroy()


def test_loss_has_cheer_and_keys_work(tk_root):
    top, cv = _canvas(tk_root)
    calls = []
    fx = game_fx.ResultFx(top, cv, on_again=lambda: calls.append(1))
    try:
        fx.show("loss", delay_ms=0)
        _pump(tk_root, .5)
        assert fx.title == "惜敗" and fx.detail in game_fx.CHEER        # 沒有結果文字時配一句打氣的話
        assert any("再挑戰" in x for x in _texts(cv))
        fx.minimize()
        assert fx.state == "mini"
        fx._enter()                                                  # 收起來之後 Enter 不會誤開新局
        assert calls == []
        fx.show("draw", delay_ms=0)
        _pump(tk_root, .1)
        fx._enter()
        assert calls == [1] and fx.state is None
    finally:
        fx.dismiss()
        top.destroy()


def test_animation_stops_and_compact_goes_away(tk_root, monkeypatch):
    monkeypatch.setattr(game_fx, "LASTS", .4)
    top, cv = _canvas(tk_root, 600, 400)
    fx = game_fx.ResultFx(top, cv)
    try:
        fx.show("win", delay_ms=0)
        end = time.time() + 30                                            # 等動畫跑完(機器忙時 after 會慢)
        while fx._jobs and time.time() < end:
            _pump(tk_root, .05)
        assert fx.state == "full" and fx._parts == [] and not fx._jobs     # 粒子停了,畫面留著
        fx.show("win", title="+40", compact=True, delay_ms=0)
        _pump(tk_root, .1)
        assert fx.state == "compact" and not fx.click(300, 200)          # 小獎不擋操作
        end = time.time() + 30
        while fx.state is not None and time.time() < end:
            _pump(tk_root, .05)
        assert fx.state is None and not cv.find_withtag("fx")
    finally:
        fx.dismiss()
        top.destroy()


def test_works_without_pillow(tk_root, monkeypatch):
    top, cv = _canvas(tk_root, 400, 300)
    fx = game_fx.ResultFx(top, cv)
    monkeypatch.setattr(fx, "_photo", lambda *a, **k: None)
    try:
        fx.show("win", title="完成！", delay_ms=0)
        _pump(tk_root, .2)
        assert "完成！" in _texts(cv) and fx.state == "full"
    finally:
        fx.dismiss()
        top.destroy()


def test_generic_records_track_streaks(tmp_path, monkeypatch):
    monkeypatch.setattr(game_records, "GENERIC_GAMES", {"xiangqi": "象棋"})
    p = str(tmp_path / game_records.GENERIC_FILE)
    for r in ("win", "win", "draw", "win", "loss", "win"):
        assert game_records.record(p, "xiangqi", r)
    row = json.load(open(p, encoding="utf-8"))["xiangqi"]
    assert (row["win"], row["loss"], row["draw"], row["streak"], row["best_streak"]) == (4, 1, 1, 1, 3)
    assert game_records.streak(p, "xiangqi") == 1                       # 和局不中斷、輸了歸零
    conf = (lambda name: str(tmp_path / name))
    shown = next(r for r in game_records.rows(conf) if r["game"] == "象棋")
    assert shown["note"] == "最多 3 連勝"


def test_table_game_plays_fx_after_recording_and_new_game_clears_it(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    path = str(tmp_path / "game_records.json")
    w = XiangqiWindow(tk_root, records_path=path)
    try:
        for n in (1, 2):
            w.say("你贏了！（F2 新局）")
            w.record("win")
            assert w.fx.pending and w.fx.state is None                 # 先讓你看最後一步
            _pump(tk_root, .7)
            assert w.fx.state == "full" and w.fx.title == "絕殺！"
            assert ("連勝 ×2" in w.fx.badges) == (n == 2)
            w.new_game()
            assert w.fx.state is None and not w.cv.find_withtag("fx")
        w.record("loss")                                                # 記完馬上按 F2:還沒出現的也要取消
        w.new_game()
        _pump(tk_root, .7)
        assert w.fx.state is None
        w.hinted = True                                                 # 用了提示的局:不記戰績,一樣有演出
        w.game.winner = w.human                                         # over 由 winner 推出
        w._next()
        _pump(tk_root, .7)
        assert w.fx.state == "full" and "提示局・不列入戰績" in w.fx.badges
        assert json.load(open(path, encoding="utf-8"))["xiangqi"]["win"] == 2
        w.fx.minimize()
        w.render()                                                      # 重畫(縮放視窗)後小橫幅還在最上層
        assert w.cv.find_withtag("fx")[-1] == w.cv.find_all()[-1]
    finally:
        w.close()


def test_mahjong_titles_and_next_hand_button(tk_root, tmp_path):
    from cmuh_common.tablegames.mahjong_ui import MahjongWindow
    w = MahjongWindow(tk_root, records_path=str(tmp_path / "r.json"))
    try:
        g = w.game
        g.winner, g.loser, g.self_drawn = 0, None, True
        assert w.fx_title("win") == "自摸！" and w.FX_AGAIN == "下一局"
        g.winner, g.loser, g.self_drawn = 2, 0, False
        assert w.fx_title("loss") == "放槍了"
        g.winner = None
        assert w.fx_title("draw") == "流局"
        old = w.game
        w.fx_again()
        assert w.game is not old
    finally:
        w.close()


def test_puzzle_again_moves_from_daily_to_random(tk_root, tmp_path):
    from cmuh_common.tablegames.sudoku_ui import SudokuWindow
    w = SudokuWindow(tk_root, records_path=str(tmp_path / "r.json"), store_path=str(tmp_path / "p.json"))
    try:
        assert w.mode == "daily"
        w.fx_again()
        assert w.mode == "normal" and w.FX_TITLES["win"] == "完成！"
    finally:
        w.close()


def test_card_table_gomoku_and_minesweeper_have_the_overlay(tk_root, tmp_path):
    from cmuh_common.cards.ui import CardTableWindow
    from cmuh_common.gomoku.ui import GomokuWindow
    from cmuh_common.minesweeper.ui import MinesweeperWindow
    c = CardTableWindow(tk_root, game_id="pickred", records_path=str(tmp_path / "r.json"))
    try:
        c.fx.show("win", title="紅點全收！", delay_ms=0)
        _pump(tk_root, .2)
        c.render()
        assert c.fx.state == "full" and c.cv.find_withtag("fx")
        c.new_game()
        assert c.fx.state is None
    finally:
        c.close()
    g = GomokuWindow(tk_root, stats_path=str(tmp_path / "g.json"))
    try:
        game = g.game
        game.winner = g.human                                           # over 由 winner 推出
        g._finish()
        _pump(tk_root, .7)
        fx = g.fx
        assert fx.state == "full" and fx.title == "五子連珠！"
        g.render()
        assert g.cv.find_withtag("fx")
        g.new_game()
        assert fx.state is None
    finally:
        g.close()
    m = MinesweeperWindow(tk_root, stats_path=str(tmp_path / "m.json"))
    try:
        m._fx().show("loss", title="踩到了！", delay_ms=0)
        _pump(tk_root, .2)
        assert m._fx().active
        m.new_game()
        assert m._fx().state is None
    finally:
        m.close()


# ── 外審第 1 輪 ───────────────────────────────────────────────────────

def test_undo_after_a_hinted_finish_removes_the_scene(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    w = XiangqiWindow(tk_root, records_path=str(tmp_path / "r.json"))
    try:
        w.game.play(w.game.moves()[0])                                 # 有一手可以悔
        w.hinted = True
        for wait in (0, .7):                                           # 還沒出現/已經出現都要收掉
            w.game.winner = w.human
            w._next()
            _pump(tk_root, wait)
            assert w.fx.pending or w.fx.state == "full"
            w.game.winner = 0
            if not w.game.history:
                w.game.play(w.game.moves()[0])
            w.undo()
            _pump(tk_root, .6)
            assert w.fx.state is None and not w.cv.find_withtag("fx")
    finally:
        w.close()


def test_next_spin_removes_the_previous_jackpot(tk_root, tmp_path):
    from cmuh_common.tablegames.slots_ui import SlotsWindow
    w = SlotsWindow(tk_root, records_path=str(tmp_path / "r.json"), coins_path=str(tmp_path / "c.json"))
    try:
        w.last_win = w.bet * w.BIG_WIN
        w.end_fx("win")                                                # 大獎:整頁
        _pump(tk_root, .7)
        assert w.fx.state == "full" and w.fx.title == "大獎！"
        w.spin()
        assert w.fx.state is None and not w.fx.pending
        w.end_fx("win", compact=True)                                  # 還沒出現就又拉了一次
        w.spinning = 0
        w.spin()
        _pump(tk_root, .7)
        assert w.fx.state != "full"
    finally:
        w.close()


def test_resizing_keeps_only_the_latest_pictures(tk_root):
    top, cv = _canvas(tk_root, 600, 400)
    fx = game_fx.ResultFx(top, cv)
    try:
        fx.show("win", delay_ms=0)
        _pump(tk_root, .1)
        for wpx, hpx in ((700, 460), (1400, 1000), (2400, 1600), (800, 520), (260, 260)):
            cv.configure(width=wpx, height=hpx)
            tk_root.update()
            fx.redraw()
            assert all(0 <= x1 < x2 <= wpx and 0 <= y1 < y2 <= hpx for x1, y1, x2, y2, _a in fx._hits)   # 按鈕都在畫面裡
        assert set(fx._cache) == {"sheet", "medal"}
    finally:
        fx.dismiss()
        top.destroy()


def test_the_card_rises_and_the_buttons_are_where_it_stops(tk_root):
    top, cv = _canvas(tk_root)
    fx = game_fx.ResultFx(top, cv)
    try:
        fx.show("loss", delay_ms=0)
        while fx.state is None:
            tk_root.update()
        _pump(tk_root, .5)
        x1, y1, x2, y2, _act = fx._hits[0]
        box = cv.bbox("fx_card")
        assert fx._down == 0 and box[0] < x1 and box[3] > y2 and box[1] > 200      # 桌面上半部看得見
        fx.redraw()                                                                 # 桌面重畫：卡片在原地，不再升一次
        assert cv.bbox("fx_card") == box
    finally:
        fx.dismiss()
        top.destroy()


def test_no_motion_when_windows_animations_are_off(tk_root, monkeypatch):
    monkeypatch.setattr(game_fx, "_calm", lambda: True)
    top, cv = _canvas(tk_root)
    fx = game_fx.ResultFx(top, cv)
    try:
        fx.show("win", delay_ms=0)
        while fx.state is None:
            tk_root.update()
        assert fx._parts == [] and fx._down == 0
    finally:
        fx.dismiss()
        top.destroy()

def test_escape_hides_the_window_and_the_scene_is_still_there_afterwards(tk_root, tmp_path):
    from cmuh_common.tablegames.xiangqi_ui import XiangqiWindow
    w = XiangqiWindow(tk_root, records_path=str(tmp_path / "r.json"))
    try:
        w.toggle_fullscreen(True)
        _pump(tk_root, .3)
        w.fx.show("win", delay_ms=0)
        _pump(tk_root, .2)
        w.win.focus_force()
        w.win.event_generate("<Escape>")
        _pump(tk_root, .1)
        assert w.win.state() == "withdrawn"
        w.present()
        _pump(tk_root, .1)
        assert w.win.state() != "withdrawn" and w.fx.state == "full"
    finally:
        w.toggle_fullscreen(False)
        w.close()
