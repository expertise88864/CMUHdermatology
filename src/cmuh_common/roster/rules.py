# -*- coding: utf-8 -*-
"""規則註冊表 + R/VS 值班規則（設計文件 §3.2/§3.3/§8）。

擴充 SOP（使用者要求「隨時可能更改排班邏輯」）：
    新增規則 = 寫一個 Rule 子類 + @register_rule + 一個測試檔，不動 solver 主體。
    可放寬 = relaxable=True（放寬一律經使用者確認）；參數 = 進 config 由 ctx.params 帶入。

每條規則三件事：
    precheck(ctx)          排班前人話檢查 → [(severity, msg)]，severity ∈ {"error","warn","info"}
    apply(mc, ctx)         對 CP-SAT 模型下硬約束
    objective_terms(mc, ctx) 軟規則回傳 [(IntVar/LinearExpr, weight)] 供目標函數

優先序（使用者定案 R10）：請假 > 指定值班(含年度表/鎖定/跨月銜接) > 固定週幾 > 點數平衡。
directive（指定類）之間互相衝突一律 error，不靜默蓋掉。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

from cmuh_common.roster.model import (
    SolveContext, day_point, week_key,
)
from cmuh_common.roster.saturday_biopsy import BIOPSY_LEVELS
from cmuh_common.roster.weekend_share import counted_blocks, from_last_holiday

# ★放寬一律要使用者確認★（2026-10-19 使用者定案，取代設計文件 §6 的 L0–L3 階梯）
#   舊版排不出來時會【自動】進 L1 拿掉 9–11 班；使用者要求 9–11 班與每月
#   1–2 個週末都「排不出來時不自動放寬，直接顯示原因，我按確認才放行」。
#   可放寬的規則各自標 relaxable；求解器找出「最少要放寬哪幾條才排得出來」
#   交給使用者確認（見 solve_rvs.solve_duty）。
#: 可放寬規則的提議順序（同樣大小的放寬組合，先提議排在前面的）。
RELAX_ORDER = ("duty_range", "weekend_range", "weekend_color")
#: 畫面/報告用的人話名稱。
RELAX_NAMES = {
    "duty_range": "每月 9–11 班",
    "weekend_range": "每人每月 1–2 個週末",
    "weekend_color": "色塊連週（同色須休一週）",
}

RULE_REGISTRY: list = []


def register_rule(cls):
    RULE_REGISTRY.append(cls)
    return cls


def rules_for(scope: str) -> list:
    """依 scope 取用規則實例（宣告順序）。scope: "r" / "vs"。"""
    return [cls() for cls in RULE_REGISTRY
            if cls.scope in ("both", scope)]


@dataclass
class Precheck:
    severity: str   # "stop"（不改不能定案）| "error" | "warn" | "info"
    rule_id: str
    msg: str
    kind: str = ""                  # 一樣的在畫面上合成一列，下面寫 who
    who: str = ""


class Rule:
    scope = "both"          # "r" / "vs" / "both"
    kind = "hard"           # "hard" / "soft"
    rule_id = ""
    描述 = ""
    relaxable = False                   # 可被(經使用者確認的)放寬停用

    def active(self, relaxed) -> bool:
        """relaxed: 使用者已同意放寬的 rule_id 集合。"""
        return not (self.relaxable and self.rule_id in relaxed)

    def precheck(self, ctx: SolveContext) -> list:
        return []

    def apply(self, mc, ctx: SolveContext) -> None:
        pass

    def objective_terms(self, mc, ctx: SolveContext) -> list:
        return []


# ─── directive 彙整（供多條規則共用；不是規則本身）──────────────────────────
def collect_directives(ctx: SolveContext) -> tuple:
    """彙整「指定類」來源 → ({date: (member_id, source)}, [Precheck])。

    來源與標籤：鎖定格="鎖定"、一定要值班="指定"、年度假日表="年度指定"、
    跨月銜接="跨月銜接"。同日不同來源指定不同人 → error。
    「指定週六自動帶週日」由區塊等式自然達成，不在此展開。
    """
    out: dict = {}
    checks: list = []
    mids = set(ctx.member_ids())

    def put(d: date, mid: str, source: str):
        if mid not in mids:
            checks.append(Precheck(
                "warn", "directives",
                f"{d.month}/{d.day} {source}的人選 '{mid}' 不在名單，忽略"))
            return
        if d in out and out[d][0] != mid:
            checks.append(Precheck(
                "error", "directives",
                f"{d.month}/{d.day} 指定衝突：{out[d][1]}={out[d][0]} vs "
                f"{source}={mid}，請先解決"))
            return
        out[d] = (mid, source)

    day_set = set(ctx.days)
    # ★[RS-32] 過去不是指定的對象★:d ≤ past_cutoff 的日子由 past_duty 釘成
    #   事實(見 solve_rvs),指定類一律跳過 —— 否則過去的鎖定/指定與請假的
    #   衝突會變成 error 把整個未來擋掉,而過去根本改不了。
    if ctx.past_cutoff is not None:
        day_set = {d for d in day_set if d > ctx.past_cutoff}
    for d, mid in sorted(ctx.locks.items()):
        if d in day_set:
            put(d, mid, "鎖定")
    for mid, dates in sorted(ctx.must_duty.items()):
        for d in sorted(dates):
            if d in day_set:
                put(d, mid, "指定")
    for d, mid in sorted(ctx.annual_holiday.items()):
        if d in day_set:
            put(d, mid, "年度指定")
    for d, mid in sorted(ctx.boundary_fix.items()):
        if d in day_set:
            put(d, mid, "跨月銜接")

    # 指定人當日請假 → error（使用者定案：報衝突不靜默）
    for d, (mid, source) in sorted(out.items()):
        if ctx.on_leave(mid, d):
            checks.append(Precheck(
                "error", "directives",
                f"{d.month}/{d.day} {source}={mid} 但該員當日請假，請先解決"))
    return out, checks


# ─── 硬規則 ──────────────────────────────────────────────────────────────
@register_rule
class LeaveRule(Rule):
    rule_id = "leave"
    描述 = "請假日絕不排班（最高優先）"

    def apply(self, mc, ctx):
        for m in ctx.members:
            for d in ctx.days:
                # [RS-32] 過去是事實:實際值了班的人可能事後補了請假紀錄,
                # x==0 會與 past 釘選(x==1)直接矛盾 → 整月無解。
                if ctx.past_cutoff is not None and d <= ctx.past_cutoff:
                    continue
                if ctx.on_leave(m.id, d):
                    mc.model.Add(mc.x[(d, m.id)] == 0)


@register_rule
class DirectiveRule(Rule):
    rule_id = "directives"
    描述 = "鎖定/一定要值班/年度假日指定/跨月銜接 → 固定人選"

    def precheck(self, ctx):
        _, checks = collect_directives(ctx)
        return checks

    def apply(self, mc, ctx):
        directives, _ = collect_directives(ctx)
        for d, (mid, _src) in directives.items():
            mc.model.Add(mc.x[(d, mid)] == 1)


def split_block_runs(days: list, directed: dict) -> list:
    """[2026-07-27 使用者] 把連休段依【使用者明確指定】切成數段 → [[date,...], ...]。

    directed: {date: member_id}，只含該段內有被指定（鎖定/指定/年度指定/跨月銜接）
    的日期。走訪日期序，遇到「本日指定人 ≠ 本段已定的指定人」就開新段；未指定日
    併入當前段。無指定、或全段指定同一人 → 回傳單一段（＝原本的整段同一人）。

    用途：使用者明確要求「9/25-27 給 Z、9/28 給 K」時，不該因為「連休段須同一人」
    而整個求解失敗——指定是使用者的意志，規則讓位並改以警告提醒。純函式。
    """
    runs: list = []
    cur: list = []
    cur_mid = None
    for d in days:
        mid = directed.get(d)
        if cur and mid is not None and cur_mid is not None and mid != cur_mid:
            runs.append(cur)
            cur, cur_mid = [], None
        cur.append(d)
        if mid is not None:
            cur_mid = mid
    if cur:
        runs.append(cur)
    return runs


@register_rule
class WeekendBlockRule(Rule):
    rule_id = "weekend_pair"
    描述 = "週六+週日(含相鄰國定假日連休段)須同一人；使用者明確指定可拆段"

    def precheck(self, ctx):
        checks = []
        directives, _ = collect_directives(ctx)
        who, days, why_not = from_last_holiday(ctx)
        if why_not and (ctx.past_cutoff is None or days[-1] > ctx.past_cutoff):
            name = next((m.name for m in ctx.members if m.id == who), who)
            checks.append(Precheck("warn", self.rule_id, f"{days[0].month}/{days[0].day}-{days[-1].day} 和上個月底的假日是同一段連休，"
                                   f"應該由 {name} 接著值，但是{why_not} → 改排別人，請確認"))
        for b in ctx.blocks:
            # [2026-07-27 使用者] 區塊內有多個指定人 → 【不再是 error】。
            # 舊行為：整個求解中止（precheck_failed），使用者即使手動指定也排不出來。
            # 新行為：依指定把連休段拆成數段（見 split_block_runs），只留警告。
            assigned = {directives[d][0] for d in b.days if d in directives}
            if len(assigned) > 1:
                span = f"{b.days[0].month}/{b.days[0].day}-{b.days[-1].day}"
                runs = split_block_runs(
                    b.days, {d: directives[d][0] for d in b.days
                             if d in directives})
                desc = "、".join(
                    f"{r[0].month}/{r[0].day}"
                    + (f"-{r[-1].day}" if len(r) > 1 else "")
                    for r in runs)
                checks.append(Precheck(
                    "warn", self.rule_id,
                    f"週末連休段 {span} 被指定給多人 {sorted(assigned)} → "
                    f"依你的指定拆成 {desc} 分別排班"
                    f"（連休段原則上同一人，此處以你的指定為準）"))
            # 區塊完全無人可值 → error
            # ★[2026-08-02 補審 P2] 要【逐段】檢查,不可要求同一人覆蓋整個原始區塊。
            #   拆段之後每一段各自綁同一人,段與段之間互不相干。反例:9/25-27 指定 Z、
            #   9/28 指定 K,Z 只在 9/28 請假、K 只在 9/25-27 請假 —— 兩段各自完全可解、
            #   指定日也沒有請假衝突,但「找得到人值完整四天嗎」的答案是「沒有」,
            #   於是回 precheck_failed 把整個求解擋掉。無指定時 runs 只有一段,行為不變。★
            runs = split_block_runs(
                b.days, {d: directives[d][0] for d in b.days if d in directives})
            for run in runs:
                # [RS-32] 全在過去的段不檢查(事實);跨過今天的段只看未來那幾天
                if ctx.past_cutoff is not None:
                    run = [d for d in run if d > ctx.past_cutoff]
                    if not run:
                        continue
                ok = [m.id for m in ctx.members
                      if all(not ctx.on_leave(m.id, d) for d in run)]
                if not ok:
                    span = (f"{run[0].month}/{run[0].day}"
                            + (f"-{run[-1].day}" if len(run) > 1 else ""))
                    checks.append(Precheck(
                        "error", self.rule_id,
                        f"週末連休段 {span} 所有人皆請假，無人可值"))
            if b.kind == "weekend_orphan" and not ctx.boundary_fix:
                checks.append(Precheck(
                    "warn", self.rule_id,
                    f"{b.days[0].month}/{b.days[0].day}(週日) 的週六在上月且"
                    f"無上月資料 → 該日獨立指派（無法成對）"))
        return checks

    def apply(self, mc, ctx):
        directives, _ = collect_directives(ctx)
        cut = ctx.past_cutoff
        for b in ctx.blocks:
            # [2026-07-27] 依使用者指定拆段：同段內仍綁同一人，跨段不再強制相等
            # （無指定/指定同一人時 runs 只有一段 → 與舊行為完全相同）。
            runs = split_block_runs(
                b.days, {d: directives[d][0] for d in b.days if d in directives})
            for run in runs:
                # ★[RS-32] 連休段跨過今天★:過去那半是事實(可能是空的、可能
                # 換過人),拿等式綁住會把「過去=空」傳染成「未來=無人」而與
                # 每日恰一人矛盾 → 整月無解。政策:
                #   * 全在過去 → 不加任何約束(事實不受規則管);
                #   * 跨過今天 → 過去的人選【一致、仍在名單、未來那幾天沒請假】
                #     時把未來釘給同一人(=「指定週六自動帶週日」的接續);
                #     否則未來獨立指派(precheck 會警告)。
                if cut is not None and any(d <= cut for d in run):
                    future = [d for d in run if d > cut]
                    if not future:
                        continue
                    who = {ctx.past_duty.get(d) for d in run if d <= cut}
                    a = next(iter(who)) if len(who) == 1 else None
                    if (a and a in ctx.member_ids()
                            and all(not ctx.on_leave(a, d) for d in future)):
                        for d in future:
                            mc.model.Add(mc.x[(d, a)] == 1)
                    continue
                first = run[0]
                for d in run[1:]:
                    for m in ctx.members:
                        mc.model.Add(mc.x[(d, m.id)] == mc.x[(first, m.id)])


@register_rule
class FixedWeekdayRule(Rule):
    scope = "r"
    rule_id = "fixed_weekday"
    描述 = "R 固定值班週幾（預設 R1=三 R2=四 R3=二；可設定）"

    def _applicable(self, ctx, m, d, directives) -> bool:
        if ctx.past_cutoff is not None and d <= ctx.past_cutoff:
            return False                       # [RS-32] 過去不強制固定週幾
        return (m.fixed_weekday is not None
                and d.weekday() == m.fixed_weekday
                and d.weekday() < 5                # 固定週幾僅適用平日
                and d not in ctx.holidays          # 假日歸年度指定表管
                and d not in directives            # 指定類優先
                and not ctx.on_leave(m.id, d))     # 請假最優先

    def precheck(self, ctx):
        checks = []
        directives, _ = collect_directives(ctx)
        for m in ctx.members:
            if m.fixed_weekday is None:
                continue
            for d in ctx.days:
                if d.weekday() != m.fixed_weekday or d.weekday() >= 5:
                    continue
                if ctx.on_leave(m.id, d):
                    checks.append(Precheck(
                        "info", self.rule_id,
                        f"{d.month}/{d.day} 為 {m.name} 固定值班日但已請假 → "
                        f"由其他人代（點數自然流動）"))
                elif d in directives and directives[d][0] != m.id:
                    checks.append(Precheck(
                        "warn", self.rule_id,
                        f"{d.month}/{d.day} 為 {m.name} 固定值班日，但被"
                        f"{directives[d][1]}給 {directives[d][0]}（指定優先）"))
        return checks

    def apply(self, mc, ctx):
        directives, _ = collect_directives(ctx)
        for m in ctx.members:
            for d in ctx.days:
                if self._applicable(ctx, m, d, directives):
                    mc.model.Add(mc.x[(d, m.id)] == 1)


def preferred_weekday_days(ctx, m, directives) -> list:
    """複選值班星期中，這個月還排得到他的日子（規則、理由標籤與報告共用）。"""
    def taken(d):                              # 別人的固定值班日(硬性;他請假就不算)
        return any(o.id != m.id and o.fixed_weekday == d.weekday()
                   and not ctx.on_leave(o.id, d) for o in ctx.members)
    return [d for d in ctx.days
            if d.weekday() in m.fixed_weekdays
            and d not in ctx.holidays          # 假日歸年度指定表管
            and d not in directives            # 指定類優先
            and not ctx.on_leave(m.id, d)      # 請假最優先
            and (ctx.past_cutoff is None or d > ctx.past_cutoff)
            and not taken(d)]


@register_rule
class PreferredWeekdaysRule(Rule):
    scope = "r"
    kind = "soft"
    rule_id = "preferred_weekdays"
    描述 = ("[2026-11-24 使用者] R 複選值班星期（兩天以上）盡量排同一人。"
          "[2026-11-26 使用者選 (A)] 指定星期優先於點數平衡：硬規則照舊，先把指定星期"
          "排滿，點數不平的部分照常記進帳本、之後的月份再還。"
          "使用者選定：指定星期優先於避免連值 4、5 天")

    @staticmethod
    def day_weight(ctx) -> int:
        """每一天指定星期的獎勵：嚴格大於點數項【整體】可能的最大變動。

        只算「一天換人」不夠(外審 PR #36 第 1 輪):週六日綁成一段,讓他拿到一個指定
        星期可能要把整段週末(4 點以上)換給別人,點數偏差一次變好幾點。所以取點數項的
        上界:每人 |點數 − 目標| ≤ 100×總點數 + |目標|(與 PointBalanceRule 同一套
        scale),全部加總 × POINT_WEIGHT —— 任何排法改變點數項都不會超過它。
        再加 10 點(10×100×POINT_WEIGHT)的餘裕,蓋過點數以下所有軟規則的總和
        (班數全距、週五連動、複選時的連值懲罰,合計遠小於此)—— 只差一點點的話,
        班數全距會把「排到上限 12 班」的那一天又搶回去(實測)。
        → 求解器先排滿指定星期,點數差額進帳本。
        仍低於週末上限(見 WeekendCapRule.over_weight 已把全部指定星期獎勵算進去)。"""
        total = ctx.total_points()
        n = max(len(ctx.members), 1)
        bound = sum(100 * total
                    + abs(round(100 * (total / n - float(ctx.ledger.get(m.id, 0.0)))))
                    for m in ctx.members)
        return (bound + 10 * 100) * POINT_WEIGHT

    def precheck(self, ctx):
        checks = []
        directives, _ = collect_directives(ctx)
        for m in ctx.members:
            for wd in m.fixed_weekdays:
                for o in ctx.members:
                    if o.id != m.id and o.fixed_weekday == wd:
                        checks.append(Precheck(
                            "warn", self.rule_id,
                            f"週{'一二三四五'[wd]} 是 {o.name or o.id} 的固定值班日 → "
                            f"{m.name or m.id} 這天的指定星期排不到"))
            if not m.fixed_weekdays:
                continue
            for d in ctx.days:
                if d.weekday() not in m.fixed_weekdays or d in ctx.holidays:
                    continue
                if ctx.past_cutoff is not None and d <= ctx.past_cutoff:
                    continue                   # 過去是事實,不會再由誰代
                if ctx.on_leave(m.id, d):
                    checks.append(Precheck(
                        "info", self.rule_id,
                        f"{d.month}/{d.day} 為 {m.name or m.id} 指定值班星期但已請假"
                        f" → 由其他人代"))
                elif d in directives and directives[d][0] != m.id:
                    checks.append(Precheck(
                        "info", self.rule_id,
                        f"{d.month}/{d.day} 為 {m.name or m.id} 指定值班星期，但被"
                        f"{directives[d][1]}給 {directives[d][0]}（指定優先）"))
        return checks

    def objective_terms(self, mc, ctx):
        directives, _ = collect_directives(ctx)
        weight = self.day_weight(ctx)
        return [(mc.x[(d, m.id)], -weight)
                for m in ctx.members if m.fixed_weekdays
                for d in preferred_weekday_days(ctx, m, directives)]


@register_rule
class ColorRule(Rule):
    rule_id = "weekend_color"
    描述 = "連續兩週末同一人僅當兩週色塊不同；同色須休一週（R/VS 皆適用）"
    relaxable = True

    def _pairs(self, ctx):
        """相鄰週末區塊對（含上月最後週末 → 本月第一個「不同週」的區塊）。

        跨月陷阱：月初孤兒週日與上月週六是**同一個週末**（同 ISO 週），
        不是「連續兩週末」——孤兒日由跨月銜接固定給上月人選，若誤配對會
        產生 x==1 與 x==0 矛盾。故孤兒塊與 prev 同週時：連週配對改為
        (上月人選, 下一塊)，塊間配對也從下一塊開始。
        回 [(prev_person_or_None, block_a_or_None, block_b, same_color, unknown)]"""
        out = []
        blocks = list(ctx.blocks)
        idx0 = 0
        if ctx.prev_last_weekend and blocks:
            prev_sat, prev_person = ctx.prev_last_weekend
            first = blocks[0]
            target = first
            if (first.kind == "weekend_orphan"
                    and week_key(first.color_anchor()) == week_key(prev_sat)):
                idx0 = 1                      # 孤兒塊=上月週末的延伸,跳過
                target = blocks[1] if len(blocks) > 1 else None
            if target is not None:
                ca = ctx.week_colors.get(week_key(prev_sat))
                cb = ctx.color_of_block(target)
                unknown = ca is None or cb is None
                out.append((prev_person, None, target,
                            unknown or ca == cb, unknown))
        # 相鄰配對(sliding window):blocks[idx0:] 比 blocks[idx0+1:] 多一個 → 長度刻意不等,
        # 必須 strict=False(strict=True 會誤拋)。
        for a, b in zip(blocks[idx0:], blocks[idx0 + 1:], strict=False):
            ca, cb = ctx.color_of_block(a), ctx.color_of_block(b)
            unknown = ca is None or cb is None
            out.append((None, a, b, unknown or ca == cb, unknown))
        return out

    def precheck(self, ctx):
        checks = []
        if len(ctx.members) <= 1:
            checks.append(Precheck(
                "warn", self.rule_id,
                "只有 1 位成員 → 色塊連週規則自動停用（無從輪替）"))
            return checks
        for _prev_p, _a, b, same, unknown in self._pairs(ctx):
            if unknown and same:
                anchor = b.color_anchor()
                checks.append(Precheck(
                    "warn", self.rule_id,
                    f"{anchor.month}/{anchor.day} 該週或前一週的色塊未設定 → "
                    f"保守視為同色（禁止連值），請至設定頁匯入/校正行事曆週色"))
        if ctx.prev_last_weekend is None and ctx.blocks:
            checks.append(Precheck(
                "info", self.rule_id,
                "無上月「最後週末」資料 → 本月第一個週末不受跨月連週限制"))
        return checks

    def apply(self, mc, ctx):
        if len(ctx.members) <= 1:
            return
        # ★[2026-08-02 補審 P1] 代表日必須用 color_anchor()(＝週六;孤兒塊才退回
        #   days[0]),不可用 days[0]。連休段會【往前鏈入週五國定假日】,而
        #   2026-07-27 起使用者指定可把連休段拆給不同人 → days[0] 可能是「週五那個人」,
        #   把連週限制套在他身上會:誤擋實際合規的班表,或放行真正值週末的人連值兩個
        #   同色週末。同一批已為此把 WeekendCapRule 與 res.last_weekend 改取週六,
        #   獨漏這裡;而 _pairs() 查週色時本來就已經用 color_anchor()。★
        for prev_p, a, b, same, _unknown in self._pairs(ctx):
            if not same:
                continue
            # ★[RS-32] 兩端都在過去 → 不約束★:同色連值若已經發生,那是事實
            # (手動排的),1+1≤1 會讓整月無解。一端在過去、一端在未來的配對
            # ★刻意保留★:過去的釘選(x=1)會正確地把同一人擋出下一個同色週末
            # —— 過去約束未來,正是「參考今天以前的資料」。
            cut = ctx.past_cutoff
            if cut is not None:
                _anchors = [x2.color_anchor() for x2 in (a, b) if x2 is not None]
                if _anchors and all(d <= cut for d in _anchors):
                    continue
            if a is None:  # 跨月：上月人選不得值本月第一週末
                if prev_p in ctx.member_ids():
                    mc.model.Add(mc.x[(b.color_anchor(), prev_p)] == 0)
            else:
                for m in ctx.members:
                    mc.model.Add(mc.x[(a.color_anchor(), m.id)]
                                 + mc.x[(b.color_anchor(), m.id)] <= 1)


@register_rule
class DutyRangeRule(Rule):
    scope = "r"
    rule_id = "duty_range"
    描述 = ("每人每月班數範圍（預設 9-11）。[2026-10-19 使用者] 排不出來時不再"
          "自動放寬，須使用者確認；點數差額照常進帳本、之後再還。"
          "[2026-11-24 使用者] 複選值班星期的人上限 12（連假輪值加上指定星期會超過 11）")
    relaxable = True

    PREFERRED_MAX = 12

    @classmethod
    def _max(cls, ctx, m) -> int:
        hi = ctx.params.duty_max
        return max(hi, cls.PREFERRED_MAX) if m.fixed_weekdays else hi

    def precheck(self, ctx):
        n, days = len(ctx.members), len(ctx.days)
        if n <= 1:
            return [Precheck("warn", self.rule_id,
                             "只有 1 位成員 → 班數範圍規則自動停用")]
        lo = ctx.params.duty_min * n
        hi = sum(self._max(ctx, m) for m in ctx.members)
        if not (lo <= days <= hi):
            return [Precheck(
                "warn", self.rule_id,
                f"本月 {days} 天 ÷ {n} 人與範圍 {ctx.params.duty_min}-"
                f"{ctx.params.duty_max} 班在算術上不相容 → 需要你確認放寬才能排")]
        return []

    def apply(self, mc, ctx):
        if len(ctx.members) <= 1:
            return
        for m in ctx.members:
            n = sum(mc.x[(d, m.id)] for d in ctx.days)
            mc.model.Add(n >= ctx.params.duty_min)
            mc.model.Add(n <= self._max(ctx, m))


@register_rule
class WeekendRangeRule(Rule):
    scope = "r"
    rule_id = "weekend_range"
    描述 = ("[2026-10-19 使用者] 每人每月 1–2 個週末（週六所在月份計；春節等標「不計入"
          "年度週末」的週末塊不算）。整月沒有任何可值週末的人（請長假）不套用「至少 1 個」。"
          "排不出來時須使用者確認才放寬")
    relaxable = True

    WEEKEND_MIN = 1
    WEEKEND_MAX = 2

    @staticmethod
    def _blocks(ctx) -> list:
        return counted_blocks(ctx.blocks, ctx.weekend_exempt, ctx.holidays)

    @staticmethod
    def _past_count(ctx, mid: str, blocks) -> int:
        """今天以前已經是事實的週末次數(釘死、不可改)。"""
        cut = ctx.past_cutoff
        if cut is None:
            return 0
        return sum(1 for b in blocks
                   if b.saturday <= cut and ctx.past_duty.get(b.saturday) == mid)

    @staticmethod
    def can_take(ctx, mid: str, b, directives) -> bool:
        """mid 這個月還有沒有可能值到週末塊 b（決定「至少 1 個」適不適用）。

        週六已在過去 → 看事實；否則看週六所在那一段(使用者指定可把連休段拆開):
        ★那一段裡任何一天被指定給別人都不行★ —— 同段綁同一人,鎖定的是週日
        也一樣把週六帶走(外審 PR #9 第 1 輪);再看未來那幾天他有沒有請假。"""
        sat = b.saturday
        cut = ctx.past_cutoff
        if cut is not None and sat <= cut:
            return ctx.past_duty.get(sat) == mid
        runs = split_block_runs(
            b.days, {d: directives[d][0] for d in b.days if d in directives})
        run = next(r for r in runs if sat in r)
        if any(d in directives and directives[d][0] != mid for d in run):
            return False
        return all(not ctx.on_leave(mid, d) for d in run
                   if cut is None or d > cut)

    def precheck(self, ctx):
        blocks = self._blocks(ctx)
        n = len(ctx.members)
        if n <= 1 or not blocks:
            return []
        checks = []
        directives, _ = collect_directives(ctx)
        no_weekend = [m for m in ctx.members
                      if not any(self.can_take(ctx, m.id, b, directives)
                                 for b in blocks)]
        for m in no_weekend:
            checks.append(Precheck(
                "info", self.rule_id,
                f"{m.name or m.id} 本月沒有任何可值的週末（請假/指定）→ "
                f"不套用「每月至少 1 個週末」"))
        need_min = n - len(no_weekend)
        if len(blocks) > self.WEEKEND_MAX * n:
            checks.append(Precheck(
                "warn", self.rule_id,
                f"本月計入的週末有 {len(blocks)} 個 ÷ {n} 人，每人最多 "
                f"{self.WEEKEND_MAX} 個在算術上不可能 → 需要你確認放寬才能排"))
        elif len(blocks) < need_min * self.WEEKEND_MIN:
            checks.append(Precheck(
                "warn", self.rule_id,
                f"本月計入的週末只有 {len(blocks)} 個，不夠 {need_min} 人每人至少 "
                f"{self.WEEKEND_MIN} 個 → 需要你確認放寬才能排"))
        return checks

    def apply(self, mc, ctx):
        blocks = self._blocks(ctx)
        if len(ctx.members) <= 1 or not blocks:
            return
        directives, _ = collect_directives(ctx)
        for m in ctx.members:
            cnt = sum(mc.x[(b.saturday, m.id)] for b in blocks)
            past = self._past_count(ctx, m.id, blocks)
            # 過去的事實若已超過上限(手動排的),不可拿約束去改寫歷史 →
            # 上限放寬到「已發生的次數」,未來不再多給。
            mc.model.Add(cnt <= max(self.WEEKEND_MAX, past))
            if any(self.can_take(ctx, m.id, b, directives) for b in blocks):
                mc.model.Add(cnt >= self.WEEKEND_MIN)


# ─── 軟規則（目標函數）───────────────────────────────────────────────────
# 點數項權重：遠大於次要「班數全距」項的最大可能值（≤ 當月天數，恆 <1000）。
# 點數 dev 為整數，任何非零改善 ≥ POINT_WEIGHT×1 ＝ 10000 >> 班數項 → 保證
# 「點數平衡優先、班數平衡僅為同分決勝」，即使帳本為任意分數（round 後 dev 可
# 差 <100 也無妨，因為權重差距把它壓死）。
POINT_WEIGHT = 10000


@register_rule
class PointBalanceRule(Rule):
    kind = "soft"
    rule_id = "point_balance"
    描述 = "點數平衡：|每人點數 −(公平份額−帳本結轉)| 總和最小化（最高優先軟目標）"

    def objective_terms(self, mc, ctx):
        if len(ctx.members) <= 1:
            return []
        total = ctx.total_points()
        n = len(ctx.members)
        terms = []
        for m in ctx.members:
            pts_scaled = sum(
                day_point(d, ctx.holidays, ctx.params) * 100 * mc.x[(d, m.id)]
                for d in ctx.days)
            target = round(100 * (total / n - float(ctx.ledger.get(m.id, 0.0))))
            dev = mc.model.NewIntVar(0, 100 * total + abs(target),
                                     f"dev_{m.id}")
            mc.model.AddAbsEquality(dev, pts_scaled - target)
            terms.append((dev, POINT_WEIGHT))
        return terms


@register_rule
class ConsecutiveDutyRule(Rule):
    kind = "soft"
    rule_id = "consecutive_duty"
    描述 = ("連續值班軟限制（2026-07-13 使用者需求，取代 G4「無連續限制」舊定案）："
          "盡量不排連 4 天、更不排連 5 天；3 天勉強可接受。純軟性——硬約束（假日"
          "成對/三連休/指定/固定週幾）逼出的連值照常成立，本規則只在可行解之間挑"
          "連值較少的。跨月連續性由 ctx.prev_tail（上月最後 4 天值班）當常數納入。")

    # 權重階梯（objective 單位；1.0 點的點數 dev = 100(scale)×POINT_WEIGHT = 1,000,000；
    # 最小點數步進 0.01 點 = 10,000；count_balance 全距 ≤31）：
    #   RUN5 ≈ 10 點 dev —— 幾乎只剩硬約束逼迫才會出現 5 連。
    #   RUN4 ≈ 3 點 dev —— 寧可挪一班（≈2 點 dev，帳本下月自動找補）也要拆 4 連。
    #   RUN3 = 500 —— 低於最小點數步進（不犧牲點數公平）、高於 count_balance（≤31）
    #     → 純同分決勝：白給的情況下偏好 2 連以下（「3 天勉強可接受」）。
    # 一個 5 連同時含 3 個 3 連窗＋2 個 4 連窗 → 懲罰自然疊加遞增。
    RUN3_WEIGHT = 500
    RUN4_WEIGHT = 3_000_000
    RUN5_WEIGHT = 10_000_000
    # [2026-11-24 使用者「選2」] R 有人複選值班星期時:指定星期優先於避免連值 4、5 天
    # (一個 5 連 = 4,000+2×3,000+3×500 = 11,500 < 一天指定星期的獎勵)。VS 與沒人複選時不變。
    PREFERRED_RUN4_WEIGHT = 3_000
    PREFERRED_RUN5_WEIGHT = 4_000

    def _windows(self, ctx):
        """產生 (win_dates, length) —— 對「上月尾端＋本月」連續時間軸取 3/4/5 日窗，
        至少含一個本月日期。ctx.days 為整月升冪（必然日曆連續）。"""
        from datetime import timedelta
        tail = sorted(d for d in ctx.prev_tail if d < ctx.days[0])
        # 只納「與本月首日連續銜接」的尾端（缺天=斷鏈,之前的日子與本月不連續）
        timeline: list = []
        cur = ctx.days[0]
        for d in reversed(tail):
            if d == cur - timedelta(days=1):
                timeline.insert(0, d)
                cur = d
            else:
                break
        timeline += ctx.days
        first_in_month = len(timeline) - len(ctx.days)
        for length in (3, 4, 5):
            for i in range(len(timeline) - length + 1):
                if i + length - 1 < first_in_month:
                    continue                      # 全在上月 → 與本次求解無關
                yield timeline[i:i + length], length

    def objective_terms(self, mc, ctx):
        if not ctx.days:
            return []
        weight = {3: self.RUN3_WEIGHT, 4: self.RUN4_WEIGHT, 5: self.RUN5_WEIGHT}
        if ctx.scope == "r" and any(m.fixed_weekdays for m in ctx.members):
            weight.update({4: self.PREFERRED_RUN4_WEIGHT, 5: self.PREFERRED_RUN5_WEIGHT})
        in_month = set(ctx.days)
        terms = []
        for m in ctx.members:
            for win, length in self._windows(ctx):
                var_days = [d for d in win if d in in_month]
                prev_days = [d for d in win if d not in in_month]
                # 上月尾端日不是本人 → 這扇窗不可能成為本人的連值 → 免建變數
                if any(ctx.prev_tail.get(d) != m.id for d in prev_days):
                    continue
                if not var_days:
                    continue
                b = mc.model.NewBoolVar(
                    f"run{length}_{m.id}_{win[0].isoformat()}")
                # 窗內本月日全排本人 ⇒ sum==len ⇒ b 被逼成 1;否則 b 可為 0(最小化)
                mc.model.Add(
                    sum(mc.x[(d, m.id)] for d in var_days)
                    - (len(var_days) - 1) <= b)
                terms.append((b, weight[length]))
        return terms


@register_rule
class WeekendCapRule(Rule):
    scope = "r"
    kind = "soft"
    rule_id = "weekend_cap"
    描述 = ("[2026-07-25 使用者] 每人每月最多值 2 個週末（含週六的區塊；週六+週日同段"
          "算一個）。R 有 3 人、一個月至多 5 個週末 → 上限 2 在算術上恆可滿足"
          "（ceil(5/3)=2）,不該有人值到 3 個週末。純軟規則:硬約束（指定/年度假日表/"
          "跨月銜接/請假逼出的唯一解）照常成立,本規則只在可行解之間挑週末較平均的。")

    WEEKEND_CAP = 2

    @staticmethod
    def _weekend_blocks(ctx) -> list:
        """只算「含本月週六」的區塊。月初孤兒週日屬上月那個週末（其週六在上月、
        由跨月銜接固定給上月人選）→ 不計入本月週末數,否則會誤判超標。
        [2026-10-19] 標「不計入年度週末」的週末塊(春節)也不算 —— 與
        WeekendRangeRule 同一份計數(本規則是它被放寬之後的軟性退路)。"""
        return counted_blocks(ctx.blocks, ctx.weekend_exempt, ctx.holidays)

    def precheck(self, ctx):
        blocks = self._weekend_blocks(ctx)
        n = len(ctx.members)
        if n <= 1 or not blocks:
            return []
        if len(blocks) > self.WEEKEND_CAP * n:
            return [Precheck(
                "warn", self.rule_id,
                f"本月 {len(blocks)} 個週末 ÷ {n} 人，每人最多 "
                f"{self.WEEKEND_CAP} 個在算術上不可能 → 必有人超標（僅提示，"
                f"仍會盡量平均）")]
        return []

    @staticmethod
    def over_weight(ctx, blocks) -> int:
        """[codex R1] 動態權重：必須嚴格大於「把一個週末段換人」所能造成的點數目標變動,
        否則即使存在人人 ≤2 個週末的可行解,求解器仍可能保留第 3 個。

        推導：把一個 P 點的週末段從甲移到乙,會【同時】改變兩人的絕對偏差,最壞各 P 點
        → 2P 點。1.0 點 dev = 100(scale)×POINT_WEIGHT = 1,000,000（見 PointBalanceRule）
        → 上界 = 2×P×100×POINT_WEIGHT,取 +1 以嚴格支配。P 取本月週末段的最大點數
        （含國定假日鏈進來的長連休段,例：五六日 = 1+2+2 = 5 點,比預設週六日 4 點更大——
        我第一版寫死 4,000,000 正是漏算了「雙人」與「長連休段」這兩件事）。
        代價：極端情況下會為了守住上限而犧牲一些點數公平,但那份差額會進帳本、下月自動
        找補（與 ConsecutiveDutyRule 同一套邏輯），符合使用者「仍要盡量最多兩個週末」。"""
        max_pts = max((b.points(ctx.holidays, ctx.params) for b in blocks),
                      default=0)
        # [2026-11-26 使用者選 (A)] 指定星期優先於點數,但不優先於週末上限 → 再加上
        # 【全部】指定星期獎勵的總和,讓多一個超額週末永遠比全部指定星期還重。
        bonus = 0
        if ctx.scope == "r" and any(m.fixed_weekdays for m in ctx.members):
            directives, _ = collect_directives(ctx)
            days = sum(len(preferred_weekday_days(ctx, m, directives))
                       for m in ctx.members if m.fixed_weekdays)
            bonus = days * PreferredWeekdaysRule.day_weight(ctx)
        return 2 * max_pts * 100 * POINT_WEIGHT + 1 + bonus

    def objective_terms(self, mc, ctx):
        blocks = self._weekend_blocks(ctx)
        if len(ctx.members) <= 1 or not blocks:
            return []
        weight = self.over_weight(ctx, blocks)
        terms = []
        for m in ctx.members:
            # 代表日取【週六】：連休段可能往前鏈入週五假日（days[0] 會是週五），
            # 且 [2026-07-27] 起使用者指定可把連休段拆給不同人 → 用 days[0] 會把
            # 「誰值了這個週末」算到別人頭上。_weekend_blocks 已保證 saturday 存在。
            cnt = sum(mc.x[(b.saturday, m.id)] for b in blocks)
            over = mc.model.NewIntVar(0, len(blocks), f"wkover_{m.id}")
            mc.model.Add(over >= cnt - self.WEEKEND_CAP)   # 下界 0 → over=max(0,超額)
            terms.append((over, weight))
        return terms


@register_rule
class FridayBiopsyLinkRule(Rule):
    scope = "r"
    kind = "soft"
    rule_id = "friday_biopsy_link"
    描述 = ("[2026-07-27 使用者] 週六早上切片的人，盡量也值週五。切片由 R2/R3 輪，"
          "且「該週六值班者若是 R2/R3 就由他切片」（值班連動，見 saturday_biopsy），"
          "所以在值班模型裡等價於：週六排到 R2/R3 時，盡量讓【同一人】也值週五。"
          "使用者定調為【最後條件】——排班允許才做，不得犧牲點數公平。")

    # ★用「獎勵連上」而非「懲罰沒連上」★
    #   若寫成懲罰「R2 值週六但沒值週五」，求解器可以改把【R1】排進週六來躲掉罰則
    #   （成本 0）—— 那反而破壞了使用者更想要的「週末由 R2/R3 值」。獎勵式則是:
    #   連上得 -W、沒連上 0、週六排 R1 也是 0 → 只會往「連上」推，不會把人趕走。
    #
    # 權重推導（單位同 objective）:
    #   上界 < DutyCountBalanceRule.RANGE_WEIGHT = 1,500
    #     → 使用者同一則需求把本條定為【最後條件】，而把「班數接近一致」列為
    #       獨立要求 → 一單位班數全距(1,500)必須壓過單一個週五連動(600)。
    #   下界 > ConsecutiveDutyRule.RUN3_WEIGHT = 500
    #     → 週五+週六+週日＝3 連值，會吃到 3 連罰則 500；本獎勵必須壓過它，
    #       否則這條規則在最常見的情境下等於沒作用（連動本身就會製造 3 連）。
    #       使用者 2026-07-13 已定案「3 天勉強可接受」，2026-07-27 又明確要這條連動
    #       → 由本規則勝出。4 連(3,000,000)/5 連(10,000,000) 仍遠遠壓過，不會被誘發。
    #   ★誠實揭露★ 每月最多 5 個週六 → 連動總獎勵上限 3,000，仍大於單一單位
    #     班數全距 1,500。也就是「3 個以上的週五連動」可以換掉 1 天的班數差距。
    #     要做到完全支配需 RANGE_WEIGHT > 3,000，但那會讓班數項在全距較大時
    #     突破點數步進(見 DutyCountBalanceRule 的推導)，反而危及最高優先的點數公平。
    #     取捨後選擇「單一連動絕不換班數、多個連動才可能」。
    LINK_WEIGHT = 600

    def objective_terms(self, mc, ctx):
        if len(ctx.members) <= 1 or not ctx.days:
            return []
        from datetime import timedelta
        day_set = set(ctx.days)
        biopsy_members = [m for m in ctx.members
                          if (m.level or "").strip().upper() in BIOPSY_LEVELS]
        if not biopsy_members:
            return []
        terms = []
        # ★手動指定與「本週不切片」會改變【誰在切片】★(外審次輪 P2-03):
        #   本規則原本一律假設「週六值班的 R2/R3 就是切片者」——那是
        #   `assign_saturday_biopsy` 的【預設】分支,而手動指定(RS-10)與
        #   「本週不切片」(RS-12)都排在它之前。不看的話:不切片的那一週仍
        #   會為了不存在的切片去調週五值班;手動指定的那一週更會獎勵錯的人。
        ov_map = dict(getattr(ctx, "biopsy_override", None) or {})
        pair_ids = {m.id for m in biopsy_members}
        for sat in ctx.days:
            if sat.weekday() != 5:
                continue
            fri = sat - timedelta(days=1)
            if fri not in day_set:
                continue          # 月初週六 → 週五在上月，本次求解管不到
            ov = ov_map.get(sat)
            if ov == "":
                continue          # ★這個週六不切片★ → 沒有人要被連動
            if ov is not None and str(ov) in pair_ids:
                # ★切片者已經固定★ → 直接獎勵「他也值週五」(不必再與週六
                #   值班連動:誰值週六都不會改變切片人選)。
                if ctx.on_leave(str(ov), fri):
                    continue
                terms.append((mc.x[(fri, str(ov))], -self.LINK_WEIGHT))
                continue
            # 其餘(沒有指定、或指定的代號不在 R2/R3 名單 → 被忽略改自動排)
            # 走原本的值班連動語意。
            for m in biopsy_members:
                if ctx.on_leave(m.id, fri) or ctx.on_leave(m.id, sat):
                    continue
                linked = mc.model.NewBoolVar(
                    f"fribio_{m.id}_{sat.isoformat()}")
                mc.model.Add(linked <= mc.x[(fri, m.id)])
                mc.model.Add(linked <= mc.x[(sat, m.id)])
                terms.append((linked, -self.LINK_WEIGHT))
        return terms


@register_rule
class DutyCountBalanceRule(Rule):
    kind = "soft"
    rule_id = "count_balance"
    描述 = ("班數平衡：讓每人『總班數』盡量接近，但**僅在不損及點數平衡時**。"
          "[2026-07-27 使用者]「在R/VS值班，若點數允許的情況下，也盡量要安排"
          "班數接近或一致」→ 從最弱的同分決勝(權重 1)提升為點數之下的實質優先。")

    # 權重推導（單位同 objective）：
    #   上界:點數最小步進 = 0.01 點 × 100(scale) × POINT_WEIGHT = 10,000。
    #     班數全距在點數已平衡的前提下實務上 ≤5（要拉開全距就得拿週末(2 點)換
    #     平日(1 點)，點數項會先擋下）→ 最大貢獻 5×1,500 = 7,500 < 10,000，
    #     點數公平仍然絕對優先(使用者的「若點數允許的情況下」)。
    #   下界:> ConsecutiveDutyRule.RUN3_WEIGHT(500) 與
    #     FridayBiopsyLinkRule.LINK_WEIGHT(600) —— 這兩條使用者都定調為
    #     「勉強可接受 / 最後條件」，班數一致是明確要求，應排在它們之上。
    #   ★原本權重 1 的問題★:1 單位班數全距只值 1，連 3 連值罰則(500)都輸，
    #     實務上等於「幾乎不會為了班數平均動任何一格」。
    RANGE_WEIGHT = 1500

    def objective_terms(self, mc, ctx):
        if len(ctx.members) <= 1:
            return []
        days = len(ctx.days)
        cmax = mc.model.NewIntVar(0, days, "cnt_max")
        cmin = mc.model.NewIntVar(0, days, "cnt_min")
        for m in ctx.members:
            cnt = sum(mc.x[(d, m.id)] for d in ctx.days)
            mc.model.Add(cmax >= cnt)
            mc.model.Add(cmin <= cnt)
        # 最小化 (cmax - cmin) = 班數全距
        return [(cmax, self.RANGE_WEIGHT), (cmin, -self.RANGE_WEIGHT)]


# ─── 整體可行性預檢（非約束）──────────────────────────────────────────────
def core_feasibility_precheck(ctx: SolveContext) -> list:
    """逐日檢查：扣掉請假後至少一人可值。（區塊級檢查在 WeekendBlockRule）"""
    checks = []
    future = [d for d in ctx.days
              if ctx.past_cutoff is None or d > ctx.past_cutoff]
    for d in future:
        # [RS-32 外審 R1-1] 過去是事實不是排班對象:歷史上某天全員請假
        # (或事後補登)不可以把【明天以後】的自動排班整個擋掉。
        ok = [m.id for m in ctx.members if not ctx.on_leave(m.id, d)]
        if not ok:
            checks.append(Precheck(
                "error", "core",
                f"{d.month}/{d.day} 所有人皆請假，無人可值"))
    if not ctx.members and future:
        # 整月都在過去時(future 空)= 歷史 no-op,名單空也無妨。
        checks.append(Precheck("error", "core", "成員名單為空"))
    return checks


def run_prechecks(ctx: SolveContext, scope: str) -> list:
    checks = list(core_feasibility_precheck(ctx))
    for rule in rules_for(scope):
        try:
            checks.extend(rule.precheck(ctx))
        except Exception:
            logging.exception("[roster.rules] precheck 例外 rule=%s", rule.rule_id)
            checks.append(Precheck("warn", rule.rule_id,
                                   f"規則 {rule.rule_id} 預檢執行例外（已略過）"))
    return checks
