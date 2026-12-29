"""縮寫分科別：診斷碼快查左下角勾了哪幾科，讀病歷時就多認那幾科的縮寫（使用者定案 2026-12-23）。

  * 只管縮寫；完整的病名不分科別，全部都認。
  * 預設勾「通用」和「皮膚科」。「通用」是各科都會寫的（DM、HTN、CKD…）。
  * 勾起來的科別裡，一個縮寫有好幾種意思時全部列出，由醫師自己選，皮膚科的在前面。
"""
from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache

from . import catalog, general
from .quick import rule

GENERAL, SKIN = "通用", "皮膚科"
_SECTIONS = tuple(section for section in general.CHAPTER[1] if section.name not in ("骨折與外傷", "症狀", "檢查與狀態"))
EMERGENCY = "急診"                                             # 沒有自己的縮寫；外傷都算第一次來（第七碼 A）
NAMES = (GENERAL, SKIN, *(section.name for section in _SECTIONS), EMERGENCY)
DEFAULT = (GENERAL, SKIN)

#: 皮膚科的代碼（紅斑性狼瘡、類風濕這類全身性的病也會在皮膚科看，另外列在 catalog.SHORT）
#: 皮膚科的診斷：讀病歷時照日期看，不當成一直都有的過去病史
SKIN_CODES = (r"[@L]|A18\.4|A31\.1|A30|A38\.9|A46|A5[1-7]|A6[034]|A69\.20|A75\.3|B0[0-9]|B3[5-7]|B4[23]|B47\.9|B55\.1|B76\.9|B8[5-8]|C4[346A]|C79\.2|C82\.60|C84|C86\.[36]|C88\.4|C96\.6|D0[34]|D07\.4|D17|D18\.[01]|D2[23]|D21\.9|D36\.10|D47\.01|D49\.2|"
              r"D69\.[02]|D72\.12|D76\.3|D84\.1|D86\.3|E11\.62|E70\.3|E75\.5|E80\.[01]|E83\.2|E85\.4|F22|F42\.4|F45\.22|F63\.3|H01|H02\.60|H61\.0|I73\.0|I73\.81|I78\.1|I83|I87\.2|I89\.0|K12\.0|K13\.[02]|K14\.[136]|M30\.3|M31\.0|M35\.[24]|M72\.6|M79\.3|N48\.[01]|N76\.2|N90\.[34]|"
              r"O26\.[48]|Q1[78]|Q8[0-5]|R23\.[13]|R61|T69\.1|T78\.3")
_SKIN = rule(SKIN_CODES)
_OURS = frozenset(code for codes in catalog.SHORT.values() for code in codes) - frozenset(general.COMMON) - {"C90.00", "E11.21", "J91.0", "K40.90"}

#: 病歷上通常不是診斷的縮寫（檢查、單位、部位、用藥、醫囑）：讀病歷時不認，快查還是找得到
NOT_IN_NOTES = frozenset((
    "AC ACE AGG AN ALT ANA AP AST BD BID BMI BP BS BSA BSI BT BUN BW BX CA CBC CC CIE CM CR CRP CT CTA CU CV CXR DC DLQI DOC EASI ECG ED EEG EI EKG ENT EOS EPF ER ESR ET FH FU GC GCS "
    "GU HB HCG HI HPV HR HX ICD ICU ID IGA IGE IGG IGM IM INR IPD IPS IU IV IVIG KLC KOH LAB LDL LDS LE LET LI LL LN LOC LP LS LT MCV MG ML MM MRI MS MTX MVH NAE NB NCM NKA NPO NS NSAID "
    "OCP OD OP OPC OPD OR OS OT PA PASI PATH PC PCR PE PH PI PL PLT PM PMH PO PPE PPR PR PRN PT PTL PTT PUVA PX QD QID QOD RBC REM RH RN ROM RPR RT RTC RX SAT SC SCAP SCL SEI SKS SL SPF SR "
    "ST STAT SW TAB TAD TB TCS TH THH TID TSH TX UA UE UL URI US UV UVA UVB VAS VDRL VS WBC WNL WSS WT XR AU AS HS PF PP RA RR RF TG UC HD HF LC LR LV MI PEP SU TE DN PV PVC SI SD SE SF TA TP TR CD OM PD PU "
    "ADC AFP AMA AMP BMD BO CBT CDC CEA CFS COC CPT CSA CSF EPS EXT FHR FSH GCT GI GTT HA HC IL LH LOS MAP MBD MMF MO NC NG OBS PES PVR ROS SX TAC TCI TPHA WC WHO WRS").split())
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
