"""陪小蟎玩的六種遊戲：規則、記得的事、看診中安靜、不搶焦點、照片存讀檔（使用者 2026-12-28）。"""
import itertools
import json
import random
import types
from datetime import date, datetime, timedelta

import pytest

from cmuh_common.desk_pet import acts, album, catalog, life, model, nature, play_art, play_games, play_lines, play_rules, play_view, poses, sprites, toys
from cmuh_common.desk_pet import window as w
from cmuh_common.desk_pet.overlay import GUARD

NOON = datetime(2027, 3, 10, 12, 30)
DAY = NOON.date()
KINDS = tuple(play_rules.GAMES)


def pet(**more):
    return model.Pet(**{"id": 1, "name": "豆豆", "stage": catalog.ADULT, "laid_on": "2026-10-01", "hatched_on": "2026-10-03", "nature": "cuddly", **more})


@pytest.fixture
def clock(monkeypatch):
    at = [1000.0]
    fake = types.SimpleNamespace(monotonic=lambda: at[0])
    monkeypatch.setattr(w, "time", fake)
    monkeypatch.setattr("cmuh_common.desk_pet.toys.time", fake)
    return at


@pytest.fixture
def ctl(tk_root, tmp_path, monkeypatch, clock):
    held = types.SimpleNamespace(down=True, at=None)
    for name in ("cmuh_common.desk_pet.window.cursor_pos", "cmuh_common.desk_pet.play_games.cursor_pos"):
        monkeypatch.setattr(name, lambda: held.at)
    monkeypatch.setattr(play_games, "button_down", lambda: held.down)
    monkeypatch.setattr(w, "work_area", lambda: (0, 0, 1600, 900))
    monkeypatch.setattr(w, "window_top_below", lambda *_a: None)
    made = w.DeskPetController(tk_root, state_path=str(tmp_path / "pet.json"), status_provider=lambda: [], now=lambda: NOON, rng=random.Random(4))
    made.state = model.PetState(pets=[pet(), pet(id=2, nature="lively")], met_on="2026-10-01", owner="學長")
    made.state.fortune_seen = f"{DAY}|2"
    model.check_unlocks(made.state, DAY)
    made._sync_views()
    made._timers = dict.fromkeys(("status", "wa", "save", "social"), 1e18)
    made._life_start(clock[0])
    made.held = held
    for v, x in zip(made.views.values(), (600, 400), strict=True):
        v.x, v.state, v.t = x, "idle", 99
    yield made
    made.shutdown()


def run(ctl, clock, secs, dt=.05, until=lambda: False):
    ctl.idle_seconds = lambda: 1.0
    for _ in range(round(secs / dt)):
        if until():
            return True
        clock[0] += dt
        ctl._last_mono = clock[0] - dt
        ctl._tick()
        if ctl._after is not None:
            ctl.root.after_cancel(ctl._after)
            ctl._after = None
    return until()


# ── 規則 ──────────────────────────────────────────────────────────────

def test_scissors_stone_paper_is_the_game_everyone_knows():
    names = play_rules.HANDS
    wins = {(names[a], names[b]) for a, b in itertools.product(range(3), repeat=2) if play_rules.winner(a, b) == 1}
    assert wins == {("石頭", "剪刀"), ("布", "石頭"), ("剪刀", "布")}


def test_it_learns_a_habit_and_forgets_an_old_one():
    table, rng = [0] * 12, random.Random(1)
    assert play_rules.guess(table, 0) is None                                     # 沒看過就不裝懂
    for _ in range(6):
        play_rules.saw(table, 0, 2)
    assert play_rules.guess(table, 0) == 2 and play_rules.guess(table, 1) is None
    shown = [play_rules.choose(table, 0, "curious", rng) for _ in range(300)]
    guessed = [hand for hand, read in shown if read]
    assert set(guessed) == {play_rules.beats(2)} and 130 < len(guessed) < 230     # 猜得到，但不是每次都贏
    for _ in range(40):
        play_rules.saw(table, 0, 1)
    assert play_rules.guess(table, 0) == 1 and sum(table) <= 24


def test_it_only_says_often_when_that_is_true():
    assert not play_rules.often([0, 0, 5] + [0] * 9, 2)                           # 才五拳
    assert play_rules.often([0, 0, 4, 1, 0, 3, 2, 1, 1, 0, 0, 0], 2) and not play_rules.often([4, 0, 4] + [3, 0, 0] + [0] * 6, 2)


def test_its_eyes_give_the_hand_away_until_it_changes_the_way():
    for pet_id, shift in itertools.product(range(1, 9), range(7)):
        assert {play_rules.glance(pet_id, shift, hand) for hand in range(3)} == set(play_rules.GLANCES)
    assert play_rules.glance(1, 0, 0) != play_rules.glance(1, 1, 0) or play_rules.glance(1, 0, 1) != play_rules.glance(1, 1, 1)
    assert len({tuple(play_rules.glance(n, 0, h) for h in range(3)) for n in range(1, 20)}) > 2


def test_the_cups_get_faster_and_never_undo_the_last_swap():
    rng = random.Random(3)
    for level in range(1, play_rules.TOP_LEVEL + 1):
        swaps = play_rules.shuffle(level, rng)
        real = [{s.a, s.b} for s in swaps if s.a != s.b]
        assert len(swaps) == 2 + level and all(a != b for a, b in itertools.pairwise(real))
    assert play_rules.shuffle(9, rng)[0].secs < play_rules.shuffle(1, rng)[0].secs
    assert play_rules.after_swaps(0, [play_rules.Swap(0, 2, 1), play_rules.Swap(1, 2, 1), play_rules.Swap(1, 1, 1)]) == 1


def _tug(kind, hand, seed, friends=0):
    rule, secs = play_rules.Tug(kind, random.Random(seed), friends), 0.0
    while secs < 60:
        secs += 1 / 30
        if won := rule.step(1 / 30, hand(rule)):
            return won, secs
    return 0, secs


def _wait_for_a_breath(rule):
    """牠撐著就輕輕拉住，換氣了才用力；看到要一點時間。"""
    seen = getattr(rule, "seen", [])
    rule.seen = [*seen, rule.easing][-12:]
    return 96 if rule.seen[0] else rule.at + 31


@pytest.mark.parametrize("friends", [0, 2])
@pytest.mark.parametrize("kind", [n.id for n in nature.NATURES])
def test_a_tug_of_war_is_won_by_waiting_for_its_breath(kind, friends):
    def rounds(hand):
        return [_tug(kind, hand, s, friends) for s in range(20)]
    assert all(won == 1 and 3 < secs < 45 for won, secs in rounds(_wait_for_a_breath))
    assert all(won == -1 and secs > 4 for won, secs in rounds(lambda r: 96))             # 一直用力拉：手沒力，會輸
    assert not any(won == 1 for won, _ in rounds(lambda r: r.at + 28))


def test_the_rope_only_gives_when_it_catches_its_breath():
    rule = play_rules.Tug("glutton", random.Random(1))
    moved = {True: 0.0, False: 0.0}
    for _ in range(300):
        was, easing = rule.at, rule.easing
        rule.step(1 / 30, 90)
        moved[easing] += rule.at - was
    assert moved[True] > 8 * max(.01, moved[False])


def _pile(off, seed=1):
    pile, rng = play_rules.Pile(), random.Random(seed)
    while len(pile.xs) < play_rules.FULL:
        for _ in range(40):
            if pile.step(1 / 30):
                return len(pile.xs)
        pile.add((pile.x(len(pile.xs) - 1) if pile.xs else 0) + rng.uniform(.6, 1) * off)
    return play_rules.FULL


def test_a_straight_pile_stands_and_a_leaning_one_falls():
    assert _pile(.5) == play_rules.FULL and 2 <= _pile(3) < 7
    pile = play_rules.Pile()
    assert pile.add(.6) == "perfect" and pile.xs == [0.0] and pile.add(3) == "ok" and pile.add(20) == "miss" and len(pile.xs) == 2


def test_the_crumb_is_read_and_a_trick_takes_a_few_rewards():
    play, lure = play_rules.fresh(), play_rules.Lure()

    def hold(ahead, up):
        lure.forget()
        return next((t for _ in range(60) if (t := lure.step(1 / 30, ahead, up, 1, play))), "")
    assert (hold(4, 34), hold(5, 60), hold(24, 3), hold(10, 14), hold(80, 30)) == ("stand", "jump", "down", "", "")
    lure = play_rules.Lure()
    circle = [t for n in range(90) if (t := lure.step(1 / 30, 20 * [1, 1, -1, -1][n // 8 % 4], 30, 1, play))]
    assert "spin" in circle
    assert [play_rules.practised(play, "spin") for _ in range(5)] == [False, False, False, True, False] and play_rules.known(play) == ["spin"]


def test_every_pose_can_be_photographed_and_natures_differ():
    known = {"", poses.LOAF, *poses.DRAW}
    assert all(s.pose in known and s.text and s.secs < 2 for s in play_rules.SHOTS) and len(play_rules.SHOT) == len(play_rules.SHOTS)
    rng = random.Random(2)

    def often(kind):
        rows = [play_rules.next_shot(kind, "", rng).text for _ in range(800)]
        return max(set(rows), key=rows.count)
    assert often("shy") == "捂著臉" and often("lively") == "萬歲"
    assert all(play_rules.next_shot("shy", "捂著臉", rng).text != "捂著臉" for _ in range(100))


# ── 台詞和圖 ──────────────────────────────────────────────────────────

def _every_line():
    for value in vars(play_lines).values():
        if isinstance(value, str) and value and not value.startswith(("cmuh_", "陪小蟎", "C:", "/")) and len(value) < 60:
            yield value
        elif isinstance(value, tuple):
            yield from value
        elif isinstance(value, dict):
            for v in value.values():
                if isinstance(v, str):
                    yield v
                elif isinstance(v, tuple):
                    yield from (x for x in v if isinstance(x, str))


def test_lines_are_short_and_complete():
    ids = {n.id for n in nature.NATURES}
    assert set(play_lines.GLEE) == set(play_lines.OOPS) == ids and set(play_lines.HOW) == set(play_lines.OPEN) == set(KINDS) == set(play_games.KINDS)
    lines = [x for x in _every_line() if any("\u4e00" <= c <= "\u9fff" for c in x)]
    assert len(lines) > 100 and max(map(len, lines)) <= 18
    assert not any(word in line for line in lines for word in ("病人", "患者", "看診", "限定", "錯過", "今天沒"))
    assert set(play_lines.CAUGHT) == {s.text for s in play_rules.SHOTS if s.rare}


def test_art_is_square_and_every_offer_has_a_picture():
    rows = [*play_art.CARDS, play_art.BACK, play_art.EDGE, play_art.PIP, play_art.CUP, *play_art.PILE, *play_art.BALLOONS, play_art.TOGGLE, play_art.RIBBON,
            play_art.CRUMB, play_art.CAMERA, play_art.POOF]
    for art in rows:
        assert len({len(r) for r in art}) == 1
        sprites.render_rows(art)
    assert len({(len(c), len(c[0])) for c in (*play_art.CARDS, play_art.BACK, play_art.EDGE[:1] * 13)} - {(13, 3)}) == 1
    assert all(prop in acts.PROPS for prop in acts.OFFERS.values()) and set(acts.OFFERS) - {"ball", "frisbee", "bubble", "wand"} <= set(KINDS)


# ── 記得的事 ──────────────────────────────────────────────────────────

def test_old_and_broken_saves_still_open():
    old = model.state_from_dict({"pets": [{"id": 1, "stage": 4, "name": "小蟎"}], "life": {"lifts": 4, "toys": {"ball": 3}}}, DAY, random.Random(1))
    assert old.life["play"] == play_rules.fresh() and old.life["toys"] == {"ball": 3}
    for bad in (None, 3, [], {"hands": [1, 2]}, {"hands": "x", "tricks": 5}, {"stack": 1e999, "cups": -4, "tricks": {"fly": 3, "spin": 2}}):
        out = play_rules.clean(bad)
        assert set(out) == set(play_rules.fresh()) and len(out["hands"]) == 12 and out["cups"] == 0 and "fly" not in out["tricks"]
    good = {"hands": list(range(12)), "shift": 2, "stack": 7, "cups": 5, "tug": 3, "tricks": {"spin": 4}, "offer": False, "offered": "2026-12-30|1"}
    assert play_rules.clean(json.loads(json.dumps(good))) == good


def test_forgetting_clears_how_you_play_but_keeps_what_it_learned():
    st = model.PetState(pets=[pet()], met_on="2026-10-01")
    st.life["play"].update(hands=[5] * 12, stack=8, tricks={"spin": 4})
    life.forget(st)
    assert st.life["play"]["hands"] == [0] * 12 and st.life["play"]["stack"] == 8 and st.life["play"]["tricks"] == {"spin": 4}


def test_a_snapshot_keeps_its_pose_and_never_pushes_out_other_photos():
    st = model.new_state(DAY, random.Random(1))
    album.begin(st)
    who = (pet(), {}, "belly", "happy", 1)
    assert album.snap(st, DAY, [who], "翻肚子")["key"] == f"snap:{DAY}:1"
    for n in range(play_rules.SNAPS):
        assert not album.keep_snap(st, album.snap(st, DAY + timedelta(days=n // 5), [who], "翻肚子"))
    assert album.keep_snap(st, album.snap(st, DAY + timedelta(days=40), [who], "翻肚子"))
    snaps = [p for p in st.album if p["key"].startswith("snap:")]
    assert len(snaps) == play_rules.SNAPS == len({p["key"] for p in snaps}) and st.album[0]["key"] == "meet"
    again = album.clean(json.loads(json.dumps(st.album)))
    assert again == st.album and again[-1]["how"] == [["belly", "happy", 1]]
    plain = {k: v for k, v in again[-1].items() if k != "how"}
    assert album.picture(again[-1]).tobytes() != album.picture(plain).tobytes()
    odd = album.clean([{**again[-1], "how": [["fly", "happy", 1]]}, {**again[-1], "key": "snap:x:2", "how": 5}])
    assert len(odd) == 2 and all("how" not in p for p in odd)


def test_a_full_album_gives_up_a_snapshot_first():
    st = model.new_state(DAY, random.Random(1))
    album.begin(st)
    album.keep_snap(st, album.snap(st, DAY, [(pet(), {}, "sit", "happy", 0)], "坐得好好的"))
    blank = {k: v for k, v in st.album[0].items()}
    for n in range(album.KEEP):
        album._add(st, {**blank, "key": f"days:{n}", "day": (DAY + timedelta(days=n + 1)).isoformat()})
        if len(st.album) == album.KEEP and n < album.KEEP - 1:
            break
    assert any(p["key"].startswith("snap:") for p in st.album)
    album._add(st, {**blank, "key": "days:last", "day": date(2030, 1, 1).isoformat()})
    assert not any(p["key"].startswith("snap:") for p in st.album) and st.album[0]["key"] == "meet" and st.album[1]["key"] == "days:0"


def test_no_room_for_a_snapshot_is_said_and_loses_nothing():
    st = model.new_state(DAY, random.Random(1))
    album.begin(st)
    for n in range(album.KEEP - len(st.album)):
        album._add(st, {**st.album[0], "key": f"days:{n}", "day": (DAY + timedelta(days=n + 1)).isoformat()})
    before = [p["key"] for p in st.album]
    assert len(before) == album.KEEP
    assert album.keep_snap(st, album.snap(st, DAY, [(pet(), {}, "sit", "happy", 0)], "坐得好好的")) is None
    assert [p["key"] for p in st.album] == before


# ── 在桌面上 ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("where", ["hello", "go", "show"])
def test_a_game_that_breaks_while_opening_leaves_no_window(ctl, monkeypatch, kind, where):
    v, before = ctl.views[1], set(GUARD._hwnds)
    windows = len(ctl.root.winfo_children())
    real, calls = getattr(play_games.Game, where), []

    def broken(self, *a, **k):
        calls.append(1)
        if self.board is not None or getattr(self, "crumb", None) is not None or where == "hello":
            raise RuntimeError("壞了")
        return real(self, *a, **k)
    monkeypatch.setattr(play_games.KINDS[kind], where, broken)
    if not ctl.start_game(v, kind):
        assert ctl.game is None and v.state == "idle"
        assert set(GUARD._hwnds) == before and len(ctl.root.winfo_children()) == windows
    ctl.end_game()
    assert calls or where == "hello"                         # 疊疊樂開場的話不一樣


@pytest.mark.parametrize("kind", KINDS)
def test_left_alone_it_packs_up_by_itself(ctl, clock, kind):
    v = ctl.views[1]
    assert ctl.start_game(v, kind) and v.state == "play" and ctl.state.life["toys"] == {kind: 1}
    bond = v.pet.bond
    hwnd = getattr(ctl.game.board or ctl.game, "hwnd", 0)
    assert hwnd in ctl.own_hwnds() and hwnd in GUARD._hwnds
    assert run(ctl, clock, 60, until=lambda: ctl.game is None)
    assert v.state != "play" and v.pet.bond == bond and hwnd not in GUARD._hwnds   # 沒玩也不算輸
    assert v.holding is None and v.lift == 0


@pytest.mark.parametrize("kind", KINDS)
def test_clinic_ends_a_game_without_a_word(ctl, clock, kind):
    v = ctl.views[1]
    ctl.start_game(v, kind)
    run(ctl, clock, 1)
    ctl._go_quiet(NOON)
    assert ctl.game is None and v.state != "play" and not v.bubbles
    assert not ctl.start_game(v, kind)                                             # 看診中也不能開始


@pytest.mark.parametrize("kind", KINDS)
def test_carrying_it_away_or_hiding_ends_the_game(ctl, clock, kind):
    v = ctl.views[1]
    ctl.start_game(v, kind)
    v.state = "drag"
    v.drag = {"moved": True, "loose": 0.0, "samples": [(clock[0], 1.0, 1.0)]}
    ctl._step_game(.05)
    assert ctl.game is None and v.state == "drag"
    v.drag, v.state = None, "idle"
    ctl.start_game(v, kind)
    ctl.state.hidden = True
    ctl._step_game(.05)
    assert ctl.game is None and not ctl.start_game(v, kind)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("where", ["set_no_activate", "_hwnd_of", "canvas", "rows"])
def test_a_game_window_that_breaks_while_being_made_is_closed(ctl, monkeypatch, kind, where):
    """視窗自己做到一半就壞掉：還沒有人拿著它，要自己收（審查第二輪 2026-12-28）。"""
    def broken(*_a, **_k):
        raise RuntimeError("壞了")
    v, before, windows = ctl.views[1], set(GUARD._hwnds), len(ctl.root.winfo_children())
    with monkeypatch.context() as m:
        if where == "canvas":
            m.setattr("tkinter.Canvas", broken)
        elif where == "rows":
            m.setattr(ctl.images, "rows", broken)
        else:
            m.setattr(toys, where, broken)
        assert not ctl.start_game(v, kind)
    assert ctl.game is None and v.state == "idle" and set(GUARD._hwnds) == before and len(ctl.root.winfo_children()) == windows
    assert ctl.start_game(v, kind)                                                 # 之後照常能玩
    ctl.end_game()


def test_an_egg_cannot_play_and_only_one_game_at_a_time(ctl):
    v = ctl.views[1]
    ctl.start_game(v, "hands")
    first = ctl.game
    ctl.start_game(ctl.views[2], "cups")
    assert first.board is None and ctl.game is not first and v.state != "play"
    ctl.throw_ball(v)
    ctl._step_game(.05)
    assert ctl.game is None                                                       # 拿別的玩具：遊戲收起來
    v.pet.stage = 0
    assert not ctl.start_game(v, "stack")


def test_a_round_counts_as_play_and_the_daily_limit_stays(ctl, clock):
    v = ctl.views[1]
    before = v.pet.bond
    ctl.start_game(v, "hands")
    for _ in range(12):
        ctl.game_played(v)
    many = v.pet.bond - before
    other = pet()
    st = model.PetState(pets=[other], met_on="2026-10-01")
    for _ in range(12):
        model.record_play(st, other, DAY)
    assert 0 < many == other.bond - before


def test_hands_to_two_stars_then_deals_again(ctl, clock):
    v = ctl.views[1]
    ctl.start_game(v, "hands")
    g = ctl.game
    for _ in range(2):
        assert run(ctl, clock, 5, until=lambda: g.phase == "wait")
        g._touch(*g.board.xy(g._AT[play_rules.beats(g.hand)], 6))
        assert g.phase == "count"
        run(ctl, clock, 1.6)
    assert g.score == [2, 0] and len(g.stars) == 2
    assert run(ctl, clock, 6, until=lambda: g.phase == "wait") and g.score == [0, 0] and not g.stars
    assert sum(ctl.state.life["play"]["hands"]) == 2


def test_the_cup_that_holds_it_is_the_one_you_could_follow(ctl, clock):
    ctl.start_game(ctl.views[1], "cups")
    g = ctl.game
    cup = g.order[g.spot]
    assert run(ctl, clock, 12, until=lambda: g.phase == "ask")
    assert g.order[g.spot] == cup                                                 # 東西一直在同一個杯子下面
    level = g.level
    g.choose(g.spot)
    run(ctl, clock, 1)
    assert g.level == level + 1 and ctl.state.life["play"]["cups"] == level


def test_tug_friends_help_and_letting_go_sends_them_rolling(ctl, clock):
    v = ctl.views[1]
    ctl.start_game(v, "tug")
    g = ctl.game
    assert g.cast == [v, ctl.views[2]]
    run(ctl, clock, 1)
    g._grab(*g.board.xy(44, 5))
    g._pull(*g.board.xy(80, 5))
    run(ctl, clock, .5)
    assert g.phase == "tug" and v.shown[0] == "pull"
    x = v.x
    ctl.held.down = False                                                         # 視窗被藏過，沒收到放手
    run(ctl, clock, 1.2)
    assert g.phase == "tumble" and (v.x - x) * g.side < -30
    assert run(ctl, clock, 6, until=lambda: g.phase == "rest" and g.t > 1) and abs(v.x - g.x0) < 2


def test_stack_remembers_the_best_and_a_click_starts_again(ctl, clock):
    v = ctl.views[1]
    ctl.start_game(v, "stack")
    g = ctl.game
    for _ in range(3):
        assert run(ctl, clock, 20, dt=1 / 60, until=lambda: g.phase == "float" and g.t > .6 and abs(g._slide() - g.middle) < .9)
        assert ctl.play_press(v)
        run(ctl, clock, .9)
    assert len(g.items) == 3
    g._crash()
    run(ctl, clock, 2)
    assert g.phase == "rest" and ctl.state.life["play"]["stack"] == 3 and not g.items
    assert ctl.play_press(v) and g.phase == "float" and not g.bits


def test_a_trick_is_done_rewarded_and_later_shown_by_itself(ctl, clock):
    v = ctl.views[1]
    ctl.held.at = (int(v.x), int(v.y - 34 * ctl.scale))
    ctl.start_game(v, "trick")
    g = ctl.game
    assert run(ctl, clock, 3, until=lambda: g.phase == "act") and g.did == "stand"
    run(ctl, clock, 1.2)
    ctl.held.at = (int(v.x + v.dir * 10 * ctl.scale - 20), int(v.y - 14 * ctl.scale - 15))
    assert run(ctl, clock, 4, until=lambda: g.phase == "chew")
    assert ctl.state.life["play"]["tricks"] == {"stand": 1}
    ctl.end_game()
    ctl.state.life["play"]["tricks"] = {"spin": 9}
    ctl.rng = types.SimpleNamespace(random=lambda: 0.0, choice=lambda rows: rows[0], uniform=lambda a, b: a)
    ctl._gesture(v)
    assert v.act is not None and v.act.id == play_view.SHOWN["spin"].id
    assert set(play_view.SHOWN) == set(play_rules.TRICKS)


def test_the_photo_is_the_moment_you_pressed(ctl, clock):
    v = ctl.views[1]
    album.begin(ctl.state)
    ctl.start_game(v, "snap")
    g = ctl.game
    run(ctl, clock, 2)
    pose = v.shown[0]
    many = len(ctl.state.album)
    assert ctl.play_press(v)
    assert run(ctl, clock, 4, until=lambda: g.phase == "look")
    assert len(ctl.state.album) == many                                           # 還沒說要留
    left, top, *_rest = next(b for b in g.buttons if b[4] == "keep")
    g._touch(left + 3, top + 3)
    assert ctl.state.album[-1]["how"][0][0] == pose and g.phase == "pose"
    g.shoot()
    run(ctl, clock, 4, until=lambda: g.phase == "look")
    many = len(ctl.state.album)
    g.answer("again")
    assert len(ctl.state.album) == many


def test_the_menu_keeps_its_first_level_and_adds_the_games_inside(ctl, monkeypatch):
    import tkinter as tk
    made = []

    class Menu:
        def __init__(self, *_a, **_k):
            self.rows = []
            made.append(self)

        def add_command(self, **k):
            self.rows.append((k["label"], k.get("state", "normal")))

        def add_cascade(self, **k):
            self.rows.append((k["label"], "menu"))

        def __getattr__(self, _name):
            return lambda *_a, **_k: None
    monkeypatch.setattr(tk, "Menu", Menu)
    for name in ("StringVar", "IntVar", "BooleanVar"):
        monkeypatch.setattr(tk, name, lambda *_a, **_k: types.SimpleNamespace(get=lambda: "", set=lambda _v: None))
    ctl.open_menu(ctl.views[1], 10, 10)
    first = [name for name, _s in made[0].rows]
    assert "講一個笑話" in first and "出一題給我猜" in first and not set(first) & set(play_rules.GAMES.values())
    inside = next(m for m in made if any(name == "猜拳" for name, _s in m.rows))
    assert {name: s for name, s in inside.rows if name in play_rules.GAMES.values()} == dict.fromkeys(play_rules.GAMES.values(), "normal")
