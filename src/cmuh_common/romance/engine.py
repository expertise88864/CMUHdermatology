# -*- coding: utf-8 -*-
"""戀愛養成遊戲的引擎(純邏輯,不碰 Tk;可單元測試)。

Story 依 script.CHAPTERS 一步一步走:自動處理 bg/label/goto/if/set,停在需要玩家的節點
(台詞、旁白、章節標題、選項、問答、結局)。存檔是單純的 dict(見 to_dict / from_dict),
存在各電腦的 settings/romance_save.json;已看過的結局另外記,開新遊戲也不會清掉。
"""
from __future__ import annotations

import logging
import zlib
from dataclasses import dataclass, field
from typing import Optional

from . import script, script_bai, script_bl, script_cheng, script_long_bai, script_long_lin, script_long_zhu, script_ning, script_qiao, script_s2, script_shen, script_wen

# 路線(使用者 2026-12-08 新增陸星野篇;2026-12-09 依交付的立繪再加四條)。id → 劇本模組;
# 結局 id 在所有路線之間不重複。模組可設 FIXED_ME／FIXED_LI(固定的主角／對象性別)與 LEAD(主角色 id)。
SAVE_REV = 2                                    # 存檔格式版本;沒有這欄的是 2026-12-04 第一版
# 使用者 2026-12-09 第二季:新遊戲一律走 script_s2 的連續十二章(存檔槽見 slots.py);其他八條收進「舊版故事」。
SEASON2 = "s2"
LONG_BAI, LONG_ZHU, LONG_LIN = "long_bai", "long_zhu", "long_lin"     # 長篇（使用者 2026-12-27：少數人寫深），各有自己的存檔
LONG_ROUTES = (LONG_BAI, LONG_ZHU, LONG_LIN)          # 順序就是存檔格的順序，新的只能加在最後
ROUTES = {SEASON2: script_s2, LONG_BAI: script_long_bai, LONG_ZHU: script_long_zhu, LONG_LIN: script_long_lin,
          "gu": script, "lu": script_bl, "shen": script_shen, "qiao": script_qiao, "wen": script_wen,
          "ning": script_ning, "bai": script_bai, "cheng": script_cheng}
ROUTE_NAMES = {rid: getattr(m, "ROUTE_NAME", "顧言澈／顧言汐篇") for rid, m in ROUTES.items()}
LEGACY_ROUTES = {rid: m for rid, m in ROUTES.items() if rid not in (SEASON2, *LONG_ROUTES)}     # 舊版故事的選線畫面只列這些
ALL_ENDINGS: dict = {}
for _mod in ROUTES.values():
    ALL_ENDINGS.update(_mod.ENDING_BY_ID)
ALL_ENDING_COUNT = len(ALL_ENDINGS)
# 劇本裡用到的演出圖 id(台詞/旁白最後的 {"cg": id});存檔只接受這些
_ALL_NODES = [n for _mod in ROUTES.values() for _ch in _mod.CHAPTERS for n in _ch]
_ALL_NODES += [n for _e in ALL_ENDINGS.values() for n in _e.get("after", [])]     # 後日談也有演出圖
CG_IDS = {n[-1]["cg"] for n in _ALL_NODES if n[0] in ("n", "s") and isinstance(n[-1], dict) and n[-1].get("cg")}


def line_id(node: tuple) -> int:
    """一句話的編號，快進用它認得「這句讀過了」。用原文算，不用位置：劇本改版以後，沒改的句子還是讀過的。"""
    text = node[3] if node[0] == "s" else node[1]
    return zlib.crc32(f"{node[1] if node[0] == 's' else node[0]}|{text}".encode())


GENDERS = ("f", "m")
# 文字速度(每秒幾個字;0 = 一次全部顯示)。使用者 2026-12-09:介面與手感
SPEEDS = {"slow": 22, "normal": 45, "fast": 95, "instant": 0}
SKIPS = {"read": "只跳讀過的", "all": "全部都跳"}          # 快進跳哪些；沒選過是第一個
SPEED_NAMES = {"slow": "慢", "normal": "普通", "fast": "快", "instant": "瞬間"}
NAME_MAX = 8
LOG_MAX = 120
QUIZ_LOG_PREFIX = "【小問答】"


@dataclass
class Profile:
    name: str = "小芸"
    me: str = "f"           # 主角性別
    li: str = "m"           # 對方性別
    route: str = "gu"       # 路線(ROUTES);BL 線兩個人都固定是男生

    def __post_init__(self) -> None:
        if self.route not in ROUTES:
            self.route = "gu"
        if self.me not in GENDERS:
            self.me = "f"
        mod = ROUTES[self.route]
        self.me = getattr(mod, "FIXED_ME", None) or self.me
        self.li = getattr(mod, "FIXED_LI", None) or self.li

    def tokens(self) -> dict:
        return {
            "name": self.name,
            "lu": "陸星野",
            "gu": "顧言澈" if self.li == "m" else "顧言汐",
            "ta": "他" if self.li == "m" else "她",
            "me_ta": "他" if self.me == "m" else "她",
            "jr": "學弟" if self.me == "m" else "學妹",
            "sr": "學長" if self.me == "m" else "學姊",
            "looks": "好帥" if self.me == "m" else "好漂亮",
        }


class _Safe(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def fmt(text: str, profile: Profile) -> str:
    return str(text).format_map(_Safe(profile.tokens()))


def clean_name(name: str) -> str:
    return " ".join(str(name or "").split())[:NAME_MAX]


# ── 條件 / 效果 ──
def _as_list(v) -> list:
    if v is None:
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def check(cond: Optional[dict], stats: dict, flags: set) -> bool:
    if not cond:
        return True
    for k, v in cond.items():
        if k == "any":
            if not any(check(c, stats, flags) for c in v):
                return False
        elif k == "flag":
            if not all(f in flags for f in _as_list(v)):
                return False
        elif k == "noflag":
            if any(f in flags for f in _as_list(v)):
                return False
        elif stats.get(k, 0) < v:
            return False
    return True


def ending_for(stats: dict, flags: set, mod=script) -> dict:
    for e in mod.ENDINGS:
        if check(e["need"], stats, flags):
            return e
    return mod.ENDINGS[-1]


@dataclass
class View:
    """畫面要顯示的東西。kind:title / say / choice / quiz / quiz_result / ending。"""
    kind: str
    speaker: str = ""        # 角色 id("" = 旁白)
    expr: str = "normal"
    text: str = ""
    options: list = field(default_factory=list)   # choice:[(原始序號, 文字)];quiz:[文字]
    bg: str = ""
    ending: Optional[dict] = None
    correct: Optional[bool] = None
    after: bool = False      # 結局畫面:有沒有還沒看的後日談
    cg: str = ""             # 劇情演出圖 id(見 cg_pack;"" = 沒有)


class Story:
    def __init__(self, profile: Optional[Profile] = None) -> None:
        self.profile = profile or Profile()
        self.mod = ROUTES[self.profile.route]
        self.ch = 0
        self.pos = 0
        self.stats = dict(self.mod.START_STATS)
        self.flags: set = set()
        self.bg = ""
        self.log: list = []
        self.quiz_result: Optional[dict] = None     # 剛答完的題目(先秀解說再往下)
        self.ending: Optional[str] = None
        self.epilogue: Optional[str] = None          # 正在播哪個結局的後日談(使用者 2026-12-08:後續銜接)
        self.epilogue_done: set = set()
        self.cg = ""                                 # 目前的演出圖(使用者 2026-12-09 交付)
        #: 每一章開頭時的樣子（累積與旗標），可以回到那一章重讀、改選
        self.marks: dict = {0: (dict(self.stats), frozenset())}
        self.unmarked = False                        # 從沒有記這些的舊存檔讀進來的

    # ── 走劇本 ──
    def _nodes(self) -> list:
        if self.epilogue is not None:
            return ALL_ENDINGS[self.epilogue].get("after", [])
        return self.mod.CHAPTERS[self.ch]

    def has_epilogue(self) -> bool:
        return (self.ending is not None and self.epilogue is None and self.ending not in self.epilogue_done
                and bool(ALL_ENDINGS[self.ending].get("after")))

    def start_epilogue(self) -> bool:
        """結局後的後日談:沒有選項,播完回到結局畫面。"""
        if not self.has_epilogue():
            return False
        self.epilogue, self.pos = self.ending, 0
        self.cg = ""
        return True

    def go_to(self, ch: int) -> bool:
        """回到讀過的某一章開頭，當時的選擇都還在；後面讀過的章也留著，可以再跳回去。"""
        if ch not in self.marks:
            return False
        stats, flags = self.marks[ch]
        self.stats, self.flags = dict(stats), set(flags)
        self.ch, self.pos, self.bg, self.cg = ch, 0, "", ""
        self.quiz_result = self.ending = self.epilogue = None
        self.epilogue_done = set()
        self._remember(f"（回到{self.chapter_title()}）")
        return True

    def node(self) -> Optional[tuple]:
        """現在停在哪一個節點；結局、小問答解說時是 None。"""
        if self.quiz_result is not None or (self.ending is not None and self.epilogue is None):
            return None
        nodes = self._nodes()
        return nodes[self.pos] if self.pos < len(nodes) else None

    def _jump(self, label: str) -> None:
        for i, node in enumerate(self._nodes()):
            if node[0] == "label" and node[1] == label:
                self.pos = i + 1
                return
        raise KeyError(f"第 {self.ch + 1} 章找不到 label:{label}")

    def apply(self, fx: Optional[dict]) -> None:
        for k, v in (fx or {}).items():
            if k == "flag":
                self.flags.update(_as_list(v))
            elif k in self.stats:
                self.stats[k] = max(0, self.stats[k] + int(v))

    def _settle(self) -> None:
        """跳過不用玩家操作的節點,停在要顯示的那一個。"""
        for _ in range(10_000):
            if (self.ending is not None and self.epilogue is None) or self.quiz_result is not None:
                return
            nodes = self._nodes()
            if self.epilogue is not None and self.pos >= len(nodes):   # 後日談播完:回到結局畫面
                self.epilogue_done.add(self.epilogue)
                self.epilogue, self.cg = None, ""
                return
            if self.pos >= len(nodes):            # 章節結束 → 下一章
                if self.ch + 1 >= len(self.mod.CHAPTERS):
                    self._finish()
                    return
                self.ch, self.pos, self.cg = self.ch + 1, 0, ""
                self.marks[self.ch] = (dict(self.stats), frozenset(self.flags))
                continue
            node = nodes[self.pos]
            kind = node[0]
            if kind == "bg":
                self.bg, self.cg = node[1], ""
            elif kind == "label":
                pass
            elif kind == "goto":
                self._jump(node[1])
                continue
            elif kind == "if":
                if check(node[1], self.stats, self.flags):
                    self._jump(node[2])
                    continue
            elif kind == "set":
                self.apply(node[1])
            elif kind == "lean":
                self._lean(int(node[1]), int(node[2]))
            elif kind == "quiz" and not script.QUIZZES_APPROVED:
                pass                                   # 題目還沒核可:跳過(劇情照走)
            elif kind == "ending":
                self._finish()
                return
            else:
                self._mark_cg(node)
                return
            self.pos += 1
        raise RuntimeError("劇本出現無限迴圈")

    def _lean(self, need: int, cap: int) -> None:
        """第二季第 9 章:從回應推估心意——心動值最高、且至少 need 的人標上 lean_<人>;
        同分的最多 cap 位(同分時較晚認識的優先,畫面上的選項才放得下);沒有人到門檻就標 lean_none。
        每次重算(重複經過結果一樣)。"""
        people = tuple(getattr(self.mod, "PEOPLE", ()))
        self.flags.difference_update({"lean_none"} | {f"lean_{p}" for p in people})
        top = max((self.stats.get(p, 0) for p in people), default=0)
        if top < need:
            self.flags.add("lean_none")
            return
        tied = [p for p in reversed(people) if self.stats.get(p, 0) == top]
        self.flags.update(f"lean_{p}" for p in tied[:max(1, cap)])

    def _mark_cg(self, node: tuple) -> None:
        """停在這個節點時的演出圖:台詞/旁白最後的 {"cg": id} 從這句開始顯示({"cg": ""} 收起);
        標題卡、選項、問答一律收起(換背景、換章、結局也會收起)。重複呼叫結果一樣。"""
        if node[0] in ("n", "s"):
            meta = node[-1] if isinstance(node[-1], dict) else {}
            if "cg" in meta:                       # "f"：主角是女生時改用的圖（"" 是不放）
                self.cg = str((meta["f"] if self.profile.me == "f" and "f" in meta else meta["cg"]) or "")
        else:
            self.cg = ""

    def _finish(self) -> None:
        self.cg = ""
        self.ending = ending_for(self.stats, self.flags, self.mod)["id"]

    def view(self) -> View:
        self._settle()
        p = self.profile
        if self.ending is not None and self.epilogue is None:
            return View("ending", bg=self.bg, ending=ALL_ENDINGS[self.ending], after=self.has_epilogue())
        if self.quiz_result is not None:
            q = self.quiz_result
            return View("quiz_result", bg=self.bg, correct=q["correct"], text=q["explain"],
                        options=[q["answer_text"]])
        node = self._nodes()[self.pos]
        kind = node[0]
        if kind == "t":
            return View("title", text=node[1], bg=self.bg)
        if kind == "n":
            return View("say", text=fmt(node[1], p), bg=self.bg, cg=self.cg)
        if kind == "s":
            return View("say", speaker=node[1], expr=node[2], text=fmt(node[3], p), bg=self.bg, cg=self.cg)
        if kind == "choice":
            opts = [(i, fmt(o["text"], p)) for i, o in enumerate(node[1])
                    if check(o.get("need"), self.stats, self.flags)]
            return View("choice", options=opts, bg=self.bg)
        if kind == "quiz":
            q = script.QUIZZES[node[1]]
            return View("quiz", text=q["q"], options=list(q["options"]), bg=self.bg)
        raise ValueError(f"不認得的節點:{node!r}")

    def speaker_name(self, speaker: str) -> str:
        if not speaker:
            return ""
        entry = getattr(self.mod, "CAST", {}).get(speaker) or script.CAST.get(speaker, {"name": speaker})
        return fmt(entry["name"], self.profile)

    def chapter_title(self) -> str:
        """存檔槽卡片與上方狀態列用的章名(第二季有 CHAPTER_NAMES;舊路線只有章號)。"""
        names = getattr(self.mod, "CHAPTER_NAMES", None)
        if names and 0 <= self.ch < len(names):
            return f"第 {self.ch + 1} 章　{names[self.ch]}"
        return f"第 {self.ch + 1} 章"

    def _remember(self, text: str) -> None:
        self.log.append(text)
        del self.log[:-LOG_MAX]

    def advance(self) -> None:
        """台詞/旁白/標題/問答解說 → 下一步。選項與問答要用 choose / answer。"""
        v = self.view()
        if v.kind in ("say", "title"):
            name = self.speaker_name(v.speaker)
            self._remember(f"{name}：{v.text}" if name else v.text)
            self.pos += 1
        elif v.kind == "quiz_result":
            self.quiz_result = None
            self.pos += 1

    def choose(self, index: int) -> None:
        """index = 原始選項序號(View.options 裡的第一個值)。不能選的選項不會生效。"""
        v = self.view()
        if v.kind != "choice" or index not in [i for i, _t in v.options]:
            return
        opt = self._nodes()[self.pos][1][index]
        self._remember(f"▶ {fmt(opt['text'], self.profile)}")
        self.apply(opt.get("fx"))
        if opt.get("goto"):
            self._jump(opt["goto"])
        else:
            self.pos += 1

    def answer(self, index: int) -> bool:
        v = self.view()
        if v.kind != "quiz":
            return False
        q = script.QUIZZES[self._nodes()[self.pos][1]]
        ok = index == q["answer"]
        if ok:
            self.apply({"skill": 1, "trust": 1})
        self.quiz_result = {"correct": ok, "explain": q["explain"], "answer_text": q["options"][q["answer"]]}
        self._remember(f"{QUIZ_LOG_PREFIX}{q['q']} → {'答對' if ok else '答錯'}（{q['options'][q['answer']]}）")
        return ok

    # ── 存讀檔 ──
    def to_dict(self) -> dict:
        self._settle()                               # 先停到要顯示的節點,存下的演出圖才跟位置一致
        return {"rev": SAVE_REV, "profile": {"name": self.profile.name, "me": self.profile.me, "li": self.profile.li,
                            "route": self.profile.route},
                "ch": self.ch, "pos": self.pos, "stats": dict(self.stats), "flags": sorted(self.flags),
                "bg": self.bg, "log": list(self.log), "quiz_result": self.quiz_result, "ending": self.ending,
                "cg": self.cg, "srev": getattr(self.mod, "SCRIPT_REV", 1),
                "marks": {str(ch): [stats, sorted(flags)] for ch, (stats, flags) in sorted(self.marks.items())}}

    @classmethod
    def from_dict(cls, d) -> Optional["Story"]:
        """壞掉的存檔回 None(由呼叫端當作沒有存檔)。"""
        if not isinstance(d, dict):
            return None
        try:
            raw = d.get("profile")
            pr: dict = raw if isinstance(raw, dict) else {}
            me, li = str(pr.get("me") or ""), str(pr.get("li") or "")
            route = str(pr.get("route") or "gu")
            prof = Profile(name=clean_name(str(pr.get("name") or "")) or "小芸",
                           me=me if me in GENDERS else "f", li=li if li in GENDERS else "m",
                           route=route if route in ROUTES else "gu")
            s = cls(prof)
            s.ch = int(d.get("ch", 0))
            s.pos = int(d.get("pos", 0))
            if d.get("rev") is None and "route" not in pr:   # 第一版的存檔(沒有 rev 也沒有 route):換算位置
                s.pos = script.legacy_pos(s.ch, s.pos)
            chapters = s.mod.CHAPTERS
            try:
                srev = int(d.get("srev", 1))
            except (TypeError, ValueError):
                srev = 1
            if srev > getattr(s.mod, "SCRIPT_REV", 1):   # 較新版本的劇本存的:讀不懂,不往回改(由呼叫端保留原檔)
                return None
            migrate = getattr(s.mod, "migrate", None) if srev < getattr(s.mod, "SCRIPT_REV", 1) else None
            if migrate is not None:                      # 劇本改版(第二季約會線):先照舊版的章數檢查,再放回範圍內交給 migrate
                old = getattr(s.mod, "OLD_CHAPTER_LENGTHS", {}).get(srev)
                if old is not None and not (0 <= s.ch < len(old) and 0 <= s.pos <= old[s.ch]):
                    return None                          # 舊版也不可能有的位置:壞檔(外審第 1、2 輪:不能蓋掉好的備份)
                remap = getattr(s.mod, "remap_pos", None)
                kept = remap(srev, s.ch, s.pos) if remap is not None else None
                if kept is not None:                     # 這一版只是插了節點:換算位置,原地接著玩(外審第 2 輪)
                    s.pos = kept
                else:
                    s.ch, s.pos = max(0, min(s.ch, len(chapters) - 1)), 0
            if not (0 <= s.ch < len(chapters)) or not (0 <= s.pos <= len(chapters[s.ch])):
                return None
            raw_st = d.get("stats")
            st: dict = raw_st if isinstance(raw_st, dict) else {}
            s.stats = {k: max(0, int(st.get(k, v))) for k, v in s.mod.START_STATS.items()}
            s.flags = {str(f) for f in (d.get("flags") or []) if isinstance(f, str)}
            s.bg = str(d.get("bg") or "")
            cg = d.get("cg")
            s.cg = cg if isinstance(cg, str) and cg in CG_IDS else ""
            s.log = [str(x) for x in (d.get("log") or [])][-LOG_MAX:]
            qr = d.get("quiz_result")
            if isinstance(qr, dict) and {"correct", "explain", "answer_text"} <= set(qr):
                s.quiz_result = {"correct": bool(qr["correct"]), "explain": str(qr["explain"]),
                                 "answer_text": str(qr["answer_text"])}
            if not script.QUIZZES_APPROVED:           # 問答還沒核可:舊存檔裡的題目與解說也不顯示
                s.quiz_result = None
                s.log = [x for x in s.log if not x.startswith(QUIZ_LOG_PREFIX)]
            end = d.get("ending")
            s.ending = end if end in s.mod.ENDING_BY_ID else None
            if migrate is not None:
                migrate(s, srev)
            s.marks, s.unmarked = s._read_marks(d.get("marks"), srev), not isinstance(d.get("marks"), dict)
            s.view()                               # 確認走得下去(劇本改版後的舊存檔)
            return s
        except Exception:  # noqa: BLE001
            logging.debug("[戀愛遊戲] 存檔壞掉,當作沒有", exc_info=True)
            return None


    def _read_marks(self, raw, srev: int) -> dict:
        """存檔裡每一章開頭的樣子；看不懂的那一章就略過。舊存檔沒有這一欄時，由劇本推回能推的（guess_marks）。"""
        out: dict = {0: (dict(self.mod.START_STATS), frozenset())}
        for key, row in (raw.items() if isinstance(raw, dict) else ()):
            try:
                ch, (stats, flags) = int(key), row
                if 0 < ch < len(self.mod.CHAPTERS):
                    out[ch] = ({k: max(0, int(stats.get(k, v))) for k, v in self.mod.START_STATS.items()},
                               frozenset(f for f in flags if isinstance(f, str)))
            except (TypeError, ValueError, AttributeError):
                continue
        guess = getattr(self.mod, "guess_marks", None)
        if not isinstance(raw, dict) and guess is not None and srev == getattr(self.mod, "SCRIPT_REV", 1):
            out.update(guess(self))
        if self.pos == 0 and self.ending is None:
            out[self.ch] = (dict(self.stats), frozenset(self.flags))
        return out


# ── 讀過的句子（快進用）──
def past_lines(story: Story) -> set:
    """2026-12-27 以前的存檔沒有記讀過哪些句子：前面幾章當作都讀過，快進才不會一路停。約會線每個人不同，不算。"""
    done = min(story.ch, getattr(story.mod, "FIRST_DATE_CH", story.ch))
    return {line_id(node) for ch in story.mod.CHAPTERS[:done] for node in ch if node[0] in ("n", "s", "t")}


def load_read(path: str) -> set:
    from ..atomic_io import safe_load_json_ex
    data, _status = safe_load_json_ex(path, None)
    text = data.get("lines") if isinstance(data, dict) else None
    try:
        raw = bytes.fromhex(text) if isinstance(text, str) else b""
    except ValueError:
        raw = b""
    return {int.from_bytes(raw[k:k + 4], "big") for k in range(0, len(raw) - 3, 4)}


def save_read(path: str, lines: set) -> bool:
    """跟磁碟上的合在一起寫；寫不成也不影響進度，最多是下次快進會停在讀過的地方。"""
    lines |= load_read(path)
    return save_file(path, {"rev": 1, "lines": b"".join(n.to_bytes(4, "big") for n in sorted(lines)).hex()})


# ── 存檔檔案(進度 + 看過的結局) ──
def load_file(path: str) -> tuple:
    """回傳 (資料 dict, 可不可以存)。檔案暫時讀不到時不存,以免蓋掉進度。"""
    from ..atomic_io import safe_load_json_ex
    data, status = safe_load_json_ex(path, None)
    if status == "error":
        logging.warning("[戀愛遊戲] 存檔暫時讀不到，本次不存")
        return {"save": None, "endings": []}, False
    data = data if isinstance(data, dict) else {}
    raw = data.get("endings")
    endings = [e for e in (raw if isinstance(raw, list) else []) if isinstance(e, str) and e in ALL_ENDINGS]
    st = data.get("settings")                    # 玩家設定(文字速度);只留認得的值
    speed = st.get("speed") if isinstance(st, dict) else None
    settings = {"speed": speed} if isinstance(speed, str) and speed in SPEEDS else {}   # 外審第 1 輪:[] 之類不可雜湊
    skip = st.get("skip") if isinstance(st, dict) else None
    if isinstance(skip, str) and skip in SKIPS:
        settings["skip"] = skip
    return {"save": data.get("save"), "endings": sorted(set(endings)), "settings": settings}, True


def save_file(path: str, data: dict) -> bool:
    """寫入成功回 True;失敗(被鎖、沒有寫入權)回 False,呼叫端下次再試(外審第 1 輪)。"""
    try:
        from ..atomic_io import atomic_write_json
        atomic_write_json(path, data)
        return True
    except Exception:  # noqa: BLE001
        logging.warning("[戀愛遊戲] 存檔失敗", exc_info=True)
        return False
