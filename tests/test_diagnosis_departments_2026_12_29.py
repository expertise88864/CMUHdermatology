"""各科診斷欄的整句寫法、開完刀回診、預定手術、同一類的兩個病。例句都是自己編的。"""
from __future__ import annotations

import time
import random
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dxcodes import aftercare, better, injuries, stated, whole_note
from dxcodes.book import Book
from dxcodes.notes import Reader

TODAY = date(2026, 12, 28)
DEPARTMENTS = ("皮膚科", "內分泌與代謝", "骨科與復健", "眼科", "婦產", "急診", "腸胃肝膽", "耳鼻喉")


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(Book())


def _read(reader: Reader, department: str, plan: str, history: str = "", signs: str = ""):
    return reader.sort_out(history, signs, plan, today=TODAY, ticked=("通用", *filter(None, department.split("+"))))


def _ticked(reader: Reader, department: str, plan: str, history: str = "", signs: str = "") -> set[str]:
    return {one.code for one in _read(reader, department, plan, history, signs).found if not one.spare and not one.unsure}


def test_every_code_of_the_new_rules_is_official() -> None:
    book = Book()
    assert not [code for code in (*stated.CODES, *aftercare.CODES, *whole_note.CODES) if code not in book.row]


@pytest.mark.parametrize("department, plan, codes", [
    ("內分泌與代謝", "MNG, bilateral, stable size", {"E04.2"}),
    ("眼科", "Involutional ptosis OD", {"H02.401"}),
    ("眼科", "Old macular scar OD", {"H31.011"}),
    ("兒科與先天", "Bilateral cleft lip and palate", {"Q37.8"}),
    ("家醫與老年", "Viral gastroenteritis", {"A08.4"}),
    ("家醫與老年", "Influenza B", {"J10.1"}),
    ("家醫與老年", "Vaccination: influenza, pneumococcal", {"Z23"}),
    ("精神", "Panic disorder, no agoraphobia", {"F41.0"}),
    ("耳鼻喉", "Medication-related osteonecrosis of the jaw", {"M87.180"}),
    ("耳鼻喉", "36 caries, occlusal, into dentin", {"K02.52"}),
    ("耳鼻喉", "Gingivitis, calculus (+)", {"K05.10", "K03.6"}),
    ("婦產", "Postpartum visit, 6 weeks", {"Z39.2"}),
    ("婦產", "IUD replacement", {"Z30.433"}),
    ("骨科與復健", "Trigger finger, Lt 3rd", {"M65.332"}),
    ("骨科與復健", "s/p Rt ACL reconstruction 3 months", {"S83.511D"}),
    ("耳鼻喉", "AOM, right, purulent", {"H66.001"}),
    ("皮膚科", "tinea (pityriasis) versicolor", {"B36.0"}),
])
def test_what_other_departments_write(reader: Reader, department: str, plan: str, codes: set[str]) -> None:
    assert _ticked(reader, department, plan) == codes


@pytest.mark.parametrize("department, plan, wrong", [
    ("骨科與復健", "Heel spur, right\nheel cup, stretching", "C80.1"),
    ("腎臟泌尿", "BPH\ncheck PSA next visit", "L40.50"),
    ("腎臟泌尿", "Elevated PSA", "L40.50"),
    ("眼科", "Glaucoma suspect, VF full", "I49.01"),
    ("神經", "Pituitary adenoma s/p TSA", "Z96.619"),
    ("神經", "MCI\namyloid PET pending", "E85.9"),
    ("眼科", "PVD OD\nretinal detachment warning signs explained", "H33.20"),
    ("骨科與復健", "CTS, left\nLt cubital tunnel: NCV normal", "G56.22"),
    ("血液與腫瘤", "Neutropenia after chemotherapy, afebrile", "R50.81"),
])
def test_the_same_letters_mean_something_else(reader: Reader, department: str, plan: str, wrong: str) -> None:
    assert wrong not in _ticked(reader, department, plan)


def test_words_of_skin_keep_their_meaning(reader: Reader) -> None:
    assert "L40.50" in _ticked(reader, "皮膚科", "PsA")
    assert "L20.9" in _ticked(reader, "皮膚科", "AD")
    assert _ticked(reader, "精神", "AD, stable", "on donepezil") == {"G30.9", "F02.80"}            # G30：要另外寫失智 F02


@pytest.mark.parametrize("department, plan, gone, instead", [
    ("腸胃肝膽", "s/p lap cholecystectomy 12/15 for GB stone\nstitch off", "K80.20", "Z48.02"),
    ("骨科與復健", "s/p Lt TKA 5 weeks for OA knee, ROM good", "M17.12", "Z96.652"),
    ("神經", "HIVD L5/S1 s/p discectomy 2026/10, no residual pain", "M51.27", ""),
])
def test_a_disease_that_was_operated_away_is_only_listed(reader: Reader, department: str, plan: str, gone: str, instead: str) -> None:
    ticked = _ticked(reader, department, plan)
    assert gone not in ticked and (not instead or instead in ticked)


@pytest.mark.parametrize("plan", ["GB stone\narrange lap cholecystectomy", "GB stone, recurrent pain, suggest LC"])
def test_a_planned_operation_leaves_the_disease(reader: Reader, plan: str) -> None:
    assert "K80.20" in _ticked(reader, "腸胃肝膽", plan)


def test_an_operation_that_is_still_ahead_is_active_treatment(reader: Reader) -> None:
    assert _ticked(reader, "骨科與復健", "Lt clavicle shaft fracture, closed\nORIF on 12/31") == {"S42.022A"}
    assert _ticked(reader, "骨科與復健", "Lt clavicle shaft fracture, closed, s/p ORIF 11/20") == {"S42.022D"}
    assert _ticked(reader, "骨科與復健", "Laceration of right ring finger, s/p suture\nR/S today") == {"S61.214D"}


def test_dialysis_and_a_crisis_say_more(reader: Reader) -> None:
    assert _ticked(reader, "腎臟泌尿", "ESRD on HD QW135") == {"N18.6", "Z99.2"}
    assert "Z99.2" not in _ticked(reader, "腎臟泌尿", "ESRD, prepare for HD")
    assert "I10" in _ticked(reader, "心臟血管", "Hypertensive urgency")


def test_two_problems_of_one_family_are_both_ticked(reader: Reader) -> None:
    assert _ticked(reader, "婦產", "1. Menopausal syndrome\n2. Atrophic vaginitis") == {"N95.1", "N95.2"}
    assert _ticked(reader, "腸胃肝膽", "1. Chronic pancreatitis, alcoholic\n2. Exocrine pancreatic insufficiency") == {"K86.0", "K86.81"}
    assert _ticked(reader, "眼科", "OD: PDR with vitreous hemorrhage\nOS: stable PDR") >= {"E11.3591", "E11.3552"}


def test_a_symptom_with_its_own_number_is_a_problem(reader: Reader) -> None:
    assert _ticked(reader, "胸腔", "1. Chronic cough\n2. Allergic rhinitis") == {"R05.3", "J30.9"}
    assert _ticked(reader, "胸腔", "1. Dyspnea due to COPD\n2. COPD") == {"J44.9"}


def test_a_clearer_word_in_another_field_is_used(reader: Reader) -> None:
    assert _ticked(reader, "胸腔", "Pulmonary emphysema", signs="CT: centrilobular emphysema") == {"J43.2"}


@pytest.mark.parametrize("plan, history, codes", [
    ("Pregnancy 30 wks, normal", "G1P0", {"Z34.03", "Z3A.30"}),
    ("AMA, multipara, GA 18 wks", "", {"O09.522", "Z3A.18"}),
])
def test_prenatal_visits(reader: Reader, plan: str, history: str, codes: set[str]) -> None:
    assert _ticked(reader, "婦產", plan, history) == codes


def test_a_suspected_cancer_is_listed_only(reader: Reader) -> None:
    for plan in ("Liver tumor, suspected HCC", "Left renal tumor, highly suspicious of RCC"):
        reading = _read(reader, "腸胃肝膽+腎臟泌尿+血液與腫瘤", plan)
        assert not [one for one in reading.found if one.code[0] == "C" and not one.unsure]
        assert [one for one in (*reading.found, *reading.doubtful) if one.code[0] == "C"]


def test_a_finished_cancer_treatment_is_asked(reader: Reader) -> None:
    reading = _read(reader, "腸胃肝膽+血液與腫瘤", "Sigmoid colon cancer s/p op 2024, s/p adjuvant FOLFOX completed 2025/3, NED", "colon ca post op")
    assert not [one for one in reading.found if one.code[:3] == "C18" and not one.spare]
    assert {one.code for one in reading.doubtful} >= {"C18.7", "Z85.038"}


@pytest.mark.parametrize("plan, denied", [("tinea pedis and scabies excluded", {"B35.3", "B86"}), ("HTN: no history", {"I10"})])
def test_what_is_ruled_out_is_ruled_out(reader: Reader, plan: str, denied: set[str]) -> None:
    reading = _read(reader, "皮膚科", plan)
    assert not reading.found and {one.code for one in reading.denied} == denied
    assert _ticked(reader, "內分泌與代謝", "T1DM: no DKA today") == {"E10.9"}


def test_a_stasis_ulcer_without_varicose_veins(reader: Reader) -> None:
    plan = "Venous stasis ulcer, right ankle, due to chronic venous insufficiency"
    assert _ticked(reader, "皮膚科", plan, signs="limited to breakdown of skin; no varicose veins") == {"I87.2", "L97.311"}
    assert "I83.013" in _ticked(reader, "皮膚科", plan, signs="varicose veins (+)")


def test_the_letter_of_follow_up_is_not_a_woman(reader: Reader) -> None:
    assert "C61" in _ticked(reader, "腎臟泌尿", "Prostate adenocarcinoma, on ADT", "prostate cancer f/u")


@pytest.mark.parametrize("department, history, signs, plan, codes", [
    ("心臟血管", "", "", "Severe calcific AS, consider TAVI", {"I35.0"}),
    ("心臟血管", "", "", "White coat hypertension", {"R03.0"}),
    ("心臟血管", "", "", "uncontrolled HTN -> add amlodipine", {"I10"}),
    ("心臟血管", "", "", "HTN\nBilateral leg edema, drug related", {"I10", "R60.0"}),
    ("胸腔", "", "", "COPD, stable\nflu vaccine done", {"J44.9"}),
    ("胸腔", "流鼻水, 鼻水倒流感", "", "Chronic cough / UACS", {"R05.3", "R09.82"}),
    ("胸腔", "asthma attack last night", "", "Asthma, moderate persistent, with acute exacerbation", {"J45.41"}),
    ("胸腔", "COVID 12/10 確診", "", "post COVID cough, Ag negative", {"R05.9", "U09.9"}),
    ("腎臟泌尿", "", "", "Acute pyelonephritis, left\n有高燒或低血壓請立即回急診", {"N10"}),
    ("腎臟泌尿", "", "", "Gout, hyperuricemia", {"M10.9"}),
    ("腎臟泌尿", "", "", "T1DM with microalbuminuria (early diabetic nephropathy)", {"E10.21"}),
    ("內分泌與代謝", "DM foot numbness", "", "T2DM with polyneuropathy\nfoot care education", {"E11.42"}),
    ("內分泌與代謝", "", "", "T1DM with nocturnal hypoglycemia, no coma", {"E10.649"}),
    ("內分泌與代謝", "", "", "Hypoglycemia with coma\nT2DM", {"E11.641"}),
    ("內分泌與代謝", "", "", "vit D deficiency", {"E55.9"}),
    ("腸胃肝膽", "", "", "HCV related liver cirrhosis, Child A5 (SVR)", {"K74.60"}),
    ("腸胃肝膽", "", "", "Alcoholic chronic pancreatitis with exocrine insufficiency", {"K86.0", "K86.81"}),
    ("腸胃肝膽", "", "Patho: acute appendicitis", "s/p laparoscopic appendectomy 12/18 for acute appendicitis\nstitches off", {"Z48.02"}),
    ("感染", "", "", "HIV PrEP initiation", {"Z29.8"}),
    ("感染", "", "", "strep tonsillitis", {"J03.00"}),
    ("感染+骨科與復健", "", "", "Chronic osteomyelitis, left foot, MRSA", {"M86.672", "B95.62"}),
    ("風濕免疫", "", "", "primary Sjogren's syndrome\ndry eye", {"M35.00"}),
    ("風濕免疫", "", "", "Hand OA with Heberden's nodes", {"M15.1"}),
    ("風濕免疫", "", "", "New onset headache, suspected giant cell arteritis", {"R51.9"}),
    ("血液與腫瘤", "", "", "MDS with multilineage dysplasia", {"D46.A"}),
    ("血液與腫瘤", "", "", "DLBCL, multiple LNs", {"C83.38"}),
    ("血液與腫瘤", "CKD 4", "", "Anemia of CKD", {"D63.1", "N18.4"}),
    ("神經", "Af, DM", "", "Acute ischemic stroke, suspect L MCA\nAf\nDM2", {"I63.9", "I48.91", "E11.9"}),
    ("神經", "", "", "s/p V-P shunt for iNPH", {"Z98.2", "G91.2"}),
    ("家醫與老年", "", "", "1. bronchitis, acute", {"J20.9"}),
    ("", "", "R breast 10 o'clock 1 cm mass", "Right breast lump, r/o fibroadenoma", {"N63.11"}),
    ("眼科", "", "", "After-cataract, OD", {"H26.491"}),
    ("眼科", "", "", "blepharitis, upper and lower lids, ou", {"H01.00A", "H01.00B"}),
    ("眼科", "", "", "Horseshoe retinal tear, right eye; OS old RD, repaired", {"H33.311"}),
    ("耳鼻喉", "", "", "CSOM, left, tubotympanic, with central perforation", {"H66.12", "H72.02"}),
    ("耳鼻喉", "", "", "MRONJ 風險已告知", set()),
    ("骨科與復健", "", "", "1. Right hemiplegia s/p left ICH\n2. dysphagia, oropharyngeal, post stroke", {"I69.151", "I69.191", "R13.12"}),
    ("骨科與復健", "", "", "Incomplete tetraplegia, C6 level", {"G82.54"}),
    ("骨科與復健", "", "", "Pathological fracture, right femoral shaft, due to bone metastasis from lung cancer", {"M84.551A", "C79.51", "C34.90"}),
    ("兒科與先天", "", "", "Well-child care\nMMR + varicella given", {"Z00.129", "Z23"}),
    ("兒科與先天", "", "", "Gross motor delay", {"F82"}),
    ("皮膚科", "ER 說蜂窩性組織炎 given Augmentin", "", "Venous stasis dermatitis; not cellulitis", {"I87.2"}),
    ("皮膚科", "", "", "1) Ingrown toenail, right great toe\n2) paronychia", {"L60.0", "L03.031"}),
    ("皮膚科", "", "ulcer 3 cm, fat layer exposed", "Venous ulcer with varicose veins, left calf", {"I83.022", "L97.222"}),
    ("急診", "昨天跌倒", "", "Anterior shoulder dislocation, right, s/p closed reduction", {"S43.014A"}),
    ("皮膚科", "", "", "Nasal bone fracture, s/p closed reduction, healing well", {"S02.2XXD"}),
])
def test_whole_notes(reader: Reader, department: str, history: str, signs: str, plan: str, codes: set[str]) -> None:
    assert _ticked(reader, department, plan, history, signs) == codes


@pytest.mark.parametrize("department, history, signs, plan, codes", [
    ("血液與腫瘤", "FOLFOX C3 today", "", "Sigmoid colon cancer, stage III", {"C18.7", "Z51.11"}),
    ("血液與腫瘤", "nivolumab C5 today", "", "RUL lung adenocarcinoma", {"C34.11", "Z51.12"}),
    ("血液與腫瘤", "", "", "Sigmoid colon cancer, stage III\nplan FOLFOX next week", {"C18.7"}),
    ("眼科", "昨天早上發現眼睛紅", "OS temporal subconjunctival hemorrhage", "結膜下出血", {"H11.32"}),
    ("眼科", "", "OD clear, OS temporal subconjunctival hemorrhage", "結膜下出血", {"H11.30"}),
    ("骨科與復健", "右手無名指早上卡住一個月", "", "板機指", {"M65.341"}),
    ("腸胃肝膽", "", "", "Sigmoid colon polyp s/p polypectomy, pending path", {"K63.5"}),
    ("神經", "", "", "vascular dementia with agitation", {"F01.511"}),
    ("神經", "", "", "PD dementia", {"G20", "F02.80"}),
    ("精神", "low mood, first depressive episode", "", "MDD, single episode, moderate", {"F32.1"}),
    ("腎臟泌尿", "", "", "Phimosis with balanoposthitis", {"N47.1", "N47.6"}),
    ("精神", "", "", "MDD, recurrent, severe\nsuicidal ideation -> 請家屬陪伴", {"F33.2", "R45.851"}),
    ("精神", "", "", "Hypnotic dependence (zolpidem)", {"F13.20"}),
    ("急診", "", "", "Acute cystitis\n多喝水, 發燒腰痛要回診", {"N30.00"}),
    ("骨科與復健", "", "", "Left TKA post-op 5 weeks, f/u", {"Z47.1", "Z96.652"}),
    ("骨科與復健", "", "", "right medial meniscus posterior horn tear, degenerative", {"M23.221"}),
    ("皮膚科", "左手熱油燙傷 12/14", "", "2nd degree burn of left hand, healing well", {"T23.202D"}),
    ("皮膚科", "右頸部燒燙傷疤痕", "", "Hypertrophic scar, right neck", {"L91.0"}),
    ("皮膚科", "右耳前 SCC in situ s/p excision 2025/9 margin free", "", "1. skin tag, neck\n2. SCC in situ, right cheek, s/p excision, no recurrence", {"L91.8"}),
    ("內分泌與代謝", "", "", "Prolactinoma", {"D35.2", "E22.1"}),
    ("內分泌與代謝", "", "", "Primary aldosteronism, right aldosterone-producing adenoma", {"E26.01", "D35.01"}),
    ("心臟血管", "", "", "CAD with exertional angina", {"I25.118"}),
    ("心臟血管", "", "", "ASO, left leg with intermittent claudication", {"I70.212"}),
    ("心臟血管", "", "", "Ascending aortic aneurysm, 4.4 cm", {"I71.21"}),
    ("血液與腫瘤", "", "", "Follicular lymphoma, Gr 1, stage III", {"C82.08"}),
    ("血液與腫瘤", "", "", "Colon cancer, stage III, adjuvant FOLFOX\n1/3 住院 chemo", {"C18.9"}),
    ("眼科", "", "", "Cataract (NS) od", {"H25.11"}),
    ("眼科", "", "", "PDR ou, DME od", {"E11.3511", "E11.3592"}),
    ("腸胃肝膽", "", "", "Alcoholic cirrhosis\nEV, no bleeding", {"K70.30", "I85.10"}),
    ("腸胃肝膽", "", "", "stool occult blood positive\ncolonoscopy, bowel prep instruction", {"R19.5"}),
    ("感染", "", "", "CDI, second recurrence", {"A04.71"}),
    ("感染", "", "", "Dog bite, open wound L hand", {"S61.452A"}),
    ("耳鼻喉", "", "#36 O caries into dentin", "#36 caries", {"K02.52"}),
    ("耳鼻喉", "", "Biopsy: squamous cell carcinoma", "SCC of right tongue border", {"C02.1"}),
    ("兒科與先天", "保母家有人腸病毒", "", "腸病毒 手足口病", {"B08.4"}),
    ("兒科與先天", "健檢體重過重", "", "Childhood obesity", {"E66.9"}),
    ("腎臟泌尿", "", "", "Erectile dysfunction, related to DM", {"E11.69", "N52.1"}),
    ("急診", "slipped 2 hr ago", "", "Forehead laceration 4 cm, s/p suture (nylon 6-0)", {"S01.81XA"}),
    ("骨科與復健", "3週前跌倒，右鎖骨骨折，八字帶固定，疼痛改善", "", "Right clavicle midshaft fracture, displaced\n繼續 figure-of-8 brace", {"S42.021D"}),
    ("神經", "scooter accident 12/15", "", "Concussion without LOC, follow-up", {"S06.0X0D"}),
    ("骨科與復健", "LBP for 2 weeks", "", "Low back pain with right sciatica", {"M54.41"}),
    ("骨科與復健", "R hemiplegia 9 mo after L MCA infarct", "", "Post-stroke spasticity, right upper limb", {"I69.351"}),
    ("血液與腫瘤", "L breast ca, IDC, UIQ, s/p BCS", "", "Left breast cancer, on adjuvant letrozole", {"C50.212"}),
    ("婦產", "", "", "G1P0, 18+3 wk, AMA", {"O09.512", "Z3A.18"}),
    ("婦產", "", "", "Mirena insertion for contraception", {"Z30.430"}),
    ("精神", "", "", "anxiety with depression", {"F41.8"}),
    ("耳鼻喉", "smoking 1 PPD for 20 years", "", "Leukoplakia, left buccal mucosa\n轉介戒菸門診", {"K13.21", "F17.210"}),
    ("耳鼻喉", "smoked 1 PPD, quit 5 years ago", "", "Leukoplakia, left buccal mucosa\n持續戒菸", {"K13.21"}),
    ("腸胃肝膽", "", "", "Duodenal ulcer, healing\nCAD f/u at CV", {"K26.9"}),
    ("兒科與先天", "", "", "HFMD\nobserve for lethargy / myoclonus / vomiting", {"B08.4"}),
    ("心臟血管", "", "", "Sick sinus syndrome s/p PPM", {"I49.5", "Z95.0"}),
    ("腎臟泌尿", "", "", "PD exit site infection\nESRD on PD", {"T85.71XA", "N18.6", "Z99.2"}),
])
def test_what_the_other_fields_add(reader: Reader, department: str, history: str, signs: str, plan: str, codes: set[str]) -> None:
    assert _ticked(reader, department, plan, history, signs) == codes


def test_an_old_stroke_in_rehabilitation(reader: Reader) -> None:
    """滿四週、寫的是後遺症：I69；剛發生的仍然是 I63。"""
    plan = "L MCA infarction with R hemiplegia, dysphagia"
    assert _ticked(reader, "骨科與復健", plan, "stroke 2026/8/3, rehab since Sep") == {"I69.351", "I69.391"}
    assert "I63.512" in _ticked(reader, "骨科與復健", plan, "stroke 2026/12/20")


def test_what_is_written_out_can_be_used_directly(reader: Reader, monkeypatch: pytest.MonkeyPatch) -> None:
    """開關關著：只建議；打開：同一句寫明的型別直接用。皮膚科都不變。"""
    said = {"精神": ("MDD, single episode, moderate", {"F32.9"}, {"F32.1"}), "神經": ("vascular dementia, moderate, with agitation", {"F01.B0"}, {"F01.B11"})}
    for department, (plan, plain, exact) in said.items():
        monkeypatch.setattr(better, "DIRECT", False)
        assert _ticked(reader, department, plan) == plain
        monkeypatch.setattr(better, "DIRECT", True)
        assert _ticked(reader, department, plan) == exact
    assert _ticked(reader, "內分泌與代謝", "T2DM, uncontrolled") == {"E11.9"}


def test_no_note_stops_the_reader(reader: Reader) -> None:
    """亂數拼起來的病歷：每一份都要讀得完，代碼都是真的。"""
    pieces = ("1.", "2. ", "#", "old SCI", "C6", "T12", "L1", "fracture of", "right", "left 5-7th ribs", "s/p ORIF", "on CIC", "neurogenic bladder", "due to", "DM", "T1DM", "hypoglycemia", "stage 3", "ulcer", "12/20", "2024", "r/o",
              "no", "HTN", "with", "(", ")", ",", ";", "10 o'clock", "breast lump", "OD", "ou", "NPDR", "tubotympanic CSOM", "vaccine given", "GA 36+1", "HBV carrier", "Child A5", "壓瘡", "骨折", "術後", "第", "度", "週前", "post COVID cough")
    dice = random.Random(20261229)
    book = Book()
    for n in range(260):
        fields = ["".join(dice.choice(pieces) + dice.choice((" ", " ", ", ", "\n", "")) for _ in range(dice.randint(1, 9))) for _field in range(3)]
        found = reader.sort_out(*fields, today=TODAY, ticked=("通用", dice.choice(DEPARTMENTS)))
        assert not [one.code for one in found.found if one.code not in book.row], (n, fields)


def test_tidying_keeps_every_line(reader: Reader) -> None:
    """改寫說法時不能把下一行黏上來。"""
    for plan in ("Acute ischemic stroke, suspect L MCA", "AOM, right, suppurative", "HCV related liver cirrhosis (SVR)", "Venous ulcer with varicose veins, left calf", "Bronchitis, acute", "CSOM, left, tubotympanic"):
        assert stated.tidied(f"{plan}\nHTN\nDM", ("神經",)).split("\n")[1:] == ["HTN", "DM"], plan


def test_a_bone_density_report_is_read_to_the_end(reader: Reader) -> None:
    """骨密度報告同一句有腰椎、髖部、「no compression fx」：不能讀到一半出錯，也不是骨折。"""
    assert not _ticked(reader, "骨科與復健", "", "", "DXA L-spine T -2.8, hip -2.4. no compression fx on X-ray")


def test_every_injury_code_of_a_later_visit_has_a_name(reader: Reader) -> None:
    """來追蹤的燙傷、傷口換成第七碼 D：每一個都查得到名稱，不會讀到一半出錯。"""
    codes = injuries.every_code()
    assert {turn(code) for code in codes for turn in (injuries.again, injuries._healing)} <= set(reader._names)


@pytest.mark.parametrize("department, plan, codes", [
    ("精神", "opioid use disorder, moderate", {"F11.20"}), ("精神", "cocaine use disorder, severe", {"F14.20"}), ("精神", "cannabis use disorder, mild", {"F12.10"}),
    ("精神", "opioid use disorder", set()), ("精神", "cocaine use disorder", set()),
    ("耳鼻喉", "malignant neoplasm of nasal septum", {"C30.0"}), ("耳鼻喉", "feeling of foreign body in throat", set()), ("急診", "foreign body in throat", {"T17.208A"}),
])
def test_a_code_never_says_more_than_the_note(reader: Reader, department: str, plan: str, codes: set[str]) -> None:
    """沒寫中毒、戒斷就不能勾那一種；沒寫嚴重度只列出來。"""
    assert _ticked(reader, department, plan) == codes


@pytest.mark.parametrize("department, plan, codes", [
    ("胸腔", "1. CAP, RLL\n2. s/p pacemaker implant", {"J18.9", "Z95.0"}), ("腎臟泌尿", "Left RAS", {"I70.1"}), ("血液與腫瘤", "Colon cancer, RAS wild-type", {"C18.9"}),
    ("骨科與復健", "Hip implant failure", set()), ("骨科與復健", "s/p ORIF with implant, ortho f/u", set()), ("急診", "dental caries, #36", {"K02.9"}),
])
def test_dental_shorthand_is_only_dental_in_the_dental_clinic(reader: Reader, department: str, plan: str, codes: set[str]) -> None:
    assert _ticked(reader, department, plan) == codes


@pytest.mark.parametrize("department", ["皮膚科", "家醫與老年", "腸胃肝膽"])
@pytest.mark.parametrize("plan", ["Viral gastroenteritis, resolved", "Influenza B in 2023", "sigmoid colon adenoma s/p polypectomy 2022", "irritant contact dermatitis due to detergent, already cleared"])
def test_what_is_over_is_not_ticked(reader: Reader, department: str, plan: str) -> None:
    assert _ticked(reader, department, plan) == set()


@pytest.mark.parametrize("department, history, plan, have", [
    ("急診", "", "1. Chest pain", "R07.9"), ("神經", "", "Alzheimer's disease", "F02.80"), ("骨科與復健", "stroke 2026/8/30, rehab since Sep", "L MCA infarction with R hemiplegia", "I69.351"),
])
def test_a_code_that_is_already_there_is_not_offered_again(reader: Reader, department: str, history: str, plan: str, have: str) -> None:
    def codes(*there: str) -> set[str]:
        return {one.code for one in reader.sort_out(history, "", plan, have=there, today=TODAY, ticked=("通用", department)).found}

    assert have in codes() and have not in codes(have)


@pytest.mark.parametrize("line", ["1. Syncope?", "1. Syncope, suspected", "1. 昏厥?", "1. Chest pain?"])
def test_a_questioned_symptom_is_listed_only(reader: Reader, line: str) -> None:
    said = reader.sort_out("", "", line, today=TODAY, ticked=("通用", "急診"))
    assert not said.found and [one.code for one in said.doubtful] in (["R55"], ["R07.9"])


@pytest.mark.parametrize("department, plan, codes", [
    ("急診", "1. Chest pain, r/o ACS", {"R07.9"}), ("急診", "1. 胸痛，疑似心肌梗塞", {"R07.9"}), ("胸腔", "1. Pneumonia\n2. Watch fever, dyspnea", {"J18.9"}), ("急診", "Return if chest pain, syncope", set()),
    ("急診", "A: Suicidal OD of zolpidem", {"T42.6X2A"}), ("急診", "A: Accidental OD of acetaminophen", {"T39.1X1A"}), ("急診", "A: Alkali burn of eye, OD", {"T26.61XA"}), ("眼科", "A: Chemical burn of eye, OU", {"T26.61XA", "T26.62XA"}),
    ("神經", "A: Parkinson's disease\nDementia with agitation", {"G20", "F02.811"}), ("神經", "A: Alzheimer's disease\nDementia with psychotic disturbance", {"G30.9", "F02.82"}), ("感染", "A: HIV disease, AIDS\nDementia", {"B20", "F02.80"}),
    ("骨科與復健", "A: osteochondroma of scapula", {"D16.00"}), ("骨科與復健", "A: cervical spondylosis, Schmorl's nodes", {"M47.812", "M51.46"}), ("皮膚科", "A: diffuse follicle center lymphoma, neck", {"C82.51"}), ("皮膚科", "A: 創傷性關節退化", set()),
])
def test_what_the_line_really_says(reader: Reader, department: str, plan: str, codes: set[str]) -> None:
    assert _ticked(reader, department, plan) == codes


@pytest.mark.parametrize("line", ["Breast implant rupture (-)", "Breast implant rupture ruled out", "Beware of breast implant rupture", "Mammography: breast microcalcifications (-)", "Rectal hyperplastic polyp?", "Watch for capsular contracture of breast"])
def test_a_finding_that_is_not_there_is_not_ticked(reader: Reader, line: str) -> None:
    assert _ticked(reader, "皮膚科", f"A: {line}") == _ticked(reader, "腸胃肝膽", f"A: {line}") == set()
    assert _ticked(reader, "皮膚科", "A: Breast implant rupture") == {"T85.43XA"}


def test_every_name_can_be_read_with_details_behind_it(reader: Reader) -> None:
    """拼出來的代碼一定有正式名稱：任何病名後面接部位、左右、輕重都不會當掉。"""
    names = sorted({entry.code: name for name, entry in reader._words.items() if 3 < len(name) < 60}.values())
    more = ("neck", "cervical", "post-traumatic, right hand", "bilateral", "incomplete tear, right", "humerus", "in remission", "due to chemotherapy", "OD")
    for n, name in enumerate(names[::23]):
        line = f"A: {name}, {more[n % len(more)]}"
        reader._settle(line, reader._clause(line, ("通用", "骨科與復健"), True, 2026, True))


@pytest.mark.parametrize("department, line, codes", [
    ("骨科與復健", "胸椎脊椎疲勞性骨折", {"M48.44XA"}), ("骨科與復健", "脊椎疲勞性骨折", {"M48.40XA"}), ("骨科與復健", "壓力性骨折", {"M84.30XA"}), ("皮膚科", "血管神經水腫", {"T78.3XXA"}),
    ("腸胃肝膽", "chronic hepatitis b", {"B18.1"}), ("腸胃肝膽", "chronic hbv infection", {"B18.1"}), ("腸胃肝膽", "chronic hepatitis c", {"B18.2"}),
])
def test_a_plain_name_is_the_first_visit_and_the_right_virus(reader: Reader, department: str, line: str, codes: set[str]) -> None:
    assert _ticked(reader, department, f"A: {line}") == codes


@pytest.mark.parametrize("department, history, plan, codes", [
    ("骨科與復健", "", "A: Admitted for RT hip ORIF", set()), ("骨科與復健", "", "A: 1. Right knee OA, for RT TKA", {"M17.11"}), ("皮膚科", "", "A: Today RT cheek BCC excision", {"C44.319"}),
    ("骨科與復健", "", "A: 今日電療", set()), ("血液與腫瘤", "", "A: Mother admitted for chemotherapy", set()), ("血液與腫瘤", "", "A: NPC\n2. today RT #12", {"C11.9", "Z51.0"}),
    ("血液與腫瘤", "Breast cancer s/p BCS", "1. Here for RT", {"Z51.0"}), ("皮膚科", "Breast cancer s/p BCS", "1. Here for RT", set()),
])
def test_rt_is_radiotherapy_only_with_a_cancer(reader: Reader, department: str, history: str, plan: str, codes: set[str]) -> None:
    """「RT」多半是右邊、「電療」是復健；皮膚科不出放化療的代碼。"""
    assert _ticked(reader, department, plan, history) == codes


@pytest.mark.parametrize("line", ["1. Syncope, ruled out", "1. Seizure, ruled out by EEG", "1. Fever, excluded", "1. Syncope, unlikely", "1. Seizure, to be ruled out", "1. Chest pain, rule out", "A: Syncope, r/o", "A: appendicitis, r/o"])
def test_a_symptom_ruled_out_behind_the_name_is_not_ticked(reader: Reader, line: str) -> None:
    assert _ticked(reader, "急診", line) == set()


def test_a_symptom_stays_when_something_else_was_ruled_out(reader: Reader) -> None:
    for line in ("1. Chest pain, ACS ruled out", "1. Chest pain, rule out ACS", "1. Chest pain (r/o ACS)", "1. Chest pain, to be evaluated"):
        assert _ticked(reader, "急診", line) == {"R07.9"}, line


@pytest.mark.parametrize("history, plan, codes", [
    ("PMH: DLBCL", "A: 1. CKD stage 3\n2. Hypertension", {"I12.9", "N18.30"}), ("", "A: 1. DLBCL, stage I\n2. CKD stage 3", {"C83.30", "N18.30"}), ("", "A: DLBCL, stage III", {"C83.38"}),
])
def test_the_stage_belongs_to_the_lymphoma(reader: Reader, history: str, plan: str, codes: set[str]) -> None:
    assert _ticked(reader, "血液與腫瘤", plan, history) == codes


@pytest.mark.parametrize("history, plan", [
    ("PMH: old CVA 2020", "A: 1. Dysphagia (-)"), ("PMH: old CVA 2020", "A: 1. Facial palsy, ruled out"), ("FH: father old CVA 2020", "A: 1. GERD with dysphagia"),
    ("PMH: old CVA 2020", "A: 1. Hemiparesis (-)"), ("PMH: old CVA 2020", "A: 1. Right hemiparesis, resolved"), ("PMH: old CVA 2020", "A: 1. Hemiplegia, ruled out"), ("", "A: Old CVA, hemiparesis (-)"), ("PMH: old CVA 2020", "A: 1. Hemiparesis, left, resolved"),
    ("PMH: old CVA 2020", "A: 1. Bell's palsy with facial palsy"), ("PMH: old CVA 2020", "A: 1. Alzheimer's disease, cognitive impairment"),
])
def test_what_a_stroke_did_not_leave_behind(reader: Reader, history: str, plan: str) -> None:
    for department in ("神經", "皮膚科"):
        assert not [code for code in _ticked(reader, department, plan, history) if code[:3] == "I69"]
    assert _ticked(reader, "神經", "A: 1. Old CVA with aphasia", "PMH: old CVA 2020") == {"I69.320"}


def test_a_long_row_of_days_after_a_symptom_is_read_at_once() -> None:
    from dxcodes import emergency
    began = time.perf_counter()
    for tail in (",3天" * 40, ", 2 days" * 40, " cause unknown cause" * 40, " 疑" + "似a疑" * 40):
        emergency.among("咳嗽" + tail + "!\n!")
    assert time.perf_counter() - began < 2           # 以前每多兩項就慢四倍，20 項要好幾秒
    assert emergency.among("咳嗽, 3天, 原因待查") == [("R05.9", "咳嗽, 3天, 原因待查")]
    assert emergency.among("chest pain (cause unknown), 2 days, r/o AMI")[0][0] == "R07.9"


def test_a_row_of_values_beside_a_disease_does_not_hold_the_program_up(reader: Reader) -> None:
    from dxcodes import inner, teeth
    ticked = ("通用", "皮膚科", "心臟血管", "內分泌與代謝")
    began = time.perf_counter()
    for text in ("DM" + " A1c 7.2" * 30, "CHF" + " EF 55" * 30, "COPD" + "造成的" * 30, "CKD" + " CD4 200" * 30):
        assert not list(inner.find(text + " zzz", ticked))              # 要取出來才會真的去找
    teeth.tidied("impacted (" + "11  " * 30 + "x", True)
    _ticked(reader, "皮膚科", "A: DM type 2 " + "med" * 40 + "!")
    _ticked(reader, "婦產", "A: 1. " + "GA 38周  " * 20 + "x prenatal care\n2. " + "Flu vaccine" + " 1 dose" * 30 + " x\n3. No fever" + "病史" * 40 + "q, HTN")
    assert time.perf_counter() - began < 3


def test_copd_with_pneumonia_is_offered_beside_the_flare_not_instead(reader: Reader) -> None:
    found = reader.sort_out("", "", "A: 1. HTN\n2. AECOPD\n3. pneumonia", today=date(2026, 12, 28), ticked=("通用", "皮膚科")).found
    offered = {one.code: one.better for one in found if one.better}
    assert set(offered) == {"J44.1"} and offered["J44.1"].code == "J44.1" and offered["J44.1"].also[0][0] == "J44.0"


@pytest.mark.parametrize("department, line, code", [
    ("耳鼻喉", "#36 deep occlusal caries", "K02.52"), ("耳鼻喉", "#16 deep proximal caries", "K02.62"), ("急診", "Fever of unknown origin", "R50.9"), ("急診", "Chest pain of unknown cause", "R07.9"),
])
def test_words_before_the_name_are_kept(reader: Reader, department: str, line: str, code: str) -> None:
    assert _ticked(reader, department, "A: 1. " + line) == {code}
