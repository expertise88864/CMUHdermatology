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
    for fn in sorted(os.listdir(argv[1])):
        stem, ext = os.path.splitext(fn)
        if ext.lower() != ".png":
            continue
        name = FILES.get(stem)
        if name is None:
            print(f"略過(不在對照表):{fn}")
            continue
        text = module_text(name, encode(os.path.join(argv[1], fn)))
        with open(os.path.join(PACK_DIR, name + ".py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        n += 1
    print(f"打包 {n} 張到 {PACK_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
