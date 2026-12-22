# -*- coding: utf-8 -*-
"""排班資料模型與月曆純計算（設計文件 §5 / §6）。

重點設計（皆為文件定案，勿在此重新發明）：
- 點數：平日 1、週六日 2、平日的國定假日 1。**假日撞週末以週末計 2 點**
  （年度指定表可能含週末日期如清明 4/4(六)，點數仍算週末 2 點）。
- 值班區塊（DutyBlock）：週六+週日必同一人；與週末**相鄰**的國定假日串進
  同一區塊（六日一三連休、五六日皆是），整塊同一人。平日孤立國定假日
  （不鄰週末）是單日，不成塊，由年度指定表指定。
- 跨月邊界：區塊只在本月內建構。月底是週六 → 下月 1 號(週日)由下月求解時
  以「上月最後週末值班人」固定（boundary fix）；月初是週日且上月末是週六
  → 本月 1 號固定為上月人選。色塊連週規則同樣要看上月最後一個週末。
- 週色 key：取該區塊「週六」所在 ISO 週（"2026-W31"）。孤兒週日區塊取該
  週日的 ISO 週（ISO 週一~週日，週日與其前一天週六同週 → 一致）。
"""
from __future__ import annotations

import calendar
import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

# 時段常數（PGY/Clerk 用；R/VS 值班以「日」為單位）
SESSIONS = ("上午", "下午", "晚上")
STUDENT_SESSIONS = ("上午", "下午")

SCHEMA_VERSION = 1


# ─── 人員 ────────────────────────────────────────────────────────────────
@dataclass
class Member:
    """R 或 VS 成員。fixed_weekday 僅 R 使用（0=週一…6=週日；None=無）。

    [2026-11-24 使用者] fixed_weekdays = 複選（兩天以上）的值班星期，【盡量】排他；
    只選一天時仍用 fixed_weekday（硬性，行為不變），兩者不會同時有值。
    存成另一個鍵：尚未更新的電腦讀到清單會壞在 int()，讀不懂新鍵則只是當作沒設。"""
    id: str
    name: str
    level: str = ""                      # R1/R2/R3；VS 留空
    fixed_weekday: Optional[int] = None
    fixed_weekdays: tuple = ()

    @staticmethod
    def from_dict(d: dict) -> "Member":
        fw = d.get("fixed_weekday")
        raw = d.get("fixed_weekdays")
        multi = tuple(sorted({v for v in (raw if isinstance(raw, (list, tuple)) else ())
                              if type(v) is int and 0 <= v <= 4}))
        if len(multi) == 1:
            fw, multi = multi[0], ()
        elif multi:
            fw = None
        return Member(
            id=str(d.get("id", "")),
            name=str(d.get("name", "")),
            level=str(d.get("level", "")),
            fixed_weekday=int(fw) if fw is not None else None,
            fixed_weekdays=multi,
        )

    def to_dict(self) -> dict:
        out: dict = {"id": self.id, "name": self.name, "level": self.level}
        if self.fixed_weekday is not None:
            out["fixed_weekday"] = int(self.fixed_weekday)
        if self.fixed_weekdays:
            out["fixed_weekdays"] = list(self.fixed_weekdays)
        return out


# ─── Clerk 梯次 ───────────────────────────────────────────────────────────
def duplicated_codes(codes) -> list:
    """→ 出現超過一次的代號(依首次出現順序)。空清單＝沒有重複。

    ★名單的成員必須唯一★(外審 2026-08-21 P1-01):日填充器把 list 的每一個
    occurrence 當成一個人 —— `PhotoStep` 選中後只 `remove` 掉一個,於是同一個
    代號還留在池子裡,下一步(治療室/跟診)可以再選到他。結果是一份
    ★物理上不可能執行★的班表(同一人同一時段照光又在治療室),而容量、
    請假、名單三道檢查全部合法 → 0 warning 一路通到定案與匯出。
    """
    seen, dup = set(), []
    for c in (codes or []):
        k = str(c)
        if k in seen and k not in dup:
            dup.append(k)
        seen.add(k)
    return dup


def dedupe_codes(codes) -> list:
    """去重、保序(防禦性正規化用;歷史資料可能已經帶著重複)。"""
    out, seen = [], set()
    for c in (codes or []):
        k = str(c)
        if k not in seen:
            seen.add(k)
            out.append(k)
    return out


#: Clerk 一梯次的長度（天）——★只有這一份定義★：`covers()` 與「整梯已走完」
#:   的判準（`solve_day.clerk_batches_ended_by`，RS-33）都讀它。
CLERK_COURSE_DAYS = 14


@dataclass
class ClerkBatch:
    """Clerk 兩週一梯次（起始必為週一，不綁月份，可跨月）。"""
    id: str
    start_monday: date
    members: list = field(default_factory=list)   # clerk 代號

    def covers(self, d: date) -> bool:
        return (self.start_monday <= d
                < self.start_monday + timedelta(days=CLERK_COURSE_DAYS))

    @staticmethod
    def from_dict(dd: dict) -> "ClerkBatch | None":
        """壞資料回 None（呼叫端略過該梯），不拋例外。

        [2026-07-25 審查] 舊版對缺 start_monday / 壞日期字串直接拋 KeyError/ValueError。
        而多機人工解 JSON 衝突留下壞梯次是【設計內預期】的情況（設定頁 RF-18 就特地
        「略過顯示、不動檔案，讓使用者能開程式自救」）——但同一份資料一進 build_day_input
        就炸，PGY/Clerk 分頁的 refresh() 沒有 try、整個分頁畫不出來，使用者反而更難自救。"""
        # [codex] 合法 JSON 但結構壞掉的情況同樣要擋（多機人工合併後很常見）：
        #   - 整筆是 null / 字串 → dd.get 會拋 AttributeError（不在原本的 except 內）
        #   - "members": "C12"（字串而非陣列）→ 逐字元展開成 ['C','1','2']，
        #     會安靜地產生一份錯誤的 Clerk 名單（比拋例外更糟）
        if not isinstance(dd, dict):
            logging.warning("[roster.model] 梯次項目不是物件，已略過：%r", dd)
            return None
        raw_members = dd.get("members") or []
        if not isinstance(raw_members, (list, tuple)):
            logging.warning("[roster.model] 梯次 members 不是陣列，已略過：%r", dd)
            return None
        try:
            members = [str(x) for x in raw_members]
            # ★歷史資料可能帶著重複★(外審 2026-08-21 P1-01):不可以原樣送進
            #   solver —— 重複的 occurrence 會讓同一位 Clerk 在同一時段被排進
            #   切片室又進診間。這裡是【最後一道】防禦:寫入端已經拒絕,
            #   但外部工具/人工合併留下的舊檔仍可能長這樣。
            dup = duplicated_codes(members)
            if dup:
                logging.warning(
                    "[roster.model] 梯次 %s 的成員有重複代號 %s → 已去重"
                    "(請到設定頁修正該梯次名單)",
                    str(dd.get("id", "")), "、".join(dup))
                members = dedupe_codes(members)
            return ClerkBatch(
                id=str(dd.get("id", "")),
                start_monday=date.fromisoformat(str(dd["start_monday"])),
                members=members)
        except (KeyError, TypeError, ValueError, AttributeError):
            logging.warning("[roster.model] 梯次資料無法解析，已略過：%r", dd)
            return None

    def to_dict(self) -> dict:
        return {"id": self.id, "start_monday": self.start_monday.isoformat(),
                "members": list(self.members)}


def batches_covering(batches: list, year: int, month: int) -> list:
    """回傳與該月任一天重疊的梯次（ClerkBatch 清單）。"""
    days = set(month_dates(year, month))
    return [b for b in batches if any(b.covers(d) for d in days)]


# ─── 參數 ────────────────────────────────────────────────────────────────
@dataclass
class RosterParams:
    """點數與範圍參數（config.json "points" / "duty_range_soft"）。"""
    weekday_point: int = 1
    weekend_point: int = 2
    holiday_point: int = 1        # 平日的國定假日
    duty_min: int = 9             # R 專用軟範圍（VS 不適用）
    duty_max: int = 11
    room_capacity: int = 2

    @staticmethod
    def from_config(cfg: dict) -> "RosterParams":
        pts = cfg.get("points") or {}
        rng = cfg.get("duty_range_soft") or [9, 11]
        return RosterParams(
            weekday_point=int(pts.get("weekday", 1)),
            weekend_point=int(pts.get("weekend", 2)),
            holiday_point=int(pts.get("national_holiday", 1)),
            duty_min=int(rng[0]), duty_max=int(rng[1]),
            room_capacity=int(cfg.get("room_capacity", 2)),
        )


# ─── 月曆工具 ─────────────────────────────────────────────────────────────
def roc(year: int) -> int:
    """西元 → 民國年（2026 → 115）。匯出檔名/表頭用。"""
    return year - 1911


def month_dates(year: int, month: int) -> list[date]:
    """該月全部日期（升冪）。"""
    _, last = calendar.monthrange(year, month)
    return [date(year, month, d) for d in range(1, last + 1)]


def is_weekend(d: date) -> bool:
    return d.weekday() >= 5  # 5=週六 6=週日


def week_matrix(year: int, month: int) -> list:
    """月曆週列矩陣（每列 7 格，週一起始；非本月格為 None）。UI 月曆與匯出共用。"""
    days = month_dates(year, month)
    lead = days[0].weekday()                 # 週一=0 → 月初前空格數
    cells: list = [None] * lead + list(days)
    while len(cells) % 7:
        cells.append(None)
    return [cells[i:i + 7] for i in range(0, len(cells), 7)]


def week_key(d: date) -> str:
    """ISO 週 key（"2026-W31"）。ISO 週為週一~週日 → 週六與其翌日週日同週。"""
    iso = d.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def day_point(d: date, holidays: set, params: RosterParams) -> int:
    """單日點數。週末優先於假日（設計文件 §16 補遺前之定案：週末撞假日算 2）。"""
    if is_weekend(d):
        return params.weekend_point
    if d in holidays:
        return params.holiday_point
    return params.weekday_point


# ─── 值班區塊 ─────────────────────────────────────────────────────────────
@dataclass
class DutyBlock:
    """必須同一人連值的日期區塊（升冪、同月）。

    kind: "weekend"        正常含週六的區塊（可能鏈入相鄰假日）
          "weekend_orphan" 月初孤兒週日（其週六在上月；由 boundary fix 處理，
                           若上月資料缺失則獨立成塊並警告）
    """
    days: list = field(default_factory=list)
    kind: str = "weekend"

    @property
    def saturday(self) -> Optional[date]:
        for d in self.days:
            if d.weekday() == 5:
                return d
        return None

    def color_anchor(self) -> date:
        """週色查詢用日期：優先週六，孤兒塊用第一天（週日，ISO 同週）。"""
        return self.saturday or self.days[0]

    def points(self, holidays: set, params: RosterParams) -> int:
        return sum(day_point(d, holidays, params) for d in self.days)


def build_duty_blocks(year: int, month: int, holidays: set) -> list[DutyBlock]:
    """建構該月全部值班區塊（只在本月範圍內；跨月由 boundary fix 處理）。

    規則：每個本月週六起一塊 → 併入本月的翌日週日 → 往後鏈入連續國定假日
    （六日一…）→ 往前鏈入緊鄰週六的連續國定假日（…五六日）。
    月初 1 號若為週日（其週六在上月）→ 孤兒塊 weekend_orphan。
    """
    days = month_dates(year, month)
    in_month = set(days)
    blocks: list[DutyBlock] = []
    # [codex P2] 已被任一區塊佔用的日期。長連假(如春節)可能從月初孤兒週日一路
    # 鏈到下個週末：孤兒塊的前向鏈與週六塊的後向鏈都必須 (1)不跨進週末日
    # (2)不吃已被佔用的日 —— 否則兩塊重疊,上月人選會被錯誤地綁進下一個週末。
    claimed: set = set()

    first = days[0]
    if first.weekday() == 6:  # 月初孤兒週日
        b = DutyBlock(days=[first], kind="weekend_orphan")
        nxt = first + timedelta(days=1)
        while (nxt in in_month and nxt in holidays
               and not is_weekend(nxt)):        # 孤兒日後鏈假日(六日一跨月),不跨週末
            b.days.append(nxt)
            nxt += timedelta(days=1)
        blocks.append(b)
        claimed.update(b.days)

    for d in days:
        if d.weekday() != 5:
            continue
        b = DutyBlock(days=[d], kind="weekend")
        sun = d + timedelta(days=1)
        if sun in in_month:
            b.days.append(sun)
        # 往後鏈假日（例：週一國定假日 → 三連休三天同一人）
        nxt = b.days[-1] + timedelta(days=1)
        while (nxt in in_month and nxt in holidays
               and not is_weekend(nxt) and nxt not in claimed):
            b.days.append(nxt)
            nxt += timedelta(days=1)
        # 往前鏈假日（例：週五國定假日 → 五六日同一人）；不吃已被前塊佔用的日
        prv = d - timedelta(days=1)
        while (prv in in_month and prv in holidays
               and not is_weekend(prv) and prv not in claimed):
            b.days.insert(0, prv)
            prv -= timedelta(days=1)
        blocks.append(b)
        claimed.update(b.days)

    blocks.sort(key=lambda b: b.days[0])
    return blocks


def block_of_day(blocks: list[DutyBlock], d: date) -> Optional[DutyBlock]:
    for b in blocks:
        if d in b.days:
            return b
    return None


# ─── 求解輸入上下文 ───────────────────────────────────────────────────────
@dataclass
class SolveContext:
    """solve_rvs 的完整輸入。scope: "r" 或 "vs"。

    leaves / must_duty: {member_id: set[date]}（請假 / 一定要值班）
    annual_holiday: {date: member_id}（年度國定假日指定值班表，該 scope 的表）
    locks: {date: member_id}（鎖定格＝重排不動）
    ledger: {member_id: float}（正=多值了、目標調低；負=欠、目標調高）
    week_colors: {"2026-W31": "pink"/"green"}（缺週 → 保守視為同色並警告）
    prev_last_weekend: 上月最後週末 (saturday_date, member_id) 或 None
    boundary_fix: {date: member_id} 跨月固定（如月初孤兒週日=上月週六人選）
    """
    scope: str
    year: int
    month: int
    members: list = field(default_factory=list)          # list[Member]
    holidays: set = field(default_factory=set)            # set[date]
    leaves: dict = field(default_factory=dict)
    must_duty: dict = field(default_factory=dict)
    annual_holiday: dict = field(default_factory=dict)
    locks: dict = field(default_factory=dict)
    ledger: dict = field(default_factory=dict)
    week_colors: dict = field(default_factory=dict)
    prev_last_weekend: Optional[tuple] = None
    boundary_fix: dict = field(default_factory=dict)
    # [2026-07-13 連續值班] 上月「最後 4 天」的已排值班 {date: member_id}(缺月檔
    # 或未排=空)。連續值班軟限制需要看跨月尾端,否則上月底連休鏈接本月初的 4/5 連
    # 看不見。僅供軟規則當常數使用,不產生任何硬約束。
    prev_tail: dict = field(default_factory=dict)
    prev_weekend_counts: dict = field(default_factory=dict)
    # [外審次輪 P2-03] 手動指定的週六切片人選 {date: member_id};★空字串＝
    # 這個週六不切片★(RS-12)。週五連動的軟規則要看它 —— 不看的話,不切片的
    # 那一週仍會為了「不存在的切片」去調週五值班,手動指定的那一週更會獎勵
    # 錯的人(獎勵週六值班者,而真正切片的是被指定的另一位)。
    # 它同時是 solver 的輸入 → 自動進 `input_fingerprint`(走 dataclass 欄位)。
    biopsy_override: dict = field(default_factory=dict)
    # ★[RS-32 2026-08-30 使用者] 自動排班只排【明天起】★
    #   past_cutoff 給定時:d ≤ cutoff 的日子是【事實】不是排班對象 ——
    #   `_build_and_solve` 把它們釘成 past_duty 的內容(空的就是空的,
    #   不套「每日恰一人」),點數/連值/週末上限等軟規則因此看得到過去;
    #   指定類(collect_directives)與請假/固定週幾等硬規則跳過過去
    #   (事實可能違反規則,不能拿約束去改寫歷史)。
    #   兩個欄位都是 dataclass 欄位 → 自動進指紋:跨日之後舊預覽會過期。
    past_cutoff: "Optional[date]" = None
    past_duty: dict = field(default_factory=dict)   # {date: member_id}(僅 ≤ cutoff)
    # ★[2026-10-19 使用者] 年度週末（R）★ 見 weekend_share 模組說明。
    #   weekend_exempt: 年度假日表勾「不計入年度週末」的日期(春節)——所在週末塊
    #     不計入每月 1–2 個週末,也不計入年度比例。
    #   weekend_prior: 本週期【本月之前】每人已值的週末次數 {member_id: 次}。
    #   weekend_weights: {member_id: 權重}(依級別;空＝不做年度比例)。
    #   三者都是 solver 輸入 → 自動進指紋。
    weekend_exempt: set = field(default_factory=set)
    weekend_prior: dict = field(default_factory=dict)
    weekend_weights: dict = field(default_factory=dict)
    # [2026-11-24 使用者] VS(三線)年度週末:本月之前每人【應值】次數 {member_id: 次}。
    #   每個月的週末由當時在輪的人均分,加入之前的月份不算(見 weekend_share)。
    #   None ＝ 不適用(R、或沒有週期資料的呼叫端)。
    weekend_expected: "Optional[dict]" = None
    # [2026-12-22 使用者] VS 平日優先順序 {0..4: (代號, ...)}(設定頁可改,見
    #   vs_preferences)。None ＝ 沒給 → 用預設順序;R 不適用。
    weekday_priority: "Optional[dict]" = None
    params: RosterParams = field(default_factory=RosterParams)

    # 建構後由 prepare() 填入
    days: list = field(default_factory=list)
    blocks: list = field(default_factory=list)

    def prepare(self) -> "SolveContext":
        self.days = month_dates(self.year, self.month)
        self.blocks = build_duty_blocks(self.year, self.month, self.holidays)
        return self

    def member_ids(self) -> list[str]:
        return [m.id for m in self.members]

    def member_by_id(self, mid: str) -> Optional[Member]:
        for m in self.members:
            if m.id == mid:
                return m
        return None

    def on_leave(self, mid: str, d: date) -> bool:
        return d in (self.leaves.get(mid) or set())

    def total_points(self) -> int:
        """本次排班要分配的總點數。

        ★[RS-32 外審 R1-2] cutoff 模式下要用【有效】總點數★:過去空著的日子
        被釘成全 0(不回頭補),它們的點數誰都拿不到 —— 仍算進總數的話,
        公平目標被灌高到人人都達不到,每人的 |points - target| 變成
        (target - points),總和 = n×target - 可達總點 = ★常數★:最高優先的
        點數公平項對未來的分配完全失去鑑別力,實際由較低優先的規則決定。
        報告的「新帳本」也用它,而真正結算用實際點數 —— 畫面與磁碟會不一致。
        有效總點 = 未來全部可排日 + 過去【確實排給現役成員】的日子。
        past_cutoff=None → 公式逐位元不變。
        """
        if self.past_cutoff is None:
            return sum(day_point(d, self.holidays, self.params)
                       for d in self.days)
        mids = set(self.member_ids())
        return sum(day_point(d, self.holidays, self.params)
                   for d in self.days
                   if d > self.past_cutoff
                   or self.past_duty.get(d) in mids)

    def color_of_block(self, b: DutyBlock) -> Optional[str]:
        """區塊週色；未設定回 None（呼叫端保守視為同色 + 警告）。"""
        return self.week_colors.get(week_key(b.color_anchor()))
