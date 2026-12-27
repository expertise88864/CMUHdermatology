"""下到一半的局：收起、關掉、壞掉的存檔、換日，都要接得回來或安靜地開新局（使用者 2026-12-24）。"""
import json
import random
import time
from collections import deque
from datetime import date

import pytest

from cmuh_common import game_launcher, game_saves, paths
from cmuh_common.cards.deck import Card
from cmuh_common.tablegames import nonogram_ui, sudoku_ui

KEPT = [game_id for game_id, game in game_launcher.GAMES.items() if game.keeps]


@pytest.fixture
def play(tk_root, tmp_path, monkeypatch):
    """像在休閒模式按按鈕一樣開遊戲；`play(id)` 回傳視窗。"""
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))
    launchers = []

    def start(game_id, fresh=False):
        if fresh or not launchers:                     # 新的 Launcher＝主程式重開
            launchers.append(game_launcher.Launcher(tk_root))
        launchers[-1].open(game_id)
        return launchers[-1]._windows[game_id]

    yield start
    for launcher in launchers:
        for window in launcher._windows.values():
            if window.exists():
                window.close()


def pump(root, until, secs=5.0):
    end = time.monotonic() + secs
    while not until() and time.monotonic() < end:
        root.update()
        time.sleep(.01)
    return until()


def slots(tmp_path):
    path = tmp_path / game_saves.FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def click(w, action):
    """點畫面上真的會做這件事的地方。"""
    for x1, y1, x2, y2, cb in reversed(w.hits):
        if cb.__defaults__ and cb.__defaults__ == action:
            w.click_at((x1 + x2) / 2, (y1 + y2) / 2)
            return
    raise AssertionError(f"畫面上點不到 {action}")


def one_move(w, root):
    """替使用者走一步；走法跟平常的操作同一條路。"""
    name, g = w.game_id, getattr(w, "game", None)
    if name in ("bigtwo", "pickred", "sevens", "colorcard"):
        assert pump(root, lambda: g.turn == 0, 15)
    if name in ("bigtwo", "sevens", "pickred"):
        w.click_item("hand", g.hands[0][-1])
    elif name == "colorcard":
        w.draw()
    elif name == "mahjong":
        for _ in range(9):                               # 有人打出能碰、能吃的：說「過」，等到自己摸牌
            assert pump(root, lambda: g.over or bool(w.hits and g.phase == "claim" and g.claim_options(0)) or (g.turn == 0 and g.phase == "discard" and len(g.hands[0]) % 3 == 2), 15)
            if g.phase != "claim":
                break
            w.resolve(None)
        w.click_at(*next(((h[0] + h[2]) / 2, (h[1] + h[3]) / 2) for h in reversed(w.hits)))
    elif name == "bridge":
        assert pump(root, lambda: g.phase == "bidding" and g.turn == 0, 15)
        w.click_at(*next(((h[0] + h[2]) / 2, (h[1] + h[3]) / 2) for h in reversed(w.hits)))
    elif name == "xiangqi":
        frm, to = g.moves()[0]
        click(w, (frm,))
        click(w, (to,))
    elif name == "checkers":
        frm, to = g.moves(0)[0][:2]
        click(w, (frm,))
        click(w, (to,))
        w.finish_animations()
    elif name == "sudoku":
        i = g.grid.index(0)
        click(w, (i,))
        click(w, (g.solution[i],))
    elif name == "nonogram":
        click(w, (g.solution.index(True) if True in g.solution else g.solution.index(1),))
    elif name == "deduction":
        assert pump(root, lambda: g.turn == 0, 15)
        for k, card in enumerate(w.pick):
            if card is None:
                click(w, (k, game_card(k)))
        w.suggest()
    elif name == "dinner":
        w.pick = min(g.ready())
        w.answer(g.case.ate[w.pick])
    elif name == "dicepoker":
        w.click_at(250, 257)
    elif name == "gomoku":
        w.play(g.size * 7 + 7)
    else:                                                # 踩地雷
        w.no_guess = False
        w.new_game()
        w._act(w.board.reveal(0))
        w.board.toggle_flag(w.board.mine.index(1))


def game_card(k):
    from cmuh_common.tablegames import deduction
    return deduction.CATEGORIES[k][0]


def frozen(w):
    """電腦停手，這時的進度才不會再變。"""
    w.stop_turn()
    state = w.progress()
    assert state, w.game_id
    return {k: v for k, v in state.items() if k != "secs"}


@pytest.mark.parametrize("game_id", KEPT)
def test_every_game_continues_where_it_was_left(play, tk_root, tmp_path, game_id):
    w = play(game_id)
    one_move(w, tk_root)
    before = frozen(w)
    w.win.destroy()                                      # 主程式結束時就是這樣，沒有經過 close()
    (slot, row), = slots(tmp_path).items()
    assert slot.split(":")[0] == game_id and row["note"] and "None" not in row["note"]
    again = play(game_id, fresh=True)
    assert frozen(again) == before
    assert again.win.winfo_exists() and not (hasattr(again, "recorded") and again.recorded)
    assert type(again.game if hasattr(again, "game") else again.board) is type(w.game if hasattr(w, "game") else w.board)


@pytest.mark.parametrize("game_id", KEPT)
def test_escape_hides_at_once_and_opening_again_brings_the_same_window_back(play, tk_root, tmp_path, game_id):
    w = play(game_id)
    one_move(w, tk_root)
    w.win.update()
    w.win.focus_force()
    w.win.event_generate("<Escape>", when="now")
    assert w.win.state() == "withdrawn" and slots(tmp_path)
    assert play(game_id) is w and w.win.state() != "withdrawn"


@pytest.mark.parametrize("game_id", ["slots", "romance"])
def test_games_with_their_own_save_also_hide(play, tk_root, tmp_path, game_id):
    w = play(game_id)
    w.win.update()
    w.win.focus_force()
    w.win.event_generate("<Escape>", when="now")
    assert w.win.state() == "withdrawn" and not slots(tmp_path)
    assert play(game_id) is w and w.win.state() != "withdrawn"


@pytest.mark.parametrize("game_id", KEPT)
def test_a_damaged_save_is_dropped_and_a_new_game_starts(play, tmp_path, game_id):
    slot = f"{game_id}:daily" if game_id == "sudoku" else game_id
    broken = [{}, {"game": {"object": "Popen", "fields": {}}}, {"game": None, "size": [3, 3], "day": "", "moves": [1, 1]}]
    for state in broken:
        (tmp_path / game_saves.FILE).write_text(json.dumps(
            {slot: {"rev": game_saves.REV, "at": 1, "note": "", "state": state}}), encoding="utf-8")
        w = play(game_id, fresh=True)
        assert w.exists() and w.progress() is None
        w.close()
        assert slots(tmp_path) == {}


def test_opening_without_playing_leaves_nothing_behind(play, tk_root, tmp_path):
    for game_id in ("bigtwo", "sudoku", "xiangqi"):
        w = play(game_id)
        w.win.update()
        w.close()
    assert slots(tmp_path) == {}


def test_a_finished_or_abandoned_game_is_forgotten(play, tk_root, tmp_path):
    w = play("gomoku")
    one_move(w, tk_root)
    w.save_progress()
    assert "gomoku" in slots(tmp_path)
    w.new_game()
    w.save_progress()
    assert slots(tmp_path) == {}


def test_the_computer_takes_its_turn_after_coming_back(play, tk_root):
    w = play("gomoku")
    one_move(w, tk_root)
    w._think_id += 1                                     # 電腦還沒下就被關掉
    w.win.destroy()
    again = play("gomoku", fresh=True)
    assert len(again.game.moves) == 1
    assert pump(tk_root, lambda: len(again.game.moves) == 2, 20)


def test_the_running_total_of_mahjong_and_bridge_survives_a_finished_hand(play, tk_root):
    w = play("mahjong")
    w.touch()
    w.stop_turn()
    w.round.score, w.game.exhausted = [5, -5, 0, 0], True
    w._finish()
    w.win.destroy()
    again = play("mahjong", fresh=True)
    assert again.round.score == [5, -5, 0, 0] and again.game.over and again.round.number == 1
    again.go_on()
    assert again.round.number == 2 and not again.game.over
    w = play("bridge")
    w.touch()
    w.stop_turn()
    w.total, w.game.phase = [90, 0], "over"
    w.win.destroy()
    again = play("bridge", fresh=True)
    assert again.total == [90, 0] and again.game.phase == "bidding"


# ── 數獨、數織：計時與每日一題 ──────────────────────────────────────────

def test_the_clock_stops_while_hidden_and_continues_after_reopening(play, tk_root, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    w = play("nonogram")
    now[0] += 30
    w.mark(w.game.solution.index(1), 1)
    w.hide()
    now[0] += 3600
    w.present()
    now[0] += 5
    assert w.secs() == pytest.approx(35)
    w.win.destroy()
    now[0] += 999
    assert play("nonogram", fresh=True).secs() == pytest.approx(35)


def test_each_puzzle_mode_keeps_its_own_progress(play, tk_root, tmp_path):
    w = play("sudoku")
    w.put(w.game.solution[w.sel])
    daily = list(w.game.grid)
    w.start("easy")
    assert w.game.grid != daily
    w.sel = w.game.grid.index(0)
    w.put(w.game.solution[w.sel])
    easy = list(w.game.grid)
    w.start("daily")
    assert w.mode == "daily" and w.game.grid == daily and w.day
    w.start("easy")
    assert w.game.grid == easy
    w.start("easy")                                      # 再點同一個模式：要換一題新的
    assert w.game.grid != easy


@pytest.mark.parametrize("window, mode", [(sudoku_ui.SudokuWindow, "daily"), (nonogram_ui.NonogramWindow, "d10")])
def test_yesterdays_daily_puzzle_is_not_todays(tk_root, tmp_path, window, mode):
    def build(day):
        w = window(tk_root, records_path=str(tmp_path / "r.json"), store_path=str(tmp_path / "p.json"), today=lambda: day)
        w.keep_progress(str(tmp_path / game_saves.FILE))
        return w

    w = build(date(2026, 12, 24))
    old = w.game
    w.touch()
    if mode == "daily":
        w.put(old.solution[w.sel])
    else:
        w.mark(0, 2)
    w.win.destroy()
    assert slots(tmp_path)
    w = build(date(2026, 12, 25))
    try:
        assert w.day == "2026-12-25" and w.progress() is None and w.game.solution != old.solution
    finally:
        w.close()


def test_minesweeper_keeps_the_seconds(play, tk_root):
    w = play("minesweeper")
    one_move(w, tk_root)
    w.started_at -= 42
    w.win.destroy()
    again = play("minesweeper", fresh=True)
    assert 42 <= again._elapsed() < 44 and int(again.panel.secs) >= 42
    assert again._timer_id is not None


# ── 轉換與檔案 ───────────────────────────────────────────────────────

class Thing:
    def __init__(self):
        self.rng, self.card = random.Random(1), Card(3, 2)


def test_pack_round_trip():
    value = {"a": [1, 2.5, None, True, "字"], ("p", 1): (1, (2, 3)), 7: {3, 1, 2}, "f": frozenset({"x"}), "empty": {},
             "card": Card(3, 2)}
    text = json.dumps(game_saves.pack(value))
    assert game_saves.unpack(json.loads(text), {"Card": Card}) == value
    back = game_saves.unpack(json.loads(json.dumps(game_saves.pack(Thing()))), {"Card": Card, "Thing": Thing})
    assert back.card == Card(3, 2) and isinstance(back.rng, random.Random)
    with pytest.raises(KeyError):                        # 沒列出的類別一律不建立
        game_saves.unpack({"object": "Popen", "fields": {}}, {})
    with pytest.raises(TypeError):
        game_saves.pack(deque([1]))


def test_an_unreadable_file_is_never_overwritten(tmp_path, monkeypatch):
    from cmuh_common import atomic_io
    path = tmp_path / game_saves.FILE
    path.write_text('{"gomoku": {}}', encoding="utf-8")
    monkeypatch.setattr(atomic_io, "safe_load_json_ex", lambda *_a, **_k: (None, "error"))
    game_saves._store(str(path), "bigtwo", {"rev": 1})
    assert path.read_text(encoding="utf-8") == '{"gomoku": {}}' and game_saves.saved(str(path)) == []


def test_saved_lists_the_latest_first_and_skips_other_versions(tmp_path):
    path = tmp_path / game_saves.FILE
    row = {"rev": game_saves.REV, "note": "", "state": {}}
    path.write_text(json.dumps({"a": row | {"at": 1}, "b": row | {"at": 9}, "c": row | {"at": 5, "rev": 0}, "d": 3}),
                    encoding="utf-8")
    assert [slot for slot, _row in game_saves.saved(str(path))] == ["b", "a"]


def test_the_board_is_centred_as_soon_as_it_opens(play, monkeypatch):
    w = play("minesweeper")
    w.win.update()
    wide, tall = w._board_size(w.z)
    assert w.cv.winfo_width() - wide > 20                # 視窗比棋盤寬，看得出有沒有置中
    assert abs(w.ox - (w.cv.winfo_width() - wide) / 2) < 1 and abs(w.oy - (w.cv.winfo_height() - tall) / 2) < 1


# ── 2026-12-24 補審 ──────────────────────────────────────────────────
@pytest.mark.parametrize("game_id", ["mahjong", "bridge"])
def test_the_running_total_survives_going_to_the_next_hand(play, tk_root, tmp_path, game_id):
    w = play(game_id)
    w.touch()
    w.stop_turn()
    if game_id == "mahjong":
        w.game.exhausted = True
        w.round.score = [5, -5, 0, 0]
        w._finish()
        w.go_on()
    else:
        w.game.phase = "over"
        w.total = [40, 0]
        w.new_deal()
    def now(window):
        return (list(window.round.score), window.round.dealer) if game_id == "mahjong" else (list(window.total), window.dealer)
    before = now(w)
    w.win.destroy()
    assert now(play(game_id, fresh=True)) == before


@pytest.mark.parametrize("game_id", ["sudoku", "nonogram"])
def test_a_hint_alone_is_worth_keeping(play, tmp_path, game_id):
    w = play(game_id)
    w.hint()
    before = frozen(w)
    w.win.destroy()
    assert frozen(play(game_id, fresh=True)) == before


def test_a_save_that_failed_is_tried_again(play, tmp_path, monkeypatch):
    w = play("sudoku")
    w.hint()
    real = game_saves._load
    monkeypatch.setattr(game_saves, "_load", lambda _path: None)
    w.save_progress()
    monkeypatch.setattr(game_saves, "_load", real)
    assert not slots(tmp_path)
    w.save_progress()
    assert slots(tmp_path)


def test_a_finished_game_that_could_not_be_removed_is_removed_later(play, tmp_path, monkeypatch):
    w = play("sudoku")
    w.hint()
    w.save_progress()
    w._touched = None                                    # 開了新的一局，還沒動
    real = game_saves._load
    monkeypatch.setattr(game_saves, "_load", lambda _path: None)
    w.save_progress()
    monkeypatch.setattr(game_saves, "_load", real)
    assert slots(tmp_path)
    w.save_progress()
    assert not slots(tmp_path)


def test_a_minefield_ready_while_hidden_starts_at_zero(play, monkeypatch):
    w = play("minesweeper")
    now = [100.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    w.no_guess = False
    w.new_game()
    w.pause_clock(True)
    now[0] += 50
    w._act(w.board.reveal(0))
    assert w._elapsed() == 0
    w.pause_clock(False)
    now[0] += 3
    assert w._elapsed() == 3
