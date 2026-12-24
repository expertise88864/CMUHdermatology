"""分院的診不能無聲消失：網址要連得到、沒有開診不算失敗、真的查不到時留著上次的並標明。"""
from datetime import date, timedelta

import bs4
import pytest

import main
from cmuh_common import reg52_contract, reg52_fetch, reg52_parse
from cmuh_common.appt_utils import keep_last_known
from cmuh_common.fetch_resilience import reset_all
from test_no_clinics_2026_12_23 import ask  # noqa: F401  同一套假的院方網頁

TODAY = date.today()
SOON = TODAY + timedelta(days=3)
_DAYS = "".join(f"<td> 星期{d} </td>" for d in "一二三四五六")
_CELLS = "<td>&nbsp;</td>" * 6


def week(cell="&nbsp;"):
    """分院掛號頁的版面；沒有開診時就是這張空白的週表。"""
    rows = "".join(f"<tr><td>{a}<br><br>{b}</td><td>{cell if a == '上' else '&nbsp;'}</td>{'<td>&nbsp;</td>' * 5}</tr>" for a, b in ("上午", "下午", "晚上"))
    return f"<html><body><form name='FrontPage_Form1'><table><tr><td>&nbsp;</td>{_DAYS}</tr>{rows}</table></form></body></html>" + " " * 600


def clinic(branch, count=9, session="上午", **more):
    return {"session": session, "count": count, "room": "", "is_stopped": False, "is_ext": branch is not None, "ext_branch": branch, **more}


@pytest.mark.parametrize("branch", ["east", "huihe", "huisheng", "tcmc", "auh"])
def test_every_branch_is_asked_over_https(branch):
    """東區和惠盛原本寫的是不開放的 80 埠，每次都逾時，惠盛的診從來沒有出現過。"""
    assert reg52_fetch.branch_url(branch).startswith("https://")


@pytest.mark.parametrize("classify", [reg52_contract.classify_branch_html, reg52_contract.classify_auh_html])
def test_a_blank_week_is_an_answer(classify):
    assert classify(week()).ok
    notice = classify("<html><body><table><tr><td>系統維護中，週一上午恢復</td></tr></table></body></html>" + " " * 600)
    assert not notice.ok and notice.blames_remote


@pytest.mark.parametrize("fetch, args", [("_fetch_east_district_reg52_html", ("D1", "甲")), ("_fetch_huisheng_reg52_html", ("D1", "甲"))])
def test_doctors_without_clinics_do_not_stop_the_others(fetch, args):
    class Session:
        asked = 0

        def get(self, *_a, **_k):
            Session.asked += 1
            return type("R", (), {"text": week(), "encoding": "", "raise_for_status": lambda self: None})()
    reset_all()
    for _ in range(5):
        assert getattr(reg52_fetch, fetch)(Session(), *args)
    assert Session.asked == 5
    reset_all()


def test_the_room_is_read_although_branches_write_a_space():
    cell = f"<div class='visitDate'><b>{SOON.year - 1911}/{SOON:%m/%d}</b><div>已掛號：7 人</div>(207 診)</div>"
    found = reg52_parse.parse_huisheng_schedule(bs4.BeautifulSoup(week(cell), "lxml"))
    assert [(c["count"], c["room"], c["ext_branch"]) for c in found[SOON]] == [(7, "207診", "huisheng")]


# ── 真的查不到 ───────────────────────────────────────────────────────
def test_last_known_clinics_stay_and_are_marked():
    now = {SOON: [clinic(None, 20)]}
    before = {SOON: [clinic(None, 15), clinic("huisheng", 8), clinic("huihe", 5)], TODAY - timedelta(days=1): [clinic("huisheng")]}
    assert keep_last_known(now, before, {"huisheng"}, TODAY) == ("huisheng",)
    assert now == {SOON: [clinic(None, 20), clinic("huisheng", 8, unconfirmed=True)]}
    assert "unconfirmed" not in before[SOON][1]


def test_nothing_is_missing_when_the_main_page_already_lists_the_branch():
    now = {SOON: [clinic("east", 30)]}
    assert keep_last_known(now, {SOON: [clinic("east", 8, "下午")]}, {"east"}, TODAY) == ()
    assert now == {SOON: [clinic("east", 30)]}


def test_a_known_day_off_is_not_joined_by_the_old_count():
    now = {SOON: [clinic(None, "休診"), clinic("auh")]}
    assert keep_last_known(now, {SOON: [clinic(None, 15), clinic(None, 4, "晚上")]}, {"main"}, TODAY) == ("main",)
    assert now[SOON][2:] == [clinic(None, 4, "晚上", unconfirmed=True)]


def test_nothing_known_before_is_still_reported():
    assert keep_last_known({SOON: [clinic(None)]}, None, {"tcmc"}, TODAY) == ("tcmc",)


def test_a_whole_update_keeps_the_branch_and_says_so(ask, monkeypatch):  # noqa: F811
    monkeypatch.setattr(main, "_parse_main_hospital_schedule", lambda _soup: {SOON: [clinic(None, 20)]})
    last, asked = ask(cached={SOON: [clinic(None, 15), clinic("east", 8, "下午")]}, east="")
    assert last.missing == ("east",) and last.is_live_final and asked == 1
    assert last.data == {SOON: [clinic(None, 20), clinic("east", 8, "下午", unconfirmed=True)]}
    last, _asked = ask(cached=last.data, east=week())
    assert last.missing == () and last.data == {SOON: [clinic(None, 20)]}
