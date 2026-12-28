"""養久了還有新的話：連載的小故事、幾隻之間的對話、贏了和肚子餓時換著說（2026-12-28）。"""
from __future__ import annotations

import random
import re
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from cmuh_common.desk_pet import catalog, life, lines, model, rooms, tales
from cmuh_common.desk_pet import window as W

DAY = date(2027, 3, 10)


def state(days=40, **tale):
    st = model.PetState(pets=[model.Pet(id=1, name="豆豆", stage=catalog.ADULT, hatched_on="2026-10-03", nature="shy")], met_on=(DAY - timedelta(days=days - 1)).isoformat(), owner="學長")
    st.life["tale"].update(tale)
    return st


def test_the_stories_can_be_read_aloud_one_line_at_a_time():
    every = [line for tale in tales.TALES for line in tale.parts]
    assert len(every) == len(set(every)) == tales.TOTAL and {len(t.parts) for t in tales.TALES} == {tales.PARTS}
    assert max(len(line.format(owner="醫師", name="豆豆")) for line in every) <= 28
    guess = re.compile("你剛剛|你今天|你昨天|好久|病人|看診|藥|皮膚|診斷|醫院")
    more = [*lines.CUDDLE, *lines.CAUGHT, *lines.HUNGRY, *lines.OFFWORK, *lines.WON, *(line for rows in lines.CHEERS.values() for line in rows)]
    assert [line for line in (*every, *more) if guess.search(line)] == []
    assert len({hello for hello, _answer in lines.MEET}) == len(lines.MEET) >= 30


def test_one_part_a_day_in_order_and_a_rest_between_stories():
    st, day, days = state(), DAY, []
    while st.life["tale"]["n"] < tales.TOTAL:
        if tales.due(st, day):
            n = st.life["tale"]["n"]
            line = tales.tell(st, st.pets[0], day)
            assert line == tales.part(st, st.pets[0], n) and not tales.due(st, day)
            days.append(day)
        day += timedelta(days=1)
        assert day < DAY + timedelta(days=400)
    gaps = [(b - a).days for a, b in zip(days, days[1:], strict=False)]
    assert tales.REST == 3 and gaps == [4 if (n + 1) % tales.PARTS == 0 else 1 for n in range(tales.TOTAL - 1)]
    assert not tales.due(st, day + timedelta(days=30))


def test_when_a_story_may_start():
    assert not tales.due(state(days=tales.START_DAY - 1), DAY) and tales.due(state(days=tales.START_DAY), DAY)
    egg = state()
    egg.pets[0].stage = 0
    assert not tales.due(egg, DAY)
    assert tales.due(state(n=3, day=(DAY + timedelta(days=9)).isoformat()), DAY)            # 電腦的日期往回調過：照常講


def test_a_damaged_save_starts_over_quietly():
    st = state(n=23, day="2027-03-09")
    assert life.clean(st.life)["tale"] == {"n": 23, "day": "2027-03-09"}
    for bad in (None, [], {"n": 3}, {"n": "x", "day": ""}, {"n": 3, "day": "昨天"}):
        assert life.clean({**st.life, "tale": bad})["tale"] == tales.fresh()
    for bad_n in (-1, tales.TOTAL + 1, 9999, tales.TOTAL + .5, 3.0, True, "3", None):
        assert life.clean({**st.life, "tale": {"n": bad_n, "day": ""}})["tale"] == tales.fresh()
    assert life.clean({**st.life, "tale": {"n": tales.TOTAL, "day": ""}})["tale"]["n"] == tales.TOTAL


@pytest.fixture
def ctl(tk_root, tmp_path, monkeypatch):
    monkeypatch.setattr(W, "window_top_below", lambda *_a: None)
    monkeypatch.setattr(W, "work_area", lambda: (0, 0, 1920, 1040))
    said = []
    say = W.PetView.say
    monkeypatch.setattr(W.PetView, "say", lambda self, text, secs=2.4: (said.append((self.pet.id, text)), say(self, text, secs)))
    made = W.DeskPetController(tk_root, state_path=str(tmp_path / "p.json"), status_provider=lambda: [], now=lambda: W.datetime(DAY.year, DAY.month, DAY.day, 12, 30), rng=random.Random(5))
    made.state = state()
    made.state.pets.append(model.Pet(id=2, name="阿蟎", stage=catalog.ADULT, hatched_on="2026-10-03", nature="lively"))
    made._sync_views()
    made.said = said
    yield made
    made.shutdown()


def _talk(ctl, times=60):
    ctl.said.clear()
    ctl._here = True
    for _ in range(times):
        for v in ctl.views.values():
            v.bubbles.clear()
            v.bubble_t, v.state, v.sink = 0, "idle", 0
        ctl._chat()
    return ctl.said


def test_the_oldest_tells_one_part_and_never_in_clinic(ctl):
    first = tales.TALES[0].parts[0]
    ctl.quiet = True
    assert _talk(ctl) == [] and ctl.state.life["tale"]["n"] == 0
    ctl.quiet = False
    said = _talk(ctl)
    assert said.count((1, first)) == 1 and ctl.state.life["tale"]["n"] == 1
    assert not {text for _who, text in said} & set(tales.TALES[0].parts[1:])


def test_pets_that_meet_do_not_repeat_themselves(ctl):
    pairs = dict(lines.MEET)
    a, b = ctl.views.values()
    ctl.rng = SimpleNamespace(choice=lambda rows: "greet" if "greet" in rows else random.choice(list(rows)), random=random.random, uniform=random.uniform)
    ctl.said.clear()
    for _ in pairs:
        for v in (a, b):
            v.bubbles.clear()
            v.bubble_t, v.state, v.sink = 0, "idle", 0
        ctl._interact(a, b)
    texts = [text for _who, text in ctl.said]
    assert sorted(texts[::2]) == sorted(pairs) and all(pairs[x] == y for x, y in zip(texts[::2], texts[1::2], strict=True))


def test_told_stories_can_be_read_again(ctl):
    ctl.state.life["tale"] = {"n": 13, "day": DAY.isoformat()}
    dex = rooms.DexDialog(ctl, "tales")
    try:
        def texts(widget):
            for child in widget.winfo_children():
                if child.winfo_class() == "TLabel":
                    yield str(child.cget("text"))
                yield from texts(child)
        shown = list(texts(dex.stories.body))
        told = [*tales.TALES[0].parts, *tales.TALES[1].parts[:3]]
        assert [t for t in shown if t in told] == [*told[10:], *told[:10]] and not set(shown) & set(tales.TALES[1].parts[3:])
        assert dex.name.cget("text") == tales.TALES[1].title and "還有 7 段" in dex.fact.cget("text")
        dex.pick(tales.TALES[0].id)
        assert dex.name.cget("text") == tales.TALES[0].title and dex.fact.cget("text") == "講完了"
        ctl.state.life["tale"] = tales.fresh()
        dex.show()
        assert dex.name.cget("text") == "？？？" and "還沒有開始講" in " ".join(texts(dex.stories.body))
    finally:
        dex.win.destroy()
