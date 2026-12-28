# -*- coding: utf-8 -*-
"""匯出共用純函式（供 export_xlsx / export_docx）：統計、檔名、請假摘要。"""
from __future__ import annotations

from cmuh_common.roster.model import (
    STUDENT_SESSIONS, day_point, is_weekend, roc, week_matrix,
)
from cmuh_common.roster.solve_day import BIOPSY, PHOTO, REST, TREATMENT

WD_CN = "一二三四五六日"                       # 週一..週日


def member_tally(block: dict, holidays: set, params) -> dict:
    """{member_id: {"wd":平日班,"we":假日班,"pt":點數}}。block 為 build_export 的
    scope 區塊（含 members / duty）。

    RF-11：duty 中「已不在目前 config 名單」的值班者（換血/改 id 後匯出歷史月）也會
    被動態納入——否則月曆頁印得出人、結算頁卻整列消失，對帳時數字對不上。

    codex(33d8ecd)：平日的國定假日也算「假日班」——它在月曆被標假日、點數也以假日計，
    結算表的平日/假日欄需一致（否則國定假日班被誤記進平日欄）。
    """
    out = {mid: {"wd": 0, "we": 0, "pt": 0} for mid in block["members"]}
    for d, p in block["duty"].items():
        t = out.setdefault(p, {"wd": 0, "we": 0, "pt": 0})
        if is_weekend(d) or d in holidays:      # 週末或國定假日 → 假日班
            t["we"] += 1
        else:
            t["wd"] += 1
        t["pt"] += day_point(d, holidays, params)
    return out


def leaves_summary(block: dict) -> str:
    """請假摘要字串：'甲(7/3、7/10)　乙(7/20)'（無則空字串）。"""
    parts = []
    for mid, ds in block["leaves"].items():
        if not ds:
            continue
        name = block["names"].get(mid, mid)
        dd = "、".join(f"{d.month}/{d.day}" for d in ds)
        parts.append(f"{name}({dd})")
    return "　".join(parts)


def default_filename(data: dict, ext: str) -> str:
    """民國年檔名，如 '115年07月班表.xlsx'。ext 含點（'.xlsx'/'.docx'）。"""
    return f"{roc(data['year'])}年{data['month']:02d}月班表{ext}"


def title_text(data: dict) -> str:
    return f"中國醫藥大學附設醫院 皮膚部　{roc(data['year'])}年{data['month']:02d}月 值班表{'' if data.get('finalized', True) else '（未定案）'}"


# ── PGY / Clerk 日排班匯出（RS-01） ─────────────────────────────────────────
def _fmt_day_cell(slotmap: dict) -> str:
    """把某(日,時段)的 {slot: [成員]} 排成 '照光:A 治療室:B 101:C 切片室:D' 字串。
    順序：照光→治療室→跟診房(數字/字典序)→切片室→放假；空格省略。純函式。"""
    if not slotmap:
        return ""
    rooms = sorted(k for k in slotmap
                   if k not in (PHOTO, TREATMENT, BIOPSY, REST))
    parts = []
    for slot in (PHOTO, TREATMENT, *rooms, BIOPSY, REST):
        members = slotmap.get(slot)
        if members:
            parts.append(f"{slot}:{'、'.join(members)}")
    return " ".join(parts)


def day_grid_rows(day_slots: dict, year: int, month: int) -> list:
    """PGY/Clerk 週格網（供 export_xlsx / export_docx 共用的純函式）。

    回傳每週一塊（僅含週一~週五；整週皆空的週略過）：
      {"weekdays": [週一..週五 date|None],
       "sessions": [(時段, [該時段週一..週五格字串 ×5]), ...]}
    格字串見 _fmt_day_cell。學生不排週末，故只取每列前五欄。"""
    day_slots = day_slots or {}
    blocks: list = []
    for week in week_matrix(year, month):
        weekdays = list(week[:5])                        # 週一..週五
        sessions = []
        for sess in STUDENT_SESSIONS:
            cells = []
            for d in weekdays:
                slotmap = ((day_slots.get(d.isoformat()) or {}).get(sess) or {}
                           if d is not None else {})
                cells.append(_fmt_day_cell(slotmap))
            sessions.append((sess, cells))
        if any(c for _s, cs in sessions for c in cs):    # 該週有任一格有內容才輸出
            blocks.append({"weekdays": weekdays, "sessions": sessions})
    return blocks


#: [2026-11-28 使用者] 匯出班表附的三線週末表(跟在輪期間平均份比)。
VS_WEEKEND_TITLE = "三線週末值班（本週期到本月底；跟在輪期間的平均份比）"
VS_WEEKEND_HEADS = ("主治醫師", "開始輪值", "已值（含本月）", "應值", "差額")
VS_WEEKEND_NOTE = ("週六＋週日算 1 次（國定假日落在週六日照算，春節不算）。"
                   "已值與應值都算到本月底（含本月班表）；應值＝從開始輪值那個月起，每個週末由當時在輪的人平分；"
                   "差額＝已值−應值，大家都在 0 附近就是平均。")


def vs_weekend_rows(data: dict) -> list:
    """→ [(主治醫師, 開始輪值, 至今已值, 至今應值, 差額字串)]；沒有資料 → []。"""
    fair = data.get("vs_weekend") or {}
    vs = data.get("vs") or {}
    out = []
    for mid in vs.get("members") or []:
        row = fair.get(mid)
        if not row:
            continue
        start = row.get("start")
        out.append((vs.get("names", {}).get(mid, mid),
                    f"{int(start[:4])}/{int(start[5:7])}" if start else "—",
                    row["so_far"], row["expected"], f"{row['diff']:+.1f}"))
    return out
