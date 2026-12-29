"""診斷欄常見、病名表和官方索引查不到（或查到別的病）的整句寫法，和同一個縮寫在別科的意思。

`tidied` 先把寫法整理成規則認得的樣子；`found` 找出這裡列的說法；`elsewhere` 是「這幾個字說的不是病」。
代碼都照官方英文索引，寫在每一行後面的是索引條目。
"""
from __future__ import annotations

import re
from collections.abc import Collection, Iterator

from . import specialty, teeth

SKIN = "皮膚科"

# ── 先整理寫法 ──
_NTH = {"1st": "thumb", "2nd": "index finger", "3rd": "middle finger", "4th": "ring finger", "5th": "little finger"}
#: 「Trigger finger, Rt 4th」「Rt 4th trigger finger」
_TRIGGER = re.compile(rf"\b(trigger (?:finger|digit)s?\s*[,，:：(（]?\s*(?:(?:of )?(?:right|left|rt|lt|R|L)\b\.?\s*)?)({'|'.join(_NTH)})(?:\s+(?:finger|digit))?\b|\b({'|'.join(_NTH)})(?=\s+trigger (?:finger|digit))", re.I)
#: 只在同一行裡換：「\s」不含換行，不然會把兩項診斷黏在一起
_TIDY = tuple((re.compile(pattern.replace(r"\s", r"[^\S\n]"), re.I), new) for pattern, new in (
    (r"(?m)([,，+/&、]\s*)tetanus(?: toxoid| shot| given)?(?=\s*(?:[,，;；+]|$))", r"\1"), (r"(?m)^(\s*(?:[-#*]|->)?\s*)tetanus(?= (?:toxoid|shot|given|prophylaxis)|\s*[,，+&])(?: toxoid| shot| given| prophylaxis)?", r"\1"),      # 打破傷風針
    (r"[^\n ,，;；。]*癌(?:症)?(?:多專科)?團隊(?:會議|討論)?|\b(?:tumou?r|cancer) (?:board|conference|team)(?: meeting)?", ""), (r"(?:建議|請|轉|會診|照會)[^\n ,，;；。]{0,8}科[^\n ,，;；。]{0,3}(?:評估|檢查|排除)[^\n,，;；。]*", ""),        # 「建議內科評估高血脂」
    (r"後(?:再)?看(?:一下)?疤(?:痕)?(?=[ ,，;；。\n]|$)", ""), (r"(?:眼|內|外|牙|皮膚|耳鼻喉|心臟|復健|麻醉|婦產|泌尿|骨|神內|神外)科先(?:看|評估|處理|治療)[^\n,，;；。]*", ""),
    (r"\b(?:varicose veins?|VV) (?:of |over |in |on )?(?:the )?(?:(?:left|right|lt|rt|L|R|both|bilateral)\b\.?\s*)?(?:lower )?(?:legs?|limbs?|extremit\w+)?\s*with (?:an? |chronic )*ulcers? (?:of |over |at |on )(?:the )?((?:left|right|lt|rt|L|R)\b\.? (?:medial |lateral |inner )?(?:ankle|calf|malleolus|leg|foot|heel|thigh))", r"venous ulcer, \1, with varicose veins"),
    (r"\bvaricose veins? (?:of |over |in |on )?(?:the )?(left|right|lt|rt|L|R)\b\.? (?:lower )?(?:leg|limb|extremity)\s*with (?:an? |chronic )*(ankle|calf|foot|heel) ulcers?", r"venous ulcer, \1 \2, with varicose veins"),
    (r"\bTM[DJ]\s*[,，]\s*((?:left|right|bilateral|Lt|Rt|L|R)\b\.?)\s*[,，]\s*(disc displacement with(?:out)? reduction)", r"\1 TMJ \2"), (r"安[格氏]*氏?\s*第?([一二三])[級類]\s*(?:咬合不正|異常咬合)", r"第\1級咬合不正"),
    (r"\bskeletal (?=class (?:I{1,3}|[1-3])\b)", ""), (r"(?:下[頜顎頷]下腺|頜下腺|唾液腺|涎腺)(?:導管)?(?:內)?結石", "sialolithiasis"),
    (r"(mandib\w+ (?:fx|fractures?))\s*[,，:]\s*((?:left|right|lt|rt|L|R)\b\.? ?\w+)\s*(?:\+|&|and)\s*((?:left|right|lt|rt|L|R)\b\.? ?\w+)", r"\1, \2; mandible fracture, \3"),
    (r"(?:後|再)看(?:一下)?[^\n,，;；。]{0,6}(?:情況|情形|狀況|變化)", ""), (r"(\bstage\s?(?:[1-4]|I{1,3}|IV))\s+-\s*(?=[a-z])", r"\1, "),
    (r"(?m)^(\s*(?:(?:A|Imp(?:ression)?|Dx|Assessment|Diagnosis|診斷)\s*[:：]\s*)?(?:[-#*]|\d+[.)、])?\s*)([^\n,，;；:：/]{3,40}?)\s*[,，]?\s*(?:r/o|待排除)\s*$", r"\1r/o \2"),                                     # 「appendicitis, r/o」
    (r"(?:若|如果?|一旦|萬一)?有[^,，;；。\n]{1,24}(?:請|要|應|須|需|再|就)?(?:速|立即|立刻|馬上|盡快|儘快|盡速|儘速|隨時|提早|提前)(?:回|掛|到|來|至|就)[^,，;；。\n]{0,8}", ""),       # 「有寒顫或低血壓速回急診」：交代病人的話
    (r"\biNPH\b", "normal pressure hydrocephalus"), (r"\bpost[- ]COVID(?:-?\s?19)?\s+(?=(?:persistent |chronic |dry )?(?:cough|dyspnea|fatigue|DOE|headache|insomnia|brain fog)\b)([a-z ]+)", r"\1, post COVID-19 condition"),
    (r"\b(N?PDR)\s+with\s+(vitreous hemorrhage|VH)\s*[,，]\s*(OD|OS|OU|right eye|left eye|both eyes)\b", r"\1, \3, with \2, \3"),
    (r"\bretinal (?:tear|break)s?\s*[,，(（]\s*(?:horseshoe|flap)(?: type| shaped?)?\s*[)）]?", "horseshoe tear"),
    (r"\bvit(?:amin|\.)? ?D3? (?=(?:deficien|insufficien))", "vitamin D "), (r"\bLBP(?= with\b)", "low back pain"), (r"\b(?:nocturnal|severe|recurrent|frequent)\s+(?=hypoglyc[ae]mia)", ""), (r"\b(?:PJP|PCP)\s*[/&+]\s*(?=(?:flu|influenza|pneumo\w*|PCV\w*|covid\w*)\s*vaccin)", ""),
    (r"\s*[,，]?\s*resolved clinically(?=[^;；。\n]{0,20}(?:f/?u|follow))", ""), (r"\b(CSOM|COM)\s*[,，]?\s*((?:left|right|lt|rt|bil\w*)\b\.?)?\s*[,，]?\s*(tubotympanic|atticoantral)(?: type)?\b", r"\3 \1, \2"),
    (r"倒流感", "倒流"), (r"感冒藥|\bcold (?:medicines?|meds?|remed(?:y|ies))\b", "藥"), (r"\bachillis\b", "achilles"), (r"\bepistax+s?is\b", "epistaxis"), (r"\bhypertention\b", "hypertension"), (r"\bpnuemonia\b", "pneumonia"),
    (r"(?:(?<![A-Za-z])(?:ER|ED|LMD)(?![A-Za-z])|急診|外院|診所|他院|別院)\s*(?:醫師|醫生)?\s*(?:說|said|told)(?:是|為)?\s*", "r/o "),                                          # 「ER 說蜂窩性組織炎」：別人的診斷，列出來就好
    (r"\b(bronchitis|sinusitis|tonsillitis|pharyngitis|laryngitis|cystitis|prostatitis|pyelonephritis|pancreatitis|cholecystitis|cholangitis|appendicitis|gastritis|urticaria)\s*[,，]\s*(acute|chronic)\b", r"\2 \1"),
    (r"\b(?:uncontrolled|poorly[- ]controlled|not well[- ]controlled)\s+(?=(?:HTN|hypertension|HCVD)\b)", ""), (r"\b((?:in)?complete)\s+((?:tetra|quadri|para)plegia)\b", r"\2, \1"),
    (r"\bDM foot(?=\s*(?:numb|pain|care|exam|screen|educat|check|paresth|tingl|burning))", "DM, foot"), (r"\bplantar\s*[(（]\s*(midfoot|heel)\s*[)）]", r"\1"),
    (r"\bHCV[- ]related\s+((?:liver )?cirrhosis[^\n;；]{0,25}?)\s*[,，(（]?\s*(?:s/p )?SVR\b\s*[)）]?", r"\1"), (r"\b(V-?P shunt\w*|LP shunt\w*|shunting)\s+(?:for|due to)\s+", r"\1, "),
    (r"\b(venous|stasis|varicose)( leg)? ulcers?\s+with varicose veins?\s*[,，]?\s*((?:(?:left|right|lt|rt|L|R|both|bil)\b\.?)[^,;，；\n]{0,18})", r"\1\2 ulcer, \3, with varicose veins"),
    (r"\bpathologic(?:al)? fractures?\s*[,，:：]\s*", "pathological fracture of "), (r"\b((?:selective |modified |radical |supraomohyoid )*neck dissection|SOHND|MRND|SND|RND)\b", "LN dissection"),
    (r"\b((?:ischemic |acute )*(?:stroke|infarct(?:ion)?|CVA))\s*[,，(（]\s*(?:suspect(?:ed)?|r/o|favou?r|probable)\s+(?:the )?(?:left|right|lt|rt|L|R)?\.?\s*(?:MCA|ACA|PCA|PICA|AICA|BA|ICA|vertebrobasilar)\b(?: territory| infarct\w*| occlusion)?\s*[)）]?", r"\1"),
    (r"\bpost\s+(?=(?:L|R|left|right|lt|rt|bil\w*)\.?\s+(?:total |partial |hemi-?)?(?:TK[RA]|TH[RA]|\w*arthroplasty|knee|hip))", "s/p "),
    (r"([,，]\s*(?:right|left|rt|lt|bil(?:ateral)?|od|os|ou))\s*[:：]\s*(?=[A-Za-z])", r"\1; "),                                     # 「ACHILLES TENDINITIS, RT: ECCENTRIC EXERCISE」
    (r"\b(?:AOM|acute otitis media)\s*[,，]?\s*((?:left|right|lt|rt|bil(?:ateral)?|both)\b\.?)?\s*[,，(（]?\s*(?:suppurative|purulent)\b\s*[)）]?", r"acute suppurative otitis media, \1"),
    (r"\b(CSOM|COM|chronic (?:suppurative )?otitis media)\s*[,，]\s*(left|right|lt|rt)\b\.?\s*[,，]?\s*with\s+((?:central|marginal|attic|total)\s+)?(?:TM |tympanic membrane )?perforation", r"\1, \2, \2 TM \3perforation"),
    (r"(\b(?:PCO|posterior capsul\w+ opaci\w+)[^;；。\n]{0,6}?)\s*[(（]after[- ]?cataract[)）]", r"\1"),
    (r"\bankle sprain\s*[,，(（]?\s*(ATFL|deltoid ligament)\b[)）]?(?:\s*(?:injury|tear|sprain))?", r"\1 sprain"),                    # 「right ankle sprain, ATFL」
    (r"(?<=\w) (?-i:c) (?=(?:LUTS|BPH|DM|HTN|CKD|[a-z]{4,})\b)(?<!vitamin c )(?<!hepatitis c )(?<!type c )(?<!child c )(?<!class c )(?<!stage c )(?<!grade c )(?<!vit c )", " with "),      # 「BPH c LUTS」
    (r"\bAMA\b\s*[,，(（]?\s*(?=multi(?:para|gravida))", "elderly "), (r"\b(multi(?:para|gravida))\s*[,，]\s*AMA\b", r"elderly \1"),
    (r"\bSASD\b(?=\s*bursitis)", "subacromial"), (r"\bpseudo-?gout\b", "pseudogout"), (r"\bCPPD(?: arthritis| arthropathy| disease)?\s*[(（]\s*pseudogout\s*[)）]", "pseudogout")))
#: 「Pressure ulcers: right hip stage 4; right heel stage 2」：分號後面還是同一串
_ULCERS = re.compile(r"\b(?:pressure|decubitus|bed)\s?(?:ulcer|sore|injur)\w*\s*[:：][^\n]*", re.I)
_NEXT_ULCER = re.compile(r"[;；](?=[^\n;；]{0,30}\b(?:stage|grade|gr|st)\b\.?\s*(?:[1-4]|I{1,3}V?|IV)\b)", re.I)


_JAW_PART = re.compile(r"(?<!mandibular )(?<!of )(?=\b(?:angle|(?:para)?symphysis|condyle|subcondyl(?:e|ar)|ramus)\b)", re.I)
_JAW = re.compile(r"[^\n;；]*mandib[^\n;；]*|[^\n;；]*下[頷顎]骨[^\n;；]*", re.I)
_SHOT = re.compile(r"(?:^|(?<=\n))[^\n]*?(?:\bvaccinations?\b|\bimmuni[sz]ations?\b|疫苗)\s*[:：,，(（][^\n]*", re.I)
_GIVEN = re.compile(r"[^\n]*\b(?:MMR|PCV\s?\d*|DTaP\w*|5-in-1|HBV|HAV|vaccin\w*)\b[^\n]*(?:\bgiven\b|施打|接種|已打)[^\n]*", re.I)
_AGAINST = re.compile(r"\b(influenza|flu|COVID-?19|pneumococc\w+|HBV|HAV|HPV|zoster|shingles|Tdap|tetanus|MMR|varicella|rabies)\b(?!\s*(?:vaccin|shot|Ag\b|PCR))", re.I)


_LEFT_DASH = re.compile(r"[^\S\n]+[-–—:：][^\S\n]*(?=$|[\n;；。])")
#: 交代病人的話、以後才會做的事：不是現在的診斷
_ADVICE = tuple((re.compile(pattern.replace(r"\s", r"[^\S\n]"), re.I), new) for pattern, new in (
    (r"(?:^|(?<=[ ,，;；。\n]))[^ ,，;；。.\n]{1,16}(?:掛|回|送)急診", ""), (r"\b(?:may|might|could) (?:become|develop|progress to|turn into|cause|lead to|result in)\b[^,，;；。\n]{1,40}", ""),
    (r"\bavoid(?:ing)?\s+[^,，;；。\n]{1,40}(?:\s*[,，]\s*(?:and |or )?(?:dehydration|constipation|infection|falls?|trauma|hypoglyc\w+|hypotension|smoking|alcohol|NSAIDs?)\b)*", ""),
    (r"(?<!cardiac )(?<!pre-op )(?<!preoperative )(?<!cardiovascular )\b(?:evaluat\w*|work-?up) for\s+", "r/o "), (r"再評估", "r/o "), (r"(?:討論|說明|考慮)[^,，;；。\n]{0,6}(?:洗腎|透析)[^,，;；。\n]{0,6}", ""), (r"骨質?疏?鬆症?(?=藥|針|用藥|門診)|(?<=照會)骨質?疏?鬆症?", ""),
    (r"\b(?:observe|watch(?: out)?|look out|be alert)\s+for\s+[^;；。\n]*", ""), (r"(?:遇到?|若|如果?)(?:有)?(?:感冒|發燒|生病)[^,，;；。\n]*", ""), (r"(?:建議|考慮|鼓勵)(?:施)?打[^,，;；。\n]{0,14}疫苗", ""),
    (r"(抽血|驗血|\blabs?|\bblood tests?|\bscreening|\bcheck)\s*[(（][^)）\n]*[)）]", r"\1"), (r"聽障鑑定|聽力障礙鑑定", "鑑定"),
    (r"(?:^|(?<=\n))\W*[^\n:：,，]{2,24}\s(?:f/?u|follow(?:ed)?[- ]?up)\s+(?:at|by)\s+(?:CV|GI|GU|GYN|Meta|Nephro\w*|Neuro\w*|Chest|Ortho|LMD|\w+ (?:OPD|clinic))\b[^\n]*", ""),        # 「CAD f/u at CV」：在別科看
    (r"(?:^|(?<=[ ,，;；。\n]))[^,，;；。\n]{1,16}(?:要|請|須|即|就|立即|立刻|隨時|再)回診", ""), (r"感冒(?:時|要)?(?:避免|少吃|不要)[^,，;；。\n]*", ""), (r"(?:\d{1,2}/\d{1,2}\s*)?(?:安排|排)?(?:入|住)院\s*(?:打|做)?\s*(?:chemo\w*|C/T|化療)[^\n;；。]*", ""),
    (r"\bbowel prep\w*|清腸", ""), (r"(?<=stop )感冒(?=藥)", "")))
#: 每一欄都一樣：這幾個字說的不是病，或是同一個病的另一種寫法
_ALIKE = tuple((re.compile(pattern.replace(r"\s", r"[^\S\n]"), flags), new) for pattern, new, flags in (
    (r"[雙兩]側?上眼[瞼皮]的?黃[斑色]瘤", "xanthelasma, bilateral upper eyelids", 0), (r"\b(?:both|bil\.?|BL|bilateral) upper (?:eye)?lids?\b", "bilateral upper eyelids", re.I),
    (r"^(?![^\n]*(?:lepro|lymphom))([^\n]*?)(?<![A-Za-z])BL(?=\s*(?:[,，;；)）]|$|(?:upper|lower|legs?|feet|foot|hands?|arms?|thighs?|knees?|ears?|eyes?|breasts?|cheeks?|soles?|palms?|shins?|calves|ankles?|axilla\w*|groins?|inguinal)\b))", r"\1bilateral", re.M),
    (r"媽媽手冊", "孕婦手冊", 0), (r"(?:洗腎|透析)(?:的)?(?:方式|準備|衛教|選擇)", "", 0), (r"[,，]?\s*\bpost-?\s?infectious(?=\s*(?:cough|咳|$|[,，;；]))", " ", re.I | re.M),
    (r"\b(influenza|flu|COVID(?:-?19)?|pneumoc\w+|PCV\d*|zoster|shingles|HBV|HPV|Tdap)\s*(?:\+|/|&|and|、|,)\s*(?=(?:influenza|flu|COVID(?:-?19)?|pneumoc\w+|PCV\d*|zoster|shingles|HBV|HPV|Tdap)\s*(?:vaccin|shot|疫苗))", r"\1 vaccine, ", re.I),
    (r"(?<![A-Za-z])([RL])['’][tT]\b\.?", r"\1t", 0), (r"\bsecondary (?=Sj[oö]e?gren)", "", re.I), (r"(?<![A-Za-z])([AB])\s+型流感", r"\1型流感", re.I), (r"\b(phimosis)\s*(?:with|and|&|\+|,|，)\s*(?=balano)", r"\1\n", re.I), (r"(包莖)\s*(?:合併|併|及|、|，|,)\s*(?=龜頭)", r"\1\n", 0),
    (r"\bacute sinusitis\s*[,，(（]\s*((?:left|right|lt|rt|bil(?:ateral)?|both)\b\.?\s*)?(maxillary|frontal|ethmoid(?:al)?|sphenoid(?:al)?)\b\)?", r"acute \2 sinusitis, \1", re.I),
    (r"\b(supraspinatus|infraspinatus|SSP|SST)(?: tendon)? (?=(?:partial|complete|full|incomplete)[- ]?(?:thickness )?(?:tear|rupture))", "rotator cuff ", re.I),
    (r"(?m)^(\s*(?:\d{1,2}[.)]\s*)?)((?:Rt|Lt|R|L|right|left|bil(?:ateral)?)\.? (?:TK[AR]|TH[AR]|UKA))\s*[,，]?\s*(\d{1,2} ?(?:d|days?|w|wks?|weeks?|m|mos?|months?)) post-?\s?op\w*", r"\1s/p \2 \3", re.I),
    (r"適應障礙症?\s*[,，(（]?\s*(?:伴有|合併|混合)?\s*(?=焦慮[及與和、]憂鬱|憂鬱[及與和、]焦慮|混合)", "適應障礙症混合", 0), (r"適應障礙症?\s*[,，(（]\s*(?=(?:伴有|合併)(?:焦慮|憂鬱))", "適應障礙症", 0), (r"(適應障礙症混合)(?:混合)?憂鬱[及與和、]焦慮(?:情緒)?", r"\1焦慮及憂鬱情緒", 0),
    (r"(重鬱症|重度憂鬱症|鬱症)\s*[,，(（]?\s*(?:復發型?|反覆發作)", "重鬱症復發", 0), (r"(海洋性貧血|地中海型?貧血)\s*[,，(（]\s*(輕型|帶因者?)\s*[)）]?", r"\1\2", 0), (r"(腸躁症|大腸激躁症)\s*[,，(（]\s*(腹瀉|便秘|混合)型\s*[)）]?", r"腸躁症\2型", 0),
    (r"[^,，;；。\s]{1,8}有人(?:得|感染)?(?:腸病毒|流感|新冠|水痘|感冒|肺炎)", "", 0), (r"(?:上|前|幾)(?:個)?(?:週|禮拜|星期|月)感冒後", "", 0), (r"腸病毒[ 、,，:：]*(?=手足口|皰疹性咽峽)", "", 0),
    (r"(?m)^([ \t]*(?:\d{1,2}[.)][ \t]*)?)((?:Rt|Lt|R|L|right|left|bil(?:ateral)?)\.? (?:TK[AR]|TH[AR]|UKA))[ \t]*[,，]?[ \t]*post-?\s?op\w*[ \t]*(?=\d{1,2} ?(?:d|w|m|day|week|wk|month))", r"\1s/p \2 ", re.I),
    (r"\bcad\b", "CAD", 0), (r"矮小\s*(?=short stature)", "", re.I), (r"\bedentulous\s*(?=#?\s?[1-8][1-8]\b)", "missing ", re.I),
    (r"(?m)^([ \t]*)#(?=[A-Za-z])", r"\1# ", 0), (r"\b(?:exertional|effort) angina\b|\bangina (?:on|with) (?:exertion|effort)\b", "stable angina", re.I), (r"\bpost-?\s?transplant (?=HTN\b|hypertension)", "", re.I),
    (r"([雙左右])側?(?:下肢|腳|腿)靜脈曲張\s*(?:合?併|伴)(?:有)?\s*(?:疼痛|痠痛|酸痛|痛)", lambda m: {"雙": "bilateral", "左": "left", "右": "right"}[m[1]] + " varicose veins with pain", 0),
    (r"\b(short stature|矮小)\s*[,，(（]?\s*(?:familial|constitutional)\s*(?:or|vs\.?|/)\s*(?:familial|constitutional)\w*\s*[?？)）]*", r"\1", re.I), (r"(?<=exacerbation)\s*[,，]?\s*(?:triggered|provoked|precipitated) by (?=URI\b|URTI\b|common cold)", ", ", re.I),
    (r"\babnormal (?:liver function(?: tests?)?|LFTs?)\s*[(（,，]\s*(elevated|high|↑)\s*(ALT|AST|GPT|GOT)\b[)）]?", r"elevated \2", re.I),
    (r"\b(right|left|rt|lt)\.? (?:eardrum|TM|ear drum) (central|marginal|attic|total) perforation(\s*(?:with|and|\+)\s*)(?=(?:conductive|mixed|sensorineural) hearing loss)", r"\2 perforation of \1 ear\3\1 ", re.I),
    (r"\b(right|left|rt|lt)\.? (?:eardrum|ear drum) (central|marginal|attic|total) perforation", r"\2 perforation of \1 ear", re.I),
    (r"\b(NAFLD|MASLD|fatty liver)\s*[,，(（]\s*(?:mild|moderate|severe)\s+steatosis\b\)?", r"\1", re.I), (r"\bquadruple(?= (?:x|for|therapy|\d))", "eradication", re.I),
    (r"((?:皰疹性咽峽炎|手足口[病症]|herpangina|HFMD)\s*)[(（]\s*(?:腸病毒|enterovirus)[^)）\n]*[)）]", r"\1", re.I), (r"\b(?:anterior|posterior) (?=epistaxis)", "", re.I), (r"\b(?:submandibular|parotid|sublingual)(?: gland| duct)? (?=sialo(?:lith|aden))", "", re.I),
    (r"(\bburns?\s*)[(（]\s*(?:superficial|deep)[- ]?partial(?:[- ]thickness)?\s*[)）]", r"\1", re.I), (r"\s*[(（]\s*(?:CDR|MMSE|CASI|HAMD|PHQ-?9|GAF)\b[^)）\n]{0,12}[)）]", "", re.I), (r"\bbipolar( II?)? d/o\b", r"bipolar\1 disorder", re.I),
    (r"\b(?:s/p|post|after)\s+LC\b(?=[^\n]{0,30}(?:POD|wound|day|week|wk|f/?u|follow))", "s/p laparoscopic cholecystectomy", re.I), (r"\baxillary (?=abscess)", "axilla ", re.I),
    (r"\b(long COVID|post[- ]COVID(?: condition| syndrome)?)\s+with\s+(?=[A-Za-z])", r"\1\n", re.I),
    (r"\bunilateral complete cleft lip and palate\b", "complete unilateral cleft lip and palate", re.I), (r"退化性(?=滑脫)", "退化性脊椎", 0),
    (r"\b(?:PD|Parkinson['’]?s?(?: disease)?)[- ]?(?:related )?dementia\b", "Parkinson's disease, dementia", re.I),
    (r"第([一二])型雙(?:相|極)(?:情緒障礙症?|情感(?:性疾患|障礙)|障礙症?|性疾患)?", lambda m: f"bipolar {'I' if m[1] == '一' else 'II'} disorder", 0), (r"目前為?(躁|鬱|憂鬱|輕躁)期", lambda m: f"current episode {'manic' if m[1] == '躁' else 'hypomanic' if m[1] == '輕躁' else 'depressed'}", 0),
    (r"\bBP[- ]?(II|I|2|1)\b(?!\s*[:：=]?\s*\d)", lambda m: f"bipolar {'II' if m[1] in ('II', '2') else 'I'} disorder", 0),
    (r"旋轉肌袖?(部分|完全)(?:撕裂|斷裂)(?:傷)?", lambda m: f"rotator cuff {'partial' if m[1] == '部分' else 'complete'} tear", 0),
    (r"(glaucoma[^\n]{0,12})\n\s*(OD|OS|OU)\b[:：]?\s*((?:mild|moderate|severe)[^\n]{0,8})\n\s*(OD|OS)\b[:：]?\s*(?=mild|moderate|severe)", r"\1, \2 \3, \4 ", re.I)))
#: 只在沒勾皮膚科時：同一個縮寫在別科的意思
_SIDED = r"(?:left|right|bil(?:ateral)?|both|lt|rt|L|R)\b\.?"
_BONES = r"(?:tibial?|fibular?|scaphoid|humer(?:us|al)(?: shaft)?|femur|femoral(?: neck| shaft)?|clavic(?:le|ular)|radius|radial|ulnar?)"
#: 皮膚科以外常見的寫法：整理成骨折、病名規則認得的樣子
_OTHER_WORDS = (
    (rf"(?i:\b(eyelid (?:laceration|tumou?r|mass))\s*[,，]\s*({_SIDED})\s*(upper|lower)(?: lid| eyelid)?\b)", r"\2 \3 \1"), (rf"(?i:\b(metacarpal|metatarsal|toe)s? (fractures?|fx)\s*[,，]\s*({_SIDED})\s*((?:1st|2nd|3rd|4th|5th)(?:\s*(?:&|and|,|/|-|\+)\s*(?:2nd|3rd|4th|5th))*)(?! (?:finger|toe)))", r"\3 \4 \1 \2"),
    (rf"(?i:\bshoulder instability\s*[,，]\s*({_SIDED})\s*[,，(（]\s*recurrent dislocation\b[)）]?)", r"recurrent dislocation of \1 shoulder"), (r"(?i:\b(?:gamekeeper|skier)['’]?s? thumb\b)", "UCL tear, thumb"),
    (r"(?i:\b(?:maxillary|maxilla) (?:fracture|fx)\s*[,，(（]?\s*(le ?fort (?:type )?(?:I{1,3}|[123]))\b[)）]?)", r"\1 fracture"), (r"外踝骨折", "lateral malleolus fracture"), (r"內踝骨折", "medial malleolus fracture"), (r"(?i:\bmallet (?=(?:fracture|fx)))", "distal phalanx "),
    (r"([腳足]?踝|手?腕|膝蓋?|手肘|肩膀?|手指|大腿|小腿)(扭傷|拉傷|挫傷|挫擦傷|擦傷)\s+([左右雙])側?", r"\3\1\2"), (r"(?i:\bankle sprain\s*[,，]\s*(?:recurrent|repeated|chronic)\s*[,，]\s*(?=(?:right|left|bil)))", "ankle sprain, "),
    (rf"(?i:\b((?:osteoporotic|fragility) [^\n,，;；]{{3,30}}(?:fracture|fx))\s*[,，]\s*({_SIDED})\b)", r"\2 \1"), (r"(?i:\b(?:distal radi(?:us|al) (?:fracture|fx)\s*[(（]\s*)(colles|smith|barton)\W{0,2}s?\W{0,2}\s*(?:fracture|fx)?\s*[)）])", r"\1 fracture"),
    (rf"(?i:\b(arthralgia|disc displacement(?: with(?:out)? reduction)?)\s*[,，(（]\s*({_SIDED})\s*TMJ\b[)）]?)", r"\2 TMJ \1"), (r"局部性?牙齦(?:退縮|萎縮)|牙齦局部(?:退縮|萎縮)", "localized gingival recession"), (r"(?:全口|廣泛性?)牙齦(?:退縮|萎縮)", "generalized gingival recession"),
    (r"(?i:\bR/T (?=(?:maxill|mandib|TMJ|TMD|disc|buccal|lower|upper|molar|parotid|neck|knee|shoulder|hip|hand|foot|elbow|wrist|ankle|leg|arm|thigh|cheek|breast)))", "right "), (r"(?i:\bL/T (?=(?:maxill|mandib|TMJ|TMD|disc|buccal|lower|upper|molar|parotid|neck|knee|shoulder|hip|hand|foot|elbow|wrist|ankle|leg|arm|thigh|cheek|breast)))", "left "), (r"[^\s,，;；()（）]*牙周[炎病]\s*[(（]\s*((?i:[a-z ]*periodontitis)[^()（）\n]*)[)）]", r"\1"),
    (r"([左右])側?下顎骨?體部?骨折", lambda m: f"{'left' if m[1] == '左' else 'right'} mandibular body fracture"), (r"([左右])側?下顎骨?角部?骨折", lambda m: f"{'left' if m[1] == '左' else 'right'} mandibular angle fracture"),
    (r"肋骨骨折\s*[,，(（]?\s*([左右])側?\s*第?\s*\d+\s*(?:[-~、,，及和&到至]\s*第?\s*\d+\s*)+[根肋]?", lambda m: f"multiple rib fractures, {'left' if m[1] == '左' else 'right'}"),
    (r"(?i:\bOP (?=(?:(?:vertebral|compression|hip|wrist|spine) )+(?:fracture|fx)))", "osteoporotic "), (r"(?i:((?:compression|vertebral|\bVCF|[TL]\d{1,2})[^\n;；]{0,30}\bs/p )VP\b)", r"\1vertebroplasty"),
    (r"(?i:\bDM foot\s*((?:[(（][^()（）\n]*[)）]\s*)?)with gangrene)", r"T2DM with gangrene"), (r"(?i:\bLac\.(?= ?of\b))", "laceration"), (r"(?i:\b(?:facial|cheek|forehead|chin) scar\b)", "scar"),
    (r"(?i:\b((?:surgical )?wound infection|SSI)([^\n;；]{0,24}?)\s*[,，]\s*superficial\b)", r"superficial surgical wound infection\2"), (r"(?i:(?<=lateral )tongue border(?= (?:cancer|SCC|ca\b|carcinoma)))", "tongue"),
    (r"(?i:(?<![A-Za-z])ant\.\s*(?=(?:chest|neck|abd|thigh|leg|trunk|wall)))", "anterior "), (r"(?i:(?<![A-Za-z])post\.\s*(?=(?:neck|thigh|leg|trunk|calf)))", "posterior "),
    (r"(?i:\b(index|middle|ring|little) (?=(?:flexor|extensor)(?: tendon)?s?\b))", r"\1 finger "), (r"(?i:\b(nursemaid\W?s? elbow|pulled elbow)\s*[,，]\s*([RL])\b\.?)", r"\2 \1"),
    (r"流感(?:疫苗)?\s*(?=第\s*[一二三1-3]\s*[劑針])", "流感疫苗"), (r"(?i:[(（]?\bgen\.?\s+(?=(?:chronic |aggressive |severe |moderate |mild )?periodontitis))", "generalized "),
    (r"顳顎關節(?:疼痛|痛|疼)(?:\s*[(（]\s*(?i:arthralgia)\s*[)）])?", "TMJ arthralgia"), (r"(?i:\bAF (?=(?:open|flat|soft|closed)\b(?![^\n]{0,20}(?:rate|rhythm|DOAC|warfarin))))", "fontanelle "),
    (r"(?i:\b(?:varus|valgus)\s+(?=(?:knee )?(?:OA|osteoarthritis)))", ""), (r"(?i:\s*[,，(（]?\s*(?:[右左](?:側|邊|膝)?較(?:嚴重|痛|明顯|差)|(?:right|left|R|L) (?:side |knee )?(?:is )?(?:worse|more severe|predominant)))\s*[)）]?", ""), (r"(?i:\b(meningitis|pulmonary stenosis)\s*[,，]\s*(viral|valvular)\b)", r"\2 \1"), (r"(?i:\bintellectual disability\s*[,，(（]\s*(mild|moderate|severe|profound)\b[)）]?)", r"\1 intellectual disability"), (r"(?i:\bjaundice\s*[,，]\s*breast[- ]?(?:feeding|fed)\b)", "breastfeeding jaundice"),
    (rf"(?i:\bloose bod(?:y|ies)\s*[,，]?\s*(?:in |of )?((?:{_SIDED}\s+)?)knee\b)", r"\1 loose body knee"), (r"(?i:\bOCD\s*[,，(（]?\s*(?:of )?(?:the )?(?:medial|lateral) femoral condyle\b[)）]?)", "osteochondritis dissecans of knee"), (r"([OX])\s型腿", r"\1型腿"), (r"(?i:\breactive lymphadenopathy\s*[,，]\s*neck\b)", "reactive cervical lymphadenopathy"),
    (r"(?i:\bquadriceps contusion)", "thigh contusion"),
    (r"([左右]?)側?舌側?緣\s*(?=(?:SCC|癌|鱗狀|惡性|腫瘤|cancer|ca\b))", r"\1 lateral border of tongue "), (r"(?i:\b(?:HBV |hepatitis B |HBsAg ?\(?\+?\)? ?)(?:carrier |positive )?(?:mother|媽媽|母親))", "maternal status"), (r"(?i:\bJIA\s*[,，]?\s*[(（]?poly[- ]?articular\b[^\n,，;；)）]*(?:[,，]\s*RF\s*(?:negative|\(?-\)?))?[)）]?)", "polyarticular JIA"),
    (r"(?:(?<=\d/\d )|(?<=\d/\d\d )|(?<=under )|(?<=Under ))GA\b", "anesthesia"), (r"(?i:\bsecondary cellulitis\b)", "cellulitis"), (r"\blac\b(?!\s*(?i:repair kit))", "laceration"), (r"(?i:\bpost\. ?horn)", "posterior horn"), (r"(?i:\bant\. ?horn)", "anterior horn"), (r"(?i:\b(?:RV|LV|RA|LA|(?:right|left) (?:ventric\w+|atri\w+)) (?:volume|pressure) overload)", "chamber load"),
    (r"(?i:\b(iron deficiency anemia|IDA)\s*[,，(（]\s*(?:dietary|nutritional|poor intake|inadequate intake)\b[)）]?)", "dietary iron deficiency anemia"),
    (r"(?i:\b(revision|laser|surgery|excision|operation|cast(?:ing)?|splint(?:ing)?|injection|observation|conservative(?: (?:tx|treatment|care))?|medication|repair|reconstruction|fixation|ORIF|PT|RCT|extraction)\s+(?:vs\.?|versus)\s)", r"\1 or "),
    (r"(?i:\bURI[- ](?:triggered|induced|related|associated)\b)", "URI"), (r"(?i:\bRC (?=(?:tear|repair|tendin|injury|rupture)))", "rotator cuff "), (r"\bDRF\b(?!\s*(?i:fracture|fx))", "distal radius fracture"),
    (r"(?i:\b(?:femoral |hip )?ITF\b)", "intertrochanteric fracture"), (rf"(?i:\b({_BONES}) non-?union\b)", r"\1 fracture nonunion"),
    (rf"(?i:\bnon-?union\s*(?:,|of(?: the)?)?\s*((?:{_SIDED}\s+)?{_BONES})(?! *(?:fracture|fx|shaft|neck))\b)", r"\1 fracture nonunion"),
    (rf"(?i:\bankle sprain\s*[,，]\s*({_SIDED})\s*[,，]\s*ATFL\s*(?:\+|&|and|/)\s*CFL\b)", r"\1 ATFL sprain, \1 CFL sprain"), (rf"(?i:\bankle sprain\s*[,，]\s*({_SIDED})\s*[,，]\s*(ATFL|CFL|deltoid ligament)\b)", r"\1 \2 sprain"),
    (r"(?i:\bOA\s*[,，]?\s*(?:DIP|PIP|DIPJ|PIPJ|IP)s?(?: joints?)?\s*[,，]?\s*(?:of )?(both|bilateral|left|right) hands?\b)", r"OA, \1 hand"),
    (rf"(?i:\b((?:{_SIDED}\s+)?)(?:involutional|aponeurotic|senile)\s*(?:[(（][a-z ]+[)）]\s*)?(?:blepharo)?ptosis\b)", r"\1blepharoptosis"),
    (r"(?i:\bchronic wounds?(?=\s*[,，]?\s*(?:of |on |over )?(?:the )?(?:left|right|bil\w*|both|lt|rt|L|R)\b\.? (?:leg|ankle|calf|shin|foot|heel)))", "non-healing ulcer"),
    (r"(?i:\b(hammer|claw|mallet) ?toes?\s*[,，]\s*(right|left|rt|lt|R|L)\.? (?:2nd|3rd|4th|5th|second|third|fourth|fifth)\b(?: toes?)?)", r"\1 toe, \2"), (r"(?i:\bJIA\s*[,，]?\s*[(（]?(?:oligo|pauci)[- ]?articular\b[)）]?)", "oligoarticular JIA"),
    (r"(?i:\b\d+\s*(?:M|mo|months?|Y|W)(?:-old)?\s+(?=well[- ](?:baby|child)))", ""),
    (r"\bALL\b(?=\s*[,，]?\s*(?:on |under |in |s/p |with )?(?i:maintenance|remission|CR\b|chemo))", "acute lymphoblastic leukemia"),
    (r"(?i:\b(well[- ](?:baby|child) (?:check(?:-?up)?|visit|care|exam)|兒童健檢|健兒門診)\s*[,:，：]?\s*(?:all |exam )?(?:normal|正常|WNL)[^\n]*)", r"\1"),
    (r"(?i:\b(?:MMR|varicella|水痘疫苗)(?:\s*[/+&,、]\s*(?:MMR|varicella|水痘))*(?=\s*(?:vaccin\w*|疫苗)?\s*(?:延後|延期|defer|delay|postpone|暫緩|補接種|due|第[一二]劑)))", "vaccine"),
)
_ELSEWHERE = tuple((re.compile(pattern), new) for pattern, new in ((r"\bHLP\b", "hyperlipidemia"), (r"\bAGE\b(?!\s*[:：]?\s*\d)", "acute gastroenteritis"), (r"\bCSG\b", "chronic superficial gastritis"), (r"\bOLP\b", "oral lichen planus"), *_OTHER_WORDS, (r"\bBAD[- ]?(II?)\b", r"bipolar \1 disorder")))
#: 眼科：「Cataract (NS)」的 NS 是核硬化
_LENS = tuple((re.compile(rf"\bcataract\s*[(（,，]\s*(?:{short})\s*[)）]?", re.I), new) for short, new in (("NS|NSC|nuclear", "nuclear sclerotic cataract"), ("PSC", "posterior subcapsular cataract"), ("cortical|CC", "cortical cataract")))
_THYROID = re.compile(r"\b(P|F|M|A)TC\b(?=[^\n]{0,60}(?:thyroid|\bop\b|I-?131|\bRAI\b|\bTg\b|\bLN\b|s/p|\bT[1-4]))")
_THYROID_KINDS = {"P": "papillary", "F": "follicular", "M": "medullary", "A": "anaplastic"}
_LIPIDS = re.compile(r"(?:\b(?:HTN|T2DM|DM|CAD|CKD|gout)\b[^\n]{0,30})\bHLP\b|\bHLP\b(?=[^\n]{0,30}\b(?:HTN|T2DM|DM|CAD|CKD|statin|LDL|\w+vastatin)\b)")
_LUNGS = re.compile(r"\b(?:ILD|IPF|NSIP|CTD|RIA|HRCT|multidisciplin\w+)\b")


def _other_meanings(text: str, ticked: Collection[str]) -> str:
    if SKIN not in ticked:
        for pattern, new in _ELSEWHERE:
            text = pattern.sub(new, text)
        if "腸胃肝膽" not in ticked or "thyroid" in text.lower():      # 腸胃科的 PTC 是經皮膽道攝影
            text = _THYROID.sub(lambda m: f"{_THYROID_KINDS[m[1]]} thyroid cancer", text)
        text = re.sub(r"\bDFU\b", "DM foot ulcer", teeth.tidied(text, "耳鼻喉" in ticked))
        if "眼科" in ticked and "ataract" in text:
            for pattern, new in _LENS:
                text = pattern.sub(new, text)
        if "MDD" in text and "精神" not in ticked and _LUNGS.search(text):       # 胸腔科的 MDD：多專科討論
            text = re.sub(r"\bMDD\b", "discussion", text)
        return re.sub(r"(?m)^([^\S\n]*)#(?=[^\S\n]+[A-Za-z一-鿿])", r"\1 ", text)          # 「# CTS, bilateral」：一行一項
    return re.sub(r"\bHLP\b", "hyperlipidemia", text) if _LIPIDS.search(text) else text


_AGE_OF_MOTHER = re.compile(r"\bAMA\b|\badvanced maternal age\b|高齡(?:產婦|妊娠|懷孕)")
_FIRST_CHILD, _MORE_CHILDREN = re.compile(r"\bG1\s?P0|\bprimi(?:gravida|para)|初產"), re.compile(r"\bG[2-9]\s?P\d|\bmulti(?:gravida|para)|經產")
_DM = re.compile(r"(?<![A-Za-z])DM(?:-?([12])(?![\d/.、)）]|\s*(?:yrs?|years?|months?|wks?|weeks?|days?|年|個月|[週周天]))| ([12])(?=\s*(?:[,，;；]|$)))", re.M)


def tidied(text: str, ticked: Collection[str], planned: bool = False) -> str:
    """`planned`：處置欄，裡面會有交代病人的話。"""
    if planned and specialty.SKIN not in ticked:                # 皮膚科照原本的讀法（`phrases` 自己會認「避免」「小心」）
        said = text
        for pattern, new in _ADVICE:
            text = pattern.sub(new, text)
        if text != said:                                        # 「HTN - avoid salt」刪掉後半，剩下的「-」不是陰性
            text = _LEFT_DASH.sub("", text)
    for pattern, new in _ALIKE:
        text = pattern.sub(new, text)
    text = _other_meanings(text, ticked)
    if "DM" in text and "yoton" not in text:                    # 神經科的 DM1、DM2 也是肌強直症；沒寫 myotonic 就是糖尿病
        text = _DM.sub(lambda m: f"T{m[1] or m[2]}DM", text)
    for pattern, new in _TIDY:
        text = pattern.sub(new, text)
    if _AGE_OF_MOTHER.search(text):                             # 「G1P0, 16+2 wk, AMA」：第幾胎寫在同一行
        text = "\n".join(_AGE_OF_MOTHER.sub("elderly primigravida" if _FIRST_CHILD.search(line) else "elderly multigravida", line) if _FIRST_CHILD.search(line) or _MORE_CHILDREN.search(line) else line for line in text.split("\n"))
    text = _TRIGGER.sub(lambda m: (m[1] or "") + _NTH[(m[2] or m[3]).lower()], text)
    text = _GIVEN.sub(lambda m: re.sub(r"\b(varicella|MMR|rabies|tetanus)\b(?!\s*vaccin)", r"\1 vaccine", m[0], flags=re.I), text)
    text = _SHOT.sub(lambda m: _AGAINST.sub(r"\1 vaccine", m[0]), text)
    if "calculus" in text and _TEETH.search(text) and not _STONES.search(text):
        text = re.sub(r"(?<!dental )(?<!gingival )\bcalculus\b", "dental calculus", text)
    if "andib" in text:
        text = _JAW.sub(lambda m: _JAW_PART.sub("mandibular ", m[0]), text)
    return _ULCERS.sub(lambda m: _NEXT_ULCER.sub(",", m[0]), text)


# ── 這裡列的說法 ──
_WHOSE_ACL = re.compile(r"(?:\bs/p\b|status post|\bpost-?op\w*|\bafter\b)[^;；。\n]{0,40}?\b(?:(?P<a>ACL)R?|(?P<p>PCL)R?)\b(?:\s*(?:reconstruction|repair))?|\b(?:ACLR|PCLR|(?:ACL|PCL) (?:reconstruction|repair))\b(?=[^;；。\n]{0,20}?\d\s*(?:wks?|weeks?|months?|mos?|yrs?|years?|[週周月年])(?![a-z]))", re.I)
_RIGHT, _LEFT = re.compile(r"\b(?:right|rt)\b|右", re.I), re.compile(r"\b(?:left|lt)\b|左", re.I)
#: 物質引起的精神病：（物質, 代碼的前三碼）
_DRUGS = (("stimulant|amphetamine|methamphetamine|meth|安非他命", "F15"), ("alcohol|酒精?", "F10"), ("cocaine|古柯鹼", "F14"), ("cannabis|marijuana|大麻", "F12"), ("ketamine|K他命", "F19"))
_MADE_MAD = re.compile(r"(?P<drug>[A-Za-z]+|安非他命|酒精|大麻|K他命)[- ]?(?:induced|related|引起[的之]?|造成[的之]?|所致[的之]?)\s*(?:psychotic disorder|psychosis|精神病)[^;；。\n]{0,45}", re.I)


def _made_mad(clause: str) -> Iterator[tuple[int, int, str]]:
    """「amphetamine-induced psychotic disorder」：依賴、濫用是第四碼，妄想、幻覺是第六碼。"""
    for m in _MADE_MAD.finditer(clause):
        stem = next((code for drug, code in _DRUGS if re.fullmatch(drug, m["drug"], re.I)), "")
        if stem:
            kind = "2" if re.search(r"dependen|moderate|severe|依賴|成癮", clause, re.I) else "1" if re.search(r"abuse|mild|濫用", clause, re.I) else "9"
            yield m.start(), m.end("drug") + re.search("disorder|psychosis|精神病", clause[m.end("drug"):], re.I).end(), f"{stem}.{kind}5{'0' if re.search('delusion|妄想', m[0], re.I) else '1' if re.search('hallucinat|幻', m[0], re.I) else '9'}"      # type: ignore[union-attr]


_ITEM = r"(?:^|(?<=[:：.)）#]))\s*(?:A\s*[:：]\s*)?(?:#\s*)?"
#: （代碼, 哪幾科：「*」是每一科、「-」是沒勾皮膚科時, 只算診斷欄一項的開頭, 寫法）
_ROWS = tuple((code, where, item, re.compile(rf"{_ITEM}(?P<x>{text})" if item else rf"(?<![A-Za-z])(?P<x>{text})(?![A-Za-z])", re.I)) for code, where, item, text in (
    ("A08.4", "*", False, r"(?:AGE|acute gastroenteritis|gastroenteritis)\s*[,，(（]\s*(?:probably |likely )?viral\)?|viral (?:AGE|AGE|gastroenteritis|enteritis|GE)|病毒性腸胃炎"),               # Gastroenteritis, viral NEC
    ("J10.1", "*", False, r"(?:influenza|flu)[- ](?:type )?[AB](?!\s*(?:Ag|antigen|test|rapid|PCR|vaccin|and B|/B|\+|&))|[AB]型流感(?!疫苗|快篩)|流感\s?[AB]型?(?!疫苗|快篩)"),                     # Influenza, identified influenza virus NEC, respiratory manifestations NEC
    ("F41.0", "*", False, r"panic disorder\s*[,，(（]?\s*(?:without|w/o|no) agoraphobia\)?"),                                                                                                     # Disorder, panic
    ("R60.0", "-", True, r"(?:(?:bilateral|bil\.?|both|left|right|L|R|mild|pitting)\s+)*(?:leg|ankle|pedal|pretibial|lower (?:limb|leg|extremity)|feet|foot) (?:pitting )?edema(?!\s*[,，(（]?\s*(?:due to|d/t|from|secondary|2nd|\w+ (?:failure|syndrome)))|下肢水腫|腳水腫"),      # Edema, lower limbs – see Edema, localized
    ("Z98.1", "*", False, r"s/p (?:[CTLS]\d[-~/CTLS\d]*,? )?(?:(?:TLIF|PLIF|ALIF|OLIF|XLIF|LLIF|ACDF)\b|(?:spinal|lumbar|cervical|posterior|anterior) (?:interbody )?fusion)"),       # Status, arthrodesis
    ("Z41.1", "-", True, r"(?:rhinoplasty|blepharoplasty|(?:augmentation )?mammoplasty|breast augmentation|liposuction|隆鼻|隆乳|抽脂)\s*[,，]?\s*(?:consult\w*|諮詢)"),       # Encounter for cosmetic surgery
    ("Z45.819", "-", False, r"(?:breast )?(?:tissue )?expander (?:adjustment|removal|exchange)|組織擴張器(?:調整|移除)"),       # Encounter for adjustment or removal of breast implant
    ("R68.2", "-", True, r"口乾(?:舌燥)?(?!症)"),                                                                                     # Dry, mouth
    ("Z48.03", "-", True, r"(?:drains? (?:removal|removed|off)|remov(?:al|e) (?:of )?(?:the )?drains?|拔(?:除)?引流管)"),       # Admission (for), removal of, drains
    ("Q69.1", "-", False, r"多指症?[^\n,，;；]{0,6}(?:拇|姆)指|(?:preaxial |radial )polydactyly(?=[^\n;；]{0,14}(?:hand|thumb))"),
    ("Q69.2", "-", False, r"polydactyly(?=[^\n;；]{0,14}\b(?:foot|feet|toes?)\b)|多趾症?"),
    ("Q69.0", "-", False, r"(?:postaxial |ulnar )polydactyly(?=[^\n;；]{0,14}\b(?:hands?|fingers?)\b)"),
    ("Q70.9", "-", False, r"(?<!合)併指(?!甲)症?"),
    ("P13.4", "-", False, r"clavicle fracture\s*[,，(（]\s*(?:newborn|neonate|birth(?: injury)?)\)?|(?:newborn|neonatal|birth) clavic(?:le|ular) fracture"),
    ("N64.1", "-", False, r"fat necrosis(?=[^\n;；]{0,24}breast)|(?<=breast )fat necrosis|(?<=flap, )fat necrosis"),
    ("Z90.10", "-", False, r"(?:acquired )?absence of (?:the )?(?:(?:left|right|both|bilateral|L|R) )?breasts?"),       # Absence, breast (acquired)
    ("E27.8", "內分泌與代謝", False, r"(?:(?:right|left|bilateral|R|L|Rt|Lt)\s+)?adrenal incidentaloma"),
    ("R03.0", "*", False, r"white[- ]?coat (?:HTN|hypertension|syndrome|effect|BP)|白袍(?:高血壓|效應|症候群)"),                                                                                  # Elevated blood-pressure reading, without diagnosis of hypertension
    ("R09.82", "*", False, r"UACS|upper airway cough syndrome"), ("R80.1", "*", False, r"persistent proteinuria|持續性蛋白尿"), ("K86.81", "*", False, r"(?:pancreatic )?exocrine (?:pancreatic )?insufficiency"),
    ("I35.0", "*", False, r"(?:(?:severe|moderate|mild|critical|symptomatic)\s+)*(?:calcific|calcified|degenerative) AS"), ("I35.0", "心臟血管", False, r"(?:(?:very )?severe|moderate|mild|critical|symptomatic) AS"),
    ("J92.0", "*", False, r"asbestos[- ](?:related|induced) pleural plaques?|pleural plaques?\s*[,，(（]?\s*(?:due to |related to )?asbestos(?:[- ]related| exposure)?\)?"),               # Plaque(s), pleural, with asbestos
    ("J98.4", "-", True, r"(?:(?:[RL][UML]L|lung|pulmonary|right|left)\s+)*cavit(?:ary|ating) lesions?"),                                                                                         # Lesion, lung
    ("Z82.71", "*", False, r"(?:family|fam\.?) (?:hx|history|h/o)(?: of|:)? (?:AD)?(?:PKD|polycystic kidneys?(?: disease)?)|FHx?\s*(?:of|:)? (?:AD)?PKD|多囊腎家族史"),
    ("Z86.32", "*", False, r"(?:hx|history|h/o) (?:of )?(?:GDM|gestational (?:DM|diabetes(?: mellitus)?))|previous (?:GDM|gestational (?:DM|diabetes))"),
    ("R76.8", "*", False, r"anti-?\s?HCV\s*(?:\(\s*\+\s*\)|positive|\+|陽性)\s*[,，;(（]?\s*(?:but )?(?:HCV )?(?:RNA|viral load)\s*(?:\(\s*-\s*\)|neg\w*|undetect\w*|not detected|陰性)\)?"),
    ("Z29.8", "-", False, r"(?:HIV PrEP|(?-i:PrEP))(?=[^A-Za-z]|$)(?! for (?:colon|scope|surg))"), ("Z20.6", "-", False, r"nPEP|oPEP|HIV PEP|PEP for HIV|(?:recent |occupational |sexual |possible )?exposure to HIV|HIV exposure"),
    ("J03.00", "*", False, r"(?:strep(?:tococcal)?|GAS) (?:pharyngo-?)?tonsil+itis"), ("Z71.84", "*", True, r"(?:pre-?)?travel(?:ler'?s?)? (?:medicine|clinic|health|vaccine)s?(?: (?:consult\w*|counsel\w*|advice|visit))?|旅遊(?:醫學)?門診"),
    ("K12.33", "*", False, r"(?:radiation|RT|CCRT)[- ]?(?:induced|related|associated)? (?:oral )?mucositis|(?:oral )?mucositis,? (?:d/t|due to|2nd to|secondary to|after|from|related to) (?:RT|CCRT|radiation|radiotherapy)|放射性口腔黏膜炎"),
    ("D46.A", "*", False, r"(?:MDS|myelodysplastic syndrome)(?:[-, ]+MLD|,? with multi-?lineage dysplasia)|RCMD"), ("D70.1", "*", False, r"chemo(?:therapy)?[- ]?(?:induced|related|associated) (?:febrile )?neutropenia|neutropenia,? (?:d/t|due to|after|2nd to|secondary to) (?:C/T|chemo\w*)"),
    ("E03.2", "*", False, r"(?:IO|ICI|immunotherapy|(?:immune )?checkpoint inhibitor|amiodarone|lithium|TKI|drug|medication)[- ](?:related|induced|associated) hypothyroidism|hypothyroidism,? (?:d/t|due to|after|2nd to|secondary to|related to) (?:IO|ICI|immunotherapy|amiodarone|lithium|TKI|drugs?)"),
    ("O20.9", "*", False, r"early pregnancy (?:with|,) (?:vaginal )?(?:bleeding|spotting)|(?:vaginal )?(?:bleeding|spotting) (?:in|during) early pregnancy|(?:first|1st)[- ]trimester (?:vaginal )?bleeding"),            # Hemorrhage, antepartum … before 20 weeks gestation
    ("R07.0", "-", True, r"(?:(?:left|right|L|R|Lt|Rt)\s+)?throat pain"), ("F41.9", "*", False, r"anxiety state\s*[,，]\s*unspecified"),
    ("F82", "*", False, r"(?:gross|fine)(?: (?:and|&|/) ?fine)?[- ]motor (?:developmental )?delay|motor (?:developmental )?delay|developmental coordination disorder|(?:粗大?|精細)?動作(?:發展)?遲緩"),                        # Disorder, specific, developmental, of motor
    ("M79.11", "-", False, r"(?:myalgia|myofascial pain) (?:of|over|in) (?:the )?(?:(?:left|right|bilateral|R|L)\s+)?(?:masseter|temporalis|masticat\w+)(?: muscles?)?"), ("K05.5", "*", False, r"(?:combined\s+)?(?:endo-?\s?perio\w*|perio-?\s?endo\w*)(?:\s+(?:combined\s+)?(?:lesion|abscess))"),
    ("K14.0", "*", False, rf"(?:traumatic )?ulcers?\s*[,，]?\s*(?:of |on |over |at )?(?:the )?(?:{_SIDED}\s+)?(?:(?:lateral|ventral|dorsal)\s+)?(?:border of (?:the )?)?tongue"),
    ("K08.531", "*", False, r"porcelain (?:fracture|chipping)(?: of (?:the )?crown)?\s*[(（]?[^\n,，;；]{0,8}(?:脫落|loss|missing)[)）]?"), ("K08.539", "*", False, r"porcelain (?:fracture|chipping)(?: of (?:the )?crown)?"),
    ("K08.429", "*", False, r"缺牙[\d\s、,，]{0,24}[(（,，]?\s*因?牙周病(?:而?拔[除掉]|造成|引起|拔牙)[)）]?"),
    ("Z41.1", "*", True, r"(?:botox|botulinum(?: toxin)?)\s*[:：,，]?[^\n]{0,16}(?:glabell\w*|frown|crow\W?s feet|wrinkle\w*|皺眉紋?|魚尾紋|抬頭紋)|consultation for (?:cosmetic )?(?:breast )?augmentation(?: mamm\w+)?|consultation for cosmetic [a-z ]*(?:mamm\w+|plasty)"),
    ("D10.39", "*", False, r"fibroma\s*[,，(（]?\s*(?:(?:of|at|on|the|right|left|R|L|Rt|Lt)\b\.?\s*)*(?:buccal|oral|palat\w+|gingiva\w*)(?: mucosa)?\s*[)）]?"), ("K08.439", "*", False, r"缺牙[^\n;；,，(（]{0,10}[(（]?\s*因?(?:齲齒|蛀牙)(?:而?拔[除掉]|拔牙)\s*[)）]?"), ("K08.531", "*", False, r"fractured (?:amalgam|composite|CR|resin|dental)?\s*(?:restoration|filling)[^\n;；,，]{0,6}(?:with|w/) loss of (?:restorative )?material"),
    ("Z41.1", "*", True, r"cosmetic (?:botulinum(?: toxin)?|botox)(?: injections?)?|(?:botox|botulinum(?: toxin)?)(?: injections?)? for (?:frown|glabell\w*|wrinkles?|crow\W?s feet|forehead lines?)[a-z ]*"),
    ("T81.31XA", "*", False, r"wound dehiscence\s*[,，(（]?\s*(?:superficial\s*[,，)）]?\s*)?s/p\b[^,，;；\n]*|wound dehiscence\s*[,，(（]\s*superficial\b[)）]?"),
    ("K08.129", "*", False, r"complete edentulism[^;；。\n]{0,6}(?:due to|d/t|from|[(（]) ?periodontal(?: disease|itis)?[)）]?"),
    ("K12.1", "*", False, r"ulcers?\s*[,，]?\s*(?:of |over |at |on )?(?:the )?(?:(?:left|right|L|R|Lt|Rt)\s+)?buccal mucosa|buccal (?:mucosal? )?ulcers?|頰黏膜潰瘍"),                               # Stomatitis, ulcerative
    ("K12.2", "*", False, r"(?:buccal|submandibular|sublingual|submental|masticator)[- ]space (?:cellulitis|infection|abscess)|floor of (?:the )?mouth cellulitis|cellulitis of (?:the )?(?:floor of )?mouth"),
    ("K80.00", "*", False, r"acute calculous cholecystitis"), ("K80.10", "*", False, r"(?:chronic )?calculous cholecystitis|chronic cholecystitis with (?:cholelithiasis|gallstones?|GB stones?)"),
    ("R13.12", "*", False, r"dysphagia\s*[,，(（]\s*oropharyngeal\)?|oropharyngeal dysphagia"),
    ("B36.0", "*", False, r"(?:pityriasis|tinea)\s*[(（]\s*(?:tinea|pityriasis)\s*[)）]\s*versicolor"),                                                                                            # Pityriasis, versicolor
    ("L24.0", "*", False, r"irritant (?:contact )?dermatitis[^;；。\n]{0,30}\b(?:due to|from|by)\s+(?:the )?(?:detergents?|soaps?|dish ?wash\w*|shampoos?)|irritant (?:contact )?dermatitis[^;；。\n]{0,30}[,，(（]\s*(?:detergents?|soaps?|shampoos?)\b[^;；。\n,，]{0,20}|(?:清潔劑|洗潔精|洗髮精)(?:引起|造成)?(?:的)?刺激性(?:接觸性)?皮膚炎"),      # Dermatitis, contact, irritant, due to, detergent
    ("E04.2", "*", False, r"(?<!toxic )(?:MNG|multi-?nodular (?:thyroid )?goiters?)|multiple thyroid nodules"),                                                                                                 # Goiter, multinodular
    ("Q37.5", "*", False, r"unilateral (?:complete |incomplete )?cleft lip[^;；。\n]{0,30}cleft (?:hard and soft )?palate(?: \(?(?:hard ?(?:\+|&|and) ?soft|complete)\)?)|complete unilateral (?:cleft lip and palate|CLP)"),     # Cleft, palate, hard with soft, with cleft lip, unilateral
    ("Q37.4", "*", False, r"bilateral (?:complete |incomplete )?cleft lip[^;；。\n]{0,30}cleft (?:hard and soft )?palate(?: \(?(?:hard ?(?:\+|&|and) ?soft|complete)\)?)|complete bilateral (?:cleft lip and palate|CLP)"),
    ("Q37.8", "*", False, r"bilateral (?:cleft lip (?:and|with|\+|&) (?:cleft )?palate|CLP)"), ("Q37.9", "*", False, r"(?:unilateral )?cleft lip (?:and|with|\+|&) (?:cleft )?palate|CLP"),
    ("H02.409", "*", False, r"(?:aponeurotic|involutional|senile|acquired)\s+(?:blepharo-?)?ptosis"),                                                                                            # Blepharoptosis
    ("T81.31XA", "*", False, r"(?:post-?op(?:erative)?|surgical|operat(?:ion|ive)|op)\s*(?:wound|incision) (?:dehiscence|disruption)|superficial (?:wound|incision\w*) (?:dehiscence|disruption)|(?:wound|incision) dehiscence[^;；。\n]{0,12}(?:post-?op|s/p|after)"),      # Disruption, wound, operation, external operation wound
    ("K12.1", "*", False, r"denture (?:sores?(?: mouth)?|stomatitis|ulcers?)|假牙(?:性口炎|磨破|壓瘡)"),                                                                                           # Sore, mouth, denture
    ("Z39.2", "*", True, r"(?:routine )?post-?partum (?:\d+ ?(?:wks?|weeks?) )?(?:check-?\s?up|visit|follow-?up|examination|f/u)|產後(?:[\d一二四六]+[週周])?(?:回診|檢查|追蹤)"),                              # Aftercare, postpartum, routine follow-up
    ("Z30.433", "*", False, r"(?:IUD|Mirena|Kyleena|intrauterine device|避孕器)\s*(?:removal (?:and|&|\+) (?:re-?)?insertion|replacement|exchange|change|reinsertion)|(?:更換|換)\s*(?:IUD|Mirena|避孕器|蜜蕊娜)"),
    ("F42.2", "*", False, r"(?:OCD|obsessive[- ]compulsive disorder)\s*[,，:：(（]?\s*(?:with )?mixed(?: obsession\w* (?:and|&) compulsion\w*| type)?|(?:OCD|obsessive[- ]compulsive disorder)\s*[,，:：(（]?\s*(?:with )?obsessions?\s*(?:\+|&|and)\s*compulsions?"),
    ("H31.019", "*", False, r"macular scar(?:ring)?|黃斑部?(?:疤痕|結疤)"), ("Q10.3", "*", False, r"pseudo-?strabismus\s*[,，(（]\s*(?:with |due to )?epicanth\w+\)?|epicanth\w+[^;；。\n]{0,12}pseudo-?strabismus"),
    ("K02.52", "*", False, r"(?=[^;；。\n]{0,45}(?:\b(?:occlusal|pits?|fissures?)\b|\(O\)))(?:dental )?caries[^;；。\n]{0,20}?\bdentin\w*\)?|(?:occlusal|pit and fissure) (?:dentin )?caries[^;；。\n]{0,8}dentin"),                 # Caries, dental, pit and fissure surface, penetrating into dentin
    ("K02.62", "*", False, r"(?=[^;；。\n]{0,45}\b(?:proximal|interproximal|mesial|distal|buccal|lingual|smooth)\b)(?:dental )?caries[^;；。\n]{0,20}?\bdentin\w*\)?"),
    ("K14.0", "*", False, r"tongue ulcers?|(?:lateral |ventral |dorsal )?tongue ulceration|舌(?:頭)?潰瘍"),                                                                                        # Ulcer, tongue
    ("Z01.20", "-", True, r"(?:routine |regular |annual )?dental (?:exam(?:ination)?|check-?\s?up)|牙科(?:定期)?檢查|(?:定期)?口腔檢查|(?m:^\s*(?:[-#*]|\d+[.)、])?\s*(?:洗牙|scaling)\s*$)"), ("Z29.3", "*", False, r"(?:topical )?fluoride (?:varnish|application|gel|treatment)(?: application)?|(?:塗布|塗)?氟漆(?:塗布)?(?!\s*(?:轉|refer))|塗氟(?!\s*(?:轉|refer|q\d|每))"),
    ("M45.A8", "*", False, r"(?:non-?\s?radiographic|nr)[- ]?(?:axial (?:SpA|spondylo-?arthritis)|axSpA)\s*[,，(（]?\s*(?:sacroiliac|SI joints?)\)?"), ("M45.A0", "*", False, r"(?:non-?\s?radiographic|nr)[- ]?(?:axial (?:SpA|spondylo-?arthritis)|axSpA)"),
    ("M87.180", "*", False, r"MRONJ|BRONJ|ARONJ|medication[- ]related osteonecrosis of (?:the )?jaw"),                                                                                          # Osteonecrosis, due to drugs, jaw
    ("M75.50", "*", False, r"(?:subacromial(?:[-/ ]*sub-?deltoid)?|sub-?deltoid) bursitis"), ("E89.2", "*", False, r"post-?\s?(?:surgical|op(?:erative)?|thyroidectomy) hypo-?parathyroidism"),
    ("D12.5", "*", False, r"sigmoid(?: colon)?(?: polyp)?\s*[,，:：(（]?\s*(?:tubul(?:ar|o-?villous) |villous )?adenoma"), ("D12.0", "*", False, r"cec(?:al|um)(?: polyp)?\s*[,，:：(（]?\s*(?:tubul(?:ar|o-?villous) |villous )?adenoma"),
    ("D12.2", "*", False, r"(?:ascending|A)[- ]colon(?: polyp)?\s*[,，:：(（]?\s*(?:tubul(?:ar|o-?villous) |villous )?adenoma"), ("D12.3", "*", False, r"(?:transverse|T)[- ]colon(?: polyp)?\s*[,，:：(（]?\s*(?:tubul(?:ar|o-?villous) |villous )?adenoma"),
    ("D12.4", "*", False, r"(?:descending|D)[- ]colon(?: polyp)?\s*[,，:：(（]?\s*(?:tubul(?:ar|o-?villous) |villous )?adenoma"), ("D12.8", "*", False, r"rectal(?: polyp)?\s*[,，:：(（]?\s*(?:tubul(?:ar|o-?villous) |villous )?adenoma"),
    ("I70.219", "*", False, r"(?:PAD|PAOD|peripheral arter(?:y|ial) (?:occlusive )?disease)\s*[(（]\s*atheroscl\w+\s*[)）]|atherosclerosis of (?:the )?(?:legs?|lower (?:limbs?|extremit(?:y|ies)))(?=[^;；。\n]{0,45}claudication)"),
    ("K21.9", "兒科與先天", False, r"(?:infantile |physiologic(?:al)? )*GER"), ("G20", "骨科與復健", True, r"PD(?=\s*(?:$|[,，:：;(（]|stage|H-?Y|on ))"),
    ("R76.8", "-", True, r"(?:positive ANA|ANA\s*[:：]?\s*(?:\(\s*\+\s*\)|positive|陽性))"),                                                                                                      # Findings, abnormal, immunological NEC
    ("R74.01", "-", True, r"(?:elevated|elevation of|abnormal|increased) (?:liver |serum )?(?:transaminases?|aminotransferases?|AST/ALT|ALT/AST|ALT|GPT|GOT/GPT)|transaminitis|transaminasemia|(?:transaminase|ALT|GPT) elevation"),      # Elevated, transaminase level
    ("R19.5", "-", True, r"(?:positive (?:i?FOBT|FIT|(?:fecal|stool) occult blood(?: test)?|stool OB)|(?:i?FOBT|FIT|(?:fecal|stool) occult blood(?: test)?|stool OB)\s*[:：]?\s*(?:\(\s*\+\s*\)|\+|positive)|糞便潛血(?:檢查)?陽性)"),
    ("R56.9", "-", True, r"(?:first|1st|single|new-?\s?onset)(?:[- ]ever|[- ]time)?(?: unprovoked)? (?:seizure|convulsion)(?: attack| episode)?|第一次(?:癲癇發作|抽搐)"),                           # Seizure
    ("R63.0", "-", True, r"(?:poor|decreased|loss of) appetite|appetite loss|食慾(?:不振|差|下降)|胃口(?:不好|差)"),                                                                               # Appetite, loss
    ("R91.1", "-", True, r"(?:(?:new|small|tiny|solitary|incidental|right|left|Rt|Lt)\s+)*(?:[RL][UML]L|pulmonary|lung)\s+nodule\b(?!s)"),                                                      # Nodule, lung, solitary
    ("R22.1", "-", True, r"(?:(?:right|left|Rt|Lt|bilateral|new|painless)\s+)*neck (?:mass|lump|swelling)"),                                                                                    # Mass, neck
    ("R97.0", "-", True, r"(?:elevated|elevation of|high|abnormal|increased|rising) (?:serum )?CEA(?: level)?|CEA (?:elevation|elevated)|CEA\s?(?:上升|偏高|升高)"),                                       # Elevated carcinoembryonic antigen
    ("R91.8", "-", True, r"(?:(?:new|small|large|solitary|right|left|Rt|Lt)\s+)*(?:[RL][UML]L|pulmonary|lung) (?:mass|consolidation|infiltrat\w+)|abnormal (?:CXR|chest (?:X-?ray|film|radiograph))|(?:胸部)?X光異常|肺部(?:腫塊|陰影)"),      # Mass, lung；Findings, abnormal, lung
    ("R06.09", "-", True, r"DOE|dyspnea on exertion|exertional (?:dyspnea|SOB)|(?:運動|活動)(?:時|後|性)?(?:會)?(?:喘|呼吸困難)"),                                                                      # Dyspnea, specified type NEC
    ("F29", "*", False, r"first[- ]episode (?:of )?psychosis"),
    *((f"M54.4{digit}", "-", False, rf"(?:LBP|low back pain|lumbago)\s*(?:with|and|\+|,|/)\s*(?:{english})\.?\s+sciatica|下背痛\s*(?:合併|併|及)\s*{chinese}側?坐骨神經痛") for digit, english, chinese in (("1", "right|rt|R", "右"), ("2", "left|lt|L", "左"))),       # Lumbago with sciatica
    ("T81.31XA", "*", False, r"wound dehiscence[^;；。\n]{0,24}(?:surgical wound|\bPOD\b|post-?op)|(?:post-?op|POD ?\d+)[^;；。\n]{0,24}wound dehiscence"),
    ("F13.20", "-", False, r"(?:sedative[- ]?(?:/|and )?hypnotics?|hypnotics?|BZD|benzodiazepine|zolpidem|stilnox|安眠藥|鎮靜安眠藥)\s*(?:use )?(?:dependence|addiction|依賴|成癮)(?:\s*[(（][^)）\n]*[)）])?"),
    ("E26.01", "-", False, r"primary (?:hyper)?aldosteronism[^;；。\n]{0,24}(?:aldosterone[- ]producing adenoma|\bAPA\b|adrenal adenoma)|Conn['’]?s? syndrome"),
    ("E89.3", "-", False, r"(?:pan)?hypopituitarism\s*[,，(（]?\s*(?:post|after|s/p|due to)[- ]?\s*(?:TSS|TSA|op(?:eration)?\b|surgery|RT\b|radiation)\)?"),
    *((f"I70.21{digit}", "-", False, rf"(?:ASO|atherosclerosis|arteriosclerosis)[^;；。\n]{{0,20}}(?<![A-Za-z])(?:{side})(?![A-Za-z])[^;；。\n]{{0,30}}claudication") for digit, side in (("1", "right|rt|R"), ("2", "left|lt|L"), ("3", "bil(?:ateral)?|both"))),
    ("N99.111", "-", False, r"bulb(?:ous|ar) urethral? stricture\s*[,，(（]?\s*(?:post|s/p|after|due to)[- ]?\s*(?:TUR\w*|op\b|cystoscopy|catheter\w*|prostatectomy|surgery)\)?"),
    ("N99.114", "-", False, r"(?<!bulbous )(?<!bulbar )(?<!meatal )urethral stricture\s*[,，(（]?\s*(?:post|s/p|after|due to)[- ]?\s*(?:TUR\w*|op\b|cystoscopy|catheter\w*|prostatectomy|surgery)\)?"),
    ("G40.209", "-", False, r"(?:(?:symptomatic|structural|focal|partial|temporal lobe) )*epilepsy,? with (?:complex partial|focal impaired awareness) seizures?"),
    ("Z30.433", "*", False, r"(?:IUD|Mirena|避孕器)[^\n]{0,30}\bremoved\b[^\n]{0,24}\b(?:new|re-?insert\w*)[^,，\n]{0,20}|(?:更換|換新?)\s*(?:IUD|Mirena|避孕器)|(?:IUD|Mirena) (?:replacement|exchange)"),
    ("Z42.1", "-", False, r"(?:breast )?(?:tissue )?expander (?:inflation|expansion|injection|filling)|組織擴張器(?:注水|打水)|(?:second|first|2nd|1st)[- ]stage breast reconstruction|post[- ]?mastectomy (?:breast )?reconstruction"),
    ("Z90.10", "-", True, r"(?:status )?post[- ]?mastectomy(?=\s*[,，]\s*(?:right|left|bil))"),
    ("Z23", "-", False, r"(?:DTaP|DTP|Tdap|IPV|Hib|PCV|MMR|HBV|BCG|HAV|JE|RV|PPV|HPV)[-A-Za-z0-9/ ]{0,20}(?:#\s?\d)?\s*(?:is |was )?(?:given|administered|shot today|施打|接種)"),
    ("Z23", "-", False, r"(?:\d-in-1|五合一|六合一|DTaP(?:-IPV)?(?:-Hib)?|MMRV?|PCV\s?\d*|BCG|Hib|JE)\s*(?:#\s?\d|第\s?[一二三四1-4]\s?劑|(?:is |was )?(?:today|done|given)|booster)"),
    ("M79.11", "-", False, r"(?:masseter|temporalis|masticatory|masticator)(?: muscles?)?\s*(?:myalgia|myofascial pain|pain|soreness)|(?:咬肌|嚼肌|咀嚼肌|顳肌)[痠酸疼]?痛"),
    ("J30.89", "-", False, r"(?:過敏性鼻炎|allergic rhinitis|\bAR\b)\s*[,，(（]\s*(?:對)?(?:塵蟎|(?:house )?dust mites?)(?:過敏)?\s*[)）]?"),
    ("Z46.4", "耳鼻喉", True, r"(?:under|on|during|in) ortho(?:dontic)? (?:tx|treatment)|矯正(?:治療)?(?:中|回診|調整)|change (?:arch ?)?wire|(?:arch ?)?wire change"),
    ("Z23", "-", False, r"[A-Za-z ]{2,24}\bvaccine\b[^,，;；\n]{0,16}\b(?:today|given)\b|(?:今[日天])[^,，;；\n]{0,8}(?:接種|施打|注射)[^,，;；\n]{0,12}疫苗"),
    ("A04.71", "*", False, r"(?:C\.? ?diff\w*(?: infection| colitis)?|CDI|CDAD)\s*[,，(（]?\s*(?:(?:1st|2nd|3rd|first|second|third) )?(?:recurren\w+|relapse|復發)\)?|recurrent (?:C\.? ?diff\w*(?: infection| colitis)?|CDI)"),
    ("K04.6", "耳鼻喉", False, r"(?:根尖膿[瘍腫]|(?:peri)?apical abscess)\s*(?:with|w/|合?併|及)\s*(?:draining )?(?:sinus(?: tract)?|fistula|瘻管)"),
    ("K11.7", "-", False, r"(?:radiation|RT|CCRT|chemoradiation)[- ]?(?:related|induced) (?:xerostomia|dry mouth)"), ("Z46.3", "耳鼻喉", False, r"假牙(?:修磨|調整|修整)+|denture (?:adjustment|relining|reline|fitting)"),
    ("K08.439", "耳鼻喉", False, r"missing (?:tooth |teeth )?#?\s?[1-8][1-8][^;；。\n]{0,24}(?:caries|decay|蛀牙|齲齒)\)?"), ("A08.4", "-", False, r"急性腸胃炎\s*[,，(（]\s*病毒性\)?"),
    ("M33.12", "-", False, r"(?:dermatomyositis|皮肌炎)\s*(?:with|w/|合?併)\s*(?:myopathy|muscle weakness|肌肉無力)"),
    *((code, "-", False, r"(?:ED|erectile dysfunction|勃起(?:功能)?障礙)\s*[,，(（]?\s*(?:related to|due to|secondary to|associated with) (?:type 2 |T2)?(?:DM|diabetes)") for code in ("E11.69",)),
    ("Z86.010", "-", True, r"(?:history|hx|h/o) (?:of )?colon(?:ic)? (?:adenomas?|polyps?)[^;；。\n]{0,12}(?=surveillance|follow|f/u)"),
    ("F41.8", "*", False, r"anxiety (?:with|and|&|/) depression|mixed anxiety(?: and |/| & )depress\w+(?: disorder)?|anxious depression|焦慮合?併憂鬱"),              # Disorder, mixed, anxiety and depressive
    ("R41.3", "-", True, r"memory (?:impairment|complaints?|loss|decline|disturbance)|記憶力?(?:減退|障礙|下降|變差)"),                                         # Memory disturbance → Amnesia R41.3
    ("Z47.2", "*", False, r"(?<!no )for (?:the )?removal of (?:the )?(?:implants?|plates?|hardware|screws?)(?=[^;；。\n]*$)"),                                  # Z47.2 orthopedic aftercare, removal of internal fixation device
    ("H10.45", "眼科", False, r"allergic conjunctivitis(?=[^;；。\n]{0,24}\bchronic\b)|chronic allergic conjunctivitis|慢性過敏性結膜炎"),
    ("I95.2", "*", False, r"(?:orthostatic |postural )?hypotension\s*[,，(（]?\s*(?:due to |d/t )?(?:medications?|drugs?|meds?)(?:[- ]?(?:related|induced))?\)?|(?:drug|medication)[- ](?:induced|related) (?:orthostatic )?hypotension"),
    ("Z74.01", "-", True, r"bed-?\s?(?:bound|ridden)(?: status| state)?|(?:長期)?臥床(?:狀態)?(?=\s*(?:$|[,，;；]))"),                                               # Bedridden
    ("Z00.00", "-", True, r"成(?:人)?(?:健檢?|預防保健)(?:服務)?(?:第[一二]階段)?"), ("D51.3", "*", False, r"(?:vitamin |vit\.? ?)?B12 deficiency an(?:a)?emia[^;；。\n]{0,4}(?:vegetarian|vegan|dietary)(?: diet)?"),
    ("Z30.430", "*", True, r"(?:IUD|Mirena|Kyleena|蜜蕊娜|避孕器)\s*(?:insertion|placement|裝置|置入)|(?:裝|放置?|置入)\s*(?:蜜蕊娜|避孕器|IUD|Mirena)"),
    ("N81.2", "*", False, r"uterine prolapse\s*[,，(（]?\s*(?:(?:1st|2nd|first|second)[- ]degree|(?:grade|stage|degree) (?:II?|[12])(?![\dI]))\s*[)）]?(?:\s*(?:with|and|\+)\s*(?:cystocele|rectocele))?"),       # Prolapse, uterus, second degree N81.2
    ("A54.01", "*", False, r"淋(?:病|菌)性尿道炎|gonococcal urethritis|gonorrh\w+ urethritis"), ("Z71.84", "-", True, r"travel (?:consult\w*|counsel\w*|advice)|旅遊(?:醫學)?(?:諮詢|門診)"),
    ("K08.439", "*", False, r"(?:partial edentulism|partially edentulous)[^,，;；。\n]{0,20}[(（]?\s*(?:due to |d/t )?caries\s*[)）]?"), ("Z12.81", "-", True, r"口腔(?:癌|黏膜)(?:篩檢|檢查)|oral (?:cancer|mucosal?) screening"),
    ("M35.01", "*", False, r"乾燥症(?:候群)?[^;；。\n]{0,12}(?:合併|併)\s*乾性角結膜炎"), ("O91.13", "-", False, r"lactational breast abscess|(?:哺乳期?|產後)乳房膿瘍"),
    ("T85.71XA", "*", False, r"(?:PD|peritoneal dialysis)(?: catheter)? (?:exit[- ]?site|tunnel|catheter) infection|腹膜透析(?:導管)?(?:出口處?)?感染"),
    ("Z94.0", "-", False, r"(?:renal|kidney) (?:transplant(?:ation)?|allograft) recipient(?![^;；。\n]{0,30}(?:reject|fail))"),
    ("T82.858A", "*", False, r"(?:AVF|AVG|AV[- ](?:fistula|graft|shunt))\s+(?:(?:venous |arterial )?(?:outflow|inflow|anastomo\w+|cephalic arch) )?stenosis|(?:動靜脈)?瘻管狹窄"),
    ("Z95.0", "-", False, r"(?:s/p |post )(?:PPM|pacemaker|DDDR?|VVIR?)(?: implantation| insertion)?"), ("Z01.810", "*", False, r"pre-?\s?op(?:erative)? (?:cardiac|cardiovascular|CV) (?:evaluation|assessment|clearance|risk)|術前心臟科?評估"),
    ("K12.33", "*", False, r"(?:oral )?mucositis\s*[,，(（]\s*(?:RT|CCRT|radiation|chemoradiation)[- ]?(?:related|induced)\)?"), ("E89.3", "*", False, r"(?:post-?\s?(?:op(?:erative)?|surgical|RT|radiation)) hypopituitarism|術後(?:腦下?垂體)(?:功能)?低下"),
    ("I67.1", "*", False, r"(?:unruptured |incidental |small |tiny )*(?:(?:right|left|Rt|Lt|R|L)\.? )?(?:MCA|ACA|ACoA|A-?com|PCoA|P-?com|basilar|cerebral|intracranial|brain)(?: (?:tip|bifurcation|artery))? aneurysm(?![^;；。\n]{0,24}(?<!un)rupture)(?!s?\s*(?:clip|coil))"),     # Aneurysm, brain
    ("Z42.1", "*", False, r"(?:s/p |after )?(?:mastectomy|MRM)\s*[,，(（]?\s*for (?:delayed |immediate )?(?:breast )?reconstruction\)?|(?:乳癌|乳房切除)術?後[^,，;；。\n]{0,4}乳房重建"),
    ("Z41.1", "*", True, r"(?:cosmetic )?consultation for (?:double eyelid|cosmetic) (?:surgery|blepharoplasty)|(?:double eyelid|cosmetic) (?:surgery|blepharoplasty)|consult(?:ation)? (?:for |about )?double eyelid(?: surgery)?(?:\s*[,，]\s*cosmetic)?|(?:縫|割|做)?雙眼皮(?:手術)?"),
    ("K02.62", "耳鼻喉", True, r"(?:#?[1-8][1-8]\s?[MDBLP]{1,2}[\s,，、]*)+caries\s*[(（,，]?\s*(?:into )?dentin\w*\)?"),
    ("R56.00", "兒科與先天", False, r"熱痙攣"),                                                                                                                                             # Convulsions, febrile
    ("D50.0", "*", False, r"(?:iron[- ]deficiency an(?:a)?emia|IDA)(?=\s*[,，(（]?\s*(?:due to|d/t|from|secondary to|2nd to|caused by)\s+(?:chronic )?(?:menorrhagia|HMB|heavy menstr\w+|(?:GI |uterine )?(?:blood loss|bleeding)))|缺鐵性貧血(?=\s*[,，(（]?\s*(?:因|由於|肇因於|與)\s*(?:慢性)?(?:經血過多|月經過多|失血|出血))"),      # Anemia, blood loss, chronic
    ("Z86.19", "-", False, r"(?:(?:hx|history|h/o)(?: of)? |old |past )(?:HCV|(?:chronic )?hepatitis C|CHC)(?=[^;；。\n]{0,30}\b(?:SVR\d*|cured|eradicated|treated)\b)"),
    ("G62.0", "*", False, r"(?:oxaliplatin|cisplatin|paclitaxel|docetaxel|taxane|vincristine|bortezomib|thalidomide|isoniazid|INH|chemo(?:therapy)?|drug)[- ](?:induced|related|associated) (?:peripheral |sensory |poly-?)*neuropathy|CIPN|(?:peripheral )?neuropathy,? (?:due to|d/t|2nd to|secondary to|after) (?:oxaliplatin|cisplatin|paclitaxel|docetaxel|vincristine|bortezomib|chemo\w*|C/T)|化療(?:引起|造成|相關)?[的之]?(?:周邊)?神經病變"),      # Polyneuropathy, drug-induced
    ("G21.11", "*", False, r"neuroleptic[- ]induced parkinsonism|(?:drug[- ]induced parkinsonism)(?=[^;；。\n]{0,24}\b(?:sulpiride|haloperidol|risperidone|olanzapine|quetiapine|aripiprazole|paliperidone|chlorpromazine|amisulpride|flupenti\w+|antipsychotic\w*))|(?:sulpiride|haloperidol|risperidone|olanzapine|aripiprazole|antipsychotic)[- ]induced parkinsonism"),      # Parkinsonism, secondary, due to neuroleptic drugs
    ("N13.71", "*", False, r"(?:VUR|vesico-?ureteral reflux)(?=[^;；。\n]{0,40}\b(?:no|without|w/o) (?:reflux )?nephropathy)"), ("M79.11", "*", False, r"masticat\w+ (?:muscles? )?(?:myalgia|pain|myofascial pain)|myalgia of (?:the )?masticat\w+(?: muscles?)?|咀嚼肌(?:疼?痛|痠痛)"),
    ("K08.539", "*", False, r"(?:fractured|broken|chipped) (?:(?:amalgam|composite|CR|resin|old|dental|ceramic)\s+)*(?:filling|restoration)|(?:filling|restoration) fracture"),                                # Fracture, dental restorative material
    ("M34.81", "*", False, r"(?:SSc|systemic sclerosis|scleroderma)\s*(?:with|w/|,|，|\+|/|合併)\s*(?:ILD|interstitial lung disease|pulmonary fibrosis|lung (?:involvement|fibrosis))|SSc-ILD|硬皮症(?:合併|併)間質性肺病"),      # Sclerosis, systemic, with lung involvement
    ("M33.91", "*", False, r"(?:dermatomyositis|皮肌炎)\s*(?:with|w/|,|，|\+|/|合併|併)\s*(?:ILD|interstitial lung disease|lung involvement|間質性肺(?:病|炎))"), ("M33.21", "*", False, r"polymyositis\s*(?:with|w/|,|\+|/)\s*(?:ILD|interstitial lung disease|lung involvement)"),      # Dermatopolymyositis, with respiratory involvement
    ("M32.19", "*", False, r"SLE(?: flare(?:-?up)?)?\s*[,，]?\s*with\s+(?=[^;；。\n]{0,45}\binvolvement)(?=[^;；。\n]{0,45}\b(?:joint|h[ae]?matolog\w+|skin|cutaneous|mucocutaneous|musculoskeletal|multi-?organ))(?![^;；。\n]{0,45}\b(?:renal|kidney|lung|pulmonary|cardiac|CNS|neuro))[^;；。\n]{0,45}?involvement"),      # Lupus, systemic, with organ or system involvement, specified NEC
    ("J03.80", "*", False, r"adenovir(?:us|al) (?:exudative )?tonsillitis|(?:acute )?(?:exudative )?tonsillitis(?=\s*[,，(（]\s*(?:due to |by )?adenovir)"), ("B97.0", "*", False, r"(?<=tonsillitis, )adenovirus|(?<=tonsillitis \()adenovirus|(?<=pharyngitis, )adenovirus"),      # Tonsillitis, specified organism NEC
    ("F17.210", "-", True, r"(?:heavy|current|active|chronic) (?:cigarettes? )?smok(?:er|ing)|cigarette smok(?:er|ing)|抽菸|吸菸|菸癮"),                                                            # Smoker – see Dependence, drug, nicotine, cigarettes
    ("Z79.899", "*", False, r"(?:under |on )?long[- ]term (?:use of )?(?:hydroxychloroquine|HCQ|plaquenil)(?: use| therapy| treatment)?|(?:HCQ|hydroxychloroquine|plaquenil)\s*(?:retinopathy |toxicity |retinal )*(?:screening|long[- ]term use)"),      # Long-term (current) drug therapy
    ("Q37.5", "*", False, r"[左右單]側(?:完全性?|不完全性?)?唇裂[^\n,，;；。]{0,3}(?:合?併|及|和|與|、)硬[顎腭](?:裂)?(?:及|和|與|、|＋|\+)?軟[顎腭]裂"), ("Q37.4", "*", False, r"[雙兩]側(?:完全性?|不完全性?)?唇裂[^\n,，;；。]{0,3}(?:合?併|及|和|與|、)硬[顎腭](?:裂)?(?:及|和|與|、|＋|\+)?軟[顎腭]裂"),
    ("K14.0", "*", False, r"舌(?:頭|緣|側緣|尖|腹|背)?(?:的)?(?:創傷性|外傷性)潰瘍"), ("K12.1", "*", False, r"(?:全口|活動|局部)?假牙(?:的)?(?:引起|造成)?(?:的)?(?:壓迫性?|創傷性|摩擦性?)?潰瘍"),
    ("R20.2", "*", False, r"(?:paresthesia|numbness)\s*(?:of|over|at|in|,)\s*(?:the )?(?:(?:left|right|L|R|Lt|Rt)\.?\s+)?(?:(?:lower|upper) (?:lip|jaw)|chin|tongue)(?:\s*(?:&|and|\+)\s*chin)?"),
    ("M95.0", "*", False, r"acquired (?:deformity|deviation) of (?:the )?(?:external )?nose"), ("Z01.20", "-", True, r"(?:兒童)?定期(?:口腔|牙科)檢查"),
    ("Q37.5", "*", False, r"(?-i:\bUCLP\b)[^\n;；。]{0,14}\bcomplete\b|\bcomplete (?-i:UCLP\b)"), ("Q37.9", "*", False, r"(?-i:\bUCLP\b)"), ("Q37.4", "*", False, r"(?-i:\bBCLP\b)[^\n;；。]{0,14}\bcomplete\b|\bcomplete (?-i:BCLP\b)"), ("Q37.8", "*", False, r"(?-i:\bBCLP\b)"),
    ("T85.44XA", "-", False, rf"capsular contracture of (?:the )?(?:{_SIDED}\s+)?breast implants?"), ("Z42.1", "-", True, r"(?:(?:right|left|bilateral) )?breast reconstruction\s*[,，(（]\s*(?:tissue )?expander(?: stage)?"),
    ("Q37.5", "*", False, r"unilateral complete (?:cleft lip (?:and|with|\+|&) (?:cleft )?palate|CLP)"),
))
_MASS = re.compile(rf"(?:(?:soft tissue|subcutaneous|palpable) (?:mass|lump)|(?m:(?<=^)[ \d.)#-]*(?:A:|Imp:|Dx:)?\s*)\b(?:mass|lump)(?=\s*[,，]))\s*[,，]?\s*(?:of |over |at |on |in )?(?:the )?({_SIDED})?\s*(?:volar |dorsal |upper |lower |anterior |posterior |lateral |medial )?(forearm|upper arm|arm|hand|wrist|elbow|shoulder|thigh|calf|leg|foot|ankle|knee|back|chest wall|abdominal wall|flank|buttock|scalp|forehead|cheek|neck)\b", re.I)
_MASS_AT = {**dict.fromkeys(("forearm", "upper arm", "arm", "hand", "wrist", "elbow", "shoulder"), "R22.3"), **dict.fromkeys(("thigh", "calf", "leg", "foot", "ankle", "knee"), "R22.4"), **dict.fromkeys(("scalp", "forehead", "cheek"), "R22.0"), "neck": "R22.1"}
_LAGOPHTHALMOS = re.compile(r"paralytic lagophthalmos[^\n;；]{0,30}|麻痺性兔眼[^\n;；]{0,12}", re.I)


def _with_site(clause: str) -> Iterator[tuple[int, int, str]]:
    """部位寫在後面的腫塊（Mass, localized）和麻痺性兔眼（Lagophthalmos, paralytic）。"""
    for m in _MASS.finditer(clause):
        code, side = _MASS_AT.get(m[2].lower(), "R22.2"), m[1] or ""
        yield *m.span(), code + ("" if code[-1] in "012" else "1" if side[:1] in "Rr" and side else "2" if side[:1] in "Ll" and side else "0")
    for m in _LAGOPHTHALMOS.finditer(clause):
        right, left = bool(_RIGHT.search(clause[:m.end()])), bool(_LEFT.search(clause[:m.end()]))
        lid = 0 if re.search("upper|上", m[0], re.I) else 1 if re.search("lower|下", m[0], re.I) else 2
        yield *m.span(), "H02.239" if right == left else f"H02.23{(1 if right else 4) + lid}"


CODES = tuple(dict.fromkeys(("R22.0", "R22.1", "R22.2", *(f"R22.{limb}{side}" for limb in "34" for side in "012"), *(f"H02.23{n}" for n in "1234569"), *(code for code, *_rest in _ROWS), "I70.211", "I70.212", "I70.213", "Z45.811", "Z45.812", "Z90.11", "Z90.12", "Z90.13", "K03.6", *(f"S83.5{one}{side}D" for one in "12" for side in "129"), *(f"{stem}.{kind}5{last}" for _drug, stem in _DRUGS for kind in "129" for last in "019"))))
_WORTH = re.compile(r"|".join((r"缺牙|CLP|contracture|reconstruction|mass|lump|lagophthalmos|兔眼|唇裂|舌|假牙|paresthesia|numbness|deformity|deviation|定期|myalgia|myofascial|perio|porcelain|glabell|皺眉|augmentation|ulcer|fibroma|restoration|filling|botox|botulinum|dehiscence|\d-in-1|合一|DTaP|MMR|PCV|BCG|\bHib\b|\bJE\b|masseter|temporalis|masticat|[咬嚼顳]肌|塵蟎|dust mite|\bortho|矯正|wire|氟漆|double eyelid|periodontal|drain|引流|併指|多指|多趾|polydactyly|clavic|necrosis|口乾|absence|mastectomy|DTaP|DTP|Tdap|\bIPV|\bHib|\bPCV|\bMMR|\bHBV|\bBCG|\bHAV|\bJE\b|\bPPV|\bHPV|[TPAOXL]LIF|ACDF|fusion|expander|組織擴張|plasty|liposuction|augmentation|隆鼻|隆乳|抽脂", r"reconstruction|重建|consultation|dehiscence", r"hypnotic|BZD|benzodiaz|zolpidem|stilnox|安眠|prolactinoma|泌乳|aldosteron|Conn|ASO|sclerosis|stricture|epilepsy|IUD|Mirena|vaccine|疫苗|diff|CDI|CDAD|根尖|apical|xerostomia|dry mouth|denture|假牙|missing|病毒性|dermatomyositis|皮肌炎|erectile|\bED\b|勃起|colon", r"sciatica|坐骨", r"depress|憂鬱|memory|記憶|implant|plate|hardware|screw|conjunctiv|結膜|hypotens|bed|臥床|成人?(?:健|預防)|B12|裝|放|置入|prolapse|淋|gonoc|gonorrh|travel|旅遊|caries|乾燥|lactational|哺乳|產後|exit|tunnel|透析|recipient|stenosis|狹窄|s/p|pre-?\s?op|術前|mucositis|pituit|垂體|aneurysm|eyelid|cosmetic|雙眼皮", r"viral|病毒性|flu|流感|panic|versicolor|irritant|刺激|MNG|goiter|thyroid|cleft|CLP|ptosis|dehisc|disrupt|denture|假牙|tongue|舌|dental|牙|口腔|fluoride|塗氟|SpA|spondyl|RONJ|osteonec|bursitis|parathy|adenoma|PAD|PAOD|peripheral|atheroscl|GER|PD|ANA|",
                              r"transam|aminotr|ALT|GPT|FOBT|FIT|occult|stool|糞便|seizure|convuls|post-?partum|產後|IUD|Mirena|Kyleena|intrauterine|避孕器|蜜蕊娜|OCD|obsessive|macula|黃斑|pseudo-?strab|epicanth|caries|ACL|PCL|psycho|精神病|抽搐|癲癇|appetite|食慾|胃口|nodule|neck|calculus|white|白袍|edema|水腫|incidentaloma|UACS|airway|proteinuria|蛋白尿|exocrine|AS\b|asbestos|cavit|PKD|polycystic|多囊腎|GDM|gestational|HCV|PrEP|PEP|HIV|tonsil|travel|旅遊|mucositis|黏膜",
                              r"MDS|myelodys|RCMD|neutropenia|hypothyroid|bleeding|spotting|throat|anxiety|motor|動作|coordination|edentul|buccal|space|floor|calculous|cholecyst|dysphagia|CEA|mass|consolid|infiltrat|CXR|chest|X光|肺|DOE|dyspnea|SOB|喘|呼吸困難|熱痙攣|deficiency|IDA|貧血|hepatitis|neuropath|CIPN|神經|parkinson|VUR|reflux|masticat|咀嚼|filling|restoration|SSc|sclero|硬皮|myositis|皮肌炎|SLE|smok|菸|HCQ|chloroquine|plaquenil")).strip("|"), re.I)
_TARTAR = re.compile(r"\b(?:dental |sub-?gingival |supra-?gingival )?calculus\b", re.I)
_TEETH = re.compile(r"gingiv|periodont|plaque|scaling|tooth|teeth|dental|\bSRP\b|牙|洗牙", re.I)
_STONES = re.compile(r"renal|ureter|kidney|bladder|KUB|hydroneph|腎|尿|膀胱|膽", re.I)
_LEG = (("I70.213", re.compile(r"\bboth\b|\bbil(?:ateral)?\b|雙|兩", re.I)), ("I70.211", re.compile(r"\b(?:right|rt)\b|右", re.I)), ("I70.212", re.compile(r"\b(?:left|lt)\b|左", re.I)))


def found(clause: str, ticked: Collection[str], assessed: bool) -> Iterator[tuple[int, int, str]]:
    """（從哪裡, 到哪裡, 代碼）。`assessed`：診斷欄的一項。"""
    if not _WORTH.search(clause):
        return
    taken: list[tuple[int, int]] = []
    for code, where, item, pattern in _ROWS:
        if (where == "*" or where in ticked or where == "-" and SKIN not in ticked) and (assessed or not item):
            for m in pattern.finditer(clause):
                a, b = m.span("x")
                if code == "I70.219":
                    if not re.search("claudication|跛行", clause, re.I):
                        continue
                    code = next((sided for sided, side in _LEG if side.search(clause)), code)
                if code in ("Z45.819", "Z90.10"):
                    code = code[:-1] + ("1" if _RIGHT.search(clause) and not _LEFT.search(clause) else "2" if _LEFT.search(clause) and not _RIGHT.search(clause) else "3" if code[0:3] == "Z90" and re.search(r"\bbil|both|雙", clause, re.I) else code[-1])
                if a < b and not any(a < end and start < b for start, end in taken):
                    taken.append((a, b))
                    yield a, b, code
    yield from _made_mad(clause)
    for m in _WHOSE_ACL.finditer(clause) if not re.search(r"\b(?:arrange|plan|schedul|next|suggest|await)", clause, re.I) else ():      # 重建過的韌帶：原來的外傷代碼、第七碼 D
        side = "1" if _RIGHT.search(clause) and not _LEFT.search(clause) else "2" if _LEFT.search(clause) and not _RIGHT.search(clause) else "9"
        yield m.start(), m.end(), f"S83.5{'2' if 'PCL' in m[0].upper() else '1'}{side}D"
    if SKIN not in ticked:
        yield from (one for one in _with_site(clause) if not any(one[0] < end and start < one[1] for start, end in taken))
    if SKIN not in ticked and _TEETH.search(clause):
        for m in _TARTAR.finditer(clause):
            yield *m.span(), "K03.6"


# ── 說的不是病 ──
_FIELD = re.compile(r"\s*(?:normal|full|intact|defects?|improv\w*|test\w*|exam\w*|photo|OU\b|OD\b|OS\b|24-2|30-2|10-2|stable|[+&,/]?\s*(?:OCT|photo)|[)）]|$)", re.I)
_HEART_STOPS = re.compile(r"arrest|defib|shock|\bVT\b|\bROSC\b|\bCPR\b|torsade|\bAED\b|\bICD\b|電擊", re.I)
_VACCINE = re.compile(r"^\W*(?:[AP]\s*[:：]\s*)?(?:\d[.)]\s*)?(?:vaccinations?|immuni[sz]ations?|疫苗(?:接種|注射)?|(?:來)?(?:打|施打|接種)[^,，;；]{0,12}疫苗)(?=\s*[:：,，(（]|\s+\w)", re.I)
_VACCINED = re.compile(r"[JBAUR]")


def elsewhere(clause: str, start: int, end: int, code: str, ticked: Collection[str]) -> bool:
    """這一科寫這幾個字不是這個病：泌尿科的 PSA 是攝護腺抗原、眼科的 VF 是視野、amyloid PET 是檢查。"""
    written = clause[start:end]
    if written == "PSA":
        return SKIN not in ticked and "風濕免疫" not in ticked or bool(re.search(r"elevat|free|f/t|total|prostate|攝護腺|biopsy", clause, re.I) or re.match(r"\s*[:=<>]?\s*\d", clause[end:]))
    if written == "VF":
        return "心臟血管" not in ticked and not _HEART_STOPS.search(clause) or bool(_FIELD.match(clause, end)) and not _HEART_STOPS.search(clause)
    if written.lower() == "amyloid":
        return bool(re.match(r"[- ]?(?:PET|scan|imaging|β|beta|plaque)", clause[end:], re.I))
    if written == "GA":                                         # 「1/18 GA」是全身麻醉
        return bool(re.search(r"(?:\bunder|\bfor|\bwith|\d|手術|排|\bop)\s*$", clause[:start], re.I) or re.search(r"excision|surgery|anesth|麻醉|\bLA\b|\bIVG\b", clause, re.I))
    if code == "Q89.9":                                         # 「multilineage dysplasia」：不是先天異常
        return True
    if _WARNED.match(clause, end):                              # 「視網膜剝離警訊衛教」：教他注意，不是有
        return True
    if _VACCINED.match(code) and _VACCINE.search(clause):
        return True
    return bool(re.match(r"\s*(?:drugs?|meds?|medicines?|medications?)\s+(?:stop(?:ped)?|hold|held|off|d/?c|refill(?:ed)?|from)\b", clause[end:], re.I) and SKIN not in ticked)


_WARNED = re.compile(r"\s*(?:的)?(?:風險|risks?\b|警訊|徵兆|warning (?:signs?|symptoms?)|precautions?|symptoms? (?:explained|educat\w+|taught))", re.I)
_NOT_TODAY = re.compile(r"[^,，;；]{0,12}\bnot\s+(?:evaluated|addressed|discussed|treated|checked|assessed)\b", re.I)
#: 「MM not fulfilled」「delirium …, resolved」
_ALL_OVER = re.compile(r"[,，]\s*(?:now\s+|already\s+|completely\s+|totally\s+)?(?:resolved|recovered|subsided|已(?:經)?(?:痊癒|恢復|緩解))\s*[.。]?\s*$", re.I)
#: 「cubital tunnel: NCV negative」「DVT: sono negative」
_TESTED = re.compile(r"\s*[:：,，]?\s*(?:NCV|EMG|sono\w*|echo|MRI|X-?ray|CT|duplex|scope|biopsy|KOH|culture|PCR|rapid test|測試|檢查)\s*(?:is |was |[:：]\s*)?(?:negative|normal|WNL|unremarkable|\(\s*-\s*\)|陰性|正常)", re.I)
_KOH = re.compile(r"\s*[:：,，]?\s*KOH", re.I)                                                                # 只看有沒有黴菌
_PASSING = re.compile(r"F05|J0[0-69]|J1[0-8]|J2[0-2]|N17|K85|A0[0-9]|N39\.0|R50|L03|A4[01]|R56|E87")
_TREATED = re.compile(r"\b(?:treated|resolved|past|previous)\s+(?:\w+\s+)?$", re.I)
_GERMS = re.compile("A5[0-6]|A1[5-9]|B1[79]|B18\\.2")


def not_now(clause: str, start: int, end: int, code: str) -> bool:
    """寫了這個病，但這一次沒有：好了、治療過、沒有要處理。列出來問。"""
    detached = code[:3] == "H33" or clause[start:end] in ("RD", "RRD", "TRD")
    if detached and re.search(r"\bold\b[^,，;；]{0,12}$", clause[:start], re.I) or detached and re.match(r"\s*[,，(（]?\s*(?:s/p )?(?:surgically )?repaired\b", clause[end:], re.I):
        return True
    if code == "J00" and _BEFORE_NOW.search(clause[:start]) or code == "J00" and re.match(r"\s*(?:後|之後)", clause[end:]):       # 「三天前感冒」「感冒後咳了四週」
        return True
    return bool(_NOT_TODAY.match(clause, end) or _TESTED.match(clause, end) and not (_KOH.match(clause, end) and not re.match("B3[5-7]", code)) or re.match(r"\s*(?:criteria\s+)?(?:not|un)[ -]?(?:fulfilled|met)\b", clause[end:], re.I)
                or _PASSING.match(code) and _ALL_OVER.search(clause, end) or _GERMS.match(code) and _TREATED.search(clause[:start]))


_BEFORE_NOW = re.compile(r"(?:[天日週周月年]|禮拜|星期)前[^,，;；。\n]{0,3}$")
_AND = re.compile(r"[/&+、和及與]|\band\b|\bor\b", re.I)
_CLOSED_OUT = re.compile(r"\s*(?:(?:is|are|was|were|both|all|皆|都|均)\s*)*(?:ruled out|excluded|已?排除)\s*(?:by [^,，;；]*)?[.。]?\s*$", re.I)
_ONLY_JOINED = re.compile(r"(?:[\s,，、/&+]|\band\b|\bor\b|和|及|與|(?:^\s*(?:A\s*[:：]\s*)?(?:\d{1,2}[.)]|#|-)\s*))*", re.I)


def all_excluded(clause: str, spans: list[tuple[int, int]]) -> bool:
    """「tinea cruris and scabies ruled out」：整句只有一串病名，後面寫排除，每一個都是沒有。"""
    if not spans or not _CLOSED_OUT.fullmatch(clause, spans[-1][1]) or len(spans) > 1 and not _AND.search(clause, spans[-2][1], spans[-1][0]):      # 「psoriasis, tinea excluded」只排除後面那個
        return False
    gaps = [clause[a:b] for a, b in zip([0, *(end for _start, end in spans)], [start for start, _end in spans], strict=False)]
    return all(_ONLY_JOINED.fullmatch(gap) for gap in gaps)
