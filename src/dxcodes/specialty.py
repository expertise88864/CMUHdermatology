"""縮寫分科別：診斷碼快查左下角勾了哪幾科，讀病歷時就多認那幾科的縮寫（使用者定案 2026-12-23）。

  * 只管縮寫；完整的病名不分科別，全部都認。
  * 預設勾「通用」和「皮膚科」。「通用」是各科都會寫的（DM、HTN、CKD…）。
  * 勾起來的科別裡，一個縮寫有好幾種意思時全部列出，由醫師自己選，皮膚科的在前面。
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache

from . import catalog, general

GENERAL, SKIN = "通用", "皮膚科"
_SECTIONS = tuple(section for section in general.CHAPTER[1] if section.name not in ("骨折與外傷", "症狀", "檢查與狀態"))
NAMES = (GENERAL, SKIN, *(section.name for section in _SECTIONS))
DEFAULT = (GENERAL, SKIN)

#: 皮膚科的代碼（紅斑性狼瘡、類風濕這類全身性的病也會在皮膚科看，另外列在 catalog.SHORT）
_SKIN = re.compile(r"[@L]|A46|A5[1-7]|A6[03]|B0[0-9]|B3[5-7]|B8[5-8]|C4[346A]|C84|C86\.[36]|D0[34]|D17|D18\.0[01]|D2[23]|I78\.1|I83|Q8[0-5]")
_OURS = frozenset(code for codes in catalog.SHORT.values() for code in codes) - frozenset(general.COMMON) - {"C90.00", "E11.21", "J91.0", "K40.90"}

#: 病歷上通常不是診斷的縮寫（檢查、單位、部位、用藥、醫囑）：讀病歷時不認，快查還是找得到
NOT_IN_NOTES = frozenset((
    "AC ACE AGG AN ALT ANA AP AST BD BID BMI BP BS BSA BSI BT BUN BW BX CA CBC CC CIE CM CR CRP CT CTA CU CV CXR DC DLQI DOC EASI ECG ED EEG EI EKG ENT EOS EPF ER ESR ET FH FU GC GCS "
    "GU HB HCG HI HPV HR HX ICD ICU ID IGA IGE IGG IGM IM INR IPD IPS IU IV IVIG KLC KOH LAB LDL LDS LE LET LI LL LN LOC LP LS LT MCV MG ML MM MRI MS MTX MVH NAE NB NCM NKA NPO NS NSAID "
    "OCP OD OP OPC OPD OR OS OT PA PASI PATH PC PCR PE PH PI PL PLT PM PMH PO PPE PPR PR PRN PT PTL PTT PUVA PX QD QID QOD RBC REM RH RN ROM RPR RT RTC RX SAT SC SCAP SCL SEI SKS SL SPF SR "
    "ST STAT SW TAB TAD TB TCS TH THH TID TSH TX UA UE UL URI US UV UVA UVB VAS VDRL VS WBC WNL WSS WT XR AU AS HS PF PP RA RR RF TG UC HD HF LC LR LV MI PEP SU TE DN PV PVC SI SD SE SF TA TP TR").split())
#: 上面這些字裡，病歷上真的常當診斷寫、而且原來就認得的，不受影響：它們走的是正式的名稱表


@lru_cache(maxsize=None)
def of(code: str) -> frozenset[str]:
    """這個代碼屬於哪幾科。"""
    found = {section.name for section in _SECTIONS if code in section.first.split() or section.rest and code.startswith(tuple(section.rest.split()))}
    if code in general.COMMON:
        found.add(GENERAL)
    if _SKIN.match(code) or code in _OURS:
        found.add(SKIN)
    return frozenset(found)


def wanted(codes: Iterable[str], ticked: Iterable[str]) -> list[str]:
    """這些意思裡，勾起來的科別用得到的；皮膚科的在前面。"""
    ticked = frozenset(ticked)
    return sorted((code for code in dict.fromkeys(codes) if of(code) & ticked), key=lambda code: SKIN not in of(code) or SKIN not in ticked)


def clean(saved: object) -> tuple[str, ...]:
    """設定檔裡存的科別；沒存過或壞掉時用預設。全部取消是可以的。"""
    if not isinstance(saved, (list, tuple)):
        return DEFAULT
    return tuple(name for name in NAMES if name in saved)
