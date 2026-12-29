"""皮膚科的分類、常用診斷、要選部位的診斷，以及俗名與縮寫。

想加俗名、調整分類或常用清單，改這個檔就好；代碼打錯或官方沒有這個碼，
`tests/test_diagnosis_codes_2026_12_23.py` 會擋下來。
代碼寫開頭即可：「L20」包含 L20.0 到 L20.9。
"""
from __future__ import annotations

from typing import NamedTuple


class Group(NamedTuple):
    """要選部位的一種診斷：很多代碼，只差在部位、左右（外傷還差在初次或後續照護）。"""
    key: str            # 存在資料檔裡，一個字母
    name: str
    english: str
    begins: str         # 官方英文名稱的開頭（規則運算式）
    codes: str          # 只看這些代碼（規則運算式）
    aliases: str
    visits: bool = False


_WOUND = r"S\d[01]\.|S[2-9]0\."
_BURN = r"T2[0-5]\."
GROUPS = (
    Group("a", "基底細胞癌", "Basal cell carcinoma of skin", "Basal cell carcinoma", r"C44\.", "BCC、basal cell carcinoma、基底細胞上皮癌、皮膚癌"),
    Group("b", "鱗狀細胞癌", "Squamous cell carcinoma of skin", "Squamous cell carcinoma", r"C44\.", "SCC、squamous cell carcinoma、鱗癌、鱗狀上皮細胞癌、皮膚癌"),
    Group("c", "其他或未明示的皮膚癌", "Other or unspecified malignant neoplasm of skin",
          "(?:Uns|Other s)pecified malignant neoplasm", r"C44\.", "皮膚惡性腫瘤、skin cancer、皮膚癌、皮脂腺癌、sebaceous carcinoma、extramammary Paget disease、EMPD、乳房外柏哲德氏病、DFSP、dermatofibrosarcoma protuberans、皮膚隆突性纖維肉瘤"),
    Group("d", "惡性黑色素瘤", "Malignant melanoma of skin", "Malignant melanoma", r"C43\.", "黑色素細胞癌、黑色素瘤、melanoma、MM、皮膚癌"),
    Group("e", "原位黑色素瘤", "Melanoma in situ", "Melanoma in situ", r"D03\.", "melanoma in situ、MIS、惡性小痣、lentigo maligna"),
    Group("f", "皮膚原位癌", "Carcinoma in situ of skin", "Carcinoma in situ of skin", r"D04\.",
          "波文氏病、鮑文氏病、Bowen disease、SCC in situ、原位鱗狀細胞癌"),
    Group("g", "Merkel 細胞癌", "Merkel cell carcinoma", "Merkel cell carcinoma", r"C4A\.", "MCC、默克細胞癌"),
    Group("h", "黑色素細胞痣", "Melanocytic nevi", "Melanocytic nevi", r"D22\.", "痣、nevus、mole、melanocytic nevus、compound nevus、intradermal nevus、junctional nevus、blue nevus、dysplastic nevus、congenital melanocytic nevus、nevus of Ota、太田母斑、Becker nevus、母斑、黑痣、皮內痣"),
    Group("i", "其他皮膚良性腫瘤", "Other benign neoplasm of skin", "Other benign neoplasm of skin", r"D23\.",
          "皮膚纖維瘤、dermatofibroma、DF、angiokeratoma、血管角化瘤、汗管瘤、syringoma、毛髮基質瘤、毛母質瘤、pilomatricoma、pilomatrixoma、毛髮上皮瘤、trichoepithelioma、汗孔瘤、poroma"),
    Group("j", "脂肪瘤", "Benign lipomatous neoplasm of skin", "Benign lipomatous neoplasm of skin", r"D17\.", "lipoma、angiolipoma"),
    Group("k", "蜂窩組織炎", "Cellulitis", "Cellulitis|Periorbital cellulitis", r"L03\.", "蜂窩性組織炎"),
    Group("l", "皮膚膿瘍", "Cutaneous abscess", "Cutaneous abscess", r"L02\.", "膿腫、膿瘍、abscess、化膿"),
    Group("m", "癤", "Furuncle", "Furuncle", r"L02\.", "疔瘡、boil、furunculosis"),
    Group("n", "癰", "Carbuncle", "Carbuncle", r"L02\.", ""),
    Group("o", "壓迫性潰瘍", "Pressure ulcer", "Pressure ulcer|Pressure-induced", r"L89\.", "褥瘡、壓瘡、壓傷、bedsore、bed sore、pressure sore、pressure injury、decubitus ulcer"),
    Group("p", "慢性潰瘍（非壓迫性）", "Non-pressure chronic ulcer", "Non-pressure chronic ulcer", r"L97\.|L98\.4",
          "腿部潰瘍、小腿潰瘍、足部潰瘍、chronic ulcer、leg ulcer、foot ulcer"),
    Group("q", "撕裂傷，無異物", "Laceration without foreign body", "Laceration without foreign body", _WOUND, "割傷、切割傷、裂傷、laceration", True),
    Group("r", "撕裂傷，有異物", "Laceration with foreign body", "Laceration with foreign body", _WOUND, "割傷、切割傷、裂傷、laceration", True),
    Group("s", "穿刺傷", "Puncture wound", "Puncture wound", _WOUND, "刺傷、扎傷、puncture", True),
    Group("t", "未明示的開放性傷口", "Unspecified open wound", "Unspecified open wound", _WOUND, "傷口、open wound", True),
    Group("u", "動物或人咬傷", "Open bite", "Open bite", _WOUND, "狗咬、貓咬、人咬、咬傷、bite", True),
    Group("v", "昆蟲叮咬", "Insect bite (nonvenomous)", "Insect bite", _WOUND, "蚊蟲叮咬、蟲咬、蚊子咬、跳蚤、insect bite", True),
    Group("w", "擦傷", "Abrasion", "Abrasion", _WOUND, "abrasion、破皮", True),
    Group("x", "挫傷", "Contusion", "Contusion", _WOUND, "瘀青、瘀傷、撞傷、contusion、bruise", True),
    Group("y", "水泡（非熱源）", "Blister (nonthermal)", "Blister", _WOUND, "水疱、摩擦水泡、blister", True),
    Group("z", "表淺異物", "Superficial foreign body", "Superficial foreign body", _WOUND, "刺、木刺、splinter", True),
    Group("A", "一度燙傷", "Burn of first degree", "Burn of first degree", _BURN, "燒傷、灼傷、燒燙傷、burn、first degree burn、燙傷一度、一度燒傷、1度燙傷", True),
    Group("B", "二度燙傷", "Burn of second degree", "Burn of second degree", _BURN, "燒傷、灼傷、燒燙傷、burn、second degree burn、燙傷二度、二度燒傷、2度燙傷", True),
    Group("C", "三度燙傷", "Burn of third degree", "Burn of third degree", _BURN, "燒傷、灼傷、燒燙傷、burn、third degree burn、燙傷三度、三度燒傷、3度燙傷", True),
    Group("D", "燙傷，未明示度數", "Burn of unspecified degree", "Burn of unspecified degree", _BURN, "燒傷、灼傷、燒燙傷、burn", True),
    Group("E", "化學灼傷", "Corrosion", "Corrosion of", _BURN, "腐蝕傷、強酸、強鹼、chemical burn", True),
)
GROUP = {group.key: group for group in GROUPS}


class Section(NamedTuple):
    """左邊分類的第二層。`first`：排在前面的代碼或「@」加上部位診斷；`rest`：這一類包含哪些代碼。"""
    name: str
    first: str
    rest: str


CHAPTERS: tuple[tuple[str, tuple[Section, ...]], ...] = (
    ("發炎性", (
        Section("濕疹與皮膚炎", "L20.9 L20.89 L30.9 L21.9 L30.1 L30.0 L28.0 L23.9 L24.9 L25.9 L30.4 L30.5 L22 I87.2",
                "L20 L21 L22 L23 L24 L25 L26 L27.2 L27.8 L27.9 L28 L30 I87.2"),
        Section("乾癬與鱗屑", "L40.0 L40.9 L40.50 L40.4 L40.3 L40.1 L43.9 L42 L44.0", "L40 L41 L42 L43 L44 L45"),
        Section("蕁麻疹與紅斑", "L50.9 L50.1 L50.8 L50.0 L50.3 L50.5 T78.3XXA L52 L51.9", "L50 L51 L52 L53 L54 T78.3"),
        Section("藥疹", "L27.0 L27.1 L51.1 L51.2 L51.3 D72.12 L43.2 T88.7XXA", "L27.0 L27.1 L51.1 L51.2 L51.3 L43.2 L56.0 L56.1 D72.12 T88.7"),
        Section("痘痘、酒糟、毛囊", "L70.0 L70.9 L70.1 L71.9 L71.0 L71.1 L73.9 L73.2 L73.8 L73.0", "L70 L71 L73 L66.2 L66.3"),
        Section("水疱病", "L12.0 L10.0 L10.2 L13.0 L12.30", "L10 L11 L12 L13 L14 O26.4"),
        Section("結締組織與血管炎", "L93.0 L93.1 M32.9 M33.13 L94.0 M34.9 D69.0 L95.0 L95.9 M35.2 L88 L98.2",
                "L88 L93 L94 L95 L98.2 L98.3 M32 M33 M34 M35.0 M35.2 D69.0 D69.2 M79.3"),
        Section("肉芽腫與浸潤", "L92.0 L92.3 L92.1 D86.3 L98.6", "L92 D86.3 L98.5 L98.6 E85.4 L99"),
    )),
    ("感染", (
        Section("黴菌", "B35.3 B35.1 B35.4 B35.6 B36.0 B35.0 B35.2 B37.2 B37.0", "B35 B36 B37.0 B37.2 B37.3 B37.42 B37.83 B37.9"),
        Section("病毒", "B07.8 B07.0 B02.9 B02.29 B00.1 B08.1 B01.9 B08.4 B09 A63.0 A60.00", "A60 A63.0 B00 B01 B02 B07 B08 B09"),
        Section("細菌", "@k @l L01.00 L08.9 L08.0 A46 @m @n L08.1 L00", "L00 L01 L02 L03 L04 L05 L08 A46 A18.4 A30 A31.1"),
        Section("寄生蟲", "B86 B85.0 B85.3 B88.0", "B85 B86 B87.0 B87.1 B87.9 B88"),
        Section("性病", "A63.0 A60.00 A51.0 A51.39 A53.0 A53.9 A54.9", "A50 A51 A52 A53 A54 A55 A56 A57 A58 A60 A63 A64"),
    )),
    ("腫瘤", (
        Section("良性", "@h L82.1 L82.0 L72.0 L72.3 L72.11 @i @j D18.01 L91.8 L98.0 Q82.5 Q85.01", "D17 D18.0 D18.1 D22 D23 L72 L82 L98.0 L91.8"),
        Section("癌前與原位癌", "L57.0 @f @e L56.5", "L57.0 D03 D04 L56.5"),
        Section("惡性", "@a @b @d @c @g C46.0 C84.00", "C43 C44 C4A C46.0 C84.0 C84.1"),
        Section("性質未明", "D48.5 D49.2 R22.9", "D48.5 D49.2 R22"),
    )),
    ("毛髮指甲汗腺", (
        Section("掉髮與毛髮", "L63.9 L64.9 L65.0 L65.9 L63.0 L63.1 L66.1 L66.9 F63.3 L68.0", "L63 L64 L65 L66 L67 L68 F63.3 Q84.0 Q84.1"),
        Section("指甲", "L60.0 B35.1 L60.3 L60.1 L03.011 L03.012 L03.031 L03.032", "L60 L62 Q84.3 Q84.4 Q84.5 Q84.6"),
        Section("汗腺", "L74.510 L74.512 L74.513 L74.3 L74.0 L75.0 R61", "L74 L75 R61"),
    )),
    ("色素與血管", (
        Section("色素", "L80 L81.1 L81.0 L81.4 L81.2 L81.3 L81.6 L83", "L80 L81 L83 E70.3"),
        Section("血管與胎記", "D18.01 Q82.5 I78.1 L81.7 I83.90 I73.00", "I78 I73.0 I83 Q82.5 L81.7 Q82.0 I89.0"),
    )),
    ("其他皮膚病", (
        Section("乾燥與角化", "L85.3 L84 L85.8 L85.1 Q80.0 L57.0", "L84 L85 L86 L87 Q80 Q82.8"),
        Section("疤痕與萎縮", "L91.0 L90.5 L90.6 L90.0", "L90 L91"),
        Section("搔癢與心因", "L29.9 L28.1 L28.2 F42.4 L98.1 R20.2 F22", "L28.1 L28.2 L29 F42.4 L98.1 R20 F22"),
        Section("潰瘍", "@o @p I83.009 E11.621 E11.622", "L89 L97 L98.4 I83.0 I83.2 E10.62 E11.62"),
        Section("日光與物理", "L55.9 L56.4 L56.2 L56.3 L58.9 L59.0 T69.1XXA", "L55 L56 L57 L58 L59 T69.1 T33 T34"),
        Section("遺傳與先天", "Q85.01 Q85.1 Q81.9 Q80.0 Q82.8", "Q80 Q81 Q82 Q84 Q85"),
        Section("口唇", "K12.0 K13.0 K13.21 K14.6", "K12 K13 K14"),
        Section("皮疹與未明示", "R21 L98.9 L98.8", "R21 R23 L98.7 L98.8 L98.9 L49 L76"),
    )),
    ("外傷與術後", (
        Section("傷口", "@q @r @s @t @z", ""),
        Section("擦挫傷", "@w @x @y", ""),
        Section("咬傷與蟲咬", "@v @u", ""),
        Section("燙傷與灼傷", "@A @B @C @D @E", ""),
        Section("術後與換藥", "Z48.02 Z48.01 Z48.00 T81.31XA T81.49XA", "Z48 T81.3 T81.4 L76"),
    )),
)

#: 第一頁：還沒累積自己的使用紀錄之前先放這些
COMMON = ("L20.9 L30.9 L21.9 L30.1 L24.9 L23.9 L28.0 L40.0 L50.1 L50.9 L27.0 L70.0 L71.9 L73.9 L29.9 L85.3 "
          "B35.3 B35.1 B35.4 B35.6 B36.0 B37.2 B07.8 B07.0 B02.9 B00.1 B08.1 B86 @k @l L01.00 "
          "@h L82.1 L72.0 @i @j L57.0 @a @b L84 L91.0 L63.9 L64.9 L65.0 L80 L81.1 L81.4 L60.0 L74.512 L12.0 @v").split()

#: 代碼（可以好幾個）→ 俗名、縮寫、舊稱、英文別名
ALIASES = {
    "L20": "AD、異膚、異位性濕疹、atopic eczema",
    "L20.81": "atopic neurodermatitis",
    "L21.0": "頭皮屑、頭垢、dandruff",
    "L21": "SD、脂溢性皮膚炎、脂漏性濕疹、seborrheic eczema",
    "L21.1": "乳痂、cradle cap",
    "L22": "尿布皮膚炎、紅屁股、diaper rash、diaper dermatitis",
    "L23": "ACD、過敏性接觸性濕疹、接觸過敏",
    "L23.0": "鎳過敏、nickel allergy、金屬過敏", "L23.4": "染髮過敏、染髮劑", "L23.1": "OK繃過敏、膠帶過敏", "L23.7": "漆過敏",
    "L24": "ICD、刺激性接觸性濕疹、主婦手", "L24.9 L30.1 L30.9": "富貴手、手部濕疹、hand eczema、hand dermatitis",
    "L25": "contact dermatitis、接觸性濕疹",
    "L26 L53.9": "紅皮症、erythroderma、剝脫性皮膚炎",
    "L27.0": "藥疹、藥物疹、drug eruption、drug rash、藥物過敏、麻疹樣藥疹", "L27.1": "固定性藥疹、FDE、fixed drug eruption、藥疹",
    "L28.0": "LSC、慢性濕疹、神經性皮膚炎、neurodermatitis、慢性苔癬化濕疹", "L28.2": "丘疹性蕁麻疹、papular urticaria、prurigo", "L28.1": "PN、prurigo nodularis、結節性痒疹",
    "L29": "皮膚癢、癢、itching、皮膚搔癢", "L29.0": "屁股癢、肛門癢",
    "L30.0": "錢幣狀濕疹、nummular eczema、圓盤狀濕疹", "L30.1": "汗疱疹、pompholyx、出汗不良性濕疹", "L30.2": "自體敏感性皮膚炎、id reaction、autosensitization",
    "L30.4": "間擦疹、摩擦疹、intertrigo、褶爛", "L30.5": "pityriasis alba、桃花癬、單純糠疹", "L30.9": "濕疹、慢性濕疹、急性濕疹、eczema",
    "L40": "牛皮癬、銀屑病、pso", "L40.0": "斑塊型乾癬、斑塊狀乾癬、plaque psoriasis", "L40.1": "GPP、膿疱型乾癬", "L40.3": "PPP、palmoplantar pustulosis",
    "L40.5": "PsA、乾癬性關節炎、psoriatic arthritis",
    "L41.0": "PLEVA", "L41.1": "PLC", "L41": "副乾癬、parapsoriasis", "L42": "PR、玫瑰色糠疹", "L43": "LP、扁平苔蘚", "L43.2": "lichenoid drug eruption、藥疹",
    "L44.0": "PRP", "L44.2": "lichen striatus、線狀苔蘚", "L44.4": "Gianotti-Crosti",
    "L50": "風疹塊、起風疹、hives、urticaria", "L50.1": "自發性蕁麻疹、CSU、CIU、spontaneous urticaria", "L50.8": "慢性蕁麻疹、CSU、chronic urticaria",
    "L50.2": "寒冷性蕁麻疹、冷性蕁麻疹、cold urticaria", "L50.3": "皮膚劃紋症、人工蕁麻疹、dermographism", "L50.5": "膽鹼性蕁麻疹、運動蕁麻疹",
    "T78.3": "血管性水腫、angioedema", "L51": "EM、erythema multiforme", "L51.1": "SJS、藥疹", "L51.2": "TEN、藥疹", "L51.3": "SJS/TEN、藥疹",
    "L52": "EN、erythema nodosum", "L53.1": "EAC、離心性環狀紅斑", "D72.12": "DRESS、藥疹、藥物超敏反應",
    "L70.0": "青春痘、囊腫型痤瘡、cystic acne、nodulocystic acne", "L70": "痘痘、面皰、暗瘡、pimple", "L70.1": "聚合性痤瘡", "L70.5": "摳痘痘",
    "L71": "玫瑰斑、玫瑰痤瘡、酒糟、酒糟肌、酒槽", "L71.0": "口周炎、口周皮膚炎、perioral dermatitis", "L71.1": "rhinophyma",
    "L73.8 L73.9": "毛囊炎、folliculitis", "L73.0": "acne keloidalis、AKN", "L73.1": "假性毛囊炎、鬍鬚倒插、pseudofolliculitis",
    "L73.2": "HS、反轉性痤瘡、acne inversa、汗腺炎", "L66.2": "folliculitis decalvans", "L66.3": "dissecting cellulitis",
    "L10": "pemphigus", "L10.0": "PV", "L10.2": "PF", "L10.81": "PNP", "L12": "pemphigoid", "L12.0": "BP、水疱型類天疱瘡",
    "L12.1": "MMP、黏膜類天疱瘡", "L12.3": "EBA", "L13.0": "DH、Duhring", "L13.1": "Sneddon-Wilkinson", "L11.1": "Grover", "O26.4": "妊娠類天疱瘡、pemphigoid gestationis",
    "L88": "PG、pyoderma gangrenosum、壞疽性膿皮病", "L93.0": "DLE、圓盤狀紅斑性狼瘡", "L93.1": "SCLE", "M32": "SLE、lupus、狼瘡、蝴蝶斑", "M33": "DM、皮肌炎、dermatomyositis",
    "L94.0": "morphea、侷限性硬皮病", "M34": "SSc、硬皮病、scleroderma", "M35.0": "乾燥症、Sjogren", "M35.2": "貝西氏症、貝賽特氏症、Behcet",
    "L95.0": "livedoid vasculopathy、atrophie blanche", "R23.1": "網狀青斑、livedo reticularis", "L95.1": "EED", "L95": "皮膚血管炎、vasculitis", "D69.0": "HSP、IgA vasculitis、過敏性紫斑", "D69.2": "老年性紫斑、senile purpura",
    "L98.2": "Sweet syndrome、Sweet 氏症", "L98.3": "Wells syndrome", "M79.3": "脂層炎、panniculitis",
    "L92.0": "GA、granuloma annulare、環狀肉芽腫", "L92.1": "NL、necrobiosis lipoidica", "L92.3": "foreign body granuloma", "D86.3": "皮膚類肉瘤、cutaneous sarcoidosis", "L98.5": "mucinosis",
    "E85.4 L99": "皮膚類澱粉沉著症、類澱粉苔癬、lichen amyloidosis、macular amyloidosis、cutaneous amyloidosis",
    "B35": "tinea、癬、皮膚黴菌感染", "B35.0": "頭癬、鬍癬、tinea capitis、tinea barbae", "B35.1": "灰指甲、臭甲、甲黴菌、onychomycosis", "B35.2": "tinea manuum",
    "B35.3": "香港腳、athlete's foot", "B35.4": "錢癬、圓癬、ringworm、金錢癬", "B35.6": "胯下癬、jock itch", "B36.0": "花斑癬、tinea versicolor",
    "B37.0": "鵝口瘡、thrush、口腔念珠菌", "B37.2": "皮膚念珠菌、cutaneous candidiasis、candidal intertrigo、candida intertrigo、candidal paronychia", "B37": "candida",
    "B07": "病毒疣、疣、wart、verruca", "B07.0": "足底疣、蹠疣、verruca plantaris", "B07.8": "尋常疣、扁平疣、魚鱗刺、common wart、flat wart",
    "A63.0": "菜花、尖圭濕疣、尖形濕疣、condyloma、genital wart", "B08.1": "傳染性軟疣、水瘤、MC",
    "B02": "皮蛇、飛蛇、蛇、shingles、herpes zoster、HZ", "B02.9": "帶狀疱疹", "B02.29 B02.22 B02.23": "疱疹後神經痛、帶狀疱疹後神經痛、PHN、postherpetic neuralgia", "B02.21": "Ramsay Hunt",
    "B00": "單純疱疹、HSV、herpes simplex", "B00.1": "唇疱疹、嘴唇疱疹、cold sore、herpes labialis", "A60": "生殖器疱疹、genital herpes",
    "B01": "varicella、chickenpox、出水珠", "B08.4": "手足口病、HFMD、hand foot mouth", "B08.2": "玫瑰疹、嬰兒玫瑰疹、roseola", "B08.3": "第五病", "B09": "病毒疹、viral exanthem",
    "L00": "SSSS", "L01": "黃水瘡、impetigo", "L03.01 L03.03": "甲溝炎、甲周炎、paronychia", "A46": "erysipelas", "L08.0": "pyoderma", "L08.1": "erythrasma、紅癬",
    "L05": "藏毛囊腫、pilonidal sinus", "A30": "麻風、痲瘋、leprosy", "A18.4": "皮膚結核", "A5 A64": "性傳染病、STD",
    "A51 A52 A53": "梅毒、syphilis", "A54": "淋病、gonorrhea", "B86": "疥蟲", "B85.0": "頭蝨、head lice", "B85.3": "陰蝨、crabs", "B88.0": "恙蟎、塵蟎、mites、毛囊蟲、蠕形蟎、demodex",
    "L82": "SK、脂漏性角化、老人斑、老人疣", "L72.0": "粉瘤、表皮樣囊腫、epidermoid cyst、epidermal inclusion cyst、EIC、粟粒腫、粟丘疹、milia、milium", "L72.3": "粉瘤、sebaceous cyst", "L72.11": "pilar cyst", "L72.12": "trichilemmal cyst、毛鞘囊腫",
    "L72.2": "steatocystoma", "D18.0": "hemangioma", "D18.01": "櫻桃血管瘤、cherry angioma、草莓樣血管瘤", "D18.1": "lymphangioma",
    "L91.8": "皮贅、贅皮、小肉芽、皮膚贅瘤、skin tag、acrochordon、軟纖維瘤", "L98.0": "pyogenic granuloma、PG", "Q82.5": "胎記、蒙古斑、葡萄酒色斑、焰色痣、port-wine stain、birthmark",
    "Q85.0": "neurofibromatosis、多發性神經纖維瘤", "Q85.01": "NF1", "Q85.1": "TSC、tuberous sclerosis",
    "L57.0": "AK、光化性角化症、solar keratosis", "L56.5": "DSAP、汗孔角化症", "L85.8": "KA、角化棘皮瘤、keratoacanthoma", "C46.0": "Kaposi sarcoma", "C84.0": "MF、mycosis fungoides", "C84.1": "Sezary",
    "D48.5": "neoplasm of uncertain behavior", "D49.2": "皮膚腫瘤、skin tumor",
    "L63": "AA、鬼剃頭、圓形禿", "L63.0": "AT", "L63.1": "AU", "L64": "AGA、雄性禿、禿頭、male pattern hair loss、女性禿", "L65.0": "TE、休止期掉髮、產後掉髮", "L65": "掉髮、落髮、脫髮、hair loss",
    "L66": "scarring alopecia", "L66.1": "LPP、lichen planopilaris", "F63.3": "拔毛癖、trichotillomania", "L68.0": "hirsutism、多毛",
    "L60.0": "嵌甲、凍甲、ingrown nail、ingrown toenail", "L60.1": "甲床分離、onycholysis", "L60.3": "指甲變形、nail dystrophy", "L60.4": "Beau's lines", "L60.8": "甲縱裂、黑甲、melanonychia",
    "L74.0 L74.3": "痱子、熱疹、miliaria", "L74.51 L74.52": "多汗症、hyperhidrosis", "L74.512": "手汗、手汗症", "L74.513": "腳汗、足汗", "L74.510": "腋下多汗、腋汗", "R61": "全身多汗、多汗症、盜汗",
    "L75.0": "狐臭、體臭、腋臭、腳臭、汗臭、bromhidrosis",
    "L80": "白癜風、白蝕症", "L81.0": "PIH、反黑、色素沉澱、發炎後色素沉著", "L81.1": "melasma、黃褐斑", "L81.2": "freckle、小雀斑", "L81.3": "CAL、cafe au lait、咖啡斑",
    "L81.4": "lentigo、曬斑、小痣、色斑", "L81.6": "色素減退、發炎後白斑、hypopigmentation", "L81.7": "PPD、Schamberg、色素性紫斑", "L83": "AN、acanthosis nigricans、黑棘皮病",
    "I78.1": "蜘蛛痣、蜘蛛血管瘤、spider angioma、telangiectasia、血管擴張、微血管擴張", "I73.0": "雷諾氏症、Raynaud", "I83": "靜脈曲張、浮腳筋、varicose vein", "I89.0": "淋巴水腫、lymphedema",
    "I87.2 I83.10 I83.11 I83.12": "鬱滯性皮膚炎、鬱積性皮膚炎、淤積性皮膚炎、stasis dermatitis",
    "L85.3": "皮膚乾燥、乾燥性皮膚、冬季癢、缺脂性皮膚炎、xerosis、dry skin", "L84": "厚繭、繭、corn、callus、硬皮", "L85.8 Q82.8": "毛孔角化症、毛孔角化、雞皮、keratosis pilaris、KP",
    "Q82.8": "Darier、Hailey-Hailey、汗孔角化症、porokeratosis", "L85.1": "keratoderma", "Q80": "魚鱗病、ichthyosis", "Q81": "EB、泡泡龍、epidermolysis bullosa",
    "L91.0": "蟹足腫、keloid、增生性疤痕、凸疤", "L90.5": "疤、疤痕、scar", "L90.6": "striae、肥胖紋、妊娠紋、生長紋", "L90.0": "LS、lichen sclerosus",
    "F42.4": "摳皮癖、skin picking、excoriation disorder", "L98.1": "自殘性皮膚炎、dermatitis artefacta", "F22": "寄生蟲妄想、delusional parasitosis", "R20.2": "皮膚麻、刺痛、蟻走感、paresthesia",
    "E11.62": "糖尿病足、糖尿病皮膚潰瘍、DM foot、diabetic foot ulcer", "I83.0": "靜脈潰瘍、venous ulcer",
    "L55": "sunburn", "L56.4": "PMLE、多形性日光疹、日光過敏", "L56.3": "solar urticaria", "L58": "放射線皮膚炎、radiation dermatitis", "L59.0": "熱性紅斑、erythema ab igne", "T69.1": "凍瘡、chilblain、pernio", "T33 T34": "凍傷、frostbite",
    "K12.0": "口腔潰瘍、嘴破、口瘡、aphthous ulcer、oral ulcer", "K13.0": "唇炎、cheilitis、嘴唇乾裂", "K13.21": "口腔白斑、leukoplakia",
    "R21": "起疹子、紅疹、rash、皮膚疹",
    # 其他科：只放最常一起開的，讓它們排在前面；其餘用官方名稱找得到
    "I10": "高血壓、HTN、hypertension", "E11.9": "糖尿病、DM、T2DM、diabetes", "E78.5": "高血脂、hyperlipidemia", "M10.9": "痛風、gout",
    "J06.9": "感冒、上呼吸道感染、URI", "J11.1": "流感、流行性感冒、flu、influenza", "J30.9": "過敏性鼻炎、鼻子過敏、allergic rhinitis", "J45.909": "氣喘、asthma", "J18.9": "肺炎、pneumonia",
    "K21.9": "胃食道逆流、GERD", "N39.0": "泌尿道感染、尿道炎、UTI", "R50.9": "發燒、發熱、fever", "R05.9": "咳嗽、cough", "G47.00": "失眠、insomnia", "K59.00": "便秘、constipation",
    "B18.1": "B肝、慢性B型肝炎、HBV", "B18.2": "C肝、慢性C型肝炎、HCV", "B20": "愛滋病、AIDS、HIV", "N18.9": "慢性腎臟病、CKD", "I63.9": "中風、stroke", "D64.9": "貧血、anemia",
    "F41.9": "焦慮、anxiety", "F32.A": "憂鬱症、depression", "M06.9": "類風濕性關節炎、RA", "M17": "退化性關節炎、膝蓋退化", "T78.40": "過敏、allergy", "T78.2": "過敏性休克、anaphylaxis",
    "Z48.02": "拆線、suture removal", "Z48.00 Z48.01": "換藥、傷口護理、wound care", "T81.31": "傷口裂開、dehiscence", "T81.4": "傷口感染、術後感染、wound infection、SSI",
}

#: 病歷常寫、官方名稱和英文索引都沒有的寫法；併進上面那張表
_IN_CHARTS = {
    "L40.8": "inverse psoriasis、flexural psoriasis、反轉型乾癬、erythrodermic psoriasis、紅皮性乾癬、nail psoriasis、指甲乾癬、scalp psoriasis、頭皮乾癬",
    "L30.1": "dyshidrotic eczema、dyshidrosis", "L30.0": "nummular dermatitis、discoid eczema", "L30.8": "asteatotic eczema、eczema craquele、xerotic eczema",
    "L21.9": "seborrheic dermatitis、seb derm", "L28.0": "lichen simplex chronicus、neurodermatitis", "L28.1": "nodular prurigo", "L25.9": "接觸性皮膚炎、contact derm", "L24.9": "irritant contact derm、IrCD", "L23.9": "allergic contact derm、AlCD", "L23.4": "allergic contact dermatitis due to hair dye",
    "L70.8": "steroid acne、acneiform eruption、類固醇痤瘡、痤瘡樣疹", "L71.8": "steroid rosacea、類固醇酒糟", "L90.5": "acne scar、痘疤",
    "B36.0": "pityrosporum folliculitis、malassezia folliculitis、皮屑芽孢菌毛囊炎、TV", "L73.8": "eosinophilic folliculitis、eosinophilic pustular folliculitis",
    "L82.0": "irritated seborrheic keratosis、inflamed SK、irritated SK", "L82.1": "stucco keratosis、dermatosis papulosa nigra、DPN",
    "L85.1": "palmoplantar keratoderma、PPK、掌蹠角化症", "L84": "clavus、雞眼",
    "B07.9": "viral wart、病毒疣", "B07.0": "plantar wart", "B07.8": "periungual wart、甲周疣", "B00.9": "HSV、herpes simplex、單純疱疹",
    "B02.30": "herpes zoster ophthalmicus、HZO、眼部帶狀疱疹", "B02.29": "post-herpetic neuralgia", "B00.0": "kaposi varicelliform eruption、eczema herpeticum、卡波西水痘樣疹、疱疹性濕疹",
    "B35.2": "tinea manus", "B35.8": "tinea faciei、tinea incognito、Majocchi granuloma、臉癬", "B37.9": "candidiasis、念珠菌感染", "B37.31": "vulvovaginal candidiasis、VVC",
    "B43.9": "chromoblastomycosis、著色芽生菌病", "B85.3": "pubic lice", "B08.20": "roseola infantum", "L08.89": "pitted keratolysis、蹠部凹窩性角質鬆解症", "B04": "mpox、猴痘、M痘",
    "B76.9": "larva migrans、皮膚幼蟲移行症",
    "L27.0": "MP eruption、maculopapular eruption、maculopapular drug eruption、AGEP、急性廣泛性發疹性膿疱症", "L27.1": "hand-foot syndrome、手足症候群、固定性藥物疹、localized drug eruption",
    "C86.6": "lymphomatoid papulosis、LyP", "C84.A0": "CTCL、cutaneous T-cell lymphoma、皮膚T細胞淋巴瘤",
    "L12.1": "mucous membrane pemphigoid、cicatricial pemphigoid", "L13.8": "linear IgA bullous dermatosis、linear IgA disease、LABD",
    "L81.8": "ashy dermatosis、erythema dyschromicum perstans、EDP、灰皮病", "L81.6": "nevus depigmentosus、去色素痣",
    "L81.5": "idiopathic guttate hypomelanosis、IGH、老年性白斑", "L66.8": "frontal fibrosing alopecia、FFA", "L64.9": "androgenetic alopecia、female pattern hair loss、FPHL",
    "L74.510": "axillary hyperhidrosis", "L74.512": "palmar hyperhidrosis", "L74.513": "plantar hyperhidrosis", "L74.519": "多汗症、hyperhidrosis",
    "L60.0": "ingrowing toenail、onychocryptosis", "L60.3": "onychodystrophy、trachyonychia、twenty nail dystrophy、二十甲", "L60.8": "longitudinal melanonychia、LM",
    "H61.00": "chondrodermatitis nodularis helicis、CNH", "N48.0": "BXO、balanitis xerotica obliterans", "L90.0": "LSA、lichen sclerosus et atrophicus",
    "R23.3": "petechiae、紫斑點", "L95.8": "LCV、leukocytoclastic vasculitis、cutaneous small vessel vasculitis、白血球破碎性血管炎", "M31.8": "urticarial vasculitis、蕁麻疹性血管炎", "L95.9": "cutaneous vasculitis",
    "Q82.5": "PWS、nevus flammeus、epidermal nevus、nevus sebaceous、皮脂腺痣、表皮痣", "D18.01": "venous lake、靜脈湖",
    "D36.10": "neurofibroma、神經纖維瘤", "L56.9": "photodermatitis、光敏性皮膚炎", "L57.8": "photoaging、光老化、dermatoheliosis",
    "L29.0": "anal itching、anal pruritus", "L29.1": "scrotal pruritus、scrotal itching、陰囊癢、陰囊搔癢", "L29.8": "uremic pruritus、senile pruritus、老年性搔癢、尿毒性搔癢、notalgia paresthetica",
    "Q82.8": "pseudoxanthoma elasticum、PXE、Darier disease、Hailey-Hailey disease", "D47.01": "urticaria pigmentosa、色素性蕁麻疹、telangiectasia macularis eruptiva perstans、TMEP、cutaneous mastocytosis、皮膚肥大細胞增生症、solitary mastocytoma", "Q82.2": "congenital cutaneous mastocytosis",
    "E75.5": "xanthoma、黃色瘤", "H02.60": "xanthelasma、眼瞼黃斑瘤", "L26": "erythroderma", "D89.813": "GVHD", "K11.6": "mucocele、黏液囊腫、mucous cyst of lip",
    "M67.40": "digital mucous cyst、digital myxoid cyst、指端黏液囊腫、ganglion cyst、腱鞘囊腫", "F42.4": "neurotic excoriation、prurigo excoriee", "L93.2": "lupus panniculitis、lupus profundus",
    "M79.3": "lipodermatosclerosis、脂質皮膚硬化症", "Q38.6": "Fordyce spots、Fordyce disease", "D76.3": "juvenile xanthogranuloma、JXG、幼年性黃色肉芽腫",
    "L83": "confluent and reticulated papillomatosis、CARP、黑色棘皮症", "O26.86": "PUPPP、PUPP", "R23.4": "peeling skin、desquamation、脫皮", "L98.5": "scleromyxedema、scleredema、lichen myxedematosus",
    "L53.8": "necrolytic migratory erythema", "E83.2": "acrodermatitis enteropathica、腸病變性肢端皮膚炎", "Q84.1": "monilethrix、念珠狀髮、uncombable hair",
    "L05.91": "pilonidal cyst", "L05.92": "pilonidal sinus", "Q18.1": "preauricular sinus、preauricular fistula、耳前瘻管", "Q83.3": "accessory nipple、supernumerary nipple、副乳頭",
    "K13.0": "angular cheilitis、口角炎", "L71.9": "酒糟性皮膚炎", "Q80.9": "魚鱗癬", "M34.9": "硬皮症、systemic sclerosis", "L80": "白斑症、白斑", "L81.9": "黑斑、dyspigmentation",
    "L23.0": "nickel dermatitis、nickel allergy、contact dermatitis due to nickel、鎳過敏", "A51.39": "secondary syphilis、二期梅毒", "L85.8": "lichen spinulosus", "M86.30": "SAPHO syndrome、SAPHO",
    "B08.1": "molluscum", "A60": "herpes genitalis", "L50.3": "dermatographism、皮膚劃紋症", "L81.0": "post-inflammatory hyperpigmentation、postinflammatory hyperpigmentation",
    "D69.0": "Henoch-Schonlein purpura、Henoch-Schönlein purpura", "L10.2": "pemphigus foliaceus", "A18.4": "cutaneous tuberculosis、cutaneous TB", "L81.4": "solar lentigo、senile lentigo、日光性黑子",
    "L40.1": "膿疱性乾癬", "L91.8": "息肉狀皮贅", "A63.0": "尖銳濕疣", "L29.9": "搔癢", "L29.2": "vulvar itching、vulvar pruritus、外陰搔癢",
    "I83.0": "stasis ulcer、鬱積性潰瘍", "K12.1": "oral ulcers",
}
for _code, _names in _IN_CHARTS.items():
    ALIASES[_code] = f"{ALIASES[_code]}、{_names}" if _code in ALIASES else _names

#: 皮膚科常用、別科也在用的縮寫：快查把這些意思排在最前面並請醫師確認；讀病歷時不自動猜
SHORT = {short: tuple(codes.split()) for short, codes in {
    "CU": "L50.5 L50.8 K51.90", "TC": "B35.4 B35.6 B35.0", "NF": "Q85.00 M72.6", "MM": "C43.9 C90.00", "KS": "C46.9", "KD": "M30.3", "BD": "M35.2 D04.9", "SS": "M35.00 M34.9 L00", "RP": "I73.00 M94.1", "LV": "L95.0", "PAN": "M30.0",
    "SPD": "L13.1", "SPP": "L41.3", "NLD": "L92.1", "CMN": "D22.9 Q82.5", "IDN": "D22.9", "DN": "D22.9 E11.21", "IH": "D18.01 K40.90", "GW": "A63.0", "VV": "B07.8 I83.90", "SU": "L56.3",
    "MPE": "L27.0 J91.0", "HLD": "E78.5 M51.26", "DLP": "E78.5", "PEP": "O26.86", "ICP": "O26.619", "TE": "L65.0", "AN": "L83", "VZV": "B02.9 B01.9", "PG": "L88 L98.0",
    "HAE": "D84.1", "PV": "L10.0 B36.0", "IBD": "K50.90 K51.90", "CRC": "C18.9 C20 C19", "CAD": "I25.10 L57.1", "EPP": "E80.0", "PCT": "E80.1", "ALCL": "C86.6 C84.60", "RPC": "L87.1", "OM": "B35.1 H66.90", "HT": "I10 E06.3", "PD": "G20 Z99.2", "PU": "L89.90 K27.9", "CD": "L25.9 K50.90", "ACA": "L90.4", "LE": "L93.0 M32.9", "AU": "L63.1", "PL": "L41.1 L41.0",
}.items()}

#: 皮膚科病歷上只有一個意思的寫法：讀病歷和快查都直接用
SURE = {"sccis": "D04.9", "scc in situ": "D04.9", "ccca": "L66.8", "central centrifugal cicatricial alopecia": "L66.8", "isk": "L82.0", "dfu": "E11.621", "vlu": "I83.009", "venous leg ulcer": "I83.009",
        "igav": "D69.0", "lgv": "A55", "infantile hemangioma": "D18.01", "嬰兒血管瘤": "D18.01", "intrahepatic cholestasis of pregnancy": "O26.619", "妊娠肝內膽汁淤積": "O26.619"}

#: 只打這個詞、沒說是哪一種時，搜尋第一個給的代碼（常用清單裡的是某一種，不是全部）
MEANS = SURE | {"syphilis": "A53.9", "梅毒": "A53.9", "scarring alopecia": "L66.9", "cicatricial alopecia": "L66.9", "疤痕性禿髮": "L66.9", "vasculitis": "L95.9", "pemphigoid": "L12.9",
         "lichen amyloidosis": "E85.4", "prurigo simplex": "L28.2", "stasis dermatitis": "I87.2", "itchy eczema": "L30.9", "hand eczema": "L30.9", "chronic hand eczema": "L30.9"}
