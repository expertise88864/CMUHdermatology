"""休閒頁：小蟎現況、繼續上次、今日挑戰、全部遊戲（使用者 2026-12-24）。"""
import json
import random
import time
import tkinter as tk
from datetime import date, datetime
from tkinter import ttk

import pytest

from cmuh_common import daily_plan, game_launcher, game_pictures, game_records, game_saves, leisure_tab, paths
from cmuh_common.desk_pet import card, catalog, model
from cmuh_common.romance import engine as romance_engine

TODAY = date.today().isoformat()


@pytest.fixture(autouse=True)
def _the_day_of_this_test(monkeypatch):
    """整套測試跑到一半過了午夜：用這一個測試開始時的日期，不是載入檔案時的。"""
    monkeypatch.setitem(globals(), "TODAY", date.today().isoformat())


@pytest.fixture
def conf(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "get_conf_path", lambda name: str(tmp_path / name))

    def put(name, data):
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
    return put


@pytest.fixture
def opened(monkeypatch):
    calls = []
    monkeypatch.setattr(game_launcher.Launcher, "open", lambda _self, game_id, slot="", daily=False: calls.append((game_id, slot, daily)))
    return calls


def build(tk_root, **more):
    top = tk.Toplevel(tk_root)
    top.geometry("1300x1000+0+0")
    page = leisure_tab.build_leisure_tab(top, **more)
    end = time.monotonic() + 30
    while (page._waiting or not page._seen) and time.monotonic() < end:
        tk_root.update()
    return page


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


def texts(widget):
    return [str(w.cget("text")) for w in walk(widget) if isinstance(w, (ttk.Label, ttk.Button))]


def buttons(widget):
    return [w for w in walk(widget) if isinstance(w, ttk.Button)]


def save(at, note, day=""):
    return {"rev": game_saves.REV, "at": at, "note": note, "state": {"day": day}}


def test_every_game_has_a_tile_a_picture_and_opens_when_clicked(tk_root, conf, opened):
    page = build(tk_root)
    assert not page._more_grid.winfo_manager() and page._more.cget("text") == "更多遊戲（3）"       # 推理晚宴、換色接龍、拉霸平常收著
    page._more.invoke()
    tk_root.update()
    assert page._more_grid.winfo_ismapped() and page._more.cget("text") == "收起"
    assert sorted(page._tiles) == sorted(game_launcher.GAMES) == sorted(game_pictures._DRAW)
    for game_id, tile in page._tiles.items():
        assert tile.title == game_launcher.GAMES[game_id].name and tile._photo.width() > 100
        tile._picture.event_generate("<Button-1>", x=5, y=5)
        tile._picture.event_generate("<ButtonRelease-1>", x=5, y=5)
        assert opened.pop() == (game_id, "", False)
    tile._picture.event_generate("<Button-1>", x=5, y=5)
    tile._picture.event_generate("<ButtonRelease-1>", x=5, y=5000)          # 移開才放：不開
    assert not opened
    page.master.destroy()


def test_nothing_played_yet(tk_root, conf, opened):
    page = build(tk_root)
    first, *others = texts(page._resume)
    assert first.startswith("沒有下到一半的遊戲。") and [b.cget("text") for b in buttons(page._resume)] == ["開始"] * 2      # 推薦兩個，不會是今日挑戰那幾個
    assert others and not {"小蟎晚宴", "象棋", "數獨", "數織", "踩地雷"} & set(others)
    assert [b.cget("text") for b in buttons(page._daily)] == ["開始"] * 5
    assert page._tiles["bigtwo"]._note.cget("text") == "跟 3 位電腦玩家"
    page.master.destroy()


def test_unfinished_games_come_first_and_continue_the_right_one(tk_root, conf, opened):
    now = time.time()
    conf(game_saves.FILE, {"xiangqi": save(now - 720, "第 14 回合，普通"), "sudoku:daily": save(now - 60, "還有 31 格", TODAY),
                           "nonogram:d10": save(now - 5, "舊的", "2020-01-01"), "mahjong": save(now - 9000, "第 3 局"),
                           "bridge": save(now - 9999, "累計"), "gone": save(now, "沒有這個遊戲")})
    page = build(tk_root)
    words = texts(page._resume)
    assert words[0] == "數獨" and words[3] == "象棋" and words[4].endswith("12 分鐘前") and words[6] == "麻將" and len(words) == 9
    buttons(page._resume)[0].invoke()
    buttons(page._resume)[1].invoke()
    assert opened == [("sudoku", "sudoku:daily", False), ("xiangqi", "xiangqi", False)]
    assert [b.cget("text") for b in buttons(page._daily)] == ["開始", "開始", "繼續", "開始", "開始"]             # 昨天的數織不算
    buttons(page._daily)[3].invoke()
    assert opened[-1] == ("nonogram", "", True)
    assert page._tiles["bridge"]._note.cget("text") == "下到一半"
    page.master.destroy()


def test_finished_daily_puzzles_show_the_time(tk_root, conf, opened):
    conf("puzzles.json", {"sudoku": {"daily": {TODAY: 200}}, "nonogram": {"daily": {f"d10|{TODAY}": 65.4, f"d15|{TODAY}": 9}}})
    conf("minesweeper_stats.json", {"played": 3, "won": 1, "daily": {TODAY: 61.0}})
    conf("game_records.json", {"dinner_book": {TODAY: {"food": "布丁", "ending": "", "hints": 0}}, "xiangqi_book": {TODAY: {"way": "重炮", "hints": 0}}})
    page = build(tk_root)
    assert [t for t in texts(page._daily) if t.startswith(("完成", "破案", "解開"))] == ["破案了", "解開了", "完成　3:20", "完成　1:05", "完成　1:01"]
    assert not buttons(page._daily)
    page.master.destroy()


def test_the_page_updates_after_a_game_is_put_away(tk_root, conf):
    page = build(tk_root)
    page._games.open("gomoku")
    window = page._games._windows["gomoku"]
    window.win.update()
    window.play(7 * 15 + 7)
    window.hide()
    tk_root.update()
    assert texts(page._resume)[0] == "五子棋" and page._tiles["gomoku"]._note.cget("text") == "下到一半"
    page._games.open("gomoku", slot="gomoku")
    assert window.win.state() != "withdrawn"
    page.master.destroy()


@pytest.mark.parametrize("game_id", list(game_launcher.DAILY))
def test_the_daily_button_opens_todays_puzzle_without_losing_another_one(tk_root, conf, tmp_path, game_id):
    launcher = game_launcher.Launcher(tk_root)
    launcher.open(game_id, daily=True)
    window = launcher._windows[game_id]
    end = time.monotonic() + 30
    while getattr(window, "generating", False) and time.monotonic() < end:
        tk_root.update()
    slot = daily_plan.cards(date.today())[game_id][1]
    try:
        assert window.save_slot() == slot
        board = getattr(window, "game", None) or window.board
        launcher.open(game_id, daily=True)                               # 已經是今天的：不重來
        assert (getattr(window, "game", None) or window.board) is board
        if game_id == "minesweeper":
            window.started_at = time.monotonic()
        elif game_id == "sudoku":
            window.put(window.game.solution[window.sel])
        elif game_id == "dinner":
            window.pick = min(window.game.ready())
            window.answer(window.game.case.ate[window.pick])
        elif game_id == "xiangqi":
            play = window.game
            if play.puzzle.steps > 1:                                    # 一步殺沒有「下到一半」
                play.push(play.puzzle.key)
                play.push(play.puzzle.reply)
                window.touch()
        else:
            window.mark(0, 2)
        window.save_progress()
        if game_id == "minesweeper":
            window.set_mode("classic")
        elif game_id == "dinner":
            window.another("easy")
        elif game_id == "xiangqi":
            window.switch()
        else:
            window.start("r10" if game_id == "nonogram" else "easy")
        assert window.save_slot() != slot
        if game_id == "xiangqi" and play.puzzle.steps == 1:
            return
        launcher.open(game_id, slot=slot)
        assert window.save_slot() == slot and window.progress()
        assert slot in json.loads((tmp_path / game_saves.FILE).read_text(encoding="utf-8"))
    finally:
        window.close()


def test_short_records(conf):
    assert game_records.short(paths.get_conf_path) == {}
    conf("game_records.json", {"bigtwo": {"win": 2, "loss": 1, "streak": 2}, "sudoku": {"win": 4}, "slots": {"win": 1}, "sevens": "壞掉"})
    conf("gomoku_stats.json", {"vs": {"easy|free": {"win": 3, "loss": 1, "streak": 3}, "hard|free": {"loss": 2}}})
    conf("romance_save.json", {"endings": ["a", "b", "a"]})
    conf("slots.json", {"coins": 480})
    assert game_records.short(paths.get_conf_path) == {
        "bigtwo": "贏 2　輸 1　2 連勝", "sudoku": "完成 4 題", "gomoku": "贏 3　輸 3　3 連勝", "slots": "480 枚代幣", "romance": "結局 2/84"}
    assert game_records.ENDINGS == romance_engine.ALL_ENDING_COUNT


@pytest.mark.parametrize("then, said", [("2026-12-24 09:59:40", "剛剛"), ("2026-12-24 09:48", "12 分鐘前"), ("2026-12-24 07:00", "3 小時前"),
                                        ("2026-12-23 23:00", "昨天"), ("2026-12-20 09:00", "12/20"), ("2026-12-24 10:05", "剛剛")])
def test_ago(then, said):
    assert leisure_tab.ago(datetime.fromisoformat(then).timestamp(), datetime(2026, 12, 24, 10)) == said


# ── 小蟎的卡片 ────────────────────────────────────────────────────────

def pet_state():
    state = model.new_state(date(2026, 12, 18), random.Random(1))
    state.enabled = True
    return state


def test_pet_words():
    state, now = pet_state(), datetime(2026, 12, 18, 9, 30)
    pet = state.pets[0]
    pet.nature = "curious"
    said = card.words(state, pet, now)
    assert (said.kind, said.goal, said.done, said.need, said.can_feed) == ("卵・好奇", "再 17 餐長成蟲", 0, 17, False)
    state.meals = {"date": "2026-12-18", "seen": [1], "fed": [], "done": [], "snack": []}
    pet.stage, pet.growth, pet.hungry = 3, 2, True
    said = card.words(state, pet, now)
    assert (said.kind, said.goal, said.can_feed) == ("若蟲・好奇", "再 4 餐長成蟲", True) and said.mood == "肚子餓了。現在可以餵。"
    pet.stage, pet.adult_meals, pet.hungry, pet.variety = catalog.ADULT, 5, False, "cream"
    assert card.words(state, pet, now).goal == "再 3 餐生下一顆蛋"
    state.enabled = False
    assert not card.words(state, pet, now).can_feed and "開關" in card.words(state, pet, now).mood


class FakePet:
    """`DeskPetController` 裡卡片會用到的部分。"""
    def __init__(self):
        self.state, self.calls = pet_state(), []
        self.state.meals = {"date": "2026-12-18", "seen": [1], "fed": [], "done": [], "snack": []}

    def _now(self):
        return datetime(2026, 12, 18, 9, 30)

    def outfit_cache(self, pet):
        return model.effective_outfit(self.state, pet, date(2026, 12, 18))

    def feed(self):
        self.calls.append("feed")
        self.state.meals["fed"] = [1]

    def open_wardrobe(self, pet_id):
        self.calls.append(pet_id)

    def open_dex(self):
        self.calls.append("dex")

    def open_nest(self):
        self.calls.append("nest")

    def refresh_wins(self):
        self.calls.append("wins")


def test_pet_card_follows_the_pet(tk_root, conf, opened):
    pet = FakePet()
    pet.state.pets.append(model.Pet(id=77, name="第二隻", stage=2))
    shown = tk.BooleanVar(tk_root, True)
    page = build(tk_root, pet=pet, pet_var=shown)
    box = next(w for w in walk(page) if isinstance(w, card.PetCard))
    assert box._name.cget("text") == pet.state.pets[0].name and len(box._spans) == 2
    left, right = box._spans[1]
    box._scene.event_generate("<ButtonRelease-1>", x=(left + right) // 2, y=50)
    assert box._name.cget("text") == "第二隻"
    for button in (box._feed, box._nest, box._wardrobe, box._dex):
        button.invoke()
    assert pet.calls == ["wins", "feed", "nest", 77, "dex"] and box._feed.instate(["disabled"])
    del pet.state.pets[1]                                                   # 送去毛囊家族
    box.show()
    assert box._name.cget("text") == pet.state.pets[0].name
    page.master.destroy()


def test_no_button_of_the_pet_card_is_cut_off_on_a_small_screen(tk_root, conf, opened):
    """1024×768 時最右邊的「相簿」以前只剩一條邊（2026-12-30）。"""
    page = build(tk_root, pet=FakePet())
    box = next(w for w in walk(page) if isinstance(w, card.PetCard))
    box._line_up(330)
    assert [int(b.grid_info()["row"]) for b in box._buttons] == [0, 0, 0, 1, 1, 1]
    box._line_up(5000)
    assert {int(b.grid_info()["row"]) for b in box._buttons} == {0}
    page.master.destroy()


def test_without_a_pet_the_page_still_works(tk_root, conf, opened):
    page = build(tk_root)
    box = next(w for w in walk(page) if isinstance(w, card.PetCard))
    assert box._mood.cget("text") == "這台電腦的桌面寵物沒有啟動。" and box._feed.instate(["disabled"])
    page.master.destroy()


def test_a_puzzle_of_an_earlier_day_can_be_continued(tk_root, conf, opened):
    """從月曆補做的題目做到一半：存的是以前的日期，還是列在「繼續上次」。"""
    from cmuh_common.tablegames.nonogram_ui import NonogramWindow
    from cmuh_common.tablegames.sudoku_ui import SudokuWindow
    assert set(game_saves.CATCH_UP) == {f"{name}:{mode}" for name, window in (("sudoku", SudokuWindow), ("nonogram", NonogramWindow)) for mode in window.CATCH_UP}
    now = time.time()
    conf(game_saves.FILE, {"sudoku:past": save(now - 60, "還有 31 格", "2020-01-02"), "nonogram:p10": save(now - 90, "已塗 3/40 格", "2020-01-03"),
                           "nonogram:d10": save(now - 5, "舊的", "2020-01-01")})
    page = build(tk_root)
    assert [text for text in texts(page._resume) if text in ("數獨", "數織")] == ["數獨", "數織"]
    buttons(page._resume)[0].invoke()
    assert opened == [("sudoku", "sudoku:past", False)]
    page.master.destroy()
