"""外傷的診斷碼：哪一種傷、哪個部位、哪一側（使用者 2026-12-26：外傷全部補齊）。

答案照官方 ICD-10-CM 2023 索引與類目表；例句都是編的。
"""
from __future__ import annotations

from datetime import date

import pytest

from dxcodes import injuries
from dxcodes.book import Book
from dxcodes.notes import Reader

TODAY = date(2026, 12, 26)


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def reader(book):
    return Reader(book)


def _read(reader, plan, history="", signs=""):
    reading = reader.sort_out(history, signs, plan, today=TODAY)
    return (" ".join(one.code for one in reading.found if not one.spare and not one.unsure),
            " ".join(one.code for one in reading.doubtful))


def _same(given, wanted):
    return sorted(given.split()) == sorted(wanted.split())


def test_every_code_it_can_make_is_on_the_official_list(book):
    codes = injuries.every_code()
    assert len(codes) > 1500 and not [code for code in codes if code not in book.row]


@pytest.mark.parametrize("plan, codes", [
    # 咬傷、抓傷：以前整句讀不到
    ("dog bite, right hand", "S61.451A"), ("左小腿被狗咬", "S81.852A"), ("cat bite, left index finger", "S61.251A"), ("貓抓傷 左前臂", "S50.812A"),
    ("bitten by dog on right thigh", "S71.151A"), ("dog bite, R't forearm", "S51.851A"), ("dog bite 3 days ago, right calf", "S81.851A"), ("human bite, left arm", "S41.152A"),
    ("dog bite, left buttock", "S31.825A"), ("dog bite, lower back", "S31.050A"), ("dog bite wound, R hand, infected", "S61.451A"),
    # 哪一根手指、腳趾：以前食指會給成拇指
    ("laceration, right index finger, 2 cm", "S61.210A"), ("割傷 左手拇指", "S61.012A"), ("laceration, right hand, index finger", "S61.210A"), ("laceration, L't 3rd finger", "S61.213A"),
    ("laceration over right index and middle fingers", "S61.210A S61.212A"), ("右手中指割傷 併指甲受損", "S61.312A"), ("splinter, left index finger", "S60.451A"), ("木刺 右手食指", "S60.450A"),
    ("左第二趾割傷", "S91.115A"), ("laceration, left big toe with nail damage", "S91.212A"),
    # 撕裂傷、穿刺傷的部位
    ("laceration, forehead", "S01.81XA"), ("下巴撕裂傷", "S01.81XA"), ("laceration wound over left eyebrow", "S01.112A"), ("ear laceration, left", "S01.312A"), ("lip laceration", "S01.511A"),
    ("Laceration of left cheek", "S01.412A"), ("right palm laceration with foreign body", "S61.421A"), ("skin tear, left forearm", "S51.812A"), ("釘子刺傷 右腳", "S91.331A"), ("stepped on a nail, right foot", "S91.331A"),
    ("needle stick injury, left index finger", "S61.231A"), ("traumatic wound, left leg", "S81.802A"),
    # 擦傷、挫傷
    ("abrasion, face", "S00.81XA"), ("bruise right arm", "S40.021A"), ("nose abrasion", "S00.31XA"), ("瘀青 左小腿", "S80.12XA"), ("contusion, upper back", "S20.229A"), ("friction blister, left heel", "S90.822A"),
    ("crush injury, right thumb", "S67.01XA"), ("壓傷 右手拇指", "S67.01XA"), ("subungual hematoma, left great toe", "S90.212A"), ("右大腳趾撞傷 甲下瘀血", "S90.211A"), ("左腳踝扭傷", "S93.402A"),
    # 蟲咬、螫傷
    ("蚊蟲叮咬 雙下肢", "S80.861A S80.862A"), ("tick bite, left thigh", "S70.362A"), ("bee sting, right hand", "T63.441A"), ("被虎頭蜂螫 頭部", "T63.451A"), ("jellyfish sting, left leg", "T63.621A"),
    ("蜈蚣咬傷 左腳", "T63.411A"), ("spider bite, left arm", "T63.301A"),
    # 燙傷
    ("scald burn, left foot, 2nd degree", "T25.222A"), ("燙傷 右手背", "T23.061A"), ("燙傷 淺二度 左小腿及左足背", "T24.232A T25.222A"), ("oil burn, right forearm, with blisters", "T22.211A"),
    ("scald burn face 1st degree & R hand 2nd degree", "T20.10XA T23.201A"), ("chemical burn, right hand", "T23.401A"), ("scald L lower leg, 2nd degree burn", "T24.232A"), ("凍傷 右手手指", "T33.531A"),
    # 好幾處、好幾種
    ("abrasion, both knees", "S80.211A S80.212A"), ("abrasion over left elbow and right knee", "S50.312A S80.211A"), ("car accident, abrasion over face, left hand and right knee", "S00.81XA S60.512A S80.211A"),
    ("左膝擦傷，右肘挫傷", "S80.212A S50.01XA"), ("laceration forehead, left knee abrasion", "S01.81XA S80.212A"), ("abrasion face, contusion left knee", "S00.81XA S80.02XA"), ("擦挫傷 左膝", "S80.212A S80.02XA"),
    # 「back of right hand」是手背，不是背部加手；「index finger of left hand」只有一根手指
    ("2nd degree burn, back of right hand", "T23.261A"), ("insect bite, back of L hand", "S60.562A"), ("contusion, back of left thigh", "S70.12XA"), ("insect bite on back of neck", "S10.96XA"),
    ("laceration, index finger of L hand", "S61.211A"), ("abrasion, ring finger of left hand", "S60.415A"), ("laceration, great toe of L foot", "S91.112A"), ("splinter, palm of R hand", "S60.551A"),
    ("Superficial frostbite, fingers of both hands", "T33.531A T33.532A"), ("2nd degree burn, R forearm and dorsum of R hand", "T22.211A T23.261A"), ("third degree burn, dorsal hand, R", "T23.361A"),
    # 同一隻手好幾根手指的燙傷是一個代碼
    ("2nd degree burn, L index, middle and ring fingers", "T23.232A"), ("左手食指及中指二度燙傷", "T23.232A"), ("second degree scald, right thumb and right index finger", "T23.241A"),
    # 急診常用的寫法
    ("L/W L 5th finger 2 cm", "S61.217A"), ("A/W: L lower leg, L foot", "S80.812A S90.812A"), ("R forearm cut by glass 4cm, suture", "S51.811A"), ("左手食指割傷 1cm 縫合2針", "S61.211A"),
    ("chemical burn by acid, left ring finger, 2nd degree", "T23.622A"), ("撕裂傷 右前臂 4cm 及 左手肘 2cm", "S51.811A S51.012A"), ("Contusion: 1) R knee 2) L lower leg", "S80.01XA S80.12XA"),
    ("左大腳趾甲下血腫", "S90.212A"), ("右手拇指甲下血腫", "S60.111A"), ("血泡 右腳大拇趾", "S90.421A"), ("scalp avulsion", "S08.0XXA"), ("black eye, left (periorbital contusion)", "S00.12XA"), ("superficial FB of cheek", "S00.85XA"),
    ("stingray sting, R't foot", "T63.511A"), ("毛毛蟲螫傷 頸部", "T63.431A"), ("紅火蟻叮咬 左足", "T63.421A"), ("venomous snake bite, L foot, antivenom given", "T63.001A"),
    ("frostbite with tissue necrosis, right toes", "T34.831A"), ("Animal bite, Lt ankle, wound irrigation", "S91.052A"),
    # 和別的診斷寫在一起
    ("cellulitis of left leg after insect bite", "L03.116 S80.862A"), ("tinea pedis, both feet; laceration of right heel", "B35.3 S91.311A"), ("nevus, back; bruise left thigh", "D22.5 S70.12XA"),
])
def test_a_clear_injury_is_ticked(reader, plan, codes):
    ticked, _asked = _read(reader, plan)
    assert _same(ticked, codes)


@pytest.mark.parametrize("plan, codes", [
    ("dog bite", "T14.8XXA"), ("multiple abrasions", "T07.XXXA"),                                    # 沒寫部位
    ("snake bite, right foot", "T63.001A S91.351A"), ("蜂螫 右手", "T63.441A T63.461A T63.451A"),       # 有沒有毒、哪一種蜂
    ("傷口 右小腿", "S81.801A"), ("外傷 左手", "S61.402A S60.222A"), ("hematoma, forehead", "S00.83XA"),   # 說得籠統
    ("2nd degree burn, SSD cream", "T30.0"), ("chemical burn", "T30.4"), ("左小腿壓傷", "S87.82XA L89.90"), ("sea urchin sting, R foot", "T63.691A"),
    ("s/p laceration repair, right hand", "S61.411A"), ("foreign body, right sole", "S90.851A"),
])
def test_an_unclear_injury_is_asked(reader, plan, codes):
    ticked, asked = _read(reader, plan)
    assert not ticked and _same(asked, codes)


@pytest.mark.parametrize("history, signs, plan, ticked", [
    # 疤、色素沉著：傷是以前的
    ("", "", "keloid after laceration, chin", "L91.0"), ("", "", "PIH after burn, right hand", "L81.0"), ("", "", "laceration scar, forehead", "L90.5"), ("", "", "old laceration scar, chin", "L90.5"),
    ("", "", "蟹足腫 胸口 (蚊蟲叮咬後)", "L91.0"), ("", "", "疤痕 左膝 擦傷後", "L90.5"), ("", "", "keloid, chest, after insect bite", "L91.0"), ("", "", "Burn scar, R hand", "L90.5"),
    # 手術的傷口
    ("", "", "s/p punch biopsy L leg, open wound care", ""), ("", "", "s/p excision, open wound, back", ""), ("雷射後傷口", "", "post laser wound, face, fucidin", ""), ("", "", "Epidermal cyst s/p I&D, open wound packing, back", "L72.0"),
    ("機器壓傷", "", "crushing injury of right hand", "S67.21XA"),
    # 不是外傷的代碼
    ("", "", "cat scratch disease", "A28.1"), ("", "", "sunburn, face", "L55.9"), ("", "", "burning sensation, both feet", ""), ("", "", "corneal abrasion, right eye", ""), ("", "", "Achilles tendon laceration", ""),
    ("", "", "postoperative hematoma, scalp", ""), ("", "", "wound care, left foot", ""), ("", "", "pressure injury, sacrum, stage 2", "L89.152"), ("", "", "no laceration", ""),
    ("", "", "eczema, avoid scratch", "L30.9"), ("", "", "eczema\nP: avoid insect bite, burn care", "L30.9"), ("", "", "prurigo nodularis with excoriation, both legs", "L28.1"),
    # 病史、徵候裡順便提到的
    ("鼻子上傷口半年不會好", "", "BCC, nose", "C44.311"), ("burn injury in childhood", "", "vitiligo", "L80"), ("insect bite?? 不像, 較像 urticaria", "wheals", "A: urticaria", "L50.9"),
    ("", "abrasion over left elbow", "eczema", "L30.9"), ("手臂常常瘀青", "", "senile purpura", "D69.2"),
])
def test_a_word_that_is_not_todays_injury_is_left_alone(reader, history, signs, plan, ticked):
    given, asked = _read(reader, plan, history, signs)
    assert _same(given, ticked) and not [code for code in asked.split() if code in injuries.every_code()]


def test_the_place_may_be_in_another_field(reader):
    assert _read(reader, "dog bite", "bitten yesterday", "bite wound over right thenar, 1 cm") == ("", "S61.451A")
    assert _read(reader, "dog bite", "", "wounds on right hand and left leg") == ("", "T14.8XXA")      # 不只一處：不猜


def test_the_degree_may_be_in_another_visit(reader):
    history = "2026/12/10 hot soup scald L lower leg 2nd degree burn\n2026/12/24 burn left lower leg healing"
    assert _read(reader, "silver cream", history)[0] == "T24.232A"


@pytest.mark.parametrize("history, plan, ticked, asked", [
    # 「pressure injury of sacrum」是壓瘡；神經損傷也不是皮膚的外傷
    ("", "pressure injury of sacrum, stage 2", "L89.152", ""), ("", "pressure injury over right heel", "L89.619", ""), ("", "nerve injury of left hand", "", ""), ("", "blunt injury to left knee", "", "S81.002A S80.02XA"),
    # 很久以前的傷；幾天前的還是這次的，別的事是幾年前也不影響
    ("burn injury on left hand in childhood", "vitiligo", "L80", ""), ("dog bite on right hand 5 years ago", "vitiligo", "L80", ""), ("2020 laceration left forearm", "vitiligo", "L80", ""), ("去年右前臂燙傷", "白斑", "L80", ""),
    ("", "h/o burn, left hand", "", ""), ("", "laceration L forearm 2019", "", ""), ("", "history of dog bite 2 days ago, right hand", "S61.451A", ""), ("", "3天前右前臂燙傷", "T22.011A", ""),
    ("", "dog bite R hand, tetanus vaccine 5 years ago", "S61.451A", ""),
    # 化學灼傷有自己的代碼；擦夫西地酸（fusidic acid）不是
    ("", "chemical burn R hand 2nd degree", "T23.601A", ""), ("", "acid burn of left forearm, 2nd degree", "T22.612A", ""), ("", "chemical burn face 1st degree & R hand 2nd degree", "T20.50XA T23.601A", ""),
    ("", "化學灼傷 二度 右手", "T23.601A", ""), ("", "強酸灼傷 二度 右手", "T23.601A", ""), ("", "右手燙傷 硫酸", "T23.401A", ""), ("", "2nd degree burn R hand with fusidic acid cream", "T23.201A", ""),
    ("", "2nd degree burn R hand, fusidic acid", "T23.201A", ""), ("", "scald burn R hand, fusidic acid", "T23.001A", ""), ("", "右手二度燙傷, 夫西地酸", "T23.201A", ""), ("", "熱水燙傷 右手 夫西地酸", "T23.001A", ""),
    ("", "fusidic acid, burn R hand", "T23.001A", ""), ("", "fusidic acid burn R hand", "T23.001A", ""), ("", "salicylic acid burn L foot", "T25.422A", ""), ("", "夫西地酸 燙傷 右手", "T23.001A", ""), ("", "burn R hand, hyaluronic acid dressing", "T23.001A", ""), ("", "right hand burn, by sulfuric acid", "T23.401A", ""), ("", "鹽酸灼傷 右手", "T23.401A", ""),
    # 罐頭、菸頭、石頭、椅背、手機都不是部位
    ("", "罐頭割傷 右手食指", "S61.210A", ""), ("", "菸頭燙傷 左手背", "T23.062A", ""), ("", "石頭砸傷 右腳大拇趾", "S97.111A", ""), ("", "跌倒頭撕裂傷", "S01.91XA", ""), ("", "手機燙傷 左大腿", "T24.012A", ""),
    ("", "桌腳撞傷 右小腿", "S80.11XA", ""), ("", "椅背撞傷 右前臂", "S50.11XA", ""),
    # 「慢性」說的是別的病
    ("", "慢性濕疹, B肝", "L30.9", "B18.1 B19.10"), ("", "B肝 慢性蕁麻疹", "L50.8", "B18.1 B19.10"), ("", "B肝, 慢性C肝", "B18.2", "B18.1 B19.10"), ("PMH: chronic kidney disease, hepatitis B", "eczema", "L30.9 N18.9", "B18.1 B19.10"),
    ("", "慢性B肝、慢性C肝", "B18.1 B18.2", ""), ("PMH: HBV carrier, HCV carrier", "eczema", "L30.9 B18.1 B18.2", ""), ("", "急性B肝", "B16.9", ""),
    ("", "hepatitis B, chronic", "B18.1", ""), ("", "HBV, inactive carrier", "B18.1", ""), ("", "chronic viral hepatitis C", "B18.2", ""), ("", "B肝帶原", "B18.1", ""),
])
def test_what_the_review_found(reader, history, plan, ticked, asked):
    given, unsure = _read(reader, plan, history)
    assert _same(given, ticked) and _same(unsure, asked)


@pytest.mark.parametrize("plan, ticked, asked", [
    # 使用者 2026-12-26 逐項定案
    ("紅斑性狼瘡", "", "M32.9 L93.0"), ("DM", "E11.9", ""), ("AD", "L20.9", ""), ("AA", "L63.9", ""), ("PR", "L42", ""), ("LS", "L90.0", ""), ("MF", "C84.00", ""),
    ("B肝", "", "B18.1 B19.10"), ("hepatitis C", "", "B18.2 B19.20"), ("慢性B肝", "B18.1", ""), ("HBV carrier", "B18.1", ""), ("CHC", "B18.2", ""),
])
def test_what_the_physician_decided(reader, plan, ticked, asked):
    given, unsure = _read(reader, plan)
    assert _same(given, ticked) and _same(unsure, asked)
