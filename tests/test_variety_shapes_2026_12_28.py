"""每個品種有自己的輪廓：耳朵、角、葉子、尾巴、身形（使用者 2026-12-28）；原味蟎維持原來的樣子。"""
from __future__ import annotations

import itertools

import pytest
from PIL import Image

from cmuh_common.desk_pet import catalog, furniture, living, nest, poses, sprites, traits, traits_art, trip_art, trip_book
from cmuh_common.desk_pet.sprites import Look

FIRST = ("night", "cow", "tiger", "cloud", "ghost", "grape")          # 使用者先看過、定案的六種
EVERY = tuple(v.id for v in catalog.VARIETIES)
SHAPED = tuple(v for v in EVERY if v != "cream")
POSES = ("", poses.LOAF, *(p for p in poses.DRAW if p != poses.PILLOW))
HAT = next(i.id for i in catalog.ALL_ITEMS if i.slot == "hat")
SHOES = next(i.id for i in catalog.ALL_ITEMS if i.slot == "feet")
TALL = max(catalog.HATS, key=lambda hat: len(hat.rows)).id


def _filled(look: Look) -> set[int]:
    return {i for i, c in enumerate(sprites.render(look).px) if c}


@pytest.mark.parametrize("stage", (3, catalog.ADULT))
@pytest.mark.parametrize("pose", [p for p in POSES if p != "roll"])                       # 滾的時候都縮成一顆球
def test_every_outline_is_its_own(stage, pose):
    shapes = {v: _filled(Look(stage, v, pose=pose)) for v in EVERY}
    for a, b in itertools.combinations(shapes, 2):
        apart = len(shapes[a] ^ shapes[b])
        if a in ("cream", *FIRST) and b in ("cream", *FIRST):
            assert apart >= (14 if pose == "turn" else 15), (a, b)
        else:
            assert apart >= {"": 40, poses.LOAF: 32, "belly": 14, "pull": 16, "sniff": 16, "limp": 16, "turn": 6}.get(pose, 20), (a, b)      # 翻肚子時背上的壓在下面；轉身是正面，尾巴多半在後面


def test_only_grown_ones_have_it(monkeypatch):
    looks = [Look(stage, v, pose=pose) for stage in (1, 2) for v in EVERY for pose in ("", "sit")] + [Look(catalog.ADULT, "cream", pose=pose) for pose in POSES]
    now = [sprites.render(look).px for look in looks]
    monkeypatch.setattr(traits, "grown", lambda stage: False)
    assert now == [sprites.render(look).px for look in looks]


@pytest.mark.parametrize("variety", EVERY)
@pytest.mark.parametrize("pose", POSES)
def test_nothing_is_cut_off_at_the_sides(variety, pose):
    for stage, frame, hat in itertools.product((3, 4), range(5 if pose in ("dangle", "limp") else 2), ("", TALL)):
        look = Look(stage, variety, frame=frame, pose=pose, walk=not pose, hat=hat)
        sp, line = sprites.render(look), (None, sprites.palette_for(look)["o"])
        assert all(sp.at(x, y) in line for x in (0, sp.w - 1) for y in range(sp.h))
        assert all(sp.at(x, 0) in line for x in range(sp.w))


@pytest.mark.parametrize("sy", (.72, .8, .88, 1.12))
@pytest.mark.parametrize("variety", SHAPED)
def test_hungry_and_dancing_ones_stay_on_the_ground(variety, sy):
    sp = sprites.render(Look(catalog.ADULT, variety, sy=sy))
    assert not any(sp.at(x, y) for x in range(sp.w) for y in range(sprites.BASELINE_ROW, sp.h))
    assert not any(sp.at(x, 0) for x in range(sp.w))


@pytest.mark.parametrize("pose", ["", "sit"])
@pytest.mark.parametrize("variety", ["night", "sunny", "snow", "cocoa"])
def test_a_hat_takes_the_place_of_the_ears(variety, pose, monkeypatch):
    look = Look(catalog.ADULT, variety, hat=HAT, pose=pose)
    worn = sprites.render(look).px
    monkeypatch.setattr(traits, "HEAD", {})
    monkeypatch.setattr(traits_art, "HEADS", {})
    assert worn == sprites.render(look).px


@pytest.mark.parametrize("variety", EVERY)
def test_the_tail_stays_out_of_the_clothes(variety):
    """站起來穿衣服時，尾巴不會跟著變成衣服的顏色。"""
    bare, worn = (sprites.render(Look(catalog.ADULT, variety, pose=poses.STAND, cloth=cloth)) for cloth in ("", "raincoat"))
    assert all(bare.at(x, y) == worn.at(x, y) for x in range(13) for y in range(bare.h))
    assert bare.px != worn.px


def test_the_ghost_has_no_feet_until_it_wears_shoes():
    feet = catalog.VARIETY_BY_ID["ghost"].pal["f"]
    assert feet not in sprites.render(Look(catalog.ADULT, "ghost")).px
    for pose, frame in itertools.product(("belly", "dangle", "limp"), range(5)):
        assert feet not in sprites.render(Look(catalog.ADULT, "ghost", pose=pose, frame=frame)).px, pose
    shoe = catalog.ITEM_BY_ID[SHOES].colors
    for pose in ("belly", "stretch", "dangle", "limp"):
        assert set(shoe.values()) & set(sprites.render(Look(catalog.ADULT, "ghost", feet=SHOES, pose=pose)).px), pose
    assert set(shoe.values()) & set(sprites.render(Look(catalog.ADULT, "ghost", feet=SHOES)).px)


@pytest.mark.parametrize("variety", SHAPED)
def test_it_fits_in_the_bed_with_its_face_out(variety):
    image = living.inside("bed", Look(catalog.ADULT, variety, "sleep"), furniture.DAY)
    left, _top, right, _bottom = image.getchannel("A").getbbox()
    assert left > 0 and right < image.width

    def eyes(name: str) -> int:
        thing = living.inside("bed", Look(catalog.ADULT, name, "sleep"), furniture.DAY).convert("RGB")
        return sum(n for n, colour in thing.getcolors(9999) if colour == (43, 29, 23))
    assert eyes(variety) >= eyes("cream")                        # 蝸牛的觸角上還有眼睛


@pytest.mark.parametrize("variety", ["sunny", "cocoa"])
def test_a_long_tail_is_not_cut_off_on_a_postcard(variety, monkeypatch):
    """明信片上最多只切到原味蟎本來就會切到的那幾格。"""
    pages: dict[str, list[tuple[int, int]]] = {}
    paste, cells = Image.Image.paste, nest.cells

    def drawn(look: Look, mirrored: bool = False):
        body = cells(look, mirrored)
        if look.variety == kind:
            mine.append(body)
        return body

    def spy(page, thing, box=None, mask=None):
        if any(thing is body for body in mine):
            pages[kind].append((min(0, box[0]), min(0, page.width - box[0] - thing.width)))
        return paste(page, thing, box, mask)
    monkeypatch.setattr(nest, "cells", drawn)
    monkeypatch.setattr(Image.Image, "paste", spy)
    trip_art._picture.cache_clear()                             # 別的測試畫過的不會再畫一次
    for kind in ("cream", variety):
        mine: list = []
        pages[kind] = []
        for card in trip_book.CARD:
            trip_art.picture(card, (catalog.ADULT, kind, {}))
    trip_art._picture.cache_clear()
    assert len(pages["cream"]) == len(pages[variety]) > 50
    assert all(a[0] <= b[0] and a[1] <= b[1] for a, b in zip(pages["cream"], pages[variety], strict=True))


def test_eggs_give_a_hint_but_share_one_outline():
    eggs = {v: sprites.render(Look(0, v)) for v in EVERY}
    plain = [bool(c) for c in eggs["cream"].px]
    assert all([bool(c) for c in egg.px] == plain for egg in eggs.values())
    marks = {}
    for v in SHAPED:
        shell = sprites._Grid(sprites.GW, sprites.GH)
        shell.part = [1] * len(shell.part)
        assert traits_art.shell(shell, v)
        marks[v] = {i for i, c in enumerate(shell.a) if c}
    for a, b in itertools.combinations(marks, 2):
        assert len(marks[a] ^ marks[b]) >= 8, (a, b)


@pytest.mark.parametrize("variety", [v.id for v in catalog.VARIETIES])
def test_the_shape_stays_inside_the_room(variety):
    alone = furniture.lit_picture("bed", furniture.DAY).width / 2
    for stage, x in itertools.product((1, 2, 3, 4), range(120, furniture.ROOM_W - 14)):
        look = Look(stage, variety, "sleep")
        plain, image = living.inside("bed", look, furniture.DAY, 0, ""), living.in_bed(look, furniture.DAY, 0, x)[0]
        right, fits = (one.getchannel("A").getbbox()[2] - one.width / 2 for one in (image, plain))
        if x + fits <= furniture.ROOM_W or variety not in SHAPED:
            assert image is plain, (stage, x)                   # 放得下，或身形沒有改過：一個點都不變
        else:
            assert right <= alone, (stage, x)


def test_a_bed_against_the_wall_stays_where_it_was_put():
    assert nest._inside(furniture.BY_ID["bed"], 999, 53)[0] == furniture.ROOM_W - (furniture.BY_ID["bed"].size[0] + 1) // 2
