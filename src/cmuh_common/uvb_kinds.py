"""照光處置的分類，和 F1–F3 更新結果的名稱；不讀病歷、不算劑量。"""
from __future__ import annotations


class UvbAction:
    """F2/F3 對應的 UVB 處理動作 (字串 enum)。

    [v20.5 2026-05-26] 為了「確保資訊正確」，每種 uncertain case 都拿到一個
    明確的 action，caller (main.py) 依此決定要警告終止或繼續。
    現在只有 UPDATED 才會繼續走 51019，其他全部都要 stop+prompt。
    """
    NO_UVB_LINE = "no_uvb_line"          # 處置內沒 UVB 行 → 警告 (F2/F3 不該沒 UVB)
    PARSE_FAIL = "parse_fail"            # 有 UVB 但格式怪 → 警告
    TOO_CLOSE = "too_close"              # 同日或隔天重複照光 → 警告
    SANITY_FAIL = "sanity_fail"          # parse 出來的值超出合理範圍 → 警告
    CONFIRM_NEEDED = "confirm_needed"    # [v20.12] dose 超過 MAX_DOSE → Yes/No 確認
    UPDATED = "updated"                  # 正常更新 (唯一繼續走 51019 的 case)
    # [v20.17] 處置有 UVB+dose 但缺 MAX/increase (e.g. "keep UVB 850 mj/cm2") —
    # 不修改處置但繼續執行 51019+療程 (像 F1 lenient mode 的 NO_UVB_LINE 行為)
    SILENT_SKIP = "silent_skip"


def combine_phototherapy_kinds(kinds) -> str:
    """把多個欄位(memo)各自的 detect_phototherapy_kind 結果彙整成單一結論:

      "ambiguous"    — 同時出現【UVB-specific 的 "uvb"】與 pure_excimer(分屬不同欄位)→
                       真正無法判斷是健保 UVB 還是自費 Excimer,caller 應警告中止、交醫師手動。
      "pure_excimer" — 有 pure_excimer 且【無】UVB-specific(即使另有泛稱光療 "uvb_generic")。
                       泛稱光療被 excimer 涵蓋(準分子光療=excimer),不形成歧義。
      "uvb"          — 有 UVB-specific 或只有泛稱光療(無 excimer)。
      "none"         — 都沒有(忽略 "none")。

    用於主程式逐 memo 分類後跨欄位彙整。關鍵:只有【UVB-specific】才會與別欄位 excimer 形成
    歧義;病史/轉介單裡的【泛稱】「光療 / phototherapy」不再與處置的 excimer 互打而誤判 ambiguous
    (使用者實機案例:處置 excimer + 病史 'refer for phototherapy' 被卡住無法觸發 F2)。"""
    s = set(kinds or ())
    has_uvb_specific = "uvb" in s
    has_exc = "pure_excimer" in s
    has_generic = "uvb_generic" in s
    if has_uvb_specific and has_exc:
        return "ambiguous"
    if has_exc:
        return "pure_excimer"          # excimer 涵蓋泛稱光療,不歧義
    if has_uvb_specific or has_generic:
        return "uvb"
    return "none"
