"""畫布上的動作（使用者 2026-12-27：碰得到的東西馬上有反應、像真的東西）。"""
import time
import tkinter as tk
from types import SimpleNamespace

import pytest

from cmuh_common import game_fx, game_motion, game_table


@pytest.fixture
def table(tk_root, monkeypatch):
    """一個假的遊戲視窗，放大兩倍；時鐘由測試撥。"""
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    clock = [100.0]
    monkeypatch.setattr(game_motion, "time", SimpleNamespace(perf_counter=lambda: clock[0]))
    top = tk.Toplevel(tk_root)
    canvas = tk.Canvas(top, width=400, height=300)
    canvas.pack()
    monkeypatch.setattr(canvas, "winfo_viewable", lambda: True)
    monkeypatch.setattr(canvas, "after", lambda _ms, _fn, *_a: "job")                 # 計時器由測試自己走
    monkeypatch.setattr(canvas, "after_cancel", lambda _job: None)
    win = SimpleNamespace(win=top, cv=canvas, s=2.0, ox=0.0, oy=0.0, hits=[], fx=SimpleNamespace(active=False))
    win.motion = game_motion.Motion(win)

    def wait(ms):
        clock[0] += ms / 1000
        win.motion._tick()
    win.wait = wait
    win.at = lambda tag="card": [round(v, 3) for v in canvas.coords(tag)]
    canvas.create_rectangle(100, 100, 120, 130, tags="card")
    yield win
    top.destroy()


HOME = [100, 100, 120, 130]


def test_a_card_flies_in_an_arc_over_its_shadow_and_lands_exactly(table):
    done = []
    table.motion.fly("card", 100, 0, ms=200, done=lambda: done.append(1))
    assert table.at() == [300, 100, 320, 130] and len(table.cv.find_withtag("motion-shadow")) == 1
    table.wait(60)
    x, y, *_ = table.at()
    assert 100 < x < 300 and y < 95                                     # 半路上高起來
    shade = table.cv.find_withtag("motion-shadow")[0]
    assert table.cv.coords(shade)[1] > y + 15 and shade != table.cv.find_all()[-1]          # 影子留在桌上，在牌的下面
    table.wait(500)                                                     # 電腦卡了一下：看時鐘，下一格就到
    assert table.at() == HOME and done == [1] and not table.cv.find_withtag("motion-shadow") and not table.motion.busy


def test_several_groups_move_at_once_and_a_hand_never_takes_too_long(table):
    for n in range(13):
        table.cv.create_rectangle(n * 10, 0, n * 10 + 8, 10, tags=f"hand{n}")
    done = []
    table.motion.fly_all([f"hand{n}" for n in range(13)], 0, 100, done=lambda: done.append(1), shadow=False)
    table.motion.lift("card", 24)
    table.wait(100)
    assert table.at("hand0")[1] < table.at("hand12")[1] and table.at()[1] == 100 - 48
    table.wait(game_motion.STAGGER_MOST_MS + game_motion.FLY_MS)
    assert done == [1] and [table.at(f"hand{n}")[1] for n in range(13)] == [0] * 13


def test_changing_your_mind_goes_on_from_where_the_card_is(table):
    table.motion.lift("card", 10, ms=100)
    table.wait(20)
    half = table.at()[1]
    assert 80 < half < 100
    table.motion.lift("card", 0, ms=100)
    assert half < table.at()[1] < 100                                   # 不會先跳到頂再下來
    table.wait(200)
    assert table.at() == pytest.approx(HOME) and not table.motion._up


def test_a_wrong_move_shakes_once_and_ends_in_place(table):
    table.motion.nudge("card")
    table.wait(40)
    assert table.at()[0] > 104
    table.motion.nudge("card")                                          # 連點
    table.wait(200)
    assert table.at() == HOME


def test_numbers_roll_and_hidden_frames_light_up_one_after_another(table):
    item = table.cv.create_text(10, 10, text="30 分")
    for n in range(2):
        table.cv.create_rectangle(0, 0, 5, 5, tags=f"win{n}", state="hidden")
    table.motion.roll(item, 12, 30, "{} 分")
    table.motion.flash(["win0", "win1"], ms=400)
    assert table.cv.itemcget(item, "text") == "12 分"
    table.wait(50)
    assert [table.cv.itemcget(f"win{n}", "state") for n in range(2)] == ["normal", "hidden"]
    assert 12 < int(table.cv.itemcget(item, "text").split()[0]) < 30
    table.wait(400)
    assert [table.cv.itemcget(f"win{n}", "state") for n in range(2)] == ["hidden", "hidden"]
    assert table.cv.itemcget(item, "text") == "30 分"


@pytest.mark.parametrize("why", ["calm", "hidden"])
def test_without_motion_everything_is_in_place_at_once(table, monkeypatch, why):
    if why == "calm":
        monkeypatch.setattr(game_fx, "_calm", lambda: True)
    else:
        monkeypatch.setattr(table.cv, "winfo_viewable", lambda: False)
    done = []
    table.motion.fly("card", 100, 50, done=lambda: done.append("fly"))
    assert table.at() == HOME and done == ["fly"]
    table.motion.lift("card", 10)
    assert table.at()[1] == 80
    table.motion.nudge("card")
    table.motion.run(300, lambda t: done.append(t), done=lambda: done.append("run"))
    assert done == ["fly", 1.0, "run"] and not table.motion.busy


def test_stopping_and_finishing(table):
    done = []
    table.motion.fly("card", 100, 0, key="slide", done=lambda: done.append(1))
    table.motion.fly("card", 0, 50, key="slide")                        # 同一個又來一次：先到定位再從新的地方來
    assert table.at() == [100, 200, 120, 230] and not done
    table.motion.finish()
    assert table.at() == HOME
    table.motion.run(100, lambda _t: None, done=lambda: table.motion.run(100, lambda _t: None, done=lambda: done.append("next")))
    table.motion.finish()
    assert done == ["next"] and not table.motion.busy
    table.motion.run(100, lambda _t: 1 / 0)                             # 壞掉的動作不能一直叫
    table.motion.run(100, lambda t: done.append(t))
    table.wait(200)
    assert not table.motion.busy and done[-1] == 1.0


def test_the_card_under_the_mouse_rises_smoothly_and_stays_up_after_a_redraw(table):
    hover = game_table.Hover(table)
    table.hits.append((50, 50, 60, 65, "hand", 0))                      # 基準座標，放大兩倍
    hover.lift((50, 50, 60, 65), "card")
    hover._moved(SimpleNamespace(x=110, y=110))
    assert HOME[1] - 18 < table.at()[1] < HOME[1] - 6 and table.motion.busy              # 滑鼠一到就動了，不等計時器
    table.wait(200)
    assert table.at()[1] == HOME[1] - game_table.LIFT * 2
    table.cv.delete("all")
    hover.clear()
    table.cv.create_rectangle(*HOME, tags="card")
    hover.lift((50, 50, 60, 65), "card")
    hover.again()
    assert table.at()[1] == HOME[1] - game_table.LIFT * 2 and not table.motion.busy         # 不再升一次
    hover._left(None)
    table.wait(200)
    assert table.at() == pytest.approx(HOME)


def test_closing_in_the_middle_leaves_no_timer(tk_root, monkeypatch):
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    top = tk.Toplevel(tk_root)
    canvas = tk.Canvas(top)
    canvas.pack()
    monkeypatch.setattr(canvas, "winfo_viewable", lambda: True)
    motion = game_motion.of(SimpleNamespace(cv=canvas, s=1.0))
    motion.run(5000, lambda _t: None)
    job = motion._job
    assert job in tk_root.tk.splitlist(tk_root.tk.call("after", "info"))
    end = time.monotonic() + .05
    while time.monotonic() < end:
        tk_root.update()
    top.destroy()
    assert not motion.busy and job not in tk_root.tk.splitlist(tk_root.tk.call("after", "info"))


# ── 用鍵盤玩 ──

def key(name, widget):
    return SimpleNamespace(widget=widget, keysym=name)


@pytest.fixture
def board(table):
    """兩排能按的東西；第一排是疊在一起的手牌。"""
    pressed = []
    table._click = lambda e: pressed.append((round(e.x / 2), round(e.y / 2)))
    table.hits += [(10 + n * 12, 60, 40 + n * 12, 100, "hand", n) for n in range(3)] + [(10, 10, 60, 30, "button", 0)]
    table.hover = game_table.Hover(table)
    table.hover.keys()
    table.pressed = pressed
    return table


def test_arrows_choose_and_space_presses(board):
    hover = board.hover
    hover.step(1, 0)                                                    # 第一下：最下面那排的中間
    assert len(board.cv.find_withtag("keyring")) == 1
    hover.step(1, 0)
    hover.step(1, 0)
    hover.press()
    hover.step(-1, 0)
    hover.press()
    hover.step(-1, 0)
    hover.press()
    hover.step(-1, 0)                                                   # 最左邊了
    hover.press()
    xs = [x for x, _y in board.pressed]
    assert xs[0] > xs[1] > xs[2] == xs[3] and all(y == 80 for _x, y in board.pressed)
    hover.step(0, -1)
    hover.press()
    assert board.pressed[-1] == (35, 20)
    board.cv.delete("all")
    hover.clear()
    hover.again()                                                       # 重畫後框還在
    assert board.cv.find_withtag("keyring")
    hover._moved(SimpleNamespace(x=5, y=5))                             # 改用滑鼠：框不見，空白鍵不再按
    hover.press()
    assert not board.cv.find_withtag("keyring") and len(board.pressed) == 5


def test_keys_leave_buttons_and_the_games_own_keys_alone(board, tk_root):
    hover = board.hover
    assert hover._mine(key("Left", board.win)) and hover._mine(key("Left", board.cv))
    assert not hover._mine(key("Left", tk.Button(board.win)))
    board.fx.active = True
    assert not hover._mine(key("Left", board.win))
    board.fx.active = False
    board.win.bind("<Left>", lambda _e: None)                           # 象棋用左右鍵看前幾步
    assert not hover._mine(key("Up", board.win))
