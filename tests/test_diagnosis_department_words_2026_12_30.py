"""各科寫法（2026-12-30）：新收的病名、讀成別的病的字、年齡性別、官方不並列、「全名（縮寫）」。例句都是編的。"""
from __future__ import annotations

from datetime import date

import pytest

from dxcodes import by_book, defined, emergency, fronts
from dxcodes.book import Book
from dxcodes.notes import Reader

TODAY = date(2026, 12, 28)
SKIN = ("通用", "皮膚科")
EVERY = ("通用", "皮膚科", "內分泌與代謝", "心臟血管", "胸腔", "腸胃肝膽", "腎臟泌尿", "神經", "精神", "骨科與復健", "風濕免疫", "眼科", "耳鼻喉", "婦產", "血液與腫瘤", "感染", "家醫與老年", "兒科與先天", "急診")


@pytest.fixture(scope="module")
def reader():
    return Reader(Book())


def _read(reader, plan, history="", signs="", ticked=SKIN, have=()):
    seen = reader.sort_out(history, signs, plan, have=have, today=TODAY, ticked=ticked)
    assert all(one.spare for one in seen.found if one.unsure)                       # 視窗只看 spare 決定先不先勾
    sure = [one.code for one in seen.found if not one.unsure and not one.spare]
    return sure, [one.code for one in (*seen.found, *seen.doubtful) if one.code not in sure], [one.code for one in seen.denied]


# ── 前面有看不懂的字：只列出來 ──
@pytest.mark.parametrize("plan", ["清潔劑皮膚炎", "染劑皮膚炎"])
def test_an_unread_word_before_a_general_disease_is_only_listed(reader, plan):
    sure, listed, _no = _read(reader, plan)
    assert not sure and listed


@pytest.mark.parametrize(("plan", "code"), [("左手濕疹", "L30.9"), ("脖子濕疹", "L30.9"), ("昨晚蕁麻疹", "L50.9"), ("大量掉髮", "L65.9"), ("雙手濕疹", "L30.9"), ("復發性毛囊炎", "L73.9"), ("嚴重痤瘡", "L70.9"), ("頭皮毛囊炎", "L73.9")])
def test_places_and_harmless_words_still_tick(reader, plan, code):
    assert _read(reader, plan)[0] == [code]


def test_only_the_words_right_before_the_name_count():
    assert fronts.unread("清潔劑", "皮膚炎") and not fronts.unread("左手", "皮膚炎") and not fronts.unread("", "皮膚炎")


# ── 名詞在前、形容詞在後 ──
@pytest.mark.parametrize(("plan", "code"), [
    ("arthritis, psoriatic", "L40.50"), ("lichen, planus", "L43.9"), ("dermatitis, herpetiformis", "L13.0"), ("urticaria, cold", "L50.2"), ("urticaria, cold induced", "L50.2"), ("pemphigus, foliaceus", "L10.2"),
    ("contact dermatitis due to cosmetics, allergic", "L23.2")])
def test_the_kind_written_after_a_comma(reader, plan, code):
    assert _read(reader, plan)[0] == [code]


@pytest.mark.parametrize(("plan", "codes"), [("acne, rosacea", ["L70.9", "L71.9"]), ("eczema, seborrheic keratosis", ["L30.9", "L82.1"]), ("urticaria, chronic hepatitis B", ["L50.9", "B18.1"])])
def test_two_diseases_with_a_comma_stay_two(reader, plan, codes):
    assert sorted(_read(reader, plan)[0]) == sorted(codes)


# ── 逐條審過的病名，不被腫瘤、外傷的規則先讀走 ──
@pytest.mark.parametrize(("plan", "code"), [
    ("轉移性肝癌", "C78.7"), ("cancer of the uterine cervix", "C53.9"), ("breast cancer-related lymphedema", "I97.2"), ("乳癌術後淋巴水腫", "I97.2"), ("轉移至骨盆腔淋巴結", "C77.5"), ("直腸乙狀結腸癌", "C19"),
    ("腹膜癌病", "C78.6"), ("子宮體癌", "C54.9"), ("子宮癌", "C55"), ("toxic thyroid adenoma", "E05.10"), ("肺癌", "C34.90"), ("左側乳癌", "C50.912"), ("childhood glaucoma", "Q15.0"), ("β-thalassemia", "D56.1"),
    ("α地中海型貧血", "D56.0"), ("1° AV block", "I44.0"), ("3° AV block", "I44.2"), ("股二頭肌拉傷", "S76.319A"), ("史蒂文斯-強森症候群", "L51.1"), ("吉蘭-巴雷症候群", "G61.0"), ("沃夫-巴金森-懷特症候群", "I45.6")])
def test_reviewed_names_win(reader, plan, code):
    assert _read(reader, plan, ticked=EVERY)[0] == [code]


# ── 讀成別的病的字 ──
@pytest.mark.parametrize(("plan", "wrong", "right"), [
    ("血流感染", "J11.1", "R78.81"), ("右手擠壓傷", "L89.90", "S67.21XA"), ("念珠菌血症", "R78.81", "B37.7"), ("LSCS", "L28.0", ""), ("BPI", "F31.9", ""), ("先兆早產", "O60.00", "O47.00"), ("cnidosis", "B37.9", ""),
    ("sequela of cerebral infarction", "I63.9", "I69.30"), ("RF+ RA", "M06.9", "M05.9"), ("haemolysis, elevated liver enzymes and low platelets", "D69.6", "O14.20"), ("MDA5+ DM", "E11.9", "M33.90")])
def test_words_that_were_read_as_another_disease(reader, plan, wrong, right):
    sure = _read(reader, plan, ticked=EVERY)[0]
    assert wrong not in sure and (not right or sure == [right])


@pytest.mark.parametrize(("plan", "code"), [("流感", "J11.1"), ("薦骨壓傷", "L89.159"), ("BP-I", "F31.9"), ("AKs on face", "L57.0")])
def test_the_words_they_look_like_are_still_read(reader, plan, code):
    assert _read(reader, plan, ticked=EVERY)[0] == [code]


# ── 年齡、性別 ──
@pytest.mark.parametrize(("history", "plan", "code"), [
    ("3 m/o baby boy", "seborrheic dermatitis", "L21.1"), ("6 wk-old baby", "cradle cap", "L21.1"), ("3個月大", "acne", "L70.4"), ("14 y/o", "seborrheic dermatitis", "L21.9"), ("acne for 3 months, 15 y/o", "acne", "L70.9"),
    ("rash 3 months old, 30 y/o", "seborrheic dermatitis", "L21.9"), ("60 y/o male", "breast cancer, left", "C50.922"), ("45F, lump", "breast cancer, left", "C50.912"), ("mother (F/60) breast cancer. M/45", "breast cancer, left", "C50.922"),
    ("breast lump. RTC 3M", "breast cancer, left", "C50.912"), ("12M post op", "breast cancer, left", "C50.912")])
def test_age_and_sex_choose_the_code(reader, history, plan, code):
    assert _read(reader, plan, history)[0] == [code]


def test_both_sexes_or_none_is_no_answer():
    assert by_book.sex("M/45, F/30") == "" and by_book.sex("eczema 3 weeks") == "" and by_book.sex("62-year-old man") == "M"
    for said in ("60 y/o M. DM", "60 y/o M, f/u", "62M: rash", "male/62", "60 y/o male\n18F-FDG PET uptake", "60 y/o male\n20F Foley", "M/62, DM 10 yrs, f/u at OPD"):
        assert by_book.sex(said) == "M", said
    for said in ("DM 10 yrs, f/u at OPD", "s/p esophageal cancer M/3", "20F Foley", "18F-FDG PET uptake", "18F FDG", "24F chest tube", "DM 10 years f/u", "ulcer F/3"):
        assert by_book.sex(said) == "", said
    assert by_book.baby("5 months old") and not by_book.baby("13 months old") and not by_book.baby("2 y/o, eczema since 3 months old")


# ── 官方不並列：留一個，另一個列出來 ──
@pytest.mark.parametrize(("plan", "keep", "drop"), [
    ("1. chronic urticaria\n2. angioedema of lips", "T78.3XXA", "L50.8"), ("allergic rhinitis, asthma", "J45.909", "J30.9"), ("SLE, DLE", "M32.9", "L93.0"), ("LCV, cutaneous small vessel vasculitis", "M31.0", "L95.8")])
def test_the_official_list_keeps_one_of_two(reader, plan, keep, drop):
    sure, listed, _no = _read(reader, plan)
    assert sure == [keep] and drop in listed


def test_one_alone_is_ticked_and_an_existing_code_counts(reader):
    assert _read(reader, "allergic rhinitis")[0] == ["J30.9"]
    sure, listed, _no = _read(reader, "urticaria", have=["T78.3XXA"])
    assert not sure and "L50.9" in listed


def test_dementia_of_alzheimers_disease(reader):
    assert _read(reader, "Alzheimer's disease, mild dementia", ticked=EVERY)[0] == ["G30.9", "F02.A0"]
    assert _read(reader, "Alzheimer's disease, dementia with agitation", ticked=EVERY)[0] == ["G30.9", "F02.811"]


# ── 「全名（縮寫）」 ──
def test_a_short_form_means_what_this_note_says(reader):
    assert _read(reader, "Hailey-Hailey disease (HHD); HHD stable")[0] == ["Q82.8"]
    assert _read(reader, "stiff skin syndrome (SSS), stable SSS")[0] == ["L98.8"]
    assert "I11.9" in _read(reader, "HHD", ticked=("通用", "心臟血管"))[0] + _read(reader, "HHD", ticked=("通用", "心臟血管"))[1]


def test_brackets_that_are_not_a_short_form_are_left_alone(reader):
    fields = [("p", "eczema (R) hand"), ("p", "hand eczema (OK)")]
    assert defined.spelled_out(fields, lambda said: reader._terms(said, SKIN)) == fields


@pytest.mark.parametrize("text", ["rotator cuff tendinitis (RT); trigger finger RT", "orbital abscess (OS); cataract OS", "ocular rosacea (OU), dry eye OU", "pulmonary hypertension (PH)\nPH: DM"])
def test_sides_and_headings_are_not_short_forms(reader, text):
    fields = [("p", text)]
    assert defined.spelled_out(fields, lambda said: reader._terms(said, EVERY)) == fields


def test_a_denied_disease_is_not_spread_by_its_side(reader):
    sure, _listed, _no = _read(reader, "", "no orbital abscess (OS). Mild conjunctivitis OS", ticked=("通用", "眼科"))
    assert "H05.012" not in sure and "H05.019" not in sure


# ── 只有懷疑的診斷：症狀列出來，不先勾 ──
@pytest.mark.parametrize(("history", "plan", "symptom"), [
    ("", "頭暈，r/o BPPV", "R42"), ("headache 3 days", "r/o migraine", "R51.9"), ("itching on scalp 2 weeks", "r/o psoriasis", "L29.9"), ("fever since yesterday", "r/o influenza", "R50.9")])
def test_symptoms_are_listed_while_the_diagnosis_is_only_suspected(reader, history, plan, symptom):
    sure, listed, _no = _read(reader, plan, history)
    assert symptom not in sure and symptom in listed


def test_symptoms_are_not_added_beside_a_sure_diagnosis_or_when_denied(reader):
    assert "R50.9" not in sum(_read(reader, "1. eczema\n2. r/o tinea", "itchy rash, fever")[:2], [])
    assert [code for code, _word, _line in emergency.heard(["no fever, headache for 3 days", "denied cough"])] == []
    assert [code for code, _word, _line in emergency.heard(["headache for 3 days", "fever", "cough"])] == ["R51.9", "R50.9"]


def test_an_earlier_diagnosis_is_not_todays(reader):
    assert _read(reader, "1. eczema", "previous dx: herpes zoster")[0] == ["L30.9"]
    assert _read(reader, "A: psoriasis", "previous dx: psoriasis")[0] == ["L40.9"]


# ── 過去病史裡會好的病 ──
def test_an_illness_that_heals_is_only_listed_from_the_past_history(reader):
    sure, listed, _no = _read(reader, "eczema", "PH: herpes zoster")
    assert sure == ["L30.9"] and "B02.9" in listed
    assert _read(reader, "", "PH: herpes zoster")[0] == ["B02.9"]                    # 沒有別的診斷：照舊
    assert _read(reader, "herpes zoster", "PH: herpes zoster")[0] == ["B02.9"]       # 這次也寫到
    assert sorted(_read(reader, "eczema", "PMH: psoriasis")[0]) == ["L30.9", "L40.9"]        # 慢性皮膚病


# ── 同樣的縮寫，在這裡不是那個病 ──
@pytest.mark.parametrize(("plan", "wrong"), [
    ("PAC 25, PRA 0.2, ARR 125", "I49.1"), ("IDC, HD", "C50.919"), ("HF dialyzer", "I50.9"), ("ESRD on HF HD", "I50.9"), ("腎移植等候名單", "Z94.0"), ("TB: QFT negative", "A15.9"), ("僵直性脊椎炎基因陰性", "M45.9"), ("貧血針", "D64.9"),
    ("BNC removal", "N32.0"), ("IL-6 RA", "M06.9"), ("SCr 1.2, FiO2 RA", "M06.9"), ("LN on MPA", "M31.7"), ("GN bacteremia", "N05.9"), ("GBM thickness 350 nm", "C71.9"), ("PES: CLE", "L93.0"), ("PV patent", "D45"), ("AVN blocking drug", "M87.9"),
    ("CTs reviewed", "G56.00"), ("雙胞胎姊姊也有乳癌", "O30.009"), ("back to ER if fever, dyspnea, chest pain", "R07.9"), ("gross hematuria if any, back to ER", "R31.0"), ("教導低血糖處理", "E16.2"), ("前胎唐氏症，這胎正常", "Q90.9"),
    ("preeclampsia in previous pregnancy", "O14.90"), ("ages 45", "A09"), ("DM, MDA5(+), RP-ILD", "E11.9")])
def test_the_same_letters_mean_something_else_here(reader, plan, wrong):
    assert wrong not in _read(reader, plan, ticked=EVERY)[0]


@pytest.mark.parametrize(("plan", "code"), [
    ("前胎子癇前症", "O14.90"), ("前一胎有早產", "O60.00"), ("曾子癇前症", "O14.90"), ("history of preeclampsia", "O14.90"), ("上一胎前置胎盤", "O44.00"), ("前胎妊娠糖尿病", "Z86.32"), ("前胎產後大出血", "O72.1")])
def test_what_happened_in_an_earlier_pregnancy_is_listed_not_ticked(reader, plan, code):
    ticked, listed, *_rest = _read(reader, plan, ticked=EVERY)
    assert code not in ticked and code in listed


@pytest.mark.parametrize(("plan", "now"), [
    ("前胎子癇前症，本次妊娠糖尿病", ["O24.419"]), ("history of preeclampsia, gestational diabetes", ["O24.419"]), ("h/o preeclampsia, chronic HTN", ["I10"]), ("前一胎自然產，本次妊娠糖尿病", ["O24.419"]),
    ("前胎正常，這次濕疹", ["L30.9"]), ("前胎產後大出血、濕疹", ["L30.9"]), ("preeclampsia in previous pregnancy, eczema", ["L30.9"])])
def test_an_earlier_pregnancy_leaves_the_present_diagnosis_alone(reader, plan, now):
    assert _read(reader, plan, ticked=EVERY)[0] == now


@pytest.mark.parametrize("plan", ["MDA5 DM with RP-ILD", "anti-MDA5 DM and ILD", "MDA5(+) DM, RP-ILD"])
def test_dermatomyositis_with_its_lung_disease_is_one_code(reader, plan):
    assert set(_read(reader, plan, ticked=EVERY)[0]) == {"M33.91"}


@pytest.mark.parametrize(("plan", "code"), [
    ("HF", "I50.9"), ("s/p kidney transplant", "Z94.0"), ("pulmonary TB", "A15.0"), ("僵直性脊椎炎", "M45.9"), ("GN", "N05.9"), ("GBM", "C71.9"), ("CLE", "L93.0"), ("雙胞胎", "O30.009"), ("DM, HTN", "E11.9"), ("DM, MDA5(-)", "E11.9")])
def test_the_disease_itself_is_still_read(reader, plan, code):
    assert code in _read(reader, plan, ticked=EVERY)[0]


# ── 換一種寫法，意思一樣 ──
@pytest.mark.parametrize(("plan", "code"), [
    ("right MCA stenosis with infarction", "I63.511"), ("右側大腦中動脈阻塞併腦梗塞", "I63.511"), ("kidney transplant, acute rejection", "T86.11"), ("lupus with nephritis", "M32.14"), ("SSc with ILD", "M34.81"), ("DM with periodontitis", "E11.630"),
    ("次發性肝癌", "C78.7"), ("續發性肺癌", "C78.00"), ("次發性骨癌", "C79.51"), ("次發性腦瘤", "C79.31"), ("次發性高血壓", "I15.9"), ("次發性自發性氣胸", "J93.12"), ("次發性自發性右側氣胸", "J93.12"), ("氣胸，次發性自發性", "J93.12"), ("續發性自發性左側氣胸", "J93.12"), ("次發性糖尿病", "E13.9"), ("次發性白內障", "H26.40"),
    ("次發性無月經", "N91.1"), ("次發性痛經", "N94.5"), ("次發性巴金森症候群", "G21.9"), ("次發性紅血球增多症", "D75.1"), ("次發性骨關節炎", "M19.93"), ("AML, M3", "C92.40"), ("重鬱症，復發，重度，伴有精神病特徵", "F33.3"), ("第一型雙相情緒障礙症，目前為躁症發作，重度", "F31.13"), ("右膝關節疼痛", "M25.561"), ("第二度子宮脫垂", "N81.2")])
def test_other_ways_of_saying_the_same(reader, plan, code):
    assert code in _read(reader, plan, ticked=("通用", *EVERY[2:]))[0]               # 勾皮膚科時，別科較細的碼是建議、不自動換


# ── 英文打錯一個字母，只看懂一半：列出來，不先勾 ──
@pytest.mark.parametrize(("plan", "wrong"), [("heta stroke", "I63.9"), ("toixc thyroid nodule", "E04.1"), ("angiosarcoma of skni and livver", "C49.9"), ("latvnt tuberculosis", "A15.9"), ("palne wart", "B07.9")])
def test_a_half_read_misspelling_is_only_listed(reader, plan, wrong):
    sure, listed, _no = _read(reader, plan, ticked=EVERY)
    assert wrong not in sure


@pytest.mark.parametrize(("plan", "code"), [("chroinc eczema", "L30.9"), ("sevree psoriasis", "L40.9"), ("rihgt cellulitis", "L03.90"), ("eczema, wiht itch", "L30.9"), ("stroke", "I63.9")])
def test_a_misspelt_ordinary_word_changes_nothing(reader, plan, code):
    assert _read(reader, plan, ticked=EVERY)[0] == [code]


# ── 盲考 R 找到的寫法 ──
@pytest.mark.parametrize(("history", "plan", "codes"), [
    ("DM type 2", "T2DM w/ mild NPDR, OU", ["E11.3293"]),                                     # 已經有併發症的代碼，不再先勾「沒有併發症」
    ("", "SLE, stable, no major organ involvement", ["M32.9"]),
    ("HTN with CKD", "HTN, CKD stage 3b", ["I12.9", "N18.32"]),
    ("", "Absent breast, left, s/p mastectomy, for reconstruction", ["Z90.12", "Z42.1"]),
    ("", "Neonatal jaundice, breast milk related", ["P59.3"]),
    ("", "Postpartum routine check, normal", ["Z39.2"]),
    ("", "Sedative-hypnotic (zolpidem) dependence", ["F13.20"]),
    ("", "Type 2 DM with hypoglycemia, conscious recovered", ["E11.649"]),
    ("", "Bladder cancer (NMIBC, HG Ta), on intravesical BCG", ["C67.9"]),
    ("", "Anal condyloma acuminata -> cryotherapy", ["A63.0"]),
    ("", "Esophageal cancer, middle third, under CCRT\nweekly PF #4 today, NG 討論", ["C15.4", "Z51.11"]),
    ("", "Ascending colon cancer, s/p RHC\nadjuvant FOLFOX #6 today via port", ["C18.2", "Z51.11"]),
    ("", "Ascending colon cancer, s/p RHC\nFOLFOX #6 today, hold", ["C18.2"]),
    ("", "GGO nodule, LUL", ["R91.1"]),
    ("", "AGE\n清淡飲食, 高燒血便回診", ["A09"]),                                              # 什麼時候要回來
    ("", "血便 回診", ["K62.5"]),
    ("", "COPD, stable\nAnoro 1 puff QD, flu + pneumococcal vaccine, 肺復原", ["J44.9"]),        # 只是一長串醫囑裡的一項
    ("5 y/o girl, 有AD病史", "Molluscum contagiosum", ["B08.1"]),
])
def test_what_the_new_blind_exam_showed(reader, history, plan, codes):
    sure, _listed, _no = _read(reader, plan, history=history, ticked=tuple(one for one in EVERY if one != "皮膚科"))
    assert sorted(sure) == sorted(codes)


@pytest.mark.parametrize("plan", ["1. HTN\n2. flu vaccine", "HTN\nAmlodipine, flu vaccine given today"])
def test_a_vaccine_given_today_is_still_ticked(reader, plan):
    assert "Z23" in _read(reader, plan, ticked=("通用", "家醫與老年"))[0]


def test_ten_years_of_psoriasis_is_not_the_past(reader):
    assert sorted(_read(reader, "香港腳", history="乾癬病史10年")[0]) == ["B35.3", "L40.9"]


def test_when_to_come_back_is_not_a_diagnosis_for_skin_either(reader):
    assert _read(reader, "濕疹\n發燒、紅腫回診")[0] == ["L30.9"]
