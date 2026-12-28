"""圖鑑加大：十種新品種、十四件新衣物和整套搭配（使用者 2026-12-28）。純資料；`catalog` 讀進去接在原來的後面。

怎麼得到的規則在 `goals`，輪廓在 `traits_new`（頭、尾巴、身形）和 `backs`（背上的）。
"""
from __future__ import annotations

from typing import Any

#: 顏色順序和 `catalog._pal` 相同：底色、陰影、環紋、亮面、輪廓；`more` 是這個品種自己的顏色（A E F H 是殼、菇傘、翅膀…）
VARIETIES: tuple[dict[str, Any], ...] = (
    {"id": "snail", "name": "蝸牛蟎", "pal": ("#d5e3cf", "#aec4a8", "#c2d4bc", "#f4faf0", "#3f4a3c"), "foot": "#b7cdb0",
     "more": {"A": "#e0976a", "E": "#bd6f47", "F": "#8a4a30", "H": "#f8caa0"},
     "kind": "照顧方式", "how": "不急著長大：孵出來滿四個禮拜以後才長成成蟲（第二隻起八個禮拜）。回毛囊休息的日子也算。", "fact": "走得慢，所以路上每一根毛都打過招呼。"},
    {"id": "dino", "name": "恐龍蟎", "pal": ("#79c9b2", "#4fa38f", "#64b7a1", "#d2f3e8", "#1f4a44"), "foot": "#ffd9a0",
     "more": {"A": "#ffb35c", "E": "#e0863a"},
     "kind": "照顧方式", "how": "長大前陪牠玩到 15 次：丟球、飛盤、泡泡、逗貓棒都算，一天最多算 5 次（第二隻起 60 次）。", "fact": "吼的時候很小聲，怕吵到隔壁毛囊。"},
    {"id": "squirrel", "name": "松鼠蟎", "pal": ("#e0935a", "#f3d9b4", "#cf8049", "#ffd9b0", "#5a2e1a"), "foot": "#f7c9a0",
     "more": {"A": "#c9743c", "E": "#a4572a", "H": "#f0b27c"},
     "kind": "照顧方式", "how": "長大前吃到 8 份點心（第二隻起 24 份）。", "fact": "小餅乾都有藏好，只是忘記藏在哪裡。"},
    {"id": "robot", "name": "機器蟎", "pal": ("#c5d0da", "#94a5b5", "#aab9c7", "#f3f8fb", "#33414e"), "foot": "#f0a35a",
     "more": {"A": "#e8635a", "F": "#f0b84a", "H": "#c08630"},
     "kind": "照顧方式", "how": "長大前你的小遊戲贏到 8 局（一天最多算 3 局；第二隻起 40 局）。", "fact": "會算牌，但是算到一半會先跟你說。"},
    {"id": "whale", "name": "鯨魚蟎", "pal": ("#5b9cc0", "#e9f3f6", "#4c8bb0", "#bfe2f0", "#1d3f55"), "foot": "#3f7a9c",
     "kind": "旅行蛋", "how": "從睫毛海岸帶回 8 樣東西以後，會生下一顆這樣的蛋。之後偶爾還會有。", "fact": "噴水是在打招呼，會先對準沒有人的地方。"},
    {"id": "mushroom", "name": "香菇蟎", "pal": ("#f6ead6", "#d9c5a5", "#e8d8bd", "#ffffff", "#4e3a2c"), "foot": "#e6cfae",
     "more": {"A": "#a9744c", "E": "#7f5234", "H": "#f3e2c4"},
     "kind": "朋友蛋", "how": "朋友送過 8 樣東西以後，會生下一顆這樣的蛋。之後偶爾還會有。", "fact": "有朋友來的那幾天，傘會撐得比較開。"},
    {"id": "cactus", "name": "仙人掌蟎", "pal": ("#74ad74", "#4d8656", "#5e9963", "#cbe6c0", "#22412c"), "foot": "#d9a86a", "pattern_ink": "#f4f3d4",
     "more": {"A": "#f07fa0", "E": "#ffd45a"},
     "kind": "旅行蛋", "how": "從手掌沙漠帶回 6 樣東西以後，會生下一顆這樣的蛋。之後偶爾還會有。", "fact": "刺是軟的，可以摸。牠自己也常常忘記。", "pattern": "dots"},
    {"id": "butterfly", "name": "蝴蝶蟎", "pal": ("#f4e6c0", "#d8c08e", "#e8d3a2", "#fffbe9", "#49342a"), "foot": "#c89a6a",
     "more": {"A": "#f29a4e", "E": "#cf6a34", "F": "#5a3428", "H": "#ffe0a8"},
     "kind": "季節蛋", "how": "春天（3–5月）會生下這樣的蛋，每年都會再來。", "fact": "翅膀是裝飾，要去遠的地方還是用走的。"},
    {"id": "icecream", "name": "霜淇淋蟎", "pal": ("#cdeaf3", "#a3d0e0", "#b9deea", "#ffffff", "#3c5566"), "foot": "#e0b070",
     "more": {"A": "#e8b978", "E": "#c78e4c", "H": "#f8dba8"},
     "kind": "季節蛋", "how": "夏天（6–8月）會生下這樣的蛋，每年都會再來。", "fact": "冷氣房裡最有精神，中午會往陰影走。"},
    {"id": "deer", "name": "小鹿蟎", "pal": ("#c08a60", "#f0dcc0", "#ad7850", "#ecc9a4", "#472a1c"), "foot": "#6b4431", "pattern_ink": "#fff1d8",
     "more": {"A": "#8a5a3c", "E": "#e2683c", "F": "#c4482c"},
     "kind": "季節蛋", "how": "秋天（9–11月）會生下這樣的蛋，每年都會再來。", "fact": "角上那片楓葉是撿的，每年換一片。", "pattern": "stars"},
)

HATS: tuple[dict[str, Any], ...] = (
    {"id": "tophat", "name": "大禮帽", "unlock": "一起跳舞 60 次",
     "rows": ("..ooooooo..", "..okkkkko..", "..okXkkko..", "..okXkkko..", "..okXkkko..", "..okkkkko..", "..oRRRRRo..", "..oDRRRDo..", "ooooooooooo", "okXkkkkkkko", "ooooooooooo")},
    {"id": "chef", "name": "廚師帽", "unlock": "吃過 6 種食物",
     "rows": ("...ooo.oo..", "..oWWWoWWo.", ".oWWWWWWWWo", "oWWWWWWWWMo", "oWWMWWMWWMo", ".oWWWWWWMo.", "..oWMWMWo..", "..oWMWMWo..", "..oMMMMMo..", "..ooooooo..")},
    {"id": "explorer", "name": "探險帽", "unlock": "旅行去過 8 個地方",
     "rows": ("....ooo....", "..ooTTToo..", ".oTyTTTTBo.", ".oTTTTTTBo.", ".onnnnnnno.", "oTTTTTTTTBo", ".ooooooooo.")},
    {"id": "nightcap", "name": "睡帽", "unlock": "聽牠講 3 段故事",
     "rows": (".oo.......", "oyyo.oooo.", "oyyooUUUWo", ".oooUWUUUo", "..oUUUUWUo", ".oUWUUUUUo", ".oUUUWUUUo", "oWWWWWWWWo", "oMMMMMMMMo", ".oooooooo.")},
    {"id": "frog", "name": "青蛙雨帽", "unlock": "梅雨季（5–6 月）",
     "rows": (".ooo...ooo.", "oGWWo.oWWGo", "oGWko.okWGo", "oGGGoooGGGo", "oGGGGGGGGgo", "oGGGGGGGGgo", "ogggggggggo", "ooooooooooo")},
)
CLOTHES: tuple[dict[str, Any], ...] = (
    {"id": "pajama", "name": "星星睡衣", "unlock": "聽牠講完 1 個故事", "colors": {"1": "#7f9fe0", "2": "#5f7fc4", "3": "#fff3b8"}, "deco": "dots"},
    {"id": "sailor", "name": "水手服", "unlock": "從睫毛海岸帶回 16 樣東西", "colors": {"1": "#ffffff", "2": "#d5dfe8", "3": "#33548f"}, "deco": "sailor"},
)
FEET: tuple[dict[str, Any], ...] = (
    {"id": "fluffy", "name": "毛毛拖", "unlock": "聽牠講完 3 個故事", "colors": {"7": "#f7c6d4", "8": "#ffffff"}},
    {"id": "hiking", "name": "登山鞋", "unlock": "出門旅行 150 次", "colors": {"7": "#8a5a34", "8": "#e0b070"}},
)
#: 背上的和拿著的：圖在 `backs`
BACKS: tuple[dict[str, Any], ...] = (
    {"id": "backpack", "name": "小背包", "unlock": "出門旅行 15 次", "colors": {"I": "#d9694f", "J": "#ab4a38", "L": "#f7dcae", "S": "#f3a58c"}},
    {"id": "balloon", "name": "氣球", "unlock": "一起生活 120 天", "colors": {"I": "#f2707f", "J": "#c94a60", "L": "#ffd3d8", "d": "#8a6f63"}},
    {"id": "wings", "name": "小翅膀", "unlock": "親密度到 Lv4", "colors": {"I": "#eef5fc", "J": "#b9cde2", "L": "#ffffff"}},
    {"id": "umbrella", "name": "小雨傘", "unlock": "有餵過的門診日滿 60 天", "colors": {"I": "#5f9fd8", "J": "#3f78b4", "L": "#ffffff", "d": "#6b4a36"}},
    {"id": "cape", "name": "紅披風", "unlock": "圖鑑收集 9 種品種", "colors": {"I": "#d8453f", "J": "#a02c2e", "L": "#f58a7c", "S": "#f6c445"}},
)
#: 整套：衣櫃裡可以一次穿上
SETS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("下雨天", ("frog", "raincoat", "boots", "umbrella")),
    ("晚安", ("nightcap", "pajama", "fluffy")),
    ("去旅行", ("explorer", "hiking", "backpack")),
    ("魔術師", ("tophat", "bowtie", "cape")),
)
