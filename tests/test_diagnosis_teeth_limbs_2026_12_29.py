"""牙科、整形、骨科、兒科常見的寫法（句子都是自己編的，代碼照官方索引）。"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dxcodes import department, fractures, stated, teeth, whole_note
from dxcodes.book import Book
from dxcodes.notes import Reader

TEETH, LIMBS, CHILD = "耳鼻喉", "骨科與復健", "兒科與先天"


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(Book())


def _read(reader: Reader, part: str, plan: str, history: str = "", signs: str = "") -> tuple[set[str], set[str]]:
    seen = reader.sort_out(history, signs, plan, today=date(2026, 12, 28), ticked=("通用", part))
    return {one.code for one in seen.found if not one.spare and not one.unsure}, {one.code for one in (*seen.found, *seen.doubtful)}


@pytest.mark.parametrize("part, plan, codes", [
    (TEETH, "#36 occlusal caries, deep, into dentin", {"K02.52"}),
    (TEETH, "#14 proximal caries, dentin", {"K02.62"}),
    (TEETH, "#37 buccal pit caries, enamel only", {"K02.51"}),
    (TEETH, "ECC, multiple", {"K02.9"}),
    (TEETH, "#11 concussion", {"S03.2XXA"}),
    (TEETH, "Cl III malocclusion", {"M26.213"}),
    (TEETH, "1. 安格氏二級咬合不正\n2. 齒列擁擠", {"M26.212", "M26.31"}),
    (TEETH, "Skeletal Class III malocclusion", {"M26.213"}),
    (TEETH, "TMD, L't, disc displacement with reduction", {"M26.632"}),
    (TEETH, "右下頜下腺結石", {"K11.5"}),
    (TEETH, "右側舌緣創傷性潰瘍", {"K14.0"}),
    (TEETH, "全口假牙壓迫性潰瘍(下顎左側牙床)", {"K06.2"}),
    (TEETH, "paresthesia of R lower lip after #48 surgery", {"R20.2"}),
    (LIMBS, "nevus, L cheek\nexcision + patho today, 6-0 nylon x4, r/s 5 days", {"D22.39"}),
    (LIMBS, "左前臂深二度燙傷,癒合中\n續用銀離子敷料", {"T22.212D"}),
    (LIMBS, "Varicose veins of the left leg with ulcer of the left ankle, fat layer exposed.", {"I83.023", "L97.322"}),
    (LIMBS, "左側完全性唇裂合併硬顎及軟顎裂", {"Q37.5"}),
    (LIMBS, "soft tissue mass, L forearm", {"R22.32"}),
    (LIMBS, "CTS, BL", {"G56.03"}),
    (LIMBS, "Ptosis, BL, acquired\nDermatochalasis, BL upper lids", {"H02.403", "H02.831", "H02.834"}),
    (LIMBS, "UCLP, L, complete", {"Q37.5"}),
    (LIMBS, "Capsular contracture of breast implant, right (Baker III)", {"T85.44XA"}),
    (LIMBS, "Nasal bone fracture\n今日移除鼻夾板", {"S02.2XXD"}),
    (LIMBS, "Nasal bone fracture\n下週移除夾板", {"S02.2XXA"}),
    (LIMBS, "subcutaneous mass, back", {"R22.2"}),
    (LIMBS, "左眼麻痺性兔眼(上眼瞼)", {"H02.234"}),
    (LIMBS, "Acquired deformity of the external nose", {"M95.0"}),
    (TEETH, "Class II div 1 malocclusion", {"M26.212"}),
    (TEETH, "over-retained deciduous 71, 81", {"K00.6"}),
    (TEETH, "缺牙 14 15，牙周病造成", {"K08.429"}),
    (TEETH, "ARTHRALGIA, LEFT TMJ\nMYALGIA OF LEFT MASSETER MUSCLE", {"M26.622", "M79.11"}),
    (TEETH, "局部牙齦退縮 41", {"K06.010"}),
    (TEETH, "Traumatic ulcer, L't lateral tongue", {"K14.0"}),
    (TEETH, "#22 porcelain fracture of crown", {"K08.539"}),
    (TEETH, "#37 combined endo-perio lesion", {"K05.5"}),
    (LIMBS, "T2DM, PAOD with gangrene of left 2nd toe", {"E11.52"}),
    (LIMBS, "Botox: glabella 20U, crow's feet 12U each side", {"Z41.1"}),
    (LIMBS, "Nasal bone fracture, displaced\nclosed reduction under IVG tomorrow, 術後鼻夾板一週", {"S02.2XXA"}),
    (LIMBS, "laceration, left index finger\ntendon repair under local, splint in extension 4-6 wks, 之後復健", {"S61.211A"}),
    (TEETH, "#46 occlusal caries penetrating to pulp", {"K02.53"}),
    (TEETH, "全口慢性牙周炎 (generalized chronic periodontitis), moderate", {"K05.322"}),
    (TEETH, "缺牙 46 (因齲齒拔除)", {"K08.439"}),
    (TEETH, "R/T TMJ arthralgia", {"M26.621"}),
    (TEETH, "Left lateral tongue border cancer", {"C02.1"}),
    (TEETH, "右側下顎骨體骨折 術後 5 週", {"S02.601D"}),
    (TEETH, "caries: 52,51 (smooth surface, dentin); 54,64 (pit & fissure, dentin)", {"K02.62", "K02.52"}),
    (TEETH, "纖維瘤 (fibroma), right buccal mucosa", {"D10.39"}),
    (TEETH, "#26 fractured amalgam restoration w/ loss of material", {"K08.531"}),
    (TEETH, "herpetic gingivostomatitis\n留意脫水", {"B00.2"}),
    (LIMBS, "Laceration, left eyebrow\nremoval of stitches on day 6", {"S01.112A"}),
    (LIMBS, "DM foot (type 2) with gangrene, left 2nd toe, PAOD", {"E11.52"}),
    (LIMBS, "cosmetic botulinum toxin injection", {"Z41.1"}),
    (LIMBS, "Surgical wound infection, left calf, superficial", {"T81.41XA"}),
    (LIMBS, "Wound dehiscence, superficial, s/p scar revision", {"T81.31XA"}),
    (LIMBS, "L1 OP compression fracture, s/p VP 2 months, healing", {"M80.08XD"}),
    (LIMBS, "Left distal radius intraarticular fx, post-op 6 wks, healing", {"S52.572D"}),
    (LIMBS, "Rt humeral supracondylar fracture, emergent CRPP tonight\nwatch compartment syndrome", {"S42.411A"}),
    (TEETH, "鄰接面齲齒(牙本質)", {"K02.62"}),
    (TEETH, "Complete edentulism (periodontal disease)", {"K08.129"}),
    (TEETH, "masseter myalgia", {"M79.11"}),
    (TEETH, "buccal cancer s/p WE, no evidence of recurrence", set()),
    (LIMBS, "Osteoporotic femoral neck fracture, right, s/p hemiarthroplasty 1 month", {"M80.051D", "Z96.641"}),
    (LIMBS, "Osgood-Schlatter disease, bil", {"M92.523"}),
    (LIMBS, "Lt index flexor tendon laceration s/p repair, POD 25", {"S66.121D"}),
    (LIMBS, "2nd degree scald burn, ant. chest wall + Lt upper arm", {"T21.21XA", "T22.232A"}),
    (LIMBS, "well-differentiated SCC, left cheek", {"C44.329"}),
    (LIMBS, "consult for double eyelid surgery, cosmetic", {"Z41.1"}),
    (CHILD, "過敏性鼻炎(塵蟎)", {"J30.89"}),
    (CHILD, "DTaP-IPV today (R arm)", {"Z23"}),
    (CHILD, "6-in-1 #3", {"Z23"}),
    (TEETH, "#21 lateral luxation", {"S03.2XXA"}),
    (TEETH, "急性智齒周圍炎 #38", {"K05.20"}),
    (TEETH, "#36 根尖周圍炎", {"K04.5"}),
    (TEETH, "#36 failed RCT, re-endo", {"M27.59"}),
    (TEETH, "previously treated tooth #36, underfilled", {"M27.53"}),
    (TEETH, "Chronic periodontitis, localized (#16, 26), severe", {"K05.313"}),
    (TEETH, "missing #36", {"K08.409"}),
    (TEETH, "congenitally missing #35", {"K00.0"}),
    (TEETH, "萌發遲緩 #21", {"K00.6"}),
    (TEETH, "OKC, left mandible", {"D16.5"}),
    (TEETH, "disc displacement without reduction, left TMJ", {"M26.632"}),
    (TEETH, "拔牙後出血", {"K91.840"}),
    (TEETH, "矯正調整", {"Z46.4"}),
    (TEETH, "denture sore, left lower ridge", {"K06.2"}),
    (TEETH, "pyogenic granuloma, gingiva", {"K06.8"}),
    (LIMBS, "s/p L4-5 TLIF, 3M", {"Z98.1"}),
    (LIMBS, "OA, DIP joints, both hands", {"M19.041", "M19.042"}),
    (LIMBS, "ankle OA, right, post-traumatic", {"M19.171"}),
    (LIMBS, "L DRF s/p ORIF 6 wks", {"S52.502D"}),
    (LIMBS, "left femoral ITF s/p gamma nail 1M", {"S72.142D"}),
    (LIMBS, "nonunion, left tibia", {"S82.202K"}),
    (LIMBS, "scaphoid nonunion, right", {"S62.001K"}),
    (LIMBS, "Colles fracture, right, cast 4 wks", {"S52.531D"}),
    (LIMBS, "finger fx, right index, proximal phalanx, cast 3 wks", {"S62.610D"}),
    (LIMBS, "ankle sprain, right, ATFL", {"S93.491A"}),
    (LIMBS, "calf muscle strain, right", {"S86.111A"}),
    (LIMBS, "digital nerve injury, right little finger, s/p repair", {"S64.496D"}),
    (LIMBS, "FDP laceration, left ring finger, zone II, s/p repair", {"S66.125D"}),
    (LIMBS, "hammer toe, right 2nd", {"M20.41"}),
    (LIMBS, "osteomyelitis, right tibia, chronic", {"M86.661"}),
    (LIMBS, "osteochondroma, left distal femur", {"D16.22"}),
    (LIMBS, "removal of implant, right ankle", {"Z47.2"}),
    (LIMBS, "-> R TKA 2027/01/11", set()),
    (LIMBS, "DXA to check osteoporosis", set()),
    (LIMBS, "acquired absence of left breast", {"Z90.12"}),
    (LIMBS, "SSI, right thigh", {"T81.49XA"}),
    (LIMBS, "3rd degree burn, right leg, s/p STSG 2 wks", {"T24.331D"}),
    (LIMBS, "1/25 GA", set()),
    (TEETH, "bone loss around implant #26", {"M27.62"}),
    (TEETH, "#85 pulpitis, irreversible -> pulpectomy", {"K04.02"}),
    (TEETH, "乳牙早脫 #75", {"K00.6"}),
    (TEETH, "全口假牙製作", {"Z46.3"}),
    (TEETH, "洗牙", {"Z01.20"}),
    (TEETH, "Chronic periodontitis\nScaling done, SRP next week", {"K05.30"}),
    (TEETH, "左舌緣 SCC", {"C02.1"}),
    (LIMBS, "雙膝退化性關節炎 右側較嚴重", {"M17.0"}),
    (LIMBS, "腳踝扭傷 左", {"S93.402A"}),
    (LIMBS, "clavicle fx, distal third, left, s/p hook plate 6 wks", {"S42.032D"}),
    (LIMBS, "Le Fort II fracture, s/p ORIF", {"S02.412D"}),
    (LIMBS, "eyelid laceration, right upper", {"S01.111A"}),
    (LIMBS, "AVM, right ear", {"Q27.39"}),
    (LIMBS, "loose body, right knee", {"M23.41"}),
    (CHILD, "appendicitis, r/o", set()),
    (CHILD, "clavicle fracture, newborn", {"P13.4"}),
    (CHILD, "meningitis, viral", {"A87.9"}),
    (CHILD, "pulmonary stenosis, valvular", {"Q22.1"}),
    (CHILD, "intellectual disability, mild", {"F70"}),
    (CHILD, "PS, mild", set()),
    (CHILD, "norovirus AGE", {"A08.11"}),
    (CHILD, "HSP nephritis", {"D69.0", "N08"}),
    (CHILD, "JIA, oligoarticular", {"M08.40"}),
    (CHILD, "ALL, on maintenance", {"C91.00"}),
    (CHILD, "2Y well child visit: normal exam", {"Z00.129"}),
    (CHILD, "MMR/varicella 延後 11 個月", set()),
    (CHILD, "TOF with RV volume overload", {"Q21.3"}),
    (CHILD, "iron deficiency anemia, dietary", {"D50.8"}),
])
def test_one_line(reader: Reader, part: str, plan: str, codes: set[str]) -> None:
    assert _read(reader, part, plan)[0] == codes


@pytest.mark.parametrize("part, history, signs, plan, codes", [
    (TEETH, "", "#75 O deep caries with pulp exposure, #85 O caries dentin", "Dental caries, multiple", {"K02.53", "K02.52"}),
    (TEETH, "", "#26 extracted last year due to caries", "missing #26, for implant", {"K08.439"}),
    (LIMBS, "被貓咬", "", "1. Cat bite, left hand\n2. secondary cellulitis", {"S61.452A", "L03.114"}),
    (LIMBS, "", "heel ulcer 2 cm, fat layer", "diabetic foot ulcer, left heel", {"E11.621", "L97.422"}),
    (LIMBS, "", "tibia plate in situ", "BCC nose s/p excision, no recurrence\ndepressed scar, nose -> laser vs revision", {"L90.5"}),
])
def test_the_whole_note(reader: Reader, part: str, history: str, signs: str, plan: str, codes: set[str]) -> None:
    assert _read(reader, part, plan, history, signs)[0] == codes


@pytest.mark.parametrize("history, plan, code", [
    ("車禍後右胸痛 4 天", "肋骨骨折 右側第 6、7 根", "S22.41XA"),
    ("fell, wrist pain for 3 days", "distal radius fracture, right", "S52.501A"),
    ("L1 osteoporotic compression fx s/p vertebroplasty 2026/10", "L1 OP compression fracture, s/p VP 2 months, healing\nProlia #1 today", "M80.08XD"),
    ("fell this morning", "Colles fracture, right", "S52.531A"),
])
def test_first_visit_or_follow_up(reader: Reader, history: str, plan: str, code: str) -> None:
    assert code in _read(reader, LIMBS, plan, history)[0]


def test_two_meanings_are_only_listed(reader: Reader) -> None:
    ticked, listed = _read(reader, CHILD, "PS, mild")
    assert not ticked and {"Q22.1", "Q40.0"} <= listed


def test_plastic_surgery_reads_like_orthopaedics() -> None:
    assert department.follow("整形外科") == department.follow("骨科") != department.follow("皮膚科")


def test_every_code_here_exists() -> None:
    book = Book()
    assert not [code for code in (*teeth.CODES, *stated.CODES, *whole_note.CODES, *fractures.every_code()) if code not in book.row]


@pytest.mark.parametrize("text", ["ECG normal", "SSC of the skin", "crown of the head laceration, 2 cm"])
def test_words_of_the_teeth_stay_with_the_teeth(text: str) -> None:
    if not teeth.DENTAL.search(text):
        assert teeth.tidied(text, True) == text


def test_tartar_and_alveolar_bone_loss_are_not_stones_or_osteoporosis(reader):
    found = reader.sort_out("bleeding on brushing", "PPD 5-6 mm, BOP 60%, generalized horizontal bone loss, calculus (++)", "Chronic periodontitis", today=date(2026, 12, 28), ticked=("通用", TEETH))
    assert not {one.code for one in (*found.found, *found.doubtful)} & {"N20.9", "M81.0"}


def test_the_name_shown_is_the_name_of_the_code(reader: Reader) -> None:
    official = dict(zip(Book().codes, Book().chinese, strict=True))
    for plan in ("bilateral hallux valgus", "Osgood-Schlatter disease, bil", "knee OA, bil", "bilateral CTS"):
        for one in reader.sort_out("", "", plan, today=date(2026, 12, 28), ticked=("通用", LIMBS)).found:
            assert one.name == official[one.code]
