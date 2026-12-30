# -*- coding: utf-8 -*-
"""小蟎的狀態與規則（純邏輯，不碰 Tk;時間與亂數都由呼叫端注入，可單元測試）。

規則（2026-12-04 使用者定案）:
  - 每個「真的有門診」的時段可以餵一次（早/午/夜）。錯過只會肚子餓：變扁、走慢，
    下一餐就恢復，永遠不會死。程式沒開、或查不到燈號的時段，一律不算錯過。
  - 長大只看吃了幾餐：卵 2、幼蟲 4、前若蟲 5、若蟲 6（共 17 餐）。摸摸、跳舞、
    在哪一節吃飯不會加快長大，但決定長成哪一種。
  - 成蟲每 8 餐生一顆蛋;畫面上最多 3 隻，滿了新蛋送去「毛囊家族」，之後可交換出來養。
  - 一次餵食 = 畫面上每一隻都吃到;毛囊家族裡的在休息，不吃也不餓。
"""
from __future__ import annotations

import logging
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Optional

from ..game_feats import GIFTS
from . import album, birthmarks, catalog, festivals, furniture, goals, kin, life, nature, nest, quirks, talk, tricks, trips
from . import fortune as fortune_mod
from . import offwork as offwork_mod
from .meals import SLOT_LABEL, clock_slot

STATE_VERSION = 1
SLOT_KEY = {1: "am", 2: "pm", 3: "ev"}
WORK_FROM, WORK_TO = time(8, 0), time(17, 30)      # 沒填診間的電腦，平日這段時間能餵
NAME_MAX = 8
CARE_KEYS = ("pats", "dances", "am", "pm", "ev", "missed", "plays", "games", "snacks")
FAMILY_MAX = 200                # 家族住滿了就先不生蛋；已經在裡面的一隻都不會不見


@dataclass
class Pet:
    id: int
    name: str
    stage: int = 0
    variety: str = "cream"
    growth: int = 0
    adult_meals: int = 0
    hungry: bool = False
    outfit: dict = field(default_factory=lambda: dict.fromkeys(catalog.SLOT_NAMES, ""))
    care: dict = field(default_factory=lambda: dict.fromkeys(CARE_KEYS, 0))
    laid_on: str = ""
    hatched_on: str = ""
    bond: int = 0                                   # 親密度點數(talk.BOND_LEVELS)
    daily: dict = field(default_factory=lambda: {"day": "", "pat": 0, "dance": 0, "play": 0, "game": 0, "liked": 0})
    nature: str = ""                                # 性格（nature.NATURES）
    mark: str = ""                                  # 天生的記號（birthmarks）
    found: dict = field(default_factory=dict)       # 哪些小秘密是哪一天發現的（quirks）
    tricks: dict = field(default_factory=dict)      # 每一招練了幾次（tricks）
    kin: list = field(default_factory=list)         # 是誰顧大的，一兩隻的編號（kin）

    def __post_init__(self) -> None:
        if self.nature not in nature.BY_ID:
            self.nature = nature.pick(self.id, self.laid_on)
        if not birthmarks.valid(self.mark):
            self.mark = birthmarks.pick(self.id, self.laid_on)

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "stage": self.stage, "variety": self.variety,
                "growth": self.growth, "adult_meals": self.adult_meals, "hungry": self.hungry,
                "outfit": dict(self.outfit), "care": dict(self.care),
                "laid_on": self.laid_on, "hatched_on": self.hatched_on,
                "bond": self.bond, "daily": dict(self.daily), "nature": self.nature, "mark": self.mark, "found": dict(self.found),
                "tricks": dict(self.tricks), "kin": list(self.kin)}


@dataclass
class Event:
    """給畫面用的事件（冒泡泡、特效）。pet_id=None 代表全體/系統。"""
    kind: str                  # fed / hungry / evolve / adult / egg / unlock
    pet_id: Optional[int]
    text: str
    value: str = ""


@dataclass
class PetState:
    enabled: bool = False
    hidden: bool = False
    scale: int = 3
    pets: list = field(default_factory=list)
    family: list = field(default_factory=list)
    meals: dict = field(default_factory=lambda: {"date": "", "seen": [], "fed": [], "done": [], "snack": []})
    stats: dict = field(default_factory=lambda: {
        "meals_total": 0, "pats_total": 0, "dances_total": 0, "adults_raised": 0,
        "eggs_laid": 0, "fed_days": 0, "last_fed_day": "", "rainbow_given": False,
        "snacks_total": 0, "games_won": 0, "mine_wins": 0, "gomoku_wins": 0, "plays_total": 0})
    unlocked: dict = field(default_factory=lambda: {
        "varieties": [], "items": ["mask"], "foods": [], "stages": [0],
        "furniture": ["bed", "rug", "cushion"], "walls": ["skin"]})
    next_id: int = 1
    name_i: int = 0
    owner: str = "醫師"            # 寵物怎麼叫你
    tease: bool = True             # 滑鼠在旁邊晃,牠會追
    fortune_salt: int = 0          # 今日運勢:這台電腦自己的亂數種子(0 = 還沒產生)
    fortune_seen: str = ""         # 今日運勢:"YYYY-MM-DD|節次" 這一節已經自動秀過籤
    offwork: str = offwork_mod.DEFAULT   # 下班時間 "HH:MM";"" = 關閉倒數
    offwork_done: str = ""         # 哪一天已經放過下班煙火
    met_on: str = ""               # 開始一起生活的日子
    nest: dict = field(default_factory=nest.fresh)       # 毛囊小窩的擺設
    album: list = field(default_factory=list)            # 小蟎相簿（見 `album`）
    trips: dict = field(default_factory=trips.fresh)     # 旅行和帶回來的東西（見 `trips`）
    life: dict = field(default_factory=life.fresh)       # 你怎麼陪牠、牠學會什麼（見 `life`）
    wins: dict = field(default_factory=dict)             # 各遊戲贏了幾次（從戰績讀來的，不存檔）
    no_rooms: bool = False                               # 這台電腦總覽沒填診間（每次看門診燈號時更新，不存檔）

    # ── 小工具 ──
    def pet(self, pet_id) -> Optional[Pet]:
        for p in self.pets:
            if p.id == pet_id:
                return p
        return None

    def has(self, kind: str, key) -> bool:
        return key in self.unlocked.get(kind, [])

    def unlock(self, kind: str, key) -> bool:
        lst = self.unlocked.setdefault(kind, [])
        if key in lst:
            return False
        lst.append(key)
        return True

    def to_dict(self) -> dict:
        return {"version": STATE_VERSION, "enabled": self.enabled, "hidden": self.hidden,
                "scale": self.scale, "pets": [p.to_dict() for p in self.pets],
                "family": [p.to_dict() for p in self.family], "meals": dict(self.meals),
                "stats": dict(self.stats),
                "unlocked": {k: list(v) for k, v in self.unlocked.items()},
                "next_id": self.next_id, "name_i": self.name_i,
                "owner": self.owner, "tease": self.tease,
                "fortune_salt": self.fortune_salt, "fortune_seen": self.fortune_seen,
                "offwork": self.offwork, "offwork_done": self.offwork_done,
                "met_on": self.met_on, "nest": self.nest, "album": list(self.album), "trips": self.trips,
                "life": self.life}


# ── 建立/命名 ─────────────────────────────────────────────────────────

def _next_name(state: PetState) -> str:
    names = catalog.NAMES
    used = {p.name for p in state.pets} | {p.name for p in state.family}
    for _ in range(len(names)):
        name = names[state.name_i % len(names)]
        state.name_i += 1
        if name not in used:
            return name
    name = f"{names[state.name_i % len(names)]}{state.name_i}"
    state.name_i += 1
    return name


def egg_lineage(state: PetState, today: date, rng: random.Random) -> str:
    """新蛋的品種血統：節日蛋(節日前一週起，一半機率)> 彩虹蛋（收集 12 種後一次）> 旅行、朋友、季節蛋 > 稀有蛋 1/12 > 普通蛋。"""
    fest = festivals.egg_festival(today, rng)
    if fest:
        return fest
    if (len(state.unlocked.get("varieties", [])) >= 12
            and not state.stats.get("rainbow_given")):
        state.stats["rainbow_given"] = True
        return "rainbow"
    if special := goals.special_egg(state, today, rng):
        return special
    pool = catalog.RARE_POOL if rng.random() < 1 / 12 else catalog.COMMON_POOL
    kind = rng.choice(pool)
    return rng.choice(pool) if state.pets and kind in goals.seen(state) else kind        # 有過的顏色再抽一次，比較容易遇到新的


def new_egg(state: PetState, today: date, rng: random.Random) -> Pet:
    p = Pet(id=state.next_id, name=_next_name(state), variety=egg_lineage(state, today, rng),
            laid_on=today.isoformat())
    state.next_id += 1
    return p


def new_state(today: date, rng: random.Random) -> PetState:
    """第一次開啟寵物模式：送一顆蛋。"""
    st = PetState(met_on=today.isoformat())
    st.fortune_salt = fortune_mod.new_salt(rng)
    st.pets.append(new_egg(st, today, rng))
    check_unlocks(st, today)
    return st


# ── 長大 ──────────────────────────────────────────────────────────────

def decide_adult(p: Pet, have: Callable[[str], bool] = lambda _variety: False, today: Optional[date] = None) -> str:
    """若蟲長成成蟲時決定品種：固定血統 > 照顧方式（`goals.CARE`）> 原本血統。

    少見的照顧方式先看：每天摸三次就滿 30 下，以前排第一，幾乎每一隻都變草莓蟎。
    還沒收過的優先；已經收過的（`have`）要再多陪一點才會再出現，不然就長成蛋本來的顏色。
    """
    if p.variety in catalog.FIXED_LINEAGES:
        return p.variety
    return goals.grown_into(p, have, today or date.min) or p.variety


def _grow(state: PetState, p: Pet, today: date, rng: random.Random) -> list:
    ev: list = []
    if p.stage >= catalog.ADULT:
        p.adult_meals = min(p.adult_meals + 1, catalog.LAY_EVERY)
        if p.adult_meals >= catalog.LAY_EVERY and not family_full(state):
            p.adult_meals = 0
            egg = new_egg(state, today, rng)
            egg.kin = kin.volunteers(state, p)
            state.stats["eggs_laid"] = state.stats.get("eggs_laid", 0) + 1
            if len(state.pets) < catalog.MAX_ON_SCREEN:
                state.pets.append(egg)
                ev.append(Event("egg", p.id, "生了一顆蛋！", egg.variety))
            else:
                state.family.append(egg)
                ev.append(Event("egg", p.id, "新的蛋送去毛囊家族了", egg.variety))
        return ev
    p.growth += 1
    if p.growth < catalog.STAGES[p.stage].need:
        return ev
    p.growth = 0
    p.stage += 1
    state.unlock("stages", p.stage)
    if p.stage == 1:
        p.hatched_on = today.isoformat()
        kin.settle(state, p)
        like = next((f"{text}像{who}" for text, who in kin.likeness(state, p) if who), "")      # 先說一樣，其他的寫在小檔案
        ev.append(Event("evolve", p.id, f"孵出來了！{like}" if like else "孵出來了！", "1"))
    elif p.stage == catalog.ADULT:
        p.variety = decide_adult(p, lambda variety: state.has("varieties", variety), today)
        state.unlock("varieties", p.variety)
        state.stats["adults_raised"] = state.stats.get("adults_raised", 0) + 1
        name = catalog.VARIETY_BY_ID[p.variety].name
        ev.append(Event("adult", p.id, f"長成{name}了！", p.variety))
    else:
        ev.append(Event("evolve", p.id, f"長大了！變成{catalog.STAGES[p.stage].name}", str(p.stage)))
    return ev


# ── 三餐 ──────────────────────────────────────────────────────────────

def _miss(state: PetState, slot: int) -> list:
    state.meals.setdefault("done", []).append(slot)
    ev = []
    for p in state.pets:
        if p.stage > 0:
            p.hungry = True
            p.care["missed"] = p.care.get("missed", 0) + 1
            ev.append(Event("hungry", p.id, "肚子好餓…", SLOT_LABEL.get(slot, "")))
    return ev


def _close_day(state: PetState) -> list:
    m = state.meals
    ev: list = []
    for s in sorted(set(m.get("seen", []))):
        if s not in m.get("fed", []) and s not in m.get("done", []):
            ev.extend(_miss(state, s))
    return ev


def tick_meals(state: PetState, now: datetime, evidence: set) -> list:
    """依門診燈號更新今天的三餐;已經過去、真的有門診卻沒餵的那一節 → 肚子餓。"""
    today = now.date().isoformat()
    ev: list = []
    if state.meals.get("date") != today:
        if state.meals.get("date"):
            ev.extend(_close_day(state))
        state.meals = {"date": today, "seen": [], "fed": [], "done": [], "snack": []}
    seen = state.meals["seen"]
    for s in sorted(evidence or ()):
        if s in (1, 2, 3) and s not in seen:
            seen.append(s)
    cur = clock_slot(now)
    for s in sorted(seen):
        if s < cur and s not in state.meals["fed"] and s not in state.meals["done"]:
            ev.extend(_miss(state, s))
    return ev


def _by_the_clock(state: PetState, now: datetime) -> bool:
    """沒填診間的電腦看不到開診：平日上班時間早上、下午各一餐。沒餵也不算錯過，所以不會餓。"""
    return state.no_rooms and now.weekday() < 5 and WORK_FROM <= now.time() < WORK_TO


def feed_status(state: PetState, now: datetime) -> tuple:
    """（可不可以餵， 選單上的字）。"""
    cur = clock_slot(now)
    label = SLOT_LABEL[cur]
    today = state.meals.get("date") == now.date().isoformat()
    if not today or cur not in state.meals.get("seen", []):
        if not state.no_rooms:
            return False, f"餵食（{label}開診後才能餵）"
        if not today or not _by_the_clock(state, now):
            return False, f"餵食（平日 {WORK_FROM:%H:%M}～{WORK_TO:%H:%M} 能餵）"
        label = "早上" if cur == 1 else "下午"
    if cur in state.meals.get("fed", []):
        return False, f"餵食（{label}這一餐吃過了）"
    return True, f"餵食（{label}的餐）"


def meal_food(state: PetState, today: date, rng: random.Random) -> str:
    hol = festivals.active_holiday(today)
    if hol:
        return catalog.HOLIDAY_BY_ID[hol].food
    if any(p.hatched_on and festivals.is_anniversary(p.hatched_on, today) for p in state.pets):
        return "cake"
    return "shiny" if rng.random() < .1 else "sebum"


def feed(state: PetState, now: datetime, rng: random.Random, food: Optional[str] = None) -> tuple:
    """餵這一節的餐。回 （食物 id 或 None, 事件）。"""
    ok, why = feed_status(state, now)
    if not ok:
        return None, [Event("info", None, why)]
    today = now.date()
    cur = clock_slot(now)
    state.meals["fed"].append(cur)
    state.meals["done"].append(cur)
    if food not in catalog.FOOD_BY_ID or food in catalog.SNACKS:   # 拖過去的那一份已經決定好是什麼食物
        food = meal_food(state, today, rng)
    st = state.stats
    st["meals_total"] = st.get("meals_total", 0) + 1
    if st.get("last_fed_day") != today.isoformat():
        st["fed_days"] = st.get("fed_days", 0) + 1
        st["last_fed_day"] = today.isoformat()
    ev: list = [Event("fed", None, catalog.FOOD_BY_ID[food].name, food)]
    if state.unlock("foods", food):
        ev.append(Event("unlock", None, f"圖鑑新增：{catalog.FOOD_BY_ID[food].name}", "food"))
    key = SLOT_KEY[cur]
    for p in list(state.pets):          # 快照：這一餐生的蛋不會在同一餐被餵
        p.hungry = False
        p.care[key] = p.care.get(key, 0) + 1
        ev.extend(add_bond(p, "meal", today))
        ev.extend(_grow(state, p, today, rng))
    ev.extend(check_unlocks(state, today))
    return food, ev


def snack_status(state: PetState, now: datetime) -> tuple:
    """（可不可以給點心， 選單上的字）。這一節有正餐 → 不顯示點心（字是空的）。

    使用者 2026-12-04:在家、休診時也能互動 —— 每一節一份點心，只加親密度，不會長大，
    也不影響肚子餓與三餐規則。"""
    cur = clock_slot(now)
    label = SLOT_LABEL[cur]
    m = state.meals if state.meals.get("date") == now.date().isoformat() else {}
    if cur in m.get("seen", []) or m and _by_the_clock(state, now):
        return False, ""
    if cur in m.get("snack", []):
        return False, f"點心（{label}吃過了）"
    return True, f"給點心：{catalog.FOOD_BY_ID[quirks.served(now, cur)].name}（只加親密度，不會長大）"


def give_snack(state: PetState, now: datetime) -> tuple:
    """給這一節的點心。回 （是否給了， 事件）。"""
    ev = tick_meals(state, now, set())          # 換日時先結算前一天
    ok, why = snack_status(state, now)
    if not ok:
        return False, ev + ([Event("info", None, why)] if why else [])
    state.meals.setdefault("snack", []).append(clock_slot(now))
    state.stats["snacks_total"] = state.stats.get("snacks_total", 0) + 1
    today = now.date()
    food = quirks.served(now, clock_slot(now))
    ev.append(Event("snack", None, catalog.FOOD_BY_ID[food].name, food))
    for p in list(state.pets):
        ev.extend(add_bond(p, "snack", today))
    return True, ev


# ── 互動 ──────────────────────────────────────────────────────────────

# 親密度:吃飯 +3;摸摸 +1(每天最多算 8 次);跳舞 +2(每天最多算 5 次)。
# 有每日上限,是為了「放鬆」而不是比誰點得多。
# 點心 +1(每節一份);丟球抓到 +1(每天最多 5 次);小遊戲贏了 +1(每天最多 3 次)。
BOND_GAIN = {"meal": 3, "pat": 1, "dance": 2, "snack": 1, "play": 1, "game": 1}
BOND_DAILY_CAP = {"pat": 8, "dance": 5, "play": 5, "game": 3}
DAILY_KEYS = ("pat", "dance", "play", "game")
_CARE_OF = {"play": "plays", "game": "games", "snack": "snacks"}      # 長成哪一種要看的


def add_bond(p: Pet, kind: str, today: date) -> list:
    day = today.isoformat()
    if p.daily.get("day") != day:
        p.daily = {"day": day, **{k: 0 for k in (*DAILY_KEYS, "liked")}}
    kind_of = nature.BY_ID[p.nature]
    liked = kind_of.likes == kind and p.stage > 0
    cap = BOND_DAILY_CAP.get(kind)
    if cap is not None:
        if p.daily.get(kind, 0) >= cap:
            return []
        p.daily[kind] = p.daily.get(kind, 0) + 1
    if kind in _CARE_OF:                                         # 每天算到上限為止，和親密度一樣
        p.care[_CARE_OF[kind]] = p.care.get(_CARE_OF[kind], 0) + 1
    before = talk.bond_level(p.bond)
    p.bond += BOND_GAIN.get(kind, 0) + liked
    after = talk.bond_level(p.bond)
    if after > before:
        return [Event("bond", p.id, f"親密度升到 Lv{after}！{talk.hearts(p.bond)}", str(after))]
    if liked and not p.daily.get("liked"):                       # 每天第一次說一句就好
        p.daily["liked"] = 1
        return [Event("liked", p.id, kind_of.glad_on(today))]
    return []


def record_pat(state: PetState, p: Pet, today: date) -> list:
    p.care["pats"] = p.care.get("pats", 0) + 1
    state.stats["pats_total"] = state.stats.get("pats_total", 0) + 1
    return add_bond(p, "pat", today) + check_unlocks(state, today)


def record_dance(state: PetState, p: Pet, today: date) -> list:
    p.care["dances"] = p.care.get("dances", 0) + 1
    state.stats["dances_total"] = state.stats.get("dances_total", 0) + 1
    return add_bond(p, "dance", today) + check_unlocks(state, today)


def record_play(state: PetState, p: Pet, today: date) -> list:
    """丟球被牠抓到。"""
    state.stats["plays_total"] = state.stats.get("plays_total", 0) + 1
    return add_bond(p, "play", today)


GOMOKU_UNLOCK_LEVELS = frozenset({"normal", "hard"})


def record_game(state: PetState, kind: str, today: date, *, counted: bool, level: str = "") -> list:
    """休閒模式的小遊戲贏了(使用者 2026-12-04:跟小遊戲連動)。counted = 沒用提示、有列入紀錄;
    只有 counted 才算解鎖條件。畫面上每一隻都加一點親密度(每天最多 3 次)。"""
    st = state.stats
    st["games_won"] = st.get("games_won", 0) + 1
    if counted and kind == "minesweeper":
        st["mine_wins"] = st.get("mine_wins", 0) + 1
    if counted and kind == "gomoku" and level in GOMOKU_UNLOCK_LEVELS:
        st["gomoku_wins"] = st.get("gomoku_wins", 0) + 1
    ev: list = []
    for p in list(state.pets):
        ev.extend(add_bond(p, "game", today))
    return ev + check_unlocks(state, today)


OWNER_MAX = 6


def set_owner(state: PetState, owner: str) -> bool:
    owner = " ".join(str(owner or "").split())[:OWNER_MAX]
    if not owner:
        return False
    state.owner = owner
    return True


def rename(p: Pet, name: str) -> bool:
    name = " ".join(str(name or "").split())[:NAME_MAX]
    if not name:
        return False
    p.name = name
    return True


def set_outfit(state: PetState, p: Pet, slot: str, item_id: str) -> bool:
    """穿/脫一件。只能穿已解鎖、而且是那個欄位的東西;蛋只能戴帽子。"""
    if slot not in catalog.SLOT_NAMES:
        return False
    if item_id:
        item = catalog.ITEM_BY_ID.get(item_id)
        if item is None or item.slot != slot or not state.has("items", item_id):
            return False
        if p.stage == 0 and slot != "hat":
            return False
    p.outfit[slot] = item_id
    return True


def effective_outfit(state: PetState, p: Pet, today: date) -> dict:
    """畫面上實際穿的：自己選的 + 節日當天沒戴的欄位自動補節日服裝。"""
    o = {k: (v if v and state.has("items", v) else "") for k, v in p.outfit.items()}
    hol = festivals.active_holiday(today)
    if hol:
        h = catalog.HOLIDAY_BY_ID[hol]
        if not o.get("hat"):
            o["hat"] = h.hat
        if p.stage > 0 and h.cloth and not o.get("cloth"):
            o["cloth"] = h.cloth
        if p.stage > 0 and h.feet and not o.get("feet"):
            o["feet"] = h.feet
    elif p.hatched_on and festivals.is_anniversary(p.hatched_on, today) and not o.get("hat"):
        o["hat"] = "party"
    if p.stage == 0:
        o["cloth"] = o["feet"] = o["acc"] = o["back"] = ""
    return o


# ── 毛囊家族 ──────────────────────────────────────────────────────────

def family_full(state: PetState) -> bool:
    """畫面和家族都滿了：先不生蛋。"""
    return len(state.pets) >= catalog.MAX_ON_SCREEN and len(state.family) >= FAMILY_MAX


def waiting_egg(state: PetState) -> Optional[int]:
    """家族裡可以換出來養的那顆蛋（第幾個）：還沒收集到的品種優先，再來是最新的。"""
    eggs = [n for n, p in enumerate(state.family) if p.stage == 0]
    return max(eggs, key=lambda n: (not state.has("varieties", state.family[n].variety), n), default=None)


def swap_egg(state: PetState, pet_id: int) -> Optional[Pet]:
    """這一隻回毛囊休息，換那顆蛋出來養；回傳那顆蛋。"""
    n = waiting_egg(state)
    if n is None:
        return None
    egg = state.family[n]
    return egg if bring_out(state, n, pet_id) else None


def send_to_family(state: PetState, pet_id: int) -> bool:
    """送回毛囊休息。畫面上至少留一隻。"""
    p = state.pet(pet_id)
    if p is None or len(state.pets) <= 1:
        return False
    state.pets.remove(p)
    p.hungry = False
    state.family.append(p)
    return True


def bring_out(state: PetState, family_index: int, swap_pet_id: Optional[int] = None) -> bool:
    """從毛囊家族帶出來;畫面滿 3 隻時要指定換回去的那一隻。"""
    if not 0 <= family_index < len(state.family):
        return False
    if len(state.pets) >= catalog.MAX_ON_SCREEN:
        out = state.pet(swap_pet_id) if swap_pet_id is not None else None
        if out is None:
            return False
        state.pets.remove(out)
        out.hungry = False
        p = state.family.pop(family_index)
        state.family.append(out)
    else:
        p = state.family.pop(family_index)
    state.pets.append(p)
    return True


# ── 解鎖 ──────────────────────────────────────────────────────────────

def _unlock_rules(state: PetState, today: date) -> list:
    rules = [
        ("mask", True),
        *((name, count(state, today) >= need) for name, (count, need) in goals.ITEMS.items()),
        ("beanie", festivals.is_winter(today)), ("scarf", festivals.is_winter(today)), ("frog", goals.rainy(today)),
        ("laurel", state.wins.get("feats", 0) >= GIFTS["laurel"][0]), ("champion", state.wins.get("feats", 0) >= GIFTS["champion"][0]),
        ("party", any(p.hatched_on and festivals.is_anniversary(p.hatched_on, today)
                      for p in state.pets + state.family)),
    ]
    hol = festivals.active_holiday(today)
    if hol:
        h = catalog.HOLIDAY_BY_ID[hol]
        rules += [(h.hat, True)] + [(x, True) for x in (h.cloth, h.feet) if x]
    return [k for k, ok in rules if ok]


def check_unlocks(state: PetState, today: date) -> list:
    ev = []
    for key in _unlock_rules(state, today):
        if state.unlock("items", key):
            ev.append(Event("unlock", None, f"衣櫃新增：{catalog.ITEM_BY_ID[key].name}", key))
    for kind, thing in nest.earned(state, today):
        if state.unlock(kind, thing.id):
            ev.append(Event("unlock", None, f"小窩新增：{thing.name}", thing.id))
    return ev


def dex_progress(state: PetState) -> tuple:
    """（已收集， 全部）——品種 + 服裝 + 食物。"""
    total = len(catalog.VARIETIES) + len(catalog.ALL_ITEMS) + len(catalog.FOODS)
    have = (len(state.unlocked.get("varieties", [])) + len(state.unlocked.get("items", []))
            + len(state.unlocked.get("foods", [])))
    return have, total


# ── 存讀檔 ────────────────────────────────────────────────────────────

def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def _list(v) -> list:
    return v if isinstance(v, list) else []


def _known(v, table) -> list:
    """清單裡還認得的代號。"""
    return [x for x in _list(v) if isinstance(x, str) and x in table]


def _int(v, default=0, lo=0, hi=10 ** 9) -> int:
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError, OverflowError):
        return default


def _pet_from(d, shared: Optional[dict] = None) -> Optional[Pet]:
    """`shared`：以前全家共用的招式；還沒有自己那一份的照抄。"""
    if not isinstance(d, dict):
        return None
    try:
        variety = str(d.get("variety", "cream"))
        if variety not in catalog.VARIETY_BY_ID:
            variety = "cream"
        outfit_raw = _dict(d.get("outfit"))
        outfit = {k: (str(outfit_raw.get(k) or "") if str(outfit_raw.get(k) or "") in catalog.ITEM_BY_ID
                      else "") for k in catalog.SLOT_NAMES}
        care_raw = _dict(d.get("care"))
        care = {k: _int(care_raw.get(k)) for k in CARE_KEYS}
        name = " ".join(str(d.get("name") or "").split())[:NAME_MAX] or "小蟎"
        return Pet(id=_int(d.get("id"), 0), name=name,
                   stage=_int(d.get("stage"), 0, 0, catalog.ADULT), variety=variety,
                   growth=_int(d.get("growth")), adult_meals=_int(d.get("adult_meals")),
                   hungry=bool(d.get("hungry", False)), outfit=outfit, care=care,
                   laid_on=str(d.get("laid_on") or ""), hatched_on=str(d.get("hatched_on") or ""),
                   bond=_int(d.get("bond")), nature=str(d.get("nature") or ""), mark=str(d.get("mark") or ""), found=quirks.clean(d.get("found")), kin=kin.clean(d.get("kin"), _int(d.get("id"), 0)),
                   tricks=tricks.clean(d["tricks"]) if "tricks" in d else dict(shared or {}) if _int(d.get("stage")) else {},
                   daily={"day": str(_dict(d.get("daily")).get("day") or ""),
                          **{k: _int(_dict(d.get("daily")).get(k)) for k in (*DAILY_KEYS, "liked")}})
    except Exception:  # noqa: BLE001
        logging.debug("[桌面寵物] 略過壞掉的寵物資料", exc_info=True)
        return None


def _day(value) -> str:
    """看得懂的日期才用。"""
    try:
        return date.fromisoformat(str(value or "")[:10]).isoformat()
    except ValueError:
        return ""


def state_from_dict(d, today: date, rng: random.Random) -> PetState:
    """讀檔正規化。壞欄位用預設值;一隻都沒有就送一顆新蛋。"""
    if not isinstance(d, dict):
        return new_state(today, rng)
    st = PetState()
    st.enabled = bool(d.get("enabled", False))
    st.hidden = bool(d.get("hidden", False))
    st.scale = 4 if _int(d.get("scale"), 3) == 4 else 3
    shared = tricks.clean(_dict(_dict(d.get("life")).get("play")).get("tricks"))
    pets = [p for p in (_pet_from(x, shared) for x in _list(d.get("pets"))) if p is not None]
    fam = [p for p in (_pet_from(x, shared) for x in _list(d.get("family"))) if p is not None]
    st.pets = pets[:catalog.MAX_ON_SCREEN]
    st.family = pets[catalog.MAX_ON_SCREEN:] + fam
    m = _dict(d.get("meals"))
    st.meals = {"date": str(m.get("date") or ""),
                **{k: sorted({_int(x) for x in _list(m.get(k)) if _int(x) in (1, 2, 3)})
                   for k in ("seen", "fed", "done", "snack")}}
    s = _dict(d.get("stats"))
    for k in ("meals_total", "pats_total", "dances_total", "adults_raised", "eggs_laid",
              "snacks_total", "games_won", "mine_wins", "gomoku_wins", "plays_total"):
        st.stats[k] = _int(s.get(k))
    st.stats["fed_days"] = _int(s.get("fed_days", s.get("streak")))         # 舊版記的是連續幾天
    st.stats["last_fed_day"] = str(s.get("last_fed_day") or "")
    st.stats["rainbow_given"] = bool(s.get("rainbow_given", False))
    u = _dict(d.get("unlocked"))
    st.unlocked = {
        "varieties": _known(u.get("varieties"), catalog.VARIETY_BY_ID),
        "items": _known(u.get("items"), catalog.ITEM_BY_ID),
        "foods": [x for x in _known(u.get("foods"), catalog.FOOD_BY_ID) if x not in catalog.SNACKS],
        "stages": [x for x in _list(u.get("stages")) if isinstance(x, int) and 0 <= x <= catalog.ADULT],
        "furniture": _known(u.get("furniture"), furniture.BY_ID),
        "walls": _known(u.get("walls"), furniture.WALL_BY_ID),
    }
    for k, v in (("items", "mask"), ("stages", 0)):
        if v not in st.unlocked[k]:
            st.unlocked[k].append(v)
    ids = [p.id for p in st.pets + st.family]
    st.next_id = max([_int(d.get("next_id"), 1, 1)] + [i + 1 for i in ids])
    # id 重複或 0 → 重新編號（id 只在本機用來對應視窗）
    seen_ids: set = set()
    for p in st.pets + st.family:
        if p.id <= 0 or p.id in seen_ids:
            p.id = st.next_id
            st.next_id += 1
        seen_ids.add(p.id)
    st.name_i = _int(d.get("name_i"))
    st.owner = " ".join(str(d.get("owner") or "").split())[:OWNER_MAX] or "醫師"
    st.tease = bool(d.get("tease", True))
    st.fortune_salt = _int(d.get("fortune_salt")) or fortune_mod.new_salt(rng)
    st.fortune_seen = str(d.get("fortune_seen") or "")[:12]
    st.offwork = offwork_mod.normalize(d["offwork"]) if "offwork" in d else offwork_mod.DEFAULT
    st.offwork_done = str(d.get("offwork_done") or "")[:10]
    st.met_on = _day(d.get("met_on")) or min(filter(None, (_day(p.laid_on) for p in st.pets + st.family)), default=today.isoformat())
    if not st.pets:
        if st.family:
            st.pets.append(st.family.pop(0))
        else:
            st.pets.append(new_egg(st, today, rng))
    st.album = album.clean(d.get("album"))                      # 有照片才有相框，要在 check_unlocks 前面
    st.trips = trips.clean(d.get("trips"))
    st.life = life.clean(d.get("life"))
    check_unlocks(st, today)
    st.nest = nest.clean(d.get("nest"), st)
    return st
