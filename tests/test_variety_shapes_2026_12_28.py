"""六個品種有自己的輪廓：耳朵、角、尾巴、身形（使用者 2026-12-28）。"""
from __future__ import annotations

import itertools

import pytest

from cmuh_common.desk_pet import catalog, furniture, living, nest, poses, sprites, traits
from cmuh_common.desk_pet.sprites import Look

SHAPED = ("night", "cow", "tiger", "cloud", "ghost", "grape")
OTHERS = [v.id for v in catalog.VARIETIES if v.id not in SHAPED]
HAT = next(i.id for i in catalog.ALL_ITEMS if i.slot == "hat")
SHOES = next(i.id for i in catalog.ALL_ITEMS if i.slot == "feet")


def _filled(look: Look) -> set[int]:
    return {i for i, c in enumerate(sprites.render(look).px) if c}


def test_every_variety_with_its_own_shape_is_listed():
    assert traits.SHAPED == set(SHAPED)


def test_grown_up_shapes_are_all_different():
    shapes = {v: _filled(Look(catalog.ADULT, v)) for v in ("cream", *SHAPED)}
    for a, b in itertools.combinations(shapes, 2):
        assert len(shapes[a] ^ shapes[b]) >= 20, (a, b)


@pytest.mark.parametrize("variety", SHAPED)
def test_the_young_ones_still_look_alike(variety):
    for stage in (1, 2):
        assert _filled(Look(stage, variety)) == _filled(Look(stage, "cream"))


@pytest.mark.parametrize("variety", OTHERS)
def test_the_other_varieties_did_not_change(variety, monkeypatch):
    looks = [Look(catalog.ADULT, variety, pose=pose) for pose in ("", poses.LOAF, *poses.DRAW)]
    now = [sprites.render(look).px for look in looks]
    monkeypatch.setattr(traits, "grown", lambda stage: False)
    assert now == [sprites.render(look).px for look in looks]


@pytest.mark.parametrize("variety", SHAPED)
@pytest.mark.parametrize("pose", ["", poses.LOAF, *poses.DRAW])
def test_nothing_is_cut_off_at_the_sides(variety, pose):
    for stage, frame in itertools.product((3, 4), range(5)):
        sp = sprites.render(Look(stage, variety, frame=frame, pose=pose, walk=not pose))
        assert not any(sp.at(0, y) not in (None, sprites.palette_for(Look(stage, variety))["o"]) for y in range(sp.h))
        assert not any(sp.at(sp.w - 1, y) not in (None, sprites.palette_for(Look(stage, variety))["o"]) for y in range(sp.h))
        assert not any(sp.at(x, 0) not in (None, sprites.palette_for(Look(stage, variety))["o"]) for x in range(sp.w))


@pytest.mark.parametrize("pose", ["", poses.SIT if hasattr(poses, "SIT") else "sit"])
def test_a_hat_takes_the_place_of_the_ears(pose, monkeypatch):
    look = Look(catalog.ADULT, "night", hat=HAT, pose=pose)
    worn = sprites.render(look).px
    monkeypatch.setattr(traits, "HEAD", {})
    assert worn == sprites.render(look).px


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
def test_the_tail_fits_beside_the_bed(variety):
    image = living.inside("bed", Look(catalog.ADULT, variety, "sleep"), furniture.DAY)
    left, _top, right, _bottom = image.getchannel("A").getbbox()
    assert left > 0 and right < image.width


@pytest.mark.parametrize("variety", [v.id for v in catalog.VARIETIES])
def test_the_shape_stays_inside_the_room(variety):
    alone = furniture.lit_picture("bed", furniture.DAY).width / 2
    for stage, x in itertools.product((1, 2, 3, 4), range(120, furniture.ROOM_W - 14)):
        look = Look(stage, variety, "sleep")
        plain, image = living.inside("bed", look, furniture.DAY, 0), living.in_bed(look, furniture.DAY, 0, x)[0]
        right, fits = (one.getchannel("A").getbbox()[2] - one.width / 2 for one in (image, plain))
        if x + fits <= furniture.ROOM_W or variety not in SHAPED:
            assert image is plain, (stage, x)                   # 放得下，或身形沒有改過：一個點都不變
        else:
            assert right <= alone, (stage, x)


def test_a_bed_against_the_wall_stays_where_it_was_put():
    assert nest._inside(furniture.BY_ID["bed"], 999, 53)[0] == furniture.ROOM_W - (furniture.BY_ID["bed"].size[0] + 1) // 2
