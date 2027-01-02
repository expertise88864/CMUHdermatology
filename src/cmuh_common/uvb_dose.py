# -*- coding: utf-8 -*-
"""UVB 自動調整劑量邏輯。

F2/F3 觸發時：讀主窗「處置」TMemo → 找第一行含 UVB 的內容 → parse dose / count / last_date / increase / max
→ 依「今天 vs last_date」天數差套規則 → 覆蓋寫回該行（count+1, date→today, dose 依規則）。
第一行無日期時仍繼續處理後續 UVB 行，各行使用自己的日期與劑量規則。

【規則】「今天 − last_date」天數差（以 compute_new_dose 常數為準）：
0-1 天 → 太密集，跳警告終止（F2/F3 不繼續跑 51019）
2-6 天 → dose + increase, cap MAX
= 7 天 → 保持 dose 不變
8-14 天 → dose × 0.75, floor 到 10 的倍數 (435→430, 432→430)
15-21 天 → dose × 0.5, floor 到 10 的倍數
> 21 天 → 固定 250 (LONG_GAP_DOSE)

【格式範例】
UVB 520mj/cm2  (11) on  (2026/05/26)  , increase 30mj/cm2 if no erythema , MAX:800 mj/cm2 , W2, W5M

【容錯】單位「mj/cm2」可省略；日期月日可無零填充；多餘空白忽略；MAX 後面的 ":" 可省略；W2 / W5M 等後綴保留不動。
"""
from __future__ import annotations

import calendar
import logging
import math
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from cmuh_common.uvb_dates import (
    _ANY_DATE,
    _COMPACT_DATE,
    _DATE_THEN,
    _UVB_DATE_RE,
    _date_left_unread,
    _first_resolvable_date,
    _has_unparsed_date_shape,
    _resolve_date_match,
    _today_in_format,
    _with_date_after_max,
)
from cmuh_common.uvb_kinds import UvbAction, combine_phototherapy_kinds  # noqa: F401 - 外面都從這裡拿


# ── Constants ──
# 至少間隔一天；同日或隔天重複照光都警告:
#   days_diff = 0-1                   → 警告終止
#   days_diff = 2-6                   → +increase (cap MAX)
#   days_diff = 7 (剛好)               → 保持 dose
#   days_diff = 8-14 (含14)           → × 0.75, floor 10, 最低 250
#   days_diff = 15-21 (含21)          → × 0.5, floor 10, 最低 250
#   days_diff > 21                    → 固定 250
TOO_CLOSE_DAYS = 2            # days_diff < 此值 → 警告終止 (同日或隔天)
SAME_DOSE_DAYS = 7            # = 此值 → 保持
DECAY_75_UPPER = 14           # 8-14 → ×0.75
DECAY_50_UPPER = 21           # 15-21 → ×0.5
LONG_GAP_DOSE = 250           # > 21 → 250
MIN_DECAY_DOSE = 250          # decay 結果不低於此值 (floor)

DECAY_75_FACTOR = 0.75
DECAY_50_FACTOR = 0.5

# ── Sanity bounds (拒絕 parse 出來明顯異常的值) ──
#  為了「確保資訊正確」，parse 出來的值若超出合理範圍 →
# 直接 sanity_fail，給 caller 跳警告終止，不嘗試自動計算。
MIN_DOSE = 50              # UVB 劑量正常 200-1500 mj/cm2，給寬點 50 為下限
MAX_DOSE = 1500            # [v20.12] 上限改回 1500，超過跳 Yes/No 確認
MAX_COUNT = 999            # 超過就先問醫師「次數 N 是正確的嗎？」(使用者 2026-12-25)：長年照光的病人真的會超過
COUNT_LIMIT = 9999         # 五位數以上不是次數(日期、病歷號) → 不問，直接停
MAX_GAP_DAYS = 730         # 距上次照光超過 2 年 → 異常 (病歷可能跑掉)
# 病歷可能有好幾個月前甚至好幾年前的照光紀錄，user 不希望
# 程式直接拿舊紀錄套日期/decay 自動更新。距上次 > 此值 → CONFIRM_NEEDED 跳
# Yes/No 給醫師決定是否要按舊紀錄繼續更新。
STALE_DAYS = 30            # 超過 30 天 → 跳 Yes/No 確認


# ── 劑量規則外部化(settings/uvb_rules.json,可選覆寫)──
# 把上方天數/衰減/sanity 常數做成可被 settings/uvb_rules.json 覆寫,讓非工程師也能微調
# 劑量曲線而不必改 code 重編譯。【上方常數=唯一真實來源與 fallback】;override 採『逐欄驗證(型別+上下限)
# + 不合理就退回該欄預設』,任何讀檔/解析錯誤都【完全不影響劑量計算】(醫療安全:壞設定絕不算錯劑量)。
# 由 app 啟動時呼叫 load_and_apply_uvb_rules() 一次即生效;測試不呼叫 → 一律用程式內預設(可重現)。
_UVB_RULE_FIELDS = (
    # (json key, 模組常數名, 型別, 下限, 上限) —— 上下限只擋明顯離譜值,欄位間合理性由使用者自負
    ("too_close_days", "TOO_CLOSE_DAYS", int, 1, 7),
    ("same_dose_days", "SAME_DOSE_DAYS", int, 2, 30),
    ("decay_75_upper", "DECAY_75_UPPER", int, 2, 60),
    ("decay_50_upper", "DECAY_50_UPPER", int, 2, 90),
    ("decay_75_factor", "DECAY_75_FACTOR", float, 0.1, 1.0),
    ("decay_50_factor", "DECAY_50_FACTOR", float, 0.1, 1.0),
    ("long_gap_dose", "LONG_GAP_DOSE", int, 50, 1500),
    ("min_decay_dose", "MIN_DECAY_DOSE", int, 50, 1500),
    ("min_dose", "MIN_DOSE", int, 1, 500),
    ("max_dose", "MAX_DOSE", int, 200, 5000),
    ("max_count", "MAX_COUNT", int, 1, 9999),
    ("max_gap_days", "MAX_GAP_DAYS", int, 30, 3650),
    ("stale_days", "STALE_DAYS", int, 7, 365),
)
# 凍結原始預設(import 當下擷取),作為模板與 fallback —— 不受之後 override 影響。
_UVB_RULE_DEFAULTS = {key: globals()[const] for key, const, *_ in _UVB_RULE_FIELDS}
UVB_RULES_SCHEMA_VERSION = 1


def _apply_uvb_rules(rules: dict) -> None:
    """把驗證過的規則 dict 寫回模組常數(compute_new_dose / sanity 於呼叫時讀取 → 立即生效)。"""
    g = globals()
    for key, const, *_ in _UVB_RULE_FIELDS:
        if key in rules:
            g[const] = rules[key]


def _uvb_rules_coherent(r: dict) -> bool:
    """compute_new_dose 的 day-bucket 必須【單調】才有意義:太近 ≤ 保持 ≤ ×0.75 上界 ≤ ×0.5 上界;
    衰減倍率須 0 < ×0.5 ≤ ×0.75 ≤ 1(衰減不可變成增量)。即使每欄都在合理範圍,組合不一致(如
    same_dose_days=30 但 decay_75_upper=14)仍會讓劑量曲線錯亂 → 整份 override 視為不可信、退回預設
    (Codex:壞設定一律 fallback,不可只靠逐欄上下限)。"""
    try:
        return bool(
            r["too_close_days"] <= r["same_dose_days"] <= r["decay_75_upper"]
            <= r["decay_50_upper"]
            and 0 < r["decay_50_factor"] <= r["decay_75_factor"] <= 1.0
        )
    except (KeyError, TypeError):
        return False


def write_uvb_rules_template(path: Optional[str] = None) -> bool:
    """把目前的劑量規則【預設值】寫成 settings/uvb_rules.json 模板(給使用者編輯)。回 True=有寫出。
    best-effort:任何錯誤回 False、不丟例外。"""
    try:
        from cmuh_common.atomic_io import atomic_write_json
        from cmuh_common.paths import get_conf_path
        p = path or get_conf_path("uvb_rules.json")
        payload = {
            "schema_version": UVB_RULES_SCHEMA_VERSION,
            "_說明": "UVB 照光劑量規則;改完存檔、重開程式生效。天數為『今天−上次照光』的間隔;"
                     "decay_*_factor 為衰減倍率;其餘為 sanity 上下限。壞值會自動退回程式內預設。",
            **_UVB_RULE_DEFAULTS,
        }
        atomic_write_json(p, payload)
        return True
    except Exception:
        return False


def load_and_apply_uvb_rules(path: Optional[str] = None) -> dict:
    """讀 settings/uvb_rules.json 覆寫劑量規則常數(逐欄驗證+不合理退回預設)。回實際生效的規則 dict。

    沒檔 → 寫出預設模板供使用者編輯,本次仍用預設;壞檔/壞值 → 安全退回預設。只給 app 啟動呼叫一次。"""
    import logging
    log = logging.getLogger(__name__)
    effective = dict(_UVB_RULE_DEFAULTS)
    try:
        import json
        import os
        from cmuh_common.paths import get_conf_path
        p = path or get_conf_path("uvb_rules.json")
        if not os.path.exists(p):
            write_uvb_rules_template(p)          # 首次:materialize 模板(本次仍用預設)
        else:
            with open(p, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                for key, _const, typ, lo, hi in _UVB_RULE_FIELDS:
                    if key not in loaded:
                        continue
                    v = loaded[key]
                    # 嚴格型別檢查(【不】用 typ(v) 轉型,否則 true→1 / 7.9→7 / "5"→5 會把壞值轉成合法值
                    # 而真的改到劑量,Codex)。int 欄位須真為 int(排除 bool/float/str);float 欄位容許 int/float。
                    if isinstance(v, bool) or (typ is int and not isinstance(v, int)) \
                            or (typ is float and not isinstance(v, (int, float))):
                        log.warning("uvb_rules.json %s 型別不符(需 %s),沿用預設 %s",
                                    key, typ.__name__, effective[key])
                        continue
                    v = float(v) if typ is float else int(v)
                    if not (lo <= v <= hi):
                        log.warning("uvb_rules.json %s=%s 超出合理範圍 [%s,%s],沿用預設 %s",
                                    key, v, lo, hi, effective[key])
                        continue
                    effective[key] = v
                # 逐欄都合法後,再驗證【整份規則組合一致】;不一致 → 整份退回預設(壞設定不影響劑量)。
                if not _uvb_rules_coherent(effective):
                    log.warning("uvb_rules.json 規則組合不一致(day-bucket 順序或衰減倍率),整份退回預設")
                    effective = dict(_UVB_RULE_DEFAULTS)
    except Exception as e:   # 任何錯誤(IO/JSON/權限…)→ 全退回預設,絕不讓壞設定影響劑量
        log.warning("讀取 uvb_rules.json 失敗,全部沿用程式內預設:%s", e)
        effective = dict(_UVB_RULE_DEFAULTS)
    _apply_uvb_rules(effective)
    return effective


# ── Parse result ──
@dataclass
class UvbLineInfo:
    """parse 出來的單行 UVB 結構。

    [v20.7] count 變 Optional — 處置可能沒寫 (N) 次數欄位 (醫師選擇不記)。
    沒 count → 不更新 count，dose/date 仍要更新。
    [v20.16] last_date / increase 也變 Optional — 病歷可能是第一次照光，沒
    日期或 increase 字眼。partial parse 可吐沒 last_date 的 info 給 caller 跳
    Yes/No「當作第一次照光」確認。
    """
    full_match: str       # 完整原始行內容 (含 line ending 之前的文字)
    dose: int             # 原劑量
    count: Optional[int]  # 原 (N) 次數，None=處置沒寫
    last_date: Optional[date] = None  # 原日期，None=處置沒寫 (第一次照光)
    increase: Optional[int] = None    # increase 後的數字，None=處置沒寫
    max_dose: int = 0     # MAX 後的數字
    span: tuple = (0, 0)  # 在 source text 中的 (start, end) char offset
    # [v20.15] 原始 date 字串 (e.g. "(115/05/24)" / "(1150524)" / "2026/5/24")
    # — format_uvb_line 寫回時用同樣 format 取代
    date_text: str = ""
    # [v20.15] keyword 文字 ("UVB" 或 "Phototherapy") — format_uvb_line 用
    keyword_text: str = "UVB"
    # date_text 在 full_match 內的 (start, end) — format_uvb_line
    # 寫回時精確替換 parse 選中的那一個日期。行內同值日期出現兩次(如
    # "(10) 2026/7/8 done, next on (2026/7/8)")時,str.find 會換到第一個而非
    # parse 選中的那個 → 換錯欄位。None=舊 caller 未填,退回 find 行為。
    date_span: Optional[tuple] = None


# 從「整段 regex」改成「獨立 field 解析」
# 原本 _UVB_LINE_RE 一條 regex 要求 dose/count/on(date)/increase/MAX 順序固定，
# 但實機 data 順序千變萬化:
#   Case 1: "UVB 1000 on (date), (count), increase N"  ← date 先於 count
#   Case 2: "UVB: 1200 mj/cm2已打折(137) on (date)"   ← 數字後夾中文再 (count)
#   Case 3: "UVB: 950 (39) on (date) add 50 each"     ← 用 add 取代 increase
# 一條 regex 撐不下這些變異，改成：
#   1. 找 UVB 起點 → 找 MAX:N 終點 → segment 範圍
#   2. 在 segment 內**各別**找 dose / date / count / increase
#   3. 各 field 順序不限，缺任一 field → parse_fail

# 關鍵字也接受 Phototherapy 與 UV 簡寫；alternation 順序必須長的先（UVB|UV），否則 UVB 會被 UV 部分匹配。
# 分支（都來自實機寫法）：
# 1. 關鍵字 + 空白/冒號/逗號 + 數字：「phototherapy, 950mj」。
# 2、3. 「keyword … to <N> mj」：「keep phototherapy on both lower limbs to 680 mj/cm2」。數字後必須緊跟 mj，
#    且 ≤40 字、不跨逗號，才不會誤抓「want to photo 2 times」。
# 4. 「keyword<描述>: <劑量>」：「UVB局部臉和後背: 440 mj/cm2(9)…」。描述 ≤40 字、不含數字和逗號，
#    所以抓到的是冒號後第一個數字，不會是後面的 max；「UVB: 已打折 1000」也不會被這支誤吃。
# 5. 開始療程（2026-09-02）：「Start phototherapy, start 400mj, add 100 each time, upper limit: 1200mj」。
#    要求緊跟 mj，否則「start 3 times per week」會把 3 當成劑量；起始詞與劑量之間只允許空白/冒號。
# 6. 關鍵字後面先寫日期（2026-12-25）：「Phototherapy 20261223 Start phototherapy 900mj」。日期不是劑量，
#    後面緊接「start … N mj」或「N mj」時 N 才是；中間可以再寫一次 phototherapy（只認 photo 開頭的一個字）。
_UVB_DOSE_RE = re.compile(
    r"(UVB|Phototherapy|UV)(?:\s*[:：,，]?\s*"
    r"|\s+[^\r\n,，]{0,40}?\bdose\s*[:：]?\s*"
    r"|\s+[^\r\n,，]{0,40}?\bto\s+(?=\d+\s*mj)"
    r"|[\s,，:：]*" + _DATE_THEN + r"(?=\d+\s*m\s*j)"
    r"|[\s,，:：]*" + _DATE_THEN + r"?(?:re[-\s]?)?"
    r"(?:start(?:s|ing|ed)?|begin(?:s|ning)?|initial(?:ly)?|from"
    r"|起始|初始|開始|從)"
    r"(?:\s+photo[a-z]{3,12}\b)?"
    r"\s*[:：]?\s*(?=\d+\s*m\s*j)"
    r"|[^\r\n\d,，]{0,40}?[:：]\s*)(?!" + _ANY_DATE + r")(\d+)",
    re.IGNORECASE)
# count: \(\s*\d+\s*\) — 任何 paren 內純數字。
# 為了不抓到日期 (年是 4 位)，caller 會先 mask date span 再 search。
# 大於 MAX_COUNT 的會在 sanity check 時擋下，這裡先放寬接受任意位數。
# [v20.7] 也排除「年」可能性 — 4 位數字當 count 機率極低，先排除避免誤抓
_UVB_COUNT_RE = re.compile(r"[\(（]\s*(\d+)\s*[\)）]")
# increase / increased / add / 每次加 / 增加（case-insensitive），也接受實機打字錯誤 incrase / incraese / in crease。
# (a) 關鍵字在前：increase/add/adding/added/每次加 … N。
# (b) 數字在前、沒有關鍵字：「50 each time」「100 mj each」「30 每次」，數字落在 group(2)。
# caller 用 group(1) or group(2) 取值。
_UVB_INCREASE_RE = re.compile(
    r"(?:(?:in\s*cr(?:e?a?|a?e?)se[d]?|add(?:ing|ed|s)?)(?:\s+by)?"
    r"|每次增加|每次加|增加|加)\s*[:：]?\s*(\d+)"
    r"|"
    r"(\d+)\s*(?:mj(?:/cm2)?)?\s*(?:each(?:\s+time)?|每次)",
    re.IGNORECASE)

# 遞減/維持醫囑不可被當加量。上面 branch(b)「數字 + each time/每次」無方向
# 判斷 → "decrease 50 each time" 被當 +50(遞減變加量、過量寫回);且 first-match-wins 讓「劑量
# 150 each time」蓋掉後面明寫的 "add 20"。改用下面 _find_uvb_increase:branch(a) 明寫 add/increase
# 【優先】;沒有才用 branch(b),且 branch(b) 數字前方緊跟 decrease/reduce/taper/lower/減/降/'-'
# 一律否決。(只給【UVB 主 parse】用;excimer 多段路徑另有自己的 _seg_meta,不動。)
_INCREASE_A_RE = re.compile(          # branch(a):明寫 add/increase 關鍵字 + 數字
    r"(?:(?:in\s*cr(?:e?a?|a?e?)se[d]?|add(?:ing|ed|s)?)(?:\s+by)?"
    r"|每次增加|每次加|增加|加)\s*[:：]?\s*(\d+)",
    re.IGNORECASE)
_INCREASE_B_RE = re.compile(          # branch(b):數字 + each time/每次
    r"(\d+)\s*(?:mj(?:/cm2)?)?\s*(?:each(?:\s+time)?|每次)",
    re.IGNORECASE)
_DECREASE_BEFORE_RE = re.compile(     # 數字前方緊跟這些 = 遞減醫囑,不是加量
    r"(?:de\s*cr(?:e?a?|a?e?)se[d]?|reduc(?:e|ed|es|ing|tion)|taper(?:ed|ing)?"
    r"|lower(?:ed|ing)?|每次減|減(?:少|量|到)?|降(?:低|到)?|調降|-)"
    # 遞減動詞與數字間可夾中性字(dose/dosage/劑量/the):
    # "decrease dose by 50 each time" 也必須被判為遞減 → 否則 branch(b) 會把 50 當 +50、
    # 該減反增(800→850)。只放行「動詞後緊跟劑量名詞/by」的組合,不影響 "decrease 50"。
    r"\s*(?:(?:the\s+)?dos(?:e|age)|劑量)?\s*(?:by\s+)?[:：,，]?\s*$",
    re.IGNORECASE)


# 病人安全：方向判定【不可】以「_UVB_INCREASE_RE 有命中」為前提。「每次減 50」「decrease 50」它完全不命中，
# increase 會當 0 → 照原劑量寫回並記成今天照過，而醫囑寫的是減量（多半因紅斑/灼傷）。
# 所以正面偵測遞減醫囑。刻意不收 '-'：全段掃會把日期 2026-07-20 判成遞減；
# '-50 each time' 由下面的 fallback 接住。
_DECREASE_ORDER_RE = re.compile(
    r"(?:de\s*cr(?:e?a?|a?e?)se[d]?|reduc(?:e|ed|es|ing|tion)|taper(?:ed|ing)?"
    r"|lower(?:ed|ing)?|每次減|減(?:少|量|到)?|降(?:低|到)?|調降)"
    # 連接詞含中文「到/至」:「減量到 300」「降至 250」若漏掉,同樣會落回 increase=0 →
    # 維持原劑量 600 照寫並推進次數 —— 與 F1 完全同一類的失效,必須一起收。
    r"\s*(?:(?:the\s+)?dos(?:e|age)|劑量)?\s*(?:by|to|到|至)?\s*[:：,，]?\s*(\d+)",
    re.IGNORECASE)


# 上限之後的區域常接【別的藥物】醫囑('MTX 6# QW taper to 3#'、'dupi taper to 4w'、
# 'cyclosporine 100mg reduce to 50mg')。那些 taper/reduce 講的是藥,不是光療劑量,拿來擋
# excimer 會讓合法的 hold-dose 醫囑停止服務。判方向前先把【藥物劑量寫法】(數字+藥物單位)
# 抹掉:光療的加減量寫的是 mJ 與「each time/每次」,不會用 #/mg/週 這些單位,不受影響。
_DRUG_DOSING_RE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:#|mg|mcg|ml|%|w(?:k|ks|eeks?)?\b|d(?:ays?)?\b"
    r"|顆|粒|片|支|週|周|天)",
    re.IGNORECASE)


def _strip_drug_dosing(segment: str) -> str:
    """把「數字+藥物單位」換成空白,讓方向偵測看不到別的藥物的加減量。"""
    return _DRUG_DOSING_RE.sub(" ", segment)


def _find_decrease_order(segment: str) -> Optional[str]:
    """段內若寫有遞減醫囑,回【原文片段】(給醫師看的訊息只能引用原文,不得推斷成因);否則 None。

    要求「遞減動詞後緊跟數字」(中間只容許 dose/劑量/by/to 等中性字)是刻意的:
    'keep phototherapy on both lower limbs to 680' 這種描述句,lower 後面是 limbs 不是數字
    → 不會被誤判成遞減而停止服務(誤擋 = 醫師要手動,有可用性代價)。"""
    m = _DECREASE_ORDER_RE.search(segment)
    return m.group(0).strip() if m else None


def _direction_safe_increase(line: str, seg_start: int, seg_end: int,
                             tail_start: Optional[int],
                             dose_end: Optional[int] = None):
    """回 (加量值或 None, 非加量醫囑的原文片段或 None)。excimer 兩條路徑共用,避免各修各的。

    搜尋範圍與 _seg_meta 同語意:【段內優先,段內完全沒有方向指令才退回句尾共用區】。
    - 段內有遞減、句尾有加量(混寫)→ 段內優先 → 判遞減 → 不動(安全側)。
    - figure 3(段內什麼都沒有、日期/加量/上限全寫在句尾共用)→ 退回句尾 → 照舊更新(不退步)。
    遞減判定用【正面偵測】加上「方向盲有命中但方向安全回 None」的 fallback(接住 '-50 each
    time' 這類靠緊鄰位置判斷的寫法),兩者任一成立即不更新。"""
    seg_off = seg_start
    seg = line[seg_start:seg_end]
    if (_UVB_INCREASE_RE.search(seg) is None and not _DECREASE_ORDER_RE.search(seg)
            and tail_start is not None and tail_start > seg_end):
        seg = line[tail_start:]
        seg_off = tail_start
    # 遞減偵測必須限定在【本段的光療劑量子句】內,不可整段亂掃 —— 同一行常有
    # 別的醫囑(實測 'excimer …, increase 50 each time, MAX 1000; MTX 6# QW taper to 3#'
    # 被藥物的 taper 壓掉明寫的 increase 50 → 合法醫囑停止服務)。子句邊界取兩層:
    #   (1) 分號 = 另一則醫囑的開始(病歷慣例,repo 既有案例的藥物多半另起一行或用 ;);
    #   (2) 上限(MAX/fixed/upper limit)= 光療劑量醫囑的收尾,其後多半是別的東西。
    clause = seg.split(";")[0]
    # 上限只有【寫在劑量之後】才算子句收尾。實機也有「Excimer light fixed at 1000, 810 (36)
    # on (日期), add 30 each time」這種上限寫在最前面的 —— 拿它當右界會把 add 30 切掉,
    # 810 就不再加量(退步)。故只取劑量之後的第一個上限;沒有就不設右界。
    _dose_rel = max(0, dose_end - seg_off) if dose_end is not None else 0
    _ceil = next((m for m in _UVB_MAX_RE.finditer(clause)
                  if m.start() >= _dose_rel), None)
    core = clause[:_ceil.end()] if _ceil else clause
    # 光療子句內寫了遞減 → 一律不動(F1/F2 的紅線,優先於任何加量字樣)。
    dec = _find_decrease_order(core)
    if dec:
        return None, dec
    inc = _find_uvb_increase(core)
    if inc is not None:
        return inc, None
    # 子句內找不到可信加量時才看上限之後,且【兩個方向都要看】:
    #   'MAX 1000, decrease 50 each time' 遞減寫在上限後 → 仍必須擋(不可因 R2 的收斂漏掉);
    #   'MAX 1000, increase 50 each time' 加量寫在上限後 → 舊版本來就吃得到,不可退步
    #     (只擋不吃會變成「維持 600 照寫 + 次數推進成今天照過」—— 與 F1 同一類的失效)。
    # 遞減優先於加量:同時出現時走安全側。
    # 上限之後才是別的醫囑最常出現的地方 → 只在這裡濾掉藥物劑量寫法。
    # core 是光療醫囑本體,不做這層過濾,以免影響既有解析。
    rest = _strip_drug_dosing(clause[_ceil.end():]) if _ceil else ""
    dec_rest = _find_decrease_order(rest)
    if dec_rest:
        return None, dec_rest
    inc_rest = _find_uvb_increase(rest)
    if inc_rest is not None:
        return inc_rest, None
    m = _UVB_INCREASE_RE.search(core) or _UVB_INCREASE_RE.search(rest)
    if m is not None:
        return None, m.group(0).strip()   # 方向盲有命中、方向安全沒有 = 遞減語意
    return None, None


def _find_uvb_increase(segment: str) -> Optional[int]:
    """找 UVB 加量值(方向安全)。明寫 add/increase(branch a)優先;沒有才用『數字 + each time』
    (branch b),且該數字前方緊跟 decrease/reduce/taper/lower/減/降/'-' 一律否決。回加量值或
    None(找不到 → caller 走 maintain/dose>=max/PARSE_FAIL 既有邏輯)。[UC-03]"""
    a = _INCREASE_A_RE.search(segment)
    if a:
        try:
            return int(a.group(1))
        except (TypeError, ValueError):
            return None
    for b in _INCREASE_B_RE.finditer(segment):
        if _DECREASE_BEFORE_RE.search(segment[:b.start(1)]):
            continue   # 遞減醫囑,不是加量 → 略過這個「數字 each time」
        try:
            return int(b.group(1))
        except (TypeError, ValueError):
            return None
    return None
# MAX 的同義寫法：MAX:N / MAX N / MAX at N / MAX dose: N / MAX UVB N / MAX Phototherapy N / fix N / fixed at N /
# fixed to N / 固定 N / upper limit N / 上限 N；分隔符也接受逗號（「fixed at, 1000」）。
# \b 避免抓到 prefix、fixing，也避免「still 900」內含的 till 被當成上限。
# 捕獲數字後的 (?![\d/-])：否則「treat until 2026/9/1」的 2026 會被當 MAX、真 MAX:800 被略過，
# 劑量就突破醫師上限。
_UVB_MAX_RE = re.compile(
    r"(?:MAX(?:\s+(?:dose|UVB|Phototherapy))?(?:\s+(?:at|to))?\s*[:：,，]?\s*"
    r"|\bfix(?:ed)?(?:\s+(?:at|to))?\s*[:：,，]?\s*"
    r"|upper\s*limit(?:\s+(?:at|to))?\s*[:：,，]?\s*"
    r"|(?:each\s+time\s+)?\b(?:till|until)\s*[:：,，]?\s*"
    r"|maintain\s+dose\s+at\s*[:：,，]?\s*"
    r"|最大(?:劑量|剂量)?\s*[:：,，]?\s*"
    r"|上限(?:在|為)?\s*[:：,，]?\s*"
    r"|固定(?:在|為)?\s*[:：,，]?\s*)(\d+)(?![\d/-])(?!\.\d)",
    # 除 / - 外再擋「.」分隔日期:"treat until 2026.9.1" 的 2026
    # 不可當 MAX(否則略過真正 MAX:800 → 寫 830 破上限)。用 (?!\.\d) 只擋「點後接數字」的
    # 日期,不誤殺句尾句點如 "MAX: 800."(點後非數字 → 仍接受 800)。
    re.IGNORECASE,
)

# 判斷某劑量數字「前方」是否緊跟 MAX/上限關鍵字 —— 是的話那個數字是
# 上限(ceiling)而非本次要照的劑量,不可拿來當「本次劑量」跳確認(MAX 可超過 1500)。
# 關鍵字集合與 _UVB_MAX_RE 同步,但拿掉結尾的 (\d+)、改成 anchored 在字串尾。
_CEILING_KEYWORD_BEFORE_RE = re.compile(
    r"(?:MAX(?:\s+(?:dose|UVB|Phototherapy))?(?:\s+(?:at|to))?"
    r"|\bfix(?:ed)?(?:\s+(?:at|to))?"
    r"|upper\s*limit(?:\s+(?:at|to))?"
    r"|(?:each\s+time\s+)?\b(?:till|until)"     # [UC-04] \b 擋 "still"
    r"|maintain\s+dose\s+at"
    r"|最大(?:劑量|剂量)?"
    r"|上限(?:在|為)?"
    # [2026-07-26 審查 超過醫師寫的目標] 「increase to N」「up to N」「raise to N」
    # 「增加到 N」「調到 N」裡的 N 是醫師要【達到】的目標,不是目前劑量。實測
    # 「UVB increase to 600 mj/cm2 (10) on (日期), add 30 each time, MAX 1000」
    # 舊版把 600 當成目前劑量 → 寫回 630,直接超過醫師寫的 600。
    # 收進這組「數字前方關鍵字 = 不是本次劑量」之後,該行會落到既有的
    # parse_fail / skip 路徑交醫師處理(不猜,與本模組一貫取捨一致)。
    # 只收【明確帶 to/到】的寫法:單獨的 "increase 30" 是加量值,不在此列。
    r"|(?:in\s*cr(?:e?a?|a?e?)se[d]?|raise[d]?|adjust(?:ed)?|up)\s+to"
    r"|(?:增加|調整|調|加)到"
    r"|固定(?:在|為)?)\s*[:：,，]?\s*$",
    re.IGNORECASE,
)

# 同日期 triplet 偵測 — 用於更新非 UVB 關鍵字 (e.g. excimer
# light) 但日期相同的 (count) ... (date) 三元組。
# 例如:
#   excimer light (25) 1000mJ for nape on (2026/5/25)
#   1500mj/cm2 (44) on (2026/5/25) add 50 each time, fixed at 1500
# 中間限制無括號避免跨越獨立 segment。
_TRIPLET_RE = re.compile(
    r"[\(（]\s*(\d{1,4})\s*[\)）]"                  # (count)；四位數的先問過醫師才改
    r"([^()（）\r\n]{0,120}?)"                       # 中間 (same line only)
    r"[\(（]\s*(\d{4})[-/](\d{1,2})[-/](\d{1,2})\s*[\)）]" # (YYYY/MM/DD)
)
# Triplet 周圍需要的 UVB-相關標記 (避免誤動其他內容如「(10) days for ...」)
# 「\d\s*mj」要求數字接 mJ/mj (劑量單位)，比單純 "mj" 更安全
_UVB_MARKER_RE = re.compile(
    r"(?:uvb|excime|\d\s*mj|phototherapy|photo\s*therapy)",   # excime:含漏打 r
    re.IGNORECASE,
)
# [2026-10-29 實機] 與分流的 _PT_EXCIMER_RE 同一套認法:漏打 r 的「excime」與中文「準分子」
# 也是 excimer。舊版只認完整「excimer」→ 分流判成純 excimer,劑量更新卻找不到那一行
# (四行 excimer 只有第一行 'excime 右側耳上方 …' 沒改到日期)。
_EXCIMER_MARKER_RE = re.compile(
    r"(?:\bexcimer?(?:\s+light)?\b|準分子(?:光療?)?)", re.IGNORECASE)
_EXCIMER_DOSE_RE = re.compile(r"(\d+)\s*(mj(?:/cm2)?)", re.IGNORECASE)

# triplet 中段((count) 與配對 (日期) 之間)的「裸日期樣 token」
# 偵測 —— 帶括號的日期本就被 _TRIPLET_RE 的中段排除,裸日期(斜線/連字號/點分)不會。
# (count) 與較遠的括號日期之間夾另一個日期時,count 的歸屬不明(更可能屬於較近那個
# 日期)→ Step C 不 bump、uncertain 不納入,留原樣交醫師。典型案例:Step A 更新
# "(10) 2026/7/8 done, next on (2026/7/8)" 後殘留的重複日期,會讓驅動行自己的 count
# 被當續行再 +1(count+2、行內兩處日期都被改)。
_DATE_LIKE_IN_MIDDLE_RE = re.compile(r"\d{2,4}[./-]\d{1,2}[./-]\d{1,2}")


# excimer 劑量偵測時,前方緊跟「上限 / 加劑量」關鍵字的數字【不是本次劑量】:
#   - 上限:MAX / fixed at / upper limit / 上限 / 固定 …(= _CEILING_KEYWORD_BEFORE_RE 那組)
#   - 加量:increase / add / 每次加 / 增加 …
# 例:'Excimer fixed at 1000, 810 …' 的 1000 是上限、810 才是劑量 → 必須跳過 1000。
_EXCIMER_NONDOSE_BEFORE_RE = re.compile(
    r"(?:MAX(?:\s+(?:dose|UVB|Phototherapy))?(?:\s+(?:at|to))?"
    r"|\bfix(?:ed)?(?:\s+(?:at|to))?"
    r"|upper\s*limit(?:\s+(?:at|to))?"
    r"|(?:each\s+time\s+)?\b(?:till|until)"     # [UC-04] \b 擋 "still"
    r"|maintain\s+dose\s+at"
    r"|最大(?:劑量|剂量)?|上限(?:在|為)?|固定(?:在|為)?"
    # 「increase to N」「raise to N」「up to N」的 N 是醫師要達到的
    # 【目標】,不是目前劑量。舊版 (?:\s+by)? 吃不到中間的 " to " → $ 錨定失敗 → 600 被
    # 當成目前劑量,實測 excimer「increase to 600 …, add 30 each time」寫回 630,
    # 超過醫師寫的 600。與 UVB 路徑的 _CEILING_KEYWORD_BEFORE_RE 同步收進來。
    r"|in\s*cr(?:e?a?|a?e?)se[d]?(?:\s+(?:by|to))?|add(?:ing|ed|s)?(?:\s+(?:by|to))?"
    r"|raise[d]?\s+to|adjust(?:ed)?\s+to|\bup\s+to"
    r"|(?:增加|調整|調|加)到"
    r"|每次增加|每次加|增加|加)\s*[:：,，]?\s*$",
    re.IGNORECASE,
)


def _find_excimer_dose(line: str, start: int, date_span=None):
    """找 excimer 劑量：marker 之後第一個「不在括號內、非日期片段、前方非上限/加量關鍵字、且 >= MIN_DOSE」的數字。

    不要求 'mj' 單位：實機有 'Excimer light: 700 m j/cm2'（中間有空格）、'Excimer light 810'（沒單位）。
    排除：括號內（次數/日期）、沒加括號的日期（'on 2026/6/22' 的 2026 不是劑量）、
    MAX/上限/increase 後面的數字、< MIN_DOSE 的小數字（'2 shots'、'add 30'）。
    回 (數字起點, 數字終點, 數值) 或 None。
    """
    for nm in re.finditer(r"\d+", line[start:]):
        s = start + nm.start()
        e = start + nm.end()
        # 落在主日期 span 內(年/月/日)→ 不是劑量(防 'on 2026/6/22 810' 把 2026 當劑量)
        if date_span and s < date_span[1] and e > date_span[0]:
            continue
        # 與日期分隔符 '/'、'-' 相鄰且另一側也是數字(像 2026/6/22 的年月日片段)→ 不是劑量
        if ((s > 1 and line[s - 1] in "/-" and line[s - 2].isdigit())
                or (e + 1 < len(line) and line[e] in "/-" and line[e + 1].isdigit())):
            continue
        if re.fullmatch(_COMPACT_DATE, nm.group(0)):      # 連寫的日期(20261223)→ 不是劑量
            continue
        # 在括號內(次數 (102)/日期)→ 不是劑量;容許「( 102 )」括號與數字間有空白(Codex 指出)
        j = s - 1
        while j >= 0 and line[j] in " \t":
            j -= 1
        if j >= 0 and line[j] in "(（":
            continue
        # 只看「本段起點(start) 之後」的緊鄰前綴,避免同行前一段的 add/MAX 關鍵字
        # 誤判掉後一段的劑量(此檢查本就 $ 錨定緊鄰前綴,改用 line[start:s] 語意更精準且不改行為)。
        if _EXCIMER_NONDOSE_BEFORE_RE.search(line[start:s]):   # 前方是上限/加量關鍵字 → 不是劑量
            continue
        val = int(nm.group(0))
        if val >= MIN_DOSE:
            return s, e, val
    return None

# 照光分流偵測：決定要不要 key 51019/療程、身份是否改 01。「光療 / Phototherapy」是泛稱
# （準分子光療也叫光療），不能因為出現「光療」就當成健保 UVB。三層，excimer 優先於泛稱：
# 1) UVB-specific：UVB / 紫外線 / 獨立 UV → "uvb"（含 excimer+UVB）。
# 2) excimer（自費）：excime（含漏打 r）/「準分子」，且無 UVB-specific → "pure_excimer"。
# 3) 泛稱光療且無 excimer → "uvb"。
_PT_UVB_SPECIFIC_RE = re.compile(r"(?:UVB|紫外線|\bUV\b)", re.IGNORECASE)
_PT_EXCIMER_RE = re.compile(r"(?:excime|準分子)", re.IGNORECASE)
_PT_GENERIC_RE = re.compile(r"(?:photo\s*therapy|光療)", re.IGNORECASE)
# 劑量訊號(數字+mJ):用來分辨「泛稱光療」是治療醫令行(有劑量)還是病史/轉介語境(無劑量)
_PT_DOSE_RE = re.compile(r"\d\s*mj", re.IGNORECASE)
_PT_NUM_RE = re.compile(r"\d+")
_PT_MJ_PREFIX_RE = re.compile(r"\s*mj", re.IGNORECASE)
# [2026-06-29 Codex r3-r6] 判斷 UVB 字眼附近的數字是不是『真照光劑量』要靠【劑量醫令結構】,不能只看
# 數字本身,否則病史的次數('2 years'/'10 times')、年份('course 2019')、病歷號('chart 123456')、
# 體重('BW 100 kg')、BSA、檢驗值都會被當劑量而把純 excimer 卡住;反過來把無單位真劑量誤排成年份又會
# 漏 key 健保。劑量結構 = 數字後緊接:次數括號 '(9)/(20)'、'on (日期)'、increase/add/max/fixed/shots
# 等醫令詞('mj' 單位另判、不限距離)。
_PT_DOSE_CONTEXT_RE = re.compile(
    r"\s*(?:"
    r"[\(（]\s*\d+\s*[\)）]"                       # 次數括號 (9)/(20)(純數字,排除日期 (2026/6/24))
    r"|on\s*[\(（]\s*\d"                           # on (日期)
    r"|(?:increase|inc|add|max|fixed|shots)\b"    # 劑量醫令詞
    r")", re.IGNORECASE)
# 數字若【緊接】在 UVB 字眼後(中間只隔空白/冒號/逗號)→ 可當無單位劑量('紫外線 450'、'UVB, 850'),但要
# 非 4 位年份、後面不接 次數/年數/療程數/藥物單位('UVB 2 years'、'UVB 100 times'、'UVB 100 doses'、
# 'UVB 2019' 排除)。doses? 也排除('100 doses' = 病史療程數,非劑量)。
_PT_UVB_SEP_RE = re.compile(r"[\s:：,，、]*")
_PT_NONDOSE_AFTER_RE = re.compile(
    r"\s*(?:years?|yrs?|times?|sessions?|doses?|months?|weeks?|days?|"
    r"年|個?月|週|次|回|堂|療程|歲|"
    r"(?:mg|mcg|ug|ml|cc|iu|kg)\b|%)", re.IGNORECASE)


def _uvb_window_has_dose(window: str) -> bool:
    """window =『UVB 字眼起 → 其後第一個 excimer marker 為止』。裡面有沒有帶【劑量醫令結構】的數字：
    1) 緊接 'mj' → 一定算；
    2) 否則先要 ≥ MIN_DOSE（<50 多半是次數/年數）；
    3) 後面接 次數括號/on(日期)/醫令詞（_PT_DOSE_CONTEXT_RE）→ 算，不限距離；
    4) 或緊接 UVB 字眼（只隔空白/冒號/逗號）、非 4 位年份、後面不接次數/年數/療程數/藥物單位 → 算（'紫外線 450'）。
    這樣排除病史的次數/年份/病歷號/體重/BSA/檢驗值。
    """
    kw = _PT_UVB_SPECIFIC_RE.match(window)
    kw_end = kw.end() if kw else 0
    for nm in _PT_NUM_RE.finditer(window):
        rest = window[nm.end():]
        if _PT_MJ_PREFIX_RE.match(rest):
            return True
        num = nm.group(0)
        n = int(num)
        if n < MIN_DOSE:
            continue
        if _PT_DOSE_CONTEXT_RE.match(rest):
            return True
        if (_PT_UVB_SEP_RE.fullmatch(window[kw_end:nm.start()])
                and not (len(num) == 4 and 1990 <= n <= 2099)
                and not _PT_NONDOSE_AFTER_RE.match(rest)):
            return True
    return False


def _has_dosed_uvb_specific(t: str) -> bool:
    """是否有【帶劑量的 UVB-specific 醫令】= 本次真健保 UVB（會與別欄位 excimer 形成 ambiguous）。

    劑量必須歸屬給 UVB 自己：對每個 UVB 字眼只看『該字眼起 → 其後第一個 excimer marker 為止』
    （見 _uvb_window_has_dose），不讓 excimer 的劑量或病史的數字替它背書。
    - 'Previous tx: UVB 2 years ago, now excimer 700 mj' → 不算 → pure_excimer。
    - 'excimer 1000mj UVB 500mj' → uvb（健保不可漏 key）。
    - 'UVB: 2000 (20) on (date) max 2500' → 後接次數括號 → uvb。
    極罕見的『UVB + excimer: 450/700』合併醫令會判 pure_excimer（可接受，醫師會在 F2 結果上看到）。
    """
    for um in _PT_UVB_SPECIFIC_RE.finditer(t):
        nxt_exc = _PT_EXCIMER_RE.search(t, um.end())
        window = t[um.start():nxt_exc.start() if nxt_exc else len(t)]
        if _uvb_window_has_dose(window):
            return True
    return False


def _has_uvb_or_phototherapy_treatment(text: str) -> bool:
    """text 是否有『會讓 excimer 退讓』的 UVB/光療治療訊號（給 update_uvb_in_text 的 excimer gate）：
    - UVB-specific（UVB / 紫外線 / 獨立 UV）→ True，不論有無劑量；
    - UVB / Phototherapy / UV + 劑量 → True，直接用 parser 同一個 _UVB_DOSE_RE，不會比 parser 寬鬆而漏判。
    衛教備註裡的裸 phototherapy（'avoid phototherapy days'）→ False，不擋 excimer 更新。
    """
    if not text:
        return False
    return bool(_PT_UVB_SPECIFIC_RE.search(text) or _UVB_DOSE_RE.search(text))
# 任一照光關鍵字(粗篩用,給「濾掉太舊的照光段落」逐行判斷哪些行算照光段落)
_PHOTO_ANY_RE = re.compile(
    r"(?:UVB|紫外線|\bUV\b|excime|準分子|photo\s*therapy|光療)", re.IGNORECASE)
# 預設:照光段落日期早於「今天 - 此月數」→ 視為已暫停,分流時忽略該段落(使用者 2026-06-23)
STALE_PHOTO_MONTHS = 2

# [2026-10-29 使用者定案] 照光行的【最後一個箭頭子句】是 hold / stop(例
# '脖子*1 excimer 1240 mj/cm2, add 10 each, MAX 1600 -> hold due to improved')= 該段已暫停:
# F1/F2/F3 整行不動(劑量、次數、日期都不改),分流時也不算進行中的醫令。
# 只看【最後一段】:'… -> hold -> 3# on (2026/6/29)' 是停過又恢復,不算暫停。
_ARROW_RE = re.compile(r"->|→")
_HELD_CLAUSE_RE = re.compile(r"\s*(?:hold|stop(?:ped)?)\b", re.IGNORECASE)


def _is_held_photo_line(line: str) -> bool:
    # 多段 excimer 的續行不重寫 excimer 字眼('scalp 600mj/cm2 (20) on (…)
    # add 30 each time, MAX 1000 -> hold'),但 _update_excimer_lines 會把它當同一筆醫令改 →
    # 長得像 excimer 續行(劑量+加量+上限齊全)的行也要判暫停。
    if not (_PHOTO_ANY_RE.search(line) or _looks_like_excimer_continuation(line)):
        return False
    parts = _ARROW_RE.split(line)
    if len(parts) < 2 or not _HELD_CLAUSE_RE.match(parts[-1]):
        return False
    # 同一行還寫了藥物劑量('…, MTX 3# -> hold')→ hold 可能指的是藥,不是照光 →
    # 不當暫停(維持原本行為),免得把進行中的照光整行遮掉。
    return not _DRUG_DOSING_RE.search(line)


def _split_keep_line_ends(text: str) -> list:
    """切行並保留各行的換行字元(\\r\\n / \\r / \\n);''.join 回去就是原文。"""
    return re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$", text)


# 暫停的【excimer 行/續行】不能遮成空白:_update_excimer_lines 把空行
# 當「這筆 excimer 醫令到此結束」,暫停行後面仍在做的續行('back 700mj/cm2 …')就會被漏掉
# (甚至把原本該擋下的「距上次太近」變成照常寫回)。改填這個私用字元:多段 excimer 迴圈
# 看到它就跳過該行、但保留延續關係;它不是 \w/\s/數字,其他規則都不會把它當內容。
_HELD_KEEP_CHAIN = ""


def _is_held_chain_placeholder(line: str) -> bool:
    body = line.rstrip("\r\n")
    return bool(body) and not body.strip(_HELD_KEEP_CHAIN)


def _mask_held_photo_lines(text: str, keep_chain: bool = True) -> tuple:
    """暫停中的照光行換成【等長】遮罩(換行原樣保留)→ (遮罩後全文, 被遮的行號)。
    等長是為了讓所有以 offset/span 計的結果(含 uncertain triplets)仍對得上原文。
    excimer 行/續行用 _HELD_KEEP_CHAIN(保留多段延續),其餘用空白。
    keep_chain=False(分流副本用):一律空白 —— 分流的舊日期續行接合
    (_join_stale_excimer_date_continuations)會把非空白的佔位當成「不明的後續內容」而拒絕
    接回舊日期,讓已停掉的舊 excimer 變成「無日期進行中」→ 誤判 pure_excimer/ambiguous。"""
    if not text:
        return text or "", []
    lines = _split_keep_line_ends(text)
    held = []
    for i, line in enumerate(lines):
        body = line.rstrip("\r\n")
        if _is_held_photo_line(body):
            held.append(i)
            excimer_like = bool(_EXCIMER_MARKER_RE.search(body)
                                or _looks_like_excimer_continuation(body))
            fill = _HELD_KEEP_CHAIN if (keep_chain and excimer_like) else " "
            lines[i] = fill * len(body) + line[len(body):]
    return ("".join(lines) if held else text), held


def _months_before(d: date, months: int) -> date:
    """d 往前推 months 個月(跨年自動處理,日數超過當月則夾到月底)。純函式。"""
    total = d.year * 12 + (d.month - 1) - months
    y, m = divmod(total, 12)
    m += 1
    last = calendar.monthrange(y, m)[1]
    return date(y, m, min(d.day, last))


def _real_dates_in(text: str) -> list:
    """text 內所有【可解析且為合法日曆日】的日期(date 物件)。單一把尺,給 strip 判斷「日期是否全部
    太舊」與 _line_has_undated_active_photo 判斷「段內有無日期」共用 —— 兩邊用同一定義才不會不一致而誤丟。
    日期形狀但解析不出(_resolve_date_match 回 None)或壞月日(date() 丟 ValueError)一律不算數。"""
    out = []
    for dm in _UVB_DATE_RE.finditer(text):
        ymd = _resolve_date_match(dm)
        if ymd:
            try:
                out.append(date(*ymd))
            except ValueError:
                pass
    return out


def _join_stale_excimer_date_continuations(text: str, cutoff: date) -> str:
    """Join an explicitly linked old date for classification only, never for writing.

    HIS can put ``on`` before or after a physical newline. Do not borrow dates
    across blank lines or another treatment. An uncertain/recent continuation
    leaves the original undated Excimer marker in place so routing stays guarded.
    """
    # Match the CR/LF boundaries used by the stale filter. Other control
    # characters must remain inside a line, never hide an unknown order.
    lines = re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$", text)
    for index in range(len(lines) - 1):
        head, following = lines[index], lines[index + 1]
        if not _PT_EXCIMER_RE.search(head) or _UVB_DATE_RE.search(head):
            continue
        tail = following.lstrip(" \t")
        on = re.match(r"on\b[ \t]*", tail, re.IGNORECASE)
        if on is None and not re.search(r"\bon[ \t]*$", head.rstrip("\r\n"), re.IGNORECASE):
            continue
        date_tail = tail[on.end():] if on else tail
        date_match = _UVB_DATE_RE.match(date_tail)
        if date_match is None or _PHOTO_ANY_RE.search(following):
            continue

        # A later restart may wrap again without repeating the Excimer name.
        context = [following]
        for extra in lines[index + 2:]:
            if not extra.strip(" \t\r\n") or _PHOTO_ANY_RE.search(extra):
                break
            context.append(extra)
        # Only the linked Excimer date determines its age. A fully recognized
        # non-photo OMP/nail note below it can carry an unrelated recent date.
        dates = _real_dates_in(following)
        if (not dates or any(d >= cutoff for d in dates)
                or len(dates) != len(list(_UVB_DATE_RE.finditer(following)))):
            continue
        # Match the WHOLE supported old-date suffix; a semicolon or an omitted
        # arrow must not hide an undated order such as "continue 510" or "BIW".
        unit = r"(?:\s*m\s*j(?:\s*/\s*cm(?:2|²)?)?)?"
        clause = (r"(?:add\s+\d+" + unit + r"\s+each time"
                  r"|fixed at\s+\d+" + unit + r"|MAX\s*:?\s*\d+" + unit + r")")
        parts = re.split(r"->|→", date_tail[date_match.end():])
        if len(parts) > 2 or (len(parts) == 2 and not re.fullmatch(
                r"\s*(?:hold|stop(?:ped)?)[\s,.;]*", parts[1], re.IGNORECASE)):
            continue
        # Explicit delimiters give each clause one boundary and ensure progress,
        # avoiding exponential regex backtracking on repeated malformed clauses.
        if any(part.strip() and not re.fullmatch(clause, part.strip(), re.IGNORECASE)
               for part in re.split(r"[,;]", parts[0].strip(" \t\r\n,;."))):
            continue
        # Only unmistakable non-phototherapy history can follow this old entry.
        # Unknown lines (even a single dose/frequency) keep the original marker;
        # enumerating all possible restart orders would silently miss variants.
        omp_course = r"[WM]\d+(?:\.\d+)?\s+on\s+DATE"
        non_photo = (
            r"educate sun[- ]burn reaction and sun[- ]screen usage"
            r"|OMP\s+" + omp_course + r"(?:\s*,\s*education side effects?)?"
            r"(?:\s*(?:->|→)\s*(?:hold|re-OMP\s+" + omp_course + r"))*"
            r"|nail clipping(?: from (?:left|right) (?:great )?(?:toenail|fingernail))?"
            r" for (?:nail pathy|pathology)(?:\s*\(r/o tinea unguium\))?"
            r"(?:\s*,\s*OMP since\s*,\s*education side effects)?"
        )
        if any(not re.fullmatch(r"\s*(?:" + non_photo + r")[\s,.;]*",
                                _UVB_DATE_RE.sub("DATE", extra), re.IGNORECASE)
               for extra in context[1:]):
            continue
        joined = head.rstrip("\r\n") + " " + tail
        if _line_has_undated_active_photo(joined):
            continue
        lines[index], lines[index + 1] = joined, ""
    return "".join(lines)


def strip_stale_phototherapy_segments(text: str, today: date,
                                      months: int = STALE_PHOTO_MONTHS) -> str:
    """逐【行】判斷：有照光關鍵字、有日期、且該行所有日期都早於 (today - months 個月) → 視為已暫停，
    分流偵測時忽略整行（只供分流，【不】改處置原文）。有任一近期日期或沒日期 → 保留；非照光行一律保留。

    明確的 Excimer 日期續行先在分流副本接回；空行、其他治療或不確定的後續醫令不借用日期。

    不在同一行硬切治療段落：日期/關鍵字/劑量位置千變萬化，切錯會把還在做的治療誤丟或誤導身份別。
    「整行日期全部太舊才忽略」絕不比不忽略更不安全。
    """
    if not text or today is None:
        return text or ""
    cutoff = _months_before(today, months)
    kept = []
    for line in re.split(r"[\r\n]+", _join_stale_excimer_date_continuations(text, cutoff)):
        if _is_stale_photo_line(line, cutoff):
            continue
        kept.append(line)
    return "\n".join(kept)


def _is_stale_photo_line(line: str, cutoff: date) -> bool:
    """整行照光、日期全部早於 cutoff、【且該行沒有「無日期卻有劑量」的 active 段】→ 已暫停。
    最後那道護欄保證【絕不會比現況更不安全】:只要行內還有一段在做(有劑量、沒日期)的醫令,
    就整行保留、分類沿用現行,不會把它連同舊段一起丟掉而誤分流(Codex 指出的同行 active+舊 混合)。"""
    if not _PHOTO_ANY_RE.search(line):
        return False
    line_dates = _real_dates_in(line)
    return bool(line_dates and all(d < cutoff for d in line_dates)
                and not _line_has_undated_active_photo(line))


def latest_stale_photo_date(text: str, today: date,
                            months: int = STALE_PHOTO_MONTHS) -> Optional[date]:
    """分流時因日期太舊而被忽略的照光行中,最近的一個日期;沒有這種行回 None。

    [2026-12-16 實機] 處置寫 'UVB: 550 mj/cm2(11) on (2025/12/12) …'(年份疑似打錯)→ 整行被
    當成已停的舊療程,F2 卻說「找不到含 UVB 的內容」。只給提示文字用,不影響分流與劑量。"""
    cutoff = _months_before(today, months)
    masked, _held = _mask_held_photo_lines(text or "", keep_chain=False)
    dates = [d for line in re.split(
                 r"[\r\n]+", _join_stale_excimer_date_continuations(masked, cutoff))
             if _is_stale_photo_line(line, cutoff) for d in _real_dates_in(line)]
    return max(dates, default=None)


def _line_has_undated_active_photo(line: str) -> bool:
    """該行是否含『無日期』的照光治療段落 → 可能還在做，整行保留不丟。
    以照光關鍵字切段，只要某段【段內無日期】→ True。

    只看有沒有日期，不靠醫令字眼/數值判斷（510 mj、increase 30、x2 week、BIW… 列舉必有漏網）：
    保證絕不誤丟在做的治療，否則身份別/51019 會分流錯誤。代價：複合名稱（'UVB phototherapy'、'準分子光療'）
    會切出無日期殘段而不被忽略，偏安全方向。
    """
    marks = [m.start() for m in _PHOTO_ANY_RE.finditer(line)]
    for i, start in enumerate(marks):
        end = marks[i + 1] if i + 1 < len(marks) else len(line)
        seg = line[start:end]
        # 用【可解析且為合法日期】判斷(_real_dates_in,與下方 strip 的 line_dates 完全同一把尺)——
        # 避免「日期形狀但解析不出(補零超界 '0050/06/10')或壞月日('2024/13/40')」的字串被當成『有
        # 日期』,反而把實質無日期的在做治療誤丟。段內無合法日期 → 視為無日期 → 保留。
        if not _real_dates_in(seg):
            return True
    return False


def _line_has_undated_uvb_segment(line: str) -> bool:
    """以照光關鍵字切段、【首段從行首起】(關鍵字前的日期也算進首段)→ 有任一段無合法日期 = 該段照光沒寫
    日期(可能還在做)。與 _line_has_undated_active_photo 差在『首段含關鍵字前文字』→ 正確處理『日期寫在
    關鍵字前』(案例01實機 '(2026/05/15) UVB 500 ...';parse_uvb_line 也特別支援此格式)。否則舊 UVB 會因
    關鍵字後沒日期而被誤判成無日期 active 段而不被忽略(Codex r9)。供 _strip_stale_uvb_when_recent_excimer
    判斷舊 UVB 行是否可忽略;多段時後段日期歸前段、後段判無日期 → 偏保守(整行保留),不會誤丟。"""
    marks = [m.start() for m in _PHOTO_ANY_RE.finditer(line)]
    for i in range(len(marks)):
        seg_start = 0 if i == 0 else marks[i]
        seg_end = marks[i + 1] if i + 1 < len(marks) else len(line)
        if not _real_dates_in(line[seg_start:seg_end]):
            return True
    return False


def _strip_stale_uvb_when_recent_excimer(text: str, today: date) -> str:
    """有近期（未過 MODIFY_STALE_MONTHS=1 個月）的 excimer 時，把【整段日期都早於 1 個月的純 UVB 行】
    當作已停掉的舊 UVB → 分流時忽略，讓近期 excimer 主導。

    detect 的一般 strip 用 2 個月、update 的 stale-confirm 用 1 個月；不一致時 1-2 個月前的舊 UVB 會讓
    近期 excimer 卡住，或醫師按 Yes 誤改舊 UVB。UVB-only、excimer 也舊、同行 UVB+excimer 合併醫令 → 不動。
    """
    if not text or today is None:
        return text or ""
    cutoff = _months_before(today, MODIFY_STALE_MONTHS)
    lines = re.split(r"[\r\n]+", text)
    has_recent_excimer = any(
        _PT_EXCIMER_RE.search(ln)
        and (not _real_dates_in(ln) or any(d >= cutoff for d in _real_dates_in(ln)))
        for ln in lines)
    if not has_recent_excimer:
        return text
    kept = []
    for line in lines:
        if _PT_UVB_SPECIFIC_RE.search(line) and not _PT_EXCIMER_RE.search(line):
            dts = _real_dates_in(line)
            if (dts and all(d < cutoff for d in dts)
                    and not _line_has_undated_uvb_segment(line)):
                continue   # 純 UVB 行、日期全部早於 1 個月 → 已停掉的舊 UVB → 忽略,讓近期 excimer 主導
        kept.append(line)
    return "\n".join(kept)


def _routing_view(text: str, today: Optional[date],
                  stale_months: int = STALE_PHOTO_MONTHS) -> str:
    """分流用的處置副本(不寫回):遮掉暫停中的照光行,有 today 時再濾掉太舊的照光行。"""
    t, _held = _mask_held_photo_lines(text or "", keep_chain=False)   # 暫停中的照光行不算(見 _is_held_photo_line)
    t = t.replace(_HELD_KEEP_CHAIN, " ")   # 更新路徑傳進來的副本可能已帶佔位 → 分流一律當空白
    if today is not None:
        t = strip_stale_phototherapy_segments(t, today, stale_months)
        # [2026-06-29 Codex r8] 近期 excimer 在場時,連 1-2 個月前的舊 UVB 也忽略(與 update 的
        # MODIFY_STALE_MONTHS 一致),避免舊 UVB 把近期 excimer 卡住或誤分流成健保 UVB。
        t = _strip_stale_uvb_when_recent_excimer(t, today)
    return t


# 治療名稱(不含泛稱 phototherapy/光療):往前找病史字眼的起點只用它
_TREATMENT_NAME_RE = re.compile(r"(?:UVB|紫外線|\bUV\b|excime|準分子)", re.IGNORECASE)
_COMPOUND_NAME_GAP_RE = re.compile(r"[\s:：\-]*")


def _excimer_segment_end(line: str, marker) -> int:
    """這一段 excimer 醫令到哪裡結束 = 下一個照光字眼(另一個醫令)的開頭。

    [外審 PR #14 第 2/3 輪] 緊接在 excimer 名稱後面的泛稱('excimer phototherapy 540 …')是
    同一個醫令名稱的一部分,不算邊界;但其他位置的 'Phototherapy 600 … (7) on (…)' 是另一個
    獨立醫令(parse_uvb_line 也認它),仍是邊界 —— 否則它的日期會被算成 excimer 的日期。"""
    for m in _PHOTO_ANY_RE.finditer(line, marker.end()):
        if (_PT_GENERIC_RE.fullmatch(m.group(0))
                and _COMPOUND_NAME_GAP_RE.fullmatch(line[marker.end():m.start()])):
            continue          # 複合名稱的一部分
        return m.start()
    return len(line)


def mentions_treatment(text: str, kind: str) -> bool:
    """處置文字裡還有沒有該種照光的字眼(kind="excimer" / "uvb")。給主程式核對醫師的選擇
    是否仍對得上目標欄位(寫入後欄位不一定還是「並存」,但選的那種治療一定還在)。"""
    pattern = _PT_EXCIMER_RE if kind == "excimer" else _PT_UVB_SPECIFIC_RE
    return bool(pattern.search(text or ""))


def needs_route_choice(text: str, today: Optional[date] = None,
                       stale_months: int = STALE_PHOTO_MONTHS) -> bool:
    """【同一欄】同時有本次 UVB 醫令與進行中的 excimer 醫令，而且 excimer 不是 UVB 的同日搭配
    → 無法判斷本次做哪一個，要問醫師（2026-10-29 使用者定案）。

    detect_phototherapy_kind 對這種欄位一律回 "uvb"（不漏 key 健保），實機因此把 UVB 改了而醫師要的是 excimer。
    進行中的 excimer = 有字眼且帶劑量、不是暫停行/病史行、沒寫日期或日期在 MODIFY_STALE_MONTHS 內。
    同日搭配（同次兩種都照）沿用既有 UVB 流程，不問。
    """
    if today is None:
        today = date.today()
    t = _routing_view(text, today, stale_months)
    if not _has_dosed_uvb_specific(t):
        return False
    uvb = parse_uvb_line(t)
    uvb_date = uvb.last_date if uvb is not None else None
    cutoff = _months_before(today, MODIFY_STALE_MONTHS)
    for line in re.split(r"[\r\n]+", t):
        for marker in _EXCIMER_MARKER_RE.finditer(line):
            # 只看【這一段 excimer】自己的日期:同一行先寫 UVB 再寫 excimer
            # 時,整行日期會含 UVB 的日期 → 誤判成同日搭配而不問。段 = 本 marker 到下一個照光字眼。
            seg_end = _excimer_segment_end(line, marker)
            seg = line[marker.start():seg_end]
            # 病史字眼常寫在 excimer 前面('previous excimer 700 …'、'Previous phototherapy: excimer
            # 700 …')→ 從上一個【治療名稱】(UVB/excimer)之後算起;泛稱 phototherapy 常是病史標題的
            # 一部分,不可當起點(外審 PR #14 第 4 輪:會把 Previous 切掉)。
            prev_end = max((m.end() for m in _TREATMENT_NAME_RE.finditer(line, 0, marker.start())),
                           default=0)
            dose = _find_excimer_dose(line, marker.end())
            if (_EXCIMER_HISTORY_HINT_RE.search(line[prev_end:seg_end]) or dose is None
                    or dose[0] >= seg_end):
                continue
            dates = _real_dates_in(seg)
            if dates and all(d < cutoff for d in dates):
                continue                  # 一個多月沒照的 excimer → 不算進行中
            if uvb_date is not None and uvb_date in dates:
                continue                  # 與 UVB 同日 → 同次兩種都照,沿用 UVB 流程
            return True
    return False


def detect_phototherapy_kind(text: str, today: Optional[date] = None,
                             stale_months: int = STALE_PHOTO_MONTHS) -> str:
    """判斷【單一欄位】屬於哪種照光，給 F2/F3 分流用。回傳：

    "uvb"          — UVB-specific（UVB/紫外線/獨立 UV）→ 健保 UVB：key 51019 + 療程，身份不動（含 excimer 並存）。
    "pure_excimer" — 有 excimer / 準分子 且無 UVB-specific → 自費：不 key 51019/療程，身份→01。
    "uvb_generic"  — 只有泛稱光療且【無劑量】（「refer for phototherapy」）。單獨出現時當 uvb，
                     但不可與別欄位的 excimer 形成歧義（見 combine_phototherapy_kinds）。
    "none"         — 都沒有。

    billing 敏感：UVB-specific 與別欄位 excimer 會判 ambiguous，交醫師。泛稱光療【帶劑量】
    （"phototherapy 500 mj/cm2"）可能是健保 UVB → 仍回 "uvb"，不可靜默分流成自費。

    傳入 today 時，先濾掉日期早於 today - stale_months 個月的照光行（見 strip_stale_phototherapy_segments）。
    """
    t = _routing_view(text, today, stale_months)
    # UVB-specific 也要【有劑量】才算本次健保 UVB；只有字眼（'Previous tx: UVB at …'）= 病史，讓 excimer 涵蓋。
    # 順序很重要：帶劑量 UVB → uvb；excimer → pure_excimer；最後才是 bare UVB → uvb_generic。
    # bare UVB 先回的話，同欄位的純 excimer 會被收斂成健保 UVB，且 update 端卡住。
    # 劑量歸屬用 _has_dosed_uvb_specific，excimer 劑量不替 bare UVB 背書。
    if _has_dosed_uvb_specific(t):
        return "uvb"
    if _PT_EXCIMER_RE.search(t):
        return "pure_excimer"
    if _PT_UVB_SPECIFIC_RE.search(t):
        # 只有 bare UVB(無劑量、無 excimer)= 病史/轉介語境 → uvb_generic;單獨一欄時 combine 收斂成 uvb。
        return "uvb_generic"
    if _PT_GENERIC_RE.search(t):
        # 帶劑量 → 像治療醫令行,當實質 UVB("uvb");無劑量 → 病史/轉介語境("uvb_generic")。
        # (此分支必【無】excimer —— 上面已先回 pure_excimer,故 _PT_DOSE_RE 全域搜不會抓到 excimer 劑量)
        return "uvb" if _PT_DOSE_RE.search(t) else "uvb_generic"
    return "none"


def _date_text(dt: date, sep: str = "/") -> str:
    """格式化日期並保留原本分隔符，sep 非 '-' 時預設用 '/'。"""
    sep = "-" if sep == "-" else "/"
    return f"{dt.year}{sep}{dt.month:02d}{sep}{dt.day:02d}"


def _has_maintain_dose(text: str) -> bool:
    return bool(re.search(r"\bmaintain(?:\s+the)?\s+dose\b(?!\s+at\s*\d)", text,
                          re.IGNORECASE))


#: 沒寫 MAX 的維持劑量行：劑量與 maintain dose 之間只能有這些，多了別的字就不猜
_MAINTAIN_FILLER_RE = re.compile(
    r"mj\s*/?\s*cm\s*[2²]?|[(（]\s*\d+\s*[)）]|\bon\b|[(（)）,，.;；:：\s]"
    r"|(?:increased?|add)\s*\d+\s*(?:mj(?:\s*/?\s*cm\s*[2²]?)?)?\s*(?:each\s+time)?\s*(?:if\s+no\s+erythema)?",
    re.IGNORECASE)
_MAINTAIN_ONLY_RE = re.compile(
    r"(?<!\w)maintain(?:\s+the)?\s+dose\b(?=\s*(?:$|[,，.;；]))", re.IGNORECASE)


_LESS_DOSE_RE = re.compile(r"\b(?:decreas|reduc|taper|lower|minus)|減量|減到|減至|減少|減為|每次減|調降|調低|降到|降至|降低|降為|(?<![\w/])[-−–]\s*\d{2,3}(?!\d)", re.IGNORECASE)


def _maintain_without_max_end(line: str, dose_end: int) -> Optional[int]:
    """沒寫 MAX、但明寫維持劑量的行，回 maintain dose 的結尾；看不懂就回 None。

    [2026-12-23 使用者實機] maintain 不會加量，上限就是現在的劑量，不必另外寫 MAX。
    「加到 1500 再 maintain dose」「maintain dose if erythema」「直到…」這類有條件的寫法意思不同，
    中間或後面多了別的字就維持原本的 PARSE_FAIL，交醫師處理。"""
    m = _MAINTAIN_ONLY_RE.search(line, dose_end)
    if m is None:
        return None
    between = line[dose_end:m.start()]
    date_m, _last = _first_resolvable_date(between, 0)
    if date_m is None:
        return None
    left = between[:date_m.start()] + " " + between[date_m.end():]
    after = line[m.end():].lstrip(" ,，.;；\t")
    if _LESS_DOSE_RE.search(after) or _DECREASE_ORDER_RE.search(after):         # 「maintain dose, decrease 50 each time」：使用者定案 2026-12-24，停下交醫師
        return None
    if _MAINTAIN_FILLER_RE.sub("", left) or re.match(r"if|when|unless|until|till|after|then|直到|如|若|等", after, re.IGNORECASE):
        return None
    return m.end()


def _less_to_do(order: Optional[str], dose: int) -> bool:
    """「reduced to 680」而現在就是 680：上次已經減好了，不是還要再減。"""
    return bool(order) and re.findall(r"\d+", order or "")[-1:] != [str(dose)]


def _says_less(segment: str, after: str, dose: int) -> bool:
    """沒有加量醫囑的行是不是明寫要減量。上限後面只看同一則醫囑，且「有紅斑才減」這類有條件的不算。

    使用者定案 2026-12-24（maintain dose 後面又寫減量就停下），劑量已達上限的行也一樣：
    以前「1500 …, decrease 50 each time, MAX 1500」會照 1500 寫成今天。"""
    if _less_to_do(_find_decrease_order(_strip_drug_dosing(segment)), dose):
        return True
    rest = re.split(r"[;；\r\n]", after, maxsplit=1)[0]
    return bool(_less_to_do(_find_decrease_order(_strip_drug_dosing(rest)), dose)
                and not re.search(r"\b(?:if|when|unless)\b|若|如", rest, re.IGNORECASE))


def _replace_count_token(src: str, old_count: int, new_count: int) -> str:
    """把第一個「(old_count)」換成「(new_count)」,保留原本的補零寬度。

    [2026-10-29 實機] 'UVB: 500 mj/cm2 (02) on (…)' 的次數寫成補零 (02):parse 讀得到
    count=2,但舊替換只找字面 '(2)' → 找不到、次數沒改 → round-trip verify 失敗 →
    F2 只跳警告不更新。(02)→(03)、(09)→(10)、(2)→(3)。"""
    return re.sub(
        r"([\(（]\s*)(0*" + str(old_count) + r")(\s*[\)）])",
        lambda mo: (f"{mo.group(1)}{str(new_count).zfill(len(mo.group(2)))}"
                    f"{mo.group(3)}"),
        src, count=1)


def _replace_uvb_dose(src: str, old_dose: int, new_dose: int) -> str:
    """Replace a structured UVB dose while preserving its original prefix."""
    match = _UVB_DOSE_RE.search(src)
    if match is None:
        return src
    try:
        if int(match.group(2)) != old_dose:
            return src
    except (TypeError, ValueError):
        return src
    return src[:match.start(2)] + str(new_dose) + src[match.end(2):]


def parse_uvb_line(text: str) -> Optional[UvbLineInfo]:
    """從 text 中找第一個 UVB 行，回 UvbLineInfo 或 None。

    獨立 field 解析，順序不限、容忍中文夾雜與同義詞：
    1. UVB 起點（UVB / Phototherapy + 劑量）
    2. MAX 終點（MAX / fixed / 固定…）：UVB 之後第一個
    3. segment = text[line_start:max_end]，從行首起才吸收得到寫在 UVB 前的日期
    4. segment 內各別找 date（AD 或民國年：paren / slashed / concat）、count（不與 date 重疊的括號數字）、increase
    5. 任一 field 缺 → None (parse_fail)
    """
    lower = text.lower()
    # [v20.18] 也接受 "uv" 簡寫 (但需 word boundary 避免誤抓 uveitis/UVA 等)
    if ("uvb" not in lower and "phototherapy" not in lower
            and not re.search(r"\buv\b", lower)):
        return None

    # 1. UVB / Phototherapy dose
    dose_m = _UVB_DOSE_RE.search(text)
    if not dose_m:
        return None
    try:
        dose = int(dose_m.group(2))
    except ValueError:
        return None
    # 劑量數字若【緊跟】上限/固定關鍵字(max / fixed / upper limit / 上限 / 固定…,
    # 即 _CEILING_KEYWORD_BEFORE_RE)→ 那是上限不是本次劑量(新 branch4 '描述+冒號' 會把 'UVB max: 1000'
    # 的 1000 誤抓成劑量)。寧可回 None(parse_fail 讓醫師手動),也絕不可拿上限當本次劑量去加減/維持。
    if _CEILING_KEYWORD_BEFORE_RE.search(text[:dose_m.start(2)]):
        return None
    keyword_text = dose_m.group(1)  # "UVB" or "Phototherapy"
    dose_start = dose_m.start()

    # 2. MAX (從 UVB 之後找) 限制在 dose 所在行 —— 否則 UVB 行沒寫 MAX 時
    #    會 borrow 下一行別的治療(excimer 等)的 MAX,把 dose/date/count 縫合成假醫令、寫回錯
    #    劑量(實測 "UVB 850 keep\nexcimer... MAX 700" → 850 被改成 700);混合病歷是常態,且
    #    round-trip verify 用同一 parser 重 parse 同樣縫合＝共享盲點照樣過,故必須在 parse 阻斷。
    #    找不到同行 MAX → 維持既有 return None(PARSE_FAIL/SILENT_SKIP)交醫師。
    _line_end = text.find("\n", dose_start)
    if _line_end == -1:
        _line_end = len(text)
    max_m = _UVB_MAX_RE.search(text, dose_start, _line_end)
    if max_m:
        try:
            max_dose = int(max_m.group(1))
        except ValueError:
            return None
        max_end = _with_date_after_max(text, dose_start, max_m.end(), _line_end)
    else:
        _maintain_end = _maintain_without_max_end(text[:_line_end], dose_m.end(2))
        if _maintain_end is None:
            return None
        max_dose, max_end = dose, _maintain_end

    # [v20.15] segment 擴到 line_start (UVB 所在行的開頭) — 日期可能寫在
    # UVB 之前 (e.g. "(2026/05/24) UVB 850 ...")
    line_start = text.rfind("\n", 0, dose_start) + 1  # 0 if not found
    segment = text[line_start:max_end]
    dose_off = dose_start - line_start  # 劑量在 segment 內的位置

    # 3. Date — 優先找「劑量之後」的日期(典型寫法 "dose (count) on (date)");
    #    找不到才回頭找劑量之前的(罕見「(date) UVB ...」寫法,v20.15 案例01 case)。否則
    #    像「UVB since (108/5/31), new UVB: 1300mj (142) on (2026/06/16)」會誤抓 since 起始
    #    日(108/5/31=民國108=2019)→ days_diff 爆大誤判 SANITY_FAIL(案例14實機 case)。
    # [UC-02] 用 finditer 逐一試到能解析(原本只試第一個形狀 match、resolve 失敗就整段放棄 →
    #  7-8 位病歷號/壞日期會讓真正合法的日期被跳過、誤當『無日期』first-time 繞過間隔防線)。
    date_m, last_date = _first_resolvable_date(segment, dose_off)
    if date_m is None:
        return None
    date_text = date_m.group(0)

    # 4. Count (segment 內第一個數字 paren，排除 date 範圍)
    # [v20.7] count 變 Optional — 沒 (N) 處置仍可更新 dose/date
    # [UC-05] count 先在【劑量之後】找 —— 否則 v20.15 segment 擴到行首後,行首清單編號「(1)」會
    #  被當次數(編號被 +1、真次數不動);劑量之前的括號數字只在劑量之後找不到時才接受。
    seg_masked = (
        segment[:date_m.start()]
        + " " * (date_m.end() - date_m.start())
        + segment[date_m.end():]
    )
    count_m = (_UVB_COUNT_RE.search(seg_masked, dose_off)
               or _UVB_COUNT_RE.search(seg_masked))
    count: Optional[int] = None
    if count_m:
        try:
            count = int(count_m.group(1))
        except ValueError:
            count = None

    # 5. Increase / add  [UC-03] 方向安全:add/increase 優先;"N each time" 前是 decrease/
    #    reduce/taper/減/降/- 一律否決(遞減醫囑不是加量,回 None → 走下方 maintain/PARSE_FAIL)。
    increase = _find_uvb_increase(segment)
    if increase is None:
        if _says_less(segment, text[max_end:_line_end], dose):
            return None
        if _has_maintain_dose(segment):
            increase = 0
        elif dose >= max_dose:
            # 劑量已達/超過 MAX 且沒寫 increase → 本就無法再加量(會被
            # cap 在 MAX)，視為 increase=0「保持」。涵蓋「keep phototherapy … to 680
            # mj/cm2 … MAX 680 due to mild pain」這類固定劑量寫法(案例04實機 case)。
            # 僅在 dose>=max 這種「無歧義」情況放寬；dose<max 仍維持 return None 的安全
            # 預設(避免醫師漏寫 increase 時程式擅自猜測)。
            increase = 0
        else:
            return None

    return UvbLineInfo(
        full_match=segment,
        dose=dose,
        count=count,
        last_date=last_date,
        increase=increase,
        max_dose=max_dose,
        span=(line_start, max_end),
        date_text=date_text,
        keyword_text=keyword_text,
        date_span=date_m.span(),   # [UC-08] date_m 是對 segment 匹配,span 直接可用
    )


def parse_uvb_partial(text: str) -> Optional[UvbLineInfo]:
    """[v20.16] 寬鬆 parse — 只需要 dose + max，date/count/increase 可缺。

    使用情境：strict parse_uvb_line 失敗時，caller 用這個試試是不是「第一次
    照光」case (有 UVB+劑量+MAX 但沒 (N)/date/increase)。
    回 UvbLineInfo 時 last_date/increase 可能是 None。
    """
    lower = text.lower()
    # [v20.18] 也接受 "uv" 簡寫 (但需 word boundary 避免誤抓 uveitis/UVA 等)
    if ("uvb" not in lower and "phototherapy" not in lower
            and not re.search(r"\buv\b", lower)):
        return None

    dose_m = _UVB_DOSE_RE.search(text)
    if not dose_m:
        return None
    try:
        dose = int(dose_m.group(2))
    except ValueError:
        return None
    # 同 parse_uvb_line:劑量緊跟上限/固定關鍵字 → 是上限不是劑量 → 不解析。
    if _CEILING_KEYWORD_BEFORE_RE.search(text[:dose_m.start(2)]):
        return None
    keyword_text = dose_m.group(1)
    dose_start = dose_m.start()

    # [UC-01] 同 parse_uvb_line:MAX 限 dose 所在行,不跨行縫合(此為 strict 失敗的 fallback,
    #  不修同樣會從這條路徑把下一行別的治療的 MAX 縫進來)。
    _line_end = text.find("\n", dose_start)
    if _line_end == -1:
        _line_end = len(text)
    max_m = _UVB_MAX_RE.search(text, dose_start, _line_end)
    if not max_m:
        return None
    try:
        max_dose = int(max_m.group(1))
    except ValueError:
        return None
    max_end = _with_date_after_max(text, dose_start, max_m.end(), _line_end)

    line_start = text.rfind("\n", 0, dose_start) + 1
    segment = text[line_start:max_end]
    dose_off = dose_start - line_start

    # Optional date [UC-02] 同 parse_uvb_line 用 finditer 試到能解析(避免壞日期/病歷號讓可解析的
    #  日期被跳過 → 誤當無日期 first-time)。
    date_m, resolved_date = _first_resolvable_date(segment, dose_off)
    last_date: Optional[date] = resolved_date
    date_text = date_m.group(0) if date_m else ""

    # Optional count (mask date span if any) [UC-05] count 先在劑量之後找,避免行首編號被當次數。
    if date_m:
        seg_masked = (segment[:date_m.start()]
                      + " " * (date_m.end() - date_m.start())
                      + segment[date_m.end():])
    else:
        seg_masked = segment
    count_m = (_UVB_COUNT_RE.search(seg_masked, dose_off)
               or _UVB_COUNT_RE.search(seg_masked))
    count: Optional[int] = None
    if count_m:
        try:
            count = int(count_m.group(1))
        except ValueError:
            count = None

    # Optional increase  [UC-03] 方向安全 helper(遞減不當加量、add 優先於「劑量 each time」)
    increase: Optional[int] = _find_uvb_increase(segment)

    return UvbLineInfo(
        full_match=segment,
        dose=dose,
        count=count,
        last_date=last_date,
        increase=increase,
        max_dose=max_dose,
        span=(line_start, max_end),
        date_text=date_text,
        keyword_text=keyword_text,
        date_span=date_m.span() if date_m else None,   # [UC-08] 同 parse_uvb_line
    )


# ── 劑量計算 ──
def _floor_to_10(value: float) -> int:
    """下十推到 10 倍數: 432→430, 435→430, 437.5→430"""
    return int(math.floor(value / 10) * 10)


def compute_new_dose(*, dose: int, increase: int, max_dose: int,
                     days_diff: int) -> Optional[int]:
    """[v20.10] 依天數差算新劑量。

    days_diff < 2 (即同日或隔天) → 回 None (caller 跳警告)
    其他天數差一定有 int 回值。所有 decay 結果不低於 MIN_DECAY_DOSE (250)。
    """
    if days_diff < TOO_CLOSE_DAYS:                  # 同日或隔天 → 太密集
        return None
    if days_diff < SAME_DOSE_DAYS:                  # 2-6 天 → +increase, cap MAX
        return min(dose + increase, max_dose)
    if days_diff == SAME_DOSE_DAYS:                 # 7 天剛好 → 保持
        return dose
    # [safety] decay/long-gap 結果一律夾在 [.., dose, max_dose]：MIN_DECAY_DOSE(250)
    # 下限在 dose 或 max_dose 低於 250 時，會讓「衰退」反而回傳高於當前劑量/超過
    # 上限的值（照光過量風險）。min(.., dose, max_dose) 確保衰退永遠不增量、不超
    # 上限。正常情況(max_dose=800、dose≥250)此夾值不改變結果。
    if days_diff <= DECAY_75_UPPER:                 # 8-14 天 → ×0.75
        decayed = _floor_to_10(dose * DECAY_75_FACTOR)
        return min(max(decayed, MIN_DECAY_DOSE), dose, max_dose)
    if days_diff <= DECAY_50_UPPER:                 # 15-21 天 → ×0.5
        decayed = _floor_to_10(dose * DECAY_50_FACTOR)
        return min(max(decayed, MIN_DECAY_DOSE), dose, max_dose)
    return min(LONG_GAP_DOSE, dose, max_dose)       # > 21 天 → 250(夾上限/當前)


# ── 寫回行內容 ──
def format_uvb_line(original: UvbLineInfo, *, new_dose: int,
                    new_count: Optional[int], today: date) -> str:
    """產生新的 UVB 行內容，shape 維持跟 original 一樣。

    替換 dose / count / date 三個值，其餘 (mj/cm2 / on / increase X / MAX:Y /
    W2 / W5M 等後綴) 全部保留。

    [v20.7] new_count=None → 不替換 count (處置原本就沒寫 (N))。
    [v20.15] 支援 Phototherapy keyword + ROC 民國日期格式 (slashed/concat)
    + date 可能在 UVB 之前 (full_match 已擴到 line_start)。
    """
    # 從 original.full_match 抓出原本的 3 個欄位字串位置 → 用 str.replace 替換
    # 不用 regex 替換是因為要保持其他空白格式
    src = original.full_match

    # 1. 替換日期（必須最先換：span 是相對原始 full_match 的 offset，dose/count 替換會改變長度；
    #    新日期含分隔符或為 7 位數，不會匹配 count pattern）。用 original.date_text 對應同 format 寫回。
    #    優先用 parse 時記下的 date_span：行內同值日期出現兩次時 str.find 會換錯一個，
    #    殘留的舊日期再被 Step C 湊成幽靈 triplet（count+2）。
    #    span 內容與 date_text 不符（手工構造的 UvbLineInfo）→ 退回 find。
    _date_done = False
    if original.date_text:
        new_date_text = _today_in_format(today, original.date_text)
        ds = original.date_span
        if (ds and 0 <= ds[0] < ds[1] <= len(src)
                and src[ds[0]:ds[1]] == original.date_text):
            src = src[:ds[0]] + new_date_text + src[ds[1]:]
        else:
            idx = src.find(original.date_text)
            if idx >= 0:
                src = (src[:idx] + new_date_text
                       + src[idx + len(original.date_text):])
            else:
                src = src.replace(original.date_text, new_date_text, 1)
        _date_done = True

    # 2. 替換 dose：找原 dose 數字第一次出現 (在 UVB 之後)
    #    使用 regex 因為要對齊「UVB 520」這個 pattern，不能誤改 "(11)" 的 11
    #    [v20.2] 允許「UVB:」冒號 — 跟 parse regex 一致
    #    [v20.18] 接受 "UV" 簡寫 — 跟 _UVB_DOSE_RE 一致
    src = _replace_uvb_dose(src, original.dose, new_dose)

    # 3. 替換 count: (N) → (N+1) — 僅當原本有 count 且傳入 new_count
    # \u53EA\u66FF\u63DB\u3010\u95DC\u9375\u5B57\u4E4B\u5F8C\u3011\u7684 (N):\u771F\u6B21\u6578\u5728\u5291\u91CF\u4E4B\u5F8C\u3001\u884C\u9996\u6E05\u55AE\u7DE8\u865F\u300C(1)\u300D\u5728\u95DC\u9375\u5B57
    #  \u4E4B\u524D\u3002count \u503C\u525B\u597D\u7B49\u65BC\u884C\u9996\u7DE8\u865F\u6642(\u5982 '(1) UVB 500 (1)'),\u4E0D\u9650\u4F4D\u7F6E\u6703\u628A\u884C\u9996 (1) \u8AA4\u6539\u6210 (2)\u3001
    #  \u771F\u6B21\u6578\u4E0D\u52D5\u3002\u7528\u95DC\u9375\u5B57\u4F4D\u7F6E\u5207\u958B,\u53EA\u5728 tail \u66FF\u63DB\u7B2C\u4E00\u500B\u3002
    if original.count is not None and new_count is not None:
        _kw = original.keyword_text or "UVB"
        _kpos = src.lower().find(_kw.lower())
        _from = _kpos if _kpos >= 0 else 0
        src = src[:_from] + _replace_count_token(src[_from:], original.count, new_count)

    # 日期已於步驟 1 換完 → 完成
    if _date_done:
        return src

    # Fallback (老舊 caller 沒填 date_text) — 用零填充 AD format
    old_y = original.last_date.year
    old_m = original.last_date.month
    old_d = original.last_date.day
    with_paren_re = (
        rf"([\(（]\s*){old_y}([/-])0?{old_m}([/-])0?{old_d}"
        rf"(\s*[\)）])"
    )
    if re.search(with_paren_re, src):
        src = re.sub(
            with_paren_re,
            lambda mo: (f"{mo.group(1)}"
                        f"{_date_text(today, mo.group(2))}"
                        f"{mo.group(4)}"),
            src,
            count=1,
        )
    else:
        bare_re = rf"\b{old_y}([/-])0?{old_m}([/-])0?{old_d}\b"
        src = re.sub(
            bare_re,
            lambda mo: _date_text(today, mo.group(1)),
            src,
            count=1,
        )

    return src


# ── 主入口 ──
@dataclass
class UvbUpdateResult:
    """處理結果，給 caller 決定後續流程。"""
    action: str                          # UvbAction.*
    new_text: Optional[str] = None       # action=UPDATED 時的整段處置新 text
    new_dose: Optional[int] = None       # 新劑量
    new_count: Optional[int] = None      # 新次數
    last_date: Optional[date] = None     # 原日期 (給警告 dialog 顯示)
    days_diff: Optional[int] = None      # 天數差
    parsed: Optional[UvbLineInfo] = None # 原 parse 結果 (debug 用)
    sanity_reason: Optional[str] = None  # action=SANITY_FAIL 時的失敗原因 (給警告顯示)
    confirm_reason: Optional[str] = None # [v20.12] action=CONFIRM_NEEDED 時的提問內容
    count_to_confirm: Optional[int] = None  # CONFIRM_NEEDED 是在問這個次數對不對(大於 MAX_COUNT)
    uvb_line_count: int = 0              # 處置內有幾行 UVB (≥2 給 info log)
    additional_lines_updated: int = 0    # [v20.11] 同日期額外更新的 UVB 行數
    additional_triplets_updated: int = 0 # [v20.12] 同日期非 UVB 關鍵字 triplet 額外更新數
    # [v20.13] 偵測到的「不確定 / 需要醫師確認」其他 triplet (e.g. line 1 是
    # excimer 但日期跟第一行 UVB 不同)。caller 應該跳 Yes/No 詢問是否套用。
    uncertain_other_triplets: Optional[list] = None
    # 有 excimer 段因為「不是加量醫囑」(遞減/方向不明)而【刻意沒更新】
    # 時,放該段的原文片段。caller 必須把它顯示給醫師 —— 否則醫師會以為劑量都自動處理好了,
    # 沿用未減量的原劑量。UPDATED 時代表「其他段有更新、這段沒有」,仍要提示。
    decrease_note: Optional[str] = None
    # 和主行同一天、但算不出劑量（寫了減量、沒寫上限…）所以原樣留著的照光段落原文。caller 必須告訴醫師。
    left_alone: list = field(default_factory=list)
    # Physical line index -> expected updated line, for multi-line read-back verification.
    updated_uvb_lines: Optional[dict[int, str]] = None


# 續行延續的【否決】關鍵字:明確提到「過去/之前/上次/病史/N 天前」的行,即使結構
# 完整(dose+add+MAX)也【絕不】當成當次醫令延續去改 —— 避免誤改病史/舊療程紀錄(醫療文書安全)。
# 注意只比對 'last time/visit/...' 不比對 'each time'(避免誤傷 'add N each time' 的正常醫令)。
_EXCIMER_HISTORY_HINT_RE = re.compile(
    r"\b(?:previous(?:ly)?|prior|history|hx"
    r"|last\s+(?:time|visit|dose|session|course)"
    r"|\d+\s*(?:days?|weeks?|months?|years?)\s+ago|ago)\b"
    r"|前次|上次|上回|之前|過去|先前|曾經|舊(?:的)?療程|病史",
    re.IGNORECASE,
)


def _looks_like_excimer_continuation(line: str) -> bool:
    """判斷「沒有 excimer 關鍵字、卻是前一個 excimer 醫令延續」的續行。

    實機：同一次 excimer 的不同部位分行寫，續行不重複字眼
    （'左右頭皮各一發: 600mj/cm2, add 30 each time, MAX: 1000'）。必須同時具備 (1) 劑量數字、(2) 加量關鍵字、
    (3) 上限關鍵字才算；行內出現「過去/之前/上次/病史」一律否決，絕不改動歷史文字。
    只在 flexible_dose（純自費 excimer）路徑、且緊接 excimer 段時才生效。
    """
    if _EXCIMER_HISTORY_HINT_RE.search(line):   # 病史/過去療程行 → 絕不當延續改動
        return False
    if _PT_UVB_SPECIFIC_RE.search(line):        # UVB 醫令行不是 excimer 的延續(醫師選 excimer 時也不可動)
        return False
    if _find_excimer_dose(line, 0) is None:
        return False
    if _UVB_MAX_RE.search(line) is None:
        return False
    if _UVB_INCREASE_RE.search(line) is None:
        return False
    return True


class _BigCount(Exception):
    """有個大於 MAX_COUNT 的次數，醫師還沒說對不對。"""


def _ask_big_count(count: Optional[int], confirmed: frozenset[int]) -> None:
    """要動到這個次數之前呼叫；要問就中斷整次計算，由 update_uvb_in_text 變成那一題。"""
    if count is not None and count > MAX_COUNT and count not in confirmed:
        raise _BigCount(count)


def _compute_excimer_segment_edit(
        line: str, seg_start: int, dose_bound: int, tail_start: int, today: date,
        allow_undated: bool, skip_stale: bool,
        confirmed_counts: frozenset[int] = frozenset()):
    """對 line 的一個 excimer 劑量段算更新（flexible_dose 路徑用）。

    劑量/次數限制在 [seg_start, dose_bound) 內（不可抓到下一段的）。日期/上限/加量先在本段找，
    段內沒有才退回句尾共用區 [tail_start, EOL)：既能吃兩段共用的句尾，又不會偷後一段自己的日期/上限。
    回 (edits, first_update, too_close, recognized, decrease)：
    edits 為 [((start,end), 取代字串)]，沒更新則為 []；decrease=非加量醫囑的原文片段（刻意不自動改，交醫師）；
    recognized=本段確實是「有劑量＋上限」的醫令（即使沒改），供上層判定要不要啟用續行延續。
    """
    def _seg_meta(rx):
        """段內優先；段內沒有才退回句尾共用區（僅當句尾確實在本段之後，避免自借）。

        句尾共用是刻意保留的（使用者要求兩段都遞增），實機：
        'excimer light 580mJ (151) for 嘴周圍, excimer light 440mJ (147) for 右下耳,
        on (日期) add 10mJ each time fixed at 700mJ'
        禁止前段借用的話 580 就不會更新。借到的日期一樣要過 too_close/stale/>2年/次數範圍/MIN_DOSE 的防呆。
        """
        m = rx.search(line, seg_start, dose_bound)
        if m is None and tail_start > dose_bound:
            m = rx.search(line, tail_start)
        return m

    def _seg_maintain():
        """maintain-dose(維持不加量)也要限本段(＋句尾共用區),否則某一段寫了
        maintain 會把【其他段】的 add 也壓掉(該段本應遞增卻被誤留原劑量)。"""
        if _has_maintain_dose(line[seg_start:dose_bound]):
            return True
        return tail_start > dose_bound and _has_maintain_dose(line[tail_start:])

    date_m = _seg_meta(_UVB_DATE_RE)
    max_m = _seg_meta(_UVB_MAX_RE)
    # [2026-07-25 審查 病人安全] 原本用方向盲的 _UVB_INCREASE_RE:
    # 「decrease 50 each time」「reduce dose by 50 each time」都會被讀成 +50
    # (實測 excimer 600 → 650,醫囑寫的是【減】50 → 100 mj 反向誤差),而 excimer
    # 寫回【沒有回讀驗證、也不跳確認框】。UC-03 早就做了方向安全的 _find_uvb_increase,
    # 當時註解只寫「excimer 多段路徑另有自己的 _seg_meta,不動」——那記錄的是修正範圍,
    # 不是安全論證。改為與 UVB 路徑共用同一個判定。
    inc_m = _seg_meta(_UVB_INCREASE_RE)
    dose_info = _find_excimer_dose(
        line, seg_start, date_span=(date_m.span() if date_m else None))
    # 劑量必須落在本段範圍內 —— 否則本段其實沒劑量(下一個 marker 段才有)→ 不處理。
    if dose_info is not None and dose_info[0] >= dose_bound:
        dose_info = None
    # 方向判定的搜尋範圍必須與 _seg_meta 同語意(段內優先、段內沒有才退回句尾共用區),
    # 否則 figure 3 的前段會因為加量字樣寫在句尾而被誤判成遞減 → 停止更新(退步)。
    # 需要劑量位置才能判斷「上限是不是子句收尾」,故排在 dose_info 之後。
    _inc_safe, _decrease_text = _direction_safe_increase(
        line, seg_start, dose_bound, tail_start,
        dose_end=dose_info[1] if dose_info else None)
    # recognized:本段有劑量＋上限結構 → 是一段真的照光劑量醫令(啟用續行延續的依據)。
    recognized = dose_info is not None and max_m is not None
    if _decrease_text:
        # 遞減醫囑:不動這段(recognized 仍為 True —— 它確實是一段照光劑量醫令,
        # 只是我們刻意不自動改),並【回報上層】。只回空 edits 不夠:上層會變成
        # NO_UVB_LINE,呼叫端只寫 log 就繼續往下跑,醫師看不到任何提示 → 可能沿用未減量的
        # 原劑量。必須一路傳回 update_uvb_in_text 轉成 SANITY_FAIL(呼叫端會跳警告窗)。
        logging.warning("[uvb] excimer 段的「%s」未判定為加量醫囑 → 不自動更新劑量,交醫師手動調整", _decrease_text)
        return [], None, None, recognized, _decrease_text
    if max_m is None or dose_info is None:
        return [], None, None, recognized, False
    dose_start, dose_end, dose = dose_info

    # 沒日期(初診/醫師沒寫日期)→ first-time:只加劑量(cap MAX),不補日期/次數(2026-06-25 user)。
    if date_m is None:
        if not allow_undated or inc_m is None or dose_start > max_m.start():
            return [], None, None, recognized, False
        try:
            max_dose = int(max_m.group(1))
            increase = _inc_safe          # 方向安全(遞減醫囑 → None)
            if increase is None:
                return [], None, None, recognized, False
        except (TypeError, ValueError):
            return [], None, None, recognized, False
        if (dose < MIN_DOSE or max_dose < MIN_DOSE
                or not (0 < increase <= 200) or dose >= max_dose):
            return [], None, None, recognized, False
        new_dose = dose if _seg_maintain() else min(dose + increase, max_dose)
        return ([((dose_start, dose_end), str(new_dose))],
                {"dose": new_dose, "count": None, "last_date": None, "days_diff": None},
                None, recognized, False)

    if dose_start > date_m.start():
        return [], None, None, recognized, False
    ymd = _resolve_date_match(date_m)
    if ymd is None:
        return [], None, None, recognized, False
    try:
        last_date = date(*ymd)
        max_dose = int(max_m.group(1))
        increase = _inc_safe if _inc_safe is not None else 0
    except (TypeError, ValueError):
        return [], None, None, recognized, False

    masked = (line[:date_m.start()]
              + " " * (date_m.end() - date_m.start())
              + line[date_m.end():])
    # 次數(N)限制在本段起點~min(下一段起點, 日期起點) —— 不可抓到下一段的次數或日期後的數字。
    count_upper = min(dose_bound, date_m.start())
    count_m = _UVB_COUNT_RE.search(masked, seg_start, count_upper)
    count = int(count_m.group(1)) if count_m else None
    days_diff = (today - last_date).days

    # 先擋真正無效/太久遠/舊段(靜默略過,跟原本一樣)
    if (dose < MIN_DOSE or max_dose < MIN_DOSE
            or increase < 0 or increase > 200
            or (count is not None and not (1 <= count <= COUNT_LIMIT))
            # >2 年(MAX_GAP_DAYS)一律不動 —— 即使 skip_stale(Yes),
            # 太久遠的紀錄可能跑錯病人,與 UVB 路徑的硬停一致,不可照舊更新。
            or days_diff > MAX_GAP_DAYS
            # 1 個月門檻才受 skip_stale 控制:正常路徑略過舊段;Yes 後照舊紀錄更新。
            or (not skip_stale
                and last_date < _months_before(today, MODIFY_STALE_MONTHS))):
        return [], None, None, recognized, False
    # [2026-06-25 user] 日期距今 < 2 天(當天又按一次)→ 不加劑量,但記下 days_diff 讓上層跳
    # 「距上次太近」、不設身份。負值(未來日期)維持原本靜默略過(too_close 回 None)。
    if days_diff < TOO_CLOSE_DAYS:
        return [], None, (days_diff if 0 <= days_diff else None), recognized, False

    new_dose = compute_new_dose(
        dose=dose, increase=increase, max_dose=max_dose, days_diff=days_diff)
    if new_dose is None:
        return [], None, None, recognized, False
    _ask_big_count(count, confirmed_counts)
    if _seg_maintain():
        new_dose = min(new_dose, dose)
    new_count = count + 1 if count is not None else None

    edits = [
        ((dose_start, dose_end), str(new_dose)),
        (date_m.span(), _today_in_format(today, date_m.group(0))),
    ]
    if count_m is not None and new_count is not None:
        edits.append((count_m.span(1),
                      str(new_count).zfill(len(count_m.group(1)))))
    return (edits,
            {"dose": new_dose, "count": new_count,
             "last_date": last_date, "days_diff": days_diff},
            None, recognized, False)


def _update_excimer_lines(text: str, today: date,
                          allow_undated: bool = False,
                          skip_stale: bool = False,
                          flexible_dose: bool = False,
                          companion_only: bool = False,
                          companion_date: Optional[date] = None,
                          confirmed_counts: frozenset[int] = frozenset(),
                          ) -> tuple[str, int, Optional[dict], Optional[int],
                                     Optional[str]]:
    """Update structured excimer lines independently from UVB lines.

    回傳 (新文字, 更新段數, 第一筆更新摘要, too_close_days, decrease_seen)。
    decrease_seen=非加量醫囑的原文片段（該段刻意不動），上層必須讓醫師看到，不可靜默。
    too_close_days 非 None = 有日期距今 < 2 天的段，上層應跳「距上次太近」、不加劑量、不設身份。

    flexible_dose=True（只給純自費 Excimer 路徑）：劑量不要求 mj 單位，並支援同行多段與續行。
    UVB 路徑的 Step D 用 False，維持嚴格 mj 比對＋單段。
    allow_undated=True（只給純自費 Excimer 路徑）：沒有日期的段也加劑量，但只改劑量、不補日期/次數
    （使用者 2026-06-25）。UVB visit 不應順手改沒日期的 excimer 行。
    skip_stale=True（使用者在確認窗按 Yes 後）：不因日期早於 1 個月而略過該段；預設一律略過。
    """
    lines = text.splitlines(keepends=True)
    updated = 0
    first_update: Optional[dict] = None
    too_close_days: Optional[int] = None
    decrease_seen: Optional[str] = None

    if flexible_dose:
        # 【純自費 Excimer F2/F3 多段】[2026-07-09 案例05實機]原本每個處置欄只改「第一個 excimer
        # 關鍵字後的第一個劑量」→ 同一行第二段(圖三 440)、沒重複關鍵字的續行(圖一 middle neck、
        # 圖二 頭皮)漏改。改為:逐行取【所有】excimer marker 各自成段(劑量限本段、日期/上限/加量
        # 可共用句尾);無 marker 但結構完整(dose+increase+MAX)且緊接 excimer 段的續行也視為延續。
        last_seg_was_excimer = False
        for index, line in enumerate(lines):
            if _is_held_chain_placeholder(line):
                continue   # 暫停中的 excimer 行:不改,但不中斷前後的延續(見 _HELD_KEEP_CHAIN)
            markers = list(_EXCIMER_MARKER_RE.finditer(line))
            if markers:
                segments = [
                    (m.end(),
                     markers[mi + 1].start() if mi + 1 < len(markers) else len(line))
                    for mi, m in enumerate(markers)
                ]
                # 句尾共用區起點 = 最後一個 marker 之後(前面各段若自己沒日期/上限/加量才退回這裡借)。
                tail_start = markers[-1].end()
            elif last_seg_was_excimer and _looks_like_excimer_continuation(line):
                segments = [(0, len(line))]
                tail_start = 0   # 續行單段:整行即本段,不需要句尾借用
            else:
                last_seg_was_excimer = False  # 非 excimer 行 → 中斷延續,不跨越誤改
                continue

            line_edits: dict = {}   # span → 取代字串;同 span(共用日期)自動去重
            line_recognized = False
            for seg_start, dose_bound in segments:
                edits, seg_first, seg_too_close, recognized, seg_decrease = \
                    _compute_excimer_segment_edit(
                        line, seg_start, dose_bound, tail_start,
                        today, allow_undated, skip_stale, confirmed_counts)
                if recognized:
                    line_recognized = True
                if seg_decrease and not decrease_seen:
                    decrease_seen = seg_decrease
                if seg_too_close is not None and too_close_days is None:
                    too_close_days = seg_too_close
                if not edits:
                    continue
                for span, replacement in edits:
                    line_edits[span] = replacement
                updated += 1
                if first_update is None and seg_first is not None:
                    first_update = seg_first
            # 只有本行確實是「有劑量＋上限」的照光劑量醫令才啟用/維持續行延續 ——
            # 純提及 excimer(如 'discuss excimer treatment',無劑量)不可讓下一個不相關的
            # dose+increase+MAX 行被當成延續而誤改。
            last_seg_was_excimer = line_recognized
            if line_edits:
                new_line = line
                for (start, end), replacement in sorted(line_edits.items(), reverse=True):
                    new_line = new_line[:start] + replacement + new_line[end:]
                lines[index] = new_line

        return "".join(lines), updated, first_update, too_close_days, decrease_seen

    # 【健保 UVB visit Step D】flexible_dose=False —— 維持既有保守單段行為:嚴格 _EXCIMER_DOSE_RE
    # (要求 mj 單位)、每行只認第一個 marker 後的第一個劑量,不擴充多段(不動 UVB visit 順手動
    # excimer 的既有行為)。此路徑目前只被 UVB Step D 以預設參數呼叫。
    for index, line in enumerate(lines):
        _markers = list(_EXCIMER_MARKER_RE.finditer(line))
        marker = _markers[0] if _markers else None
        if marker is None:
            continue
        date_m = _UVB_DATE_RE.search(line, marker.end())
        max_m = _UVB_MAX_RE.search(line, marker.end())
        _dm = _EXCIMER_DOSE_RE.search(line, marker.end())
        dose_info = ((_dm.start(1), _dm.end(1), int(_dm.group(1)))
                     if _dm else None)
        inc_m = _UVB_INCREASE_RE.search(line, marker.end())
        # 同上:方向安全判定(遞減醫囑不得被讀成加量)。
        # 這條嚴格路徑在一般 UVB 就診的 Step D 也會被走到,且它【只處理第一個 marker 段】,
        # 所以方向判定也必須以第二個 marker 為上界 —— 否則同行第二段的 "increase 20" 會被
        # 第一段(寫著 decrease 50)借去,實測把 600 寫成 620:遞減醫囑直接變成加量。
        # 範圍語意與 flexible 路徑共用同一個 helper(段內優先、段內沒有才退回句尾共用區)。
        _seg_end = _markers[1].start() if len(_markers) > 1 else len(line)
        _tail_start = _markers[-1].end() if len(_markers) > 1 else None
        _inc_safe, _seg_decrease = _direction_safe_increase(
            line, marker.end(), _seg_end, _tail_start,
            dose_end=dose_info[1] if dose_info else None)
        if _seg_decrease:
            logging.warning("[uvb] excimer(嚴格)段的「%s」未判定為加量醫囑 → 不自動更新劑量", _seg_decrease)
            if not decrease_seen:
                decrease_seen = _seg_decrease
            continue                       # 遞減醫囑:同上,不動、交醫師
        if max_m is None or dose_info is None:
            continue
        dose_start, dose_end, dose = dose_info

        # 沒日期(像初診/醫師沒寫日期,例:"excimer 510 mj/cm2 increase 30 ... max 800")→
        # 同一般 UVB 的 first-time:只加劑量(cap MAX),【不補日期、不補次數】(2026-06-25 user)。
        if date_m is None:
            if (companion_only or not allow_undated or inc_m is None
                    or dose_start > max_m.start()):
                continue
            try:
                max_dose = int(max_m.group(1))
                increase = _inc_safe
                if increase is None:
                    continue
            except (TypeError, ValueError):
                continue
            if (dose < MIN_DOSE or max_dose < MIN_DOSE
                    or not (0 < increase <= 200) or dose >= max_dose):
                continue
            new_dose = dose if _has_maintain_dose(line) else min(dose + increase, max_dose)
            lines[index] = line[:dose_start] + str(new_dose) + line[dose_end:]
            updated += 1
            if first_update is None:
                first_update = {"dose": new_dose, "count": None,
                                "last_date": None, "days_diff": None}
            continue

        if dose_start > date_m.start():
            continue

        ymd = _resolve_date_match(date_m)
        if ymd is None:
            continue
        try:
            last_date = date(*ymd)
            max_dose = int(max_m.group(1))
            increase = _inc_safe if _inc_safe is not None else 0
        except (TypeError, ValueError):
            continue
        # 醫師在並存視窗選了 UVB:只更新【這一段自己的日期】與 UVB 同一天的
        # excimer(同次兩種都照);同一行別段的日期不算數,另有日期的本次沒照,一律不動。
        if companion_only and last_date != companion_date:
            continue

        masked = (line[:date_m.start()]
                  + " " * (date_m.end() - date_m.start())
                  + line[date_m.end():])
        count_m = _UVB_COUNT_RE.search(masked, marker.end(), date_m.start())
        count = int(count_m.group(1)) if count_m else None
        days_diff = (today - last_date).days

        # 先擋真正無效/太久遠/舊段(這些靜默略過,跟原本一樣)
        if (dose < MIN_DOSE or max_dose < MIN_DOSE
                or increase < 0 or increase > 200
                or (count is not None and not (1 <= count <= COUNT_LIMIT))
                # >2 年(MAX_GAP_DAYS)一律不動 —— 即使 skip_stale(Yes),
                # 太久遠的紀錄可能跑錯病人,與 UVB 路徑的硬停一致,不可照舊更新。
                or days_diff > MAX_GAP_DAYS
                # 1 個月門檻才受 skip_stale 控制:正常路徑略過舊段;Yes 後照舊紀錄更新。
                or (not skip_stale
                    and last_date < _months_before(today, MODIFY_STALE_MONTHS))):
            continue
        # [2026-06-25 user] 日期距今 < 2 天(像當天又按一次)→ 不加劑量,但記下 days_diff 讓上層
        # 跳「距上次太近」提示、不設身份(同一般 UVB 的 TOO_CLOSE)。負值(未來日期)維持原本靜默略過。
        if days_diff < TOO_CLOSE_DAYS:
            if 0 <= days_diff and too_close_days is None:
                too_close_days = days_diff
            continue

        new_dose = compute_new_dose(
            dose=dose, increase=increase, max_dose=max_dose,
            days_diff=days_diff)
        if new_dose is None:
            continue
        _ask_big_count(count, confirmed_counts)
        if _has_maintain_dose(line):
            new_dose = min(new_dose, dose)
        new_count = count + 1 if count is not None else None

        edits = [
            ((dose_start, dose_end), str(new_dose)),
            (date_m.span(), _today_in_format(today, date_m.group(0))),
        ]
        if count_m is not None and new_count is not None:
            edits.append((count_m.span(1),
                          str(new_count).zfill(len(count_m.group(1)))))
        new_line = line
        for (start, end), replacement in sorted(edits, reverse=True):
            new_line = new_line[:start] + replacement + new_line[end:]

        lines[index] = new_line
        updated += 1
        if first_update is None:
            first_update = {
                "dose": new_dose,
                "count": new_count,
                "last_date": last_date,
                "days_diff": days_diff,
            }

    return "".join(lines), updated, first_update, too_close_days, decrease_seen


def _count_uvb_lines(text: str) -> int:
    """數處置 text 內有幾行 UVB (粗略 — 每行算一次)。"""
    return sum(1 for ln in text.splitlines() if "uvb" in ln.lower())


def _detect_uncertain_triplets(text: str, today: date,
                                max_days_ago: int = 365,
                                driver_max_dose: int = 0, *,
                                require_dose_association: bool = False,
                                settled: Optional[date] = None) -> list:
    """偵測 text 中「看起來像 UVB/excimer 但日期不同於今天」的 triplet。

    第一行與同日期 triplet 更新後，剩下的 (count) ... (date) 若有 UVB-marker 又在近 1 年內，
    視為「不確定該不該更新」，caller 應該跳 Yes/No 詢問醫師。

    driver_max_dose（選填）=驅動行 MAX。capped（緊鄰前方劑量 >= 適用 MAX）且已過 SAME_DOSE_DAYS 的段一律排除、
    留原樣：Yes 套用會把未衰退劑量標成今天；與 Step C 的不-bump 守衛成對，見迴圈內註解。

    Returns list of dicts:
    [{'line': str, 'count': int, 'date': date, 'days_ago': int,
    'span': (start, end), 'original_seg': str, 'replacement': str}, ...]
    replacement 內含 count+1, date→today（供 caller Yes 時 apply）。
    """
    out = []
    for m in _TRIPLET_RE.finditer(text):
        try:
            seg_date = date(int(m.group(3)), int(m.group(4)),
                            int(m.group(5)))
        except (ValueError, TypeError):
            continue
        # 今天的 date (已經被 step A/B/C 更新) 跳過
        if seg_date == today:
            continue
        # 未來日期跳過 (異常)
        if seg_date > today:
            continue
        # 和主行同一天的 UVB 段在 Step C 已經決定好（更新，或留原樣並告訴醫師），不可再問一次
        if seg_date == settled and not _EXCIMER_MARKER_RE.search(
                text, text.rfind("\n", 0, m.start()) + 1, m.start()):
            continue
        # 太舊跳過 (> 1 年 — 歷史紀錄)
        days_ago = (today - seg_date).days
        if days_ago > max_days_ago:
            continue
        # 早於 1 個日曆月的舊段 → 視為「已暫停、忽略不修改」,不再當成
        # 「不確定、要問醫師」(否則被驅動行重選略過的舊行又會跳 Yes/No,違背忽略舊行的意圖)。
        if seg_date < _months_before(today, MODIFY_STALE_MONTHS):
            continue
        # marker 必須同行 (不跨 newline) — 避免誤抓不相關內容
        line_start = text.rfind("\n", 0, m.start()) + 1
        line_end = text.find("\n", m.end())
        if line_end == -1:
            line_end = len(text)
        line_text = text[line_start:line_end]
        if not _UVB_MARKER_RE.search(line_text):
            continue
        if require_dose_association and not re.search(
                r"\d+\s*mj(?:/cm2?)?\s*$", text[line_start:m.start()], re.IGNORECASE):
            continue  # A line-wide UVB mention cannot make medication triplets phototherapy.
        try:
            old_count = int(m.group(1))
        except ValueError:
            continue
        if not (1 <= old_count <= MAX_COUNT):
            continue
        # 與 Step C 同款守衛:(count) 與配對 (日期) 之間夾另一個
        # 裸日期 → 配對歸屬不明,不納入 uncertain(否則 Step C 跳過的幽靈 triplet 會
        # 變成 Yes/No 問醫師,按 Yes 又 kept-dose 再 bump 一次)。
        if _DATE_LIKE_IN_MIDDLE_RE.search(m.group(2)):
            continue
        # capped（緊鄰劑量 >= 適用 MAX）且已進衰減區（>7 天）的段：排除、留原樣交醫師手動，與 Step C 一致。
        # 須逐 triplet 取「緊鄰該 triplet 前方的劑量」，不可拿整行 primary dose 判 capped
        # （primary 500<800 + 續行 800 會誤放行）。適用 MAX=該行自己的；行內沒有就用驅動行的。
        # 其他進衰減區的段要【連劑量一起算好】（病人安全）：只改 count/date 會把未衰減的舊劑量標成今天照的，
        # 8-14 天應 ×0.75、15-21 天 ×0.5、>21 天 250，照原劑量給就是過量。
        # 衰減桶的 compute_new_dose 不使用 increase，所以不知道也算得準；拿不到劑量或 MAX 就不猜、不納入。
        decay_span_start = None
        decay_new_dose = None
        decay_old_dose_text = ""
        if days_ago > SAME_DOSE_DAYS:
            _prefix_start = max(line_start, m.start() - 32)
            dose_prefix = text[_prefix_start:m.start()]
            trip_dose_m = re.search(
                r"(\d+)\s*mj(?:/cm2?)?\s*$", dose_prefix, re.IGNORECASE)
            # 這個數字也可能是【上限或目標】而不是目前劑量:
            # 「UVB increase to 600 mj/cm2 (5) …」的 600 是醫師要達到的目標,
            # 拿去算衰減會把它改寫成 450,直接破壞醫囑。與主解析路徑套同一組守衛。
            if trip_dose_m is not None and _CEILING_KEYWORD_BEFORE_RE.search(
                    dose_prefix[:trip_dose_m.start(1)]):
                trip_dose_m = None      # → 走 dose_not_recalculated 警示路徑
            _lp = parse_uvb_line(line_text) or parse_uvb_partial(line_text)
            _applicable_max = ((_lp.max_dose if _lp is not None else 0)
                               or driver_max_dose)
            if trip_dose_m is not None and _applicable_max:
                _trip_dose = int(trip_dose_m.group(1))
                if _trip_dose >= _applicable_max:
                    continue    # [UC-07] capped 段維持排除(衰減會低於已 cap 的劑量)
                _decayed = compute_new_dose(dose=_trip_dose, increase=0,
                                            max_dose=_applicable_max,
                                            days_diff=days_ago)
                if _decayed is not None and _decayed < _trip_dose:
                    _cand_start = _prefix_start + trip_dose_m.start(1)
                    # span 往左擴到劑量數字 → 不可與前一個 triplet 的 span 重疊
                    # (apply_uncertain_updates 由後往前套,重疊會把文字切壞)。
                    if not (out and _cand_start < out[-1]['span'][1]):
                        decay_span_start = _cand_start
                        decay_new_dose = _decayed
                        decay_old_dose_text = trip_dose_m.group(1)
            # 歸屬不到該段自己的劑量（'excimer 800 upper back (37)'、'UVB (37)'）→ 無法算衰減：仍問醫師，
            # 但標記 dose_not_recalculated，呼叫端必須說明「這幾行的劑量不會重算」。
            # 只有 (count) 緊鄰前方就是一個日期（中間只隔標點/空白，"on(date), (count)"）才跳過：它已有自己的日期，
            # 不該再跟後方別欄位的日期（"acitretin w7-9 on (date)"）湊成一對。
            # 日期與 count 之間夾了別的字（"(date), excimer (count)"）仍是合法的第二療程，要保留。
        pre = text[max(line_start, m.start() - 24):m.start()]
        _pre_dates = list(_UVB_DATE_RE.finditer(pre))
        if _pre_dates and re.fullmatch(
                r"[\s,，、.。:：)）]*", pre[_pre_dates[-1].end():]):
            continue
        # 構造 "Yes 時" 套用的新 segment: count+1, date→today
        rep = m.group(0)
        rep = _replace_count_token(rep, old_count, old_count + 1)
        rep = re.sub(
            rf"([\(\uFF08]\s*){seg_date.year}([/-])0?{seg_date.month}([/-])0?{seg_date.day}(\s*[\)\uFF09])",
            lambda mo: f"{mo.group(1)}{_date_text(today, mo.group(2))}{mo.group(4)}",
            rep,
            count=1,
        )
        seg_span = m.span()
        if decay_span_start is not None and decay_new_dose is not None:
            # 把替換段往左擴到劑量數字,並把劑量換成衰減後的值。
            seg_span = (decay_span_start, m.end())
            rep = (str(decay_new_dose)
                   + text[decay_span_start + len(decay_old_dose_text):m.start()]
                   + rep)
        out.append({
            'line': line_text.strip(),
            'count': old_count,
            'date': seg_date,
            'days_ago': days_ago,
            'span': seg_span,
            'original_seg': text[seg_span[0]:seg_span[1]],
            'replacement': rep,
            'old_dose': int(decay_old_dose_text) if decay_old_dose_text else None,
            'new_dose': decay_new_dose,
            'dose_not_recalculated': (days_ago > SAME_DOSE_DAYS
                                      and decay_new_dose is None),
        })
    return out


_ITEM_DOSE_RE = re.compile(r"(\d+)\s*mj(?:\s*/?\s*cm\s*[2²]?)?", re.IGNORECASE)
_ITEM_BREAK_RE = re.compile(r"[,;，；、。]|(?:^|\s)/")


@dataclass
class _Item:
    """同一行裡主要劑量之外的另一個部位。"""
    dose: Optional[int] = None
    dose_span: Optional[tuple] = None    # 劑量數字在這一行的位置
    new_dose: Optional[int] = None       # 這次該照的劑量；None = 劑量不動
    phototherapy: bool = True            # False = 看起來是藥物等別的東西
    problem: bool = False                # 算不出來，留原樣並告訴醫師
    fixed: bool = False                  # 「fixed at 1500 (8)」：固定在這個劑量
    over_max: Optional[int] = None       # 劑量已經超過這一段自己寫的上限


def _read_item(line: str, m, previous_end: int) -> _Item:
    """找「(次數) … (日期)」這一段自己的劑量：緊接在次數前面、同一小段稍前面，或次數和日期之間。"""
    before = line[previous_end:m.start()]
    breaks = list(_ITEM_BREAK_RE.finditer(before))
    chunk_start = previous_end + (breaks[-1].end() if breaks else 0)
    chunk = line[chunk_start:m.start()]
    doses = [(chunk_start, chunk, d) for d in _ITEM_DOSE_RE.finditer(chunk)]
    unitless = None if doses else _UVB_DOSE_RE.search(chunk)
    if unitless is not None and not _CEILING_KEYWORD_BEFORE_RE.search(chunk[:unitless.start(2)]):
        return _Item(dose=int(unitless.group(2)),
                     dose_span=(chunk_start + unitless.start(2), chunk_start + unitless.end(2)))
    if not doses:
        doses = [(m.start(2), m.group(2), d) for d in _ITEM_DOSE_RE.finditer(m.group(2))][:1]
    own = [(base + d.start(1), base + d.end(1), int(d.group(1))) for base, part, d in doses
           if not _EXCIMER_NONDOSE_BEFORE_RE.search(part[:d.start(1)])
           and not _CEILING_KEYWORD_BEFORE_RE.search(part[:d.start(1)])]
    ceilings = [d for _base, part, d in doses if _CEILING_KEYWORD_BEFORE_RE.search(part[:d.start(1)])]
    if len(own) == 1 and len(doses) == 1 + len(ceilings):
        start, end, dose = own[0]
        return _Item(dose=dose, dose_span=(start, end))
    if len(own) > 0 or len(doses) > 1:
        return _Item(problem=True)          # 前後兩個劑量、或劑量前面先寫了加量：不猜哪一個才是現在的
    named = bool(_PT_UVB_SPECIFIC_RE.search(chunk) or _PT_GENERIC_RE.search(chunk))
    touching = re.search(r"mj(?:\s*/?\s*cm\s*[2²]?)?\s*$", chunk, re.IGNORECASE)
    return _Item(phototherapy=bool(named or touching), fixed=bool(re.search(r"\bfix|固定", chunk, re.IGNORECASE)))


def _work_out_item(line: str, m, previous_end: int, next_start: int,
                   tail_start: int, days: int) -> _Item:
    """算同一天的另一個部位這次該照多少（使用者 2027-01-02：第二個部位也要重算）。

    規則和主行相同。加量和上限先看這一段自己寫的，沒有才看整行最後共用的那一句；
    都沒寫加量就維持，不借前一段的。衰減只用到現在的劑量，沒寫上限也算得準。"""
    item = _read_item(line, m, previous_end)
    if item.problem or not item.phototherapy:
        return item
    own_start = item.dose_span[0] if item.dose_span else m.start()
    shared = tail_start > next_start
    increase, less = _direction_safe_increase(
        line, own_start, next_start, tail_start if shared else None, dose_end=m.end())
    if less and (item.dose is None or _less_to_do(less, item.dose)):
        item.problem = True
        return item
    keep = (_has_maintain_dose(line[own_start:next_start])
            or (shared and _has_maintain_dose(line[tail_start:])))
    if item.dose is None:
        item.problem = days > SAME_DOSE_DAYS or bool(increase and days < SAME_DOSE_DAYS and not (keep or item.fixed))
        return item
    ahead = len(_INCREASE_A_RE.findall(line[previous_end:own_start]))
    if increase is None and not keep and days < SAME_DOSE_DAYS and ahead > (1 if previous_end else 0):
        item.problem = True         # 加量寫在劑量前面（同一行的第一個是前一個部位的）：不猜
        return item
    max_m = _UVB_MAX_RE.search(line, m.end(), next_start)
    if max_m is None and shared:
        max_m = _UVB_MAX_RE.search(line, tail_start)
    max_dose = int(max_m.group(1)) if max_m else None
    if (item.dose < MIN_DOSE or (max_dose is not None and max_dose < MIN_DOSE)
            or (increase is not None and increase > 200)):
        item.problem = True
        return item
    if max_dose is not None and item.dose > max_dose:
        item.over_max = max_dose
    if max_dose is None and increase and not keep and days < SAME_DOSE_DAYS:
        item.problem = True                 # 寫了要加量卻沒寫上限：單行也是停下來，不猜
        return item
    item.new_dose = compute_new_dose(
        dose=item.dose, increase=0 if keep else (increase or 0),
        max_dose=item.dose if max_dose is None else max_dose, days_diff=days)
    if item.new_dose is not None and item.new_dose < MIN_DOSE:
        item.problem = True
    return item


def _still_waiting(text: str, last_date: Optional[date], done: set) -> list:
    """和主行同一天、卻沒有更新到的 UVB 行（例如日期沒有括號，又寫了減量）。"""
    out = []
    for index, line in enumerate(text.split("\n")):
        dose_m = _UVB_DOSE_RE.search(line)
        if index in done or dose_m is None:
            continue
        _date_m, seen = _first_resolvable_date(line, dose_m.start())
        if seen is not None and seen == last_date:
            out.append(line.strip())
    return out


def apply_uncertain_updates(text: str, triplets: list) -> str:
    """[v20.13] 將 _detect_uncertain_triplets 偵測到的 triplet 套用 (count+1,
    date→today)，回新 text。

    end-to-start 套用避免 offset 失效。
    """
    if not triplets:
        return text
    out = text
    # span 從後往前套
    for t in sorted(triplets, key=lambda x: x['span'][0], reverse=True):
        s, e = t['span']
        out = out[:s] + t['replacement'] + out[e:]
    return out


def _first_time_update(parsed: UvbLineInfo, today: date,
                        uvb_lines: int, after: str = "") -> UvbUpdateResult:
    """[v20.16] 處置 UVB 行沒日期 → 當作第一次照光記錄:
      - [v20.17] dose 套用 +increase 公式 (treat as 2-6 days, min cap MAX)
      - 只更新原句已經存在的欄位
      - 原本沒有 count 或 date 時，不自行補寫

    v20.17 起此 path 是 silent — 不再需要 Yes/No 確認。
    """
    # [UC-06] first-time 原本跳過所有 sanity → 一次加 500(add 500)、或 (20260708) 被當次數 +1 都
    #  照寫。補上與 dated 路徑相同的結構把關:count 需 1..COUNT_LIMIT(大於 MAX_COUNT 的呼叫端先問過)、increase 需 0..200、dose 需
    #  >= MIN_DOSE;超出 → 不猜、回 PARSE_FAIL 交醫師。(刻意【不】套用全域 1500 上限確認 —— 醫師
    #  親手寫的 dose+max 仍視為可信,維持既有 silent first-time 設計。)
    if parsed.count is not None and not (1 <= parsed.count <= COUNT_LIMIT):
        return UvbUpdateResult(action=UvbAction.PARSE_FAIL, uvb_line_count=uvb_lines)
    if parsed.increase is not None and not (0 <= parsed.increase <= 200):
        return UvbUpdateResult(action=UvbAction.PARSE_FAIL, uvb_line_count=uvb_lines)
    if parsed.dose < MIN_DOSE:
        return UvbUpdateResult(action=UvbAction.PARSE_FAIL, uvb_line_count=uvb_lines)
    if parsed.increase is None and _says_less(parsed.full_match, after, parsed.dose):
        return UvbUpdateResult(action=UvbAction.PARSE_FAIL, uvb_line_count=uvb_lines)
    # 病人安全：MAX 低於下限就停。「MAX: 1,500 mj/cm2」的千分位逗號會讓解析只吃到 1 → 處置欄寫成「UVB 1 mj/cm2」；
    # 「fixed 3 times per week」同理寫成 3。這條「首次治療」路徑沒有回讀驗證也不跳確認框，所以一律 fail-closed。
    # 訊息只陳述程式確知的事（解析出的 MAX 低於下限）＋原文行，不猜成因去引導醫師。
    if parsed.max_dose is not None and parsed.max_dose < MIN_DOSE:
        logging.warning("[uvb] 首次治療:解析出的 MAX %s 低於下限 %s → 不自動更新,"
                        "交醫師確認", parsed.max_dose, MIN_DOSE)
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL, uvb_line_count=uvb_lines,
            sanity_reason=f"解析出的 MAX 是 {parsed.max_dose},低於下限 {MIN_DOSE}"
                          f"\n處置原文:{parsed.full_match.strip()[:200]}")
    if parsed.max_dose is not None and parsed.dose > parsed.max_dose:
        logging.warning("[uvb] 首次治療:dose %s 已超過 MAX %s → 不自動更新,交醫師確認",
                        parsed.dose, parsed.max_dose)
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL, uvb_line_count=uvb_lines,
            sanity_reason=f"目前劑量 {parsed.dose} 已超過 MAX {parsed.max_dose}")
    # 若有 increase → 套用 +increase 公式 (尊重原 MAX); 否則保持原 dose
    if parsed.increase is not None and parsed.max_dose:
        new_dose = min(parsed.dose + parsed.increase, parsed.max_dose)
    else:
        new_dose = parsed.dose
    # 最後一道:算出來的劑量本身也必須合理(理論上前面已擋完,這裡是不變式)
    if new_dose < MIN_DOSE:
        logging.warning("[uvb] 首次治療:算出的新劑量 %s 低於下限 %s → 不寫入",
                        new_dose, MIN_DOSE)
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL, uvb_line_count=uvb_lines,
            sanity_reason=f"算出的新劑量 {new_dose} 低於下限 {MIN_DOSE}")
    new_count = parsed.count + 1 if parsed.count is not None else None
    src = parsed.full_match

    # 1. 替換 dose: UVB:OLD → UVB:NEW
    # [v20.18] 接受 "UV" 簡寫 keyword
    src = _replace_uvb_dose(src, parsed.dose, new_dose)

    # 2. 原句有 count 才更新 count；沒有 date 就保持沒有 date。
    # 同 format_uvb_line:只替換關鍵字之後的 (N),避免行首清單編號被誤改。
    if parsed.count is not None and new_count is not None:
        _kw = parsed.keyword_text or "UVB"
        _kpos = src.lower().find(_kw.lower())
        _from = _kpos if _kpos >= 0 else 0
        src = src[:_from] + _replace_count_token(src[_from:], parsed.count, new_count)

    return UvbUpdateResult(
        action=UvbAction.UPDATED,
        new_text=src,  # caller 會把 segment 接回完整 text
        new_dose=new_dose,
        new_count=new_count,
        last_date=None,
        days_diff=None,
        parsed=parsed,
        uvb_line_count=uvb_lines,
    )


# 「改劑量」的 staleness 門檻:照光行日期早於『今天往前 1 個日曆月』視為舊。
# 與身份別分流的 STALE_PHOTO_MONTHS(=2,billing 用)是不同概念、各自獨立。
MODIFY_STALE_MONTHS = 1


def _first_fresh_uvb(text: str, cutoff: date) -> Optional[UvbLineInfo]:
    """回 text 中第一個『日期 >= cutoff(近期)』的 UVB 行(span 轉成全文座標);沒有則 None。

    用於多行:若排在最上面的 UVB 行是舊的(早於 1 個月),改用下面第一條近期 UVB 行來
    驅動更新——舊行因排在驅動行之前、不會被 Step A/B 動到(等於忽略不修改)。

    逐【行】嘗試 parse(而非用 parse_uvb_line 對整段 search 再前進)——
    舊行與近期行之間若夾了壞格式 / 有 dose 卻無 MAX/日期 的 UVB 殘句,parse_uvb_line 會回
    None;逐行掃才不會在那裡提早停、漏掉下面真正的近期行(codex 指出)。"""
    pos = 0
    for line in text.splitlines(keepends=True):
        p = parse_uvb_line(line)
        if (p is not None and p.last_date is not None
                and p.last_date >= cutoff):
            p.span = (p.span[0] + pos, p.span[1] + pos)   # 該行 span → 全文座標
            return p
        pos += len(line)
    return None


def _stale_confirm_result(text: str, today: date) -> "UvbUpdateResult":
    """所有照光行都早於 1 個月 → 回 CONFIRM_NEEDED(單行舊 / 多行全舊 / 單行舊 excimer)。
    confirm_reason 含「距今 N 天」字樣,讓 caller 判定為 stale 確認窗。"""
    # 只取「真的早於 1 個月」的日期當『上次照光日期』:否則若文字裡另有近期日期(像近期
    # excimer / 近期藥物日期),max(全部) 會挑到那個近期日期 → 顯示「距今 2 天 (超過 1 個月)」自相矛盾
    # (案例16實機)。改只看 stale 的日期 → 顯示的日期與「超過 1 個月」一致。
    cutoff = _months_before(today, MODIFY_STALE_MONTHS)
    dts = [d for d in _real_dates_in(text) if d <= today and d < cutoff]
    last = max(dts) if dts else None
    days = (today - last).days if last is not None else None
    if last is not None:
        reason = (f"上次照光日期 {last.strftime('%Y/%m/%d')} 距今 {days} 天 "
                  f"(超過 1 個月) — 病歷可能是舊紀錄，請確認是否真要按舊紀錄繼續更新")
    else:
        reason = "照光紀錄距今已超過 1 個月 — 請確認是否真要按舊紀錄繼續更新"
    return UvbUpdateResult(
        action=UvbAction.CONFIRM_NEEDED, confirm_reason=reason,
        last_date=last, days_diff=days, uvb_line_count=_count_uvb_lines(text))


def _all_excimer_stale(text: str, today: date) -> bool:
    """純 excimer 是否該跳『按舊紀錄確認』:【每一行】excimer 都『早於 1 個月』(全舊),
    【且】至少有一行在 2 年內(Yes 後 _update_excimer_lines 才真的能更新)。

    兩道條件:
      - 「全部 excimer 行都舊」而非「任一行舊」—— 否則「舊 excimer + 一行太近的 excimer」
        也會跳確認,Yes 後反而更新到舊行(太近的那行才是當前治療)。有近期日期、或有【無日期】
        (可能在做)的 excimer 行 → 非全舊、不跳確認。
      - 「至少一行在 2 年內」—— 否則全部 >2 年時跳了確認、Yes 卻因 MAX_GAP_DAYS 不更新,白跳窗。"""
    has_excimer = False
    has_updatable = False
    cutoff = _months_before(today, MODIFY_STALE_MONTHS)
    for line in re.split(r"[\r\n]+", text):
        if _EXCIMER_MARKER_RE.search(line):
            dts = _real_dates_in(line)
            if not dts:
                return False          # 無日期 excimer 行(可能在做)→ 非全舊
            if not all(d < cutoff for d in dts):
                return False          # 有近期日期 → 非全舊
            has_excimer = True
            if any(0 <= (today - d).days <= MAX_GAP_DAYS for d in dts):
                has_updatable = True  # 1 個月 ~ 2 年 → Yes 後可更新
    return has_excimer and has_updatable


def uvb_written_back_ok(text: str, expected_dose, expected_count,
                        today: Optional[date] = None) -> bool:
    """寫回後驗證（給 caller 用）：text 內有任一條 UVB 行 dose==expected_dose、count==expected_count
    且【日期==today】即視為寫回成功。

    1. 不能只看第一行：被更新的驅動行未必是第一條。
    2. 必須比對日期==today：否則巧合 dose/count 相同的舊行會讓寫回失敗被誤判成功。
    3. 逐行 parse：整段 search 會在壞格式或殘句那裡失敗，或把殘句 dose 跟後面行的 MAX/日期湊在一起。
    無日期（first-time）改用 parse_uvb_partial，僅在確實無日期時以 dose+count 認可。
    """
    if today is None:
        today = date.today()
    for line in text.splitlines(keepends=True):
        p = parse_uvb_line(line)
        if (p is not None and p.dose == expected_dose
                and p.count == expected_count and p.last_date == today):
            return True
    pp = parse_uvb_partial(text)
    return bool(pp is not None and pp.last_date is None
                and pp.dose == expected_dose and pp.count == expected_count)


def uvb_updated_lines_written_back_ok(text: str, expected: dict[int, str]) -> bool:
    """Verify every independently updated UVB line, not just the first dose/count."""
    lines = text.splitlines()
    for index, expected_line in expected.items():
        if index >= len(lines):
            return False
        if (re.sub(r"\s+", "", lines[index]).casefold()
                != re.sub(r"\s+", "", expected_line).casefold()):
            return False  # Also verify continuation/excimer edits and preserve medication text.
        want = parse_uvb_line(expected_line) or parse_uvb_partial(expected_line)
        got = parse_uvb_line(lines[index]) or parse_uvb_partial(lines[index])
        if want is None or got is None:
            return False
        if got.last_date is None and (_has_unparsed_date_shape(got.full_match)
                                      or _UVB_DATE_RE.search(got.full_match)):
            return False
        if any(getattr(want, field) != getattr(got, field)
               for field in ("dose", "count", "last_date", "increase", "max_dose")):
            return False
    return True


def _finish_undated_uvb_lines(text: str, result: UvbUpdateResult, today: date,
                             skip_dose_sanity: bool, skip_stale_check: bool,
                             route: Optional[str] = None,
                             confirmed_counts: frozenset[int] = frozenset()) -> UvbUpdateResult:
    """Continue after the undated driver, using each later UVB line's own rules.

    Compute everything before the caller writes. Any required confirmation or
    unsafe active line cancels the proposed combined write. Old dated history
    stays unchanged when an undated current treatment is already present.
    """
    assert result.new_text is not None and result.parsed is not None
    original = text.splitlines(keepends=True)
    working = result.new_text.splitlines(keepends=True)
    first_index = text[:result.parsed.span[0]].count("\n")
    expected = {first_index: working[first_index]}
    confirmations = []
    uncertain = []
    offset = sum(len(line) for line in working[:first_index + 1])
    for index in range(first_index + 1, len(original)):
        line = original[index]
        if (_UVB_DOSE_RE.search(line)
                or (_PT_UVB_SPECIFIC_RE.search(line)
                    and (_PT_DOSE_RE.search(line) or ":" in line or "：" in line))
                or re.search(r"Phototherapy\s*[:：]", line, re.IGNORECASE)):
            parsed = parse_uvb_line(line) or parse_uvb_partial(line)
            if (parsed is not None and parsed.last_date is None
                    and _UVB_DATE_RE.search(parsed.full_match)):
                return UvbUpdateResult(action=UvbAction.PARSE_FAIL)
            if (parsed is not None and parsed.last_date is not None
                    and parsed.last_date < _months_before(today, MODIFY_STALE_MONTHS)):
                offset += len(working[index])
                continue
            extra = update_uvb_in_text(line, today, skip_dose_sanity, skip_stale_check, route=route,
                                       _isolated_uvb=True, confirmed_counts=confirmed_counts)
            if extra.action == UvbAction.CONFIRM_NEEDED:
                confirmations.append(extra)
                offset += len(working[index])
                continue
            if extra.action != UvbAction.UPDATED or extra.new_text is None:
                if extra.action in (UvbAction.NO_UVB_LINE, UvbAction.SILENT_SKIP):
                    extra.action = UvbAction.PARSE_FAIL
                return extra
            working[index] = extra.new_text
            expected[index] = extra.new_text
            result.additional_lines_updated += 1 + extra.additional_lines_updated
            result.additional_triplets_updated += extra.additional_triplets_updated
            if extra.decrease_note:
                result.decrease_note = extra.decrease_note
            result.left_alone += extra.left_alone
            for item in extra.uncertain_other_triplets or []:
                uncertain.append({**item, "span": tuple(offset + n for n in item["span"])})
        offset += len(working[index])
    if confirmations:
        confirmation = confirmations[0]
        confirmation.confirm_reason = "\n".join(item.confirm_reason or "" for item in confirmations)
        return confirmation
    result.new_text = "".join(working)
    if len(expected) > 1:
        result.updated_uvb_lines = expected
    result.uncertain_other_triplets = uncertain or None
    return result


def update_uvb_in_text(text: str, today: Optional[date] = None,
                       skip_dose_sanity: bool = False,
                       skip_stale_check: bool = False, *,
                       _isolated_uvb: bool = False,
                       route: Optional[str] = None,
                       confirmed_counts: frozenset[int] = frozenset()) -> UvbUpdateResult:
    """主入口（見 _update_uvb_in_text_impl）。暫停中的照光行（見 _is_held_photo_line）先遮成等長空白再計算，
    整行不動、也不參與分流/驅動行選擇；算完把原行放回。

    route="excimer"：醫師在「UVB 與 Excimer 並存」視窗選了 Excimer（見 needs_route_choice）→ 只更新 excimer 行，
    找不到可更新的也【不】退回 UVB 路徑。
    route="uvb"：走 UVB 路徑但【不做 Step D】（與 UVB 同日的搭配段仍照舊一起更新）。

    confirmed_counts：醫師已經說「正確」的大次數（見 count_to_confirm）；每個數字各問一次。
    """
    if route not in (None, "excimer", "uvb"):
        raise ValueError(f"unknown route {route!r}")
    masked, held = _mask_held_photo_lines(text)
    try:
        result = _update_uvb_in_text_impl(
            masked, today, skip_dose_sanity, skip_stale_check,
            _isolated_uvb=_isolated_uvb, route=route, confirmed_counts=confirmed_counts)
    except _BigCount as asked:
        if _isolated_uvb:
            raise                                                   # 只算其中一行：由外面那一次來問
        count = asked.args[0]
        return UvbUpdateResult(action=UvbAction.CONFIRM_NEEDED, count_to_confirm=count,
                               confirm_reason=f"次數 {count} 是正確的嗎？", uvb_line_count=_count_uvb_lines(text))
    if not held or result.new_text is None:
        return result
    original_lines = _split_keep_line_ends(text)
    masked_lines = _split_keep_line_ends(masked)
    new_lines = _split_keep_line_ends(result.new_text)
    if len(new_lines) != len(original_lines) or any(
            new_lines[i].rstrip("\r\n") != masked_lines[i].rstrip("\r\n") for i in held):
        # 遮掉的行數對不上/被寫進東西 → 不可能安全放回,整次不寫(交醫師)
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL, uvb_line_count=result.uvb_line_count,
            sanity_reason="暫停中的照光行無法原樣保留 → 不自動更新,請手動調整")
    for i in held:
        body = original_lines[i].rstrip("\r\n")
        new_lines[i] = body + new_lines[i][len(new_lines[i].rstrip("\r\n")):]
    result.new_text = "".join(new_lines)
    return result


def _update_uvb_in_text_impl(text: str, today: Optional[date] = None,
                             skip_dose_sanity: bool = False,
                             skip_stale_check: bool = False, *,
                             _isolated_uvb: bool = False,
                             route: Optional[str] = None,
                             confirmed_counts: frozenset[int] = frozenset()) -> UvbUpdateResult:
    """主入口：給整段「處置」text，回更新後 text + 動作類型。today=None 用今天日期。

    不確定就停下來：parse 後驗證 dose/count/max/days_diff 範圍，寫回後 round-trip verify；
    任一不符 → SANITY_FAIL 給 caller 警告。

    - 劑量上限 1500：MAX 欄位本身可超過；只有本次實際要照的 new_dose（含同日多行/續行）超過才回 CONFIRM_NEEDED，
      按 Yes 後以 skip_dose_sanity=True 重 call。
    - 同日期 triplet：非 UVB 關鍵字（如 excimer light）但 (count) on (date) 日期與第一行相同的，一併更新。
    - 舊紀錄：距今 > STALE_DAYS → CONFIRM_NEEDED；Yes 重 call 帶 skip_stale_check=True，No 不修改處置。
    - 沒日期（第一次照光）：strict parse 失敗後試 parse_uvb_partial，last_date is None → _first_time_update，
      跳過 days_diff/decay，只更新原句已有欄位、不跳對話框。
    """
    if today is None:
        today = date.today()

    uvb_lines = _count_uvb_lines(text)

    parsed = parse_uvb_line(text)
    # [2026-06-27 案例16] 本次治療其實是近期 excimer(同欄位另有舊 UVB 病歷紀錄)時,detect_phototherapy_kind
    # (會 strip 掉早於 2 個月的舊照光段)會判為 pure_excimer;但 parse_uvb_line 不 strip → 會抓到那條舊 UVB
    # → 落到 UVB 路徑把舊 UVB(2024/11/12)當本次而誤跳「距今超過 1 個月」確認。故 detect 判 pure_excimer
    # 時,即使 parse 到舊 UVB 也把 parsed 歸 None、強制走 excimer 分支(更新近期 excimer、保留舊 UVB 行)。
    # 與主程式身份別分流一致、billing 安全:近期真有 UVB 時 detect 會是 uvb/ambiguous,不會誤判 pure_excimer。
    _is_pure_excimer = (route == "excimer"
                        or detect_phototherapy_kind(text, today) == "pure_excimer")
    if _is_pure_excimer:
        parsed = None
    if parsed is None:
        # excimer 本身也是照光，不要求同時出現 UVB。只有「會讓 excimer 退讓的真治療訊號」才不進 excimer 分支：
        # UVB-specific 不論有無劑量都保護；泛稱 Phototherapy 要同行有劑量（可能是健保 UVB）。
        # 衛教備註裡的裸 phototherapy（'avoid phototherapy days'）不算，照常更新 excimer。
        if _is_pure_excimer or not _has_uvb_or_phototherapy_treatment(text):
            (excimer_text, excimer_count, excimer_first,
             excimer_too_close, excimer_decrease) = _update_excimer_lines(
                text, today, allow_undated=True, skip_stale=skip_stale_check,
                flexible_dose=True, confirmed_counts=confirmed_counts)
            # [2026-06-25 user] 只要有「有效但日期距今 < 2 天」的 excimer 行 → 一律回 TOO_CLOSE,
            # 跳「太近」提示、不加劑量、不設身份(同一般 UVB)。此判斷【優先於 UPDATED】:即使另一行
            # 可更新,只要存在當天行就保守不自動動作、交醫師手動(Codex 指出:否則會更新到別行又設
            # 身份 01,違背「當天不設身份」)。丟掉已在記憶體改過的 excimer_text(不寫回)。
            if excimer_too_close is not None:
                return UvbUpdateResult(action=UvbAction.TOO_CLOSE,
                                       days_diff=excimer_too_close,
                                       uvb_line_count=uvb_lines)
            if excimer_count and excimer_first:
                return UvbUpdateResult(
                    action=UvbAction.UPDATED,
                    decrease_note=excimer_decrease,
                    new_text=excimer_text,
                    new_dose=excimer_first["dose"],
                    new_count=excimer_first["count"],
                    last_date=excimer_first["last_date"],
                    days_diff=excimer_first["days_diff"],
                    uvb_line_count=excimer_count,
                    additional_triplets_updated=max(0, excimer_count - 1),
                )
            # [外審 F3 病人安全] 有段落因為「不是加量醫囑」被刻意跳過、且【沒有任何段更新】
            # → 不可靜默落到下面的 NO_UVB_LINE(純 excimer 呼叫端只寫 log 就繼續設身份,
            # 醫師看不到提示 → 可能沿用未減量的原劑量)。回 SANITY_FAIL 讓呼叫端跳警告窗。
            if excimer_decrease:
                return UvbUpdateResult(
                    action=UvbAction.SANITY_FAIL,
                    uvb_line_count=uvb_lines,
                    decrease_note=excimer_decrease,
                    sanity_reason=(
                        f"excimer 段的「{excimer_decrease}」未被判定為加量醫囑 → "
                        f"劑量未自動更新,請確認後手動調整"),
                )
            # 純 excimer 但每一行日期都早於 1 個月(被略過、沒更新到)→
            # 跳 Yes/No 確認(單行舊 excimer / 多行 excimer 全舊);Yes 後 caller 帶
            # skip_stale_check=True 重 call → 上面 skip_stale=True 會照舊紀錄更新。
            if not skip_stale_check and _all_excimer_stale(text, today):
                return _stale_confirm_result(text, today)
        if route == "excimer":
            # 醫師選了 Excimer:沒有可更新的 excimer 行就停在這裡,絕不退回去改 UVB 行。
            return UvbUpdateResult(action=UvbAction.NO_UVB_LINE,
                                   uvb_line_count=uvb_lines)
        # Strict parse 失敗 — 試 partial parse 看是不是「沒日期」case
        partial = parse_uvb_partial(text)
        if partial is None:
            # 連結構化 dose+max 都找不到。再細分:
            # - 有「UVB:」或「UVB：」結構 (with garbage 中文 etc.) → PARSE_FAIL
            #   (e.g. 案例29「UVB:已打折 1000」中文夾在冒號後)
            # - [v20.17] 有 UVB/Phototherapy + 數字 但缺 MAX (e.g. 圖三案例25
            #   `keep UVB 850 mj/cm2`) → SILENT_SKIP (不修改處置但繼續執行
            #   51019+療程)
            # - 連 UVB/Phototherapy + 數字 結構都沒有 → NO_UVB_LINE
            #   (例如「keep phototherapy on both lower limbs to 680」這種
            #   一般描述語句，不是結構化處置)
            # [v20.18] 加 UV 同樣判斷 (但 UV: 較罕見)
            if re.search(r"(?:UVB|Phototherapy|UV)\s*[:：]",
                         text, re.IGNORECASE):
                return UvbUpdateResult(action=UvbAction.PARSE_FAIL,
                                       uvb_line_count=uvb_lines)
            if _UVB_DOSE_RE.search(text):
                # 有 UVB+數字但結構不完整 (缺 MAX) → silent skip
                return UvbUpdateResult(action=UvbAction.SILENT_SKIP,
                                       uvb_line_count=uvb_lines)
            return UvbUpdateResult(action=UvbAction.NO_UVB_LINE,
                                   uvb_line_count=uvb_lines)
        # Partial 抓到 dose+max
        if partial.last_date is None:
            # [UC-02] 安全網:segment 內若有『日期形狀殘跡』(未被解析成功的日期,如裸民國 115/7/9、
            #  點分隔 2026.7.9、括號 7-8 位純數字/病歷號),代表這【不是】真正無日期的 first-time,
            #  而是『日期存在但解析不出』→ 走 first-time 會繞過 TOO_CLOSE/decay/stale 全部間隔防線
            #  (昨天照過也照樣 +increase)。一律 PARSE_FAIL 交醫師,不猜。
            if (_has_unparsed_date_shape(partial.full_match) or _UVB_DATE_RE.search(partial.full_match)
                    or _date_left_unread(text, partial.span[1], today)):
                return UvbUpdateResult(action=UvbAction.PARSE_FAIL,
                                       uvb_line_count=uvb_lines)
            # [v20.17] 真的沒 date → silent first-time 更新，不跳對話框
            # (user request: "不用跳出是否新增日期 直接修改劑量")
            # 註：first-time 刻意只受 phrase 內「本地 max」約束(_first_time_update
            # 已 min(dose+increase, 本地max) 夾住)，不套用全域 MAX_DOSE 上限確認
            # ——醫師當下親手寫的 dose+max 視為可信(見 test_silent_first_time_*)。
            if partial.count is not None and partial.count <= COUNT_LIMIT:
                _ask_big_count(partial.count, confirmed_counts)
            result = _first_time_update(partial, today, uvb_lines, text[partial.span[1]:])
            # [UC-06] first-time 的 sanity 沒過會回 PARSE_FAIL(無 new_text)→ 不可 splice,直接回。
            if result.action != UvbAction.UPDATED or result.new_text is None:
                return result
            # 接回原文
            full_new = (text[:partial.span[0]]
                        + result.new_text
                        + text[partial.span[1]:])
            result.new_text = full_new
            if _isolated_uvb:
                return result
            return _finish_undated_uvb_lines(text, result, today,
                                             skip_dose_sanity, skip_stale_check,
                                             route=route, confirmed_counts=confirmed_counts)
        # partial 有 date 但少 increase 之類 — fall through to PARSE_FAIL
        # (theoretically 應該被 strict parse_uvb_line 抓到才對)
        return UvbUpdateResult(action=UvbAction.PARSE_FAIL,
                               uvb_line_count=uvb_lines)

    # CONFIRM_NEEDED 上限確認改為「只看本次要照的劑量」:
    # 不在此用「原劑量 parsed.dose」早退 —— 原劑量 >1500 但久未照光經 decay 後本次
    # 可能 ≤1500(例:1700 隔 15 天 → 850),早退會誤跳確認。也不在此用 MAX(最高劑量),
    # MAX 可超過 1500。一律往下走 decay/maintain 計算,由「本次計算劑量 new_dose」
    # (compute 之後)+ 同日多行/續行 max_applied_dose(函式尾端)統一判定是否 >1500。

    # staleness 分流(改劑量,門檻 = 1 個日曆月):
    #   - 第一行 UVB 太舊(早於 today-1月)但下面有近期 UVB 行 → 改用近期行驅動,舊行排在
    #     前面、不會被 Step A/B 動到(等於忽略不修改),不跳窗。
    #   - 沒有任何近期 UVB 行(單行舊 / 多行全舊)→ 跳 Yes/No 確認;Yes(skip_stale_check)後
    #     維持舊 parsed、照舊紀錄繼續更新。
    # 注意:driver 重選【不受】skip_stale_check 影響(dose-confirm 的 Yes 重 call 也要略過舊行);
    # 只有「全舊 → 確認」這一步才受 skip_stale_check 控制。
    _cutoff = _months_before(today, MODIFY_STALE_MONTHS)
    if parsed.last_date is not None and parsed.last_date < _cutoff:
        _fresh = _first_fresh_uvb(text, _cutoff)
        if _fresh is not None:
            parsed = _fresh
        elif (not skip_stale_check
              and (today - parsed.last_date).days <= MAX_GAP_DAYS):
            # 1 個月 ~ 2 年的舊紀錄 → 跳 Yes/No 確認。
            # 超過 2 年(MAX_GAP_DAYS)不在此攔截 → 落到下方 sanity 檢查回 SANITY_FAIL
            # (病歷可能跑錯病人,維持硬停);skip_stale_check(Yes)時亦不攔,照舊更新。
            return _stale_confirm_result(text, today)

    # ── Sanity checks on parsed values ──
    # 下限永遠檢查；上限只在非 skip 模式才當作異常
    if parsed.dose < MIN_DOSE:
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason=(f"原劑量 {parsed.dose} 低於下限 {MIN_DOSE}"),
            parsed=parsed, uvb_line_count=uvb_lines,
        )
    if parsed.max_dose < MIN_DOSE:
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason=(f"MAX {parsed.max_dose} 低於下限 {MIN_DOSE}"),
            parsed=parsed, uvb_line_count=uvb_lines,
        )
    # count sanity (count 可能 None — 處置沒寫，跳過 sanity)
    if parsed.count is not None and (
            parsed.count <= 0 or parsed.count > COUNT_LIMIT):
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason=f"次數 ({parsed.count}) 異常 [1-{COUNT_LIMIT}]",
            parsed=parsed, uvb_line_count=uvb_lines,
        )
    # increase=0(保持/不加量)合法的兩種情況：(a)明寫 maintain dose；(b)劑量已達/超過
    # MAX→本就無法再加量(會被 cap)。補上 (b)，與 parse_uvb_line 同步，
    # 涵蓋「keep phototherapy … to 680 … MAX 680」固定劑量寫法(案例04實機 case)。
    if ((parsed.increase <= 0
            and not _has_maintain_dose(parsed.full_match)
            and parsed.dose < parsed.max_dose)
            or parsed.increase > 200):
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason=f"increase ({parsed.increase}) 異常 [1-200]",
            parsed=parsed, uvb_line_count=uvb_lines,
        )

    days_diff = (today - parsed.last_date).days

    # 日期在未來 → 病歷有問題
    if days_diff < 0:
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason=(f"上次照光日期 ({parsed.last_date}) 在未來，"
                          f"病歷可能有誤"),
            parsed=parsed, uvb_line_count=uvb_lines,
        )
    # 距上次超過 2 年 → 異常 (病歷可能跑錯病人)
    if days_diff > MAX_GAP_DAYS:
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason=(f"距上次照光 {days_diff} 天 (>{MAX_GAP_DAYS}天)，"
                          f"異常請確認"),
            last_date=parsed.last_date, days_diff=days_diff,
            parsed=parsed, uvb_line_count=uvb_lines,
        )

    # 「久未照光 → 確認」已改由前面的 staleness 分流(driver 重選 +
    # _stale_confirm_result,門檻 1 個日曆月)處理,此處不再重複 STALE_DAYS(30天)檢查。

    if days_diff < TOO_CLOSE_DAYS:
        return UvbUpdateResult(
            action=UvbAction.TOO_CLOSE,
            last_date=parsed.last_date,
            days_diff=days_diff,
            parsed=parsed, uvb_line_count=uvb_lines,
        )

    _ask_big_count(parsed.count, confirmed_counts)

    # 病歷矛盾:原劑量已 > 本行 MAX(如 900 但 MAX:800)。原本 2-6 天
    # 會靜默 min() 壓回 800、7 天卻保持 900 → 行為不一致且都在靜默處理。改為交醫師確認(dose==MAX
    # 的合法固定劑量不受影響,用嚴格 >);按 Yes 後 skip_dose_sanity 放行。
    if not skip_dose_sanity and parsed.max_dose and parsed.dose > parsed.max_dose:
        return UvbUpdateResult(
            action=UvbAction.CONFIRM_NEEDED,
            confirm_reason=(
                f"原劑量 {parsed.dose} mj/cm2 已超過本行 MAX {parsed.max_dose} mj/cm2,"
                "病歷可能有誤,請確認是否仍要更新"),
            last_date=parsed.last_date,
            days_diff=days_diff,
            parsed=parsed, uvb_line_count=uvb_lines,
        )

    new_dose = compute_new_dose(
        dose=parsed.dose, increase=parsed.increase,
        max_dose=parsed.max_dose, days_diff=days_diff,
    )
    assert new_dose is not None  # 已通過 too-close 檢查

    # [2026-10-01 physician] maintain 只禁止加量；保留間隔衰減及 MAX 夾值。
    if _has_maintain_dose(parsed.full_match):
        new_dose = min(new_dose, parsed.dose)

    # 新 dose sanity 再檢一次 (理論上 compute_new_dose 不會吐出怪值，這層保險)
    if new_dose < MIN_DOSE:
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason=f"計算出新劑量 {new_dose} 低於下限",
            parsed=parsed, days_diff=days_diff, uvb_line_count=uvb_lines,
        )
    # 本次計算劑量 >1500 → 不再硬擋,改回 CONFIRM_NEEDED 讓 caller 跳
    # Yes/No,按 Yes 後以 skip_dose_sanity=True 重 call 繼續套用(MAX 可超過 1500)。
    if not skip_dose_sanity and new_dose > MAX_DOSE:
        return UvbUpdateResult(
            action=UvbAction.CONFIRM_NEEDED,
            confirm_reason=(
                f"本次計算劑量 {new_dose} mj/cm2 超過建議上限 {MAX_DOSE} mj/cm2"),
            parsed=parsed, days_diff=days_diff, uvb_line_count=uvb_lines,
        )

    # [v20.7] count optional — 處置沒寫 (N) 就不更新 count，dose/date 仍更新
    new_count: Optional[int] = None
    if parsed.count is not None:
        new_count = parsed.count + 1
    new_line = format_uvb_line(parsed, new_dose=new_dose, new_count=new_count,
                               today=today)

    # ── Step A: 套用第一行 UVB segment 替換 ──
    # 後續 step B/C 都在這個 working text 上操作，避免 offset 失效。
    working = text[:parsed.span[0]] + new_line + text[parsed.span[1]:]
    first_end = parsed.span[0] + len(new_line)

    # ── Step B: v20.11 同日期 UVB-關鍵字多行更新 ──
    # 處置可能有多行 UVB (e.g. 不同部位獨立記)，全部 last_date 跟第一行一致的
    # 都套用 format_uvb_line (dose+count+date 全部更新)。
    # 一行一行看：中間夾著別的日期或讀不懂的行，只跳過那一行（2027-01-02；以前整個停下來，
    # 後面同一天的行就由 Step C 照原劑量寫成今天）。
    # 追蹤「本次實際要照的最高劑量」(主行 + 同日多行 + 續行 triplet)。
    # 主行 new_dose 已於上面 >1500 檢查;additional/續行則累積到這裡,函式尾端統一確認。
    max_applied_dose = new_dose
    uvb_additional = 0
    cursor = first_end
    updated_lines = {working.count("\n", 0, parsed.span[0])}
    while cursor < len(working):
        line_end = working.find("\n", cursor)
        line_end = len(working) if line_end == -1 else line_end + 1
        next_uvb = parse_uvb_line(working[cursor:line_end])
        if next_uvb is None:
            cursor = line_end
            continue
        skip_to = cursor + next_uvb.span[1]
        if next_uvb.last_date != parsed.last_date:
            # 不同日期 (通常是更早的歷史紀錄) → 不動
            cursor = skip_to
            continue
        # 各別 sanity (additional segment 也要過 dose 上下限)
        if (next_uvb.dose < MIN_DOSE or next_uvb.max_dose < MIN_DOSE
                or (next_uvb.count is not None
                    and not 1 <= next_uvb.count <= COUNT_LIMIT)):
            cursor = skip_to
            continue
        _ask_big_count(next_uvb.count, confirmed_counts)
        # additional 行的 MAX 與本次劑量都可超過 1500;是否 >1500 由
        # 函式尾端 max_applied_dose 統一確認(不在此 break,以免漏更新同日其他行)。
        # [review C 2026-06-12] increase=0 的豁免條件與第一行檢查同步：明寫 maintain、
        # 或「劑量已達/超過 MAX 的固定劑量行」(dose>=max 本就無法再加量)都合法。
        # 原本漏了 dose>=max 豁免 → 多行處置中第 2 行以後的固定劑量行會中斷迴圈
        # 不更新(第一行更新了、後行日期/次數停舊值，病歷不一致)。
        if ((next_uvb.increase <= 0
             and not _has_maintain_dose(next_uvb.full_match)
             and next_uvb.dose < next_uvb.max_dose)
                or next_uvb.increase > 200):
            cursor = skip_to
            continue
        # 同日附加行同樣把關(與主行一致):原劑量 > 該行 MAX → 交
        # 醫師確認,不靜默 min() 壓回。否則「主行合法、第二行 900>MAX800」會被靜默壓 800。
        if (not skip_dose_sanity and next_uvb.max_dose
                and next_uvb.dose > next_uvb.max_dose):
            return UvbUpdateResult(
                action=UvbAction.CONFIRM_NEEDED,
                confirm_reason=(
                    f"同日另一行原劑量 {next_uvb.dose} mj/cm2 已超過該行 MAX "
                    f"{next_uvb.max_dose} mj/cm2,病歷可能有誤,請確認是否仍要更新"),
                last_date=parsed.last_date,
                days_diff=days_diff,
                parsed=parsed, uvb_line_count=uvb_lines,
            )
        # 同日期 — 用該行自己的 dose/increase/MAX 算
        next_new_dose = compute_new_dose(
            dose=next_uvb.dose, increase=next_uvb.increase,
            max_dose=next_uvb.max_dose, days_diff=days_diff,
        )
        if next_new_dose is None or next_new_dose < MIN_DOSE:
            cursor = skip_to
            continue
        # 與主行一致：maintain 禁止加量，但不能取消該行自己的間隔衰減。
        if _has_maintain_dose(next_uvb.full_match):
            next_new_dose = min(next_new_dose, next_uvb.dose)
        max_applied_dose = max(max_applied_dose, next_new_dose)
        next_new_count = (next_uvb.count + 1
                          if next_uvb.count is not None else None)
        next_new_line = format_uvb_line(
            next_uvb, new_dose=next_new_dose, new_count=next_new_count,
            today=today)
        abs_start = cursor + next_uvb.span[0]
        abs_end = cursor + next_uvb.span[1]
        working = working[:abs_start] + next_new_line + working[abs_end:]
        uvb_additional += 1
        updated_lines.add(working.count("\n", 0, abs_start))
        cursor = abs_start + len(next_new_line)

    # ── Step C: 同行照光 continuation triplet 更新 ──
    # 找剩下沒被 step A/B 更新的同行 (count) ... (date) 三元組:
    #   - 同行繼續的 UVB segment (e.g. `/ new for ... 1500mj/cm2 (44) on (date)`)
    #   - excimer / excimer light 由 Step D 依自己的欄位獨立更新
    # Step A 已經把第一行 triplet 的 date 改成 today，所以這裡掃描 working text
    # 時，第一行的 triplet 不會匹配 parsed.last_date，自動跳過。
    # 和主行同一天的：劑量照間隔重算（_work_out_item）；算不出來就整段留原樣，記進 left_alone。
    # 另有日期的：只有已達上限且不到衰減的才更新 count + date（[UC-07] 見迴圈內守衛）。
    triplet_edits = []
    left_alone: list = []
    triplet_count = 0
    for m in _TRIPLET_RE.finditer(working):
        try:
            seg_date = date(int(m.group(3)), int(m.group(4)),
                            int(m.group(5)))
        except (ValueError, TypeError):
            continue
        try:
            old_count = int(m.group(1))
        except ValueError:
            continue
        if not (1 <= old_count <= COUNT_LIMIT):
            continue
        # 要求 same line 內有 UVB-相關標記 (uvb/excimer/數字mj/phototherapy)
        # 不跨換行 — 避免誤動其他「(N) ... (date)」內容 (e.g. 上一行才是 UVB
        # 行，下一行的「(5) days post op」不該被算 UVB 同類項)
        line_start = working.rfind("\n", 0, m.start()) + 1   # 0 if not found
        line_end = working.find("\n", m.end())
        if line_end == -1:
            line_end = len(working)
        line_text = working[line_start:line_end]
        excimer_marker = _EXCIMER_MARKER_RE.search(line_text)
        if (excimer_marker is not None
                and line_start + excimer_marker.start() < m.start()):
            continue
        if not _UVB_MARKER_RE.search(line_text):
            continue
        # Same-line continuation segments are phototherapy too. They may carry
        # their own date, so update them independently when a dose precedes
        # the triplet. Other different-date triplets remain uncertain.
        # (count) 與配對 (日期) 之間夾另一個裸日期 → 配對歸屬不明
        # (count 更可能屬於較近那個日期;典型=Step A 更新後殘留的重複日期,會把驅動行
        # 自己的 count 再 +1 成 count+2)→ 不 bump,留原樣交醫師。
        if _DATE_LIKE_IN_MIDDLE_RE.search(m.group(2)):
            continue
        dose_prefix = working[max(line_start, m.start() - 32):m.start()]
        continuation_m = re.search(
            r"(\d+)\s*mj(?:/cm2)?\s*$", dose_prefix, re.IGNORECASE)
        item = None
        if _isolated_uvb and continuation_m is None:
            continue  # Never infer medication count/date ownership from a distant UVB marker.
        if seg_date != parsed.last_date:
            # Cross-date continuation updates are safe without recalculating
            # dose only when that segment is already capped at this line's MAX.
            if (continuation_m is None
                    or int(continuation_m.group(1)) != parsed.max_dose):
                continue
        seg_days_diff = (today - seg_date).days
        if seg_days_diff < TOO_CLOSE_DAYS or seg_days_diff > MAX_GAP_DAYS:
            continue
        # 跨日期續行且已進入 decay 區間(>SAME_DOSE_DAYS):其劑量==本行
        # MAX 只是「已達上限」,不代表今天仍可照原劑量(當獨立劑量算應衰退,例:14 天前
        # 800→應 ×0.75=600)。醫療保守=不靜默 bump 成今天,留原樣交醫師;且下方
        # _detect_uncertain_triplets 以同款 capped 判定排除、不進 Yes/No(否則醫師按 Yes
        # 仍 kept-dose 寫回未衰退值 —— codex 指出的交互)。同日期續行(共用驅動行日期)與
        # ≤SAME_DOSE_DAYS(不需衰退,keep/加量 cap MAX 結果同 kept-dose)不受影響。
        if seg_date != parsed.last_date and seg_days_diff > SAME_DOSE_DAYS:
            continue
        # 略過「與驅動行【不同日期】且早於 1 個月」的舊段 triplet —— 那是另一筆
        # 要忽略的舊紀錄,避免其劑量剛好等於驅動行 MAX 時被當「安全續行」誤改 count/date。
        # 但驅動行【自己同日期】的續行 triplet 不在此略過(seg_date==parsed.last_date):
        # 否則「全舊 → 確認 Yes」後主行更新了、同筆續行卻沒跟著更新(codex 指出)。
        if (seg_date != parsed.last_date
                and seg_date < _months_before(today, MODIFY_STALE_MONTHS)):
            continue
        if seg_date == parsed.last_date:
            excimer_after = _EXCIMER_MARKER_RE.search(line_text, m.end() - line_start)
            photo_line = line_text[:excimer_after.start()] if excimer_after else line_text
            around = list(_TRIPLET_RE.finditer(photo_line))
            here = next(i for i, other in enumerate(around)
                        if other.start() == m.start() - line_start)
            next_start = len(photo_line)
            if here + 1 < len(around):
                following = _read_item(photo_line, around[here + 1], around[here].end())
                next_start = (following.dose_span or around[here + 1].span())[0]
            item = _work_out_item(
                photo_line, around[here], around[here - 1].end() if here else 0,
                next_start, around[-1].end(), seg_days_diff)
            if not item.phototherapy:
                continue                 # 例：「…, MTX (3) tab since (同一天)」是藥，不是照光次數
            if item.problem:
                if line_text.strip() not in left_alone:
                    left_alone.append(line_text.strip())
                updated_lines.add(working.count("\n", 0, line_start))
                continue
            if item.over_max is not None and not skip_dose_sanity:
                return UvbUpdateResult(
                    action=UvbAction.CONFIRM_NEEDED,
                    confirm_reason=(
                        f"同日另一個部位的原劑量 {item.dose} mj/cm2 已超過該段 MAX "
                        f"{item.over_max} mj/cm2,病歷可能有誤,請確認是否仍要更新"),
                    last_date=parsed.last_date, days_diff=days_diff,
                    parsed=parsed, uvb_line_count=uvb_lines)
        if old_count > MAX_COUNT and continuation_m is None and (item is None or item.dose is None):
            continue                     # 大數字前面沒有劑量：不確定是不是照光次數，跟以前一樣不動
        _ask_big_count(old_count, confirmed_counts)
        # count→count+1（保留補零）、date→today（保留分隔符）
        triplet_edits.append((m.span(1), str(old_count + 1).zfill(len(m.group(1)))))
        triplet_edits.append(((m.start(3), m.end(5)),
                              _date_text(today, working[m.end(3)])))
        # 本次要照的劑量 > 1500 → 尾端統一確認。上限、目標（MAX/fixed at…）不是本次劑量，不算。
        if item is not None:
            if item.new_dose is not None and item.dose_span is not None:
                max_applied_dose = max(max_applied_dose, item.new_dose)
                triplet_edits.append(((line_start + item.dose_span[0],
                                       line_start + item.dose_span[1]), str(item.new_dose)))
        elif continuation_m is not None and not _CEILING_KEYWORD_BEFORE_RE.search(
                dose_prefix[:continuation_m.start()]):
            max_applied_dose = max(max_applied_dose, int(continuation_m.group(1)))
        updated_lines.add(working.count("\n", 0, line_start))
        triplet_count += 1

    for span, replacement in sorted(triplet_edits, reverse=True):
        working = working[:span[0]] + replacement + working[span[1]:]
    left_alone += _still_waiting(working, parsed.last_date, updated_lines)

    # ── Step D: excimer / excimer light 各自依自己的欄位更新 ──
    # [外審 PR #14 第 1/2 輪] 醫師在並存視窗選了 UVB → 只更新與 UVB 同一天的 excimer 段
    # (同次兩種都照;逐段比自己的日期,見 _update_excimer_lines 的 companion_only)。
    working, excimer_count, _, _, excimer_decrease = _update_excimer_lines(
        working, today, companion_only=(route == "uvb"),
        companion_date=parsed.last_date, confirmed_counts=confirmed_counts)
    triplet_count += excimer_count

    new_text = working

    # 統一上限確認:同日多行 / 續行 triplet 裡任一「本次要照的劑量」
    # >1500 → 跳 Yes/No 確認(MAX 最高劑量本身可超過 1500、不在此擋;只看實際要照
    # 的劑量)。主行已於上方檢查,此處補抓 additional/續行。caller 按 Yes 帶
    # skip_dose_sanity=True 重 call → 略過本檢查、全部套用。
    if not skip_dose_sanity and max_applied_dose > MAX_DOSE:
        return UvbUpdateResult(
            action=UvbAction.CONFIRM_NEEDED,
            confirm_reason=(
                f"本次要照的劑量 {max_applied_dose} mj/cm2 "
                f"超過建議上限 {MAX_DOSE} mj/cm2"),
            parsed=parsed, days_diff=days_diff, uvb_line_count=uvb_lines,
        )

    # ── Round-trip verify: 重新 parse 驅動行的新內容確認結果一致 ──
    # 防 format_uvb_line 因為奇怪格式沒替換成功，dose/count/date 跟預期不符。
    # 直接 parse Step A 產生的 new_line(驅動行新內容),【不靠位置】——
    # driver 重選時第一行是舊行;且驅動行前方若有 fresh excimer 被 Step D 改成不同長度,
    # 用原始 span 切片會偏位 → 改驗 new_line 本身,與位置/前方編輯無關(new_line 在 Step A
    # 後不會再被 Step B/C/D 動到:Step C 對 date==today 的驅動行會跳過)。
    verify = parse_uvb_line(new_line)
    if verify is None:
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason="寫回後重新 parse 失敗 (格式可能損毀)",
            parsed=parsed, days_diff=days_diff, uvb_line_count=uvb_lines,
        )
    # dose / date 一定要對；count 若有更新也要對 (none → none, 有 → 數字符)
    dose_ok = verify.dose == new_dose
    date_ok = verify.last_date == today
    count_ok = verify.count == new_count  # 若兩邊都 None 也算 ok
    if not (dose_ok and date_ok and count_ok):
        return UvbUpdateResult(
            action=UvbAction.SANITY_FAIL,
            sanity_reason=(f"寫回後 round-trip verify 失敗: "
                          f"預期 dose={new_dose}/count={new_count}/date={today}, "
                          f"實際 dose={verify.dose}/count={verify.count}/"
                          f"date={verify.last_date}"),
            parsed=parsed, days_diff=days_diff, uvb_line_count=uvb_lines,
        )

    # ── v20.13 偵測「不確定其他 triplet」(日期不同) ──
    # 例：line 1 是 excimer (37) (2026/5/22), line 2 是 UVB ... (2026/5/24)
    # Step A 處理 line 2 (UVB)，Step C 因日期不同沒動 line 1。
    # 但醫師可能希望 line 1 也一起更新 — 跳 Yes/No 給醫師決定。
    uncertain_others = _detect_uncertain_triplets(
        new_text, today, driver_max_dose=parsed.max_dose,
        require_dose_association=_isolated_uvb, settled=parsed.last_date)

    return UvbUpdateResult(
        action=UvbAction.UPDATED,
        new_text=new_text,
        new_dose=new_dose,
        new_count=new_count,
        last_date=parsed.last_date,
        days_diff=days_diff,
        parsed=parsed,
        uvb_line_count=uvb_lines,
        additional_lines_updated=uvb_additional,
        additional_triplets_updated=triplet_count,
        uncertain_other_triplets=uncertain_others if uncertain_others else None,
        # Step D 有 excimer 段因「不是加量醫囑」被跳過 → UVB 主醫囑照常更新
        # (那是另一行、本來就該更新),但必須讓醫師知道那一段【沒有】被自動處理。
        decrease_note=excimer_decrease,
        left_alone=left_alone,
    )


def format_dose_and_count(dose, count) -> str:
    """[P2-06 第三刀 2026-07-31 從 main.py 搬入] 給醫師看的「劑量/次數」描述。
    None 有各自的說法：劑量不明是 "?"，次數不明要明講「未寫次數」。"""
    d = "?" if dose is None else str(dose)
    c = "（未寫次數）" if count is None else str(count)
    return f"劑量 {d}、次數 {c}"
