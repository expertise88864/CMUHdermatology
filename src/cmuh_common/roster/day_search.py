"""日排班「先給一份、再找更好的」：同一個題目用幾種找法各做一次（使用者 2026-12-28）。

題目、規則和優先順序都在 `course_balance.add_external`，這裡只決定怎麼找。一關一關來：前面的關卡先定下來，後面的才做。

- `PROVEN` 是原本的找法：每一關都要證明沒有更好的才做下一關，證明不了就停，所以有些月份後面幾關完全沒做。
- `QUICK` 每一關只找一下，2 秒左右就有第一份。
- `BETTER` 每一關多找一會兒，證明不了也往下做。

沒有一種在每個月份都最好（研究 21 個虛構月份），所以三種都做，用分數（`scores`，越小越好，先比前面的關卡）留下最好的，
依程式自己的規則就不會比原本的差。每一種重做的結果都一樣。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

QUICK, BETTER, PROVEN = "quick", "better", "proven"
#: 做的順序：先快的，再兩種慢的。
STYLES = (QUICK, BETTER, PROVEN)


@dataclass
class Search:
    """一次求解要用的找法，做完把分數寫回來。"""

    style: str = PROVEN
    want_scores: bool = False
    scores: tuple[int, ...] = ()
    #: 每一關都證明了沒有更好的，不必再用別種找法。
    proven: bool = False
    #: 這個月有東西要找。沒有學員要安排的月份是 False，換找法也不會不同。
    ran: bool = False


def _tries(style: str, last: bool) -> list[tuple[int, float, int]]:
    """一關裡依序試的設定：（線性化程度, 確定性時間, 幾個搜尋器）。證明了就不試下一個。"""
    if style == PROVEN:
        return [(2, 10.0, 1)]
    tries = [(1, 0.5, 1)]
    if style == BETTER:
        tries.append((1, 4.0, 8))
        if last:
            tries.append((2, 2.0, 1))
    return tries


def run_phases(model: Any, phases: tuple, choices: dict, search: Search, *, use_hints: bool,
               control: Any = None, near: dict | None = None) -> tuple[dict | None, bool]:
    """依序把每一關做到最好。回傳（選擇, 有沒有做完）；一份可行的都沒有時，選擇是 None。

    `near`：每個選擇在目前的班表裡是 0 或 1；有給就從那一份開始找。
    """
    from ortools.sat.python import cp_model
    search.ran = True
    found = (cp_model.OPTIMAL, cp_model.FEASIBLE)
    untouched = model.clone() if search.want_scores else None       # 還沒有凍結任何一關，最後算分數用
    everything = [model.get_int_var_from_proto_index(i) for i in range(len(model.proto.variables))]
    solver = cp_model.CpSolver()
    solver.parameters.random_seed = 42

    def hint(variables: Any, values: list[int]) -> None:
        """從這一份開始找；提示不會改變哪些班表可以排。"""
        model.clear_hints()
        for variable in variables:
            model.add_hint(variable, values[variable.index])

    for key, value in (near or {}).items():
        model.add_hint(choices[key], value)
    saved, proven, gave_up = None, True, False
    for index, objective in enumerate(phases):
        if control is not None:
            control.checkpoint(f"安排跟診與切片 {index + 1}/{len(phases)}")
        expression = sum(objective)
        model.minimize(expression)
        best, achieved, status = [], 0, None
        for level, effort, workers in _tries(search.style, index == len(phases) - 1):
            solver.parameters.linearization_level = level
            solver.parameters.max_deterministic_time = effort
            solver.parameters.num_search_workers = workers
            solver.parameters.interleave_search = workers > 1       # 輪流跑，每次的結果才會一樣
            now = control.solve(solver, model) if control is not None else solver.solve(model)
            if now not in found:
                break                                               # 沒有新的，用上一次找到的
            best, achieved, status = list(solver.response_proto.solution), solver.value(expression), now
            if now == cp_model.OPTIMAL:
                break
            if search.style != PROVEN:
                hint(everything, best)
        if status is None:                                          # 時間內連一份可行的都沒有：前面幾關的那一份還是可以用
            proven, gave_up = False, True
            break
        saved = {key: best[variable.index] for key, variable in choices.items()}
        proven = proven and status == cp_model.OPTIMAL
        if not proven and search.style == PROVEN:
            break
        model.add(expression == achieved)
        if search.style != PROVEN:
            hint(everything, best)
        elif use_hints:
            hint(choices.values(), best)
    search.proven = proven
    if untouched is not None and saved is not None:
        search.scores = _scores(untouched, phases, choices, saved, control)
    return saved, proven or search.style != PROVEN and not gave_up


def _scores(model: Any, phases: tuple, choices: dict, saved: dict, control: Any) -> tuple[int, ...]:
    """這一份班表每一關的分數。每種找法停的地方不同，所以固定班表以後重新算，才比得起來。"""
    from ortools.sat.python import cp_model
    for key, variable in choices.items():
        model.add(variable == saved[key])
    solver, scores = cp_model.CpSolver(), []
    solver.parameters.num_search_workers = 1
    for objective in phases:
        expression = sum(objective)
        model.minimize(expression)
        status = control.solve(solver, model) if control is not None else solver.solve(model)
        if status != cp_model.OPTIMAL:
            return ()
        scores.append(solver.value(expression))
    return tuple(scores)
