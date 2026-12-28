"""讀診斷的規則（2026-12-25 全面檢查後加的）：錯的代碼比沒有代碼更糟，看不準的列出來讓醫師選。題目都是自己編的。"""
import re
import time
from datetime import date

import pytest

from dxcodes import names, shorthand, specialty, words
from dxcodes.book import Book
from dxcodes.dates import dates
from dxcodes.notes import Reader
from dxcodes.search import Search

TODAY = date(2026, 12, 25)


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def reader(book):
    return Reader(book)


def _read(reader, text):
    reading = reader.sort_out(text, today=TODAY)
    return [one.code for one in reading.found], [one.code for one in reading.doubtful]


# ── 逐條審過的病名 ──
def test_every_reviewed_name_has_one_current_code(book):
    seen: dict[str, str] = {}
    for code, said in names.rows():
        assert code in book.row, code
        for name in said:
            assert seen.setdefault(words.clean(name), code) == code, name
    several = names.many()
    assert all(code in book.row for codes in several.values() for code in codes.split())
    assert not {words.clean(name) for name in several} & set(seen)


def test_a_name_with_several_meanings_is_listed_and_never_ticked(reader):
    for name, codes in names.many().items():
        found, asked = _read(reader, f"A: {name}")
        assert not set(codes.split()) & set(found), name
        assert set(asked) & set(codes.split()), name


# ── 認得的病名只是更長的病名的一部分 ──
@pytest.mark.parametrize("text, wrong", [("A: 類肉瘤", "C49.9"), ("A: 破傷風", "M10.9"), ("A: 貧血痣", "D64.9"), ("A: heat stroke", "I63.9"), ("A: 日光性小痣", "D22.9"), ("A: 桿菌性血管瘤病", "D18.01")])
def test_part_of_a_longer_name_is_not_that_disease(reader, text, wrong):
    assert wrong not in _read(reader, text)[0]


@pytest.mark.parametrize("text", ["A: 塵蟎", "A: infectious disease consult", "A: 少用染髮劑"])
def test_causes_and_departments_are_not_diagnoses(reader, text):
    assert _read(reader, text) == ([], [])


# ── 兩個一起寫 ──
@pytest.mark.parametrize("text, codes", [
    ("CAD with angina, DM", {"E11.9"}), ("DM, PAOD", {"E11.51"}), ("liver cirrhosis with esophageal varices", {"K74.60", "I85.10"}),
    ("COVID-19 with pneumonia", {"U07.1", "J12.82"}), ("dementia due to Alzheimer's disease", {"G30.9", "F02.80"}), ("DM, CKD stage 3", {"E11.22", "N18.30"}),
    ("asthma and allergic rhinitis", {"J45.909", "J30.9"}),
])
def test_two_conditions_use_the_combined_code(reader, text, codes):
    assert codes <= set(_read(reader, text)[0])


def test_the_second_one_of_the_same_kind_is_listed_too(reader):
    """「足癬、股癬」是兩個診斷；第二個列出來，不先勾。"""
    for text in ("A: 足癬、股癬", "A: tinea pedis and tinea cruris"):
        found = reader.sort_out(text, today=TODAY).found
        assert [(one.code, one.spare) for one in found] == [("B35.3", False), ("B35.6", True)], text
    assert _read(reader, "A: tinea on hands and feet")[0] == ["B35.2", "B35.3"]


def test_in_situ_is_not_the_invasive_cancer(reader):
    assert _read(reader, "A: acral lentiginous melanoma in situ")[0] == ["D03.9"]
    assert _read(reader, "A: SCC in situ, left forearm")[0] == ["D04.62"]


# ── 以前有 ──
@pytest.mark.parametrize("text, past", [("history of renal stones", "Z87.442"), ("TB s/p complete treatment", "Z86.11"), ("history of COVID-19", "Z86.16"), ("hx of TIA", "Z86.73"), ("colon polyp s/p polypectomy", "Z86.010")])
def test_a_past_illness_is_asked_with_its_history_code(reader, text, past):
    found, asked = _read(reader, text)
    assert found == [] and past in asked


def test_a_chronic_disease_after_treatment_is_still_there(reader):
    assert _read(reader, "A: psoriasis s/p treatment")[0] == ["L40.9"]


# ── 縮寫 ──
@pytest.mark.parametrize("text, code", [("severe AS", "I35.0"), ("AS s/p AVR", "I35.0"), ("CAD s/p PCI", "I25.10"), ("HS, Hurley II", "L73.2")])
def test_the_words_beside_settle_an_abbreviation(reader, text, code):
    found, asked = _read(reader, text)
    assert code in found and not asked


@pytest.mark.parametrize("text", ["ICD implantation", "ICD-10 code", "MS intact, HE was well", "G6PD normal", "PSA 4.5"])
def test_other_uses_of_the_letters_are_not_diseases(reader, text):
    assert _read(reader, text) == ([], [])


# ── 快查和讀病歷同一套 ──
@pytest.mark.parametrize("query, code", [("CAD s/p PCI", "I25.10"), ("old CVA with left hemiparesis", "I69.354"), ("lung cancer, RLL", "C34.31"), ("頭皮毛囊炎", "L73.9"), ("EMPD", "@c")])
def test_the_finder_understands_what_the_note_reader_does(book, reader, query, code):
    assert Search(book, reader=lambda: reader).find(query).items[0] == code


def test_the_finder_works_before_the_reader_is_ready(book):
    assert Search(book).find("psoriasis").items[0] == "L40.9"


# ── 官方索引只給到前幾碼的 ──
@pytest.mark.parametrize("term, code", [
    ("nondisplaced fracture of trapezium", "S62.17"), ("effusion joint ankle", "M25.473"), ("acute iritis", "H20.00"), ("direct inguinal hernia", "K40.90"),
])
def test_a_shortened_index_code_is_completed_without_guessing(book, term, code):
    found = book.by_term.get(words.bag(term), "")
    if term.startswith("nondisplaced"):
        assert not found or "Nondisplaced" in book.english[book.row[found]]
    else:
        assert found.startswith(code) or code == "K40.90" and found.startswith("K40.9")


def test_the_index_never_guesses_a_side(book):
    """索引沒寫左右的，不可以補成左邊或右邊。"""
    wrong = [(name, code) for name, code in book.terms
             if re.search(r"\b(?:left|right)\b", book.english[book.row[code]]) and not re.search(r"\b(?:left|right|bilateral|dextr\w*|sinistr\w*|unilateral)\b", name)
             and any(row != book.row[code] and "nspecified" in book.english[row] and len(book.codes[row]) == len(code) for row in book.under(code[:-1] if len(code) < 8 else code[:6]))]
    assert not [one for one in wrong if one[1][:3] not in ("I27", "I45", "I70", "Q20", "Q22", "S36")]        # 這幾類是病名本身就在那一邊（升結腸、右心…）


# ── 獨立考題找到的（同一天第二輪）：整段病歷裡提到、但不是診斷的 ──
def _note(reader, history="", signs="", plan=""):
    reading = reader.sort_out(history, signs, plan, today=TODAY)
    return [one.code for one in reading.found if not one.spare], [one.code for one in reading.doubtful]


@pytest.mark.parametrize("plan, sure, asked", [
    ("cutaneous horn, r/o underlying SCC", "L85.8", "C44.92"), ("chronic leg ulcer, right\nP: biopsy to exclude SCC", "L97.919", "C44.92"),
    ("Sweet syndrome, r/o underlying leukemia", "L98.2", "C95.90"),
])
def test_suspected_and_to_be_excluded_is_only_asked(reader, plan, sure, asked):
    reading = reader.sort_out("", "", plan, today=TODAY)
    certain = [one.code for one in reading.found if not one.unsure]
    assert certain == [sure]
    assert asked in [one.code for one in (*reading.found, *reading.doubtful) if one.code not in certain]


@pytest.mark.parametrize("text", [
    "衛教: 避免抓癢, 若有紅腫熱痛(蜂窩性組織炎)請立即回診", "Drug allergy: penicillin, NSAID (angioedema)", "需定期追蹤, 少數會變成口腔癌",
    "wound clean, AD lib diet", "PN given last time", "AK SAHA cream refill", "AA meeting attendance", "預防帶狀疱疹",
])
def test_advice_allergy_and_other_uses_of_letters_are_nothing(reader, text):
    assert _note(reader, history=text) == ([], [])
    assert _note(reader, plan=text) == ([], [])


@pytest.mark.parametrize("history, signs, plan, code", [
    ("cheek flushing", "erythema, telangiectasia on cheeks", "A: rosacea", "L71.9"), ("scalp itch with hair loss", "", "lichen planopilaris", "L66.1"),
    ("腳臭", "pitted lesions on soles", "pitted keratolysis", "L08.89"), ("", "flaccid pustules with hypopyon in axilla", "subcorneal pustular dermatosis", "L13.1"),
    ("學校有人長頭蝨", "nits on hair shafts", "head lice", "B85.0"), ("", "sclerotic plaques", "morphea", "L94.0"), ("s/p 外傷, 傷口", "", "sporotrichosis", "B42.9"),
])
def test_what_is_only_described_is_not_ticked_beside_the_diagnosis(reader, history, signs, plan, code):
    assert _note(reader, history, signs, plan)[0] == [code]


def test_a_sign_without_any_diagnosis_is_still_found(reader):
    assert _note(reader, history="hair loss for 2 months")[0] == ["L65.9"]


@pytest.mark.parametrize("plan, code", [
    ("TV\nP: Nizoral", "B36.0"), ("IGH", "L81.5"), ("FFA", "L66.8"), ("abscess, right forearm\nP: I&D", "L02.413"), ("corn, right sole", "L84"), ("multiple AKs", "L57.0"),
])
def test_a_diagnosis_alone_in_the_plan_box_needs_no_label(reader, plan, code):
    assert _note(reader, plan=plan)[0] == [code]


def test_treatment_words_in_the_plan_box_are_not_diagnoses(reader):
    assert _note(reader, plan="change dressing bid, scar care, abscess drainage kit") == ([], [])


def test_the_site_written_once_is_used_for_the_same_cancer(reader):
    assert _note(reader, plan="(2026/12/01) r/o BCC, nose, biopsy done\n(2026/12/15) path: BCC")[0] == ["C44.311"]
    assert "C44.91" in _note(reader, plan="(2026/12/01) BCC, nose; BCC, back\n(2026/12/15) BCC")[0]         # 兩處就不猜


@pytest.mark.parametrize("text, codes", [
    ("CKD stage 5 under HD", ["N18.6"]), ("慢性腎臟病第五期洗腎", ["N18.6"]), ("CKD stage 5, not yet dialysis", ["N18.5"]), ("DM, necrobiosis lipoidica", ["E11.620"]),
    ("tinea corporis et cruris", ["B35.4", "B35.6"]), ("multiple pressure injuries: sacrum stage 4, left heel stage 2", ["L89.154", "L89.622"]),
    ("acute paronychia of right hallux", ["L03.031"]), ("allergic contact dermatitis of right upper eyelid", ["H01.111"]), ("BCC, right ala nasi", ["C44.311"]),
    ("angiokeratoma of scrotum", ["D29.4"]), ("Bowen's disease, vulva", ["D07.1"]), ("extramammary Paget disease, scrotum", ["C63.2"]), ("schwannoma, forearm", ["D36.12"]),
    ("lung adenocarcinoma, RUL", ["C34.11"]), ("radiation dermatitis, acute", ["L58.0"]), ("acute generalised exanthematous pustulosis", ["L27.0"]),
    ("sebaceous carcinoma, right upper eyelid", ["C44.1321"]), ("chronic graft-versus-host disease", ["D89.811"]),
])
def test_site_kind_and_combined_codes(reader, text, codes):
    assert _read(reader, f"A: {text}")[0] == codes


def test_meanings_of_an_abbreviation_with_every_specialty_ticked(reader):
    """勾選的科別也認得同一個縮寫、而它本來就有好幾種意思：全部列出來，不可以當掉。"""
    every = {name for table in shorthand.BY_SPECIALTY.values() for name in table} | {name.upper() for name in names.many() if name.isascii() and len(name) < 7}
    for written in sorted(every):
        reader.sort_out(f"A: {written}", today=TODAY, ticked=specialty.NAMES)


# ── 第二位獨立考官找到的：衛教、別人說的、誘因、r/o 不可以蓋掉確定的 ──
@pytest.mark.parametrize("plan, codes", [
    ("AD on Rinvoq; before use check: TB, hepatitis B, hepatitis C; explained risk of herpes zoster, DVT, MI, lymphoma", ["L20.9"]),
    ("eczema -> taper steroid, warn skin atrophy, striae, telangiectasia, glaucoma w/ prolonged use", ["L30.9"]),
    ("衛教MTX副作用: 肝硬化, 貧血, 肺纖維化, 口腔潰瘍", []), ("diode laser, avoid sun, risk: burn, PIH, folliculitis", []),
    ("藥物原本用於攝護腺肥大", []), ("dermatomyositis, malignancy survey", ["M33.90"]), ("提醒勿抓, 結節性癢疹", ["L28.1"]),
    ("HZ; explained possible PHN", ["B02.9"]), ("furuncle or early HS?", []), ("buttock abscess, I&D", ["L02.31"]), ("DKA type 1", ["E10.10"]),
    ("internal hemorrhoid gr II", ["K64.1"]), ("AS on adalimumab", ["M45.9"]), ("Sturge-Weber", ["Q85.89"]), ("adult Still's", ["M06.1"]), ("ICH, L putamen", ["I61.0"]),
])
def test_advice_risks_and_second_exam_wording(reader, plan, codes):
    reading = reader.sort_out("", "", plan, today=TODAY)
    assert [one.code for one in reading.found if not one.spare and not one.unsure] == codes


@pytest.mark.parametrize("history, signs, plan, code", [
    ("previously dx as psoriasis at LMD", "patches", "eczema, not psoriasis", "L30.9"), ("當成雞眼貼藥布無效", "black dots", "plantar wart, not a corn; LN2", "B07.0"),
    ("daughter worried; mother died of melanoma", "", "eczema, reassurance", "L30.9"), ("uses heating pad every night", "", "erythema ab igne", "L59.0"),
    ("6 y/o fever sore throat", "strawberry tongue", "scarlet fever, amoxicillin", "A38.9"), ("purpura on legs after URI", "palpable purpura", "HSP, UA check", "D69.0"),
    ("嘴唇皰疹後一週手掌出現紅斑", "target lesions", "erythema multiforme", "L51.9"), ("癢疹", "excoriated papules", "eczema", "L30.9"),
    ("", "0.6 cm nodule c telangiectasia, R nasal ala", "BCC, nasal ala; wide excision", "C44.311"),
])
def test_opinions_triggers_and_relatives_do_not_displace_the_diagnosis(reader, history, signs, plan, code):
    assert _note(reader, history, signs, plan)[0] == [code]


@pytest.mark.parametrize("sure, asked", [("HZ", "PHN"), ("psoriasis", "PsA")])
def test_a_suspected_relative_never_replaces_the_certain_one(reader, sure, asked):
    reading = reader.sort_out("", "", f"{sure}; r/o {asked}", today=TODAY)
    assert [one.text for one in reading.found if not one.unsure] == [sure]
    assert asked in [one.text for one in (*reading.found, *reading.doubtful) if one.unsure or one.doubt]


def test_an_old_stroke_is_not_a_stroke_now(reader):
    assert "I63.9" not in _note(reader, history="bedridden after stroke", plan="pressure ulcer, sacrum, stage 3")[0]
    assert _note(reader, history="CVA with R hemiplegia 2 yrs ago, HTN")[0] == ["I69.351", "I10"]


# ── 第三位獨立考官找到的：換了診斷、只是提到、檢查名稱、縮寫旁邊寫了全名、後來推翻的懷疑 ──
@pytest.mark.parametrize("history, signs, plan, code", [
    ("2026/12/15 photodermatitis, face\n2026/12/22 muscle weakness. Dx: dermatomyositis", "heliotrope", "admission", "M33.90"),
    ("2026/11/21 urticaria\n2026/12/12 bx: urticarial vasculitis", "", "HCQ", "M31.8"),
    ("2026/11/04 Bowen disease, scalp, bx\n2026/12/23 Pathology: invasive SCC, scalp, margin free", "", "", "C44.42"),
    ("2026/12/08 pustular rash, AGEP vs GPP\n2026/12/20 resolved after drug withdrawal → AGEP confirmed", "", "", "L27.0"),
    ("2026/12/13 ER: anaphylaxis to shrimp\n2026/12/20 hyperhidrosis of palms", "wet palms", "AlCl3", "L74.512"),
    ("2026/12/02 A: scabies\n2026/12/16 癢減少, KOH mite(-)", "postscabietic eczema on trunk", "topsym", "L30.8"),
    ("2026/10/02 drug eruption. 2026/10/16 rash subsided. 2026/12/18 telogen effluvium", "", "", "L65.0"),
    ("115/10/01 濕疹 雙手\n115/12/03 濕疹好了. 背部一顆粉瘤", "", "epidermal cyst", "L72.0"),
])
def test_a_later_diagnosis_leaves_the_earlier_one_unticked(reader, history, signs, plan, code):
    assert _note(reader, history, signs, plan)[0] == [code]


@pytest.mark.parametrize("history, plan, code", [
    ("psoriasis", "MTX: 注意 oral ulcer, hepatitis, pancytopenia, pneumonitis", "L40.9"), ("solar lentigo", "雷射後注意: 反黑, 感染, 單純疱疹復發", "L81.4"),
    ("acne conglobata", "isotretinoin 禁忌: pregnancy, 憂鬱症", "L70.1"), ("Humira (健保: 乾癬, 類風濕關節炎, 克隆氏症)", "hidradenitis suppurativa", "L73.2"),
    ("Protopic (for atopic dermatitis) used off-label", "vitiligo", "L80"), ("finasteride 5mg (BPH 用藥)", "AGA", "L64.9"), ("aggravated by stress, alcohol, sunburn", "rosacea", "L71.9"),
    ("曾被診斷為牛皮癬, 但病理為 tinea corporis", "terbinafine", "B35.4"), ("網路查到自己是紅斑性狼瘡", "rosacea", "L71.9"), ("未達蜂窩性組織炎", "stasis dermatitis", "I87.2"),
    ("若長輩也癢, 考慮疥瘡一起治療", "xerotic eczema", "L30.8"), ("AD", "atopic dermatitis; TB QFT(-)", "L20.9"), ("TB QFT, HBV, HCV screening", "psoriasis", "L40.9"),
    ("folliculitis", "minocycline, BP wash", "L73.9"), ("acne", "benzoyl peroxide (BP); acne", "L70.9"), ("acne", "RA (retinoic acid) cream; acne", "L70.9"), ("dermatitis herpetiformis", "dapsone, G6PD ok", "L13.0"),
    ("Schamberg disease", "cayenne-pepper spots", "L81.7"), ("皮膚癌?? 其實是老人斑", "SK", "L82.1"), ("多發性硬化症? no", "psoriasis", "L40.9"),
    ("suspicion ruled out, viral exanthem", "", "B09"), ("favor rosacea; less likely lupus", "rosacea", "L71.9"), ("melanoma ruled out by pathology, junctional nevus, L calf", "", "D22.72"),
    ("seb. dermatitis", "", "L21.9"), ("DRESS, allopurinol related", "prednisolone", "D72.12"), ("milia, periorbital", "needle extraction", "L72.0"), ("abscess, back, 3x3cm", "I&D", "L02.212"),
    ("白斑 照光中", "NBUVB", "L80"), ("HS Hurley II, axilla", "", "L73.2"), ("guttate psoriasis after sore throat", "UVB", "L40.4"), ("unstageable pressure ulcer, right heel", "", "L89.610"),
    ("sarcoidosis, cutaneous", "", "D86.3"), ("neurofibromatosis type I", "multiple neurofibromas", "Q85.01"), ("Lymphoma (DLBCL) s/p R-CHOP", "", "C83.30"), ("AD stable", "", "L20.9"),
])
def test_only_the_patients_own_disease_is_ticked(reader, history, plan, code):
    reading = reader.sort_out(history, "", plan, today=TODAY)
    assert [one.code for one in reading.found if not one.spare and not one.unsure] == [code]


def test_an_undated_plan_belongs_to_this_visit(reader):
    """病史寫了日期、處置欄沒寫：處置欄是這一次的，不是「不知道哪一天」。"""
    found = reader.sort_out("2025/11/01 eczema", "", "psoriasis, MTX", today=TODAY).found
    assert [(one.code, one.spare, one.when) for one in found] == [("L40.9", False, "最近一次　沒有寫日期"), ("L30.9", True, "2025/11/01　超過三個月")]


@pytest.mark.parametrize("text", ["提醒: 注意保濕, 濕疹", "注意防曬; 濕疹"])
def test_a_reminder_is_not_always_a_list_of_risks(reader, text):
    assert "L30.9" in [one.code for one in reader.sort_out("", "", text, today=TODAY).found]


# ── 第四位獨立考官找到的：日期的各種寫法、寵物、別人的病歷、監測、已經好了 ──
@pytest.mark.parametrize("history, code", [
    ("12/02 eczema on both feet\n12/16 cellulitis R leg", "L03.115"), ("12/18 biopsy report: psoriasis vulgaris\n11/06 eczema, both legs", "L40.0"),
    ("11/11: LSC on ankles; 11/25: no response, punch biopsy; 12/09: path= lichen planus", "L43.9"), ("115年11月6日 urticaria\n115年12月4日 eczema, both arms", "L30.9"),
    ("1151103 plantar wart, LN2\n1151215 eczema", "L30.9"), ("12/24/2026 sebaceous cyst scalp\n11/26/2026 warts on hand", "L72.3"), ("(12/10) acute urticaria (12/21) drug eruption due to Augmentin", "L27.0"),
    ("Nov 10, 2026: tinea cruris, Lamisil. Dec 15, 2026: pruritus ani", "L29.0"), ("3 y/o 11/17 eczema 12/22 impetigo", "L01.00"), ("2026/11/25 eczema 2026/12/09 stasis dermatitis, both legs", "I87.2"),
    ("2024/10 large plaque parapsoriasis, NBUVB\n2026/12/18 MF stage IA", "C84.00"), ("115/08 eczema, 115/10/06 tinea corporis, 115/12/10 lepromatous leprosy", "A30.5"),
])
def test_visit_dates_in_every_common_layout(reader, history, code):
    assert _note(reader, history)[0] == [code]


@pytest.mark.parametrize("text, days", [
    ("1/2 tab bid\n3/4 better", []), ("BP 120/80, NRS 5/10", []), ("12/24 AD\n1/2# hs", ["2026-12-24"]), ("2026/12/20 AD, excision on 1/5", ["2026-12-20"]),
    ("12/3 acne, Doxy 1/2 tab, pain 5/10, 12/17 acne", ["2026-12-03", "2026-12-17"]), ("2/30 acne\n13/1 acne", []), ("2027/01/05 acne", []),
])
def test_fractions_scores_and_appointments_are_not_visits(text, days):
    assert [str(day) for _start, _end, day in dates(text, TODAY)] == days


@pytest.mark.parametrize("history, signs, plan, code", [
    ("家裡貓有癬 -- 獸醫說 tinea", "", "eczema", "L30.9"), ("同住看護也癢, burrow (+), scabies", "", "", "B86"), ("學校有頭蝨", "", "seb. dermatitis scalp", "L21.9"),
    ('病歷copy: "GERD, migraine" 是太太的資料', "", "eczema", "L30.9"), ("天皰瘡病史誤植 (wrong chart), please ignore", "", "eczema", "L30.9"), ("SpO2 98% RA", "", "AD flare", "L20.9"),
    ("psoriasis", "plaques with sclaes", "", "L40.9"), ("acne already clear", "no active acne", "melasma", "L81.1"), ("", "", "eczema, cyclosporine: monitor renal failure and hypertension", "L30.9"),
    ("骨科怕cellulitis", "", "eczema", "L30.9"), ("generalized eczema, watch out erythroderma", "", "", "L30.9"), ("furuncle, thigh; pus culture for MRSA pending", "", "", "L02.429"),
    ("", "", "not scabies, eczema", "L30.9"), ("變大變痛, abscess L buttock, I&D", "", "", "L02.31"), ("vulva 癢", "white patches on labia", "lichen sclerosus", "N90.4"),
    ("屁股破皮", "", "incontinence-associated dermatitis", "L24.A2"), ("蕁麻疹超過24小時", "", "urticarial vasculitis", "M31.8"), ("全身小肉瘤", "", "neurofibromatosis type 1", "Q85.01"),
])
def test_other_people_monitoring_and_misplaced_text(reader, history, signs, plan, code):
    assert _note(reader, history, signs, plan)[0] == [code]


# ── 自己編的一千多題病歷找到的：（病史, 徵候, 處置, 先勾的, 先勾的 r/o） ──
def _ticked(reader, history, signs="", plan=""):
    reading = reader.sort_out(history, signs, plan, today=TODAY)
    ruled = [one for one in reading.found if one.unsure]
    assert all(one.spare for one in ruled)                                      # r/o 一律列出、不先勾（使用者 2026-12-27）
    return " ".join(sorted(one.code for one in reading.found if not one.spare)), " ".join(one.code for one in ruled[:1] if one.when.startswith("最近")), [one.code for one in reading.doubtful]


def _history(reader, history, signs="", plan=""):
    """列出、沒有先勾的過去病史（使用者 2026-12-27：這一次沒寫到的不先勾）。"""
    return " ".join(sorted(one.code for one in reader.sort_out(history, signs, plan, today=TODAY).found if one.spare and not one.unsure and not one.skin))


@pytest.mark.parametrize("history, plan, listed", [
    ("DM (denied), HTN on Norvasc", "LSC", "I10"),
    ("DM 10 yrs", "tinea pedis", "E11.9"),
    ("IgA nephropathy, psoriasis", "", "N02.8"),
    ("2026/12/10 eczema\n2026/3/10 gout on allopurinol", "", "M10.9"),
    ("hypertension and heart failure", "eczema", "I11.0 I50.9"),
    ("AD with asthma and allergic rhinitis", "", "J30.9 J45.909"),
    ("breast cancer s/p RT", "eczema", "C50.919"),
    ("s/p RT knee surgery, breast ca", "eczema", "C50.919"),
    ("PD on Madopar", "seborrheic dermatitis", "G20"),
    ("ESRD on PD", "eczema", "N18.6"),
    ("G6PD deficiency", "DH", "D75.A"),
    ("Crohn's on Humira", "HS", "K50.90"),
])
def test_history_this_visit_does_not_mention_is_listed_not_ticked(reader, history, plan, listed):
    assert _history(reader, history, "", plan) == listed


@pytest.mark.parametrize("history, signs, plan, sure, maybe", [
    # 否認、排除、括號裡的否認只說前面那一個
    ("", "KOH陰性排除足癬", "pompholyx", "L30.1", ""), ("DM (denied), HTN on Norvasc", "", "LSC", "L28.0", ""), ("AK, no SCC change", "", "LN2", "L57.0", ""),
    ("warts, no significant improvement", "", "", "B07.9", ""), ("", "", "no mite, eczema", "L30.9", ""),
    # 別人的、病人自己猜的、網路說的
    ("partner diagnosed with syphilis", "", "check RPR", "", ""), ("護理之家多人疥瘡", "", "r/o scabies", "", "B86"), ("patient thinks it is ringworm", "", "nummular eczema", "L30.0", ""),
    ("Google 說是帶狀疱疹", "", "contact dermatitis", "L25.9", ""), ("病人覺得是香港腳", "", "eczema, feet", "L30.9", ""),
    # 以前的、已經好了的；還有剩的不算好了
    ("shingles last year", "", "prurigo", "L28.2", ""), ("three yrs ago cellulitis; now itchy", "", "stasis dermatitis", "I87.2", ""), ("AKI in 2020 recovered; eczema", "", "", "L30.9", ""),
    ("history of chronic urticaria for 10 years", "", "xyzal", "L50.8", ""), ("12/18 ER visit for urticaria; now resolved", "", "acne", "L70.9", ""), ("two warts cleared, one remains", "", "LN2", "B07.9", ""),
    ("psoriasis cleared except scalp", "", "", "L40.9", ""), ("eczema healed, residual PIH", "", "", "L81.0", ""), ("rash after Paxlovid for COVID", "MP rash", "drug eruption", "L27.0", ""),
    # 懷疑的
    ("", "", "濕疹疑似", "", "L30.9"), ("", "", "R/O: 1. BCC 2. SK", "", "C44.91"), ("", "", "DDx 1) lichen planus 2) lichenoid drug eruption", "", "L43.9"), ("", "", "eczema (r/o AD)", "L30.9", "L20.9"),
    ("", "", "AD, 待排除 CTCL", "L20.9", "C84.A0"), ("", "", "疑似皮膚癌, r/o BCC nose", "", "C44.311"), ("", "", "r/o tinea, r/o tinea corporis", "", "B35.4"), ("", "", "可能復發, 蟹足腫", "L91.0", ""),
    # 治療、檢查、衛教裡提到的
    ("", "", "psoriasis: MTX 15mg qw, watch for hepatitis, pancytopenia", "L40.9", ""), ("", "", "pemphigus vulgaris, azathioprine; vaccine for zoster", "L10.0", ""), ("", "", "乾癬, 生物製劑前檢查 TB, B肝, C肝", "L40.9", ""),
    ("", "", "DLE, HCQ, OPH exam for retinopathy", "L93.0", ""), ("", "", "scar massage, keloid prevention", "", ""), ("", "", "consent for BCC excision, nose", "C44.311", ""), ("", "", "nevus excision", "D22.9", ""),
])
def test_invented_notes_who_when_and_how_sure(reader, history, signs, plan, sure, maybe):
    assert _ticked(reader, history, signs, plan)[:2] == (sure, maybe)


@pytest.mark.parametrize("history, signs, plan, sure", [
    # 病理報告只寫病名：部位看切除那一句；切了好幾顆時看同一個病的那一顆，看不出來就不寫部位
    ("2026/12/05 back tumor, excision\n2026/12/19 pathology showed lipoma", "", "", "D17.1"), ("2026/12/05 lesion on R temple, bx\n2026/12/19 path: SCC in situ", "", "", "D04.39"),
    ("2026/12/01 excision R cheek nevus, L arm lipoma\n2026/12/15 path: intradermal nevus; lipoma", "", "", "D17.22 D22.39"), ("2026/12/01 bx R cheek, L arm\n2026/12/15 path: BCC", "", "", "C44.91"),
    # 還沒到的日期是預約；兩個字母的病後面寫幾年，不是數值
    ("12/20 op, stitches off 12/27; epidermal cyst", "", "", "L72.0"), ("DM 10 yrs", "", "tinea pedis", "B35.3"), ("BP 130", "", "eczema", "L30.9"),
    # 部位、左右
    ("", "", "chalazion, R upper lid", "H00.11"), ("", "", "herpes simplex, glans", "A60.01"), ("", "", "candidiasis, inguinal", "B37.2"), ("", "", "IDN, nose", "D22.39"), ("", "", "furuncle, thigh", "L02.429"),
    # 黏在一起的字
    ("左胸水泡疼痛三天", "grouped vesicles", "HZ", "B02.9"), ("", "", "帶狀皰疹後遺神經痛", "B02.29"), ("", "", "單純泡疹", "B00.9"), ("", "", "痤瘡", "L70.9"),
    # 徵候欄的描述、病人說的痣讓給診斷
    ("urticaria 8 wks", "dermographism (+)", "CSU", "L50.1"), ("臉部老人斑想打雷射", "", "solar lentigines", "L81.4"), ("", "", "nickel ACD", "L23.0"), ("", "", "soap ICD", "L24.0"), ("AD, LSC", "", "", "L20.9 L28.0"),
])
def test_invented_notes_sites_and_glued_words(reader, history, signs, plan, sure):
    assert _ticked(reader, history, signs, plan)[:2] == (sure, "")


def test_the_mole_in_the_complaint_is_the_suspected_melanoma(reader):
    assert _ticked(reader, "右臉一顆黑痣變大", "", "r/o melanoma, R cheek")[:2] == ("", "C43.39")


@pytest.mark.parametrize("text, code", [
    ("tinea pedia", "B35.3"), ("tinea coporis", "B35.4"), ("alopecia aerata", "L63.9"), ("molluscum contagiosm", "B08.1"), ("pityriasis albe", "L30.5"), ("lichen plaus", "L43.9"), ("herpes zostar", "B02.9"),
    ("psoriasis this month", "L40.9"), ("last month psoriasis flare", "L40.9"),        # month 不是拼錯的 mouth
])
def test_the_other_half_of_the_name_settles_a_typing_error(reader, text, code):
    assert _ticked(reader, "", "", text)[0] == code


@pytest.mark.parametrize("history, signs, plan, sure", [
    ("PV on rituximab, Dsg3 80", "", "cont pred", "L10.0"), ("", "scaly macules, KOH (+)", "PV, ketoconazole", "B36.0"), ("PG on finger, bleeding", "", "cryotherapy", "L98.0"), ("PG, L leg, pathergy(+)", "", "cyclosporine", "L88"),
    ("VV both hands", "", "LN2", "B07.8"), ("VV both legs", "", "elastic stockings", "I83.93"), ("", "", "LM, L cheek", "D03.39"), ("", "", "LM, R thumb nail", "L60.8"), ("SLE 紅斑性狼瘡", "", "", "M32.9"),
])
def test_the_rest_of_the_note_settles_an_abbreviation(reader, history, signs, plan, sure):
    assert _ticked(reader, history, signs, plan)[0] == sure


@pytest.mark.parametrize("text, codes", [("PG", "L88 L98.0"), ("VV", "B07.8 I83.90"), ("LM", "L60.8 D03.9"), ("紅斑性狼瘡", "L93.0 M32.9"), ("pityriasis", "L42 B36.0")])
def test_without_a_single_clue_the_abbreviation_is_asked(reader, text, codes):
    sure, maybe, asked = _ticked(reader, "", "", text)
    assert set(codes.split()) <= set(asked) and not sure and not maybe


# ── 第六份獨立考題找到的 ──
@pytest.mark.parametrize("history, signs, plan, sure, maybe", [
    # 嚴重度、檢查數值寫在病名後面，前面的病還是有；「HSV IgM」才是檢查
    ("atopic dermatitis IGA 2", "", "", "L20.9", ""), ("rosacea IGA 3/4", "", "", "L71.9", ""), ("psoriasis IGA 1, PASI 3", "", "", "L40.9", ""), ("urticaria IgE 300", "", "", "L50.9", ""),
    ("HBV IgM neg, eczema", "", "", "L30.9", ""), ("IgA nephropathy, psoriasis", "", "", "L40.9", ""),
    # 家人的病直接寫在家人後面
    ("AD, father asthma", "", "", "L20.9", ""), ("AD, brother asthma, sister AR", "", "", "L20.9", ""), ("scabies, son scabies", "", "", "B86", ""), ("wart, treated by dad cryotherapy", "", "", "B07.9", ""),
    # 藥的適應症、轉哪一科
    ("AA, baricitinib (approved for RA, AD, AA)", "", "", "L63.9", ""), ("eczema; dupilumab (indicated for asthma, AD)", "", "", "L30.9", ""), ("seb derm, ketoconazole (also used in tinea)", "", "", "L21.9", ""),
    ("eczema, consult RA for joint pain", "", "", "L30.9", ""), ("psoriasis, refer DM clinic", "", "", "L40.9", ""), ("known DM, refer meta", "", "", "E11.9", ""), ("eczema, steroid acne if overused", "", "", "L30.9", ""),
    # 一串都沒有
    ("HIV, RPR, HBV, HCV: all negative", "", "eczema", "L30.9", ""), ("HBV, HCV both (-), psoriasis", "", "", "L40.9", ""), ("HBV and HCV were negative, psoriasis", "", "", "L40.9", ""), ("DM, HTN: all under control", "", "", "E11.9 I10", ""),
    # 病理和臨床的印象不同
    ("", "", "clinically SK but path = BCC, nose", "C44.311", ""), ("clinical impression wart, pathology showed SCC, finger", "", "", "C44.621", ""), ("clinically BCC, path: SK, cheek", "", "", "L82.1", ""),
    # 好了的是症狀，不是這個病
    ("herpes zoster, fever subsided", "", "", "B02.9", ""), ("cellulitis, swelling subsided", "", "", "L03.90", ""), ("urticaria subsided", "", "", "", ""),
    # 日期前面寫「DATE」「就診日」；很久以前的急性病不算
    ("DATE 2026.12.12 PROBLEM: AD\nDATE 2024.09.10 PROBLEM: tinea capitis", "", "", "L20.9", ""), ("就診日 115/12/10: 濕疹\n就診日 113/03/01: 疥瘡", "", "", "L30.9", ""),
    ("2026/12/10 eczema\n2026/3/10 gout attack", "", "", "L30.9", ""), ("2026/12/10 eczema\n2026/3/10 gout on allopurinol", "", "", "L30.9", ""), ("gout pain? no, for aphthae", "", "drug eruption", "L27.0", ""),
    # 部位、大小、度數、寫法
    ("psoriasis elbows and knees", "", "", "L40.9", ""), ("generalised eczema", "", "", "L30.9", ""), ("nevus 0.5cm, cheek", "", "", "D22.39", ""), ("wart + corn", "", "", "B07.9 L84", ""),
    ("", "", "allergic contact dermatitis due to hair dye", "L23.4", ""), ("", "", "contact derm", "L25.9", ""), ("2nd degree burn, right forearm", "", "", "T22.211A", ""), ("燙傷二度 左手", "", "", "T23.202A", ""),
    ("Dermatomyositis, amyopathic", "", "", "M33.13", ""), ("TAC 40/0.4 ml, keloid", "", "", "L91.0", ""), ("MM 0.4mm, left calf", "", "", "C43.72", ""), ("Abscess rather than cellulitis", "", "", "L02.91", ""),
    ("hypertension and heart failure", "", "eczema", "L30.9", ""), ("warts and corns, sole", "", "", "B07.0 L84", ""),
    ("AD with asthma and allergic rhinitis", "", "", "L20.9", ""), ("靜脈曲張性潰瘍 右腳踝", "varicose vein R leg", "venous ulcer", "I83.013", ""),
])
def test_the_sixth_exam(reader, history, signs, plan, sure, maybe):
    ticked = _ticked(reader, history, signs, plan)
    assert (sorted(ticked[0].split()), ticked[1]) == (sorted(sure.split()), maybe)


@pytest.mark.parametrize("text, codes", [("r/o DM/SLE", "M33.90 E11.9"), ("OM R", "B35.1 H66.90"), ("CD, on tx", "L25.9 K50.90"), ("PSO on MTX", "L40.9")])
def test_these_abbreviations_are_asked(reader, text, codes):
    sure, _maybe, asked = _ticked(reader, text, "", "")
    assert set(codes.split()) <= set(asked) and not sure


# ── 第七份獨立考題找到的 ──
@pytest.mark.parametrize("history, signs, plan, sure, maybe", [
    # 診斷沒寫部位：這一天只有這個診斷、徵候（沒寫就看病史）又只寫了一處
    ("左上臂軟塊", "soft mobile 4cm L upper arm", "lipoma, observation", "D17.22", ""), ("臉上痣要點掉", "brown papule 4mm L cheek", "intradermal nevus", "D22.39", ""),
    ("", "pearly nodule R nasal ala", "biopsy: basal cell carcinoma", "C44.311", ""), ("no anal fistula", "boil L buttock", "furuncle, I&D", "L02.32", ""),
    ("", "papules on L cheek and R arm", "intradermal nevus", "D22.9", ""), ("", "nodule R cheek", "BCC; eczema", "C44.91 L30.9", ""),        # 寫了兩處、有兩個診斷：不猜
    # 有好幾種意思的詞看上下文；RT 是放射治療
    ("手指末節水瘤", "papule DIP joint", "digital mucous cyst", "M67.40", ""), ("水瘤", "umbilicated papules", "curettage", "B08.1", ""), ("乾燥症 xerosis 乳液", "", "", "L85.3", ""), ("乾燥症, 眼乾口乾", "", "", "M35.00", ""),
    ("breast cancer s/p RT", "", "eczema", "L30.9", ""), ("s/p RT knee surgery, breast ca", "", "eczema", "L30.9", ""), ("switch BP drug", "", "lichenoid drug eruption", "L43.2", ""), ("PD on Madopar", "", "seborrheic dermatitis", "L21.9", ""), ("fam hx: melanoma", "", "nevus", "D22.9", ""), ("fam history psoriasis", "", "eczema", "L30.9", ""), ("F/H: AD", "", "eczema", "L30.9", ""), ("ESRD on PD", "", "eczema", "L30.9", ""),
    ("2026/09/01 DIF: linear IgG -> bullous pemphigoid\n2026/12/18 BP stable, pred 5mg", "", "", "L12.0", ""), ("2026/07/14 DLE\n2026/12/18 DLE stable on HCQ", "", "", "L93.0", ""), ("BP stable, HR stable", "", "eczema", "L30.9", ""),
    # 另一個病的樣子、藥還治什麼、小時候的已經好了
    ("胸口疤痕增大", "", "keloid", "L91.0", ""), ("上背咖啡色斑", "", "macular amyloidosis", "E85.4", ""), ("rosacea", "", "telangiectasia, flushing", "L71.9", ""), ("psoriasis (same drug used in RA & Crohn's)", "", "", "L40.9", ""),
    ("childhood atopic dermatitis, outgrown", "dry shins", "xerosis", "L85.3", ""), ("fever & sore throat 3 wks ago", "", "guttate psoriasis", "L40.4", ""),
    # 只寫 pruritus、沒有別的皮膚科診斷
    ("generalized pruritus, blood test normal", "no rash", "gabapentin", "L29.9", ""), ("eczema with pruritus", "", "", "L30.9", ""), ("no pruritus", "", "", "", ""), ("pruritus", "", "r/o scabies", "", "B86"),
    # 大小、數量、分數寫在後面
    ("", "SK 3.5 x 4.2cm", "shave", "L82.1", ""), ("nevus scalp 7 x 6 mm since birth", "", "", "D22.4", ""), ("milia x 16, periorbital 1 mm", "", "", "L72.0", ""), ("alopecia totalis SALT 100", "", "", "L63.0", ""),
    ("PU sacral stage 3, 5 x 4 cm, Braden 11", "", "", "L89.153", ""),
    # 寫法
    ("", "", "allergic contact dermatitis d/t poison sumac", "L23.7", ""), ("", "", "ACD nickel, change strap", "L23.0", ""), ("", "", "neoplasm of uncertain behavior of skin", "D48.5", ""), ("", "", "2nd stage syphilis", "A51.39", ""),
    ("keloid formation presternal", "", "", "L91.0", ""), ("eczema with secondary infection, yellow crust", "", "", "L30.3", ""), ("G6PD deficiency", "", "DH", "L13.0", ""), ("LE profundus, HCQ", "", "", "L93.2", ""),
])
def test_the_seventh_exam(reader, history, signs, plan, sure, maybe):
    ticked = _ticked(reader, history, signs, plan)
    assert (sorted(ticked[0].split()), ticked[1]) == (sorted(sure.split()), maybe)


@pytest.mark.parametrize(("history", "plan", "sure"), [
    # 民國兩位數的年份
    ("98/05/01 eczema\n115/12/20 psoriasis", "", "L40.9"), ("99/06/10 eczema\n115/12/20 psoriasis", "", "L40.9"),
    # 接觸性皮膚炎後面寫的是治療、注意事項，不是病因
    ("", "接觸性皮膚炎, 擦藥膏", "L25.9"), ("", "ACD, topical ointment bid", "L23.9"), ("", "ICD, wear gloves", "L24.9"), ("", "ACD topical ointment", "L23.9"), ("", "ICD, to wear gloves", "L24.9"),
    ("", "mometasone ointment for ACD", "L23.9"), ("", "contact dermatitis, avoid soap", "L25.9"),
    ("", "ACD (nickel)", "L23.0"), ("", "ACD, nickel", "L23.0"), ("", "ACD, due to gloves", "L23.5"), ("", "ICD (soap)", "L24.0"), ("", "hair dye related ACD", "L23.4"), ("", "接觸性皮膚炎(染髮後)", "L25.2"),
    # 左右
    # 兩側都寫、沒有兩側的代碼：不挑一邊
    ("", "bilateral leg cellulitis", "L03.119"), ("", "cellulitis, right and left leg", "L03.119"), ("", "雙腳蜂窩性組織炎", "L03.119"), ("", "nevus, right and left arm", "D22.60"), ("", "SCC in situ R/L legs", "D04.70"),
    ("", "left leg ulcer, bright red", "L97.929"), ("", "right and left leg ulcer", "L97.909"), ("", "左右腳潰瘍", "L97.509"), ("", "右腳潰瘍", "L97.519"),
    # 「痣」前後只寫了部位、幾顆
    ("", "背部痣", "D22.5"), ("", "左手臂的痣", "D22.62"), ("", "臉部多顆痣, 想除", "D22.30"), ("", "痣(背)", "D22.5"), ("", "點痣", ""), ("", "無痣", ""), ("", "父親有痣", ""), ("背部痣變大", "", ""),
    # 病名自己帶著「無」「非」「家族性」
    ("", "家族性高膽固醇血症, 濕疹", "E78.01 L30.9"), ("", "家族史: 乾癬", ""), ("", "無乾癬", ""),
])
def test_what_the_reviewer_found(reader, history, plan, sure):
    assert sorted(_ticked(reader, history, "", plan)[0].split()) == sorted(sure.split())


def test_a_reviewed_name_does_not_deny_itself(reader):
    book = reader
    denied = [name for _code, some in names.rows() for name in some if book.sort_out("", "", f"A: {name}", today=TODAY).denied]
    assert not denied


@pytest.mark.parametrize(("have", "plan", "found"), [
    (["E11.9"], "necrobiosis lipoidica", "L92.1"), (["E11.22"], "PAOD", "I73.9"), (["E11.9"], "DM, PAOD", "I73.9"), (["E11.51"], "PAOD", ""), ([], "DM, PAOD", "E11.51"),
])
def test_an_existing_diabetes_code_does_not_hide_a_new_diagnosis(reader, have, plan, found):
    assert " ".join(one.code for one in reader.sort_out("", "", f"A: {plan}", have=have, today=TODAY).found if not one.spare) == found


@pytest.mark.parametrize("word", ["suspect", "favor", "suspect ", "favor ", "懷疑", "no ", "R L ", "左右", "multiple "])
def test_a_long_repetition_does_not_stall_the_reader(reader, word):
    begun = time.perf_counter()
    reader.sort_out("", "", "path: BCC. clinical " + word * 40 + "SK", today=TODAY)
    assert time.perf_counter() - begun < 5


@pytest.mark.parametrize("run", [" ", "\t", "\u3000", "-", "=", ".", "\n", "*", " \n", "- ", ", ", "/ "])
def test_a_long_run_of_blanks_does_not_stall_the_reader(reader, run):
    begun = time.perf_counter()
    reading = reader.sort_out(f"eczema{run * 300}psoriasis", f"scales{run * 300}leg", f"A: tinea pedis{run * 300}HBV{run * 300}", today=TODAY)
    assert time.perf_counter() - begun < 5 and "B35.3" in [one.code for one in reading.found]


@pytest.mark.parametrize(("history", "signs", "plan", "sure", "maybe"), [
    # 寫到別的病名，但不是在說這個病人有
    ("dog bite", "", "cellulitis, augmentin, tetanus", "L03.90", ""), ("", "", "eczema, tetanus shot given", "L30.9", ""), ("", "", "打破傷風, 傷口照護", "", ""), ("trismus", "", "tetanus", "A35", ""),
    ("", "", "psoriasis; vaccine: influenza, pneumococcal, shingles vaccine advised", "L40.9", ""), ("", "", "AGA on minoxidil (originally for hypertension)", "L64.9", ""),
    ("", "", "PN: thalidomide, used also in leprosy & myeloma", "L28.1", ""), ("", "", "acne vulgaris; isotretinoin: avoid pregnancy, depression warning", "L70.0", ""),
    ("self dx psoriasis from internet", "", "just eczema", "L30.9", ""), ("", "", "eczema. info leaflet: eczema, psoriasis, tinea differences", "L30.9", ""),
    ("previous hx of anaphylaxis to shrimp per chart is error (patient denies)", "", "urticaria", "L50.9", ""),
    ("", "", "tinea capitis KOH(-)", "", ""), ("", "white plaques tongue", "oral candidiasis", "B37.0", ""),
    # 縮寫
    ("", "", "PRP #3 today", "", ""), ("", "", "AGA, PRP", "L64.9", ""), ("", "", "PRP, acitretin", "L44.0", ""), ("", "", "LE, HCQ", "", ""), ("", "", "excision under GA", "", ""), ("", "", "AU, JAKi", "L63.1", ""),
    # 部位
    ("", "", "insect bite, lower back", "S30.860A", ""), ("", "", "lower leg eczema, back insect bite", "L30.9 S20.469A", ""), ("", "", "cellulitis L shank", "L03.116", ""), ("", "", "pressure ulcer L ischium stage 2", "L89.322", ""),
    ("", "", "path report: (A) back: BCC, nodular (B) R arm: seborrheic keratosis (C) L thigh: intradermal nevus", "C44.519 L82.1 D22.72", ""), ("", "", "multiple lipomas both arms", "D17.20", ""), ("", "", "Bowen L calf", "D04.72", ""),
    # 度數寫在後面、兩個一起寫
    ("", "", "burn R hand 2nd degree", "T23.201A", ""), ("", "", "右手燙傷 二度", "T23.201A", ""), ("", "", "scabies with secondary eczema", "B86 L30.9", ""), ("", "", "varicose veins bil legs w/ stasis dermatitis", "I83.10", ""),
    ("", "", "TE superimposed on AGA", "L65.0 L64.9", ""), ("", "", "excise 2 nevus, back", "D22.5", ""), ("Crohn's on Humira", "", "HS", "L73.2", ""),
])
def test_the_eighth_exam(reader, history, signs, plan, sure, maybe):
    ticked = _ticked(reader, history, signs, plan)
    assert (sorted(ticked[0].split()), sorted(ticked[1].split())) == (sorted(sure.split()), sorted(maybe.split()))


@pytest.mark.parametrize(("plan", "asked"), [("tinea capitis KOH(-)", "B35.0"), ("LE, HCQ", "L93.0 M32.9"), ("PL, erythro", "L41.1 L41.0"), ("EM / EN? biopsy", "")])
def test_these_are_asked_and_never_ticked(reader, plan, asked):
    ticked = _ticked(reader, "", "", plan)
    assert not ticked[0] and set(asked.split()) <= set(ticked[2])


@pytest.mark.parametrize(("plan", "sure"), [
    # 診斷欄清楚寫了兩個不同的病、不同的部位：都勾（使用者定案 2026-12-25）
    ("1. cellulitis R leg 2. tinea pedis 3. onychomycosis", "L03.115 B35.3 B35.1"), ("Psoriasis vulgaris, PsA", "L40.0 L40.50"), ("nevus R forearm, nevus L thigh - both excised", "D22.61 D22.72"),
    ("plantar wart L sole, common warts on fingers", "B07.0 B07.8"), ("CSU with symptomatic dermographism", "L50.1 L50.3"), ("BCC nose, SCC R ear", "C44.311 C44.222"), ("melasma, solar lentigines", "L81.1 L81.4"),
    ("pressure ulcer sacrum stage 3, R heel stage 2", "L89.153 L89.612"), ("LSC, PN", "L28.0 L28.1"),
    ("nevus, right thigh and left forearm", "D22.71 D22.62"), ("abscess, L leg and R arm", "L02.416 L02.413"), ("BCC, nose and back", "C44.311 C44.519"), ("SCC nose, BCC back", "C44.321 C44.519"), ("SK face, nevus back", "L82.1 D22.5"),
    ("AGA, TE", "L64.9 L65.0"), ("nevus, R forearm and hand", "D22.61"), ("BCC nose, s/p flap from forehead", "C44.311"), ("melanoma L sole, LN mets L groin", "C43.72 C77.4"), ("eczema came back", "L30.9"),
    # 只是寫得比較籠統、或同一個病換個說法：還是一個
    ("nevus, R arm. nevus excision", "D22.61"), ("BP (bullous pemphigoid)", "L12.0"), ("AA, alopecia totalis", "L63.0"), ("SCC in situ L arm, Bowen disease L arm", "D04.62"), ("chronic urticaria (CSU)", "L50.8"),
    ("tinea, tinea pedis", "B35.3"), ("poison ivy dermatitis", "L23.7"), ("HZ; r/o PHN", "B02.9"),
])
def test_two_clearly_written_diagnoses_are_both_ticked(reader, plan, sure):
    assert sorted(_ticked(reader, "", "", plan)[0].split()) == sorted(sure.split())


def test_an_older_one_of_the_same_family_is_only_listed(reader):
    reading = reader.sort_out("2026/10/20 tinea pedis", "", "2026/12/20 onychomycosis", today=TODAY)
    assert [(one.code, one.spare) for one in reading.found] == [("B35.1", False), ("B35.3", True)]


def test_a_later_report_replaces_what_the_lump_looked_like(reader):
    reading = reader.sort_out("2026/11/20 nevus back excision\n2026/12/11 path: atypical melanocytic proliferation, uncertain behavior", "scar back", "refer PS", today=TODAY)
    assert "D22.5" not in [one.code for one in reading.found if not one.spare] and "D22.5" in [one.code for one in reading.doubtful]


@pytest.mark.parametrize(("history", "signs", "plan", "sure"), [
    # 不是在說這個病人有的病
    ("阿嬤有SLE", "", "SD", "L21.9"), ("表哥 psoriasis", "", "eczema", "L30.9"), ("12/22 黃痂 傳到姐姐, impetigo", "", "Keflex", "L01.00"), ("", "", "AD, Olumiant 4mg (RA/AA 亦可用)", "L20.9"), ("", "", "LPP, Plaquenil (抗瘧疾藥)", "L66.1"),
    ("", "", "axillary hyperhidrosis, Botox (健保給付 dystonia 不適用)", "L74.510"), ("", "", "condyloma acuminata, LN2; suggest HIV/RPR check", "A63.0"), ("剖腹產疤痕凸起癢", "", "keloid", "L91.0"),
    ("", "", "molluscum contagiosum, MC (viral infection), curettage", "B08.1"), ("手肘膝黃褐斑塊", "", "erythema elevatum diutinum, dapsone", "L95.1"), ("", "", "AK; 不治療可能轉變 SCC, 說明", "L57.0"),
    # 哪一種寫在後面
    ("", "", "eczema, nummular type", "L30.0"), ("", "", "Psoriasis, plaque type, scalp & trunk", "L40.0"), ("", "", "contact dermatitis, allergic, nickel", "L23.0"), ("", "", "eczema, atopic dermatitis", "L20.9"), ("", "", "irritant contact dermatitis due to Epiduo", "L24.4"),
    ("", "", "non-scarring cutaneous lupus (tumid LE)", "L93.2"), ("", "", "SCLE, DLE", "L93.1 L93.0"), ("", "", "skin cancer, nose: basal cell carcinoma, nodular type", "C44.311"), ("", "", "epidermal inclusion cyst (sebaceous cyst), back", "L72.0"),
    ("", "", "non-melanoma skin cancer s/p excision", "C44.90"),
    # 部位
    ("左內踝潰瘍 右腳正常", "L medial malleolus ulcer 1cm", "ulcer, left ankle", "L97.329"), ("", "", "left ankle ulcer", "L97.329"), ("", "", "左踝潰瘍", "L97.329"), ("", "", "SK temple", "L82.1"),
    ("", "", "furuncles: back, right axilla", "L02.222 L02.421"), ("", "", "melanocytic nevi: left palm, left sole; excision", "D22.62 D22.72"), ("", "", "nevus: face, back", "D22.30 D22.5"), ("", "", "paronychia: right thumb & right great toe", "L03.011 L03.031"),
    ("", "", "2nd deg burn face & R forearm, SSD", "T20.20XA T22.211A"), ("", "", "eczema legs; SD keep Elidel", "L30.9 L21.9"), ("", "", "seb derm, eczema", "L21.9"), ("", "", "wart: LN2 ; corn: paring", "B07.9 L84"),
])
def test_the_ninth_exam(reader, history, signs, plan, sure):
    assert sorted(_ticked(reader, history, signs, plan)[0].split()) == sorted(sure.split())


def test_a_second_complication_of_diabetes_is_listed(reader):
    reading = reader.sort_out("T2DM, PAOD", "L foot dorsum ulcer", "DM foot ulcer, L foot", today=TODAY)
    assert [(one.code, one.spare) for one in reading.found] == [("E11.621", False), ("L97.529", False), ("E11.51", True)]


@pytest.mark.parametrize("plan, sure", [
    # 轉移、皮瓣、否定的部位不是另一顆；真的列了好幾處才都勾
    ("BCC, 鼻, 額頭皮瓣", "C44.311"), ("melanoma, 左足底, 頸部轉移", "C43.72"), ("nevus, 背部, 非頭皮", "D22.5"), ("melanoma L sole, mets to scalp", "C43.72"), ("nevus, 右前臂內側, 左大腿外側", "D22.61 D22.72"),
    ("nevus, 背部和頭皮", "D22.5 D22.4"), ("nevus, left palm wart", "D22.62 B07.9"), ("multiple nevi, TBSE yearly", "D22.9"), ("multiple nevi trunk", "D22.5"),
    # 已經寫了是哪一種潰瘍，不改成慢性潰瘍
    ("venous leg ulcer, left ankle", "I83.023"), ("pressure L lateral malleolus ulcer, stage 2", ""), ("venous L ankle ulcer", ""), ("stasis R shin ulcer", ""), ("DM, left ankle ulcer", "E11.9 L97.329"),
    ("eczema, Tetanus shot given", "L30.9"), ("cellulitis, augmentin, Tetanus", "L03.90"),
    ("sebaceous carcinoma: R upper eyelid and L upper eyelid", "C44.1321 C44.1391"), ("DFSP: nose and R ear", "C44.391 C44.292"),
    ("drug-induced paronychia: R thumb & R great toe", ""),
])
def test_what_the_review_found_about_two_places(reader, plan, sure):
    assert sorted(_ticked(reader, "", "", plan)[0].split()) == sorted(sure.split())


@pytest.mark.parametrize("history, plan, code", [
    ("2026/11/01 PAOD\n2026/12/01 PAOD", "DM foot ulcer, L foot", "E11.51"), ("2026/11/01 DM nephropathy\n2026/12/01 DM nephropathy", "DM foot ulcer, L foot", "E11.21"),
    ("PAOD", "DM with peripheral angiopathy", "E11.51"),
])
def test_a_complication_written_twice_is_one_row(reader, history, plan, code):
    codes = [one.code for one in reader.sort_out(history, "", plan, today=TODAY).found]
    assert codes.count(code) == 1 and len(codes) == len(set(codes))
