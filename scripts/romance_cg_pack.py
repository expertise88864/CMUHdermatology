# -*- coding: utf-8 -*-
"""把戀愛遊戲的劇情演出圖(CG)打包成可以走線上更新的文字模組(使用者 2026-12-09 交付 32 張)。

跟 romance_art_pack.py 一樣:診間電腦的更新器只送文字檔,所以每張圖轉成 WebP(品質 88)再 base64,
寫成 `src/cmuh_common/romance/cg_pack/<id>.py`,裡面只有一個字串 DATA。

用法:
    python scripts/romance_cg_pack.py <放演出圖 PNG/WebP 的資料夾>
交付的檔名是中文(人物＋章節＋事件),對照表在 FILES;不在表上的檔案會列出來、不打包。
顧言澈／顧言汐的圖依玩家選的對象性別顯示,打包成 <id>_m / <id>_f。
"""
from __future__ import annotations

import base64
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK_DIR = os.path.join(ROOT, "src", "cmuh_common", "romance", "cg_pack")
CHUNK = 96
MAX_SIDE = 900

# 交付檔名(不含 .png) → 打包名稱。劇本裡用的 id 是去掉 _m/_f 的部分(見各 script 的 {"cg": ...})。
FILES = {
    "顧言澈一章熱可可": "gu1_cocoa_m", "顧言汐一章熱可可": "gu1_cocoa_f",
    "顧言澈三章收吊飾": "gu3_gift_m", "顧言汐三章收吊飾": "gu3_gift_f",
    "周主任顧線一章介紹": "boss_gu1_intro", "林煦一章替後輩開口": "lin_gu1_speak",
    "夏予安顧線二章打趣": "xia_gu2_tease", "梁董顧線四章宴會試探": "inv_gu4_gala",
    "林煦四章邀舞": "lin_gu4_dance", "梁董顧線五章董事會": "inv_gu5_board",
    "陸星野二章熱咖啡": "lu2_coffee", "夏予安陸線五章澄清傳聞": "xia_lu5_rumor", "陸星野七章撥髮": "lu7_hair",
    "沈岸一章轉圖": "shen1_blueprint", "沈岸五章窗光": "shen5_window",
    "喬映一章寫分機": "qiao1_extension", "喬映二章摸後頸": "qiao2_neck",
    "溫弦一章停弓": "wen1_bow", "溫弦三章雨中哼曲": "wen3_hum",
    "寧夏一章放下相機": "ning1_camera", "寧夏四章暗房靠近": "ning4_darkroom",
    "寧夏五章自拍準備": "ning5_timer", "寧夏五章轉頭": "ning5_turn", "周主任寧線五章看展": "boss_ning5_exhibit",
    "白芷四章抓袖": "bai4_sleeve", "白芷四章手機光分支": "bai4_light", "白芷四章借十秒分支": "bai4_lean",
    "白芷五章額頭便利貼": "bai5_note",
    "程遠三章偏傘": "cheng3_umbrella", "程遠三章靠近分支": "cheng3_close", "程遠四章空行事曆": "cheng4_calendar",
    "程遠五章遞卡": "cheng5_card",
    # 入戲細節集(使用者 2026-12-09 交付):情境 → 下一句換特寫。沒列的鏡頭(梁董情境、夏予安與周主任特寫)不用。
    "顧言澈_扶正識別證_情境": "gu2_badge_m", "顧言汐_扶正識別證_情境": "gu2_badge_f",
    "顧言澈_扶正識別證_細節": "gu2_badge_close_m", "顧言汐_扶正識別證_細節": "gu2_badge_close_f",
    "陸星野_凌晨三點的沙發_情境": "lu2_sofa", "陸星野_凌晨三點的沙發_細節": "lu2_sofa_close",
    "白芷_護手霜_情境": "bai2_cream", "白芷_護手霜_細節": "bai2_cream_close",
    "程遠_披外套_情境": "cheng4_coat", "程遠_披外套_細節": "cheng4_coat_close",
    "喬映_凌晨四點的台階_情境": "qiao3_steps", "喬映_凌晨四點的台階_細節": "qiao3_steps_close",
    "沈岸_捲尺收回的瞬間_情境": "shen2_tape", "沈岸_捲尺收回的瞬間_細節": "shen2_tape_close",
    "溫弦_試過第三種松香_情境": "wen3_rosin", "溫弦_試過第三種松香_細節": "wen3_rosin_close",
    "寧夏_頂樓的相機背帶_情境": "ning3_strap", "寧夏_頂樓的相機背帶_細節": "ning3_strap_close",
    "林煦_夜裡的訊息_情境": "lin_gu1_msg", "林煦_夜裡的訊息_細節": "lin_gu1_msg_close",
    "夏予安_晚宴認出你_情境": "xia_gu4_gala", "周主任_把講台交給你_情境": "boss_gu7_podium",
    "梁董_數字漂亮就好_細節": "inv_gu4_close",
    # 成熟向劇情圖集(使用者 2026-12-09 交付,每人一個子資料夾)。bg_* 是手繪背景,由 paint.scene_image 使用。
    "顧言澈_夕陽抵牆_情境": "gu7_wall_m", "顧言澈_夕陽抵牆_細節": "gu7_wall_close_m",
    "顧言澈_領帶與門板_情境": "gu_night_m", "顧言澈_領帶與門板_細節": "gu_night_close_m",
    "顧言澈_熱可可_情境": "gu_morning_m", "顧言澈_熱可可_細節": "gu_morning_close_m",
    "顧言汐_夕陽抵牆_情境": "gu7_wall_f", "顧言汐_夕陽抵牆_細節": "gu7_wall_close_f",
    "顧言汐_領帶與門板_情境": "gu_night_f", "顧言汐_領帶與門板_細節": "gu_night_close_f",
    "顧言汐_熱可可_情境": "gu_morning_f", "顧言汐_熱可可_細節": "gu_morning_close_f",
    "陸星野_指尖停在唇邊_情境": "lu7_lips", "陸星野_指尖停在唇邊_細節": "lu7_lips_close",
    "陸星野_手墊在腦後_情境": "lu_night", "陸星野_手墊在腦後_細節": "lu_night_close",
    "陸星野_第三次鬧鐘_情境": "lu_morning", "陸星野_第三次鬧鐘_細節": "lu_morning_close",
    "沈岸_四點十分_情境": "shen5_kiss", "沈岸_四點十分_細節": "shen5_kiss_close",
    "沈岸_落地窗_情境": "shen_night", "沈岸_落地窗_細節": "shen_night_close",
    "沈岸_晨光肩胛_情境": "shen_morning", "沈岸_晨光肩胛_細節": "shen_morning_close",
    "喬映_雨遮下的衣領_情境": "qiao5_kiss", "喬映_雨遮下的衣領_細節": "qiao5_kiss_close",
    "喬映_抱起來_情境": "qiao_night", "喬映_抱起來_細節": "qiao_night_close",
    "喬映_搶咖啡_情境": "qiao_morning", "喬映_搶咖啡_細節": "qiao_morning_close",
    "溫弦_頂樓捧臉_情境": "wen5_kiss", "溫弦_頂樓捧臉_細節": "wen5_kiss_close",
    "溫弦_沙發前的扣子_情境": "wen_night", "溫弦_沙發前的扣子_細節": "wen_night_close",
    "溫弦_窗邊琴聲_情境": "wen_morning", "溫弦_窗邊琴聲_細節": "wen_morning_close",
    "寧夏_快門之後_情境": "ning5_kiss", "寧夏_快門之後_細節": "ning5_kiss_close",
    "寧夏_暗房對焦_情境": "ning_night", "寧夏_暗房對焦_細節": "ning_night_close",
    "寧夏_天窗下的取景框_情境": "ning_morning", "寧夏_天窗下的取景框_細節": "ning_morning_close",
    "白芷_椅子扶手_情境": "bai5_kiss", "白芷_椅子扶手_細節": "bai5_kiss_close",
    "白芷_袖口的護手霜_情境": "bai_night", "白芷_袖口的護手霜_細節": "bai_night_close",
    "白芷_最上面的扣子_情境": "bai_morning", "白芷_最上面的扣子_細節": "bai_morning_close",
    "程遠_走廊額頭相抵_情境": "cheng5_kiss", "程遠_走廊額頭相抵_細節": "cheng5_kiss_close",
    "程遠_餐桌邊_情境": "cheng_night", "程遠_餐桌邊_細節": "cheng_night_close",
    "程遠_一位回診_情境": "cheng_morning", "程遠_一位回診_細節": "cheng_morning_close",
    "夜・他的家": "bg_home_night", "早上・窗邊": "bg_home_morning",
    # 《白袍之下》第二季交接(使用者 2026-12-09):寫實人物照 ph_<角色>[_<性別>]_<work|off|close>(ui 的相片立繪),
    # 情境特寫(全畫面演出圖)與手繪背景 bg_<場景>。同名檔分散在不同子資料夾,所以用「子資料夾/檔名」對照。
    "女性青春電影感/白芷_工作全身": "ph_bai_work", "女性青春電影感/白芷_便服或第二情境": "ph_bai_off", "女性青春電影感/白芷_神情特寫": "ph_bai_close",
    "女性青春電影感/祝映禾_工作全身": "ph_zhu_work", "女性青春電影感/祝映禾_便服或第二情境": "ph_zhu_off", "女性青春電影感/祝映禾_神情特寫": "ph_zhu_close",
    "女性青春電影感/廖予青_工作全身": "ph_liao_work", "女性青春電影感/廖予青_便服或第二情境": "ph_liao_off", "女性青春電影感/廖予青_神情特寫": "ph_liao_close",
    "女性青春電影感/陶安_工作全身": "ph_tao_work", "女性青春電影感/陶安_便服或第二情境": "ph_tao_off", "女性青春電影感/陶安_神情特寫": "ph_tao_close",
    "女性青春電影感/麥心瑜_工作全身": "ph_mai_work", "女性青春電影感/麥心瑜_便服或第二情境": "ph_mai_off", "女性青春電影感/麥心瑜_神情特寫": "ph_mai_close",
    "女性青春電影感/蘇以寧_工作全身": "ph_su_work", "女性青春電影感/蘇以寧_便服或第二情境": "ph_su_off", "女性青春電影感/蘇以寧_神情特寫": "ph_su_close",
    "女性青春電影感/方知遙_工作全身": "ph_fang_work", "女性青春電影感/方知遙_便服或第二情境": "ph_fang_off", "女性青春電影感/方知遙_神情特寫": "ph_fang_close",
    "女性青春電影感/何映秋_工作全身": "ph_he_work", "女性青春電影感/何映秋_便服或第二情境": "ph_he_off", "女性青春電影感/何映秋_神情特寫": "ph_he_close",
    "女性青春電影感/顧言汐_工作全身": "ph_gu_f_work", "女性青春電影感/顧言汐_便服或第二情境": "ph_gu_f_off", "女性青春電影感/顧言汐_神情特寫": "ph_gu_f_close",
    "男性電影感/周主任_工作全身": "ph_boss_work", "男性電影感/周主任_便服或第二情境": "ph_boss_off", "男性電影感/周主任_神情特寫": "ph_boss_close",
    "男性電影感/夏予安_工作全身": "ph_xia_work", "男性電影感/夏予安_便服或第二情境": "ph_xia_off", "男性電影感/夏予安_神情特寫": "ph_xia_close",
    "男性電影感/林煦_工作全身": "ph_lin_work", "男性電影感/林煦_便服或第二情境": "ph_lin_off", "男性電影感/林煦_神情特寫": "ph_lin_close",
    "男性電影感/梁董_工作全身": "ph_inv_work", "男性電影感/梁董_便服或第二情境": "ph_inv_off", "男性電影感/梁董_神情特寫": "ph_inv_close",
    "男性電影感/沈岸_工作全身": "ph_shen_work", "男性電影感/沈岸_便服或第二情境": "ph_shen_off", "男性電影感/沈岸_神情特寫": "ph_shen_close",
    "男性電影感/溫弦_工作全身": "ph_wen_work", "男性電影感/溫弦_便服或第二情境": "ph_wen_off", "男性電影感/溫弦_神情特寫": "ph_wen_close",
    "男性電影感/程遠_工作全身": "ph_cheng_work", "男性電影感/程遠_便服或第二情境": "ph_cheng_off", "男性電影感/程遠_神情特寫": "ph_cheng_close",
    "男性電影感/陸星野_工作全身": "ph_lu_work", "男性電影感/陸星野_便服或第二情境": "ph_lu_off", "男性電影感/陸星野_神情特寫": "ph_lu_close",
    "男性電影感/顧言澈_工作全身": "ph_gu_m_work", "男性電影感/顧言澈_便服或第二情境": "ph_gu_m_off", "男性電影感/顧言澈_神情特寫": "ph_gu_m_close",
    "女性情境表情/白芷_低頭回應": "s2_bai_nod", "女性情境表情/白芷_聽見早餐邀約": "s2_bai_invite", "女性情境表情/白芷_蹲下查看椅腳": "s2_bai_chair",
    "女性情境表情/白芷_餐巾後偷笑": "s2_bai_napkin", "女性情境表情/祝映禾_專注確認推車": "s2_zhu_cart", "女性情境表情/祝映禾_舞後等待回答": "s2_zhu_wait",
    "女性情境表情/祝映禾_走廊破功大笑": "s2_zhu_laugh", "女性情境表情/祝映禾_鏡前數拍": "s2_zhu_count", "女性情境表情/顧言汐_坦然對視": "gu_gaze_f",
    "女性情境表情/顧言汐_專注傾聽": "gu_listen_f", "女性情境表情/顧言汐_捧杯沉思": "gu_cup_f", "女性情境表情/顧言汐_被一句話逗笑": "gu_laugh_f",
    "章節專用背景/白芷_工作": "bg_s2_bench", "章節專用背景/白芷_下班": "bg_s2_breakfast",
    "章節專用背景/祝映禾_工作": "bg_s2_biopsy", "章節專用背景/祝映禾_下班": "bg_s2_dance",
    "章節專用背景/廖予青_工作": "bg_s2_rehab", "章節專用背景/廖予青_下班": "bg_s2_records",
    "章節專用背景/陶安_工作": "bg_s2_ot", "章節專用背景/陶安_下班": "bg_s2_market",
    "章節專用背景/麥心瑜_工作": "bg_s2_stairs", "章節專用背景/麥心瑜_下班": "bg_s2_river",
    "章節專用背景/蘇以寧_工作": "bg_s2_case", "章節專用背景/蘇以寧_下班": "bg_s2_planet",
    "章節專用背景/方知遙_工作": "bg_s2_lounge", "章節專用背景/方知遙_下班": "bg_s2_live",
    "章節專用背景/何映秋_工作": "bg_s2_station", "章節專用背景/何映秋_下班": "bg_s2_fruit",
    "場景/biopsy_room": "bg_biopsy_room", "場景/clinic": "bg_clinic", "場景/concert_hall": "bg_concert_hall", "場景/corridor_dusk": "bg_corridor_dusk",
    "場景/darkroom": "bg_darkroom", "場景/gala": "bg_gala", "場景/hall": "bg_hall", "場景/hotel_night": "bg_hotel_night",
    "場景/lab_rain": "bg_lab_rain", "場景/meeting": "bg_meeting", "場景/office": "bg_office", "場景/oncall_night": "bg_oncall_night",
    "場景/rooftop_night": "bg_rooftop_night", "場景/site_dusk": "bg_site_dusk", "場景/street_rain": "bg_street_rain", "場景/vending_night": "bg_vending_night",
    # 第二季約會事件圖(使用者 2026-12-10 交付;第二輯用自然光修訂版)。檔名是 script_s2_dates.py 的 label。
    "第二季約會事件圖_1210/bai2a": "s2_bai_pocket", "第二季約會事件圖_1210/bai3k": "s2_bai_kiss",
    "第二季約會事件圖_1210/bai4y": "s2_bai_night", "第二季約會事件圖_1210/zhu3k": "s2_zhu_kiss",
    "第二季約會事件圖_1210/zhu3s": "s2_zhu_slow", "第二季約會事件圖_1210/lin2a": "s2_lin_shoulder",
    "第二季約會事件圖_第二輯自然光修訂/su3h": "s2_su_hug", "第二季約會事件圖_第二輯自然光修訂/liao3k": "s2_liao_kiss",
    "第二季約會事件圖_第二輯自然光修訂/tao3s": "s2_tao_slow", "第二季約會事件圖_第二輯自然光修訂/mai3s": "s2_mai_slow",
    "第二季約會事件圖_第二輯自然光修訂/fang3k": "s2_fang_kiss", "第二季約會事件圖_第二輯自然光修訂/he3h": "s2_he_hug",
    # 新劇情候選圖(使用者 2026-12-10 下午交付 WebP,沒有附對照;依畫面對到劇本)
    "新劇情候選圖/白芷_從背後抱住你": "s2_bai_backhug", "新劇情候選圖/祝映禾_最後一拍": "s2_zhu_lastbeat",
}

# 補圖清單的資料夾(使用者 2026-12-10 放在 docs/romance/):檔名本身就是打包名稱。
SAME_NAME_DIRS = ("事件圖", "背景圖", "表情圖")
# 這幾張已經用橫幅原圖上線(全螢幕顯示比正方形裁切好),清單資料夾裡的正方形版不覆蓋
KEEP_LIVE = {"s2_bai_kiss", "s2_zhu_kiss", "s2_liao_kiss", "s2_fang_kiss"}
# 使用者 2026-12-10:不用放太多過度親密的,只要臉紅心動。過夜段落(關燈、解釦、進房間)的圖留在清單資料夾,不接進遊戲
NOT_IN_GAME = {"s2_bai_light", "s2_zhu_night", "s2_lin_night", "s2_xia_night", "s2_su_night", "s2_tao_night",
               "s2_mai_night", "s2_lu_night", "s2_he_night",
               "s2_bai_waist"}                    # 親密分鏡加筆:答應留下來以後的那張也不接


def encode(png_path: str) -> str:
    from PIL import Image
    with Image.open(png_path) as im:
        if im.format == "WEBP" and max(im.size) <= MAX_SIDE:     # 交付的就是夠小的 WebP:原檔直接用,不再壓一次
            with open(png_path, "rb") as f:
                return base64.b64encode(f.read()).decode("ascii")
        im = im.convert("RGB")
        if max(im.size) > MAX_SIDE:
            im.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=88, method=6)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def module_text(name: str, data: str) -> str:
    lines = [data[i:i + CHUNK] for i in range(0, len(data), CHUNK)]
    body = "\n".join(f'    "{ln}"' for ln in lines)
    return ('# -*- coding: utf-8 -*-\n'
            f'"""戀愛遊戲演出圖 {name}(WebP、base64;由 scripts/romance_cg_pack.py 產生,不要手改)。"""\n'
            f'DATA = (\n{body}\n)\n')


def main(argv: list) -> int:
    if len(argv) != 2 or not os.path.isdir(argv[1]):
        print(__doc__)
        return 2
    os.makedirs(PACK_DIR, exist_ok=True)
    n = 0
    found = sorted(os.path.join(d, fn) for d, _sub, files in os.walk(argv[1]) for fn in files)   # 可以有子資料夾
    for path in found:
        fn = os.path.basename(path)
        stem, ext = os.path.splitext(fn)
        if ext.lower() not in (".png", ".webp"):
            continue
        rel = os.path.relpath(os.path.splitext(path)[0], argv[1]).replace(os.sep, "/")
        name = FILES.get(rel) or FILES.get(stem)      # 先比「子資料夾/檔名」,再比檔名
        if name is None and os.path.basename(os.path.dirname(path)) in SAME_NAME_DIRS and stem not in KEEP_LIVE | NOT_IN_GAME:
            name = stem if re.match(r"^(s2|bg|ph)_[a-z0-9_]+$", stem) else None
        if name is None:
            print(f"略過(不在對照表):{rel}")
            continue
        text = module_text(name, encode(path))
        with open(os.path.join(PACK_DIR, name + ".py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        n += 1
    print(f"打包 {n} 張到 {PACK_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
