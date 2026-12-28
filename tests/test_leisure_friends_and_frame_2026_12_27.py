# -*- coding: utf-8 -*-
"""牌七、骰子撲克、跳棋的畫面，和小窩牆上的相框。"""
import random
from datetime import date, datetime

import pytest
from PIL import ImageChops

from cmuh_common import game_launcher, paths
from cmuh_common.cards.deck import Card
from cmuh_common.desk_pet import album, furniture, model, nest, rooms, sprites
from cmuh_common.desk_pet import window as pet_window
from cmuh_common.tablegames import dicepoker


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
    return [w.cv.itemcget(i, "text") for i in w.cv.find_all() if w.cv.type(i) == "text"]


# ── 牌七 ──────────────────────────────────────────────────────────────

def test_a_full_sevens_table_fits_between_the_players(play):
    """十三張全部排出來時，不會碰到兩邊的人、自己的手牌，上下兩排也不會疊住。"""
    w = play("sevens")
    w._cancel()
    w.game.rows = {s: [1, 13] for s in range(4)}
    boxes, seats, draw = {}, [], w._card

    def card(x, y, c, *, small=1.0, tag="", **more):
        if tag.startswith("table"):
            boxes[c] = x, y, x + 74 * small, y + 105 * small
        elif not tag.startswith("hand"):
            seats.append((x, y, x + 74 * small, y + 105 * small))
        draw(x, y, c, small=small, tag=tag, **more)

    w._card = card
    w.render()
    assert len(boxes) == 52 and seats
    hand_top = 640 - 105 - 30
    for x1, y1, x2, y2 in boxes.values():
        assert y2 < hand_top - 9 and all(x2 < a or c < x1 or y2 < b or d < y1 for a, b, c, d in seats)
    for s in range(3):
        assert boxes[Card(7, s)][3] <= boxes[Card(7, s + 1)][1] + 1
    for r in range(1, 13):
        assert boxes[Card(r, 0)][2] < boxes[Card(r + 1, 0)][0]
    assert boxes[Card(7, 0)][2] - boxes[Card(7, 0)][0] > 48


# ── 骰子撲克、跳棋：對手有名字 ───────────────────────────────────────

def test_dice_poker_starts_with_empty_places_and_tells_what_the_friend_did(play):
    w = play("dicepoker")
    before = len(w.hits)
    assert "小算" in _words(w) and not any("電腦" in t for t in _words(w))
    w.click_at(90, 146)                                                 # 還沒擲：點放骰子的地方沒有作用
    assert not any(w.game.me.held) and len(w.hits) == before
    for cat in dicepoker.CATS[:3]:
        w.game.me.roll()
        w.fill(cat)
        w.skip()
    text = " ".join(_words(w))
    assert "剛才填了" in text and "再之前" in text


def test_checkers_says_what_just_happened(play):
    w = play("checkers")
    assert not any("剛才" in t for t in _words(w))
    w._move(*w.game.suggest())
    w.finish_animations()
    w.render()
    words = _words(w)
    assert "老穩" in words and any(t.startswith("老穩剛才") for t in words)
    w.set_option(players=3)
    assert "阿急" in _words(w)


# ── 相框 ──────────────────────────────────────────────────────────────

@pytest.fixture
def pet(tk_root, tmp_path):
    ctl = pet_window.DeskPetController(tk_root, state_path=str(tmp_path / "pet.json"), status_provider=lambda: [], now=lambda: datetime(2026, 12, 27, 10),
                                       rng=random.Random(1))
    look = [[4, "cream", {}]]
    ctl.state.album = [album._photo(f"bond:1:{n}", f"2026-12-0{n}", f"第 {n} 張", look) for n in (2, 3, 4)]
    ctl.state.met_on = "2026-12-01"
    yield ctl
    for dialog in list(ctl._dialogs):
        dialog.destroy()


def test_three_photos_give_a_frame(pet):
    state = pet.state
    state.album, photos = state.album[:2], state.album
    assert not any(thing.id == "album" for _kind, thing in nest.earned(state, date(2026, 12, 27))) and not album.hang(state, "bond:1:2")
    state.album = photos
    assert any(thing.id == "album" for _kind, thing in nest.earned(state, date(2026, 12, 27)))
    state.unlocked["furniture"].append("album")
    assert album.nest_frame(state, 3, furniture.DAY) is None                        # 還沒擺出來
    assert nest.put(state, "album") and album.hanging(state)["key"] == "bond:1:4"   # 沒選過：最新的
    assert album.hang(state, "bond:1:2") and album.hanging(state)["key"] == "bond:1:2"
    assert not album.hang(state, "沒有這張")
    kept = nest.clean({**state.nest}, state)
    assert kept["photo"] == "bond:1:2" and nest.placed(kept, "album")
    state.album.pop(0)                                                              # 太舊被擠掉的照片：換成最新的
    assert album.hanging(state)["key"] == "bond:1:4"


def test_the_photo_is_really_in_the_frame(pet):
    state = pet.state
    state.unlocked["furniture"].append("album")
    nest.put(state, "album")
    empty = album.framed(None, 4, furniture.DAY)
    for light in (furniture.DAY, furniture.DUSK, furniture.NIGHT):
        full = album.framed(state.album[0], 4, light)
        assert full.size == empty.size and full.tobytes() != empty.tobytes()
        assert full.getpixel((6, 6)) == furniture.lit_picture("album", light).getpixel((1, 1))      # 框還在
    pets = [(sprites.Look(4, "cream"), False)]
    plain, spans = nest.picture(state.nest, pets, 3)
    hung, same = nest.picture(state.nest, pets, 3, frame=album.nest_frame(state, 3, furniture.DAY))
    assert plain.size == hung.size and spans == same
    x, y = next(row[1:] for row in state.nest["items"] if row[0] == "album")
    changed = ImageChops.difference(plain.convert("RGB"), hung.convert("RGB")).getbbox()
    assert changed[0] >= 3 * (x - 15) and changed[2] <= 3 * (x + 16) and changed[1] >= 3 * (y - 24) and changed[3] <= 3 * (y + 2)     # 只有相框裡面不一樣


def test_choosing_a_photo_changes_the_open_nest(pet, tk_root):
    pet.state.unlocked["furniture"].append("album")
    room, book = rooms.NestWindow(pet), rooms.DexDialog(pet, "album")
    assert not room.room.find_withtag("thing:album")
    book.pick("bond:1:3")
    assert str(book.hang.cget("state")) == "normal"
    book._hang()
    assert str(book.hang.cget("state")) == "disabled" and pet.state.nest["photo"] == "bond:1:3"
    room._tick()
    assert room.room.find_withtag("thing:album") and "相簿" in room.note.cget("text")
    book.tabs.value.set("foods")
    book.show()
    assert not book.hang.winfo_manager()


def test_without_the_frame_there_is_no_button(pet):
    del pet.state.album[1:]
    book = rooms.DexDialog(pet, "album")
    assert not book.hang.winfo_manager()


def test_the_third_photo_gives_the_frame_at_once(pet):
    """照片是動作之後才留的：滿三張時要馬上拿到相框，不必等下一次餵食。"""
    del pet.state.album[2:]
    pet.state.pets[0].stage = 4
    pet._show_events([model.Event("bond", pet.state.pets[0].id, "", "5")])
    assert len(pet.state.album) == 3 and pet.state.has("furniture", "album")


def test_old_files_with_photos_have_the_frame(pet):
    saved = pet.state.to_dict()
    assert len(saved["album"]) == 3 and "album" not in saved["unlocked"]["furniture"]
    assert model.state_from_dict(saved, date(2026, 12, 27), random.Random(1)).has("furniture", "album")


@pytest.mark.parametrize("spot", [(0, 0), (0, 99), (999, 0), (999, 99)])
def test_the_frame_can_hang_at_every_edge(pet, spot):
    state = pet.state
    state.unlocked["furniture"].append("album")
    nest.put(state, "album")
    nest.move(state, "album", *spot)
    for scale in (2, 3):
        image, _spans = nest.picture(state.nest, [], scale, frame=album.nest_frame(state, scale, furniture.DAY))
        assert image.size == (furniture.ROOM_W * scale, furniture.ROOM_H * scale)


def test_another_thing_on_the_same_spot_is_still_drawn(pet):
    state = pet.state
    state.nest["items"] = [["clock", 60, 30], ["album", 60, 30]]
    frame = album.nest_frame(state, 3, furniture.DAY)
    both, _ = nest.picture(state.nest, [], 3, frame=frame)
    state.nest["items"] = [["album", 60, 30]]
    alone, _ = nest.picture(state.nest, [], 3, frame=frame)
    assert ImageChops.difference(both, alone).getbbox() is None         # 時鐘完全被相框蓋住，相框的位置和大小不變
    state.nest["items"] = [["album", 60, 30], ["clock", 60, 30]]
    above, _ = nest.picture(state.nest, [], 3, frame=frame)
    assert ImageChops.difference(above, alone).getbbox() is not None
