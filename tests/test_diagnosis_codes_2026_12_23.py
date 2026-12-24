"""診斷碼快查：官方資料、分類與俗名、部位、搜尋、常用紀錄與畫面。"""
import subprocess
import sys
import tkinter as tk
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from cmuh_common import program_launcher
from dxcodes import body_map, catalog, general, sites, specialty, usage, words
from dxcodes.book import Book, only_old, visit
from dxcodes.search import Search
from dxcodes.usage import HALF_LIFE, Usage

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def book():
    return Book()


@pytest.fixture(scope="module")
def search(book):
    return Search(book)


# ── 官方資料 ──
def test_the_whole_official_book_is_there(book):
    from dxcodes import packed
    assert sum(not code.startswith("~") for code in book.codes) == packed.COUNT == 73681
    assert book.codes == sorted(set(book.codes))
    assert all(book.chinese) and all(book.english)
    assert not any("?" in name for name in book.chinese)            # 官方檔缺字的「瘻管」已補回
    assert not any("\uf900" <= c <= "\ufaff" for name in book.chinese for c in name)      # 長得一樣但搜不到的字


@pytest.mark.parametrize("code, chinese, english, old", [
    ("L40.0", "尋常性乾癬", "Psoriasis vulgaris", [("696.1", False)]),
    ("B35.3", "足癬", "Tinea pedis", [("110.4", True)]),
    ("L21.9", "脂漏性皮膚炎", "Seborrheic dermatitis, unspecified", [("690.10", True), ("706.3", False)]),
    ("I10", "本態性(原發性)高血壓", "Essential (primary) hypertension", None),
])
def test_known_codes(book, code, chinese, english, old):
    n = book.row[code]
    assert (book.chinese[n], book.english[n]) == (chinese, english)
    if old is not None:
        assert [(o.code, o.same) for o in book.old(n)] == old


# ── 分類、常用、俗名 ──
def _exists(book, name):
    return name[1:] in catalog.GROUP if name.startswith("@") else name in book.row


def test_every_code_written_by_hand_is_an_official_one(book):
    sections = [section for _chapter, sections in catalog.CHAPTERS for section in sections]
    first = [name for section in sections for name in section.first.split()]
    assert [name for name in (*catalog.COMMON, *first) if not _exists(book, name)] == []
    prefixes = " ".join((*(section.rest for section in sections), *catalog.ALIASES)).split()
    assert [prefix for prefix in prefixes if not list(book.under(prefix))] == []
    assert len(set(catalog.COMMON)) == len(catalog.COMMON)


def test_every_skin_code_can_be_reached_from_the_categories(book):
    """L 章的每個代碼都在某一類裡，不會只有搜尋才找得到。"""
    rest = " ".join(section.rest for _chapter, sections in catalog.CHAPTERS for section in sections)
    reached = set(book.under(rest))
    assert [code for n, code in enumerate(book.codes) if code.startswith("L") and n not in reached] == []


def test_every_site_diagnosis_has_codes_and_is_listed(book):
    listed = " ".join(section.first for _chapter, sections in catalog.CHAPTERS for section in sections).split()
    for group in catalog.GROUPS:
        assert len(book.members[group.key]) > 5, group.name
        assert "@" + group.key in listed, group.name
        assert any(visit(book.codes[n]) == "D" for n in book.members[group.key]) is group.visits, group.name


# ── 部位 ──
@pytest.mark.parametrize("english, expected", [
    ("Basal cell carcinoma of skin of nose", {"nose"}),
    ("Cellulitis of right toe", {"toe_r"}),
    ("Abrasion of left hand, initial encounter", {"hand_l"}),
    ("Pressure ulcer of sacral region, stage 2", {"back"}),
    ("Laceration without foreign body of right index finger without damage to nail, initial encounter", {"finger_r"}),
    ("Burn of first degree of right ear [any part, except ear drum], initial encounter", {"ear_r"}),
    ("Burn of second degree of multiple sites of left lower limb, except ankle and foot, initial encounter",
     {"hip_l", "thigh_l", "knee_l", "lowerleg_l", "toe_l"}),
    ("Cellulitis of unspecified toe", set()),
    ("Psoriasis vulgaris", set()),
])
def test_sites_are_read_from_the_official_name(english, expected):
    mask = sites.from_english(english)
    assert {region for region in sites.REGIONS if mask & sites.bit(region)} == expected


def test_left_and_right_are_never_mixed_up(book):
    """寫右側的代碼不會出現在左邊，反過來也是。"""
    left = sum(sites.bit(region) for region in sites.REGIONS if region.endswith("_l"))
    right = sum(sites.bit(region) for region in sites.REGIONS if region.endswith("_r"))
    for rows in book.members.values():
        for n in rows:
            english = f" {book.english[n].lower()} "
            if " right " in english and " left " not in english:
                assert not book.sites[n] & left, book.codes[n]
            if " left " in english and " right " not in english:
                assert not book.sites[n] & right, book.codes[n]


def test_the_picture_has_every_region_once():
    names = [name for name, _radius, _points in body_map._shapes()]
    assert sorted(names) == sorted(sites.REGIONS)
    points = {name: points for name, _radius, points in body_map._shapes()}
    assert max(points["foot_r"][::2]) < min(points["foot_l"][::2])          # 圖的左邊是病人的右邊


# ── 搜尋 ──
@pytest.mark.parametrize("query, expected", [
    ("L40.0", "L40.0"), ("l400", "L40.0"), ("Ｌ４０．０", "L40.0"),
    ("香港腳", "B35.3"), ("灰指甲", "B35.1"), ("皮蛇", "B02.9"), ("帶狀皰疹", "B02.9"), ("帶狀疱疹", "B02.9"), ("帶狀庖疹", "B02.9"),
    ("溼疹", "L30.9"), ("濕疹", "L30.9"), ("異位性皮膚炎", "L20.9"), ("AD", "L20.9"), ("自發性蕁麻疹", "L50.1"), ("青春痘", "L70.0"),
    ("牛皮癬", "L40.0"), ("粉瘤", "L72.0"), ("手汗", "L74.512"), ("狐臭", "L75.0"), ("鬼剃頭", "L63.9"), ("蟹足腫", "L91.0"),
    ("psori", "L40.0"), ("athlete's foot", "B35.3"), ("hand foot mouth", "B08.4"), ("SJS", "L51.1"),
    ("bcc", "@a"), ("痣", "@h"), ("蜂窩性組織炎", "@k"), ("褥瘡", "@o"),
    ("bcc 鼻", "C44.311"), ("BCC鼻子", "C44.311"), ("鼻子 痣", "D22.39"), ("右腳蜂窩性組織炎", "L03.115"), ("蜂窩 右腳", "L03.115"),
    ("右手擦傷", "S60.511A"), ("左手肘 擦傷", "S50.312A"), ("狗咬 右小腿", "S81.851A"), ("褥瘡 薦骨", "L89.150"), ("甲溝炎 右手", "L03.011"),
    ("高血壓", "I10"), ("糖尿病", "E11.9"), ("肺炎", "J18.9"), ("696.3", "L42"), ("6963", "L42"),
])
def test_the_first_result_is_the_one_wanted(search, query, expected):
    assert search.find(query).items[0] == expected


def test_an_icd9_code_finds_everything_that_maps_to_it(book, search):
    found = search.find("696.1").items
    assert set(found) == {code for n, code in enumerate(book.codes) if "696.1" in [old.code for old in book.old(n)]}


@pytest.mark.parametrize("query, expected, said", [
    ("psoriais", "L40.9", "psoriasis"), ("蕁麻診", "L50.9", "蕁麻疹"),          # 打錯字
    ("香港腳 右腳", "B35.3", "香港腳"),                                          # 這個診斷不分部位
])
def test_when_nothing_matches_it_loosens_and_says_so(search, query, expected, said):
    found = search.find(query)
    assert found.items[0] == expected
    assert f"「{said}」" in found.note


@pytest.mark.parametrize("query", ["", "   ", "。", "xyzzyq", "(", "[a", "\\", "|", "||", "0", "L", "a" * 300, "右", "右腳"])
def test_odd_input_never_fails(search, query):
    search.find(query)


def test_results_say_which_popular_name_was_used(search):
    assert search.known_as("B35.3", "香港腳") == "香港腳"
    assert search.known_as("@a", "bcc") == "BCC"
    assert search.known_as("B35.3", "足癬") == search.known_as("L40.0", "psoriasis") == ""


def test_injury_codes_show_the_first_visit_unless_asked(search):
    assert all(visit(code) == "A" for code in search.find("右手 擦傷").items)
    assert all(visit(code) == "S" for code in search.find("右手 擦傷", "S").items)
    assert search.find("S60.511D").items == ["S60.511D"]                       # 打完整代碼就給那個
    assert search.find("右手 擦傷").visits == "ADS" and search.find("乾癬").visits == ""


def test_often_used_codes_move_up_but_not_above_a_better_match(book):
    often = Search(book, lambda name: 9.0 if name == "L40.4" else 0.0)
    assert often.find("psoriasis").items[0] == "L40.4"
    assert often.find("尋常性乾癬").items[0] == "L40.0"


def test_every_alias_finds_its_own_code(book, search):
    """每一個俗名和縮寫真的搜得到。"""
    for prefixes, names in catalog.ALIASES.items():
        rows = {book.codes[n] for n in book.under(prefixes)}
        rows |= {"@" + book.groups[n] for n in book.under(prefixes) if book.groups[n]}
        for name in names.split("、"):
            assert rows & set(search.find(name, "", limit=9999).items), name
    for group in catalog.GROUPS:
        for name in filter(None, (group.name, *group.aliases.split("、"))):
            found = search.find(name, "", limit=9999).items
            assert "@" + group.key in found or {book.codes[n] for n in book.members[group.key]} & set(found), name


def test_words_are_written_one_way():
    assert words.clean("帶狀皰疹") == words.clean("帶狀疱疹")
    assert list(words.tokens("BCC鼻子 L40.0.")) == ["bcc", "鼻子", "l40.0"]


# ── 常用紀錄 ──
def test_usage_is_remembered_and_fades(tmp_path):
    path = str(tmp_path / "dx.json")
    first = Usage(path, lambda: date(2026, 1, 1))
    for name in ("L40.0", "L40.0", "L20.9"):
        first.add(name)
    assert first.toggle_pin("B35.3") is True
    later = Usage(path, lambda: date.fromordinal(date(2026, 1, 1).toordinal() + HALF_LIFE))
    assert later.pinned == ["B35.3"]
    assert later.score("L40.0") == pytest.approx(1.0)
    later.add("L20.9")
    assert later.most_used(5) == ["L20.9", "L40.0"]
    assert later.toggle_pin("B35.3") is False


@pytest.mark.parametrize("text", ["", "[]", '{"used": 3, "pinned": "x"}', '{"used": {"L40.0": ["a", 1], "L20.9": []}}', "壞掉"])
def test_a_damaged_usage_file_is_ignored(tmp_path, text):
    path = tmp_path / "dx.json"
    path.write_text(text, encoding="utf-8")
    usage = Usage(str(path))
    assert usage.pinned == [] and usage.most_used(5) == []


# ── 畫面 ──
@pytest.fixture
def window(tk_root, tmp_path, book):
    from dxcodes.window import DiagnosisWindow
    root = tk.Toplevel(tk_root)
    copied = []
    view = DiagnosisWindow(root, Usage(str(tmp_path / "dx.json")), lambda text: copied.append(text) or True, lambda: book)
    view.copied = copied
    for _ in range(200):
        if view.book is not None:
            break
        root.after(10)
        root.update()
    assert view.book is not None
    yield view


def _names(view):
    return [line.name for line in view.list.lines if line.name]


def test_the_first_page_is_the_common_diagnoses(window):
    assert _names(window) == list(catalog.COMMON)


def test_opening_a_group_shows_only_what_was_searched_for(window):
    window.query.set("corrosion of second degree")
    window._refresh()
    name = next(name for name in _names(window) if name in window._only)
    window._open(name)
    book, shown = window.book, _names(window)
    assert shown and all("second degree" in book.english[book.row[code]].lower() for code in shown)


def test_type_and_press_enter(window):
    window.query.set("香港腳")
    window._open(window.list.current)
    window._copy_old()
    assert window.copied == ["B35.3", "110.4"]
    window._clear()
    assert _names(window)[0] == "B35.3"                     # 用過的排在第一頁最前面


def test_several_icd9_codes_are_left_to_the_user(window):
    window.query.set("L21.9")
    window._copy_old()
    assert window.copied == [] and "2 個 ICD-9" in window.status.cget("text")


def test_pick_the_site_on_the_picture(window):
    window.query.set("bcc")
    assert window.list.current == "@a"
    window.map._click("genital")                            # 沒有代碼的部位點了沒有反應
    assert _names(window) == ["@a"]
    window.map._click("nose")
    assert _names(window) == ["C44.311"]
    window.map._click("nose")                               # 再點一次是取消
    assert len(_names(window)) > 20
    window._to_list()
    assert _names(window) == ["@a"]


def test_every_category_opens(window):
    for chapter, sections in catalog.CHAPTERS:
        for place in (chapter, *(f"{chapter}/{section.name}" for section in sections)):
            window.side.pick(place)
            assert _names(window), place


def _inside(window):
    """看得到的次分類。"""
    return [str(row.cget("text")) for _head, inside in window.side._chapters.values() if inside.winfo_manager()
            for row in inside.winfo_children()[1].winfo_children()]


def test_a_category_opens_and_closes_with_the_same_click(window):
    head = window.side._chapters["毛髮指甲汗腺"][0]
    head.invoke()
    names = _names(window)
    assert _inside(window) == ["掉髮與毛髮", "指甲", "汗腺"] and str(head.cget("style")).startswith("Open")
    window.list.pick(names[3])
    head.invoke()
    assert _inside(window) == [] and str(head.cget("style")).startswith("Shut")
    assert _names(window) == names and window.list.current == names[3]      # 只是收合，清單不動
    head.invoke()
    assert _inside(window)
    window.side.pick("毛髮指甲汗腺/指甲")
    head.invoke()                                           # 在次分類時點大分類：收起來，列整類
    assert _inside(window) == [] and _names(window) == names
    window.side.pick("感染")
    window.side.pick("腫瘤")
    assert _inside(window) == [section.name for section in dict(catalog.CHAPTERS)["腫瘤"]]        # 一次只開一個


def test_a_category_is_shown_not_closed_when_coming_from_a_search(window):
    window.side.pick("感染")
    names = _names(window)
    window.query.set("乾癬")
    assert window.side.current.get() == ""
    window.side.pick("感染")
    assert _names(window) == names and _inside(window) and window.query.get() == ""
    window._open("@a")                                      # 部位圖也一樣
    window.side.pick("感染")
    assert _names(window) == names and _inside(window)
    window._clear()
    assert _inside(window) == [] and _names(window) == list(catalog.COMMON)


def test_every_section_of_the_longest_category_can_be_reached(window):
    root = window.window
    root.geometry("980x600")
    root.deiconify()
    root.update()
    window.side.pick("其他科別")
    root.update()
    head, inside = window.side._chapters["其他科別"]
    canvas = window.side._area._canvas
    assert abs(head.winfo_y() - canvas.canvasy(0)) < 3      # 打開的那一類捲到最上面
    canvas.yview_moveto(1)
    assert inside.winfo_y() + inside.winfo_height() <= canvas.canvasy(canvas.winfo_height()) + 2


# ── 縮寫科別 ──
def test_the_specialties_are_chosen_at_the_bottom_left_and_kept(window, tmp_path):
    picker = window.specialties
    assert picker.ticked == specialty.DEFAULT and picker.button.cget("text") == "通用、皮膚科" and not picker.is_open
    picker.button.invoke()
    assert picker.is_open
    window.query.set("AS")
    assert _names(window)[0] == "M45.9"
    ticks = {str(one.cget("text")): one for one in _all(picker.panel) if one.winfo_class() == "TCheckbutton"}
    assert tuple(ticks) == specialty.NAMES
    ticks["心臟血管"].invoke()
    assert _names(window)[0] == "I35.0" and picker.button.cget("text") == "皮膚科等 3 科"      # 勾了馬上換順序
    assert Usage(str(tmp_path / "dx.json")).specialties == ("通用", "皮膚科", "心臟血管")
    window._clear()                                         # Esc 先關面板，搜尋的字留著
    assert not picker.is_open and window.query.get() == "AS"
    window._usage.add("L40.0")                              # 記常用時不會把科別弄丟
    assert "心臟血管" in Usage(str(tmp_path / "dx.json")).specialties
    picker._reset()
    assert picker.ticked == specialty.DEFAULT and _names(window)[0] == "M45.9"


def test_clicking_elsewhere_closes_the_specialties(window):
    picker = window.specialties
    picker.toggle()
    picker._elsewhere(SimpleNamespace(widget=next(one for one in _all(picker.panel) if one.winfo_class() == "TCheckbutton")))
    assert picker.is_open
    picker._elsewhere(SimpleNamespace(widget=window.list._canvas))
    assert not picker.is_open


def test_specialties_that_cannot_be_saved_are_said(window, monkeypatch):
    monkeypatch.setattr(usage, "atomic_write_json", _refuse)
    window.specialties.ticks["眼科"].set(True)
    window.specialties._tell()
    assert "存不起來" in window.status.cget("text")


def _refuse(*_args):
    raise OSError


def _all(widget):
    return [one for child in widget.winfo_children() for one in (child, *_all(child))]


def test_specialties_chosen_before_they_moved_here_are_kept(tmp_path):
    path = str(tmp_path / "dx.json")
    assert Usage(path, older=["皮膚科", "眼科"]).specialties == ("皮膚科", "眼科")
    first = Usage(path)
    assert first.specialties == specialty.DEFAULT and first.set_specialties(())
    assert Usage(path, older=["眼科"]).specialties == ()    # 全部取消也算選過


def test_a_failed_copy_is_said_and_not_counted(window):
    window._to_clipboard = lambda _text: False
    window.query.set("香港腳")
    window._open("B35.3")
    assert "複製失敗" in window.status.cget("text")
    assert window._usage.score("B35.3") == 0


def test_pinning_keeps_the_place_in_the_list(window):
    window.query.set("乾癬")
    before = _names(window)
    window._pin(before[2])
    assert _names(window) == before and window.list.lines[2].pinned
    window._clear()
    assert _names(window)[0] == before[2]


# ── 啟動 ──
def test_it_is_started_from_this_version_of_the_program(monkeypatch):
    started = []
    monkeypatch.setattr(program_launcher, "launch_python_script", lambda path, **how: started.append((path, how)))
    assert program_launcher.launch_diagnosis_codes().ok
    assert Path(started[0][0]) == ROOT / "src" / "diagnosis_codes.py"

    def broken(_path, **_how):
        raise FileNotFoundError("x")
    monkeypatch.setattr(program_launcher, "launch_python_script", broken)
    assert program_launcher.launch_diagnosis_codes().failed


class _Clipboard:
    CF_UNICODETEXT = 13
    error = OSError

    def __init__(self, busy):
        self.busy, self.text, self.open = busy, "", False

    def OpenClipboard(self):
        self.busy -= 1
        if self.busy >= 0:
            raise OSError
        self.open = True

    def EmptyClipboard(self):
        assert self.open

    def SetClipboardText(self, text, kind):
        assert self.open and kind == self.CF_UNICODETEXT
        self.text = text

    def CloseClipboard(self):
        self.open = False


@pytest.mark.parametrize("busy, ok", [(0, True), (3, True), (99, False)])
def test_copying_waits_for_a_busy_clipboard(monkeypatch, busy, ok):
    import diagnosis_codes
    clipboard = _Clipboard(busy)
    monkeypatch.setitem(sys.modules, "win32clipboard", clipboard)
    monkeypatch.setattr(diagnosis_codes.time, "sleep", lambda _s: None)
    assert diagnosis_codes.copy_text("L40.0") is ok
    assert clipboard.text == ("L40.0" if ok else "") and not clipboard.open


def test_a_second_start_only_shows_the_first_window(monkeypatch):
    import diagnosis_codes
    from cmuh_common import logging_setup, single_instance
    shown = []
    monkeypatch.setattr(logging_setup, "setup_logging", lambda *_a: None)
    monkeypatch.setattr(single_instance, "acquire_single_instance", lambda *_a, **_k: single_instance.INSTANCE_ALREADY_RUNNING)
    monkeypatch.setattr(diagnosis_codes, "show_running_window", shown.append)
    monkeypatch.setattr(diagnosis_codes.tk, "Tk", lambda: pytest.fail("不可以再開一個視窗"))
    assert diagnosis_codes.main() == 0
    assert shown == ["診斷碼快查"]


def test_opening_the_program_does_not_load_the_book():
    """讀資料在背景做；匯入視窗時就讀會讓視窗晚出現。"""
    code = "import sys; sys.path.insert(0, 'src'); import dxcodes.window; print('dxcodes.packed' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.strip() == "False"


# ── 整本都查得到（不只皮膚科）──
@pytest.mark.parametrize("query, expected", [
    ("COPD", "J44.9"), ("乳癌", "C50.919"), ("breast cancer", "C50.919"), ("高血壓", "I10"), ("HTN", "I10"), ("DM", "E11.9"), ("高血脂", "E78.5"),
    ("洗腎", "N18.6"), ("ESRD", "N18.6"), ("UTI", "N39.0"), ("攝護腺肥大", "N40.0"), ("痛風", "M10.9"), ("癲癇", "G40.909"), ("敗血症", "A41.9"),
    ("第7/8胸椎半脫位之初期照護", "S23.142A"), ("Subluxation of T7/T8 thoracic vertebra, initial encounter", "S23.142A")])
def test_the_rest_of_medicine_is_found_by_its_usual_names(search, query, expected):
    assert search.find(query).items[0] == expected


def test_every_icd9_code_of_the_official_file_leads_somewhere(book, search):
    assert len(book._old_names) == 12784
    assert {old.code for n in range(len(book.codes)) for old in book.old(n)} == set(book._old_names)
    assert search.find("E850.0").items == ["~E850.0"]             # 官方沒有現行的 ICD-10
    assert "~V02.61" in search.find("V02.61").items


def test_codes_without_icd10_come_last_and_copy_their_icd9(book, search):
    found = search.find("B型肝炎 帶").items
    assert found and not found[0].startswith("~")
    assert only_old("~E850.0") == "E850.0" and only_old("L40.0") == ""


def test_the_name_of_a_category_lists_the_codes_below_it(book, search):
    for heading, below in (("第一型糖尿病，伴有眼部併發症", "E10.3"), ("Orchitis and epididymitis", "N45"), ("口及咽部之良性腫瘤", "D10")):
        found = search.find(heading)
        assert found.items and not found.note
        assert all(code.startswith(below) for code in found.items)


def test_an_unknown_abbreviation_is_not_turned_into_another_one(search):
    assert "zzqx" not in search.find("zzqx").note
    assert not search.find("zzqx").items
    assert search.find("acen").items == search.find("acne").items       # 前後顛倒的才修


def test_general_names_point_to_real_codes_and_do_not_count_as_skin(book):
    for prefixes in general.ALIASES:
        assert all(list(book.under(prefix)) for prefix in prefixes.split()), prefixes
    assert all(code in book.row for code in general.COMMON)
    assert not book.skin[book.row["J44.9"]]
