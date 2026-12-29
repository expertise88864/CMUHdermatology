"""官方規定的代碼搭配：哪兩個只用一個、哪一個已經包含另一個、哪一個要排前面。給 `better.py` 用。

`JOINED`、`REPEATS` 是一條一條對過健保署 2023 年版清單、CDC 2023 年版索引（IDX）和正式條目（TAB）的，依據寫在每一行後面。
`_ORDER` 由正式條目的「code first／use additional code」產生；抽菸、藥物、外因、Z 碼不收。
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache
from typing import NamedTuple

from .quick import rule


class Joined(NamedTuple):
    """`drops`：第二個代碼不再需要；不需要時才拿掉。`also`：第二個改用這一個；`ask`：只建議，不直接改。"""
    code: str
    drops: bool
    also: str = ""
    ask: bool = False


#: 第一個代碼、第二個代碼（正規式）、改成、第二個要拿掉（-）、留著（+）、改成別的代碼；加「?」的只建議
_JOINED = (
    (r"(E1[013])\.9", r"E16\.[012]", r"\1.649", "-"),              # TAB E16.2 Excludes1「diabetes with hypoglycemia (E08.649, E10.649, E11.649, E13.649)」
    (r"(E1[013])\.9", r"E15", r"\1.641", "-"),                     # IDX「Diabetes > type 2 > with > hypoglycemia > with coma = E11.641」；E15 名稱「Nondiabetic hypoglycemic coma」
    (r"N13\.30", r"N20\.[0129]", "N13.2", "-"),                     # TAB N20 Excludes1「that with hydronephrosis (N13.2)」
    (r"M31\.6", r"M35\.3", "M31.5", "-"),                           # TAB M35.3 Excludes1「polymyalgia rheumatica with giant cell arteritis (M31.5)」
    (r"M51\.[238]([4-7])", r"M54\.(?:1[4-7]|10|3\d|4\d)", r"M51.1\1", "-"),       # TAB M54.1／M54.3／M54.4 Excludes1「… intervertebral disc disorder (M51.1-)」
    (r"M50\.[2389](0|1|3|2[0-3])", r"M54\.1[0-3]", r"M50.1\1", "-"),  # TAB M54.1 Excludes1「radiculopathy with cervical disc disorder (M50.1)」
    (r"M50\.[2389](?:0|1|3|2[0-3])", r"G95\.9", "M50.00", "-"), (r"M51\.[238]([456])", r"G95\.9", r"M51.0\1", "-"), (r"M47\.8[19]([1-6])", r"G95\.9", r"M47.1\1", "-"),       # IDX「Disorder, disc, with, myelopathy」「Spondylosis, with, myelopathy」
    (r"M47\.8[19]([1-8])", r"M54\.1\d", r"M47.2\1", "-"),            # TAB M54.1 Excludes1「radiculopathy with spondylosis (M47.2-)」
    (r"J44\.9", r"J(?:1[2-8]|20|22)(?:\..+)?", "J44.0", "+"),        # TAB J20 Excludes2「acute bronchitis with COPD (J44.0)」；J44.0 名稱「with (acute) lower respiratory infection」，感染另外編
    (r"J47\.9", r"J(?:1[2-8]|20|22)(?:\..+)?", "J47.0", "+"),        # J47.0 名稱「with acute lower respiratory infection」
    (r"K80\.20", r"K81\.0", "K80.00", "-"), (r"K80\.20", r"K81\.[19]", "K80.10", "-"), (r"K80\.20", r"K81\.2", "K80.12", "-"),       # TAB K81 Excludes1「cholecystitis with cholelithiasis (K80.-)」；IDX Calculus > gallbladder > with cholecystitis = K80.10
    (r"K80\.50", r"K83\.09", "K80.30", "-"), (r"K80\.50", r"K81\.0", "K80.42", "-"), (r"K80\.50", r"K81\.1", "K80.44", "-"), (r"K80\.50", r"K81\.9", "K80.40", "-"),       # TAB K83.0 Excludes1「cholangitis with choledocholithiasis (K80.3-, K80.4-)」
    (r"K21\.9", r"K20\.9[01]", "K21.00", "-"),                      # TAB K20 Excludes1「esophagitis with gastro-esophageal reflux disease (K21.0-)」
    (r"(K2[5-8])\.9", r"K92\.[012]", r"\1.4", "-"),                  # TAB K92.2 Excludes1「peptic ulcer with hemorrhage (K25-K28)」
    (r"(K57\.[1359])([02])", r"K92\.[012]", "K57", "-"),             # TAB K92.2 Excludes1「diverticular disease with hemorrhage (K57.-)」；尾碼 +1
    (r"(K29\.\d)0", r"K92\.[012]", r"\g<1>1", "-"),                  # TAB K92.2 Excludes1「gastritis and duodenitis with hemorrhage (K29.-)」
    (r"K70\.30", r"R18\.8", "K70.31", "-"), (r"K70\.10", r"R18\.8", "K70.11", "-"),          # TAB R18 Excludes1「ascites in alcoholic cirrhosis (K70.31)／hepatitis (K70.11)」
    (r"(N30\.[0-489])0", r"R31\.\d+", r"\g<1>1", "-"),               # TAB R31 Excludes1「acute cystitis with hematuria (N30.01)」；N30.x1 名稱「with hematuria」
    (r"N40\.0", r"R33\.8|R35\..+|R39\.1[1-6]|N39\.4.*", "N40.1", "+"), (r"N40\.0", r"R33\.9", "N40.1", "+", "R33.8"),       # TAB N40.1 use additional code「urinary retention (R33.8), nocturia (R35.1) …」
    (r"J10\.1", r"J18\.9", "J10.00", "-"), (r"J11\.1", r"J18\.9", "J11.00", "-"),             # J10.00／J11.00 名稱「with unspecified type of pneumonia」
    (r"G20|G30\.\d|G31\.(?:83|09|01)|G10", r"F03\.90", "=", "+", "F02.80"),                    # IDX「Disease, Parkinson's > with dementia G20 [F02.80]」「Alzheimer's G30.9 [F02.80]」；TAB F02 code first
    (r"N04\.9", r"N0[35]\.([0-7])", r"N04.\1", "-"),                 # IDX「Syndrome, nephrotic, with, focal and segmental glomerular lesions = N04.1／membranous = N04.2 …」
    (r"I34\.[0129]", r"I35\.[0129]", "I08.0", "-?"), (r"I34\.[0129]", r"I36\.[0129]", "I08.1", "-?"), (r"I35\.[0129]", r"I36\.[0129]", "I08.2", "-?"),       # TAB I34、I35、I36 Excludes1「… with diseases of aortic, mitral and/or tricuspid valve(s) (I08.-)」；名稱寫「風濕性」，所以只建議
    (r"M81\.0", r"M48\.5.*", "M80.08XA", "-?"),                     # TAB M81 Excludes1「osteoporosis with current pathological fracture (M80.-)」、M80 Excludes1「collapsed vertebra (M48.5)」；舊骨折不算，所以只建議
    (r"M34\.[019]", r"J84\..*", "M34.81", "+?"), (r"M06\.9", r"J84\..*", "M05.10", "+?"),          # IDX「Sclerosis, systemic, with, lung involvement = M34.81」「Rheumatoid, lung (disease) = M05.10」
    (r"D64\.9", r"N18\..*", "D63.1", "+?"), (r"D64\.9", r"C(?!4[34]).*", "D63.0", "+?"),            # TAB D63.1 code first CKD、D63.0 code first neoplasm；貧血也可能另有原因，所以只建議
    (r"B02\.30", r"H16\..*", "B02.33", "-"), (r"B02\.30", r"H20\..*", "B02.32", "-"),       # IDX「Herpes, zoster, keratitis = B02.33／iridocyclitis = B02.32」
    (r"(E1[013]\.)9", r"H35\.00", r"\g<1>319", "-"),                # IDX「Diabetes > type 2 > with > retinopathy = E11.319」；TAB H36 Excludes1「diabetic retinopathy」
)
#: 兩個都寫了，只勾第一個：第一個（正規式）、已經包含的那一個（正規式）。TAB＝正式條目的 Excludes1；I.B.5＝指引「病本身就有的症狀不另外編」
_REPEATS = tuple((rule(kept), rule(repeated)) for kept, repeated in (
    (r"M51\.[0-389]", r"M54\.(?:[3-6].*|9|1[04-7])"),                # TAB M54.3–M54.6 Excludes1「… due to intervertebral disc disorder (M51.-)」
    (r"M50\.", r"M54\.(?:2|1[0-3]|9)"),                              # TAB M54.2 Excludes1「cervicalgia due to intervertebral cervical disc disorder (M50.-)」
    (r"M54\.4", r"M54\.(?:3.*|5.*)"), (r"M47\.2", r"M54\.1.*"), (r"M54\.[1-6]|M4[3-8]|M5[01]", r"M54\.9"),     # TAB M54.5 Excludes1「lumbago with sciatica (M54.4-)」、M54.1「radiculopathy with spondylosis」
    (r"M(?:43\.1|47\.|48\.0)", r"M54\.(?:[256].*|9)"),               # I.B.5：脊椎退化、狹窄、滑脫的背痛
    (r"M80", r"M81.*|M48\.5.*|M84\.4.*"),                                 # TAB M81 Excludes1「osteoporosis with current pathological fracture (M80.-)」、M80 Excludes1「collapsed vertebra (M48.5)」
    (r"M1A", r"M10"), (r"M79\.7", r"M79\.1.*"), (r"M60\.", r"M79\.1.*"),            # TAB M1A Excludes1「gout NOS (M10.-)」、M79.1 Excludes1「fibromyalgia, myositis」
    (r"M17|M23\.|M22", r"M25\.56.*|M25\.46.*"), (r"M16", r"M25\.55.*"), (r"M75|M19\.01", r"M25\.51.*"), (r"M77\.[01]|M19\.02", r"M25\.52.*"), (r"M65\.4|G56\.0|M19\.03", r"M25\.53.*"), (r"M19\.07", r"M25\.57.*"),       # I.B.5
    (r"M72\.2|M77\.[34]|M76\.6", r"M79\.6[67].*"), (r"M65\.3|M18|M19\.04", r"M79\.64.*|M25\.54.*"),        # I.B.5
    (r"K75\.81", r"K76\.0"), (r"K7[0-6]", r"K76\.9|R17|R94\.5"), (r"K70\.[34]|K7[1-6]", r"R16\.0"),            # TAB K76.0 Excludes1「nonalcoholic steatohepatitis (K75.81)」
    (r"K2[5-8]\.[0246]|K57\.\d[13]|K29\.\d1", r"K92\.[012]"), (r"K64|K60|K62\.6", r"K62\.5"), (r"K62\.5", r"K92\.2"),   # TAB K92.2 Excludes1
    (r"K2[1-9]|K3[0157]|K5[0-7]|K8[0-5]|N20|N2[13]|K40|K56", r"R10\..*"), (r"K2[1-9]|K30|K5[0126]|A0[0-9]|K35", r"R11\..*"), (r"A0[0-9]|K5[0-2]|K58\.0", r"R19\.7"), (r"K58\.1|K56\.4", r"K59\.0.*"), (r"K2[01259]", r"K30|R12"),       # I.B.5
    (r"N18", r"N28\.9|N19"), (r"N0[0-57]|N1[0-2]", r"N28\.9"), (r"N17", r"N19|N28\.9"),                       # TAB N19 Excludes1「chronic kidney disease (N18.-)」「renal insufficiency (N28.9)」、N05 Excludes1「(N28.9)」
    (r"N30|N34|N1[0-2]", r"N39\.0"), (r"N30\.\d1|N0[2]|N20|N21", r"R31\..*"), (r"N0[0-57]|E1[013]\.21", r"R80\..*"), (r"N30|N39\.0|N34|N20|N1[0-2]", r"R30\..*|R35\.0"),        # TAB N39.0 Excludes1「cystitis (N30.-), urethritis (N34.-)」
    (r"N39\.[34]", r"R32"), (r"N39\.46", r"N39\.(?:3|41)"), (r"N20", r"N23"), (r"N80|D25|N84|N92|N93\.8", r"N93\.9"), (r"N80", r"R10\.2"),       # TAB R32 Excludes1「stress incontinence (N39.3-N39.4-)」、N39.3 Excludes1「mixed incontinence (N39.46)」
    (r"J0[1-59]|J1|J2[0-2]|J3[01]", r"R05\..*|R09\.81|R07\.0|R50\.9"), (r"J4[3-7]|J1[2-8]|I50", r"R06\.(?:0.*|2)|R05\..*"), (r"J96|J80", r"R06\..*|R09\.02"),         # TAB R06 Excludes1「respiratory failure (J96.-)」、R06.2「asthma (J45.-)」
    (r"J20", r"J40"), (r"J44", r"J4[0-2](?:\..*)?"), (r"J43", r"J44\.9"), (r"J4[12]", r"J40"), (r"J0[1-59]|J1[01]", r"J06\.9|J00"), (r"J1[01]|J03|J36", r"J02\.9"), (r"J01", r"J32\.9"),              # TAB J40、J42、J06、J00、J01 Excludes1；IDX「Disease, lung, obstructive, with emphysema = J43.9」
    (r"I2[0-5]", r"R07\.(?:[2489].*)"), (r"I4[78]", r"R00\.(?:0|2)|I49\.9"), (r"I50", r"R60\..*|J81\..*"), (r"I10|I1[1-3]", r"R03\.0"), (r"I2[1-5]", r"I51\.9"),       # TAB R00.0 Excludes1「paroxysmal tachycardia (I47.-)」；其餘 I.B.5
    (r"G4[34]", r"R51\.9"), (r"G40", r"R56\.9"), (r"H81", r"R42"), (r"G47\.3", r"R06\.(?:81|83)|G47\.9"), (r"G2[0-5]", r"R25\.1"), (r"G51\.0", r"R29\.810"), (r"G45|I6[0-3]", r"R29\.5"),       # TAB G43、G44 Excludes1「headache NOS (R51.9)」、H81「vertigo NOS (R42)」、R06.81、R25、R29.810
    (r"F0[1-3]|G30|G31\.84", r"R41\.(?:3|81|82|89)|R54"), (r"F33|F31", r"F32\..*"), (r"F20|F25", r"F29|F2[23]"), (r"F4[0-3]\.[01].*|F43\.2.*", r"F41\.9"),        # TAB R41 Excludes1、F32 Excludes1「bipolar (F31.-), recurrent (F33.-)」
    (r"E1[013]\.", r"R73\..*|R81|R35\..*"), (r"E89\.0", r"E03\.9"), (r"E78\.2", r"E78\.(?:00|1|5)"), (r"E78\.[0-4]", r"E78\.5"), (r"E05|E0[36]\.", r"E07\.9"),         # TAB E03 Excludes1「postprocedural hypothyroidism (E89.0)」；E78.2 名稱「Mixed hyperlipidemia」
    (r"D5[0-9]|D6[0-3]", r"D64\.9"), (r"D61\.8.*", r"D70\.9|D69\.6"), (r"D69\.3", r"D69\.6"), (r"C8[1-8]|C9[0-6]", r"R59\..*"),            # I.B.5；較明確的在前
    (r"H40|H2[0-2]|H1[0-6]|H00", r"H57\.1.*"), (r"H2[56]|H35|H52|H40", r"H53\.8|H54\.7"), (r"H6[0-6]", r"H92\.0.*"), (r"E1[013]\.3|H35\.[3]", r"H35\.0?9"),       # I.B.5
))
#: 同一個病分在好幾類（急性、慢性、部位）：找更貼近的代碼時一起看
_GROUPS = ("F32 F33", "F30 F31", "H25 H26", "J20 J40 J41 J42", "J42 J43 J44", "K80 K81", "K35 K36 K37", "K85 K86", "M80 M81", "M05 M06", "M1A M10", "N10 N11 N12", "N30 N39", "J01 J32", "J03 J35", "J02 J31", "H65 H66", "I20 I25", "I21 I22 I25",
           "J09 J10 J11", "J12 J13 J14 J15 J16 J18", "D50 D51 D52 D53 D64", "N00 N02 N03 N04 N05", "G30 F02 F03", "I80 I82", "N70 N71 N73", "I60 I61 I62", "I63 I69", "B16 B17 B18 B19", "E03 E89", "K25 K27", "M15 M16 M17 M18 M19", "H81 R42", "M75 M25", "K40 K41 K43", "K70 K74", "G43 G44", "I26 I27", "K55 K56")
NEXT = {one: tuple(other for some in _GROUPS if one in some.split() for other in some.split() if other != one) for group in _GROUPS for one in group.split()}
#: 表現<病因：兩個都有時，後面那幾類要排在前面
_ORDER = """A03.9<D59.31
A40<J95.02 K94.02 K94.12 K94.22 K95.01 K95.81 O03-O07 O08.0 O75.3
A40.3<D59.31
A41<J95.02 K94.02 K94.12 K94.22 K95.01 K95.81 O03-O07 O08.0 O75.3
B16<C22
B17.1<C22
B18.0-B18.1<C22
B18.2<C22
B20<D59.31 O98.7
B39<B20
B90.8<E35
B91<M89.6
B95<A48.3 J95.851 K95.01 K95.81 M71.0 M71.1 M72.6 M72.8 O23
B95-B96<L02 M65.0 P23.6
B95-B97<E06.0 G06 H65 I30.1 I33.0 I40.0 J01 J02.8 J03.8 J04 J05 J06.9 J32 J36 J37 J85 J86 K65 M46.3 M60.0 M86 N10 N11 N13.6 N30 N34 N39.0 N41 N43.1 N45 N47.6 N47.7 N48.1 N48.2 N49 N70 N71 N72 N73 N76 O03.37 O03.87 O04.87 O07.37 O08.82 O75.3 O85 O86
B95.0-B95.2<M00.2
B95.0-B95.5<G00.2
B95.3<D59.31
B95.4-B95.5<M00.2
B95.61-B95.8<G00.3 M00.0
B96<A48.3 G00.8 J95.851 K95.01 K95.81 M00.8 M71.0 M71.1 M72.6 M72.8 O23
B96.2<D59.31
B96.5<E84.0
B97<J95.851 P23.0
B97.4<H65 J06.9
B97.7<R85.82 R87.82
C46<B20
D46<D75.81
D59.3<M31.11
D63.0<C00-D49
D63.1<N18
D63.8<A18.89 A52.79 B50.0-B54 B70.0 B76.0-B76.9 E00.0-E03.9
D65<R65.11 R65.2
D69.42<Q87.2
D72.18<C93.1
D75.81<C50
D77<A50.0 B50.0-B54 B65.0-B65.9 B67.0-B67.9 E54 E85
D84.81<C00-C96 E08-E13 Q90-Q99
D89.81<M31.11
E08<C00-C96 E24 E40-E46 E84 K85-K86 P35.0
E13<E89.1
E34.0<C7A D3A
E35<A50.5
E66<E88.81 O99.21
E87<E86
E87.70<M31.11
F02<A52.17 A81.0 A81.9 B20 B56 B57 E00-E03 E52 E53.8 E75.4 E83.0 E83.52 G10 G20 G30 G31.01 G31.09 G31.83 G35 G40 M30.0 M32
F02.80<A81 G31
F02.81<A81 G31
F02.82<A81 G31
F02.83<A81 G31
F02.84<A81 G31
F02.A0<A81 G31
F02.A1<A81 G31
F02.A2<A81 G31
F02.A3<A81 G31
F02.A4<A81 G31
F02.B0<A81 G31
F02.B1<A81 G31
F02.B2<A81 G31
F02.B3<A81 G31
F02.B4<A81 G31
F02.C0<A81 G31
F02.C1<A81 G31
F02.C2<A81 G31
F02.C3<A81 G31
F02.C4<A81 G31
F05<G30
F06.7<A81 B20 E53 G10 G20 G30 G31 M32
F11<K85.3
F48.2<G12.21 G35 I69
F54<J45 K25 K51 K58 L23-L25 L50
F70-F79<E00 Q90
F88<G40.42
G00.1<D59.31
G02<A80 B39 B56
G05<A80 B20 B25.8 B75 B83.2 H66.01-H66.4 M32.19 P37.1
G07<B65
G13.0<C00-D49
G13.1<C00-D49
G13.2<E00.1 E03
G32.0<D51.0 D51.3 D51.9 E53.8
G32.8<C00-D49 E00.0-E03.9 E52-E53 E85
G32.81<K90.0 M35.9
G44.3<F07.81
G46<I60-I69
G53<C00-D49
G55<C00-D49
G62.81<R65.11 R65.2
G63<C00-D49 E00-E07 E15-E16 E20-E34 E40-E64 E70-E88
G72.81<R65.11 R65.2
G73.1<C00-D49
G73.3<C00-D49 E05
G73.7<E20 E21.0 E21.3 E74.0 E75
G82.2<Q05
G82.5<I69.06 I69.16 I69.26 I69.36 I69.86 I69.96
G83.5<I69.06 I69.16 I69.26 I69.36 I69.86 I69.96
G91.4<A50.4 C00-D49 E88.02
G93.41<M31.11 R65.11 R65.2
G99.0<E05 E85 M10 M1A
G99.2<C00-D49
G99.8<E56.9 E85
H01.8<L51
H02.22<L51
H02.84<L51
H10.22<L51
H10.82<L71
H11.23<L51
H11.42<L51
H16.0<L51
H16.22<L51
H17<L51
H22<A30 B89 M10 M1A
H26.21<H20.1
H26.23<H40-H42
H28<E03 E20 E40-E46 G71.1
H31<H44.2A
H32<A30 B39 P37.1
H33<H44.2C
H36<D57 E75
H40-H42<E08.39 E09.39 E10.39 E11.39 E13.39
H42<E08.39 E09.39 E10.39 E11.39 E13.39 E70-E88 Q13.1 Q13.81
H47.61<G40.42
H61.1<M10 M1A
H62.4<A46 L01.0
H62.8<M10 M1A
H67<B00-B34 E88.02
H72<H65 H66.1 H66.2 H66.3 H66.4 H66.9 H67 J10.83 J11.83
H94.0<B65-B89
H94.8<A50.0
I10-I16<G31.84
I21.A1<D50.0-D64.9 I47.0-I47.9 J44 R57.0-R57.9
I21.A9<I97.190 I97.790
I25.82<I25
I25.83<I25.1 I25.7 I25.81
I25.84<I25.1 I25.7 I25.81
I27.2<P24.01 P24.11 P24.21 P24.31 P24.81
I31.31<C00-D49
I32<B39
I39<A78 B39
I41<A75.0-A75.9
I42<O99.4
I43<E05.0-E05.9 E74.0 E85 M10 M1A
I45.9<H49.81
I47<O00-O07 O08.8 O75.4
I49<O00-O07 O08.8 O75.4
I50<I09.81 I11.0 I13 I97.13 O00-O07 O08.8 O75.4
I52<A50.5 B65.0-B65.9 E76.3
I5A<A41 I16.0 I26 I27.0 I27.2 I35 I40 I42 I47 I50 I51.81 N17 N18
I67.841<O15.00-O15.9
I68.0<E85
I70.92<I70.2 I70.3 I70.4 I70.5 I70.6 I70.7
I71<A52.01
I74<I76 O00-O07 O08.2 O88
I76<I33.0 J85
I78.8<M31.11
I79.8<E85
I80<O00-O07 O08.7 O22 O87
I82<O00-O07 O08.7 O22 O87
J01<J09.X2 J10.1 J11.1
J12<J09.X1 J10.0 J11.0
J12-J18<J95.89
J12.82<U07.1
J13<D59.31 J09.X1 J10.0 J11.0
J14<J09.X1 J10.0 J11.0
J15<J09.X1 J10.0 J11.0
J16<J09.X1 J10.0 J11.0
J17<A78 B65.0-B65.9 I00
J18<J09.X1 J10.0 J11.0
J34.81<D70
J69<J95.89
J69.1<U07.0
J70.4<U07.0
J80<M31.11 U07.0
J82.83<J45
J84.03<E83.1
J84.11<M31.11
J84.170<D86 J60-J70 M05.00-M06.9 M30-M36
J84.178<M05.00-M06.9 M32.0-M32.9 M34.0
J91.0<C00-D49
J91.8<B74.0-B74.9 J09.X2 J10.1 J11.1
J93.12<B59 C34 C78.0 E84 J82 J84.81 K22.3 N80.B Q87.4
J96.0<J68 R65.11 R65.2
J99<A50.0 A50.5 B65.0-B65.9 D89.1 E85 E88.02 M45
K05.1<O99.61
K12<L51
K12.3<D70
K23<A50.5
K31.84<E08.43 E09.43 E10.43 E11.43 E13.43 F50.0 M34
K31.89<K76.6
K56.41<G90.4
K67<A50.0 B65.0-B83.9
K72<M31.11
K72.0<R65.11 R65.2
K74.0<K75.81
K76.5<M31.11
K76.81<K70.3 K74.6
K77<A50.0 A50.5 B27.0-B27.9 B65.0-B65.9 E85 P37.1
K80<D57.09 D57.218 D57.418 D57.438 D57.458 D57.818
K82.A<K80.00-K80.19 K80.40-K80.47 K80.60-K80.67 K81
K82.A1<K80.0 K80.4 K80.6
K82.A2<K80.0 K80.4 K80.6
K92.81<D70
L03.221<J95.02
L03.311<K94.02 K94.12 K94.22 K95.01 K95.81
L13.0<K90.0
L30.8<D89.81
L49<L00 L51
L62<M89.4
L65.9<D89.81
L86<M02.3
L88<K50 K51
L89<G90.4 I96
L97<E08.621 E08.622 E09.621 E09.622 E10.621 E10.622 E11.621 E11.622 E13.621 E13.622 I70.23 I70.24 I70.26 I70.33 I70.34 I70.36 I70.43 I70.44 I70.46 I70.53 I70.54 I70.56 I70.63 I70.64 I70.66 I70.73 I70.74 I70.76 I83.0 I83.2 I87.01 I87.03 I87.31 I87.33 I96
L98.41-L98.49<E08.622 E09.622 E10.622 E11.622 E13.622
L98.49<I70.25 I70.26 I70.35 I70.36 I70.45 I70.46 I70.55 I70.56 I70.65 I70.66 I70.75 I70.76
L99<E85
M01<A01.1-A01.4 A30 A92.1 B35-B49
M02<A04.6 A50.5 B15-B19 I33.0
M14.8<D57 E00-E03 E05 E21 E83.11 E85 K90.81 L51 L52
M36.0<C00-D49
M36.1<C90.0 C91-C95 C96.A
M36.2<D66 D67 D68.0 D68.1
M36.4<D69.0
M36.8<D80 E70.2
M49<A01-A04 A23 E21.0 G60.0
M51.A0<M51.06 M51.16 M51.26
M51.A1<M51.06 M51.16 M51.26
M51.A2<M51.06 M51.16 M51.26
M51.A3<M51.17 M51.27
M51.A4<M51.17 M51.27
M51.A5<M51.17 M51.27
M62.84<G71 G72 G73
M63<A30 B65 B75 C49 C79.89 D21 D48.1
M89.7<C40 M80 M81 M86 M87 M89.5
M90.5<D50-D64
M90.6<C40 C41
M90.8<E55.0 E83.3
M94.3<M93.0
N08<A40.0-A41.9 A50.5 C90.0 D57.0-D57.8 D65 D89.1 E85 M10 M1A M31.7
N13.8<N40.1 N40.3
N16<A23.0-A23.9 A40.0-A41.9 C81.0-C85.9 C90.0 C91-C95 C96.0-C96.9 D89.1 E74.0 E83.0
N17<I75.81 M31.11 R65.11 R65.2
N17.9<B33.4
N18<E08.22 E09.22 E10.22 E11.22 E13.22 I12 I13 I75.81
N18.1-N18.6<Q87.81
N22<B65.0-B65.9 M10 M1A
N29<B65.0-B65.9 E83.5 E85
N33<B65.0-B65.9
N39.0<G90.4
N39.3<N36.4
N39.3-N39.4<N31
N39.4<N40.1 N40.3
N48.32<D57.09 D57.218 D57.418 D57.438 D57.458 D57.818
N51<B74.0-B74.9
N76.81<D70
N77.0<M35.2
N77.1<B80
O34<O65.5
O66.41<O71.0 O71.1
O75.82<O33.9 O34.21
P00.82<P00.89
P56.99<D56.0
P91.811<P52 P57 P78.81
Q55.3<E84
R04.89<M31.11
R05.4<R55
R10.84<U07.0
R13.1<I69
R15<K62.81 K62.89 N81.6
R17<D89.81
R18.0<C56 C78.6
R19.7<D89.81 U07.0
R23.2<N95.1
R29.7<I63
R33.8<N40.1 N40.3
R35<N40.1
R35.0<N40.3
R35.1<N40.3
R39.1<N40.1
R39.11<N40.3
R39.12<N40.3
R39.14<N40.3
R39.15<N40.3
R39.16<N40.3
R47.82<G20
R50.81<C91-C95 D57 D70
R57.1<K52.21
R61<N95.1
R63.4<U07.0
R65.2<A41.9 O03.37 O03.87 O04.87 O07.37 O08.82 O85 P36
R97.21<C61
U09.9<I26 J84.10 J96.1 M35.81 R43.8"""
_FIND = tuple((rule(row[0]), rule(row[1]), row[2], row[3], "".join(row[4:])) for row in _JOINED)


@lru_cache(maxsize=1 << 12)
def joined(first: str, second: str) -> Joined | None:
    """這兩個代碼官方只用一個（或要改寫）時怎麼改；`first` 是主要的那一個。"""
    for one, two, new, keep, also in _FIND:
        if (m := one.fullmatch(first)) and (n := two.fullmatch(second)):
            code = first if new == "=" else f"{m[1]}{int(m[2]) + 1}" if new == "K57" else (m if m.re.groups else n).expand(new)
            return Joined(code, keep[0] == "-", also, keep[-1] == "?")
    return None


def repeats(code: str, others: Iterable[str]) -> bool:
    """同一份病歷裡已經有更明確的代碼，這一個不必再勾。"""
    others = [other for other in others if other != code]
    return any(repeated.fullmatch(code) if repeated.pattern[-1] in "*)" or "\\." in repeated.pattern else repeated.match(code) for kept, repeated in _REPEATS
               if any(kept.match(other) for other in others))


@lru_cache(maxsize=1)
def _order() -> dict[str, list[tuple[str, str, tuple[tuple[str, str], ...]]]]:
    """表現的前三碼 →（從哪裡, 到哪裡, 前面可以是哪幾段）。"""
    found: dict[str, list[tuple[str, str, tuple[tuple[str, str], ...]]]] = {}

    def span(text: str) -> tuple[str, str]:
        low, _dash, high = text.partition("-")
        return low, high or low
    for row in _ORDER.split("\n"):
        late, early = row.split("<")
        low, high = span(late)
        before = tuple(map(span, early.split()))
        for number in range(int(low[1:3]), int(high[1:3]) + 1) if low[1:3].isdigit() and high[1:3].isdigit() else ():
            found.setdefault(f"{low[0]}{number:02d}", []).append((low, high, before))
    return found


def _in(code: str, low: str, high: str) -> bool:
    return low <= code and code[:len(high)] <= high


@lru_cache(maxsize=1 << 12)
def first(early: str, late: str) -> bool:
    """官方規定兩個都有時 `early` 要排在 `late` 前面。"""
    return any(_in(late, low, high) and any(_in(early, *span) for span in before) for low, high, before in _order().get(late[:3], ()))


def goes_with(one: str, two: str) -> bool:
    """官方要求兩個都寫的（不論誰在前面）。"""
    return first(one, two) or first(two, one)


def _possible() -> frozenset[str]:
    """`_JOINED` 可能改成的代碼。"""
    ends = {"M51.1": "4567", "N04.": "01234567", "M51.0": "456", "M47.1": "123456", "M50.1": ("0", "1", "3", "20", "21", "22", "23"), "M47.2": "12345678", "K25.": "4", "K26.": "4", "K27.": "4", "K28.": "4", "K57.1": "13", "K57.3": "13", "K57.5": "13", "K57.9": "13",
            **{f"K29.{n}": "1" for n in range(10) if n != 1}, **{f"N30.{n}": "1" for n in (0, 1, 2, 3, 4, 8, 9)}, **{f"E{n}.": ("319", "641", "649") for n in (10, 11, 13)}}
    fixed = {part for _one, _two, new, _keep, *also in _JOINED for part in (new, *also) if re.fullmatch(r"[A-Z]\d\d\.\w+", part)}
    return frozenset(fixed | {start + end for start, some in ends.items() for end in some})


CODES = _possible()
