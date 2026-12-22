"""Tie breakers after the existing VS objective has reached its optimum."""
import logging
from fractions import Fraction
from math import lcm

from .weekend_share import counted_blocks, vs_targets


# [2026-11-24 使用者] 三線平日順序(0=週一;前面的優先)。
#   最後一層:只在前面各層(見 refine_vs)都已最佳的排法之間挑。
# [2026-12-22 使用者] 改成【預設值】:設定頁可自訂週一～週五每天最多兩位,也可不指定。
PREFERRED = {0: ("T", "F"), 1: ("R",), 2: ("S",), 3: ("L", "U")}
#: config.json 的鍵：{"0": ["T", "F"], ..., "4": []}（0＝週一）。
#: 沒有這個鍵或缺某一天 → 用預設；空清單 → 那天不指定。
CONFIG_KEY = "vs_weekday_priority"
WEEKDAYS = range(5)
MAX_PER_DAY = 2
# 第一順位 3 分、第二順位 2 分:有偏好的人值 > 沒有;兩人都可以時取前者。
_RANK_POINTS = (3, 2)


def validate_priority(raw) -> None:
    """設定值的形狀不對就拋 ValueError(說得出哪裡不對,不默默當沒設)。"""
    if not isinstance(raw, dict):
        raise ValueError("三線平日優先順序不是物件")
    for key, codes in raw.items():
        if key not in {str(w) for w in WEEKDAYS}:
            raise ValueError(f"三線平日優先順序的星期不正確（{key!r}）")
        if not isinstance(codes, list) or not all(
                isinstance(c, str) and c.strip() for c in codes):
            raise ValueError(f"三線平日優先順序：週{'一二三四五'[int(key)]}不是代號清單")
        if len(codes) > MAX_PER_DAY or len(set(codes)) != len(codes):
            raise ValueError(f"三線平日優先順序：週{'一二三四五'[int(key)]}"
                             f"最多 {MAX_PER_DAY} 位且不可重複")


def priority_from_config(cfg: dict) -> dict:
    """config → {0..4: (代號, ...)}，前面的優先。"""
    return read_priority(cfg)[0]


def read_priority(cfg: dict) -> tuple:
    """→ (順序, 錯誤說明)。設定值壞掉時用預設順序並記 log:它只是最後一層的偏好,
    不可以因此讓值班頁打不開或整份設定不能存;設定頁會顯示錯誤,按儲存即修復。"""
    raw = cfg.get(CONFIG_KEY)
    error = ""
    if raw is None:
        raw = {}
    try:
        validate_priority(raw)
    except ValueError as exc:
        logging.warning("[roster] 三線平日優先順序設定無效，暫用預設：%s", exc)
        raw, error = {}, str(exc)
    return {w: tuple(raw.get(str(w), PREFERRED.get(w, ()))) for w in WEEKDAYS}, error


def priority_to_config(order: dict) -> dict:
    return {str(w): list(order.get(w, ())) for w in WEEKDAYS}


def rename_in_config(cfg: dict, old_id: str, new_id: str) -> bool:
    """改代號時一起改；→ 有沒有動到。

    新代號原本若留在順序裡(預設值或已離開的人),那不是這位醫師的設定,先拿掉。"""
    before = priority_from_config(cfg)
    after = {w: tuple(new_id if c == old_id else c for c in codes if c != new_id)
             for w, codes in before.items()}
    if after == before:
        return False
    cfg[CONFIG_KEY] = priority_to_config(after)
    return True


def weekday_order(ctx, d) -> tuple:
    """這一天的優先醫師(只列本月在名單上的人)；國定假日、週末沒有。"""
    if d in ctx.holidays:
        return ()
    order = PREFERRED if ctx.weekday_priority is None else ctx.weekday_priority
    members = set(ctx.member_ids())
    return tuple(p for p in order.get(d.weekday(), ()) if p in members)


def _weekday_points(d, member_id, holidays, priority=None) -> int:
    order = (PREFERRED if priority is None else priority).get(d.weekday(), ())
    if d in holidays or member_id not in order:
        return 0
    return _RANK_POINTS[order.index(member_id)]


def _cumulative_deviation(model, x, ctx):
    """[2026-11-24 使用者] 年度週末:(已值＋本月 − 目標) 平方和 → (算式, 計分函式)。

    用平方:少兩次的人要比少一次的人先補(絕對值會把兩者看成一樣好)。"""
    blocks = counted_blocks(ctx.blocks, ctx.weekend_exempt, ctx.holidays)
    targets = vs_targets(ctx, len(blocks))
    if not targets or not blocks:
        return None
    # (已值＋n−目標)² 去掉與 n 無關的常數,再乘公分母 → 精確整數,不因捨入變成同分
    gaps = {p: int(ctx.weekend_prior.get(p, 0)) - Fraction(t).limit_denominator(100_000)
            for p, t in targets.items()}
    scale = lcm(*(g.denominator for g in gaps.values()))
    costs = {p: [int(scale * (n * n + 2 * n * g)) for n in range(len(blocks) + 1)]
             for p, g in gaps.items()}
    terms = []
    for p, table in costs.items():
        count = model.NewIntVar(0, len(blocks), f"vs_year_n_{p}")
        model.Add(count == sum(x[b.saturday, p] for b in blocks))
        cost = model.NewIntVar(min(table), max(table), f"vs_year_{p}")
        model.AddElement(count, table, cost)
        terms.append(cost)
    return sum(terms), lambda a: sum(
        table[sum(a[b.saturday, p] for b in blocks)] for p, table in costs.items())


#: [2026-11-28 使用者] 為了週末排得更平均,點數偏差總和最多可以比最佳多 2 點
#: (scale 100 → 200);差額照常進帳本,之後的月份再還。
POINT_SLACK = 200


def _point_terms(mc, ctx):
    """點數偏差(與 PointBalanceRule 同一套) → (算式, 計分函式);一人 → None。"""
    from .model import day_point  # noqa: PLC0415
    from .rules import PointBalanceRule  # noqa: PLC0415
    terms = PointBalanceRule().objective_terms(mc, ctx)
    if not terms:
        return None
    total = ctx.total_points()
    n = len(ctx.members)
    targets = {m.id: round(100 * (total / n - float(ctx.ledger.get(m.id, 0.0))))
               for m in ctx.members}
    pts = {d: day_point(d, ctx.holidays, ctx.params) * 100 for d in ctx.days}

    def score(a):
        return sum(abs(sum(pts[d] * a[d, m.id] for d in ctx.days) - targets[m.id])
                   for m in ctx.members)
    return sum(var for var, _w in terms), score


def point_floor(ctx) -> int:
    """點數偏差總和(scale 100)在任何排法下都不可能更小的下限。

    只是把「總點數固定、每人點數是整數」講給求解器聽:不刪掉任何排法,但少了它,
    有些月份 20 秒內證不出最佳 → refine_vs 整段(週末、點數、平日優先)都沒做。"""
    total, n = ctx.total_points(), len(ctx.members)
    targets = [round(100 * (total / n - float(ctx.ledger.get(m.id, 0.0))))
               for m in ctx.members]
    got = [0] * n
    for _ in range(total):              # 每次把 1 點給最划算的人(凸函數 → 貪婪即最佳)
        i = min(range(n), key=lambda k: abs(100 * (got[k] + 1) - targets[k])
                - abs(100 * got[k] - targets[k]))
        got[i] += 1
    return sum(abs(100 * g - t) for g, t in zip(got, targets, strict=True))


def tighten_points(model, ctx, objective) -> None:
    """把 `point_floor` 加進模型(點數項＝權重 POINT_WEIGHT 的那幾項)。"""
    from .rules import POINT_WEIGHT  # noqa: PLC0415
    devs = [var for var, weight in objective if weight == POINT_WEIGHT]
    if len(devs) == len(ctx.members):
        model.Add(sum(devs) >= point_floor(ctx))


def _long_run_terms(mc, ctx):
    """連值 4、5 天的懲罰(與 ConsecutiveDutyRule 同權重) → (算式, 計分函式)。"""
    from .rules import ConsecutiveDutyRule  # noqa: PLC0415
    rule = ConsecutiveDutyRule()
    floor = min(rule.RUN4_WEIGHT, rule.RUN5_WEIGHT)
    terms = [(var, w) for var, w in rule.objective_terms(mc, ctx) if w >= floor]
    weight = {4: rule.RUN4_WEIGHT, 5: rule.RUN5_WEIGHT}
    in_month = set(ctx.days)
    windows = [(win, length) for win, length in rule._windows(ctx) if length >= 4]

    def score(a):
        total = 0
        for m in ctx.members:
            for win, length in windows:
                days = [d for d in win if d in in_month]
                if not days or any(ctx.prev_tail.get(d) != m.id
                                   for d in win if d not in in_month):
                    continue
                if all(a[d, m.id] for d in days):
                    total += weight[length]
        return total
    return sum(var * w for var, w in terms), score


def _open_terms(objective, balance) -> list:
    """主目標中,還沒被前面各層固定的項。"""
    from .rules import POINT_WEIGHT, ConsecutiveDutyRule  # noqa: PLC0415
    done = {ConsecutiveDutyRule.RUN4_WEIGHT, ConsecutiveDutyRule.RUN5_WEIGHT}
    if balance:
        done.add(POINT_WEIGHT)
    return [(var, weight) for var, weight in objective if weight not in done]


def refine_vs(model, solver, cp_model, status, objective, x, ctx):
    """VS 主目標解完之後,依使用者定的順序逐層挑(2026-11-28 使用者定案):

    連值 4、5 天不變差 → 年度週末累計最接近目標 → 本月週末最平均 → 點數最平
    (整段點數偏差總和最多比原本多 POINT_SLACK)→ 其餘原目標(班數平均、連值 3 天)
    → 平日偏好。週末一律只算週六＋週日(春節等不計入的週末段不算)。

    主目標逾時(只有可行解)時照樣逐層改善,但點數不准比手上這份更差:
    手上這份可能本來就不是最佳,不能再疊 POINT_SLACK。"""
    if (ctx.scope != "vs" or not ctx.members
            or status not in (cp_model.OPTIMAL, cp_model.FEASIBLE)):
        return None
    slack = POINT_SLACK if status == cp_model.OPTIMAL else 0
    from .solve_rvs import _ModelCtx  # noqa: PLC0415
    mc = _ModelCtx(model, x)
    anchors = [b.saturday for b in counted_blocks(ctx.blocks, ctx.weekend_exempt,
                                                  ctx.holidays)]
    maximum = model.NewIntVar(0, len(anchors), "vs_weekend_max")
    minimum = model.NewIntVar(0, len(anchors), "vs_weekend_min")
    history = []
    for m in ctx.members:
        count = sum(x[d, m.id] for d in anchors)
        model.Add(maximum >= count)
        model.Add(minimum <= count)
        history.append(count * ctx.prev_weekend_counts.get(m.id, 0))
    points = {(d, m.id): v for d in ctx.days for m in ctx.members
              if (v := _weekday_points(d, m.id, ctx.holidays, ctx.weekday_priority))}
    weekday = [-v * x[key] for key, v in points.items()]
    cumulative = _cumulative_deviation(model, x, ctx)
    balance = _point_terms(mc, ctx)
    long_runs = _long_run_terms(mc, ctx)
    # 輪到「其餘原目標」時,點數與連值 4、5 天已經固定成常數 → 只留還沒決定的項
    # (班數平均、連值 3 天):最佳解相同,但不會因為帶著大權重而證不完。
    primary = sum(var * weight for var, weight in _open_terms(objective, balance))
    # Preserve a usable preceding solution if a lower-priority solve times out.
    saved = {key: solver.Value(var) for key, var in x.items()}

    def counts(a):
        return {m.id: sum(a[d, m.id] for d in anchors) for m in ctx.members}

    def year(a):
        if cumulative:
            return cumulative[1](a)
        return sum(n * ctx.prev_weekend_counts.get(p, 0) for p, n in counts(a).items())

    def spread(a):
        c = counts(a).values()
        return max(c) - min(c)

    weekend = [(year, cumulative[0] if cumulative else sum(history)),
               (spread, maximum - minimum)]
    if not cumulative:
        # 沒有年度資料(正式排班一律有)時沿用舊順序:先本月平均,再看上月誰值過。
        weekend.reverse()
    scorers = [long_runs[1], weekend[0][0], weekend[1][0],
               balance[1] if balance else (lambda _a: 0),
               None,                                      # 其餘原目標:只收最佳解
               lambda a: -sum(v * a[key] for key, v in points.items())]
    expressions = [long_runs[0], weekend[0][1], weekend[1][1],
                   balance[0] if balance else 0, primary, sum(weekday)]
    if balance:
        model.Add(balance[0] <= balance[1](saved) + slack)

    def better(candidate, upto):
        for score in scorers[:upto + 1]:
            if score is None:
                continue
            a, b = score(candidate), score(saved)
            if a != b:
                return a < b
        return True

    for index, expression in enumerate(expressions):
        if isinstance(expression, int):
            continue
        scorer = scorers[index]
        if scorer is not None:
            model.Add(expression <= scorer(saved))
        model.Minimize(expression)
        for key, var in x.items():
            model.AddHint(var, saved[key])
        next_status = solver.Solve(model)
        if next_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return saved
        candidate = {key: solver.Value(var) for key, var in x.items()}
        if scorer is None:
            if next_status != cp_model.OPTIMAL:
                return saved
            saved = candidate
        elif better(candidate, index):
            saved = candidate
        if next_status != cp_model.OPTIMAL:
            return saved
        model.Add(expression == solver.Value(expression))
        model.ClearHints()
    return saved
