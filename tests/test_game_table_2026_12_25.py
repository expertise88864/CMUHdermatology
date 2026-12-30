"""牌桌、棋桌共用的細節與小窩的光線：滑鼠移過去有反應、出牌滑過來、按住拖著塗格子（使用者 2026-12-25：更細緻、更有質感）。"""
import random
import time
from types import SimpleNamespace

import pytest

from cmuh_common import game_fx, game_launcher, game_table, paths
from cmuh_common.desk_pet import furniture, nest, sprites
from cmuh_common.tablegames import bridge_ui, deduction, deduction_art, mahjong, mahjong_ui


@pytest.fixture
def play(tk_root, tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    launcher = game_launcher.Launcher(tk_root)

    def start(game_id):
        random.seed(3)
        launcher.open(game_id)
        window = launcher._windows[game_id]
        window.win.update()
        return window

    yield start
    for window in launcher._windows.values():
        if window.exists():
            window.close()


def mouse(w, x, y):
    return SimpleNamespace(x=x * w.s + w.ox, y=y * w.s + w.oy)


def pump(root, secs):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        root.update()
        time.sleep(.005)


def test_a_card_under_the_mouse_rises_and_comes_back(play, monkeypatch):
    monkeypatch.setattr(game_fx, "_calm", lambda: True)         # 直接到定位；慢慢升起來的過程在 test_game_motion
    w = play("bigtwo")
    w._cancel()
    w.game.turn = 0                                             # 輪到自己才會浮起來
    w.render()
    boxes = [box for box, (kind, _tag, _note) in w.hover._marks.items() if kind == "lift"]
    assert boxes
    box = boxes[-1]
    tag = w.hover._marks[box][1]
    home = w.cv.coords(tag)
    w.hover._moved(mouse(w, box[2] - 3, (box[1] + box[3]) / 2))
    assert w.cv.coords(tag)[1] == pytest.approx(home[1] - game_table.LIFT * w.s) and str(w.win.cget("cursor")) == "hand2"
    w.render()                                                  # 別人出牌重畫：滑鼠還在，牌也還是浮著，而且只浮一次
    assert w.cv.coords(tag)[1] == pytest.approx(home[1] - game_table.LIFT * w.s)
    w.hover._left(None)
    assert w.cv.coords(tag) == pytest.approx(home) and str(w.win.cget("cursor")) != "hand2"


def test_a_button_lights_up_and_a_disabled_one_does_nothing(play):
    w = play("sudoku")
    count, called = len(w.hits), []
    game_table.button(w, 10, 10, 80, 30, "開", lambda: called.append(1))
    game_table.button(w, 10, 50, 80, 30, "關", None)
    assert len(w.hits) == count + 1
    tag = w.hover._marks[(10, 10, 90, 40)][1]
    assert not w.cv.find_withtag(tag)                           # 第一次指到才畫
    w.hover._moved(mouse(w, 50, 25))
    assert w.cv.itemcget(tag, "state") == "normal"
    w.hover._moved(mouse(w, 50, 65))
    assert w.cv.itemcget(tag, "state") == "hidden"
    w.click_at(50, 25)
    assert called == [1]


def test_a_sliding_card_ends_in_its_place_and_stops_when_redrawn(play, tk_root, monkeypatch):
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    w = play("sudoku")
    for event in ("<Configure>", "<Map>"):                       # 忙的電腦上視窗大小會晚到，中途重畫會清掉下面這一塊
        w.cv.unbind(event)
    pump(tk_root, .1)                                           # 已經排好的那一次先畫完
    w.cv.create_rectangle(100, 100, 120, 120, tags="fresh")
    w.slide.come("fresh", 50, -40)
    if not w.cv.winfo_viewable():
        assert w.cv.coords("fresh") == [100, 100, 120, 120]
        return
    assert w.cv.coords("fresh")[0] == pytest.approx(100 + 50 * w.s)
    end = time.monotonic() + 30                                 # 忙的電腦上會慢很多：等到滑完為止
    while w.slide._job and time.monotonic() < end:
        pump(tk_root, .02)
    assert w.cv.coords("fresh") == pytest.approx([100, 100, 120, 120], abs=.01) and not w.slide._job
    w.slide.come("fresh", 50, 0)
    w.render()
    assert not w.slide._job


@pytest.mark.parametrize("game_id", ["sudoku", "nonogram"])
def test_the_clock_does_not_redraw_the_board(play, monkeypatch, game_id):
    w = play(game_id)
    drawn = []
    monkeypatch.setattr(w, "render", lambda: drawn.append(1))
    w._tick()
    assert not drawn and "用時" in w.msg.cget("text")
    w.start(w.mode)
    assert drawn


def test_closing_the_window_stops_a_sliding_card(play, tk_root, monkeypatch):
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    w = play("sudoku")
    w.cv.create_rectangle(100, 100, 120, 120, tags="fresh")
    monkeypatch.setattr(w.cv, "winfo_viewable", lambda: True)
    w.slide.come("fresh", 50, 0)
    job = w.slide._job
    assert job in tk_root.tk.splitlist(tk_root.tk.call("after", "info"))
    w.win.destroy()
    assert not w.slide._job and job not in tk_root.tk.splitlist(tk_root.tk.call("after", "info"))


def test_nothing_covers_the_cards_at_the_bridge_table(play, monkeypatch):
    """叫牌的按鈕、四家的名牌都不能蓋住牌：量真的畫出來的位置。"""
    w = play("bridge")
    w.cancel()
    cards, others = [], []
    draw, button, seat = w._card, game_table.button, game_table.seat

    def card(x, y, c, **more):
        size = more.get("small", 1.0)
        cards.append((x, y, x + bridge_ui.CW * size, y + bridge_ui.CH * size))
        draw(x, y, c, **more)

    def one_button(win, x, y, wide, high, *rest, **more):
        others.append((x, y, x + wide, y + high))
        button(win, x, y, wide, high, *rest, **more)

    def one_seat(win, x, y, wide, *rest, **more):
        others.append((x, y, x + wide, y + game_table.SEAT_H))
        seat(win, x, y, wide, *rest, **more)
    monkeypatch.setattr(w, "_card", card)
    monkeypatch.setattr(game_table, "button", one_button)
    monkeypatch.setattr(game_table, "seat", one_seat)
    w.game.turn = 0
    w.render()
    assert w.game.phase == "bidding" and len(cards) == 52 and len(others) == 36 + 4
    assert not [(c, o) for c in cards for o in others if c[0] < o[2] and o[0] < c[2] and c[1] < o[3] and o[1] < c[3]]


@pytest.mark.parametrize("game_id", ["colorcard", "mahjong", "bridge", "xiangqi"])
def test_only_a_new_move_slides(play, monkeypatch, game_id):
    w = play(game_id)
    w.cancel()
    came = []
    g, flies = w.game, game_id in ("mahjong", "bridge")         # 這兩張牌桌用 cards.flight，其他用 slide
    if flies:
        monkeypatch.setattr(w.cv, "winfo_viewable", lambda: True)
        monkeypatch.setattr(game_fx, "_calm", lambda: False)
        monkeypatch.setattr(w.flight, "_go", lambda move: came.append(("fresh", move.dx, move.dy)) if move.spot.flies else None)
    else:
        monkeypatch.setattr(w.slide, "come", lambda tag, dx, dy: came.append((tag, dx, dy)))
    if game_id == "bridge":
        for call in ((1, 4), None, None, None):
            assert g.bid(g.turn, call)
    w.render()
    came.clear()
    if game_id == "colorcard":
        g.log.append((1, g.top))
    elif game_id == "mahjong":
        g.discards[1].append(3)
        g.last_discard = (1, 3)
    elif game_id == "bridge":
        g.trick.append((1, g.hands[1].pop()))
    else:
        assert g.play(g.moves()[0])
    w.render()
    w.render()                                                  # 沒有新的牌就不再滑一次
    assert len(came) == 1 and came[0][0] == "fresh" and (came[0][1] or came[0][2])
    assert w.cv.find_withtag({"mahjong": "out1-0", "bridge": "trick1"}.get(game_id, "fresh"))


def test_nonogram_paints_by_dragging_without_touching_other_marks(play):
    w = play("nonogram")
    g = w.game
    row = max(range(g.h), key=lambda r: sum(map(bool, g.solution[r * g.w:(r + 1) * g.w])))
    cells = [row * g.w + c for c in range(5)]
    g.marks[cells[2]] = 1
    gx, gy, cell, _cw, _ch = w._geom()

    def at(i):
        return mouse(w, gx + (i % g.w + .5) * cell, gy + (i // g.w + .5) * cell)

    w._right(at(cells[0]))
    for i in cells[1:]:
        w._drag(at(i), 2)
    assert [g.marks[i] for i in cells] == [2, 2, 1, 2, 2]              # 已經塗黑的不會被叉叉蓋掉
    w._let_go(None)
    w._drag(at(cells[4] + 1), 2)
    assert g.marks[cells[4] + 1] == 0                                  # 放開以後移動不算
    w._right(at(cells[0]))                                             # 從叉叉開始拖＝擦掉
    w._drag(at(cells[1]), 2)
    w._drag(at(cells[2]), 2)
    assert [g.marks[i] for i in cells] == [0, 0, 1, 2, 2]
    w._moved(at(cells[3]))
    assert w.cv.itemcget("line-row", "state") == "normal"
    w._moved(SimpleNamespace(x=-1, y=-1))
    assert w.cv.itemcget("line-row", "state") == "hidden"


def test_minesweeper_lights_only_closed_cells(play):
    w = play("minesweeper")
    seen = []
    real = w._cover
    w._cover = lambda i, kind, colour: (seen.append((i, kind)), real(i, kind, colour))
    w._point(4)
    w._point(4)
    w._point(None)
    assert seen == [(4, "lit"), (4, "shut")]
    w.board.opened[5] = True
    w._point(5)
    assert len(seen) == 2


# ── 小窩的光線 ──

def test_light_follows_the_clock():
    assert [furniture.light_at(h) for h in (5, 6, 16, 17, 18, 19, 23)] == ["night", "day", "day", "dusk", "dusk", "night", "night"]


@pytest.mark.parametrize("light", [furniture.DAY, furniture.DUSK, furniture.NIGHT])
def test_light_never_changes_the_size_of_anything(light):
    for thing in furniture.THINGS:
        assert furniture.lit_picture(thing.id, light).size == furniture.picture(thing.id).size, thing.id
    for wall in furniture.WALLS:
        assert furniture.lit_room(wall.id, light).size == (furniture.ROOM_W, furniture.ROOM_H)


def test_lamps_shine_at_night_and_the_window_lets_the_sun_in():
    assert furniture.glow_spot("lamp", furniture.DAY, 50, 54) is None and furniture.glow_spot("lamp", furniture.NIGHT, 50, 54)
    assert furniture.glow_spot("window", furniture.NIGHT, 50, 24) is None
    assert furniture.glow_spot("window", furniture.DAY, 50, 24)[2] > furniture.FLOOR                   # 陽光落在地板上
    assert furniture.glow_spot("bed", furniture.NIGHT, 24, 53) is None
    look = [(sprites.Look(stage=4), False)]
    day, night = (nest.picture(nest.fresh(), look, 1, light=light)[0] for light in (furniture.DAY, furniture.NIGHT))
    assert day.convert("L").resize((1, 1)).getpixel((0, 0)) > night.convert("L").resize((1, 1)).getpixel((0, 0))


@pytest.mark.parametrize(("claims", "melds", "flowers"), [
    ([], 3, 2),
    ([(0, 1), (1, 3), (3, 4)], 3, 2),
    (["win", "pung", (0, 1), (1, 3)], 4, 4),
    (["win", "kong", "pung", (0, 1), (1, 3), (3, 4)], 3, 8),
])
def test_a_full_mahjong_table_has_no_tile_or_button_on_top_of_another(play, monkeypatch, claims, melds, flowers):
    w = play("mahjong")
    w.cancel()
    game, boxes = w.game, []
    game.turn, game.phase, game.last_discard = 1, "claim" if claims else "discard", (3, 2) if claims else None
    monkeypatch.setattr(game, "claim_options", lambda _p: [("chow", *one) if isinstance(one, tuple) else one for one in claims])
    for p in range(4):
        game.discards[p] = list(range(24))
        game.melds[p] = [mahjong.Meld("pung", [t] * 3) for t in range(3)]
        game.hands[p] = list(range(7))
        game.flowers[p] = [34, 35]
    game.hands[0] = [0, 1, 2, 3, 4, 5, 9]                          # 聽一筒：手牌上面多一條，也不能疊到
    game.melds[0] = [mahjong.Meld("pung", [t] * 3) for t in range(melds)]
    game.flowers[0] = [34 + t for t in range(flowers)]
    plates, buttons = [], []
    monkeypatch.setattr(w, "_tile", lambda x, y, _t, width=mahjong_ui.TW, height=mahjong_ui.TH, **_k: boxes.append((x, y, x + width, y + height)))
    monkeypatch.setattr(game_table, "seat", lambda _w, x, y, width, *_a, **_k: plates.append((x, y, x + width, y + game_table.SEAT_H)))
    monkeypatch.setattr(game_table, "button", lambda _w, x, y, width, height, *_a, **_k: buttons.append((x, y, x + width, y + height)))
    w.render()
    middle = (w.W / 2 - 92, mahjong_ui.MIDDLE - 92, w.W / 2 + 92, mahjong_ui.MIDDLE + 92)
    everything = [*boxes, *plates, *buttons, middle]
    assert len(plates) == 4 and len(boxes) == 4 * (24 + 7) + 3 * (9 + 2) + 3 * melds + flowers + (not claims) and len(buttons) >= len(claims) + bool(claims)
    for k, a in enumerate(everything):
        assert a[0] >= 18 and a[1] >= 18 and a[2] <= w.W - 18 and a[3] <= w.H - 18
        for b in everything[k + 1:]:
            assert a[2] <= b[0] + 1 or b[2] <= a[0] + 1 or a[3] <= b[1] + 4 or b[3] <= a[1] + 4, (a, b)       # 直排的牌背本來就疊一點邊


def test_the_end_of_a_mahjong_hand_shows_who_won_and_the_scores(play):
    w = play("mahjong")
    w.cancel()
    w.game.hands[2] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 27]
    w.game.last_discard = (0, 27)
    w.game._finish(2, 0)
    w.render()
    words = [w.cv.itemcget(item, "text") for item in w.cv.find_all() if w.cv.type(item) == "text"]
    assert any(word.startswith("老穩胡你的牌") for word in words)
    assert sum(any(word.startswith(f"{name}　") for word in words) for name in mahjong.NAMES) == 4


def test_card_names_in_the_dinner_mystery_do_not_run_into_the_hand_tag(play):
    w = play("deduction")
    w.game.hands[0] = list(deduction.ALL_CARDS)
    for card in ("推理小說家", "主廚阿德", "隔熱手套"):
        w.pick = [card if card in cat else old for cat, old in zip(deduction.CATEGORIES, w.pick, strict=True)]
        w.render()
        texts = {item: w.cv.itemcget(item, "text") for item in w.cv.find_all() if w.cv.type(item) == "text"}
        tags = [w.cv.bbox(item) for item, text in texts.items() if text == "手牌"]
        names = [w.cv.bbox(item) for item, text in texts.items() if text in deduction.ALL_CARDS]
        assert len(tags) == len(deduction.ALL_CARDS)
        for a in names:
            assert all(a[2] < b[0] or b[2] < a[0] or a[3] <= b[1] + 6 or b[3] <= a[1] + 6 for b in tags), a


def test_every_card_of_the_dinner_mystery_has_its_own_picture():
    pictures = {deduction_art.icon(card, 32).tobytes() for card in deduction.ALL_CARDS}
    assert len(pictures) == len(deduction.ALL_CARDS) == len(deduction_art.DRAW)
    assert deduction_art.icon("大廳", 27, True).size == (27, 27)


def _contrast(one: str, other: str) -> float:
    def light(colour: str) -> float:
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for w, c in zip((.2126, .7152, .0722), parts, strict=True))
    high, low = sorted((light(one), light(other)), reverse=True)
    return (high + .05) / (low + .05)


@pytest.mark.parametrize("game_id, shade", [("gomoku", "#2b1e17"), ("bigtwo", "#2b1e17"), ("sudoku", "#eef2f5")])
def test_the_strip_under_the_table_has_its_colour(tk_root, tmp_path, monkeypatch, game_id, shade):
    """按鈕的圓角外面也要是桌面的顏色：圖沒有透明的部分，用錯會露出白色的角。"""
    from tkinter import ttk

    from cmuh_common import cardart, game_launcher, paths, ui_widgets
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    before = ttk.Style(tk_root).theme_use()
    style = ui_widgets.install(tk_root)
    window = game_launcher.Launcher(tk_root)._build(game_id)
    try:
        assert style.lookup(window.foot.cget("style"), "background") == shade == style.lookup(window.msg.cget("style"), "background")
        name = f"Foot{shade[1:]}"
        for part in window.foot.winfo_children():
            assert part.cget("style").startswith(name), part
            if part.winfo_class() == "TButton":
                assert style.layout(part.cget("style"))[0][0].startswith(name)
        images = tk_root.nametowidget(".")._ui_widget_images
        plain = "#ffffff" if shade == "#eef2f5" else cardart._mix(shade, "#fff5e1", .09)
        for kind, face in (("TButton", plain), ("Primary.TButton", "#35699a" if shade == "#eef2f5" else "#e9bc62"), ("TCheckbutton", shade),
                           ("TCombobox", "#ffffff")):
            game_table.ground(window.win, shade)
            assert _contrast(str(style.lookup(f"{name}.{kind}", "foreground")), face) >= 4.5, kind
        corner = images.frame("#f5ebd6", "#f5ebd6", on=shade).get(0, 0)
        assert corner == tuple(int(shade[i:i + 2], 16) for i in (1, 3, 5))
    finally:
        window.close()
        style.theme_use(before)
