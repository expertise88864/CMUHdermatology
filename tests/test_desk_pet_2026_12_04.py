# -*- coding: utf-8 -*-
"""桌面寵物「小蟎」(2026-12-04 使用者定案)回歸測試。

純邏輯:節日、門診證據、三餐/錯過、長大與品種、生蛋與毛囊家族、解鎖、衣櫃、存讀檔、像素圖。
GUI:控制器開關、tick、餵食動畫、收回毛囊、衣櫃/圖鑑對話框(有 Tk 才跑)。
"""
import os
import random
import sys
import time
from datetime import date, datetime

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.desk_pet import catalog, festivals, meals, model, sprites, trips  # noqa: E402
from cmuh_common.floating_clinic import RoomStatus  # noqa: E402
from _his_sources import his_text  # noqa: E402

D = date(2027, 3, 10)                     # 平日(不是節日、不是冬天)
AM, PM, EV = datetime(2027, 3, 10, 9), datetime(2027, 3, 10, 14), datetime(2027, 3, 10, 19)


def _rs(slot="早上", **kw):
    base = dict(room="101", slot=slot, doctor="王醫師", fetched=True)
    base.update(kw)
    return RoomStatus(**base)


def _state(stage=1, variety="cream", n=1):
    st = model.PetState(enabled=True)
    for i in range(n):
        st.pets.append(model.Pet(id=i + 1, name=f"p{i}", stage=stage, variety=variety))
    st.next_id = n + 1
    return st


def _meal(st, when, rng=None):
    model.tick_meals(st, when, {meals.clock_slot(when)})
    return model.feed(st, when, rng or random.Random(0))


# ── 節日 ──────────────────────────────────────────────────────────────

class _FixedRng:
    """random() 固定回同一個值(控制「一半機率」)。"""

    def __init__(self, v):
        self.v = v

    def random(self):
        return self.v

    def choice(self, seq):
        return seq[0]


def test_festival_dates_start_one_week_before():
    hi = festivals.holiday_info
    assert hi(date(2027, 2, 6)) == ("cny", True)
    assert hi(date(2027, 2, 5)) == ("cny", True)               # 除夕
    assert hi(date(2027, 1, 29)) == ("cny", False)             # 除夕前一週
    assert hi(date(2027, 1, 28)) == (None, False)
    assert hi(date(2027, 2, 11)) == ("cny", True)              # 初五
    assert hi(date(2027, 2, 12)) == ("val", False)             # 重疊時取比較快到的
    assert hi(date(2027, 2, 15)) == ("lantern", False)
    assert hi(date(2027, 2, 20)) == ("lantern", True)
    assert hi(date(2026, 6, 12)) == ("dragon", False)
    assert hi(date(2026, 6, 19)) == ("dragon", True)
    assert hi(date(2026, 6, 20)) == (None, False)
    assert hi(date(2028, 10, 3)) == ("moon", True)
    assert hi(date(2027, 10, 24)) == ("hallo", False)
    assert hi(date(2027, 10, 23)) == (None, False)
    assert hi(date(2027, 12, 17)) == ("xmas", False)
    assert hi(date(2027, 12, 25)) == ("xmas", True)
    assert hi(date(2027, 12, 26)) == (None, False)
    assert festivals.active_holiday(D) is None
    # 對照表以外的年份:農曆節日不猜,國曆節日照常
    assert festivals.active_holiday(date(2040, 12, 25)) == "xmas"
    assert festivals.active_holiday(date(2040, 6, 15)) is None


def test_egg_festival_chance_and_anniversary():
    yes, no = _FixedRng(0.0), _FixedRng(0.9)
    assert festivals.egg_festival(date(2027, 1, 30), yes) == "redpacket"
    assert festivals.egg_festival(date(2027, 2, 15), yes) == "lanternmite"
    assert festivals.egg_festival(date(2027, 2, 12), yes) == "heartmite"
    assert festivals.egg_festival(date(2026, 6, 15), yes) == "zongmite"
    assert festivals.egg_festival(date(2026, 9, 20), yes) == "moonmite"
    assert festivals.egg_festival(date(2027, 10, 28), yes) == "ghost"
    assert festivals.egg_festival(date(2027, 12, 20), yes) == "snow"
    assert festivals.egg_festival(date(2027, 12, 20), no) is None   # 只是「有機會」
    assert festivals.egg_festival(D, yes) is None
    for v in festivals.FESTIVAL_EGG.values():
        assert v in catalog.FIXED_LINEAGES and catalog.VARIETY_BY_ID[v].kind == "節日蛋"
    assert festivals.is_anniversary("2027-03-10", date(2028, 3, 10))
    assert not festivals.is_anniversary("2027-03-10", date(2027, 3, 10))   # 當天不算週年
    assert festivals.is_anniversary("2028-02-29", date(2029, 2, 28))       # 閏日孵化
    assert not festivals.is_anniversary("bad", D)


# ── 門診證據 ──────────────────────────────────────────────────────────

def test_real_clinic_slots_only_counts_opened_sessions():
    assert meals.real_clinic_slots([_rs("早上", light="12")]) == {1}
    assert meals.real_clinic_slots([_rs("下午", closed=True)]) == {2}         # 看完關診也算
    assert meals.real_clinic_slots([_rs("晚上", stopped=True)]) == set()      # 未開診/休診
    assert meals.real_clinic_slots([_rs(error=True)]) == set()
    assert meals.real_clinic_slots([_rs(stale=True)]) == set()               # 上次的快取
    assert meals.real_clinic_slots([_rs(doctor="")]) == set()
    assert meals.real_clinic_slots([_rs(fetched=False)]) == set()
    assert meals.real_clinic_slots([object(), None, _rs("下午")]) == {2}
    assert meals.clock_slot(datetime(2027, 1, 1, 12, 59)) == 1
    assert meals.clock_slot(datetime(2027, 1, 1, 13, 0)) == 2
    assert meals.clock_slot(datetime(2027, 1, 1, 17, 30)) == 3


# ── 三餐 ──────────────────────────────────────────────────────────────

def test_cannot_feed_without_a_real_clinic():
    st = _state()
    model.tick_meals(st, AM, set())
    ok, text = model.feed_status(st, AM)
    assert not ok and "早診" in text and text.startswith("餵食")    # 灰掉也看得出是餵食
    food, ev = model.feed(st, AM, random.Random(0))
    assert food is None and st.pets[0].growth == 0


def test_one_meal_per_session_and_counts_by_session():
    st = _state()
    food, _ = _meal(st, AM)
    assert food in ("sebum", "shiny")
    assert model.feed(st, AM, random.Random(0))[0] is None                 # 同一節第二次
    _meal(st, PM)
    _meal(st, EV)
    assert st.pets[0].care["am"] == st.pets[0].care["pm"] == st.pets[0].care["ev"] == 1
    assert st.stats["meals_total"] == 3


def test_missed_meal_makes_hungry_then_next_meal_recovers():
    st = _state(stage=2)
    model.tick_meals(st, AM, {1})                    # 早診有開
    model.tick_meals(st, PM, {2})                    # 到了午診,早餐沒餵 → 錯過
    p = st.pets[0]
    assert p.hungry and p.care["missed"] == 1
    model.feed(st, PM, random.Random(0))
    assert not p.hungry


def test_no_miss_when_clinic_never_seen_or_program_off():
    st = _state(stage=2)
    model.tick_meals(st, AM, set())                  # 早上沒看到門診(休診/程式沒開)
    model.tick_meals(st, EV, set())
    assert not st.pets[0].hungry and st.pets[0].care["missed"] == 0


def test_day_rollover_counts_unfed_seen_slot():
    st = _state(stage=2)
    model.tick_meals(st, EV, {3})
    model.tick_meals(st, datetime(2027, 3, 11, 9), set())
    assert st.pets[0].hungry
    assert st.meals["date"] == "2027-03-11" and st.meals["seen"] == []


def test_eggs_do_not_get_hungry():
    st = _state(stage=0)
    model.tick_meals(st, AM, {1})
    model.tick_meals(st, PM, set())
    assert not st.pets[0].hungry


# ── 長大與品種 ────────────────────────────────────────────────────────

def _feed_days(st, n, slots=(AM, PM, EV)):
    """跨好幾天、每節都餵。"""
    i = 0
    day = 0
    while i < n:
        for t in slots:
            if i >= n:
                break
            _meal(st, datetime(2027, 3, 1 + day, t.hour))
            i += 1
        day += 1


def test_growth_takes_17_meals_from_egg_to_adult():
    st = _state(stage=0, variety="matcha")
    _feed_days(st, 16)
    assert st.pets[0].stage == 3                       # 16 餐:還差一餐
    _meal(st, datetime(2027, 3, 20, 9))                # 第 17 餐
    p = st.pets[0]
    assert p.stage == catalog.ADULT
    assert p.hatched_on == "2027-03-01"
    assert st.has("varieties", p.variety) and st.stats["adults_raised"] == 1


@pytest.mark.parametrize("care,variety,expect", [
    ({"pats": 30}, "cream", "strawberry"),
    ({"dances": 15}, "cream", "tiger"),
    ({"ev": 4, "am": 5}, "cream", "night"),
    ({"am": 12, "pm": 2}, "cream", "sunny"),
    ({"am": 6, "pm": 6, "ev": 2, "missed": 0}, "mint", "gold"),
    ({"am": 6, "pm": 6, "ev": 2, "missed": 1}, "mint", "mint"),
    ({"am": 9, "pm": 8}, "grape", "grape"),
    ({"pats": 99}, "cow", "cow"),                     # 固定血統不會被改
])
def test_decide_adult(care, variety, expect):
    p = model.Pet(id=1, name="x", stage=3, variety=variety)
    p.care.update(care)
    assert model.decide_adult(p) == expect


@pytest.mark.parametrize("care,expect", [
    ({"pats": 30, "dances": 15}, "tiger"), ({"pats": 30, "ev": 4, "am": 5}, "night"),
    ({"pats": 45, "am": 6, "pm": 6, "ev": 2}, "gold"), ({"pats": 30, "am": 12}, "sunny"),
])
def test_petting_does_not_hide_the_other_ways_to_care(care, expect):
    p = model.Pet(id=1, name="x", stage=3, variety="mint")
    p.care.update(care)
    assert model.decide_adult(p) == expect


def test_the_second_one_of_a_kind_takes_twice_the_care():
    """每天摸摸的人以前養幾隻都是草莓蟎；現在第二隻起長成蛋本來的顏色，想要再一隻就多摸一倍。"""
    p = model.Pet(id=1, name="x", stage=3, variety="mint")
    p.care.update(pats=45)
    assert model.decide_adult(p) == "strawberry"
    assert model.decide_adult(p, {"strawberry"}.__contains__) == "mint"
    p.care.update(pats=60)
    assert model.decide_adult(p, {"strawberry"}.__contains__) == "strawberry"


def test_adult_lays_egg_every_8_meals_and_family_when_full():
    st = _state(stage=catalog.ADULT, n=3)
    _feed_days(st, 8)
    assert len(st.pets) == 3 and len(st.family) == 3          # 三隻成蟲各生一顆,畫面滿了
    assert st.stats["eggs_laid"] == 3 and st.has("items", "redshoe")
    st2 = _state(stage=catalog.ADULT, n=1)
    _feed_days(st2, 8)
    assert len(st2.pets) == 2 and st2.pets[1].stage == 0
    assert st2.pets[1].growth == 0                             # 同一餐生的蛋不會被餵


def test_rainbow_egg_once_after_12_varieties():
    st = _state()
    st.unlocked["varieties"] = [v.id for v in catalog.VARIETIES[:12]]
    rng = random.Random(0)
    assert model.egg_lineage(st, D, rng) == "rainbow"
    assert model.egg_lineage(st, D, rng) != "rainbow"
    assert model.egg_lineage(st, date(2027, 2, 7), _FixedRng(0.0)) == "redpacket"


# ── 解鎖、衣櫃、家族 ──────────────────────────────────────────────────

def test_unlocks_and_outfit_rules():
    st = _state(stage=2)
    assert model.set_outfit(st, st.pets[0], "acc", "mask")        # 一開始就有口罩
    assert not model.set_outfit(st, st.pets[0], "hat", "crown")   # 還沒解鎖
    assert not model.set_outfit(st, st.pets[0], "hat", "mask")    # 欄位不對
    st.stats["meals_total"] = 30
    st.stats["dances_total"] = 30
    names = {e.value for e in model.check_unlocks(st, D)}
    assert {"coat", "shades"} <= names
    assert model.set_outfit(st, st.pets[0], "cloth", "coat")
    egg = model.Pet(id=9, name="e", stage=0)
    assert not model.set_outfit(st, egg, "cloth", "coat")         # 蛋只能戴帽子
    winter = {e.value for e in model.check_unlocks(st, date(2027, 12, 1))}
    assert {"beanie", "scarf"} <= winter


def test_effective_outfit_adds_holiday_items_only_on_empty_slots():
    st = _state(stage=2)
    xmas = date(2027, 12, 24)
    model.check_unlocks(st, xmas)
    o = model.effective_outfit(st, st.pets[0], xmas)
    assert (o["hat"], o["cloth"], o["feet"]) == ("santa", "sweater", "xsock")
    st.unlock("items", "crown")
    model.set_outfit(st, st.pets[0], "hat", "crown")
    assert model.effective_outfit(st, st.pets[0], xmas)["hat"] == "crown"
    assert model.effective_outfit(st, st.pets[0], D)["cloth"] == ""
    assert model.meal_food(st, xmas, random.Random(0)) == "ginger"
    week_before = date(2027, 12, 18)                       # 節日前一週就開始穿、開始吃
    assert model.effective_outfit(st, st.pets[0], week_before)["cloth"] == "sweater"
    assert model.meal_food(st, week_before, random.Random(0)) == "ginger"


def test_family_swap_keeps_at_least_one_on_screen():
    st = _state(n=3)
    st.family.append(model.Pet(id=10, name="f", stage=0))
    assert not model.bring_out(st, 0)                     # 滿了要指定交換對象
    assert model.bring_out(st, 0, swap_pet_id=1)
    assert [p.id for p in st.pets] == [2, 3, 10] and st.family[-1].id == 1
    assert model.send_to_family(st, 2) and model.send_to_family(st, 3)
    assert not model.send_to_family(st, 10)               # 最後一隻不能送走


def test_rename_trims_and_limits():
    p = model.Pet(id=1, name="a")
    assert model.rename(p, "  小  蟎寶寶寶寶寶寶寶  ")
    assert p.name == "小 蟎寶寶寶寶寶寶"[:model.NAME_MAX]
    assert not model.rename(p, "   ")


# ── 存讀檔 ────────────────────────────────────────────────────────────

def test_state_roundtrip_and_corrupt_fields():
    rng = random.Random(0)
    st = model.new_state(D, rng)
    assert len(st.pets) == 1 and st.pets[0].stage == 0 and st.pets[0].name == "小蟎"
    st.enabled = True
    again = model.state_from_dict(st.to_dict(), D, rng)
    assert again.to_dict() == st.to_dict()
    bad = {"pets": [{"id": 1, "stage": 99, "variety": "???", "outfit": {"hat": "nope"}, "care": "x"},
                    "junk", {"id": 1, "name": "dup"}, {"id": 2}, {"id": 3}],
           "scale": "big", "meals": {"seen": [1, 7, "x"]}, "unlocked": {"items": ["zzz"]}}
    s2 = model.state_from_dict(bad, D, rng)
    assert len(s2.pets) == 3 and len(s2.family) == 1
    assert s2.pets[0].stage == catalog.ADULT and s2.pets[0].variety == "cream"
    assert s2.pets[0].outfit["hat"] == "" and s2.scale == 3
    assert s2.meals["seen"] == [1] and s2.has("items", "mask")
    assert len({p.id for p in s2.pets + s2.family}) == 4          # id 重複會重新編號
    assert model.state_from_dict("garbage", D, rng).pets


# ── 像素圖 ────────────────────────────────────────────────────────────

def test_every_look_renders_without_key_color():
    from cmuh_common.desk_pet.window import KEY
    for si in range(len(catalog.STAGES)):
        for v in catalog.VARIETIES:
            for mood in ("normal", "happy", "sleep", "sad", "wow", "chomp"):
                sp = sprites.render(sprites.Look(stage=si, variety=v.id, mood=mood, walk=True, frame=1))
                assert sp.w == sprites.GW and sp.h == sprites.GH
                assert KEY not in sp.px and any(sp.px)
    for it in catalog.ALL_ITEMS:
        sp = sprites.render(sprites.Look(stage=catalog.ADULT, **{it.slot: it.id}))
        assert KEY not in sp.px
    for f in catalog.FOODS:
        assert None not in {sprites.render_rows(f.rows).w}
    # 地面以下沒有東西(視窗剛好切在地面,收回毛囊才會像鑽進地面)
    sp = sprites.render(sprites.Look(stage=catalog.ADULT, feet="boots"))
    assert all(sp.at(x, y) is None for y in range(sprites.BASELINE_ROW, sp.h) for x in range(sp.w))
    m = sp.mirrored()
    assert m.at(0, 20) == sp.at(sp.w - 1, 20)


def test_catalog_counts_match_user_decision():
    assert len(catalog.VARIETIES) >= 12                     # 使用者要求至少 12 種
    assert len(catalog.VARIETIES) == 32                     # 2026-12-28 圖鑑加大：22 → 32
    assert sum(s.need for s in catalog.STAGES[:-1]) == 17
    assert catalog.MAX_ON_SCREEN == 3
    assert model.dex_progress(model.PetState())[1] == 32 + 44 + 10       # 2026-12-04 小遊戲連動 +2 件；2026-12-24 遊戲成就 +2 件；2026-12-28 +14 件


# ── GUI ──────────────────────────────────────────────────────────────

class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def _controller(tk_root, tmp_path, statuses=None, now=AM):
    from cmuh_common.desk_pet.window import DeskPetController
    clock = _Clock(now)
    ctl = DeskPetController(tk_root, state_path=str(tmp_path / "desk_pet_state.json"),
                            status_provider=lambda: list(statuses or []), now=clock,
                            rng=random.Random(3))
    ctl.idle_seconds = lambda: 0.0          # 預設「有人在用電腦」:不爬,測試結果固定
    return ctl, clock


def test_controller_enable_feed_hide_and_disable(tk_root, tmp_path):
    import json
    ctl, clock = _controller(tk_root, tmp_path, [_rs("早上", light="5")])
    assert not ctl.enabled                                  # 預設關閉
    ctl.set_enabled(True)
    try:
        assert len(ctl.views) == 1
        for _ in range(5):
            ctl._tick()
        ok, _ = model.feed_status(ctl.state, clock())
        assert ok
        ctl.feed()
        assert ctl.state.pets[0].growth == 1
        ctl.state.pets[0].stage = 2
        ctl.rebuild()
        clock.t = PM
        ctl._poll_status()
        v = next(iter(ctl.views.values()))
        ctl.pat(v)
        ctl.dance(v)
        for _ in range(40):
            ctl._tick()
        ctl.set_hidden(True)
        for _ in range(10):
            v.step(0.1, 0.0)                        # 真實時間太短,直接給每格 0.1 秒
        assert v.sink == 1.0 and ctl._pore is not None
        ctl.set_hidden(False)
        assert ctl._pore is None
        ctl.set_scale(4)
        assert ctl.scale == 4 and len(ctl.views) == 1
    finally:
        ctl.set_enabled(False)
    assert not ctl.views
    saved = json.loads((tmp_path / "desk_pet_state.json").read_text(encoding="utf-8"))
    assert saved["enabled"] is False and saved["stats"]["meals_total"] == 1
    assert saved["stats"]["pats_total"] == 1 and saved["stats"]["dances_total"] == 1


def test_feeding_animation_finishes_and_evolves(tk_root, tmp_path):
    ctl, clock = _controller(tk_root, tmp_path, [_rs("早上", light="5")])
    ctl.set_enabled(True)
    try:
        p = ctl.state.pets[0]
        p.stage, p.growth = 1, catalog.STAGES[1].need - 1
        ctl.rebuild()
        ctl._poll_status()
        ctl.feed()
        v = ctl.views[p.id]
        assert p.stage == 2 and v.evo_from == 1 and v.state == "eat"
        for _ in range(60):
            v.step(0.1, 0.0)
        assert v.state == "curl" and v.evo_from is None and v.food is None
    finally:
        ctl.shutdown()


def test_dialogs_open_and_apply(tk_root, tmp_path):
    ctl, _clock = _controller(tk_root, tmp_path)
    ctl.state.pets[0].stage = 2
    ctl.state.family.append(model.Pet(id=50, name="休息中", stage=0))
    ctl.set_enabled(True)
    try:
        from cmuh_common.desk_pet.rooms import DexDialog, WardrobeDialog
        pid = ctl.state.pets[0].id
        w = WardrobeDialog(ctl, pid)
        w.slots.value.set("acc")
        w.wear("mask")                                     # 口罩
        assert ctl.state.pets[0].outfit["acc"] == "mask"
        w.name_var.set("阿蟎")
        w.rename()
        assert ctl.state.pets[0].name == "阿蟎"
        d = DexDialog(ctl)
        d._bring(ctl.state.family[0].id)
        assert len(ctl.state.pets) == 2 and not ctl.state.family
        assert len(ctl.views) == 2
        d._send(50)
        assert len(ctl.state.pets) == 1
        assert len(ctl._dialogs) == 2
    finally:
        ctl.shutdown()
    assert not ctl._dialogs


def test_unreadable_state_file_is_never_overwritten(tk_root, tmp_path, monkeypatch):
    from cmuh_common import atomic_io
    path = tmp_path / "desk_pet_state.json"
    path.write_text('{"enabled": true}', encoding="utf-8")
    monkeypatch.setattr(atomic_io, "safe_load_json_ex", lambda *_a, **_k: (None, "error"))
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.save()
    assert path.read_text(encoding="utf-8") == '{"enabled": true}'


def test_pet_windows_do_not_take_focus(tk_root, tmp_path):
    """寵物視窗必須是 WS_EX_NOACTIVATE(點它不會搶 HIS 的焦點)。"""
    if sys.platform != "win32":
        pytest.skip("Windows 專屬")
    import ctypes
    from cmuh_common.desk_pet.window import _hwnd_of
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.set_enabled(True)
    try:
        v = next(iter(ctl.views.values()))
        u = ctypes.windll.user32
        get_long = getattr(u, "GetWindowLongPtrW", u.GetWindowLongW)
        get_long.restype = ctypes.c_ssize_t
        ex = get_long(_hwnd_of(v.win), -20)
        assert ex & 0x08000000
    finally:
        ctl.shutdown()


# ── 第二批:親密度與對話、寵物互動、甩出去/雙擊、逗牠玩、拖食物餵 ──────────

def test_bond_gain_caps_and_level_up():
    from cmuh_common.desk_pet import talk
    st = _state(stage=2)
    p = st.pets[0]
    ev = []
    for _ in range(20):
        ev += model.record_pat(st, p, D)
    assert p.bond == model.BOND_DAILY_CAP["pat"]              # 一天最多算 8 次
    for _ in range(9):
        ev += model.record_dance(st, p, D)
    assert p.bond == 8 + 2 * model.BOND_DAILY_CAP["dance"]
    model.record_pat(st, p, date(2027, 3, 11))                 # 隔天重新計
    assert p.bond == 19
    assert any(e.kind == "bond" and "Lv2" in e.text for e in ev)   # 第 15 點升到 Lv2
    _meal(st, AM)
    assert p.bond == 22                                        # 吃飯 +3
    assert talk.bond_level(0) == 1 and talk.bond_level(140) == 5
    assert talk.hearts(40) == "♥♥♥♡♡"


def test_talk_lines_use_owner_and_level():
    from cmuh_common.desk_pet import life, talk
    st, at, rng = _state(stage=2), datetime(2027, 3, 10, 15), random.Random(1)
    model.set_owner(st, "學長")
    st.trips["recall"] = False                                 # 只看閒聊的句子
    low = {life.chat_line(st, st.pets[0], at, rng) for _ in range(60)}
    assert not any("學長" in s for s in low)                   # Lv1 不會叫你
    st.pets[0].bond = 200
    high = {life.chat_line(st, st.pets[0], at, rng) for _ in range(200)}
    assert any("學長" in s for s in high)
    assert "{" not in "".join(high)
    assert "學長辛苦了" in talk.session_end_line("午診", "學長")


def test_owner_tease_and_bond_roundtrip():
    st = _state(stage=2)
    assert model.set_owner(st, "  學  姊姊姊姊姊  ") and st.owner == "學 姊姊姊姊"
    assert not model.set_owner(st, "  ")
    st.tease = False
    st.pets[0].bond = 33
    again = model.state_from_dict(st.to_dict(), D, random.Random(0))
    assert (again.owner, again.tease, again.pets[0].bond) == (st.owner, False, 33)
    old = model.state_from_dict({"pets": [{"id": 1}]}, D, random.Random(0))
    assert old.owner == "醫師" and old.tease is True and old.pets[0].bond == 0


def test_forced_food_kind_from_drag():
    st = _state(stage=2)
    model.tick_meals(st, AM, {1})
    food, _ = model.feed(st, AM, random.Random(0), food="shiny")
    assert food == "shiny" and st.has("foods", "shiny")


def test_fling_velocity():
    from cmuh_common.desk_pet.window import FLING_MAX, fling_velocity
    assert fling_velocity([]) == (0.0, 0.0)
    from cmuh_common.desk_pet.window import FLING_SCALE
    assert fling_velocity([(0.0, 0, 0), (0.05, 50, -25)]) == pytest.approx((1000.0 * FLING_SCALE, -500.0 * FLING_SCALE))
    assert FLING_MAX <= 900                                   # 使用者 2026-12-04:甩出去太快
    vx, vy = fling_velocity([(0.0, 0, 0), (0.5, 0, 0), (0.52, 200, 0)])   # 只看最後 80 ms
    assert vx == pytest.approx(FLING_MAX)


class _Ev:
    def __init__(self, x, y):
        self.x_root, self.y_root = x, y


def _one(ctl):
    return next(iter(ctl.views.values()))


def test_drag_moves_window_immediately_and_fling_lands(tk_root, tmp_path, monkeypatch):
    from cmuh_common.desk_pet import window as W
    monkeypatch.setattr(W, "window_top_below", lambda *a, **k: None)
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.state.pets[0].stage = 2
    ctl.set_enabled(True)
    try:
        v = _one(ctl)
        v.x = (ctl._wa[0] + ctl._wa[2]) / 2                     # 從螢幕中間甩，不撞牆
        x0, y0 = int(v.x), int(v.y)
        v._press(_Ev(x0, y0 - 10))
        v._motion(_Ev(x0 - 60, y0 - 200))
        assert v.state == "drag" and v._pos == (int(v.x - v.w / 2), int(v.y - v.h))   # 沒等 tick 就搬
        monkeypatch.setattr(W, "fling_velocity", lambda s: (900.0, -300.0))
        v._release(_Ev(x0 - 60, y0 - 200))
        assert v.state == "fall" and v.vx == 900.0
        states = set()
        for _ in range(200):
            v.step(1 / 30, 0.0)
            states.add(v.state)
            if v.state == "idle":
                break
        assert "slide" in states and v.state == "idle"
        assert v.y == ctl.floor_y() and v.x > x0 - 60
        lo, hi = ctl.bounds(v)
        assert lo <= v.x <= hi
    finally:
        ctl.shutdown()


def test_hard_drop_bounces_then_rests(tk_root, tmp_path, monkeypatch):
    from cmuh_common.desk_pet import window as W
    monkeypatch.setattr(W, "window_top_below", lambda *a, **k: None)
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.state.pets[0].stage = 4
    ctl.set_enabled(True)
    try:
        v = _one(ctl)
        v.y = ctl.floor_y() - 400
        ctl.drop(v, 0.0, 0.0)
        ups = 0
        for _ in range(300):
            before = v.vy
            v.step(1 / 60, 0.0)
            if before > 0 and v.vy < 0:
                ups += 1
            if v.state == "idle":
                break
        assert ups >= 1 and v.state == "idle" and v.y == ctl.floor_y()
    finally:
        ctl.shutdown()


def test_double_click_spins_without_extra_pat(tk_root, tmp_path):
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.state.pets[0].stage = 3
    ctl.set_enabled(True)
    try:
        v = _one(ctl)
        v._double(None)
        assert v.state == "spin"
        pats = ctl.state.stats["pats_total"]
        v._press(_Ev(int(v.x), int(v.y) - 5))
        v._release(_Ev(int(v.x), int(v.y) - 5))
        assert ctl.state.stats["pats_total"] == pats             # 轉圈時的放開不再算一次摸摸
        for _ in range(40):
            v.step(0.05, 0.0)
        assert v.state in ("idle", "walk")
    finally:
        ctl.shutdown()


def test_cursor_wiggle_near_pet_starts_chase(tk_root, tmp_path, monkeypatch):
    from cmuh_common.desk_pet import window as W
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.state.pets[0].stage = 4
    ctl.set_enabled(True)
    try:
        v = _one(ctl)
        v.state, v.tease_cd = "idle", 0.0
        pts = iter([(int(v.x) + dx, int(v.y) - 20) for dx in (0, 40, -40, 40, -40, 40, -40)])
        monkeypatch.setattr(W, "cursor_pos", lambda: next(pts))
        t = 100.0
        for _ in range(7):
            ctl._track_cursor(t)
            t += .05
        assert v.state == "chase"
        ctl.state.tease = False                                  # 關掉就不追
        v.state, v.tease_cd = "idle", 0.0
        pts = iter([(int(v.x) + dx, int(v.y) - 20) for dx in (0, 80, -80, 80, -80, 80, -80)])
        for _ in range(7):
            ctl._track_cursor(t)
            t += .05
        assert v.state == "idle"
    finally:
        ctl.shutdown()


def test_two_pets_close_together_interact(tk_root, tmp_path):
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.state.pets[0].stage = 4
    ctl.state.pets.append(model.Pet(id=20, name="b", stage=3, variety="mint"))
    ctl.set_enabled(True)
    try:
        ctl.user_away = True                                     # 互動走路只在沒人用電腦時
        a, b = list(ctl.views.values())
        b.x, b.y = a.x + 40, a.y
        for v in (a, b):
            v.state, v.social_cd = "idle", 0.0
        ctl._social()
        assert a.social_cd > 0 and b.social_cd > 0
        assert a.bubbles or b.bubbles or a.state == "goto" or b.state == "goto"
        for _ in range(150):
            a.step(0.05, 0.0)
            b.step(0.05, 0.0)
        assert a.goal is None and b.goal is None                 # 一定會走完或逾時
    finally:
        ctl.shutdown()


def test_drag_food_to_a_pet_feeds_it_first(tk_root, tmp_path):
    ctl, clock = _controller(tk_root, tmp_path, [_rs("早上", light="5")])
    ctl.state.pets[0].stage = 2
    ctl.state.pets.append(model.Pet(id=21, name="b", stage=2, variety="mint"))
    ctl.set_enabled(True)
    try:
        ctl._poll_status()
        a, b = list(ctl.views.values())
        b.x = a.x - 300
        ctl.offer_food(a)
        tok = ctl.token
        assert tok is not None and ctl.state.stats["meals_total"] == 0   # 還沒拖過去就還沒吃
        ctl.offer_food(a)
        assert ctl.token is tok                                   # 一次只有一份
        assert ctl.view_near(b.x, b.y - 30) is b
        tok._press(_Ev(int(tok.x), int(tok.y)))
        tok._motion(_Ev(int(b.x), int(b.y - 30)))
        tok._release(_Ev(int(b.x), int(b.y - 30)))
        assert ctl.token is None and ctl.state.stats["meals_total"] == 1
        assert b.state == "eat" and b.food["landed"]             # 拖到嘴邊:直接吃
        assert a.state == "eat" and not a.food["landed"]         # 其他隻:食物從上面掉下來
        ok, _ = model.feed_status(ctl.state, clock())
        assert not ok
    finally:
        ctl.shutdown()


def test_food_token_click_or_timeout_feeds(tk_root, tmp_path):
    ctl, _ = _controller(tk_root, tmp_path, [_rs("早上", light="5")])
    ctl.state.pets[0].stage = 2
    ctl.set_enabled(True)
    try:
        ctl._poll_status()
        v = _one(ctl)
        ctl.offer_food(v)
        for _ in range(int(ctl.token.TIMEOUT / 0.5) + 2):
            if ctl.token is None:
                break
            ctl.token.step(0.5)
        assert ctl.token is None and ctl.state.stats["meals_total"] == 1
    finally:
        ctl.shutdown()


def test_session_start_and_end_lines(tk_root, tmp_path):
    statuses = []
    ctl, clock = _controller(tk_root, tmp_path, statuses, now=datetime(2027, 3, 10, 8, 0))
    ctl.state.pets[0].stage = 2
    ctl.set_enabled(True)
    try:
        v = _one(ctl)
        v.bubbles.clear()
        statuses.append(_rs("早上", light="1"))
        ctl._poll_status()
        assert not v.bubbles and ctl.quiet                 # 開診了：安靜，不說話
        v.bubbles.clear()
        clock.t = datetime(2027, 3, 10, 13, 5)
        statuses.clear()
        ctl._poll_status()
        assert v.bubbles[-1][0] in trips.BACK[v.pet.nature] and ctl.state.trips["count"] == 1
        assert not any("結束了" in t for t, _ in v.bubbles)
    finally:
        ctl.shutdown()


# ── 外審第 1 輪:熱鍵期間藏起寵物、點擊後確認焦點、選單不累積 ──────────────

def _pump(tk_root, secs):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        tk_root.update()
        time.sleep(.01)


def test_overlay_guard_hides_pets_during_hotkey_and_pauses_animation(tk_root, tmp_path):
    if sys.platform != "win32":
        pytest.skip("Windows 專屬")
    import ctypes
    import threading
    from cmuh_common.desk_pet.overlay import GUARD
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.state.pets[0].stage = 3
    ctl.set_enabled(True)
    try:
        v = _one(ctl)
        tk_root.update()
        u = ctypes.windll.user32
        assert u.IsWindowVisible(v.hwnd)
        done = threading.Event()
        seen = {}

        def hotkey():                                  # 熱鍵動作在背景執行緒
            with GUARD.hidden() as ok:
                seen["ok"] = ok
                seen["visible_inside"] = bool(u.IsWindowVisible(v.hwnd))
                time.sleep(.3)
            done.set()
        threading.Thread(target=hotkey, daemon=True).start()
        _pump(tk_root, .15)
        assert GUARD.suspended
        x_before = v.x
        v.state, v.dir = "walk", 1
        ctl._tick()                                    # 暫停中:不動、不叫回視窗
        assert v.x == x_before
        while not done.is_set():
            _pump(tk_root, .02)
        _pump(tk_root, .1)
        assert seen["visible_inside"] is False and seen["ok"] is True
        assert not GUARD.suspended and u.IsWindowVisible(v.hwnd)
    finally:
        ctl.shutdown()
    from cmuh_common.desk_pet import overlay
    assert v.hwnd not in overlay.GUARD._hwnds          # 關掉後不再登記


def test_overlay_guard_nesting_and_no_windows():
    from cmuh_common.desk_pet.overlay import OverlayGuard
    g = OverlayGuard()
    with g.hidden():
        with g.hidden():
            assert g.suspended
        assert g.suspended
    assert not g.suspended
    g.resume()                                         # 多呼叫一次也不會變負數
    assert not g.suspended


class _StuckUser32:
    """主執行緒卡住:ShowWindowAsync 送出去了,但視窗一直看得見。"""
    def __init__(self):
        self.calls = []

    def IsWindow(self, h):
        return True

    def IsWindowVisible(self, h):
        return True

    def ShowWindowAsync(self, h, cmd):
        self.calls.append((h, cmd))
        return True

    ShowWindow = ShowWindowAsync


class _FakeUser32:
    """藏 = ShowWindowAsync 立即生效;放回只能經 ShowWindow(主執行緒同步)。"""
    def __init__(self):
        self.visible = {}
        self.shows = 0

    def IsWindow(self, h):
        return h in self.visible

    def IsWindowVisible(self, h):
        return self.visible.get(h, False)

    def ShowWindowAsync(self, h, cmd):
        assert cmd == 0, "背景執行緒不可非同步放回(外審第 3 輪)"
        self.visible[h] = False
        return True

    def ShowWindow(self, h, cmd):
        self.visible[h] = True
        self.shows += 1
        return True


def test_overlay_guard_restore_is_done_by_main_thread_not_queued(monkeypatch):
    from cmuh_common.desk_pet import overlay
    fake = _FakeUser32()
    monkeypatch.setattr(overlay, "_user32", lambda: fake)
    g = overlay.OverlayGuard()
    fake.visible[7] = True
    g.register(7)
    with g.hidden() as ok:
        assert ok and fake.visible[7] is False
    assert fake.visible[7] is False                     # 做完:只記待放回,沒有排隊中的「放回」
    # 下一個熱鍵緊接著開始(主執行緒還沒放回):收回待放回清單,寵物始終藏著
    with g.hidden() as ok2:
        assert ok2 and fake.visible[7] is False
        g.restore_pending()                             # 熱鍵進行中主執行緒 tick:不放回
        assert fake.visible[7] is False
    g.restore_pending()                                 # 都做完 → 主執行緒同步放回
    assert fake.visible[7] is True and fake.shows == 1
    g.restore_pending()                                 # 沒有待放回 → 不重複
    assert fake.shows == 1
    # 放回之後的下一個熱鍵:看得見 → 照常藏
    with g.hidden() as ok3:
        assert ok3 and fake.visible[7] is False
    g.unregister(7)                                     # 關掉的視窗不再放回
    g.restore_pending()
    assert fake.shows == 1


def test_foreground_focus_does_not_touch_shared_user32_binding():
    if sys.platform != "win32":
        pytest.skip("Windows 專屬")
    import ctypes
    from cmuh_common import his_window
    shared = ctypes.windll.user32.GetGUIThreadInfo
    before = shared.argtypes
    his_window.foreground_focus()
    assert shared.argtypes == before                    # 片語展開綁的共用函式不被改
    from cmuh_common.desk_pet import overlay
    overlay._user32()
    assert ctypes.windll.user32.ShowWindowAsync is not overlay._user32().ShowWindowAsync


def test_abbrev_focus_lookup_still_works_after_foreground_focus():
    if sys.platform != "win32":
        pytest.skip("Windows 專屬")
    from cmuh_common import abbrev_engine, his_window
    abbrev_engine._get_focused_window_handle()          # 片語展開先綁好
    his_window.foreground_focus()                       # 再用新的焦點檢查
    import ctypes
    from ctypes import wintypes
    info = abbrev_engine._GUITHREADINFO()
    info.cbSize = ctypes.sizeof(info)
    fn = ctypes.windll.user32.GetGUIThreadInfo
    fn(wintypes.DWORD(0), ctypes.byref(info))          # 不可丟 ArgumentError


def test_overlay_guard_reports_timeout_so_hotkey_aborts(monkeypatch):
    from cmuh_common.desk_pet import overlay
    fake = _StuckUser32()
    monkeypatch.setattr(overlay, "_user32", lambda: fake)
    g = overlay.OverlayGuard()
    g.register(42)
    t0 = time.monotonic()
    with g.hidden() as ok:
        assert ok is False                              # 確認不了看不見 → 呼叫端要中止
        assert time.monotonic() - t0 >= overlay.HIDE_WAIT_S * .9
        with g.hidden() as inner:                       # 巢狀也一樣誠實回報
            assert inner is False
    assert not g.suspended
    g.restore_pending()
    assert (42, overlay._SW_SHOWNOACTIVATE) in fake.calls   # 做完照樣放回

    g2 = overlay.OverlayGuard()                         # 沒有寵物視窗 → 立刻 True
    with g2.hidden() as ok2:
        assert ok2 is True


def test_wait_field_focus(monkeypatch):
    from cmuh_common import his_window
    assert his_window.wait_field_focus(100, timeout=.05, focus_reader=lambda h: 100)
    assert not his_window.wait_field_focus(100, timeout=.05, focus_reader=lambda h: 0)
    assert not his_window.wait_field_focus(100, timeout=.05, focus_reader=lambda h: 999)

    def boom(_h):
        raise RuntimeError("x")
    assert not his_window.wait_field_focus(100, timeout=.05, focus_reader=boom)

    # 預設讀【前景】輸入焦點:HIS 執行緒還記得目標欄位,但前景已換成別的程式 → 不放行
    monkeypatch.setattr(his_window, "get_thread_focus", lambda h: 100)
    monkeypatch.setattr(his_window, "foreground_focus", lambda: 999)
    assert not his_window.wait_field_focus(100, timeout=.05)
    monkeypatch.setattr(his_window, "foreground_focus", lambda: 100)
    assert his_window.wait_field_focus(100, timeout=.05)


def test_foreground_focus_returns_int():
    from cmuh_common import his_window
    assert isinstance(his_window.foreground_focus(), int)


def _main_src():
    path = os.path.join(os.path.dirname(__file__), "..", "src", "main.py")
    return open(path, encoding="utf-8").read()


def _func_body(src, head):
    body = src[src.index(head):]
    return body[:body.index("\ndef ", 10)]


def test_main_hides_pets_for_hotkeys_and_checks_focus_before_typing():
    src = _main_src()
    body = _func_body(his_text(), "def _replace_edit_text(")
    click, focus = body.index(".click("), body.index("_wait_field_focus(")
    stop, ctrl_a = body.index("check_stop()"), body.index('hotkey("ctrl", "a")')
    assert click < focus < stop < ctrl_a, "點擊 → 確認焦點 → 看 F12 → 才全選"
    # F12 中斷不能被當成一般失敗吞掉
    assert body.index("except SubsystemInterrupted:") < body.index("except Exception:\n        logging.error")
    run = src[src.index("def run_if_still_enabled():"):]
    run = run[:run.index("return False\n")]
    assert "_PET_OVERLAY_EXEMPT_HOTKEYS" in run
    hide = run.index("with _desk_pet_overlays_hidden() as pets_hidden:")
    assert "if pets_hidden is not False:" in run[hide:]
    assert run[hide:].index("pets_hidden is not False") < run[hide:].index("return f()")
    # 警告在 with 外面(寵物先放回來才跳對話框)
    assert run.index("_warn_pets_not_hidden(k)") > run.index("return f()", hide)


def test_f8_is_exempt_from_pet_hiding():
    src = _main_src()
    assert "_PET_OVERLAY_EXEMPT_HOTKEYS = frozenset({'F8'})" in src


def test_liaocheng_fallback_does_not_click_again_after_f12():
    src = his_text()
    i = src.index("if not _replace_edit_text(liaocheng_hwnd")
    seg = src[i:i + 600]
    assert seg.index("except SubsystemInterrupted:") < seg.index("except Exception:")


def test_context_menu_is_destroyed_after_use(tk_root, tmp_path, monkeypatch):
    import tkinter as tk
    ctl, _ = _controller(tk_root, tmp_path)
    ctl.set_enabled(True)
    try:
        monkeypatch.setattr(tk.Menu, "tk_popup", lambda self, x, y, entry="": None)
        before = len([w for w in tk_root.winfo_children() if isinstance(w, tk.Menu)])
        v = _one(ctl)
        for _ in range(5):
            ctl.open_menu(v, 10, 10)
        _pump(tk_root, .7)
        after = len([w for w in tk_root.winfo_children() if isinstance(w, tk.Menu)])
        assert after == before
    finally:
        ctl.shutdown()
