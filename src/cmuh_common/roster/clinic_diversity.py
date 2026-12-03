"""Course-local doctor diversity, subordinate to attendance and special duties."""
from collections import Counter
from datetime import date

from .held import is_held
from .pgy_solo import solo_session_locked
from .solve_day import (
    REST, STUDENT_SESSIONS, TWO_PGY_PHOTO_ONLY,
    arbitration_order, day_owner_batch, is_follow_slot,
)


def balance_clinics(inp, slots, *, control=None):
    """Improve distinct doctors, then repeated-doctor balance, then room balance.

    Same-session moves/swaps preserve attendance exactly. A morning/afternoon
    move is allowed only within the same day, through existing REST positions,
    and only for a strict doctor improvement. This preserves individual daily,
    weekly and course counts, all special duties, and family requirements.
    The lexicographically decreasing integer potential ensures termination.

    [2026-11-26 使用者] 指定多跟醫師排在最前面:各類別(Clerk ＞ 家醫科 ＞ 外訓 ＞ PGY)
    的「離目標還差幾次」平方和依序比較(差得多的人先補)。被指定的人可以因此少跟一位
    其他醫師,但原本有跟其他醫師的話至少留一次;被換走的人仍不可少跟一位不同醫師。
    """
    order = arbitration_order(inp)

    def key(d, p):
        for scope, people in (("pgy", inp.pgy_roster), ("family", inp.family_roster),
                              ("external", inp.external_roster)):
            if p in people:
                return scope, inp.ym, p
        batch = day_owner_batch(order, d)
        return ("clerk", batch.id, p) if batch and p in batch.members else None

    def doctor(d, s, r):
        return inp.clinic_doctors.get(d, {}).get(s, {}).get(r, "")

    def pinned(d, r, p):
        return p in inp.apply_pref and r == "101" and d.weekday() in (1, 4)

    def can_change_session(d, s, t, p):
        if p in inp.family_roster:
            return False
        if solo_session_locked(inp, d, s, t, p):     # [2026-12-03] 勾選的時段不搬
            return False
        if p in inp.pgy_roster and len(set(inp.pgy_roster)) == 2:
            return ((d.weekday(), s) in TWO_PGY_PHOTO_ONLY) == ((d.weekday(), t) in TWO_PGY_PHOTO_ONLY)
        return True

    from .doctor_prefs import SCOPES
    prefs: dict = {}
    for pref in getattr(inp, "doctor_prefs", ()) or ():
        prefs.setdefault(pref.key, []).append((pref.doctor, pref.target))
    preferred = {k: {doc for doc, _ in v} for k, v in prefs.items()}
    rooms_count, doctors_count = Counter(), Counter()
    follow_total, seen = Counter(), {}
    sources = {iso: ss for iso, ss in inp.prior_sessions.items() if iso[:7] < inp.ym}
    sources.update({iso: ss for iso, ss in inp.course_fixed.items() if iso[:7] > inp.ym})
    sources.update({iso: ss for iso, ss in slots.items() if iso[:7] == inp.ym})
    for iso, sessions in sorted(sources.items()):
        try:
            d = date.fromisoformat(iso)
        except (ValueError, TypeError):
            continue
        if d.weekday() >= 5 or (iso[:7] == inp.ym and d not in inp.grid):
            continue
        if not isinstance(sessions, dict):
            continue
        for s, cells in sessions.items():
            if s not in STUDENT_SESSIONS or not isinstance(cells, dict):
                continue
            for r, people in cells.items():
                if not is_follow_slot(r) or (iso[:7] == inp.ym and r not in inp.grid[d].get(s, [])):
                    continue
                for p in people or []:
                    k = key(d, p)
                    if k is None or (iso[:7] != inp.ym and k[0] != "clerk"):
                        continue
                    if iso[:7] < inp.ym and p in inp.prior_pgy:
                        continue
                    rooms_count[k, r] += 1
                    follow_total[k] += 1
                    if (name := doctor(d, s, r)):
                        doctors_count[k, name] += 1
                        seen.setdefault(k, set()).add(name)

    def short(k, name, goal, change=0):
        """離目標還差幾次;沒填次數＝盡量多(以這個人的跟診總數為上限)。"""
        return max(0, (goal or follow_total[k]) - doctors_count[k, name] - change)

    def other_doctors(k, dc):
        """被指定的人跟的【其他】醫師有幾位(換完之後)。"""
        names = seen.get(k, set()) | {n for (kk, n) in dc if kk == k}
        return sum(doctors_count[k, n] + dc.get((k, n), 0) > 0
                   for n in names if n not in preferred.get(k, ()))

    def delta(counter, changes):
        return sum(2 * counter[k] * n + n * n for k, n in changes.items())

    def streak(sequence):
        total, length, previous = 0, 0, None
        for _, _, room in sequence:
            if room == previous:
                length += 1
            else:
                total += length * length
                previous, length = room, 1
        return total + length * length

    while True:
        if control is not None:
            control.checkpoint("平均跟診醫師")
        sequences = {}
        for iso, ss in sorted(slots.items()):
            try:
                dd = date.fromisoformat(iso)
            except (ValueError, TypeError):
                continue
            if dd not in inp.grid or dd.weekday() >= 5 or iso[:7] != inp.ym:
                continue
            for session in STUDENT_SESSIONS:
                for room, members in ss.get(session, {}).items():
                    if is_follow_slot(room) and room in inp.grid[dd].get(session, []):
                        for person in members:
                            sequences.setdefault(key(dd, person), []).append((dd, session, room))
        best, best_score = None, (0,) * (len(SCOPES) + 4)
        for d in sorted(inp.grid):
            if control is not None:
                control.checkpoint("平均跟診醫師")
            iso = d.isoformat()
            if iso[:7] != inp.ym or d.weekday() >= 5:
                continue
            for s in STUDENT_SESSIONS:
                if s in inp.locked.get(iso, {}):
                    continue
                source = slots.get(iso, {}).get(s, {})
                for r in sorted(set(inp.grid[d].get(s, []))):
                    for p in sorted(source.get(r, [])):
                        kp = key(d, p)
                        if kp is None or pinned(d, r, p) or is_held(inp, iso, s, p):
                            continue
                        for t in (s,) + tuple(ss for ss in STUDENT_SESSIONS if ss != s):
                            if t in inp.locked.get(iso, {}) or is_held(inp, iso, t, p):
                                continue
                            dest = slots.get(iso, {}).get(t, {})
                            cross = s != t
                            if cross and (not can_change_session(d, s, t, p) or p not in dest.get(REST, [])):
                                continue
                            for target in sorted(set(inp.grid[d].get(t, []))):
                                if not cross and r == target:
                                    continue
                                a, b = doctor(d, s, r), doctor(d, t, target)
                                if (a and not b) or (cross and a == b):
                                    continue  # Do not reward replacing a known doctor with an unknown one.
                                others = list(sorted(dest.get(target, [])))
                                if len(others) < inp.capacity:
                                    others.append(None)
                                for q in others:
                                    if q is not None and b and not a:
                                        continue  # A swap must not send the other person to an unknown doctor.
                                    kq = key(d, q) if q is not None else None
                                    if q == p or (q is not None and (kq is None or pinned(d, target, q)
                                                                     or is_held(inp, iso, t, q)
                                                                     or is_held(inp, iso, s, q))):
                                        continue
                                    if cross and q is not None and (not can_change_session(d, t, s, q) or q not in source.get(REST, [])):
                                        continue
                                    rc, dc = Counter(), Counter()
                                    for k, old_r, new_r, old_doc, new_doc in (
                                            (kp, r, target, a, b), (kq, target, r, b, a)):
                                        if k is None:
                                            continue
                                        rc[k, old_r] -= 1
                                        rc[k, new_r] += 1
                                        if old_doc:
                                            dc[k, old_doc] -= 1
                                        if new_doc:
                                            dc[k, new_doc] += 1
                                    unique = Counter()
                                    for (k, name), n in dc.items():
                                        unique[k] += int(doctors_count[k, name] + n > 0) - int(doctors_count[k, name] > 0)
                                    tiers, own, undercut = [0] * len(SCOPES), Counter(), False
                                    for k in {kp, kq} - {None}:
                                        for name, goal in prefs.get(k, ()):
                                            n = dc.get((k, name), 0)
                                            if n:
                                                change = short(k, name, goal, n) ** 2 - short(k, name, goal) ** 2
                                                tiers[SCOPES.index(k[0])] += change
                                                own[k] += change
                                                # 已達標的次數不可再被換到目標以下(同一人的另一筆指定也不行)
                                                undercut |= bool(goal and short(k, name, goal) == 0
                                                                 and short(k, name, goal, n) > 0)
                                    if undercut:
                                        continue
                                    if any(n < 0 and not own[k] < 0 for k, n in unique.items()):
                                        continue  # No person's distinct-doctor coverage is sacrificed.
                                    if any(k in prefs and dc and other_doctors(k, {}) > 0 and other_doctors(k, dc) == 0
                                           for k in {kp, kq} - {None}):
                                        continue  # 被指定的人原本有跟其他醫師 → 至少留一次。
                                    score = (*tiers, -sum(unique.values()), delta(doctors_count, dc),
                                             delta(rooms_count, rc))
                                    width = len(SCOPES)
                                    if cross and score[:width + 2] >= (0,) * (width + 2):
                                        continue
                                    temporal = 0
                                    if score == (0,) * (width + 3) and not cross:
                                        for k, room in ((kp, target), (kq, r)):
                                            if k is not None:
                                                seq = sequences.get(k, [])
                                                changed = [(dd, ss, room if (dd, ss) == (d, s) else rr)
                                                           for dd, ss, rr in seq]
                                                temporal += streak(changed) - streak(seq)
                                    score = (*score, temporal)
                                    if score < best_score:
                                        best_score = score
                                        best = source, dest, r, target, p, q, cross, rc, dc
        if best is None:
            return
        source, dest, r, target, p, q, cross, rc, dc = best
        source[r].remove(p)
        dest.setdefault(target, []).append(p)
        if cross:
            dest[REST].remove(p)
            source.setdefault(REST, []).append(p)
        if q is not None:
            dest[target].remove(q)
            source.setdefault(r, []).append(q)
            if cross:
                source[REST].remove(q)
                dest.setdefault(REST, []).append(q)
        for cells in (source, dest):
            for room in list(cells):
                if not cells[room]:
                    del cells[room]
        rooms_count.update(rc)
        doctors_count.update(dc)
        for (k, name), n in dc.items():
            if n > 0:
                seen.setdefault(k, set()).add(name)
