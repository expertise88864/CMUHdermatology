# -*- coding: utf-8 -*-
"""公開的疾病名稱資料 → `src/dxcodes/packed_more.py`：官方索引沒有的同義詞、中文說法和縮寫。

用法：python tools/diagnosis_codes/synonyms.py 資料夾
資料夾裡要有（括號是授權）：
  * doid.obo　　　　Disease Ontology（CC0）　　https://disease-ontology.org
  * mondo.obo　　　Mondo Disease Ontology（CC BY 4.0）　https://mondo.monarchinitiative.org
  * orphanet.xml　　Orphanet 罕見病名稱與 ICD-10 對照，原檔名 en_product1.xml（CC BY 4.0）　https://www.orphadata.com/alignments/
  * Thesaurus.txt　NCI Thesaurus（CC BY 4.0）　https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/
  * wikidata.tsv　　有 ICD-10-CM（P4229）的項目，欄位 ?d ?c ?l ?g（CC0）　https://query.wikidata.org
  * naer_medicine.csv、naer_pathology.csv　國家教育研究院學術名詞（政府資料開放授權條款第 1 版）　https://data.gov.tw/dataset/15460、15363
  * abbreviations.csv　Medical Abbreviation Meta-Inventory（CC BY 4.0）　https://github.com/lisavirginia/clinical-abbreviations
  * check.tsv　　　（可省略）只拿來核對、不收進來的清單：詞<Tab>代碼 代碼

原則（使用者 2026-12-23：最終都以健保署公布的為準，其他都只是補充）：
  * 健保署的代碼和名稱、官方索引、俗名表有的，一律照原來的；這裡的資料不能改，也不能加新的代碼。
  * 同一個病只要有一個名稱是官方的，其他說法就跟著用官方的代碼，不管來源自己對到哪裡。
  * 兩個獨立來源同意，或詞和官方名稱對得上：讀病歷可以用；只有一個來源：只給診斷碼快查；互相矛盾的不收。
  * 縮寫另外放：每一種意思都留著，讀病歷只用臨床上只有一種意思的。
"""
from __future__ import annotations

import csv
import ctypes
import re
import sys
import xml.etree.ElementTree as ElementTree
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
sys.path.insert(0, str(SRC))

import packing  # noqa: E402

from dxcodes import catalog, general, words  # noqa: E402
from dxcodes.book import Book, visit  # noqa: E402

_CODE = re.compile(r"ICD10CM:([A-Z]\d\w(?:\.\w+)?)(?![\w.\-])")
#: 讀病歷可以直接用的縮寫：逐一看過，在台灣的門診病歷裡只有一種意思。其餘的只在診斷碼快查列出來讓醫師選
_SURE = frozenset("ADHD AIDS AKI ALPS AML AOM ATN AVSD BPH CIDP CJD CLL CVID GDM GVHD HCC HLHS MERRF NASH NF1 NF2 NSCLC OSA PFO PTSD PUD SIADH SVT TIA TOA TTTS URI VHL VSD VWD PCOS "
                  "GERD MCTD MGUS CMML MDS DLBCL PMLE CTCL SJS TEN DRESS AGEP PRP LABD EBA DEB EBS TSC XP".split())
_CLINICAL = ("Vanderbilt", "Stetson", "Columbia", "Berman")          # 從真實病歷整理的縮寫來源；UMLS 那部分授權不同，不用
_COMMON_WORDS = frozenset("disease disorder syndrome type due with without unspecified other acute chronic primary secondary severe mild infection deficiency "
                          "in to by from at on an a type types form 1 2 3 4 i ii iii iv adult child childhood infantile juvenile idiopathic abnormal abnormality condition pathology problem multiple "
                          "autosomal recessive dominant congenital familial hereditary related associated linked multiple benign malignant tumor cancer".split())
#: 惡性腫瘤的代碼，名稱裡要真的說是惡性的；「卵巢腫瘤」不能當成卵巢癌
_MALIGNANT = re.compile(r"cancer|carcino|malignan|leuk[ae]*mi|lymphoma|sarcoma|myeloma|melanoma|blastoma|glioma|mycosis fungoides|sezary|metasta|paget|astrocytoma|mesothelioma|"
                        r"seminoma|chordoma|ependymoma|germinoma|histiocyt|macroglobulin|plasmacytoma|hodgkin|waldenstr|hypernephroma|hepatoma|bowen|chloroma|lymphoproliferative|"
                        r"癌|惡性|白血病|淋巴瘤|肉瘤|骨髓瘤|黑色素瘤|母細胞瘤|膠質瘤|膠瘤|轉移|何杰金|霍奇金|蕈狀")
_EXTRA = re.compile(r"\bwith (?:\w+ )?(?:bleeding|hemorrhage|perforation|obstruction|abscess|gangrene|complications?)|\bin (?:remission|relapse)", re.I)
_DISEASE_ZH = re.compile(r"[病症炎瘤癌疹癬瘡疣斑痣疽瘍癰瘻疝癱腫痛瘜]$|感染$|中毒$|衰竭$|梗塞$|出血$|畸形$|骨折$|息肉$|囊腫$|結石$|不全$|缺乏$|狹窄$|破裂$")


def _obo(path: Path) -> Iterator[dict]:
    term: dict | None = None
    with path.open(encoding="utf-8") as lines:
        for line in (*lines, "[End]"):
            line = line.rstrip("\n")
            if line.startswith("["):
                if term and "name" in term and "old" not in term:
                    yield term
                term = {"names": [], "short": [], "xref": []} if line == "[Term]" else None
            elif term is None:
                continue
            elif line.startswith("id: "):
                term["id"] = line[4:]
            elif line.startswith("name: "):
                term["name"] = line[6:]
                term["names"].append(line[6:])
            elif line.startswith("is_obsolete: true"):
                term["old"] = True
            elif found := re.match(r'synonym: "(.+?)" EXACT(.*)', line):
                term["short" if "OMO:0003012" in found[2] or "ABBREVIATION" in found[2] else "names"].append(found[1])
            elif line.startswith("xref: ") and "NarrowerThanSource" not in line and "BroaderThanSource" not in line:
                term["xref"].append(line[6:].split(" ")[0])


def _traditional(text: str) -> str:
    """簡體轉繁體（Windows 內建）；用來認出本來就是繁體的字。"""
    size = len(text)
    buffer = ctypes.create_unicode_buffer(size + 1)
    ctypes.windll.kernel32.LCMapStringEx("zh-TW", 0x04000000, text, size, buffer, size + 1, None, None, 0)
    return buffer.value


_ONE = re.compile(r"(?:itis|osis|oma|emia|iasis|pathy|rrhea|ism|derma|plasia|trophy|penia|plegia|litaxis)$|^(?:diabetes|hypertension|tuberculosi|psoriasi|influenza|pneumonia|dementia|glaucoma)")


class Collector:
    def __init__(self, folder: Path) -> None:
        self.folder, self.book = folder, Book()
        self.known = dict(self.book.by_term)
        for table in (general.MEANS, general.ALIASES, catalog.ALIASES):
            for names in table.values():
                self.known.update({words.bag(name): "" for name in names.split("、") if name.isascii() and words.bag(name) not in self.known})
        self._usual: dict[str, str] = {}
        named = self._named()
        self.known.update({bag: "" for bag in named if bag not in self.known})
        self._index = named | dict(self.book.by_term) | {words.bag(name): code for code, names in general.MEANS.items() for name in names.split("、")
                                                 if name.isascii() and code in self.book.row}
        self.votes: dict[str, dict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))    # 詞 → 代碼 → 哪幾個來源
        self.shown: dict[str, str] = {}
        self.chinese: dict[str, Counter[str]] = defaultdict(Counter)
        self.short: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        self._name_words: dict[str, set[str]] = defaultdict(set)
        for term, code in self.book.terms:
            self._name_words[code[:3]].update(words.key(term.split()).split())
        for code, english in zip(self.book.codes, self.book.english, strict=True):
            self._name_words[code[:3]].update(words.bag(english).split())

    def _named(self) -> dict[str, str]:
        """健保署公布的英文名稱、分類名稱（去掉「未明示」）→ 代碼。"""
        named: dict[str, str] = {}
        for code, english, _chinese in self.book.heading_names():
            if usual := self.usual(code):
                named.setdefault(words.bag(english), usual)
        for code, english in zip(self.book.codes, self.book.english, strict=True):
            if visit(code) in ("", "A"):
                named.setdefault(words.bag(re.sub(r",? unspecified$", "", english)), code)
        return named

    def usual(self, code: str) -> str:
        """分類代碼（L40）→ 沒寫細節時該用的那一個；查不到回空字串。"""
        if code not in self._usual:
            rows = [n for n in self.book.under(code) if visit(self.book.codes[n]) in ("", "A")]
            exact = [n for n in rows if self.book.codes[n] == code]
            english = self.book.english
            nine = [n for n in rows if self.book.codes[n].startswith(code[:3] + ".9")] if len(code) == 3 else []
            rows = exact or nine or [n for n in rows if "nspecified" in english[n]] or (rows if len(rows) == 1 else [])
            self._usual[code] = self.book.codes[min(rows, key=lambda n: (-english[n].count("nspecified"), len(english[n])))] if rows else ""
        return self._usual[code]

    def _plain(self, code: str, name: str) -> str:
        """來源給的是「有出血」「緩解中」這種，名稱卻沒有寫：改用同一種病沒有寫的那個。"""
        english = self.book.english
        extra = _EXTRA.search(english[self.book.row[code]])
        if not extra or any(words.root(part) in words.bag(name).split() for part in extra[0].lower().split() if part != "with"):
            return code
        rows = [n for n in self.book.under(code[:5]) if visit(self.book.codes[n]) in ("", "A") and not _EXTRA.search(english[n])]
        return self.book.codes[min(rows, key=lambda n: ("nspecified" not in english[n], len(english[n])))] if rows else code

    def vote(self, group: str, name: str, codes: list[str], firm: bool = True) -> None:
        name = " ".join(name.split())
        bag = words.bag(name)
        found = {self._plain(self.usual(code), name) for code in codes if self.usual(code)}
        if len({code[:3] for code in found}) == 1 and len(found) > 1:               # 同一類的好幾個：用這一類「未明示」的
            found = {self.usual(next(iter(found))[:3])} - {""}
        if not name.isascii() or not bag or bag in self.known or len(bag.split()) > 9 or len(name) > 90 or len(bag) < 3:
            return
        self.shown.setdefault(bag, words.latin(name).strip())
        for code in found:
            self.votes[bag][code][group if firm and len(found) == 1 else group + "?"] += 1

    def _official(self, names: list[str]) -> list[str]:
        """同一個病的任何一個名稱在官方索引裡：用索引的代碼。對到不同類時不算。"""
        codes = Counter(code for name in names if len(bag := words.bag(name)) > 4 and name.isascii() and (code := self._index.get(bag)))
        return [codes.most_common(1)[0][0]] if len({code[:3] for code in codes}) == 1 else []

    def _orphanet(self) -> None:
        """Orphanet 對的是 WHO 的 ICD-10，和 ICD-10-CM 有少數不同（Merkel 細胞癌），所以官方索引有的以索引為準。"""
        for _event, one in ElementTree.iterparse(self.folder / "orphanet.xml"):
            if one.tag != "Disorder":
                continue
            exact, near = [], []
            for link in one.iter("DisorderExternalReferenceSourceAssociation"):
                if link.findtext("ExternalReferenceSource/Source") == "ICD-10":
                    kind = link.findtext("DisorderMappingProximityRelationship/Name") or ""
                    (exact if kind.startswith("E ") else near if kind.startswith("NTBT") else []).append((link.findtext("Reference") or "").strip("+* "))
            names = [re.sub(r"^(?:NON RARE IN EUROPE|OBSOLETE|RARE): ?", "", name)
                     for name in (one.findtext("Name") or "", *(synonym.text or "" for synonym in one.iter("Synonym")))]
            official = self._official(names)
            for name in names:
                if official or exact or near:           # 只對到比較大的一類：不能單獨算數
                    self.vote("orphanet", name, official or exact or near, bool(official or exact))
                self._abbreviation(name, names[0], "orphanet")
            one.clear()

    def _ncit(self, linked: dict[str, list[str]]) -> None:
        """名稱在官方索引裡的用索引的代碼；其餘用 Mondo 給的，只多了名稱，所以和 Mondo 算同一個來源。"""
        with (self.folder / "Thesaurus.txt").open(encoding="utf-8") as lines:
            for line in lines:
                number, _link, _parents, names, _about, _shown, _state, kind = line.rstrip("\n").split("\t")[:8]
                first, *others = names.split("|")
                official = self._official([first, *others]) if kind in ("Disease or Syndrome", "Neoplastic Process") else []
                if codes := official or linked.get(number, []):
                    for name in (first, *others):
                        self.vote("ncit" if official else "ontology", name, codes, not official)      # 只有它自己說的不能單獨算數
                    for name in others:
                        self._abbreviation(name, first, "ncit")

    def read(self) -> None:
        do: dict[str, list[str]] = {}
        ncit: dict[str, list[str]] = {}
        for file in ("doid.obo", "mondo.obo"):
            for term in _obo(self.folder / file):
                codes = [code for xref in term["xref"] for code in _CODE.findall(xref)] or [code for xref in term["xref"] for code in do.get(xref, ())]
                if file == "doid.obo":
                    do[term["id"]] = codes
                if codes := self._official(term["names"]) or codes:
                    ncit.update({xref[5:]: codes for xref in term["xref"] if xref.startswith("NCIT:")})
                    for name in term["names"]:
                        self.vote("ontology", name, codes)
                    for name in term["short"]:
                        self._abbreviation(name, term["name"], "ontology")
        self._orphanet()
        self._ncit(ncit)
        items: dict[str, tuple[set[str], list[tuple[str, str]]]] = defaultdict(lambda: (set(), []))
        with (self.folder / "wikidata.tsv").open(encoding="utf-8") as lines:
            for row in list(csv.reader(lines, delimiter="\t", quoting=csv.QUOTE_NONE))[1:]:
                items[row[0]][0].add(row[1].strip('"'))
                items[row[0]][1].append((re.sub(r'^"|"@[\w-]+$', "", row[2]), row[3].strip('"')))
        self._wikidata = items.values()
        for codes, names in self._wikidata:
            english = [name for name, language in names if language == "en"]
            if official := self._official(english):
                codes.clear()
                codes.update(official)
            for name in english:
                self.vote("wikidata", name, sorted(codes))
        check = self.folder / "check.tsv"
        if check.exists():
            for line in check.read_text(encoding="utf-8").splitlines():
                name, codes = line.split("\t")
                if (bag := words.bag(name)) in self.votes:                          # 只核對，不增加新的詞
                    self.vote("check", name, sorted({code[:7] for code in codes.split()}))
                    self.shown[bag] = self.shown[bag]

    def english(self) -> dict[str, tuple[str, str]]:
        """詞 →（代碼, 給誰用）：空字串都可以用，F 只給快查。"""
        chosen = {}
        for bag, codes in self.votes.items():
            families: dict[str, set[str]] = defaultdict(set)
            for code, groups in codes.items():
                families[code[:3]].update(groups)
            sure = {family: {g for g in groups if not g.endswith("?")} for family, groups in families.items()}
            ranked = sorted(families, key=lambda f: (-len(sure[f]), -len({g.rstrip("?") for g in families[f]})))
            best = ranked[0]
            support = len({g.rstrip("?") for g in families[best]})
            if len(ranked) > 1 and (support < 2 or len({g.rstrip("?") for g in families[ranked[1]]}) >= support):
                continue                                                            # 來源互相矛盾
            options = [code for code in codes if code[:3] == best]
            code = max(options, key=lambda one: (sum(not g.endswith("?") for g in codes[one]), sum(codes[one].values()), one.endswith("9"), -len(one)))
            parts = set(bag.split()) - _COMMON_WORDS
            alike = len(parts & self._name_words[best]) >= max(1, (len(parts) + 1) // 2) and len(parts) > 0
            doubtful = bool(re.search(r"[a-z]\d|\d{2}", bag)) or not parts or (code[0] == "C" and not _MALIGNANT.search(self.shown[bag])) or len(bag.split()) == 1 and len(bag) < 6
            chosen[bag] = (code, "" if (support >= 2 or alike and sure[best]) and not doubtful else "F")
        return chosen

    def zh(self, english: dict[str, tuple[str, str]]) -> dict[str, tuple[str, str]]:
        official = {words.clean(name) for name in self.book.chinese} | {words.clean(name) for _code, _english, name in self.book.heading_names()}
        for table in (general.MEANS, general.ALIASES, catalog.ALIASES):
            official.update(words.clean(name) for names in table.values() for name in names.split("、") if not name.isascii())
        sources: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        shown: dict[str, str] = {}

        def add(name: str, code: str, source: str) -> None:
            name = re.sub(r"\s+", "", name)
            key = words.clean(name)
            if 3 <= len(name) <= 16 and re.fullmatch(r"[A-Za-z0-9一-鿿\-]+", name) and _DISEASE_ZH.search(name) and _traditional(name) == name and key not in official:
                shown.setdefault(key, name)
                sources[key][code].add(source)

        for codes, names in self._wikidata:
            found = {self.usual(code) for code in codes} - {""}
            if len(found) == 1 or len({code[:3] for code in found}) == 1:
                code = next(iter(found)) if len(found) == 1 else self.usual(next(iter(found))[:3])
                for name, language in names:
                    if language != "en" and code:
                        add(name, code, "wikidata")
        for file in ("naer_medicine.csv", "naer_pathology.csv"):
            with (self.folder / file).open(encoding="utf-8-sig") as lines:
                for row in csv.DictReader(lines):
                    for name in row["英文名稱"].split(";"):
                        bag = words.bag(name)
                        code = self.book.by_term.get(bag) or (english[bag][0] if english.get(bag, ("", "F"))[1] == "" else "")
                        if code and name.isascii():
                            for one in re.split(r"[；;，,、/]", re.sub(r"[(（][^)）]*[)）]|\[[^\]]*\]", "", row["中文名稱"])):
                                add(one, code, "naer")
        chosen = {}
        for key, codes in sources.items():
            families = {code[:3] for code in codes}
            if len(families) > 1:
                continue
            code = max(codes, key=lambda one: (len(codes[one]), one.endswith("9"), -len(one)))
            unsure = code[0] == "C" and not _MALIGNANT.search(shown[key])
            both = len({source for found in codes.values() for source in found}) > 1
            chosen[shown[key]] = (code, "" if not unsure and (both or "naer" in codes[code]) else "F")
        return chosen

    # ── 縮寫 ──
    def _abbreviation(self, short: str, full: str, source: str) -> None:
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9\-/]{1,6}", short) and sum(c.isupper() for c in short) >= 2:
            self.short[short.upper()][words.bag(full)].add(source)

    def abbreviations(self, english: dict[str, tuple[str, str]]) -> list[tuple[str, str, str]]:
        with (self.folder / "abbreviations.csv").open(encoding="utf-8") as lines:
            for row in csv.reader(lines, delimiter="|", quoting=csv.QUOTE_NONE):
                if len(row) > 8 and row[8] not in ("UMLS", "Source"):
                    self._abbreviation(row[2], row[5], row[8])
        rows = []
        for short, senses in sorted(self.short.items()):
            weight: Counter[str] = Counter()
            for bag, sources in senses.items():
                code = (self.book.by_term.get(bag) or english.get(bag, ("", ""))[0]) if " " in bag or _ONE.search(bag) else ""
                clinical = sum(source.startswith(_CLINICAL) for source in sources)
                if code and not code.startswith(("Z", "Y", "W")):
                    weight[code] += 3 * clinical + len(sources)
            if not weight:
                continue
            best = [code for code, _n in weight.most_common(6)]
            kept = [code for code in best if weight[code] > 1 or len(best) == 1]
            if kept and len(short) >= 2:
                rows.append((short, " ".join(dict.fromkeys(kept)), "" if short in _SURE else "F"))
        return rows


def main(folder: Path) -> None:
    work = Collector(folder)
    work.read()
    english = work.english()
    chinese = work.zh(english)
    short = work.abbreviations(english)
    data = packing.pack([[(work.shown[bag], code, use) for bag, (code, use) in sorted(english.items(), key=lambda one: (one[1][0], one[0]))],
                        [(name, code, use) for name, (code, use) in sorted(chinese.items(), key=lambda one: (one[1][0], one[0]))], short], packing.MORE)
    rows = "\n".join(f'    "{data[n:n + 4000]}"' for n in range(0, len(data), 4000))
    (SRC / "dxcodes" / "packed_more.py").write_text(
        '"""由 `tools/diagnosis_codes/synonyms.py` 產生，不要手改。整理自下列公開資料（挑選、合併過，不是原樣）：\n\n'
        "Disease Ontology（CC0）；Mondo Disease Ontology（CC BY 4.0，mondo.monarchinitiative.org）；Wikidata（CC0）；\n"
        "Orphanet（CC BY 4.0，www.orphadata.com，Orphanet: an online rare disease and orphan drug data base. © INSERM 1999）；\n"
        "NCI Thesaurus（CC BY 4.0，evs.nci.nih.gov）；\n"
        "國家教育研究院醫學、病理學學術名詞（政府資料開放授權條款第 1 版）；\n"
        'Medical Abbreviation and Acronym Meta-Inventory（CC BY 4.0，github.com/lisavirginia/clinical-abbreviations）。\n"""\n'
        f"# ruff: noqa: E501\nDATA = (\n{rows}\n)\n", encoding="utf-8", newline="\n")
    count = lambda table: (len(table), sum(use == "" for _code, use in table.values()))  # noqa: E731
    print("英文（全部, 讀病歷可用）", count(english), "中文", count(chinese), "縮寫", len(short), sum(row[2] == "" for row in short), f"{len(data) / 1e6:.2f} MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
