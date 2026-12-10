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
    assert lines[3][0] == "s2_bai_pinky" and "勾住了你的小指" in lines[3][1]   # 雨停,換成勾小指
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
    "s2_bai_backhug": "她從背後抱住你",
    "s2_lin_kiss": "值班手機在桌上震動",
    "s2_zhu_lastbeat": "跳到一半，她停下來", "s2_zhu_invite": "這裡沒有黃線",
    "s2_xia_kiss": "他吻得很笨拙", "s2_xia_door": "手插在口袋裡，不肯走",
    "s2_su_kiss": "星空剛好轉到銀河", "s2_cheng_kiss": "傘歪了",
    "s2_cheng_night": "他煮了晚餐", "s2_liao_night": "你枕在她的腿上", "s2_shen_kiss": "捲尺啪的一聲收回去",
    "s2_shen_night": "兩張椅子", "s2_tao_kiss": "沾滿泥的手捧住你的臉",
    "s2_gu_m_kiss": "熱可可的甜味", "s2_gu_m_night": "很大，很空", "s2_mai_kiss": "那個吻很慢", "s2_lu_kiss": "一開始很兇",
    "s2_fang_night": "她在家裡彈吉他給你聽", "s2_wen_kiss": "演奏廳很安靜", "s2_wen_night": "你坐在旁邊的沙發上",
    "s2_he_kiss": "她坐在流理台上",
    # 白芷與祝映禾的親密分鏡加筆(勾小指、領舞、吻後神情;答應留下來以後的 s2_bai_waist 不接)
    "s2_bai_pinky": "勾住了你的小指", "s2_bai_afterkiss": "這次，不准停", "s2_zhu_pinky": "勾住你的小指",
    "s2_zhu_waist": "把你一起帶進音樂裡", "s2_zhu_afterkiss": "這次，是我自己決定的",
}


def _line_of(cg):
    s = _story()
    hits = [n for ch in s.mod.CHAPTERS for n in ch
            if n[0] in ("n", "s") and isinstance(n[-1], dict) and n[-1].get("cg") == cg]
    assert len(hits) == 1, (cg, len(hits))
    return hits[0][-2]


def test_every_listed_picture_is_packed_and_starts_on_its_line():
    assert len(FROM_LIST) == 41
    for cg, words in FROM_LIST.items():
        assert cg_pack.has(cg), cg
        assert words in _line_of(cg), (cg, _line_of(cg))


def test_night_scenes_stay_heart_racing_not_intimate():
    """使用者 2026-12-10:不用放太多過度親密的,只要臉紅心動。過夜那段(說要留下來以後)不再加新的圖,
    清單資料夾裡的那幾張不打包。"""
    import importlib.util
    root = os.path.join(os.path.dirname(__file__), "..")
    spec = importlib.util.spec_from_file_location("romance_cg_pack", os.path.join(root, "scripts", "romance_cg_pack.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert "s2_bai_waist" in mod.NOT_IN_GAME
    for cg in mod.NOT_IN_GAME | {"s2_bai_kitchen", "s2_zhu_tiptoe"}:
        assert not cg_pack.has(cg) and cg not in engine.CG_IDS, cg
    for p in ("lin", "zhu", "xia", "su", "cheng", "liao", "shen", "tao", "gu_m", "mai", "lu", "fang", "wen", "he"):
        lines, v = _span(f"{p}4y")
        assert {c for c, _t in lines} == {""} and v.kind == "ending", p
    lines, _v = _span("bai4y")
    assert [c for c, _t in lines] == ["s2_bai_night", "", "", ""]      # 上午的「撞到桌角的笑」照舊
    lines, _v = _span("zhu3k")
    assert [c for c, _t in lines] == ["s2_zhu_kiss", "s2_zhu_kiss", "s2_zhu_afterkiss"]   # 吻後抬眼


def test_each_home_has_its_own_painted_background():
    from cmuh_common.romance import scenes
    s = _story()
    used = {n[1] for ch in s.mod.CHAPTERS for n in ch if n[0] == "bg"}
    homes = {"bai", "lin", "zhu", "xia", "su", "cheng", "liao", "gu_m", "mai", "lu", "fang", "wen", "he"}
    assert {f"home_{p}" for p in homes} <= used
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


def test_slow_dates_go_out_instead_of_showing_the_home():
    """外審第 1 輪:第三次約會選慢慢來,第四次是出門(音樂會、唱片行…),背景不能是對方的家。"""
    expect = {"bai": "home_bai", "zhu": "s2_dance", "su": "s2_breakfast", "cheng": "s2_river", "liao": "s2_records",
              "tao": "s2_ot", "gu_m": "s2_breakfast", "mai": "s2_river", "lu": "s2_river", "fang": "s2_live",
              "wen": "concert_hall", "he": "s2_fruit", "lin": "s2_river", "xia": "s2_breakfast", "shen": "office"}
    for p, scene in expect.items():
        s = _story()
        ci, pi = _label(s, f"{p}4slow")
        s.ch, s.pos = ci, pi
        assert s.view().kind == "say" and s.bg == scene, (p, s.bg)
        # 沒選慢慢來:這一章從對方的家(或工作室)開始
        s = _story()
        ci, pi = _label(s, f"d4_{p}")
        s.ch, s.pos = ci, pi
        s.view()
        assert s.bg == {"shen": "office", "tao": "s2_ot"}.get(p, f"home_{p}"), (p, s.bg)


def test_saves_from_this_morning_keep_their_place():
    """外審第 2 輪:第 3 版存檔只差最後一章插了場景節點;位置換算後原地接著玩,不回章首(不會重複算心動、重選路線)。"""
    from cmuh_common.romance import script_s2
    assert script_s2.SCRIPT_REV == 4
    s = _story()
    s.ch, s.pos = 8, 120
    s.stats["bai"] = 4
    s.flags |= {"route_bai", "date_bai"}
    d = s.to_dict()
    d["srev"] = 3
    t = engine.Story.from_dict(d)
    assert t is not None and (t.ch, t.pos) == (8, 120) and t.stats["bai"] == 4 and "route_bai" in t.flags
    # 最後一章:第 3 版的每個位置換到同一句(插進去的只有「慢慢來」的場景節點)
    order = script_s2._rev3_positions()
    last = script_s2.CHAPTERS[-1]
    assert len(order) == script_s2.OLD_CHAPTER_LENGTHS[3][-1] + 1 == len(set(order))
    added = [j for j in range(len(last)) if j not in set(order)]
    assert len(added) == 15 and all(last[j][0] == "bg" and last[j - 1][1].endswith("4slow") for j in added)
    ci, pi = _label(_story(), "wen4y")
    old = order.index(pi + 1)                    # 第 3 版裡「留下來」之後第一句的位置
    s = _story()
    s.ch, s.pos = ci, pi + 1
    s.flags |= {"route_wen", "close_wen"}
    d = s.to_dict()
    d["srev"], d["pos"] = 3, old
    t = engine.Story.from_dict(d)
    assert t is not None and t.pos == pi + 1 and "close_wen" in t.flags
    assert t.view().text == s.view().text
    # 外審第 3 輪:出門約會中途存的檔,讀回來是約會地點,不是存檔裡的舊背景
    for who, scene, branch in (("lin", "s2_river", "4slow"), ("xia", "s2_breakfast", "4slow"),
                               ("wen", "home_wen", "4y")):
        ci, pi = _label(_story(), f"{who}{branch}")
        new_pos = next(j for j in range(pi, len(last)) if last[j][0] in ("n", "s"))
        d = _story().to_dict()
        d.update(srev=3, ch=ci, pos=order.index(new_pos), bg="home_night")
        t = engine.Story.from_dict(d)
        assert t is not None and t.pos == new_pos and t.view().bg == scene, (who, t.bg)
    ci, pi = _label(_story(), "d2_liao")                 # 前面的章節:廖予青家裡的第二次約會
    nodes = script_s2.CHAPTERS[ci]
    first = next(j for j in range(pi, len(nodes)) if nodes[j][0] in ("n", "s"))
    d = _story().to_dict()
    d.update(srev=3, ch=ci, pos=first, bg="home_night")
    t = engine.Story.from_dict(d)
    assert t is not None and t.pos == first and t.view().bg == "home_liao"
    d["pos"] = 335                               # 第 3 版這一章只有 334 個節點:壞檔
    assert engine.Story.from_dict(d) is None
