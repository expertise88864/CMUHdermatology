# -*- coding: utf-8 -*-
"""小蟎的資料表：品種、成長階段、服裝、食物、節日。純資料，不含邏輯。

造型與文案依 2026-12-04 使用者確認的預覽 v2（圖鑑冷知識為使用者核可的草稿）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..game_feats import GIFTS
from . import newcomers


def _pal(b, s, r, h, o, legs=None, foot=None, pattern=None) -> dict:
    """品種調色盤。鍵：b 底色 s 陰影 r 環紋 h 亮面 o 輪廓 l 腳 f 腳掌 x 花紋。"""
    return {"b": b, "s": s, "r": r, "h": h, "o": o,
            "l": legs or r, "f": foot or "#f08f9c", "x": pattern or o}


@dataclass(frozen=True)
class Variety:
    id: str
    name: str
    pal: dict
    kind: str                 # 普通蛋 / 照顧方式 / 稀有蛋 / 節日蛋 / 旅行蛋 / 朋友蛋 / 季節蛋 / 隱藏
    how: str                  # 圖鑑「怎麼得到」
    fact: str = ""
    pattern: str = ""         # dots / seeds / stars / goldDots / cow / rainbow
    short: bool = False       # 短短蟎：身體短
    leaf: bool = False        # 草莓蒂頭
    nose: bool = False        # 雪人紅蘿蔔鼻
    shine: bool = False       # 成蟲身邊會閃
    ears: bool = False        # 玉兔：天生兔耳朵
    ghost: bool = False       # 幽靈（顏色偏淡;Tk 色鍵透明不支援半透明）


VARIETIES: tuple[Variety, ...] = (
    Variety("cream", "原味蟎", _pal("#fbdcb9", "#ecb88a", "#f3c99c", "#fff5e6", "#5a3a2c"),
            "普通蛋", "普通蛋最常孵出來的樣子。",
            "臉上的毛囊蠕形蟎（D. folliculorum）就是這種長長的樣子。"),
    Variety("brevis", "短短蟎", _pal("#ffd3bf", "#f0ad92", "#f8c1a8", "#fff0e8", "#5e3528"),
            "普通蛋", "普通蛋約 1/5 機率。",
            "皮脂腺蠕形蟎（D. brevis）比毛囊蠕形蟎短，住在更深的皮脂腺裡。", short=True),
    Variety("matcha", "抹茶蟎", _pal("#c4df98", "#9cc06c", "#b0d082", "#ecf7d8", "#3c5a28"),
            "普通蛋", "普通蛋隨機。"),
    Variety("mint", "薄荷蟎", _pal("#b4eadf", "#83cfbf", "#9cdccd", "#ecfbf7", "#245a52"),
            "普通蛋", "普通蛋隨機。"),
    Variety("grape", "葡萄蟎", _pal("#cfaeea", "#aa86cf", "#bd9bdd", "#f2e8fb", "#452a63"),
            "普通蛋", "普通蛋隨機。"),
    Variety("sesame", "芝麻蟎", _pal("#e2ddd5", "#bab2a7", "#cfc7bb", "#f7f5f1", "#3a3530",
                                     pattern="#3a3530"),
            "普通蛋", "普通蛋隨機。", pattern="dots"),
    Variety("cocoa", "可可蟎", _pal("#b47d59", "#8e5d3d", "#a06c4a", "#dcb08e", "#3a2216",
                                    foot="#f2a7a7"),
            "普通蛋", "普通蛋隨機。"),
    Variety("strawberry", "草莓蟎", _pal("#ff9db1", "#e9738c", "#ff8aa1", "#ffd9e1", "#7a2a3a",
                                         foot="#ffd0d8", pattern="#fff2a8"),
            "照顧方式", "長大前被摸摸 30 次以上（第二隻起 60 次）。", pattern="seeds", leaf=True),
    Variety("tiger", "條紋蟎", _pal("#ffc66e", "#eaa443", "#6a4222", "#fff0c8", "#4a2e14"),
            "照顧方式", "長大前一起跳舞 15 次以上（第二隻起 30 次）。"),
    Variety("sunny", "早起蟎", _pal("#ffe57f", "#f2c452", "#ffd864", "#fff8d0", "#6b4a12",
                                    foot="#ffab6e"),
            "照顧方式", "長大前有七成以上的餐在早診吃（第二隻起幾乎都要）。"),
    Variety("night", "夜貓蟎", _pal("#6a7cc4", "#4c5ca3", "#5d6fb6", "#a9b8ef", "#1c2245",
                                    foot="#b9a6ff", pattern="#fff3b8"),
            "照顧方式", "長大前在夜診吃了 4 餐以上（第二隻起 8 餐）。", pattern="stars"),
    Variety("gold", "金閃蟎", _pal("#ffd955", "#e6ad25", "#f7c63a", "#fff6c0", "#6b4a10"),
            "照顧方式", "從卵到成蟲一餐都沒錯過，而且早、午、夜診都吃過。", shine=True),
    Variety("cow", "乳牛蟎", _pal("#ffffff", "#dfe3e6", "#f2f4f5", "#ffffff", "#38363a",
                                  foot="#f6a7b3", pattern="#38363a"),
            "稀有蛋", "稀有蛋，約 1/12 機率。", pattern="cow"),
    Variety("cloud", "雲朵蟎", _pal("#f3f7ff", "#d3e0f2", "#e4ecf9", "#ffffff", "#4a5a74",
                                    foot="#c9d8f5"),
            "稀有蛋", "稀有蛋，約 1/12 機率。"),
    Variety("redpacket", "紅包蟎", _pal("#f2564d", "#c93b33", "#ea463e", "#ffa198", "#5c1512",
                                        foot="#ffd27a", pattern="#ffd45a"),
            "節日蛋", "春節前一週到初五生下的蛋，一半機率。", pattern="goldDots"),
    Variety("ghost", "幽靈蟎", _pal("#eef0ff", "#c8cdea", "#dde1f7", "#ffffff", "#545a8a",
                                    foot="#d6c8ff"),
            "節日蛋", "萬聖節前一週到當天生下的蛋，一半機率。", ghost=True),
    Variety("snow", "雪人蟎", _pal("#ffffff", "#dbe6f0", "#eef4f9", "#ffffff", "#46566e",
                                   foot="#cfe0f0"),
            "節日蛋", "聖誕節前一週到聖誕節生下的蛋，一半機率。", nose=True),
    Variety("lanternmite", "燈籠蟎", _pal("#ff8a5c", "#e0603a", "#ffd45a", "#ffd0b8", "#6a2412",
                                          foot="#ffd27a"),
            "節日蛋", "元宵節前一週到當天生下的蛋，一半機率。"),
    Variety("heartmite", "愛心蟎", _pal("#ffc2d4", "#f29ab4", "#ffb0c6", "#fff0f5", "#7a2a48",
                                        foot="#ff8fb0", pattern="#e8577e"),
            "節日蛋", "情人節前一週到當天生下的蛋，一半機率。", pattern="goldDots"),
    Variety("zongmite", "粽葉蟎", _pal("#8fc46a", "#6a9e4a", "#d9b77a", "#d4ecbc", "#2f4a20"),
            "節日蛋", "端午節前一週到當天生下的蛋，一半機率。"),
    Variety("moonmite", "玉兔蟎", _pal("#fffaf0", "#e8dfcf", "#f6eedd", "#ffffff", "#5a5048",
                                       foot="#f9adc0"),
            "節日蛋", "中秋節前一週到當天生下的蛋，一半機率。", ears=True),
    Variety("rainbow", "彩虹蟎", _pal("#fff3f6", "#f0d3dc", "#f7a8bc", "#ffffff", "#5a3a52"),
            "隱藏", "圖鑑收集 12 種品種之後，下一顆蛋會是彩虹蛋。", pattern="rainbow", shine=True),
    *(Variety(v["id"], v["name"], _pal(*v["pal"], foot=v["foot"], pattern=v.get("pattern_ink")) | v.get("more", {}), v["kind"], v["how"], v["fact"],
              v.get("pattern", "")) for v in newcomers.VARIETIES),
)
VARIETY_BY_ID = {v.id: v for v in VARIETIES}
# 普通蛋的抽籤池：10 格，原味 3 格、短短 2 格（約 1/5），其餘各 1 格
COMMON_POOL = ("cream", "cream", "cream", "brevis", "brevis", "matcha", "mint", "grape",
               "sesame", "cocoa")
RARE_POOL = ("cow", "cloud")
# 一出生就決定、長大後不會被照顧方式改掉的品種
FIXED_LINEAGES = frozenset({"cow", "cloud", "redpacket", "ghost", "snow", "lanternmite", "heartmite",
                            "zongmite", "moonmite", "rainbow",
                            *(v["id"] for v in newcomers.VARIETIES if v["kind"] != "照顧方式")})


@dataclass(frozen=True)
class Stage:
    id: str
    name: str
    need: int                 # 這一階要吃幾餐才長大（成蟲不再長大）
    fact: str
    R: float = 0.0            # 頭半徑（像素）
    Lt: int = 0               # 尾巴長
    legs: int = 0             # 腳的對數


STAGES: tuple[Stage, ...] = (
    Stage("egg", "卵", 2, "產在毛囊或皮脂腺裡，幾天後孵化。蠕形蟎從卵到成蟲大約兩週。"),
    Stage("larva", "幼蟲", 4, "剛孵出來只有 3 對腳。", 4.6, 6, 3),
    Stage("proto", "前若蟲", 5, "還是 3 對腳，開始往毛囊口移動。", 5.3, 9, 3),
    Stage("nymph", "若蟲", 6, "長出第 4 對腳，離成蟲只差一步。", 5.9, 12, 4),
    Stage("adult", "成蟲", 0, "約 0.3–0.4 mm,4 對短腳集中在身體前段。", 6.6, 15, 4),
)
ADULT = len(STAGES) - 1
LAY_EVERY = 8                 # 成蟲每吃幾餐生一顆蛋
MAX_ON_SCREEN = 3             # 畫面上最多幾隻（使用者定案）


@dataclass(frozen=True)
class Item:
    id: str
    slot: str                 # hat / cloth / feet / acc / back
    name: str
    unlock: str               # 圖鑑顯示的解鎖條件
    rows: tuple = ()          # 帽子像素圖
    colors: dict = field(default_factory=dict)   # 衣服 1-3、襪 5/6、鞋 7/8
    deco: str = ""            # 衣服花樣


HATS: tuple[Item, ...] = (
    Item("grad", "hat", "學士帽", "第一隻養成成蟲",
         ("..oooooo...", "ookkkkkkoo.", "okkkkkkkkoY", ".ookkkkoo.Y", "..okkkko..Y", "..oooooo...")),
    Item("beanie", "hat", "毛線帽", "冬天（12–2 月）",
         ("...oo...", "..oWWo..", ".oooooo.", "oUUUUUUo", "oUUUUUUo", "oWWWWWWo", "oooooooo")),
    Item("crown", "hat", "小皇冠", "圖鑑收集 12 種品種",
         ("o..o..o", "oYoYoYo", "oYYYYYo", "oYRYRYo", "ooooooo")),
    Item("santa", "hat", "聖誕帽", "聖誕節",
         (".oo.......", "oWWo......", "oWWooooo..", ".oooRRRRo.", "...oRRRDRo", "..oRRRRRDo",
          ".oWWWWWWWWo", ".oooooooooo")),
    Item("bow", "hat", "紅蝴蝶結", "春節",
         (".oo.....oo.", "oRRo...oRRo", "oRRRoooRRRo", "oRDRRYRRDRo", "oRRRoooRRRo", ".oo.....oo.")),
    Item("lantern", "hat", "小燈籠", "元宵節",
         ("...o...", "..oYo..", ".oRRRo.", "oRDRDRo", "oRDRDRo", ".oRRRo.", "..oYo..", "...o...")),
    Item("heart", "hat", "愛心觸角", "情人節",
         (".oo.oo.", "oKKoPKo", "oKKKKKo", ".oKKKo.", "..oKo..", "...o...", "...o...", "...o...")),
    Item("straw", "hat", "小斗笠", "端午節",
         ("....oo....", "...oYYo...", "..oYYYYo..", ".oYTTTTYo.", "oooooooooo")),
    Item("bunny", "hat", "兔耳朵", "中秋節",
         (".oo...oo.", "oWWo.oWWo", "oWPo.oPWo", "oWPo.oPWo", "oWPo.oPWo", ".oWo.oWo.", "..o...o..")),
    Item("pumpkin", "hat", "南瓜帽", "萬聖節",
         (".....oo....", "....oGo....", "..oooGooo..", ".oOOQOQOOo.", "oOOQOOOQOOo", "oOQOOOOOQOo",
          "ooooooooooo")),
    Item("party", "hat", "派對帽", "寵物孵化週年",
         ("...o...", "..oKo..", "..oYo..", ".oUYUo.", ".oYUYo.", "oUYUYUo", "ooooooo")),
    Item("headband", "hat", "勝利頭帶", "踩地雷過關一次（不用提示）",
         ("....o....", "...oYo...", "ooooYoooo", "oRRRRRRRo", "ooooooooo")),
    Item("laurel", "hat", "桂冠", f"遊戲成就加段位滿 {GIFTS['laurel'][0]}",
         ("oo.......oo", "oYo.....oYo", "oTYo...oYTo", ".oYYo.oYYo.", "oYTYoooYTYo", ".oTYYTYYTo.", "..ooooooo..")),
    *(Item(slot="hat", **i) for i in newcomers.HATS),
)
CLOTHES: tuple[Item, ...] = (
    Item("coat", "cloth", "小白袍", "累積吃 30 餐",
         colors={"1": "#ffffff", "2": "#d3dce3", "3": "#6aa7d6"}, deco="coat"),
    Item("hoodie", "cloth", "粉紅帽T", "累積被摸摸 50 次",
         colors={"1": "#f9b3c6", "2": "#e48aa5", "3": "#ffffff"}, deco="pocket"),
    Item("raincoat", "cloth", "黃雨衣", "有餵過的門診日滿 5 天",
         colors={"1": "#ffd84a", "2": "#e2b42a", "3": "#fff7c4"}, deco="stripe"),
    Item("sweater", "cloth", "聖誕毛衣", "聖誕節",
         colors={"1": "#d9443d", "2": "#a82e2a", "3": "#ffffff"}, deco="band"),
    Item("tang", "cloth", "小唐裝", "春節",
         colors={"1": "#e2473f", "2": "#b02f2a", "3": "#f6c445"}, deco="buttons"),
    Item("champion", "cloth", "冠軍外套", f"遊戲成就加段位滿 {GIFTS['champion'][0]}",
         colors={"1": "#3d5a99", "2": "#2b4275", "3": "#f6c445"}, deco="stripe"),
    *(Item(slot="cloth", **i) for i in newcomers.CLOTHES),
)
FEET: tuple[Item, ...] = (
    Item("stripe", "feet", "條紋襪", "累積吃 50 餐", colors={"5": "#ffffff", "6": "#e8577e"}),
    Item("xsock", "feet", "聖誕襪", "聖誕節", colors={"5": "#e2473f", "6": "#ffffff"}),
    Item("redshoe", "feet", "小紅鞋", "第一次生蛋", colors={"7": "#e2473f", "8": "#ff9a90"}),
    Item("slipper", "feet", "藍白拖", "養成第 3 隻成蟲", colors={"7": "#3f78d8", "8": "#ffffff"}),
    Item("boots", "feet", "黃雨鞋", "和黃雨衣同時解鎖", colors={"7": "#ffd84a", "8": "#fff7c4"}),
    Item("gosock", "feet", "棋子襪", "五子棋贏過電腦一次（普通或困難、不用提示）",
         colors={"5": "#2b2b2b", "6": "#ffffff"}),
    *(Item(slot="feet", **i) for i in newcomers.FEET),
)
ACCS: tuple[Item, ...] = (
    Item("mask", "acc", "口罩", "開啟寵物模式就有"),
    Item("glasses", "acc", "圓眼鏡", "圖鑑收集 6 種品種"),
    Item("shades", "acc", "墨鏡", "一起跳舞 30 次"),
    Item("bowtie", "acc", "紅領結", "第一隻養成成蟲"),
    Item("scarf", "acc", "紅圍巾", "冬天（12–2 月）"),
)
BACKS: tuple[Item, ...] = tuple(Item(slot="back", **i) for i in newcomers.BACKS)
ALL_ITEMS: tuple[Item, ...] = HATS + CLOTHES + FEET + ACCS + BACKS
ITEM_BY_ID = {i.id: i for i in ALL_ITEMS}
SLOT_NAMES = {"hat": "帽子", "cloth": "衣服", "feet": "鞋襪", "acc": "配件", "back": "背上"}


@dataclass(frozen=True)
class Food:
    id: str
    name: str
    rows: tuple
    unlock: str
    fact: str = ""


FOODS: tuple[Food, ...] = (
    Food("sebum", "皮脂滴", ("...oo...", "..oYYo..", ".oYyYYo.", ".oyYYYo.", "oYyYYYYo", "oYYYYYQo",
                            ".oYYYQo.", "..oooo.."), "平日的每一餐", "蠕形蟎主要吃毛囊裡的皮脂。"),
    Food("shiny", "閃亮皮脂", ("W..oo..W", "..oYYo..", ".oYWYYo.", ".oWYYYo.", "oYyYYYYo", "oYYYYYQo",
                              "WoYYYQo.", "..oooo.W"), "任何一餐約 1/10 機率", "吃了會發光一陣子。"),
    Food("ingot", "金元寶", ("........", "o......o", "oYo..oYo", "oYYooYYo", "oYYYYYYo", ".oYyYYo.",
                            "..oooo..", "........"), "春節"),
    Food("tangyuan", "湯圓", ("........", "..oo.oo.", ".oWWoPPo", ".oWWoPPo", "oooooooo", "oTTTTTTo",
                             ".oTTTTo.", "..oooo.."), "元宵節"),
    Food("choco", "巧克力", (".oo..oo.", "oCCooCCo", "oCcCCCCo", "oCCCCCCo", ".oCCCCo.", "..oCCo..",
                            "...oo...", "........"), "情人節"),
    Food("zongzi", "粽子", ("...oo...", "..oGGo..", "..oGgo..", ".oGGGgo.", ".oTTTTo.", "oGGgGGGo",
                           "oGgGGGgo", "oooooooo"), "端午節"),
    Food("mooncake", "月餅", (".oooooo.", "oBBBBBBo", "oBnBBnBo", "oBBnnBBo", "oBBnnBBo", "oBnBBnBo",
                             "oBBBBBBo", ".oooooo."), "中秋節"),
    Food("candy", "南瓜糖", ("........", "oo....oo", "oOooooOo", ".oOWOOo.", ".oOOWOo.", "oOooooOo",
                            "oo....oo", "........"), "萬聖節"),
    Food("ginger", "薑餅人", ("..oooo..", ".occcco.", ".oWccWo.", "ooccccoo", "occWWcco", "ooccccoo",
                             ".occcco.", ".oo..oo."), "聖誕節"),
    Food("cake", "生日蛋糕", ("...oo...", "...oPo..", ".oooooo.", "oWWWWWWo", "oBBBBBBo", "oWWWWWWo",
                             "oBBBBBBo", "oooooooo"), "寵物孵化週年"),
)
FOOD_BY_ID = {f.id: f for f in FOODS}
# 沒開診時的點心(使用者 2026-12-04):只加親密度、不算一餐，不列入圖鑑
SNACK = Food("snack", "原味餅乾", ("........", "..oooo..", ".oBBBBo.", "oBnBBnBo", "oBBBBBBo", "oBBnBBno",
                                ".oBBBBo.", "..oooo.."), "沒開診時的點心")
#: 點心的口味（代號見 `quirks`）：同一塊餅乾換顏色
SNACKS = {SNACK.id: SNACK} | {f"snack:{key}": Food(f"snack:{key}", f"{name}餅乾", tuple(row.translate(str.maketrans("Bn", tones)) for row in SNACK.rows), SNACK.unlock)
                              for key, name, tones in (("choco", "巧克力", "CB"), ("matcha", "抹茶", "Gg"), ("berry", "草莓", "PK"), ("cheese", "起司", "YQ"), ("pumpkin", "南瓜", "OQ"))}
FOOD_BY_ID.update(SNACKS)


@dataclass(frozen=True)
class Holiday:
    id: str
    name: str
    hat: str
    food: str
    cloth: Optional[str] = None
    feet: Optional[str] = None


HOLIDAYS: tuple[Holiday, ...] = (
    Holiday("cny", "春節", "bow", "ingot", cloth="tang"),
    Holiday("lantern", "元宵節", "lantern", "tangyuan"),
    Holiday("val", "情人節", "heart", "choco"),
    Holiday("dragon", "端午節", "straw", "zongzi"),
    Holiday("moon", "中秋節", "bunny", "mooncake"),
    Holiday("hallo", "萬聖節", "pumpkin", "candy"),
    Holiday("xmas", "聖誕節", "santa", "ginger", cloth="sweater", feet="xsock"),
)
HOLIDAY_BY_ID = {h.id: h for h in HOLIDAYS}

# 小特效像素圖
PARTICLES = {
    "heart": (".KK.KK.", "KKKKKKK", ".KKKKK.", "..KKK..", "...K..."),
    "note": ("..ooo", "..o.o", "..o..", "ooo..", "oo..."),
    "z": ("UUUU", "..U.", ".U..", "UUUU"),
    "spark": ("..Y..", ".YyY.", "YyWyY", ".YyY.", "..Y.."),
    "sweat": ("..U..", ".UUU.", "UUWUU", "UUUUU", ".UUU."),
}

NAMES = (
    "小蟎", "豆豆", "阿蟎", "米粒", "芝麻", "布丁", "小豆", "麻糬", "花生", "團子", "QQ", "湯匙", "丸子", "可樂", "棉花",
    "飯糰", "毛毛", "皮皮", "嘟嘟", "糖糖", "栗子", "蛋捲", "奶油", "泡芙", "饅頭", "湯圓", "年糕", "鬆餅", "果凍", "杏仁",
    "紅豆", "綠豆", "黑糖", "蜂蜜", "核桃", "腰果", "可頌", "吐司", "貝果", "仙貝", "米香", "麥片", "花捲", "燒賣", "水餃",
    "餛飩", "粉圓", "芋圓", "仙草", "豆花", "冬瓜", "南瓜", "地瓜", "芋頭", "蓮藕", "菱角", "玉米", "番茄", "蘿蔔", "毛豆",
    "柚子", "橘子", "金桔", "檸檬", "芭樂", "龍眼", "荔枝", "枇杷", "桑葚", "梅子", "柿子", "楊桃", "木瓜", "甘蔗", "桂花",
    "茉莉", "蒲公英", "含羞草", "青苔", "松果", "鈕扣", "口袋", "信封", "橡皮", "圖釘", "迴紋針", "鉛筆", "書籤", "便條", "印章",
    "紙箱", "毛線", "線球", "拼布", "圍巾", "枕頭", "棉被", "拖鞋", "雨鞋", "陀螺", "彈珠", "風箏", "積木", "氣球", "鈴鐺",
    "口琴", "小鼓", "沙漏", "燈泡", "手電筒", "午睡", "週五", "早安", "晚安", "哈欠", "噴嚏", "腳印", "影子", "角落", "門縫",
    "圓圓", "胖胖", "點點", "咚咚", "咕嚕", "嗶嗶", "叮噹", "滾滾", "蹦蹦", "噗噗", "阿福", "阿寶", "阿土", "阿呆", "阿嬌",
    "來福", "旺財", "小滿", "立夏", "小雪", "露珠", "小雨", "彩霞", "微風", "雲朵", "星期天", "月亮", "流星", "石頭", "貝殼",
)
