# -*- coding: utf-8 -*-
"""說得出理由的提示（數獨、橋牌、推理晚宴）、有名字的棋友、來小窩作客的牌友。"""
import random
from datetime import date, datetime, timedelta

import pytest

from cmuh_common import game_launcher, paths
from cmuh_common.desk_pet import album, catalog, guests, nest, rooms, sprites
from cmuh_common.desk_pet import window as pet_window
from cmuh_common.tablegames import bridge, deduction, sudoku, sudoku_ui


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


def _words(w):
    return " ".join(w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text")


# ── 數獨 ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("level", list(sudoku.LEVELS))
def test_every_step_is_right_and_its_reason_is_true(level):
    puzzle, solution = sudoku.generate(level, random.Random(7))
    grid = list(puzzle)
    while (step := sudoku.next_step(grid, solution)) is not None:
        assert not grid[step.cell] and step.value == solution[step.cell]
        if "所以" in step.why:                              # 先刪候選數：那幾格真的只剩說的那些數字，見 test_fair_hints
            assert level == "hard" and step.around
        elif "只剩這一格能放" in step.why:
            assert [i for i in step.around if not grid[i] and step.value in sudoku.candidates(grid, i)] == [step.cell]
        elif "只剩" in step.why:
            assert sudoku.candidates(grid, step.cell) == {step.value}
        grid[step.cell] = step.value
    assert grid == solution


def test_a_wrong_number_is_explained_first():
    puzzle, solution = sudoku.generate("easy", random.Random(7))
    i = puzzle.index(0)
    for wrong in set(range(1, 10)) - {solution[i]}:
        grid = list(puzzle)
        grid[i] = wrong
        step = sudoku.next_step(grid, solution)
        assert step.cell == i and "不對" in step.why
        assert ("已經有" in step.why) == (wrong not in sudoku.candidates(puzzle, i))


def test_sudoku_hint_explains_then_fills(play):
    w = play("sudoku")
    before = list(w.game.grid)
    w.hint()
    cell = w.sel
    assert w.game.grid == before and w.game.hinted and w.clue.why in _words(w)
    w.hint()
    assert w.clue is None and w.game.grid[cell] == w.game.solution[cell] and w.game.grid.count(0) == before.count(0) - 1
    w.hint()
    w.put(w.game.solution[w.sel])                                       # 自己填也可以
    assert w.clue is None


def test_looking_at_another_cell_leaves_the_hint_where_it_is(play):
    w = play("sudoku")
    w.hint()
    cell = w.sel
    other = next(i for i in range(81) if not w.game.grid[i] and i != cell and i not in w.clue.around)
    w.select(other)
    gold = [w.cv.coords(i)[:2] for i in w.cv.find_all() if w.cv.type(i) == "rectangle" and w.cv.itemcget(i, "fill") == "#f6dc9a"]
    x, y = sudoku_ui.X0 + cell % 9 * sudoku_ui.CELL, sudoku_ui.Y0 + cell // 9 * sudoku_ui.CELL
    assert len(gold) == 1 and gold[0] == pytest.approx([x * w.s + w.ox, y * w.s + w.oy], abs=2)
    w.hint()
    assert w.sel == cell and w.game.grid[cell] == w.game.solution[cell] and not w.game.grid[other]


def test_a_right_number_clears_the_notes_around_it():
    puzzle, solution = sudoku.generate("easy", random.Random(7))
    game = sudoku.Game(puzzle, solution)
    i = puzzle.index(0)
    near = next(j for j in sudoku.PEERS[i] if not puzzle[j])
    wrong = next(v for v in range(1, 10) if v != solution[i])
    game.notes[near] = {solution[i], wrong}
    game.put(i, wrong)
    assert game.notes[near] == {solution[i], wrong}                     # 填錯的不動筆記
    game.put(i, solution[i])
    assert game.notes[near] == {wrong}


# ── 橋牌、推理晚宴 ────────────────────────────────────────────────────

def test_bridge_advice_is_always_playable():
    for seed in range(60):
        g = bridge.Game(random.Random(seed))
        while g.phase != "over":
            if g.phase == "bidding":
                pick, why = g.think_bid(g.turn)
                assert why and (pick is None or g.legal_bid(pick)) and pick == g.ai_bid(g.turn)
                g.bid(g.turn, pick)
            else:
                pick, why = g.think_card(g.turn)
                assert why and pick in g.legal_cards(g.turn)
                g.play(g.turn, pick)


def test_bridge_hint_marks_the_bid_and_goes_away(play):
    w = play("bridge")
    assert w.game.turn == 0
    w.hint()
    assert w.advice == (w.game.ai_bid(0),)
    w.bid(w.advice[0])
    assert w.advice == ()


def test_deduction_advice_uses_only_what_you_know():
    for seed in range(40):
        g = deduction.Game(random.Random(seed))
        for _ in range(60):
            if g.over:
                break
            if g.turn != 0:
                g.ai_move(g.turn)
                continue
            trio, why, sure = g.advise()
            assert why and all(card in cat for card, cat in zip(trio, deduction.CATEGORIES, strict=True))
            hands, answer = g.hands, g.answer
            g.hands, g.answer = [hands[0], [], [], []], ()                           # 看不到的東西拿走，建議要一樣
            assert g.advise() == (trio, why, sure)
            g.hands, g.answer = hands, answer
            if sure:
                assert trio == g.answer
                g.accuse(0, trio)
                break
            g.suggest(0, trio)
            g.end_turn()
        assert g.over


def test_deduction_hint_picks_the_cards(play):
    w = play("deduction")
    w.hint()
    assert tuple(w.pick) == w.game.advise()[0] and "種可能" in _words(w)


def test_the_count_on_the_left_agrees_with_the_notebook(play):
    """沒有人給牌的那一次也可能讓舊線索解開：左邊的數字和右邊的筆記要一致。"""
    w = play("deduction")
    w.game = deduction.Game(random.Random(3))               # 大約一百副裡有一副會剛好直接解開，那時寫的是「知道了」
    known, trio = w.game.know[0], tuple(next(c for c in cat if c not in w.game.hands[0]) for cat in deduction.CATEGORIES)
    known.clues.append((1, set(trio)))
    for card in trio[1:]:
        known.not_held(card, 1)
    w.render()
    left = len(known.possible(deduction.SUSPECTS))
    assert trio[0] not in known.possible(deduction.SUSPECTS) and f"還有 {left} 種可能" in _words(w).split("用什麼")[0]


# ── 棋友 ──────────────────────────────────────────────────────────────

def test_the_board_friends_have_names(play):
    chess, five = play("xiangqi"), play("gomoku")
    assert "老穩" in _words(chess) and "還沒有吃子" in _words(chess) and "電腦" not in _words(chess)
    assert "阿急" in _words(five) and "電腦" not in _words(five)
    five.set_option(level="two")
    assert "阿急" not in _words(five)


# ── 來作客的牌友 ──────────────────────────────────────────────────────

DAYS = [date(2027, 1, 1) + timedelta(days=n) for n in range(90)]


@pytest.fixture
def pet(tk_root, tmp_path):
    now = [datetime(2027, 1, 1, 10)]
    ctl = pet_window.DeskPetController(tk_root, state_path=str(tmp_path / "pet.json"), status_provider=lambda: [], now=lambda: now[0], rng=random.Random(1))
    ctl.state.pets[0].stage = catalog.ADULT
    ctl.set_day = lambda day: now.__setitem__(0, datetime(day.year, day.month, day.day, 10))
    yield ctl
    for dialog in list(ctl._dialogs):
        dialog.destroy()


def test_everyone_comes_about_every_third_day(pet):
    seen = [guests.visiting(pet.state, day) for day in DAYS]
    assert seen == [guests.visiting(pet.state, day) for day in DAYS]
    assert {g.id for g in seen if g} == set(guests.BY_ID) and 28 <= sum(g is not None for g in seen) <= 31
    pet.state.pets[0].stage = 0                                         # 家裡只有蛋：不來
    assert not any(guests.visiting(pet.state, day) for day in DAYS)


def test_a_guest_leaves_one_photo_one_gift_and_nothing_else(pet):
    day = next(d for d in DAYS if guests.visiting(pet.state, d))
    guest = guests.visiting(pet.state, day)
    pet.set_day(day)
    before = {k: v for k, v in pet.state.to_dict().items() if k not in ("album", "trips")}
    trip = {k: v for k, v in pet.state.trips.items() if k not in ("gifts", "door")}
    for _ in range(2):
        room = rooms.NestWindow(pet)
        visitor = room.residents[-1]
        assert visitor.guest is guest and rooms._look(pet, visitor.pet).variety == guest.variety
        for slot, item in guest.wear.items():
            assert getattr(rooms._look(pet, visitor.pet), slot) == item                # 你還沒有的帽子，牠照樣戴著
        room.pat(visitor)
        for _ in range(40):
            room._tick()
        room.win.destroy()
    photos = [p for p in pet.state.album if p["key"].startswith("visit:")]
    assert [p["text"] for p in photos] == [f"{guest.name}第一次來作客"] and album.clean(photos) == photos
    assert album.picture(photos[0]).size
    assert {k: v for k, v in pet.state.to_dict().items() if k not in ("album", "trips")} == before
    assert {k: v for k, v in pet.state.trips.items() if k not in ("gifts", "door")} == trip and len(pet.state.trips["gifts"]) == 1      # 只多一樣伴手禮


def test_an_empty_album_still_starts_with_the_first_meeting(pet):
    """以前就養著、相簿還是空的：先放「第一次見面」，再放客人的照片。"""
    day = next(d for d in DAYS if guests.visiting(pet.state, d))
    pet.set_day(day)
    pet.state.album, pet.state.met_on, pet.state.pets[0].hatched_on = [], "2026-12-01", "2026-12-02"
    rooms.NestWindow(pet)
    keys = [p["key"] for p in pet.state.album]
    assert keys[0] == "meet" and keys[1].startswith("grow:") and keys[-1].startswith("visit:")


def test_guests_remember_the_games_you_won():
    guest = guests.BY_ID["steady"]
    lines = {guests.said(guest, {"xiangqi": 3}, random.Random(n)) for n in range(60)}
    assert "象棋你贏過 3 次，下次換我！" in lines and set(guest.lines) <= lines
    assert not any("贏過" in guests.said(guest, {}, random.Random(n)) for n in range(60))
    for one in guests.GUESTS:
        assert set(one.games) <= set(game_launcher.GAMES) and one.variety in catalog.VARIETY_BY_ID
        assert all(catalog.ITEM_BY_ID[item].slot == slot for slot, item in one.wear.items())
        assert all(getattr(guests.look(one), slot) == item for slot, item in one.wear.items())


def test_the_guest_stands_in_the_card_picture_without_a_click_area():
    look = sprites.Look(catalog.ADULT, "cream")
    plain, spans = nest.picture(nest.fresh(), [(look, False)], 2)
    more, same = nest.picture(nest.fresh(), [(look, False)], 2, guest=sprites.Look(catalog.ADULT, "cocoa", "happy"))
    assert spans == same and plain.size == more.size and plain.tobytes() != more.tobytes()


def test_the_photo_with_a_guest_counts_for_the_frame(pet):
    day = next(d for d in DAYS if guests.visiting(pet.state, d))
    pet.set_day(day)
    pet.state.album = [album._photo(f"bond:1:{n}", "2026-12-01", "照片", [[4, "cream", {}]]) for n in (2, 3)]
    rooms.NestWindow(pet)
    assert pet.state.has("furniture", "album")
