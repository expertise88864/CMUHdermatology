"""輸得溫和、段位、休閒頁今天得到什麼（使用者 2026-12-27）。"""
import json
import time
import tkinter as tk
from datetime import date
from types import SimpleNamespace

import pytest

from cmuh_common import cardart, game_feats, game_fx, game_launcher, game_praise, game_records, leisure_tab, paths
from cmuh_common.cards import bigtwo
from cmuh_common.cards.deck import Card
from cmuh_common.tablegames import checkers, dicepoker
from cmuh_common.tablegames import xiangqi as xq


# ── 輸的時候說一件做得好的事 ──

def bigtwo_window(mine, others=(9, 9, 0), match=None, played=()):
    game = SimpleNamespace(hands=[[Card(3, 0)] * n for n in (mine, *others)], log=list(played), winner=3)
    return SimpleNamespace(game_id="bigtwo", game=game, match=match)


def test_big_two_praise_is_something_that_really_happened():
    full = [Card(5, 0), Card(5, 1), Card(5, 2), Card(9, 0), Card(9, 1)]
    assert game_praise.said(bigtwo_window(2)) == "只剩 2 張，再一手就走完了。"
    assert game_praise.said(bigtwo_window(8, played=[(0, full)])) == f"你打出了{bigtwo.KIND_NAME['fullhouse']}。"
    assert game_praise.said(bigtwo_window(8, played=[(1, full)])) == "剩的牌比另外兩家都少。"            # 別人打的不算你的
    assert game_praise.said(bigtwo_window(10)) == ""                                               # 沒有就不硬誇
    folded = SimpleNamespace(saved=6, score=[-20, 5, 10, 5])
    assert game_praise.said(bigtwo_window(10, match=folded)) == "見好就收，少扣了 6 分。"
    assert game_praise.said(bigtwo_window(10, match=SimpleNamespace(saved=0, score=[8, -9, 11, -10]))) == "總分第二，就差一家。"


def test_xiangqi_praise_counts_only_the_pieces_you_took():
    game = SimpleNamespace(history=[((0, 9), -xq.ROOK), ((9, 0), xq.CANNON), ((3, 4), -xq.PAWN)])
    window = SimpleNamespace(game_id="xiangqi", game=game, human=xq.RED)
    assert game_praise.said(window) == "你吃掉了對方的車。"
    window.human = xq.BLACK
    assert game_praise.said(window) == f"你吃掉了對方的{xq.NAMES[xq.RED][xq.CANNON]}。"
    window.game.history = []
    assert game_praise.said(window) == ""


def test_checkers_and_dice_praise():
    jumps = SimpleNamespace(history=[(0, 1, 9, [1, 3, 5, 9]), (1, 2, 40, [2, 6, 10, 20, 30, 40])])
    assert game_praise.said(SimpleNamespace(game_id="checkers", game=jumps)) == "最漂亮的一步連跳了 3 次。"
    sheet = dicepoker.Sheet()
    sheet.filled.update(small=30, five=0)
    assert game_praise.said(SimpleNamespace(game_id="dicepoker", game=SimpleNamespace(me=SimpleNamespace(sheet=sheet)))) == "你擲出了小順。"
    assert isinstance(checkers.Game().history, list)


def test_every_real_window_can_be_asked(tk_root, tmp_path, monkeypatch):
    """真的把每個遊戲打開問一次：引擎改了名字，這裡會先知道。"""
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    launcher = game_launcher.Launcher(tk_root)
    try:
        for game_id, say in game_praise._SAY.items():
            launcher.open(game_id)
            window = launcher._windows[game_id]
            assert isinstance(say(window), str), game_id
    finally:
        for window in launcher._windows.values():
            window.win.destroy()


def test_praise_never_breaks_the_card():
    assert game_praise.said(SimpleNamespace(game_id="bigtwo")) == ""
    assert game_praise.said(SimpleNamespace()) == ""


class Host:
    """最少的遊戲視窗。"""
    game_id = "xiangqi"

    def __init__(self, folder):
        self.records_path = str(folder / game_records.GENERIC_FILE)
        self.human, self.again = xq.RED, 0
        self.game = SimpleNamespace(history=[((0, 9), -xq.ROOK)])

    def new_game(self):
        self.again += 1


@pytest.fixture
def table(tk_root, tmp_path):
    top = tk.Toplevel(tk_root)
    cv = tk.Canvas(top, width=960, height=640)
    cv.pack()
    tk_root.update()
    host = Host(tmp_path)
    yield SimpleNamespace(fx=game_fx.ResultFx(top, cv, on_again=host.new_game), host=host, cv=cv, folder=tmp_path,
                          said=lambda: [cv.itemcget(i, "text") for i in cv.find_all() if cv.type(i) == "text"])
    top.destroy()


def until(tk_root, ready, seconds=5):
    end = time.monotonic() + seconds
    while not ready() and time.monotonic() < end:
        tk_root.update()
        time.sleep(.005)
    assert ready()


def won(folder, count, game_id="xiangqi"):
    (folder / game_records.GENERIC_FILE).write_text(json.dumps({game_id: {"win": count}}), encoding="utf-8")


def test_a_lost_game_says_one_good_thing(tk_root, table):
    table.fx.show("loss", title="被將死了", detail="老穩贏了", delay_ms=0)
    until(tk_root, lambda: table.fx.active)
    assert "你吃掉了對方的車。" in table.said() and "老穩贏了" in table.said()
    table.fx.show("win", delay_ms=0)                                                  # 下一局贏了：不留著上一局的話
    until(tk_root, lambda: table.fx.active)
    assert "你吃掉了對方的車。" not in table.said()


def test_nothing_good_to_say_falls_back_to_a_kind_word(tk_root, table):
    table.host.game.history = []
    table.fx.show("loss", delay_ms=0)
    until(tk_root, lambda: table.fx.active)
    assert any(line in table.said() for line in game_fx.CHEER)


def test_a_new_rank_is_announced_once(tk_root, table):
    won(table.folder, 5)
    game_feats.watch(table.host)
    won(table.folder, 6)
    table.fx.show("win", badges=["連勝 ×2"], delay_ms=240)
    until(tk_root, lambda: table.fx.active)
    assert "象棋二段" in table.said() and "連勝 ×2" in table.said()
    table.fx.show("win", delay_ms=0)
    until(tk_root, lambda: table.fx.active)
    assert "象棋二段" not in table.said()


@pytest.mark.parametrize("badges, papers", [([], game_fx.FEW_PAPERS), (["連勝 ×3"], game_fx.PAPERS), (["成就：絕殺"], game_fx.MANY_PAPERS)])
def test_the_celebration_is_as_big_as_what_happened(tk_root, table, monkeypatch, badges, papers):
    monkeypatch.setattr(game_fx, "_calm", lambda: False)
    monkeypatch.setattr(game_fx, "LASTS", 60)                                         # 電腦忙的時候，紙片不會在數之前就收走
    table.fx.show("win", badges=badges, delay_ms=0)
    until(tk_root, lambda: table.fx.active)
    assert len(table.fx._parts) == papers


def test_the_card_is_ready_before_it_appears(tk_root, table, monkeypatch):
    pytest.importorskip("PIL")
    drawn, sheet = [], game_fx._sheet
    monkeypatch.setattr(game_fx, "_sheet", lambda *a: drawn.append(table.fx.state) or sheet(*a))
    table.fx.show("loss", title="被將死了", detail_fn=lambda: "老穩贏了", delay_ms=300)
    until(tk_root, lambda: table.fx.active)
    assert drawn == [None]                                                             # 等的時候畫好，出現時不再畫
    assert table.said().count("老穩贏了") == 1


def test_many_badges_wrap_inside_the_card(tk_root, table):
    names = ["連勝 ×5", "成就：楚河霸主", "成就：運籌帷幄", "成就：將軍", "新紀錄"]
    table.fx.show("win", badges=names, delay_ms=0)
    until(tk_root, lambda: table.fx.active)
    cv = table.cv
    spots = [cv.bbox(i) for i in cv.find_all() if cv.type(i) == "text" and cv.itemcget(i, "text") in names]
    assert len(spots) == 5 and len({box[1] for box in spots}) > 1
    assert min(box[0] for box in spots) > 200 and max(box[2] for box in spots) < 760


# ── 段位 ──

def test_ranks_come_from_wins():
    assert [game_feats.dan("bigtwo", n) for n in (0, 1, 2, 3, 49, 50, 999)] == [0, 1, 1, 2, 11, 12, 12]
    assert [game_feats.dan("xiangqi", n) for n in (1, 2, 5, 6, 100)] == [0, 1, 1, 2, 12]
    assert all(game_feats.dan(game_id, 999) == 0 for game_id in ("slots", "colorcard", "romance"))
    assert set(game_feats.FOUR_PLAYERS) < set(game_launcher.GAMES)


def test_two_loved_games_reach_every_gift_and_nothing_is_taken_away():
    most = max(need for need, _name in game_feats.GIFTS.values())
    assert game_feats.score(2, {"pickred": 45, "sevens": 45}) >= most                    # 成就最少的兩個遊戲，不用全拿也到得了
    assert game_feats.score(12, {}) == 12                                              # 原本的成就數一個都不少
    assert game_feats.score(0, {"bigtwo": 1, "sudoku": 2, "nonogram": 2}) == 2             # 只看最熟的兩個


def test_gifts_use_the_same_number(tmp_path):
    won(tmp_path, 12)
    assert game_records.wins(lambda name: str(tmp_path / name))["feats"] == 3


def test_an_unreadable_record_never_stops_a_game():
    host = SimpleNamespace(game_id="xiangqi", records_path=None, stats_path=None)
    game_feats.watch(host)
    assert game_feats.risen(host) == ""


# ── 休閒頁 ──

TODAY = date(2026, 12, 27)


def words(secs=0.0, before=(), **got):
    days = {f"2026-12-{n + 1:02}": float(one) for n, one in enumerate(before)} | ({TODAY.isoformat(): secs} if secs else {})
    return leisure_tab.daily_words("sudoku", "普通難度", TODAY, days, **got)


def test_daily_words():
    assert words() == "普通難度" and words(before=(200, 220)) == "普通難度"                    # 太少次還說不準
    assert words(before=(200, 240, 300)) == "普通難度，你平常約 4 分鐘"
    assert words(before=(30, 40, 50)) == "普通難度，你平常不到 1 分鐘"
    assert words(190.0, (200, 240, 300)) == "最近兩個月最快的一次"
    assert words(200.0, (190, 240, 300)) == "比平常快 40 秒"
    assert words(250.0, (190, 240, 300)) == "這個月第 4 題"                                  # 比較慢：不提
    assert words(-1.0, food="布丁") == "偷吃布丁的找到了" and words(60.0, picture="音符") == "畫出「音符」，收進畫冊"


@pytest.fixture
def page(tk_root, tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))

    def build(**files):
        for name, data in files.items():
            (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        top = tk.Toplevel(tk_root)
        top.geometry("1300x700+0+0")
        made = leisure_tab.build_leisure_tab(top)
        until(tk_root, lambda: made._seen and not made._waiting, 30)
        tk_root.update()
        return made
    return build


def test_two_weeks_are_shown_without_blame(page):
    today = date.today().isoformat()
    strip = page(puzzles={"sudoku": {"daily": {today: 200.0}}})._strip
    said = [strip.itemcget(i, "text") for i in strip.find_all() if strip.type(i) == "text"]
    fills = [strip.itemcget(i, "fill") for i in strip.find_all() if strip.type(i) == "polygon"]
    assert said == ["最近兩週", "這個月 1 題"]
    assert fills == [leisure_tab._FILLED[0]] * 13 + [leisure_tab._FILLED[1]]


def test_a_new_player_sees_no_empty_strip(page):
    assert not page()._strip.winfo_manager()


def test_ranks_on_the_tiles_and_arrow_keys(tk_root, page):
    made = page(game_records={"bigtwo": {"win": 14}})
    assert made._tiles["bigtwo"]._rank.cget("text") == "四段" and made._tiles["pickred"]._rank.cget("text") == ""
    went = []
    for tile in made._tiles.values():
        tile.focus_set = lambda tile=tile: went.append(tile.title)
    names = {game_id: tile.title for game_id, tile in made._tiles.items()}
    made._tiles["bigtwo"]._go("right")
    made._tiles["bigtwo"]._go("left")                                                 # 最左邊：不動
    made._tiles["bigtwo"]._go("down")
    made._tiles["minesweeper"]._go("up")
    assert went == [names["pickred"], names["minesweeper"], names["bigtwo"]]
    made.to_top()
    tk_root.update()
    seen = made._canvas.canvasy(0)
    made.show_tile(made._tiles["sudoku"])
    tk_root.update()
    assert made._canvas.canvasy(0) > seen                                             # 走到畫面外會捲過去


def test_the_xiangqi_board_keeps_its_size_and_lines():
    pytest.importorskip("PIL")
    board = cardart._xq_board(40, 26, 2)
    assert board.size == (372, 412) and board.mode == "RGBA" and board.getextrema()[3] == (255, 255)
    dark, plain = sum(board.getpixel((26 + 40, 26 + 60))[:3]), sum(board.getpixel((26 + 60, 26 + 60))[:3])
    assert dark < plain * .6


def test_every_daily_game_has_a_history_and_a_hint_still_counts_as_done(tmp_path):
    """今日挑戰加了新的遊戲（象棋殘局）、或用提示做完，休閒頁都要認得。"""
    import json

    from cmuh_common import game_launcher, game_records
    path = lambda name: str(tmp_path / name)                                                    # noqa: E731
    assert set(game_records.daily_history(path)) == set(game_launcher.DAILY)                    # 一個檔案都還沒有
    day = TODAY.isoformat()
    (tmp_path / "game_records.json").write_text(json.dumps({"xiangqi_book": {day: {"way": "重炮"}}, "dinner_book": {day: {"food": "布丁"}}}), encoding="utf-8")
    (tmp_path / "puzzles.json").write_text(json.dumps({"sudoku": {"days": {day: "", "2026-12-01": ""}, "daily": {"2026-12-01": 90.0}},
                                                       "nonogram": {"days": {f"d15|{day}": "cat"}, "daily": {f"d10|{day}": 61.0}}}), encoding="utf-8")
    got = game_records.daily_history(path)
    assert got["xiangqi"] == got["dinner"] == {day: -1.0}
    assert got["sudoku"] == {day: -1.0, "2026-12-01": 90.0} and got["nonogram"] == {day: 61.0} and got["minesweeper"] == {}
    assert [game_records.daily_seconds(path, game_id, day) for game_id in ("sudoku", "nonogram", "minesweeper")] == [-1.0, 61.0, 0.0]


def test_a_puzzle_done_with_a_hint_is_not_called_the_fastest():
    days = {f"2026-12-{n:02d}": 100.0 for n in range(1, 6)} | {TODAY.isoformat(): -1.0}
    assert "快" not in leisure_tab.daily_words("sudoku", "普通難度", TODAY, days)
