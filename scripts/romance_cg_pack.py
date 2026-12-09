# -*- coding: utf-8 -*-
"""把戀愛遊戲的劇情演出圖(CG)打包成可以走線上更新的文字模組(使用者 2026-12-09 交付 32 張)。

跟 romance_art_pack.py 一樣:診間電腦的更新器只送文字檔,所以每張圖轉成 WebP(品質 88)再 base64,
寫成 `src/cmuh_common/romance/cg_pack/<id>.py`,裡面只有一個字串 DATA。

用法:
    python scripts/romance_cg_pack.py <放演出圖 PNG 的資料夾>
交付的檔名是中文(人物＋章節＋事件),對照表在 FILES;不在表上的檔案會列出來、不打包。
顧言澈／顧言汐的圖依玩家選的對象性別顯示,打包成 <id>_m / <id>_f。
"""
from __future__ import annotations

import base64
import io
import os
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
}


def encode(png_path: str) -> str:
    from PIL import Image
    with Image.open(png_path) as im:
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
        if ext.lower() != ".png":
            continue
        name = FILES.get(stem)
        if name is None:
            print(f"略過(不在對照表):{fn}")
            continue
        text = module_text(name, encode(path))
        with open(os.path.join(PACK_DIR, name + ".py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        n += 1
    print(f"打包 {n} 張到 {PACK_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
