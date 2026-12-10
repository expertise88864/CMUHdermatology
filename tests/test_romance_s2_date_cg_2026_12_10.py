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
    assert lines[0][0] == "s2_bai_night" and "撞到桌角" in lines[0][1] and lines[1][0] == "s2_bai_kitchen"
    assert v.kind == "ending" and v.cg == ""


def test_other_branches_never_show_these_cgs():
    ours = set(WHERE)
    for label in ("bai2b", "lin2b", "bai3h", "bai3s", "zhu3h", "su3k", "su3s", "liao3h", "liao3s", "tao3k", "tao3h",
                  "mai3k", "mai3h", "fang3h", "fang3s", "he3k", "he3s", "bai4n", "bai4slow"):
        lines, _v = _span(label)
        assert not {c for c, _t in lines} & ours, label


# ── 補圖清單(使用者 2026-12-10 下午,docs/romance/ 的事件圖、背景圖、表情圖)與新劇情候選圖 ──
FROM_LIST = {
    # 認識期與第 9 章:在那一句旁白出現
    "s2_lin_keys": "鑰匙在他指間停了兩秒", "s2_xia_rehearse": "從倒影裡看見你", "s2_su_card": "什麼都沒寫的空白卡",
    "s2_cheng_umbrella": "他的左肩，早就濕透了", "s2_shen_tape": "是你的肩寬", "s2_liao_record": "斷成兩半的唱片封套",
    "s2_gu_m_cocoa": "他把一杯熱可可推到你面前", "s2_tao_cup": "杯耳略偏左的杯子", "s2_mai_finish": "站在河堤的終點線旁邊",
    "s2_lu_water": "換了一瓶沒開過的", "s2_fang_stage": "她抬手遮住嘴，笑場了", "s2_wen_bow": "琴弓停住了",
    "s2_he_peach": "熟透的那顆桃子放進你手裡", "s2_bench_new": "木頭扶手接住了它斑駁的椅腳",
    "s2_phone_msg": "口袋裡的手機震了一下",
    # 約會線
    "s2_bai_backhug": "她從背後抱住你", "s2_bai_kitchen": "針織外套最下面那顆釦子", "s2_bai_light": "燈是她關的",
    "s2_lin_kiss": "值班手機在桌上震動", "s2_lin_night": "停在領口", "s2_zhu_tiptoe": "兩個人的影子疊在一起",
    "s2_zhu_lastbeat": "跳到一半，她停下來", "s2_zhu_invite": "這裡沒有黃線", "s2_zhu_night": "背碰到臥室的門",
    "s2_xia_kiss": "他吻得很笨拙", "s2_xia_door": "手插在口袋裡，不肯走", "s2_xia_night": "臉埋在你的頸窩",
    "s2_su_kiss": "星空剛好轉到銀河", "s2_su_night": "又停下來看你", "s2_cheng_kiss": "傘歪了",
    "s2_cheng_night": "他煮了晚餐", "s2_liao_night": "你枕在她的腿上", "s2_shen_kiss": "捲尺啪的一聲收回去",
    "s2_shen_night": "兩張椅子", "s2_tao_kiss": "沾滿泥的手捧住你的臉", "s2_tao_night": "走進後面的小房間",
    "s2_gu_m_kiss": "熱可可的甜味", "s2_gu_m_night": "很大，很空", "s2_mai_kiss": "那個吻很慢",
    "s2_mai_night": "延長治療時間", "s2_lu_kiss": "一開始很兇", "s2_lu_night": "撞到門框",
    "s2_fang_night": "她在家裡彈吉他給你聽", "s2_wen_kiss": "演奏廳很安靜", "s2_wen_night": "你坐在旁邊的沙發上",
    "s2_he_kiss": "她坐在流理台上", "s2_he_night": "桃子掉在地上",
}


def _line_of(cg):
    s = _story()
    hits = [n for ch in s.mod.CHAPTERS for n in ch
            if n[0] in ("n", "s") and isinstance(n[-1], dict) and n[-1].get("cg") == cg]
    assert len(hits) == 1, (cg, len(hits))
    return hits[0][-2]


def test_every_listed_picture_is_packed_and_starts_on_its_line():
    assert len(FROM_LIST) == 47
    for cg, words in FROM_LIST.items():
        assert cg_pack.has(cg), cg
        assert words in _line_of(cg), (cg, _line_of(cg))


def test_night_pictures_close_before_the_fade_out_line():
    lines, v = _span("bai4y")
    assert [c for c, _t in lines] == ["s2_bai_night", "s2_bai_kitchen", "s2_bai_kitchen", "s2_bai_light"]
    assert v.kind == "ending" and v.cg == ""
    for label, cg in (("lin4y", "s2_lin_night"), ("xia4y", "s2_xia_night"), ("su4y", "s2_su_night"),
                      ("tao4y", "s2_tao_night"), ("zhu4y", "s2_zhu_night")):
        lines, _v = _span(label)
        assert cg in [c for c, _t in lines] and lines[-1][0] == "", label     # 淡出那一句沒有圖


def test_each_home_has_its_own_painted_background():
    from cmuh_common.romance import scenes
    s = _story()
    used = {n[1] for ch in s.mod.CHAPTERS for n in ch if n[0] == "bg"}
    homes = {"bai", "lin", "zhu", "xia", "su", "cheng", "liao", "gu_m", "mai", "lu", "fang", "wen", "he"}
    assert {f"home_{p}" for p in homes} <= used and "home_night" not in used
    for p in homes:
        assert f"home_{p}" in scenes.SCENES and f"home_{p}" in scenes.DARK and cg_pack.has(f"bg_home_{p}")


def test_blushing_lines_use_the_blush_photo():
    from cmuh_common.romance import photos
    for p in ("bai", "lin", "zhu", "xia", "su", "cheng", "liao", "shen", "tao", "gu_m", "mai", "lu", "fang", "wen", "he"):
        assert photos.photo_name(p, "f", "blush", "s2_bench") == f"ph_{p}_blush"
        assert photos.photo_name(p, "f", "tender", "s2_bench") == f"ph_{p}_close"      # 其他特寫表情不變
    assert photos.photo_name("gu", "m", "blush", "office") == "ph_gu_m_blush"           # 舊線的顧言澈是同一個人
    assert photos.photo_name("gu", "f", "blush", "office") == "ph_gu_f_close"           # 顧言汐沒有害羞照
    assert photos.crop_top("ph_bai_blush") == .05
