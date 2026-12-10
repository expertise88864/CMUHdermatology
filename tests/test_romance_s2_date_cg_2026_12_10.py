# -*- coding: utf-8 -*-
"""第二季約會事件圖(使用者 2026-12-10 交付 12 張):只在選到的那個分支出現,分支結束就收起。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cmuh_common.romance import cg_pack, engine  # noqa: E402

# 演出圖 → 它所在的 label(script_s2_dates.py;接圖說明用的就是這些 label)
WHERE = {
    "s2_bai_pocket": "bai2a", "s2_bai_kiss": "bai3k", "s2_bai_night": "bai4y", "s2_lin_shoulder": "lin2a",
    "s2_zhu_kiss": "zhu3k", "s2_zhu_slow": "zhu3s", "s2_su_hug": "su3h", "s2_liao_kiss": "liao3k",
    "s2_tao_slow": "tao3s", "s2_mai_slow": "mai3s", "s2_fang_kiss": "fang3k", "s2_he_hug": "he3h",
}


def _story():
    return engine.Story(engine.Profile(name="測試", me="f", li="m", route=engine.SEASON2))


def _label(s, name):
    for ci, ch in enumerate(s.mod.CHAPTERS):
        for pi, n in enumerate(ch):
            if n[0] == "label" and n[1] == name:
                return ci, pi
    raise KeyError(name)


def _span(label):
    """從 label 開始播,回傳每一句的 (cg, 文字),直到換章或結局。"""
    s = _story()
    s.ch, s.pos = _label(s, label)
    start, out = s.ch, []
    for _ in range(200):
        v = s.view()
        if v.kind != "say" or s.ch != start:
            return out, v
        out.append((v.cg, v.text))
        s.advance()
    raise AssertionError("播不完")


def test_every_delivered_date_cg_is_packed_and_used_once_in_its_branch():
    for cg, label in WHERE.items():
        assert cg_pack.has(cg) and cg in engine.CG_IDS, cg
        lines, _v = _span(label)
        shown = [c for c, _t in lines]
        assert cg in shown, (cg, label)
        first = shown.index(cg)
        run = len(shown[first:]) - len("".join("x" if c == cg else "|" for c in shown[first:]).lstrip("x"))
        assert cg not in shown[first + run:], (cg, label)          # 一段連續顯示,不會在後面又冒出來


def test_cg_closes_where_the_moment_ends():
    lines, _v = _span("bai2a")
    assert [c for c, _t in lines][:3] == ["", "s2_bai_pocket", "s2_bai_pocket"]
    assert lines[3][0] == "" and "雨停" in lines[3][1]            # 牽著手走到捷運站:收起
    lines, _v = _span("lin2a")
    assert lines[0][0] == "s2_lin_shoulder" and "五分鐘變成" in lines[-1][1] and lines[-1][0] == ""
    lines, v = _span("bai4y")
    assert lines[0][0] == "s2_bai_night" and "撞到桌角" in lines[0][1] and lines[1][0] == ""
    assert v.kind == "ending" and v.cg == ""


def test_other_branches_never_show_these_cgs():
    ours = set(WHERE)
    for label in ("bai2b", "lin2b", "bai3h", "bai3s", "zhu3h", "su3k", "su3s", "liao3h", "liao3s", "tao3k", "tao3h",
                  "mai3k", "mai3h", "fang3h", "fang3s", "he3k", "he3s", "bai4n", "bai4slow"):
        lines, _v = _span(label)
        assert not {c for c, _t in lines} & ours, label
