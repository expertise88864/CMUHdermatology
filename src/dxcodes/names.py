"""逐條審過的病名：一行一個代碼，後面是病歷會寫的說法（分號隔開）。

這裡的優先於官方索引、公開資料和 `catalog`／`general` 的俗名表；皮膚科要看部位的代碼會自動換成那一組。
`MANY` 是一個說法有兩種以上可能、或還要醫師確認的：讀到時列成「不確定」，不勾。
"""

NAMES: str = """
A02.0 沙門氏菌腸炎; salmonella enteritis
A08.0 rotavirus enteritis; rotavirus gastroenteritis
A08.11 norovirus gastroenteritis; 諾羅病毒腸胃炎; 諾羅病毒
A08.4 病毒性腸胃炎; viral gastroenteritis
A09 acute gastroenteritis; 急性腸胃炎
A15.0 肺結核; PTB; 開放性肺結核; pulmonary tuberculosis; pulmonary TB
A15.6 TB pleurisy; tuberculous pleurisy
A15.9 TB
A18.01 spinal tuberculosis; Pott's disease; spinal TB
A18.2 結核性淋巴結炎; TB lymphadenitis
A18.4 erythema induratum of Bazin; tuberculosis verrucosa cutis; papulonecrotic tuberculid; lichen scrofulosorum; 疣狀皮膚結核; warty tuberculosis
A30.9 痲瘋; 麻瘋; 痲瘋病; 漢生病
A31.0 pulmonary NTM infection; pulmonary MAC infection; NTM lung disease; pulmonary M. kansasii infection; M. kansasii infection; M. kansasii lung disease; pulmonary M. kansasii; M. kansasii pulmonary disease
A31.1 M. marinum; atypical mycobacterial skin infection; atypical mycobacterial infection of skin; cutaneous nontuberculous mycobacterial infection; fish tank granuloma; cutaneous Mycobacterium marinum infection; cutaneous NTM; 皮膚非結核分枝桿菌感染; cutaneous Mycobacterium abscessus infection; 魚缸肉芽腫
A35 破傷風; tetanus
A39.9 腦膜炎雙球菌
A43.1 皮膚奴卡氏菌病
A46 bullous erysipelas; St. Anthony's fire
A51.0 梅毒一期; 梅毒第一期; hard chancre; 初期梅毒; 硬下疳; 一期梅毒
A51.32 alopecia syphilitica; syphilitic alopecia; 梅毒性禿髮
A51.39 梅毒二期; 2nd syphilis; second syphilis; 2nd stage syphilis; second stage syphilis; syphilis, secondary; 梅毒第二期; syphilitic rash; secondary syphilis of skin; 二期梅毒疹
A51.5 早期潛伏性梅毒; 早期潛伏梅毒
A52.79 syphilitic gumma; 梅毒瘤
A52.8 晚期潛伏性梅毒; 晚期潛伏梅毒
A52.9 三期梅毒
A53.0 潛伏性梅毒; 隱性梅毒; 潛伏梅毒
A54.01 gonorrheal urethritis
A54.5 pharyngeal gonorrhea; oropharyngeal gonorrhea; gonococcal pharyngitis; pharyngeal GC; 咽喉淋病
A54.89 disseminated gonococcal infection
A55 花柳性淋巴肉芽腫
A56.01 披衣菌尿道炎
A59.01 trichomonas vaginitis; 陰道滴蟲感染; 滴蟲性陰道炎
A59.9 滴蟲感染
A60.00 recurrent genital herpes; genital HSV; recurrent genital HSV; progenital herpes; herpes progenitalis; genital herpes simplex
A60.01 penile herpes; herpes simplex of penis
A60.04 vulvar herpes; herpes vulvovaginitis; herpetic vulvovaginitis
A60.1 buttock herpes simplex; perianal herpes; anal herpes simplex
A63.0 C. acuminata; C. acuminatum; anal condyloma; 肛門濕疣
A64 性傳染病; 性病; STD; STI
A69.20 慢性遊走性紅斑
A70 鸚鵡病; psittacosis
A75.3 叢林斑疹傷寒
A77.9 斑點熱
A80.9 heine medin; heine-medin
A87.9 viral meningitis; meningitis viral; 病毒性腦膜炎
B00.0 卡波西氏水痘樣疹
B00.1 oral herpes; 嘴角疱疹; 口唇疱疹; orolabial herpes; HSV labialis; herpes gladiatorum
B00.2 primary herpetic gingivostomatitis; herpetic gingivostomatitis; 疱疹性齒齦口腔炎
B00.89 疱疹性瘭疽; 皰疹性指頭炎
B00.9 H. simplex; herpes virus infection; herpesvirus infection
B02.22 zoster trigeminal neuralgia
B02.29 帶狀皰疹後遺神經痛; 皮蛇後神經痛; 皮蛇後遺神經痛; 皮蛇神經痛; 帶狀皰疹後神經痛; 皰疹後神經痛; 帶狀皰疹後遺症神經痛; 皰疹後遺神經痛; post zoster neuralgia; post-zoster neuralgia; postzoster neuralgia; zoster associated pain; herpes zoster with neuralgia
B02.30 ophthalmic zoster
B02.7 瀰漫性帶狀疱疹; disseminated zoster; disseminated herpes zoster
B02.9 H. zoster; thoracic zoster; zoster sine herpete
B05.9 rubeola
B06.9 德國麻疹; rubella
B07.0 foot wart; plantar wart; 足底疣; 蹠疣; myrmecia
B07.8 mosaic verruca vulgaris; plane wart; filiform wart; verruca filiformis; digitate wart; 絲狀疣; verruca plana juvenilis; 疣狀表皮發育不良
B07.9 viral warts; viral wart; 病毒疣; 寄生疣
B08.010 牛痘
B08.02 羊痘
B08.03 擠奶人結節
B08.1 M. contagiosum; giant molluscum
B08.20 幼兒急疹
B08.3 papular purpuric gloves and socks; parvovirus B19 erythema
B08.4 hand, foot and mouth disease; hand, foot, and mouth disease; hand foot and mouth disease; 腸病毒手足口病; 手足口病
B09 viral rash; 病毒性皮疹; 病毒性發疹
B16.9 急性B肝; acute HBV; acute HBV infection
B17.10 急性C肝; acute hepatitis C; acute HCV; acute HCV infection
B17.2 hepatitis E; E型肝炎; acute hepatitis E
B20 人類免疫缺乏病毒感染; AIDS; HIV disease
B27.00 EBV infection; EBV infectious mononucleosis; EB virus infection; EBV
B34.1 腸病毒感染; 腸病毒; enterovirus infection
B35.0 T. capitis; tinea of scalp and beard; 鬚癬; 膿癬; black dot tinea capitis
B35.1 T. unguium; fungal nail; fungal nail infection; nail fungus; fungal nails; superficial white onychomycosis; white superficial onychomycosis; DLSO; DSO; distal lateral subungual onychomycosis; distal subungual onychomycosis; WSO; proximal subungual onychomycosis; total dystrophic onychomycosis
B35.2 T. manuum; T. manus
B35.3 T. pedis; tinea manuum et pedis; tinea pedis et manuum; 手足癬; interdigital tinea pedis; moccasin tinea pedis; vesicular tinea pedis
B35.4 T. corporis; tinea circinata; tinea faciale
B35.5 tokelau
B35.6 T. cruris; tinea curis
B35.8 馬約基肉芽腫; 隱匿性體癬
B35.9 ringworm; 皮癬菌感染; dermatophyte infection; 皮癬
B36.0 P. versicolor; T. versicolor; 馬拉色菌毛囊炎; achromic pityriasis versicolor
B36.2 白色毛孢子菌病
B36.9 superficial fungal infection; cutaneous fungal infection; 表淺性黴菌感染
B37.0 口腔念珠菌感染; oral candidiasis; 鵝口瘡
B37.2 皮膚念珠菌感染; 皮膚念珠菌症; 念珠菌皮膚感染; 念珠菌性皮膚感染; candidal onychomycosis; candidal diaper dermatitis; 念珠菌性間擦疹; intertriginous candidiasis; interdigital candidiasis
B37.31 念珠菌陰道炎; candidal vaginitis; vaginal candidiasis; 外陰陰道念珠菌感染
B37.42 candida balanitis; candidal balanoposthitis
B37.83 candidal angular cheilitis
B37.89 chronic mucocutaneous candidiasis; CMCC
B42.1 cutaneous sporotrichosis; sporotrichoid sporotrichosis; 皮膚孢子絲菌病
B43.0 著色黴菌病
B43.2 subcutaneous phaeohyphomycosis; phaeohyphomycosis, subcutaneous; 暗色絲狀菌病
B45.1 隱球菌腦膜炎; cryptococcal meningitis
B46.3 皮膚毛黴菌病
B48.4 penicilliosis marneffei; talaromycosis marneffei; talaromycosis
B55.1 皮膚利什曼病
B76.9 CLM; 匐行疹
B83.1 顎口線蟲病
B85.0 長頭蝨; 頭蝨
B85.1 體蝨
B85.3 phthiriasis palpebrarum
B86 疥蟲病; postscabietic itch; post-scabietic pruritus; scabies nodules; nodular scabies; scabietic nodules; Norwegian scabies; 挪威疥; 結痂型疥瘡; postscabetic itch
B88.0 demodex folliculitis; Demodex dermatitis; 蠕形蟎毛囊炎; 毛囊蟲皮膚炎; chiggers; 恙蟲叮咬; bird mite dermatitis; mite bite
B97.4 RSV; RSV infection; 呼吸道融合病毒
C00.9 lip cancer; 唇癌
C06.0 頰癌; buccal cancer; 頰黏膜癌
C06.9 oral cancer; 口腔癌; oral squamous cell carcinoma
C07 腮腺癌; parotid ca; parotid cancer; parotid carcinoma
C09.9 tonsillar cancer; tonsil cancer; 扁桃腺癌
C16.9 gastric adenocarcinoma; gastric cancer; stomach cancer; 胃癌
C18.0 cecal cancer; cecum cancer
C18.2 A-colon cancer; ascending colon cancer
C18.4 T-colon cancer; transverse colon cancer
C18.6 D-colon cancer; descending colon cancer
C18.7 S-colon cancer; sigmoid colon cancer; sigmoid cancer
C18.9 colon adenocarcinoma; colon cancer; 大腸癌; 結腸癌
C19 rectosigmoid cancer; rectosigmoid colon cancer
C20 rectal adenocarcinoma; rectal cancer; 直腸癌
C22.0 HCC; hepatocellular carcinoma; 肝細胞癌
C22.1 cholangiocarcinoma
C22.3 angiosarcoma of liver
C22.9 肝癌; liver cancer
C24.1 壺腹癌; ampullary cancer; ampullary carcinoma; ampulla of Vater cancer
C25.0 pancreatic head cancer; 胰頭癌
C25.9 pancreatic adenocarcinoma; pancreatic cancer; 胰臟癌
C30.0 鼻腔癌; nasal cavity cancer
C34.11 RUL lung cancer; right upper lobe lung cancer; right upper lobe lung adenocarcinoma; lung cancer RUL
C34.12 LUL lung cancer; left upper lobe lung cancer; lung cancer LUL
C34.2 RML lung cancer; right middle lobe lung cancer; lung cancer RML
C34.31 RLL lung cancer; right lower lobe lung cancer; lung cancer RLL
C34.32 LLL lung cancer; left lower lobe lung cancer; lung cancer LLL
C43.9 皮膚黑色素瘤; acral lentiginous melanoma; 肢端黑色素瘤; 甲下黑色素瘤; subungual melanoma; malignant melanoma; melanoma of skin; nodular melanoma; superficial spreading melanoma; SSM; amelanotic melanoma; desmoplastic melanoma; lentigo maligna melanoma; LMM; invasive melanoma; 惡性黑色素細胞瘤; malignant blue nevus; ALM; acral melanoma; 肢端雀斑樣黑色素瘤; nail unit melanoma
C44.90 skin ca; 皮膚癌; skin malignancy
C44.91 morpheaform BCC; basal cell ca; BCCA; basal cell epithelioma; rodent ulcer; nodular BCC; fibroepithelioma of Pinkus
C44.92 verrucous carcinoma of skin; cutaneous verrucous carcinoma; cSCC; squamous cell ca; Marjolin ulcer; Marjolin's ulcer; 扁平上皮癌
C44.99 porocarcinoma; eccrine porocarcinoma; microcystic adnexal carcinoma; mucinous carcinoma of skin; hidradenocarcinoma; digital papillary adenocarcinoma; trichilemmal carcinoma; pilomatrix carcinoma; adnexal carcinoma; skin adnexal carcinoma; eccrine carcinoma; apocrine carcinoma of skin; malignant proliferating trichilemmal tumor; sebaceous gland carcinoma; 汗孔癌; 汗腺癌; spiradenocarcinoma; sweat gland carcinoma; primary cutaneous adenoid cystic carcinoma; basosquamous carcinoma; dermatofibrosarcoma; dermatofibrosarcoma protuberans; DFSP; 隆突性皮膚纖維肉瘤; EMPD; extramammary Paget disease; extramammary Paget's disease; extramammary Paget; 皮脂腺癌; sebaceous carcinoma; 乳房外Paget氏病; 乳房外Paget病; 乳房外柏哲德氏病; 乳房外派傑氏病
C46.0 皮膚卡波西肉瘤; cutaneous Kaposi sarcoma
C46.9 卡波西肉瘤
C48.0 後腹腔惡性腫瘤
C49.9 肉瘤; sarcoma; soft tissue sarcoma; 軟組織肉瘤; 皮膚血管肉瘤; lymphangiosarcoma; Stewart-Treves syndrome
C4A.9 Merkel cell ca; neuroendocrine carcinoma of skin; 梅克爾細胞癌; cutaneous neuroendocrine carcinoma
C50.019 Paget disease of nipple; Paget's disease of the nipple; 乳房柏哲德氏病
C50.919 乳腺癌; breast IDC; invasive ductal carcinoma of breast
C54.1 endometrial adenocarcinoma; endometrial cancer; 子宮內膜癌
C55 子宮癌; uterine cancer
C61 prostate adenocarcinoma; prostate cancer; 攝護腺癌; 前列腺癌
C62.90 testicular seminoma; testicular cancer
C63.2 scrotal extramammary Paget disease; EMPD of scrotum
C65.9 urothelial carcinoma of renal pelvis; 腎盂癌; renal pelvis cancer; renal pelvis urothelial carcinoma; UC of renal pelvis
C66.9 輸尿管癌; urothelial carcinoma of ureter; ureter cancer
C67.9 urothelial carcinoma of bladder; bladder TCC; UC of bladder; bladder UC; bladder cancer; 膀胱癌
C73 papillary thyroid carcinoma; 甲狀腺乳突癌; 甲狀腺乳頭癌; papillary thyroid cancer
C78.6 peritoneal carcinomatosis; peritoneal metastasis; 腹膜轉移
C79.2 metastatic carcinoma of skin; metastasis to skin; carcinoma erysipeloides; carcinoma en cuirasse; Sister Mary Joseph nodule; 皮膚轉移癌; zosteriform metastasis
C79.70 adrenal metastasis
C7A.1 poorly differentiated neuroendocrine carcinoma
C7A.8 neuroendocrine carcinoma
C80.1 cancer of unknown primary
C82.60 PCFCL
C84.00 patch stage mycosis fungoides; tumor stage mycosis fungoides; plaque stage mycosis fungoides; hypopigmented mycosis fungoides; 蕈樣肉芽腫; 蕈狀黴菌病; granulomatous slack skin
C84.10 塞扎里症候群; 賽札利症候群
C84.40 PTCL; peripheral T-cell lymphoma
C84.60 退行性大細胞淋巴瘤
C85.90 non-Hodgkin lymphoma; non-Hodgkin's lymphoma; 非何杰金氏淋巴瘤; 非何杰金氏淋巴癌; NHL
C86.0 NKTCL
C86.3 SPTL; 皮下脂膜炎樣T細胞淋巴瘤
C86.4 BPDCN
C86.5 AITL
C86.6 primary cutaneous CD30+ T-cell lymphoproliferative disorder; primary cutaneous CD30 positive T-cell lymphoproliferative disorder; cutaneous CD30+ lymphoproliferative disorder; pcALCL; primary cutaneous ALCL; 淋巴瘤樣丘疹病; 淋巴瘤樣丘疹症; cutaneous anaplastic large cell lymphoma
C88.4 MALToma; MALT lymphoma
C91.00 急性淋巴性白血病; acute lymphoblastic leukemia
C91.10 慢性淋巴性白血病; chronic lymphocytic leukemia
C91.50 adult T-cell leukemia/lymphoma; ATLL
C92.00 急性骨髓性白血病; acute myeloid leukemia
C92.01 AML in remission; acute myeloid leukemia in remission; AML in CR
C92.10 慢性骨髓性白血病; chronic myeloid leukemia
C96.0 letterer siwe; letterer-siwe
C96.6 LCH; 蘭格漢氏細胞組織球增生症
D03.9 惡性雀斑樣痣; malignant melanoma in situ
D04.9 squamous cell carcinoma in situ; Bowen; Bowens; SCC in situ; sccis; 原位鱗狀細胞癌; Bowen病; Bowen氏病; 鮑溫氏病; 鮑文氏病; 波文氏病; 鮑恩氏病; intraepidermal carcinoma
D05.00 lobular carcinoma in situ
D06.9 cervical CIS; cervical carcinoma in situ
D07.1 Bowen disease of vulva; VIN III; vulvar intraepithelial neoplasia grade 3; vulvar carcinoma in situ
D07.4 奎來特增殖性紅斑; penile intraepithelial neoplasia; PeIN
D12.6 familial adenomatous polyposis; Gardner syndrome
D16.9 odontogenic keratocyst; keratocystic odontogenic tumor
D17.71 renal angiomyolipoma; AML of kidney; angiomyolipoma of kidney; renal AML; AML kidney; AML, kidney; kidney AML; angiomyolipoma, kidney; 腎血管肌肉脂肪瘤
D17.9 multiple lipomas; multiple lipoma
D18.01 櫻桃狀血管瘤; 血管瘤; 嬰幼兒血管瘤; 嬰兒血管瘤; PHACE syndrome hemangioma; ALHE; 伴嗜酸性球增多之血管淋巴樣增生; subungual glomus tumor; 血管球瘤; 甲下血管球瘤; cutaneous hemangioma; targetoid hemosiderotic hemangioma; hobnail hemangioma; 皮膚血管瘤; 草莓狀血管瘤; microvenular hemangioma; glomeruloid hemangioma
D18.1 lymphangioma circumscriptum; lymphangiomatosis; lymphatic malformation
D21.9 granular cell tumor; 木村氏病; 木村病; leiomyoma cutis; piloleiomyoma; angioleiomyoma; pilar leiomyoma; 皮膚平滑肌瘤; angiomyoma; vascular leiomyoma; 血管平滑肌瘤; granular cell tumour; elastofibroma; giant cell tumor of tendon sheath
D22.5 Becker melanosis; Becker's melanosis; 貝克氏痣
D22.9 melanocytic nevus; melanocytic naevus; compound melanocytic nevus; intradermal melanocytic nevus; junctional melanocytic nevus; benign nevus; benign nevi; benign naevus; 小痣; 先天性痣; congenital nevus; congenital nevi; nevocellular nevus; neurotized nevus; nevus spilus; speckled lentiginous nevus; Spitz nevus; Spitz naevus; Spitz痣; 太田氏母斑; Ito nevus; Clark nevus; Clark's nevus; 發育不良痣; 非典型痣; pigmented nevus; halo nevus; Sutton nevus; Sutton's nevus; balloon cell nevus; acral nevus; congenital hairy nevus; 色素痣; 痣; 先天性黑色素細胞痣; 複合痣; 交界痣; 暈痣; combined nevus; Reed nevus; spindle cell nevus of Reed; cellular blue nevus; deep penetrating nevus; pigmented spindle cell nevus; juvenile melanoma; epithelioid cell nevus; 藍痣; 史皮茲痣
D23.9 乳頭狀汗管囊腺瘤; syringocystadenoma papilliferum; 臉部血管纖維瘤; 棘皮瘤; acanthoma; angiokeratoma of Fordyce; 甲周纖維瘤; periungual fibroma; fibrous histiocytoma of skin; benign fibrous histiocytoma; sclerosing hemangioma of skin; histiocytoma cutis; benign neoplasm of skin; benign skin tumor; 皮膚良性腫瘤; subepidermal nodular fibrosis; hemosiderotic dermatofibroma; eruptive syringoma; desmoplastic trichoepithelioma; multiple familial trichoepithelioma; eccrine poroma; hidroacanthoma simplex; dermal duct tumor; cylindroma of skin; eccrine dermal cylindroma; dermal cylindroma; spiradenoma; eccrine spiradenoma; hidradenoma; nodular hidradenoma; clear cell hidradenoma; hidradenoma papilliferum; hidrocystoma; eccrine hidrocystoma; apocrine hidrocystoma; hydrocystoma; hidrocystoma of skin; mixed tumor of skin; tubular apocrine adenoma; trichilemmoma; tricholemmoma; trichofolliculoma; trichoblastoma; trichoadenoma; trichodiscoma; fibrofolliculoma; calcifying epithelioma of Malherbe; pilar sheath acanthoma; sebaceous adenoma; sebaceoma; adnexal tumor; adnexal tumor of skin; skin adnexal tumor; 毛基質瘤; 圓柱瘤; 螺旋腺瘤; 汗腺囊瘤; 皮脂腺瘤; 毛囊瘤; 外毛根鞘瘤; tumor of follicular infundibulum; basaloid follicular hamartoma; generalized basaloid follicular hamartoma; cylindroma; 皮膚乳頭瘤; facial angiofibroma; dermatomyofibroma; sclerotic fibroma; storiform collagenoma; pleomorphic fibroma; digital fibroma; fibroma of skin; scrotal angiokeratoma; 陰囊血管角皮瘤; benign adnexal neoplasm of skin; superficial angiomyxoma; cutaneous myxoma; Koenen tumor; ungual fibroma; subungual fibroma
D35.2 prolactinoma; pituitary microadenoma; pituitary adenoma
D36.10 solitary neurofibroma; palisaded encapsulated neuroma; neurilemoma; 許旺氏細胞瘤; neurothekeoma; nerve sheath myxoma
D3A.00 carcinoid; carcinoid tumor; 類癌
D46.9 骨髓增生不良症候群
D47.01 持久性發疹性斑狀毛細血管擴張症; mastocytoma of skin; MPCM; 肥大細胞瘤
D47.1 myeloproliferative neoplasm
D47.2 schnitzler
D48.0 giant cell tumor of bone; GCT of bone
D50.8 dietary iron deficiency anemia; nutritional iron deficiency anemia
D56.3 海洋性貧血帶因者; 海洋性貧血帶因; 輕型海洋性貧血; 海洋性貧血輕型; 乙型海洋性貧血輕型; 甲型海洋性貧血輕型; 乙型海洋性貧血帶因者; 甲型海洋性貧血帶因者; 乙型海洋性貧血帶因; 甲型海洋性貧血帶因; 地中海型貧血帶因者; 輕型地中海型貧血; 地中海貧血帶因者
D75.A G-6-PD deficiency; 蠶豆症; G6PD deficiency; G6PD; G6PD缺乏
D48.5 skin neoplasm of uncertain behavior; neoplasm of uncertain behavior of skin; neoplasm of uncertain behaviour of skin; atypical melanocytic proliferation; atypical melanocytic lesion; 皮膚性態未明腫瘤
D49.2 skin tumor; skin tumour; skin neoplasm; 皮膚腫瘤
D50.0 iron deficiency anemia due to chronic blood loss; 慢性失血性缺鐵性貧血; 失血性缺鐵性貧血; 慢性失血引起之缺鐵性貧血
D50.1 plummer vinson; plummer-vinson
D53.1 巨母紅血球性貧血
D55.0 G6PD deficiency anemia; hemolytic anemia due to G6PD deficiency
D56.0 甲型海洋性貧血
D56.1 乙型海洋性貧血
D57.1 鐮刀型貧血; sickle cell; sickle cell disease; sickle cell anemia
D58.0 minkowski chauffard; minkowski-chauffard
D61.810 chemotherapy-induced pancytopenia
D63.0 anemia due to malignancy; anemia in neoplastic disease
D63.1 anemia of CKD; anemia in chronic kidney disease; anemia in CKD; renal anemia; 腎性貧血
D63.8 anemia of chronic disease; anemia of chronic illness
D65 猛爆性紫斑; 暴發性紫斑
D66 A型血友病; hemophilia A
D67 B型血友病; hemophilia B
D68.61 Sneddon syndrome
D68.9 凝血功能異常; coagulopathy
D69.0 IgA血管炎
D69.2 Gardner-Diamond; nonthrombocytopenic purpura; non-thrombocytopenic purpura; senile (nonthrombocytopenic) purpura; Gardner Diamond syndrome; Gardner-Diamond syndrome; solar purpura; actinic purpura; 老人性紫斑; 日光性紫斑; purpura senilis
D69.3 免疫性血小板低下紫斑症; 免疫性血小板低下症; 特發性血小板低下性紫斑症
D69.6 血小板減少症; 血小板低下; thrombocytopenia
D70.9 嗜中性白血球低下; neutropenia
D72.119 HES
D72.12 DIHS; drug-induced hypersensitivity syndrome; 藥物超敏症候群
D76.3 reticulohistiocytoma of skin; cutaneous Rosai-Dorfman disease; reticulohistiocytoma; 幼年型黃色肉芽腫; 若年性黃色肉芽腫
D82.1 digeorge
D84.1 HAE type 1; HAE type I; HAE type 2; HAE type II; hereditary angioedema type 1; hereditary angioedema type I; hereditary angioedema; 遺傳性血管性水腫
D86.9 類肉瘤
D89.810 acute cutaneous GVHD; acute skin GVHD; GVHD, acute; acute GVHD of skin; aGVHD
D89.811 chronic cutaneous GVHD; chronic skin GVHD; chronic GVHD of skin; cGVHD; sclerodermoid GVHD; lichenoid GVHD
D89.813 移植物抗宿主病
D89.89 IgG4-related disease; IgG4-related skin disease; IgG4 相關疾病
E02 亞臨床甲狀腺機能低下; subclinical hypothyroidism
E03.1 先天性甲狀腺低下; 先天性甲狀腺功能低下
E04.1 solitary thyroid nodule
E04.2 多發性甲狀腺結節; multiple thyroid nodules
E05.00 葛瑞夫茲氏病; Graves ophthalmopathy; 格雷夫茲氏病; Graves disease; PTM; thyroid dermopathy; 脛骨前黏液水腫
E05.20 toxic multinodular goiter; toxic MNG
E07.1 pendred
E08.9 secondary DM due to chronic pancreatitis; DM due to pancreatitis
E10.9 IDDM
E11.21 diabetic nephropathy; DM nephropathy; 糖尿病腎病變
E11.22 diabetic CKD; DM with CKD; diabetic kidney disease; DKD; 糖尿病腎臟病; DM CKD
E11.319 diabetic retinopathy; DM retinopathy; 糖尿病視網膜病變; DM with retinopathy
E11.3299 mild nonproliferative diabetic retinopathy; mild NPDR
E11.3599 proliferative diabetic retinopathy; 增殖性糖尿病視網膜病變; PDR; 增生性糖尿病視網膜病變
E11.36 diabetic cataract; DM with cataract
E11.40 diabetic neuropathy; DM neuropathy; 糖尿病神經病變; DM with neuropathy
E11.42 diabetic polyneuropathy; diabetic peripheral neuropathy; 糖尿病多發性神經病變; DM with polyneuropathy; DM polyneuropathy
E11.43 diabetic gastroparesis; DM gastroparesis
E11.51 diabetic peripheral angiopathy; DM with PAD; DM with PAOD; diabetic angiopathy
E11.52 DM foot gangrene; DM gangrene; diabetic foot gangrene; diabetic gangrene; DM foot with gangrene; DM with gangrene; 糖尿病壞疽
E11.610 diabetic Charcot joint; Charcot foot DM; diabetic Charcot foot
E11.620 necrobiosis lipoidica diabeticorum; diabetic necrobiosis lipoidica; 糖尿病性脂質漸進性壞死; diabetic dermatitis; 糖尿病皮膚炎
E11.621 DM foot; diabetic foot; 糖尿病足; DM foot ulcer; 糖尿病足潰瘍; 糖尿病足部潰瘍
E11.622 糖尿病皮膚潰瘍; diabetic skin ulcer; diabetic ulcer; DM ulcer; 糖尿病潰瘍
E11.628 bullosis diabeticorum; diabetic bullae; bullous diabeticorum; diabetic dermopathy; diabetic shin spots; DM dermopathy; 糖尿病皮膚病變; diabetic dermadrome
E11.65 poorly controlled DM; DM poor control; DM with hyperglycemia; uncontrolled DM; DM with poor control; poor controlled DM
E11.69 DM with erectile dysfunction
E13.9 secondary diabetes mellitus
E16.4 ellison zollinger; ellison-zollinger; zollinger ellison; zollinger-ellison
E20.9 副甲狀腺機能低下; 副甲狀腺低下
E21.3 副甲狀腺機能亢進; 副甲狀腺亢進
E23.0 kallmann
E23.2 central DI; DI central; central diabetes insipidus
E24.2 iatrogenic Cushing syndrome; iatrogenic Cushing's syndrome; 藥物性庫欣氏症候群; steroid-induced Cushing syndrome; drug-induced Cushing syndrome
E26.81 bartter
E27.1 艾迪森氏病; Addison's disease; Addisonian pigmentation; 愛迪生氏症
E27.3 iatrogenic adrenal insufficiency; steroid-induced adrenal insufficiency; drug-induced adrenal insufficiency
E28.2 stein leventhal; stein-leventhal
E28.39 premature ovarian failure; primary ovarian insufficiency
E30.1 early puberty
E50.8 follicular keratosis due to vitamin A deficiency; phrynoderma
E52 菸鹼酸缺乏症; 糙皮病; pellagra
E60 鋅缺乏
E66.01 病態性肥胖; morbid obesity
E67.1 carotenoderma; 胡蘿蔔素血症
E70.29 alkaptonuria; 褐黃病
E70.329 OCA; oculocutaneous albinism
E70.330 bequez cesar; bequez-cesar
E70.39 斑駁病
E71.510 zellweger
E74.02 龐貝氏症
E75.21 anderson fabry; anderson-fabry; fabry; 法布瑞氏病; Fabry disease
E75.5 xanthomatosis; plane xanthoma; diffuse plane xanthoma; normolipemic plane xanthoma; palmar xanthoma
E76.29 maroteaux lamy; maroteaux-lamy
E78.01 家族性高膽固醇血症
E78.6 bassen kornzweig; bassen-kornzweig; low HDL
E79.0 無症狀高尿酸血症; 高尿酸血症; asymptomatic hyperuricemia
E80.0 紅血球生成性原紫質症
E80.1 緩發性皮膚紫質症; 遲發性皮膚卟啉症
E80.6 dubin johnson; dubin-johnson
E83.09 menkes
E83.119 血鐵沉積症; 血色素沉著症
E83.2 hereditary zinc deficiency
E83.51 hypoCa; 低血鈣; 低血鈣症; hypocalcemia
E83.52 hyperCa
E83.59 calcific uremic arteriolopathy; 鈣化性尿毒性小動脈病變; 鈣過敏症; 鈣化防禦; calcific uremic arteriopathy
E85.4 cardiac amyloidosis; PLCA; nodular cutaneous amyloidosis; friction amyloidosis; biphasic amyloidosis; amyloidosis cutis; 皮膚類澱粉沉積症; 苔癬樣類澱粉沉著症; 斑狀類澱粉沉積症; anosacral amyloidosis; 皮膚澱粉樣變; 斑狀澱粉樣變; 苔癬狀澱粉樣變
E85.82 wild-type transthyretin amyloidosis
E85.9 類澱粉沉積症; 類澱粉沉著症
E87.0 hyperNa; 高血鈉
E87.1 hypoNa
E87.5 hyperK
E87.6 hypoK
E87.70 volume overload; fluid overload
E88.09 低白蛋白血症; hypoalbuminemia
E88.1 lipoatrophy; insulin lipoatrophy; 脂肪萎縮; 脂肪失養症; localized lipoatrophy
E88.41 melas
E88.81 胰島素阻抗
E89.0 postablative hypothyroidism; hypothyroidism post I-131; postsurgical hypothyroidism; hypothyroidism s/p thyroidectomy
E89.2 postsurgical hypoparathyroidism
F10.10 酒精濫用; alcohol abuse
F10.20 酒精依賴; alcohol dependence; 酒癮
F10.939 酒精戒斷; 酒精戒斷症候群
F11.20 opioid dependence; heroin addiction; 海洛因成癮
F15.10 amphetamine abuse
F17.200 tobacco use disorder; nicotine dependence; 尼古丁依賴; 菸癮
F22 delusions of parasitosis; delusional infestation; Morgellons disease; 妄想性寄生蟲病
F29 精神病; psychosis
F32.9 重鬱症; 重度憂鬱症; 重性憂鬱症; 重鬱發作
F33.9 major depressive disorder recurrent; MDD recurrent; 重鬱症復發; 復發性重鬱症; 重鬱症復發型; 復發型重鬱症; 重鬱症反覆發作
F40.01 恐慌症合併懼曠症; 恐慌症伴有懼曠症; 恐慌症合併廣場恐懼症
F42.4 dermatillomania; 神經性抓破皮膚
F43.21 適應障礙合併憂鬱情緒; 適應障礙伴有憂鬱情緒; 適應障礙症伴有憂鬱情緒; 適應障礙症合併憂鬱情緒
F43.22 適應障礙合併焦慮; 適應障礙伴有焦慮; 適應障礙症伴有焦慮; 適應障礙症合併焦慮
F43.23 適應障礙合併焦慮及憂鬱情緒; 適應障礙混合焦慮及憂鬱情緒; 適應障礙症混合焦慮及憂鬱情緒; 適應障礙症合併焦慮及憂鬱情緒; 適應障礙混合焦慮與憂鬱情緒; 適應障礙症混合焦慮與憂鬱情緒
F45.1 身體症狀障礙症; 身體症狀障礙; somatic symptom disorder
F45.22 dysmorphophobia; 身體畸形恐懼症
F52.4 早洩; premature ejaculation
F63.3 TTM; trichotillosis
F70 mild intellectual disability; intellectual disability mild; 輕度智能障礙
F71 moderate intellectual disability
F72 severe intellectual disability
F73 profound intellectual disability
F79 智能障礙; 智能不足
F84.5 亞斯伯格症
F95.2 妥瑞氏症; 妥瑞症; Tourette; Tourette syndrome; Tourette's syndrome
F98.0 enuresis functional; functional enuresis
F98.8 nail biting; onychophagia; onychotillomania; 咬指甲
G10 杭丁頓舞蹈症
G12.1 fazio londe; fazio-londe; kugelberg welander; kugelberg-welander
G21.19 drug-induced parkinsonism
G23.1 steele richardson olszewski; steele-richardson-olszewski
G30.9 阿茲海默失智症; 阿茲海默氏失智症; 阿茲海默型失智症
G36.0 視神經脊髓炎; neuromyelitis optica
G40.009 self-limited epilepsy with centrotemporal spikes; childhood epilepsy with centrotemporal spikes; epilepsy with centrotemporal spikes; SeLECTS
G40.89 landau kleffner; landau-kleffner
G40.B09 JME; juvenile myoclonic epilepsy
G43.009 無預兆偏頭痛; 無預兆的偏頭痛
G44.209 tension-type headache; tension headache; 緊縮型頭痛
G44.40 藥物過度使用頭痛; 藥物過度使用性頭痛; 藥物過量頭痛
G45.9 短暫性腦缺血; TIA; 短暫性腦缺血發作
G46.3 wallenberg
G47.13 klein levin; klein-levin; kleine levin; kleine-levin
G47.30 睡眠呼吸中止症; sleep apnea
G47.9 睡眠障礙; 睡眠異常
G51.0 貝爾氏麻痺; 顏面神經麻痺; 面神經麻痺; 顏面神經麻痹; 周邊型顏面神經麻痺
G51.2 Melkersson-Rosenthal
G51.8 進行性半側顏面萎縮
G56.03 bilateral CTS; CTS bil; carpal tunnel syndrome bil; carpel tunnel syndrome bil; bilateral carpal tunnel syndrome
G61.0 miller fisher; miller-fisher
G62.0 chemotherapy-induced peripheral neuropathy; CIPN; drug-induced polyneuropathy
G89.3 cancer pain; cancer-related pain; cancer related pain; neoplasm related pain; 癌症疼痛; 癌痛
G90.50 complex regional pain syndrome
G93.1 hypoxic encephalopathy; anoxic brain damage; hypoxic brain injury
G93.49 susac
G93.7 reye
G95.19 foix alajouanine; foix-alajouanine
H00.019 hordeolum externum; hordeolum; 麥粒腫; 針眼
H00.19 meibomian cyst
H01.009 眼瞼炎
H01.119 allergic contact dermatitis of eyelid; 眼瞼接觸性皮膚炎
H01.139 eyelid eczema; eczema of eyelid; 眼瞼濕疹
H02.059 trichiasis; 倒睫
H02.60 xanthelasma palpebrarum; 黃斑瘤; 黃瞼瘤
H02.729 睫毛脫落; madarosis
H02.839 眼瞼皮膚鬆弛; 眼皮鬆弛; dermatochalasis
H04.559 nasolacrimal duct obstruction
H20.00 acute anterior uveitis; acute iritis
H26.9 cataract; 白內障
H35.109 ROP; retinopathy of prematurity; 早產兒視網膜病變
H35.30 AMD; ARMD; 老年性黃斑部病變; age-related macular degeneration; 黃斑部病變
H35.52 視網膜色素病變; retinitis pigmentosa
H35.53 stargardt
H40.219 急性隅角閉鎖性青光眼; acute angle-closure glaucoma
H43.399 vitreous floaters
H60.549 eczematous otitis externa; ear canal eczema; otitis externa eczematous
H61.009 Winkler disease; Winkler's disease; 結節性耳輪軟骨皮膚炎; chondrodermatitis nodularis
H90.5 sensorineural hearing loss; SNHL; 感音性聽力障礙
H91.20 sudden sensorineural hearing loss; 突發性耳聾
H91.90 聽力障礙; hearing impairment; hearing loss
I05.9 風濕性二尖瓣疾病
I07.1 tricuspid regurgitation; 三尖瓣逆流
I09.9 rheumatic heart disease
I20.0 不穩定型心絞痛; unstable angina
I20.1 vasospastic angina; variant angina
I21.09 anterior STEMI; STEMI anterior wall; anterior wall STEMI; STEMI, anterior wall
I21.19 inferior STEMI; STEMI inferior wall; inferior wall STEMI; STEMI, inferior wall
I21.3 ST elevation myocardial infarction; STEMI
I21.4 non-ST elevation myocardial infarction; NSTEMI; non-STEMI; 非ST段上升心肌梗塞
I21.9 MI; AMI; 心肌梗死; 心肌梗塞; 急性心肌梗塞; myocardial infarction; acute myocardial infarction
I24.1 dressler
I25.10 冠狀動脈心臟病; 冠狀動脈疾病; 冠心病; coronary artery disease
I25.9 IHD; 缺血性心臟病; ischemic heart disease
I26.99 pulm. embolism; pulm embolism
I27.20 pulm HTN; pulm. HTN; pulmonary HTN
I31.39 心包積液; pericardial effusion
I31.4 心包填塞; 心包膜填塞
I33.0 infective endocarditis; 感染性心內膜炎
I34.0 MR mitral regurg; mitral regurg
I34.1 mitral valve prolapse
I38 valvular heart disease
I42.0 擴張型心肌病變; 擴張性心肌病變
I42.2 肥厚型心肌病變
I45.6 lown ganong levine; lown-ganong-levine; wolff parkinson white; wolff-parkinson-white
I45.81 jervell lange nielsen; jervell-lange-nielsen; romano ward; romano-ward
I47.1 陣發性上心室心搏過速; PSVT; SVT
I47.20 VT; ventricular tachycardia
I49.8 brugada
I51.4 myocarditis; 心肌炎
I60.9 subarachnoid hemorrhage; 蜘蛛網膜下腔出血
I61.9 出血性腦中風; 腦出血; hemorrhagic stroke
I62.01 acute SDH
I62.02 subacute SDH
I62.03 chronic SDH; CSDH; chronic subdural hematoma nontraumatic; chronic nontraumatic subdural hematoma
I63.81 lacunar stroke; lacunar infarction; lacunar infarct
I65.29 carotid artery stenosis; carotid stenosis
I67.5 毛毛樣腦血管疾病; moyamoya disease
I69.30 中風後遺症; 腦中風後遺症; old CVA with sequelae; stroke sequelae
I71.010 aortic dissection ascending aorta; ascending aortic dissection; type A aortic dissection
I71.21 ascending aortic aneurysm; aneurysm of ascending aorta; ascending aorta aneurysm; 升主動脈瘤
I71.22 aortic arch aneurysm; aneurysm of aortic arch; 主動脈弓瘤
I71.23 descending thoracic aortic aneurysm; descending aortic aneurysm; 降主動脈瘤
I71.20 thoracic aortic aneurysm; 胸主動脈瘤
I71.43 infrarenal AAA; infrarenal abdominal aortic aneurysm; 腎下腹主動脈瘤
I73.00 雷諾氏現象; 雷諾氏病
I73.1 TAO; 伯格氏病
I73.81 肢端紅痛症
I73.89 肢端發紺症
I73.9 PVD; peripheral arterial occlusive disease; 周邊動脈阻塞疾病; PAOD; 周邊動脈阻塞
I74.09 leriche
I77.82 ANCA vasculitis; ANCA-associated vasculitis
I78.0 HHT; Osler-Weber-Rendu; 遺傳性出血性血管擴張症
I78.1 毛細血管擴張; 微血管擴張症; telangiectasia; Campbell de Morgan spots; 老人性血管瘤; spider vein; 蜘蛛狀血管瘤; generalized essential telangiectasia; unilateral nevoid telangiectasia
I80.8 lemiere; mondor
I80.9 淺層血栓性靜脈炎; migratory thrombophlebitis; superficial migratory thrombophlebitis
I83.009 varicose veins with ulcer; varicose ulcer; varicose leg ulcer; varicose vein with ulcer; 靜脈曲張性潰瘍; 靜脈曲張潰瘍; venous stasis ulcer
I83.10 lipodermatosclerosis; 脂肪皮膚硬化症
I83.90 下肢靜脈曲張; 靜脈曲張; varices of lower extremity; reticular veins of legs
I85.00 esophageal varices; 食道靜脈曲張; 食道靜脈瘤; 食道靜脈曲張
I85.01 EV bleeding; esophageal variceal bleeding; 食道靜脈曲張出血
I87.2 venous eczema; gravitational eczema; venous stasis dermatitis; hypostatic dermatitis; 靜脈性濕疹; 慢性靜脈功能不全; 靜脈功能不全
I89.0 elephantiasis nostras verrucosa; 象皮腫; 疣狀象皮病
I96 skin necrosis; 壞疽; 皮膚壞死; digital gangrene
I97.2 post-mastectomy lymphedema
J00 感冒; common cold
J06.0 急性咽喉炎; acute laryngopharyngitis
J06.9 上呼吸道感染
J10.1 influenza A; influenza B; A型流感; B型流感
J11.1 influenza; 流感; flu
J12.1 RSV pneumonia
J18.9 社區型肺炎; community-acquired pneumonia
J32.9 chronic rhinosinusitis; paranasal sinusitis; chronic sinusitis; 慢性鼻竇炎; 鼻竇炎
J43.0 swyer james; swyer-james
J44.1 COPD AE; AECOPD; COPD with acute exacerbation; AE of COPD; COPD exacerbation
J45.901 AE of asthma; asthma with acute exacerbation; asthma exacerbation; 氣喘急性發作; acute exacerbation of asthma
J61 石綿肺; asbestosis
J62.8 矽肺症; silicosis; 矽肺
J90 肋膜積液; pleural effusion
J93.83 自發性氣胸; spontaneous pneumothorax
J95.851 VAP; ventilator associated pneumonia; ventilator-associated pneumonia; 呼吸器相關肺炎
K00.2 peg lateral; peg lateral incisor; peg-shaped tooth
K00.6 premature shedding of primary tooth
K00.8 tetracycline stain; tetracycline staining; tetracycline teeth; 四環黴素牙
K03.2 酸蝕; 牙齒酸蝕
K03.6 extrinsic stain; extrinsic tooth stain
K03.81 齒裂; 牙齒裂
K05.6 牙周病; periodontal disease
K12.0 aphthae; 阿弗他潰瘍; 復發性阿弗他口炎; Sutton disease aphthae
K12.1 口腔炎; traumatic oral ulcer
K12.31 chemotherapy-induced oral mucositis; chemotherapy-induced mucositis; oral mucositis due to chemotherapy
K12.33 放療引起之口腔黏膜炎; 放射線引起之口腔黏膜炎; 放療引起的口腔黏膜炎; 放療後口腔黏膜炎
K13.0 剝脫性唇炎; cheilitis simplex; exfoliative cheilitis; 腺性唇炎; glandular cheilitis; allergic contact cheilitis; plasma cell cheilitis; atopic cheilitis; 濕疹性唇炎; cheilodynia; 接觸性唇炎
K13.1 morsicatio buccarum; cheek biting
K13.21 oral leucoplakia; 口腔黏膜白斑; proliferative verrucous leukoplakia
K13.29 口腔紅斑
K13.4 granuloma pyogenicum of oral mucosa; oral pyogenic granuloma; pyogenic granuloma of oral mucosa; 口腔化膿性肉芽腫
K13.5 口腔黏膜下纖維化; oral submucous fibrosis
K14.0 traumatic ulcer tongue; traumatic tongue ulcer; 舌炎; glossitis; traumatic ulcer of tongue; tongue ulcer; 舌潰瘍
K14.1 migratory glossitis; 地圖狀舌
K14.3 hairy tongue; 黑毛舌; 毛舌
K14.5 溝紋舌
K14.6 舌痛症; burning mouth syndrome; glossodynia; 灼口症; 口腔灼熱症候群
K21.00 逆流性食道炎; GERD with esophagitis; reflux esophagitis; erosive esophagitis; GERD LA grade A; GERD LA grade B; GERD LA grade C; GERD LA grade D
K21.9 laryngopharyngeal reflux
K22.70 巴瑞特食道; Barrett; Barrett's esophagus; Barrett esophagus
K25.4 GU bleeding; gastric ulcer bleeding; gastric ulcer with bleeding; gastric ulcer with hemorrhage; 胃潰瘍出血; bleeding gastric ulcer
K25.5 perforated gastric ulcer; gastric ulcer with perforation
K26.4 DU bleeding; duodenal ulcer bleeding; duodenal ulcer with hemorrhage; duodenal ulcer with bleeding; 十二指腸潰瘍出血; bleeding duodenal ulcer
K26.5 perforated duodenal ulcer; duodenal ulcer with perforation
K27.5 perforated peptic ulcer
K29.40 萎縮性胃炎
K29.60 menetrier
K30 indigestion
K31.7 胃息肉; gastric polyp
K35.32 perforated appendicitis; ruptured appendicitis
K35.80 急性盲腸炎; 急性闌尾炎; acute appendicitis
K40.20 雙側腹股溝疝氣; bilateral inguinal hernia
K43.9 腹壁疝氣; ventral hernia
K46.9 疝氣; hernia
K55.9 腸缺血; ischemic bowel; ischemic bowel disease
K56.2 腸扭轉
K56.50 adhesive intestinal obstruction; adhesion ileus
K57.30 colonic diverticulosis; colon diverticulum; colon diverticulosis; 大腸憩室
K57.32 colonic diverticulitis; diverticulitis of colon; sigmoid diverticulitis; 大腸憩室炎
K58.0 IBS-D; IBS with diarrhea; 腸躁症腹瀉型; 腹瀉型腸躁症; 大腸激躁症腹瀉型
K58.1 IBS-C; 腸躁症便秘型; 便秘型腸躁症
K58.2 腸躁症混合型; 混合型腸躁症
K59.03 opioid-induced constipation; opioid induced constipation; drug-induced constipation; drug induced constipation; 藥物性便秘
K59.81 ogilvie
K64.8 內痔; mixed hemorrhoids; 混合痔; internal hemorrhoids
K71.6 drug-induced hepatitis; 藥物性肝炎
K71.9 drug-induced liver injury; DILI
K72.00 acute hepatic failure; acute liver failure
K74.3 原發性膽汁性膽管炎; primary biliary cholangitis; PBC
K75.0 pyogenic liver abscess; liver abscess; 肝膿瘍
K75.4 autoimmune hepatitis; 自體免疫性肝炎
K75.81 NASH; 非酒精性脂肪肝炎
K76.0 hepatic steatosis; MAFLD; fatty liver; 脂肪肝; NAFLD; steatotic liver disease; MASLD
K76.89 hepatic cyst; liver cyst; 肝囊腫
K80.00 acute calculous cholecystitis; acute cholecystitis with gallstones; gallstone with acute cholecystitis
K80.50 common bile duct stone; CBD stone; 總膽管結石
K83.1 mirizzi
K85.10 biliary pancreatitis; gallstone pancreatitis
K85.20 alcoholic pancreatitis; acute alcoholic pancreatitis
K85.90 急性胰腺炎; acute pancreatitis; 急性胰臟炎
K86.3 pancreatic pseudocyst
K90.81 whipple
K91.840 post-extraction hemorrhage; tooth socket bleeding
L00 staphylococcal scalded skin; 葡萄球菌燙傷樣皮膚症候群; 葡萄球菌性燙傷樣皮膚症候群; SSSS; staphylococcal scalded skin syndrome
L01.00 傳染性膿痂疹
L01.01 non-bullous impetigo
L01.03 impetigo bullosa; 大疱性膿痂疹
L01.1 secondary impetigo; secondarily impetiginized eczema; impetiginized eczema; impetiginized dermatitis; secondary impetiginization
L02.91 abscess of skin; skin abscess; subcutaneous abscess; 皮下膿瘍
L02.92 癤; 癤腫; 癤病
L02.93 carbunculosis; 癰
L03.211 facial cellulitis
L03.213 preseptal cellulitis; periorbital cellulitis; 眼周蜂窩性組織炎; 眼眶周圍蜂窩性組織炎
L05.91 藏毛囊腫; pilonidal disease
L05.92 藏毛竇
L08.0 膿皮症; 深膿痂疹
L08.89 perianal streptococcal dermatitis; perianal streptococcal cellulitis; blastomycosis-like pyoderma; keratolysis plantare sulcatum; 窩狀角質鬆解症; keratoma plantare sulcatum; trichobacteriosis; 腋毛癬
L08.9 skin and soft tissue infection; secondary bacterial infection of skin; 皮膚感染; 皮膚及軟組織感染
L10.0 尋常型天疱瘡
L10.2 P. foliaceus; 落葉型天疱瘡
L10.4 Senear-Usher
L10.5 藥物引起的天疱瘡
L10.81 paraneoplastic autoimmune multiorgan syndrome; 副腫瘤性天疱瘡
L10.89 IgA pemphigus
L12.0 B. pemphigoid; 大疱性類天疱瘡
L12.2 linear IgA disease of childhood
L12.30 後天性表皮分解性水疱症
L13.1 SCPD; 角層下膿疱症; 角質層下膿皰症
L13.8 線狀IgA水疱性皮膚病; 線性IgA大疱性皮膚病
L13.9 autoimmune bullous disease; blistering disease; bullous dermatitis; 水疱性皮膚病
L20.82 flexural atopic dermatitis
L20.83 infantile atopic dermatitis
L20.84 intrinsic atopic dermatitis
L20.89 extrinsic atopic dermatitis
L20.9 atopy dermatitis
L21.0 cradle cap; 乳痂
L21.1 嬰兒脂漏性皮膚炎
L21.9 seb dermatitis; seb derm; seb. dermatitis
L22 Jacquet erosive diaper dermatitis
L23.0 chromate dermatitis; metal contact dermatitis
L23.1 adhesive tape contact dermatitis; tape allergy; 膠布過敏
L23.2 cosmetic allergic contact dermatitis
L23.5 rubber allergy contact dermatitis
L23.7 漆樹接觸性皮膚炎; 漆樹皮膚炎; lacquer dermatitis; Rhus dermatitis; 植物過敏性接觸皮膚炎
L24.0 detergent dermatitis; 清潔劑引起的刺激性皮膚炎
L24.5 cement dermatitis; 水泥皮膚炎
L24.89 paederus dermatitis; 隱翅蟲皮膚炎
L24.9 irritant hand dermatitis; hand irritant dermatitis; irritant hand eczema; irritant contact dermatitis of hand; 刺激性手部皮膚炎
L24.A1 lip licker's dermatitis; lip lick dermatitis; saliva dermatitis; 舔唇皮膚炎
L24.A2 incontinence associated dermatitis; 失禁性皮膚炎; incontinence-associated dermatitis; incontinence dermatitis
L24.B0 peristomal dermatitis
L25.0 cosmetic dermatitis; cosmetic contact dermatitis; 化妝品皮膚炎
L25.2 hair dye dermatitis; hair dye contact dermatitis; contact dermatitis due to hair dye; contact dermatitis due to dye; 染髮劑接觸性皮膚炎
L25.9 peristomal contact dermatitis; occupational contact dermatitis
L26 剝脫性皮膚炎; exfoliative dermatitis; pityriasis rubra Hebra
L27.0 exanthematous drug eruption; drug exanthem; dermatitis medicamentosa; MPDE; acute generalized exanthematous pustulosis; 急性全身性發疹性膿皰症; pustular drug eruption
L27.1 bullous fixed drug eruption; generalized bullous fixed drug eruption; GBFDE; HFSR; hand foot skin reaction; bullous FDE; 固定型藥疹
L27.2 food dermatitis; systemic contact dermatitis due to food
L28.1 Hyde prurigo nodularis
L28.2 癢疹; prurigo simplex; prurigo pigmentosa; 色素性癢疹
L29.2 外陰部癢
L29.3 genital itching; 肛門生殖器搔癢
L29.8 renal itch; uremic itch; uraemic itch; CKD-associated pruritus; 尿毒性搔癢; 尿毒搔癢; notalgia paresthetica; 感覺異常性背痛; aquagenic pruritus; cholestatic pruritus
L29.9 chronic pruritus of unknown origin; CPUO
L30.0 coin-shaped eczema; 錢幣型濕疹
L30.1 汗皰症; 汗疱症; vesicular hand eczema; acute palmoplantar eczema
L30.2 autoeczematization; 自體敏感性濕疹
L30.3 infected eczema; eczema with secondary infection; eczema with secondary bacterial infection; secondarily infected eczema; 濕疹合併感染
L30.4 擦疹; intertriginous dermatitis; 對磨疹
L30.5 P. alba; pityriasis simplex capitis
L30.8 postscabietic eczema; post-scabietic eczema; postscabetic eczema; 缺脂性濕疹; 乾燥性濕疹; asteatotic eczema; eczema craquele; juvenile plantar dermatosis; plantar dermatosis juvenile
L30.9 慢性濕疹; chronic eczema; ezcema; excema; eczma; exzema; chronic dermatitis; subacute dermatitis; chronic eczematous dermatitis; ear eczema; 耳部濕疹; photosensitive eczema; scrotal eczema; nipple eczema
L40.0 斑塊性乾癬
L40.1 pustular psoriasis of pregnancy; impetigo herpetiformis; von Zumbusch psoriasis; von Zumbusch pustular psoriasis; 皰疹樣膿痂疹
L40.2 acrodermatitis continua of Hallopeau; acropustulosis continua
L40.3 pustular bacterid; pustulotic palmoplantar psoriasis
L40.51 DIP psoriatic arthritis
L40.8 palmoplantar psoriasis; psoriatic erythroderma; 反轉性乾癬; 反向型乾癬; 紅皮型乾癬; 掌蹠乾癬; genital psoriasis; intertriginous psoriasis
L40.9 paradoxical psoriasis; TNF inhibitor induced psoriasis; 牛皮癬; 銀屑病
L41.0 febrile ulceronecrotic Mucha-Habermann disease; Mucha-Habermann; 急性苔癬痘瘡樣糠疹
L41.1 chronic pityriasis lichenoides; guttate parapsoriasis; 慢性苔癬樣糠疹
L41.3 digitate dermatosis; chronic superficial dermatitis; 小斑塊類乾癬
L41.4 大斑塊類乾癬; 大斑塊副乾癬
L41.5 parapsoriasis variegata
L41.9 副乾癬; parapsoriasis; 苔癬樣糠疹
L42 P. rosea; pityriasis rosae; inverse pityriasis rosea
L43.0 HLP; hypertrophic LP
L43.1 lichen planus pemphigoides
L43.2 苔蘚樣藥疹
L43.8 oral lichen planus; 口腔扁平苔癬; erosive oral lichen planus; active lichen planus; lichen planus pigmentosus; 色素性扁平苔癬; palmoplantar lichen planus; nail lichen planus; inverse lichen planus; OLP; erosive lichen planus; LPPig
L43.9 L. planus
L44.0 毛孔性紅色糠疹; 毛髮紅糠疹
L44.2 blaschkitis
L44.3 keratosis lichenoides chronica; Nekam disease
L44.4 papular acrodermatitis; papular acrodermatitis of childhood; papulovesicular acrolocated syndrome
L44.9 papulosquamous eruption; papulosquamous dermatosis; 丘疹鱗屑性疾病
L50.0 food-induced urticaria
L50.2 heat urticaria; localized heat urticaria
L50.3 symptomatic dermographism; urticaria factitia; 皮膚描紋症
L50.4 vibratory angioedema
L50.5 exercise-induced urticaria; exercise induced urticaria; 運動誘發蕁麻疹; 膽鹼型蕁麻疹
L50.8 autoimmune urticaria; delayed pressure urticaria; pressure urticaria; aquagenic urticaria; physical urticaria; chronic inducible urticaria; CIndU; inducible urticaria; 壓力性蕁麻疹; 物理性蕁麻疹
L51.1 史蒂芬強生症候群; 史帝文生氏強生症候群
L51.2 毒性表皮壞死溶解症; 毒性表皮溶解症
L51.3 SJS/TEN overlap; SJS-TEN overlap
L51.9 E. multiforme; 多型性紅斑
L52 E. nodosum
L53.3 erythema gyratum repens; figurate erythema; persistent figurate erythema
L53.8 肝掌; 掌紅斑
L55.0 solar erythema
L55.1 blistering sunburn
L56.0 phototoxic eruption; phototoxic reaction; phototoxic drug eruption; drug phototoxicity; phototoxic dermatitis due to drug; phototoxic drug reaction; phototoxicity due to drug
L56.1 photoallergic drug eruption; drug photoallergic reaction
L56.2 phytophotodermatitis; photocontact dermatitis; photo contact dermatitis; berloque dermatitis; photoallergic contact dermatitis; 植物日光性皮膚炎; phototoxic contact dermatitis
L56.4 hydroa vacciniforme; 種痘樣水疱病; polymorphous light eruption; 多形性光疹; juvenile spring eruption
L56.5 播散性表淺性光化性汗孔角化症; 播散性淺表性光化性汗孔角化症; disseminated superficial actinic porokeratosis
L56.8 日光過敏; photodermatitis; 光敏性皮膚炎; 光敏感皮膚炎; solar cheilitis; actinic cheilitis; 日光性唇炎; 光化性唇炎; photosensitivity dermatitis; photosensitive dermatitis; 日光性皮膚炎; sun allergy
L57.1 慢性光化性皮膚炎; 慢性日光性皮膚炎; persistent light reaction
L57.4 senile elastosis
L57.5 annular elastolytic giant cell granuloma; actinic granuloma
L57.8 日光性彈力組織變性; Favre-Racouchot syndrome; Favre-Racouchot disease; Favre-Racouchot; nodular elastosis with cysts and comedones; solar comedones
L58.0 acute radiation dermatitis; 急性放射性皮膚炎
L58.1 chronic radiation dermatitis
L58.9 放射性皮膚炎; 放射治療皮膚炎
L59.0 火激紅斑; 熱激性紅斑
L59.8 radiation fibrosis of skin
L60.1 甲剝離; 甲分離
L60.2 ram's horn nail; onychogryphosis; 鉤甲; 爪甲鉤彎; 甲肥厚
L60.3 dystrophic nail; median canaliform dystrophy; median nail dystrophy; median canaliform dystrophy of Heller; habit tic deformity; habit-tic nail deformity; 甲失養症; 二十甲營養不良; 匙狀甲; 脆甲症
L60.4 博氏線
L60.5 黃甲症候群
L60.8 pterygium inversum unguis; dorsal pterygium of nail; splinter hemorrhage of nail; splinter hemorrhage; pincer nail; pincer nails; melanonychia striata; nail pigmentation; Muehrcke lines; Terry's nails; Mees lines; pterygium of nail; dorsal pterygium; 白甲; 甲脫落; 線狀黑甲; 鉗狀甲; half-and-half nail; Lindsay's nails
L60.9 指甲疾病
L63.0 全禿
L63.1 全身性脫毛; 全身性脫髮; 普禿
L63.2 匐行性脫髮
L63.8 diffuse alopecia areata; acute diffuse and total alopecia; sisaipho; reticular alopecia areata
L63.9 斑禿
L64.9 女性雄性禿; 男性雄性禿; 雄性禿; MPHL; female pattern alopecia; pattern hair loss; 雄激素性禿髮; 女性型禿髮
L65.0 產後落髮; 產後掉髮; postpartum hair loss; postpartum telogen effluvium
L65.1 生長期掉髮
L65.2 黏蛋白性禿髮; 毛囊黏蛋白沉積症
L65.8 pressure alopecia; pressure-induced alopecia; chemotherapy-induced alopecia; 牽引性禿髮; 牽拉性脫髮
L65.9 落髮; 脫髮; 掉髮; hair loss; 禿髮; 非疤痕性禿髮; 非疤痕性落髮; nonscarring alopecia; non-scarring alopecia
L66.0 假性斑禿; Brocq pseudopelade
L66.1 毛髮扁平苔癬; 毛囊扁平苔癬
L66.2 禿髮性毛囊炎; 脫髮性毛囊炎; tufted folliculitis
L66.3 dissecting folliculitis; PCAS; 頭部膿腫性穿掘性毛囊周圍炎
L66.4 atrophoderma vermiculatum; ulerythema ophryogenes
L66.8 前額纖維化禿髮; 前額纖維性脫髮; central centrifugal scarring alopecia; fibrosing alopecia in a pattern distribution; FAPD; 中央離心性瘢痕性禿髮
L66.9 瘢痕性禿髮; 疤痕性掉髮
L67.0 bamboo hair; trichorrhexis invaginata; 結節性裂毛症
L67.1 canities; premature canities; gray hair; premature graying of hair; premature gray hair; 白髮; 少年白; 早發性白髮; canities praecox
L67.8 hair cast; hair casts; split ends; bubble hair; pili trianguli; 毛髮斷裂
L68.0 idiopathic hirsutism
L68.1 hypertrichosis lanuginosa acquisita
L68.2 局部多毛症
L68.9 多毛; hypertrichosis; 多毛症; excessive hair; 毛髮過多症
L70.0 comedones
L70.2 acne necrotica; 壞死性痤瘡
L70.3 tropical acne
L70.4 新生兒痤瘡
L70.5 excoriated acne; 人工痤瘡
L70.8 acneiform rash; steroid-induced acne; steroid acne; 類固醇痤瘡; acneiform drug eruption; steroid induced acne; drug-induced acne; acne cosmetica; chloracne; pomade acne; maskne
L70.9 成人痘; truncal acne; back acne
L71.0 periorificial dermatitis; periocular dermatitis; 口周皮膚炎
L71.1 酒糟鼻; 鼻瘤; 肥大性酒糟鼻
L71.8 granulomatous rosacea; steroid-induced rosacea; steroid induced rosacea; ocular rosacea; rosacea fulminans; pyoderma faciale
L71.9 酒渣性皮膚炎
L72.0 infected epidermal cyst; infected epidermoid cyst; milia en plaque; milial cyst; ruptured epidermal cyst; milium cyst; eruptive milia
L72.11 isthmus-catagen cyst
L72.12 tricholemmal cyst; proliferating trichilemmal cyst; proliferating pilar cyst; proliferating trichilemmal tumor
L72.2 steatocystoma simplex; 多發性皮脂囊瘤; 多發性脂囊瘤; 脂囊瘤
L72.3 infected sebaceous cyst; 皮脂囊腫
L72.8 eruptive vellus hair cysts; vellus hair cyst; EVHC; hybrid cyst; 發疹性毳毛囊腫
L72.9 皮膚囊腫
L73.0 acne keloidalis nuchae; folliculitis keloidalis nuchae; 頸部瘢痕疙瘩性痤瘡; 瘢痕性毛囊炎; 項部蟹足腫性痤瘡
L73.1 內生毛髮; 毛髮內生; 倒長毛; razor bumps; 假性鬚部毛囊炎
L73.2 HS flare; hx of HS; history of HS; known HS; severe HS; axillary HS; hydradenitis suppurativa; suppurative hidradenitis; hidradenitis axillaris; 反常性痤瘡; hidrosadenitis suppurativa
L73.8 嗜酸性毛囊炎; 嗜伊紅性膿疱性毛囊炎; eosinophilic folliculitis; eosinophilic pustular folliculitis; neutrophilic eccrine hidradenitis; palmoplantar eccrine hidradenitis; EPF; Ofuji disease; Ofuji's disease; HIV-associated eosinophilic folliculitis; sebaceous gland hyperplasia; 皮脂腺增生; 老年性皮脂腺增生; senile sebaceous gland hyperplasia
L73.9 頭皮毛囊炎; 細菌性毛囊炎; hot tub folliculitis; gram-negative folliculitis; bacterial folliculitis; staphylococcal folliculitis; pseudomonas folliculitis; sterile folliculitis
L74.0 熱疹; heat rash; prickly heat; 紅色粟粒疹
L74.1 sudamina; 晶形粟粒疹; 水晶汗疹
L74.3 miliaria pustulosa; neonatal miliaria; miliaria neonatorum; 新生兒汗疹
L74.4 無汗症; 少汗症; acquired idiopathic generalized anhidrosis; anhidrosis; Ross syndrome; AIGA
L74.510 腋窩多汗
L74.511 facial hyperhidrosis; craniofacial hyperhidrosis; 臉部多汗症
L74.513 足底多汗症; plantar hyperhidrosis
L74.519 palmoplantar hyperhidrosis; 掌蹠多汗症; 手足多汗症; focal hyperhidrosis; 局部多汗症
L75.0 axillary bromhidrosis; axillary osmidrosis
L75.2 福克斯-福代斯病; 福克斯福代斯病
L75.9 apocrine gland disorder; 頂漿腺疾病
L80 segmental vitiligo; vitiligo vulgaris; non-segmental vitiligo; NSV; acrofacial vitiligo; universal vitiligo; leukopathia; 節段型白斑
L81.0 發炎後色素沈著
L81.1 mask of pregnancy; dermal melasma
L81.3 cafe-au-lait macule; CALM; CALMs; CAL spots
L81.4 日光性小痣; 日光性雀斑樣痣; reticulated black solar lentigo; ink spot lentigo; ABNOM; acquired bilateral nevus of Ota-like macules; 後天性雙側太田母斑樣斑; 後天性真皮黑色素細胞增多症; lentigines; lentigo simplex; solar lentigines; senile lentigines; actinic lentigo; labial melanotic macule; penile melanotic macule; PUVA lentigines; 黑子; 單純性黑子; age spots; mucosal melanotic macule
L81.5 chemical leukoderma; 特發性點狀白斑; 特發性滴狀色素減少症; confetti leukoderma
L81.6 hypopigmentation; 色素減退; 無色素痣; 貧血痣; postinflammatory hypopigmentation; post-inflammatory hypopigmentation; progressive macular hypomelanosis; 發炎後色素脫失; 進行性斑狀色素減退症; hypomelanosis; laser-induced hypopigmentation
L81.7 gougerot blum; gougerot-blum; lichen aureus; purpura annularis telangiectodes of Majocchi; purpura annularis telangiectodes; progressive pigmented purpura; pigmented purpuric lichenoid dermatosis of Gougerot and Blum; eczematid-like purpura of Doucas and Kapetanakis; itching purpura; capillaritis; 金黃色苔癬; 金色苔癬
L81.8 dowling degos; dowling-degos; acropigmentation of Kitamura; reticulate acropigmentation of Kitamura; tattoo removal; tattoo; 刺青; hemosiderin pigmentation; idiopathic eruptive macular pigmentation; IEMP; argyria; drug-induced hyperpigmentation; minocycline-induced hyperpigmentation; minocycline pigmentation; chrysiasis; flagellate hyperpigmentation; bleomycin flagellate pigmentation; 紋身; 持久性色素異常性紅斑; 銀沉著症; 藥物性色素沉著; amalgam tattoo skin; dermatosis cenicienta
L81.9 dyschromia; skin discoloration; pigmentary disorder; 色素異常; 色素沉積異常; dark circles; 黑眼圈
K50.90 Crohn; Crohns
L82.1 seb keratosis; seb. keratosis; seb K; seb. K; Leser-Trélat sign; Leser-Trelat; dermatosis papulosa nigra; verruca senilis; Leser-Trelat sign; sign of Leser-Trelat; Leser-Trélat; 老年疣; 脂溢性角化症; 灰泥角化症; 黑色丘疹性皮膚病; melanoacanthoma
L83 gougerot carteaud; gougerot-carteaud; confluent and reticulated papillomatosis of Gougerot-Carteaud; confluent and reticulated papillomatosis; Gougerot-Carteaud syndrome; 融合性網狀乳頭瘤病; tripe palms; pseudoacanthosis nigricans
L84 calluses; callus; 胼胝; heloma molle; plantar callus; soft corn; tyloma; 腳底硬繭
L85.1 acquired palmoplantar keratoderma; 掌蹠角皮症
L85.2 punctate keratoderma; punctate palmoplantar keratoderma; 點狀掌蹠角化症
L85.3 皮膚乾燥症; xerosis cutis; asteatotic dermatitis; asteatosis; skin dryness
L85.8 其他表皮增厚; 毛髮角化症; keratosis pilaris rubra faciei; keratoacanthoma centrifugum marginatum; 皮角; hyperkeratosis lenticularis perstans; Flegel disease; Flegel's disease; circumscribed palmar hypokeratosis; 砷性角化症
L85.9 角化過度; 皮膚角化症
L87.0 kyrle; hyperkeratosis follicularis et parafollicularis in cutem penetrans; 柯耳氏病
L87.1 acquired reactive perforating collagenosis; ARPC; acquired reactive perforating dermatosis; 反應性穿孔性膠原病; 穿孔性膠原病; 反應性穿通性膠原病
L87.2 匐行性穿孔性彈力纖維病
L87.8 acquired perforating dermatosis; acquired perforating disorder; 後天性穿孔性皮膚病; perforating dermatosis
L88 bullous pyoderma gangrenosum
L89.90 壓力性損傷; 壓力性潰瘍; pressure injury; 壓瘡; 褥瘡
L90.0 lichen sclerosis; LSEA; white spot disease; extragenital lichen sclerosus; 硬化性苔癬; 白點病
L90.5 facial scar; facial scars; atrophic acne scars; atrophic acne scar; acne scars; acne scar; 痘疤; 青春痘疤; surgical scar; scar contracture; depressed scar; ice pick scar; 凹疤; burn scar; scar of burn; laceration scar; traumatic scar; post-traumatic scar; 燙傷疤痕; 燒傷疤痕; 外傷疤痕
L90.6 striae distensae; striae gravidarum; linea atrophica; 皮膚擴張紋; steroid-induced striae
L90.8 mid-dermal elastolysis; anetoderma; 斑狀萎縮; steroid atrophy; steroid-induced skin atrophy; 類固醇皮膚萎縮; NSF
L90.9 皮膚萎縮
M05.9 血清陽性類風濕性關節炎; 血清陽性類風濕關節炎; 血清反應陽性類風濕性關節炎
M06.00 血清陰性類風濕性關節炎; 血清陰性類風濕關節炎
M08.3 polyarticular JIA; polyarticular juvenile idiopathic arthritis
M08.40 oligoarticular JIA; oligoarticular juvenile idiopathic arthritis; pauciarticular JIA; oligo JIA
M20.5X9 claw toe; claw toes; 爪狀趾
M21.069 X型腿; 膝外翻
M21.169 O型腿; 膝內翻
M21.70 長短腳; 下肢不等長
M22.40 髕骨軟化症
M23.40 loose body knee; loose body in knee; knee loose body
M25.373 chronic ankle instability; ankle instability; lateral ankle instability; chronic lateral ankle instability; 踝關節不穩定
M25.50 polyarthralgia; 多關節痛
M26.19 mandibular retrognathia; mandibular retrognathism; retrognathia; 下顎後縮
M26.32 midline diastema; diastema of teeth; excessive spacing of teeth; 牙縫過大
M26.649 TMJ osteoarthritis; TMJ arthritis; TMJ OA; osteoarthritis of TMJ
M27.59 endodontic failure
M27.69 dental implant failure
M27.8 buccal exostosis; exostosis buccal; exostosis of jaw
M35.01 乾燥症合併乾眼; 乾燥症合併乾眼症; 修格蘭氏症候群合併乾眼症
M79.673 足跟痛; 腳跟痛
M92.70 Freiberg disease; Freiberg's disease; Freiberg infraction
M93.269 OCD medial femoral condyle; osteochondritis dissecans of knee
M93.279 osteochondral lesion of talus; OLT; osteochondritis dissecans of talus
M95.0 deviated nose; 歪鼻; 鼻樑歪斜
N04.0 MCNS; minimal change nephrotic syndrome; minimal change disease
N64.53 nipple retraction; 乳頭凹陷
N64.59 inverted nipple; nipple inversion; inversion of nipple; inverted nipples; 乳頭內陷
P35.1 congenital CMV; congenital CMV infection; CMV infection congenital
P59.9 prolonged jaundice; prolonged neonatal jaundice; 黃疸延長
P94.2 congenital hypotonia
Q21.20 AVSD; atrioventricular septal defect
Q22.1 valvular pulmonary stenosis; pulmonary stenosis valvular; congenital pulmonary valve stenosis; pulmonary valve stenosis congenital
Q25.6 peripheral pulmonary stenosis; peripheral PS
Q27.30 AV malformation; arteriovenous malformation of limb
Q38.2 大舌; 巨舌症
Q65.2 先天性髖關節脫位
Q69.1 duplicated thumb; thumb duplication; bifid thumb; thumb polydactyly; 拇指多指
R04.0 鼻血
R10.83 infant colic; infantile colic; baby colic; 嬰兒腸絞痛; 腸絞痛
R26.81 gait instability; unsteady gait; 步態不穩
N60.29 sclerosing adenosis; sclerosing adenosis of breast; 硬化性腺病
I83.819 varicose veins with pain
R29.4 hip click; clicking hip
R29.898 growing pain; growing pains; 生長痛
R43.9 taste disturbance; 味覺異常
R59.0 localized lymphadenopathy; axillary lymphadenopathy; cervical lymphadenopathy; neck lymphadenopathy; inguinal lymphadenopathy; 腋下淋巴結腫大; 頸部淋巴結腫大; 腹股溝淋巴結腫大; 鼠蹊淋巴結腫大; reactive lymphadenopathy neck; reactive cervical lymphadenopathy
R59.9 enlarged lymph node; enlarged lymph nodes; 淋巴結腫大
R63.0 厭食
R79.89 abnormal liver function; abnormal liver function test; abnormal LFT; abnormal LFTs; elevated LFT
R80.2 orthostatic proteinuria; postural proteinuria; 直立性蛋白尿
T81.31XA wound dehiscence after excision; surgical wound dehiscence; operation wound dehiscence; 手術傷口裂開; 術後傷口裂開
L91.0 hypertrophic burn scar; 耳垂蟹足腫; ear keloid; earlobe keloid; spontaneous keloid; sternal keloid; 瘢痕疙瘩; 肥大性疤痕; 增生性瘢痕
L91.8 fibroepithelial polyp; cutaneous tag; 皮膚贅生物; 纖維上皮息肉
L92.0 GGA; subcutaneous granuloma annulare; 環形肉芽腫
L92.1 脂質漸進性壞死
L92.2 面部肉芽腫
L92.3 異物肉芽腫; foreign body granuloma of skin; filler granuloma; foreign body reaction of skin; 填充物肉芽腫; 皮膚異物肉芽腫; silicone granuloma; hyaluronic acid filler granuloma; foreign body reaction
L92.8 metastatic Crohn disease of skin; metastatic Crohn disease
L92.9 granuloma gluteale infantum
L93.0 chronic cutaneous lupus erythematosus; cutaneous lupus erythematosus; CLE; CCLE; 皮膚型紅斑性狼瘡; hypertrophic DLE
L93.1 subacute cutaneous LE; subacute cutaneous lupus; subacute cutaneous lupus erythematosus; subacute LE; 亞急性皮膚型紅斑性狼瘡
L93.2 LE profundus; lupus erythematosus profundus; acute cutaneous lupus erythematosus; lupus panniculitis; lupus profundus; lupus tumidus; tumid lupus; tumid LE; LE tumidus; chilblain lupus erythematosus; 狼瘡性脂膜炎; 深在性紅斑性狼瘡
L94.0 guttate morphea; bullous morphea; 限局性硬皮症; 局部性硬皮症; 硬斑病; morphea profunda; 局限性硬皮病
L94.1 en coup de sabre; linear morphea; morphea en coup de sabre; scleroderma en coup de sabre; 線狀硬皮症; 線性硬皮症; 刀砍狀硬皮症; 刀傷型硬皮症; linear morphoea
L94.2 皮膚鈣化症; scrotal calcinosis; idiopathic scrotal calcinosis; subepidermal calcified nodule; dystrophic calcinosis cutis; 陰囊鈣化; 皮膚鈣沉著症; 鈣質沉著症; cutaneous calcification
L94.3 指端硬化; 肢端硬化
L94.4 Gottron丘疹; Gottron papules
L94.5 PVA
L94.6 pseudoainhum
L95.0 PPURPLE; segmental hyalinizing vasculitis; 網狀青斑血管炎; 青斑樣血管病變; 白色萎縮; livedo vasculopathy; livedo vasculitis
L95.8 皮膚型結節性多動脈炎; cutaneous polyarteritis nodosa; cPAN; lymphocytic thrombophilic arteritis; small vessel vasculitis of skin; CSVV
L97.409 足跟潰瘍; heel ulcer
L97.509 neuropathic ulcer of foot; foot ulcer; toe ulcer; malum perforans pedis; 足部潰瘍; plantar ulcer; 足底潰瘍; malum perforans; mal perforans; ulcer of foot; ulcer of left foot; ulcer of right foot; ulcer over foot; ulcer over left foot; ulcer over right foot
L97.909 leg ulcer; chronic leg ulcer; 腿部潰瘍; 下肢潰瘍; 小腿潰瘍; ulcer of leg; ulcer of left leg; ulcer of right leg; ulcer over leg; ulcer over left leg; ulcer over right leg
L98.0 lobular capillary hemangioma; granuloma pyogenicum; pregnancy tumor of skin; 血管性肉芽腫; botryomycosis; 葡萄狀菌病
L98.1 neurotic excoriation; neurotic excoriations; factitious dermatitis; 人工皮膚炎; 自為性皮膚炎
L98.2 neutrophilic dermatosis of dorsal hands; 史威特氏症候群; histiocytoid Sweet syndrome; neutrophilic dermatosis
L98.3 嗜伊紅性蜂窩組織炎; 嗜酸性蜂窩性組織炎
L98.499 tropical ulcer; 慢性潰瘍; skin ulcer; 皮膚潰瘍; 潰瘍
L98.5 REM syndrome; cutaneous focal mucinosis; reticular erythematous mucinosis; plaque-like cutaneous mucinosis; 皮膚黏液沉積症; 丘疹性黏液沉積症; self-healing juvenile cutaneous mucinosis
L98.6 Jessner lymphocytic infiltrate; Jessner; lymphocytic infiltration of skin; lymphocytic infiltrate of Jessner; Jessner's lymphocytic infiltrate
L98.7 excessive skin after weight loss; 腹部皮膚鬆弛; abdominal skin laxity; redundant abdominal skin
L98.8 皮膚淋巴球瘤; cutaneous lymphoid hyperplasia; erosive pustular dermatosis of the scalp
M00.9 敗血性關節炎; 化膿性關節炎; septic arthritis; septic knee; septic hip
M02.30 萊特氏症候群; Reiter; Reiter's syndrome; Reiter syndrome; Reiter's disease; keratoderma blennorrhagicum
M02.9 反應性關節炎; reactive arthritis
M04.1 FMF
M04.2 muckle wells; muckle-wells; CAPS; NOMID
M04.8 PAPA syndrome; pyogenic sterile arthritis PG acne; PASH syndrome; pyogenic arthritis, pyoderma gangrenosum, and acne syndrome; DIRA; PFAPA; PFAPA syndrome
M04.9 自體發炎症候群
M05.00 felty
M06.1 adult Still's; adult Still; adult onset Still's; AOSD; 成人史迪爾氏症; 成人型史迪爾氏病
M06.4 inflammatory polyarthritis
M08.00 幼年性類風濕性關節炎; juvenile rheumatoid arthritis; JRA
M08.20 Still's disease juvenile; systemic juvenile idiopathic arthritis; systemic JIA; juvenile Still disease; systemic onset JIA; sJIA
M08.90 juvenile idiopathic arthritis; juvenile arthritis; JIA; 幼年特發性關節炎
M10.9 痛風性關節炎; gouty arthritis; gout; 痛風; gouty attack; acute gouty attack; gout attack; acute gout attack; gout flare; acute gout flare; acute gout; 痛風發作; 急性痛風
M11.20 假性痛風; pseudogout
M16.9 髖關節退化性關節炎; hip OA
M1A.9XX1 chronic gout with tophus; tophaceous gout; 痛風石; chronic tophaceous gout; tophus
M25.70 骨刺
M26.609 TMJ disorder; 顳顎關節障礙
M30.0 結節性多動脈炎; 結節性多發性動脈炎
M30.1 Churg-Strauss; 嗜酸性肉芽腫併多發性血管炎
M30.3 川崎症; Kawasaki disease
M31.0 hypersensitivity angitis; 白血球碎裂性血管炎; 白血球破裂性血管炎; 白血球破碎性血管炎; LCV; leukocytoclastic vasculitis; cutaneous leukocytoclastic vasculitis
M31.30 肉芽腫併多發性血管炎; 華格納肉芽腫
M31.4 takayasu
M31.7 顯微性多發性血管炎
M32.14 SLE with lupus nephritis; lupus nephritis; 狼瘡腎炎; 狼瘡性腎炎; SLE with nephritis; lupus GN
M32.9 bullous SLE; 系統性紅斑狼瘡
R62.52 矮小; 身材矮小
M33.00 JDM; 幼年型皮肌炎
M33.13 amyopathic DM; amyopathic dermatomyositis; CADM; clinically amyopathic dermatomyositis; 無肌病性皮肌炎; dermatomyositis sine myositis
M34.1 CREST; limited cutaneous systemic sclerosis CREST
M34.89 硬腫症
M34.9 dcSSc; 系統性硬化症
M35.00 修格連氏症候群; pSS; primary Sjogren syndrome
M35.1 混合性結締組織病; overlap syndrome of connective tissue; overlap syndrome
M35.2 白塞氏病
M35.3 風濕性多發性肌痛症; polymyalgia rheumatica
M35.4 嗜酸性筋膜炎; 嗜伊紅性筋膜炎
M35.6 復發性脂膜炎
M35.9 connective tissue disease; 結締組織病
M05.20 RA with vasculitis; RA with rheumatoid vasculitis; rheumatoid arthritis with vasculitis; rheumatoid arthritis with rheumatoid vasculitis
M45.A0 nr-axSpA; non-radiographic axial spondyloarthritis; nonradiographic axial spondyloarthritis
M47.12 cervical spondylotic myelopathy; cervical spondylosis with myelopathy
M48.061 lumbar stenosis; 腰椎管狹窄; lumbar spinal stenosis
M48.50XA 壓迫性骨折; compression fracture; vertebral compression fracture; compression fracture of spine; 脊椎壓迫性骨折
M50.20 cervical disc herniation; cervical HIVD; 頸椎間盤突出
M76.30 ITB syndrome; iliotibial band syndrome; iliotibial band friction syndrome
Q68.0 congenital muscular torticollis; congenital torticollis; 先天性斜頸
I67.1 unruptured cerebral aneurysm; unruptured intracranial aneurysm; unruptured aneurysm; 未破裂腦動脈瘤
T81.49XA surgical wound infection; postoperative wound infection; post-op wound infection; op wound infection; 術後傷口感染; 手術傷口感染
T81.41XA superficial surgical wound infection; superficial SSI; superficial incisional SSI; surgical wound infection, superficial
Z00.129 兒童健檢; 健兒門診; 兒童健康檢查; well baby visit
Z20.1 TB contact; TB exposure; contact with TB; exposure to TB; TB contact history; 結核接觸者; 結核病接觸者
Z20.3 rabies exposure; exposure to rabies; 狂犬病暴露
Z20.5 HBV exposure; exposure to hepatitis B; hepatitis B exposure
Z46.3 adjustment of denture
Z46.4 adjustment of orthodontic device
Z71.84 travel clinic; pre-travel consultation; pre-travel counseling; pretravel consultation; 旅遊門診; 旅遊醫學諮詢
Z90.10 acquired absence of breast; absent breast post mastectomy
Z91.011 CMPA; cow milk protein allergy; milk protein allergy; 牛奶蛋白過敏
Z91.012 egg allergy; egg white allergy; 蛋過敏
Z96.5 dental implant status
Z98.2 s/p VP shunt; s/p V-P shunt; VP shunt in place
I61.0 thalamic hemorrhage; thalamic ICH; basal ganglia hemorrhage; basal ganglia ICH; putaminal hemorrhage; putaminal ICH; putamen hemorrhage; thalamus hemorrhage; 視丘出血; 基底核出血
I61.1 lobar ICH; lobar hemorrhage; lobar intracerebral hemorrhage
I61.3 pontine hemorrhage; pontine ICH; brainstem ICH; brain stem hemorrhage; 橋腦出血; 腦幹出血
I61.4 cerebellar hemorrhage; cerebellar ICH; 小腦出血
G90.50 CRPS type I; CRPS type 1; CRPS I; complex regional pain syndrome type I; RSD of limb
M48.8X9 OPLL; ossification of posterior longitudinal ligament; ossification of the posterior longitudinal ligament; 後縱韌帶骨化症; 後縱韌帶鈣化
M75.80 supraspinatus tendinitis; supraspinatus tendinopathy; supraspinatus tendinosis; rotator cuff tendinitis; rotator cuff tendinopathy; rotator cuff tendinosis; shoulder tendinitis; 旋轉肌腱炎; 棘上肌肌腱炎; 肩部肌腱炎
M65.319 trigger thumb; 拇指扳機指; 拇指板機指
F80.0 articulation disorder; speech articulation disorder; phonological disorder; 構音異常; 構音障礙兒童
G06.1 spinal epidural abscess; spinal abscess; intraspinal abscess; 脊椎硬膜外膿瘍
M46.1 sacroiliitis; SI joint arthritis; 薦髂關節炎
M53.3 SI joint pain; sacroiliac joint pain; coccygodynia; SI joint dysfunction; sacroiliac joint dysfunction; 尾骨痛; 薦髂關節痛
M46.40 discitis; spondylodiscitis; spondylodiskitis; 椎間盤炎
M46.20 vertebral osteomyelitis; osteomyelitis of vertebra; spinal osteomyelitis; 脊椎骨髓炎
M51.36 degenerative disc disease; lumbar DDD; lumbar degenerative disc disease; disc degeneration
M51.26 bulging disc; disc bulging; lumbar disc bulging; disc protrusion; disc herniation; herniated disc
M23.90 internal derangement of knee; knee internal derangement; internal derangement
M70.50 pes anserine bursitis; pes anserinus bursitis; anserine bursitis; 鵝足滑囊炎
M70.60 greater trochanteric bursitis; greater trochanteric pain syndrome
M75.20 biceps tendinitis; biceps tendonitis; long head of biceps tendinitis; LHBT tendinitis; 二頭肌肌腱炎
M76.60 Achilles tendinopathy; Achilles tendinosis; Achilles tendonitis
M77.8 wrist tendinitis; elbow tendinitis; forearm tendinitis; wrist tendonitis; 手腕肌腱炎; 手肘肌腱炎
M92.60 Haglund deformity; Haglund's deformity; Haglund disease; Haglund's disease; Sever's disease; Sever disease; calcaneal apophysitis; Kohler disease; Köhler disease; Köhler's disease; Kohler's disease
M21.40 flatfoot; flat foot; flatfeet; flat feet; flexible flatfoot; pes planus; 扁平足; flexible flatfeet; flexible flat feet; flexible flat foot
Q66.00 clubfoot; club foot; congenital clubfoot; talipes equinovarus; CTEV; 馬蹄內翻足
Q65.89 DDH; developmental dysplasia of hip; developmental dysplasia of the hip; 髖關節發育不良; hip dysplasia; femoral anteversion; increased femoral anteversion; excessive femoral anteversion
M62.50 muscle atrophy; muscle wasting; disuse atrophy; disuse muscle atrophy; 肌肉萎縮
M61.50 heterotopic ossification; 異位性骨化
M54.6 thoracic back pain; upper back pain; thoracic spine pain
M65.849 flexor tenosynovitis of hand; hand tenosynovitis
D32.1 spinal meningioma; meningioma of spine
D44.4 craniopharyngioma; 顱咽管瘤
C79.49 leptomeningeal metastasis; leptomeningeal metastases; leptomeningeal carcinomatosis; leptomeningeal seeding; spinal cord metastasis
D49.6 cerebellar tumor; intracranial tumor; brain stem tumor; 腦腫瘤
D18.02 cerebral cavernoma; cerebral cavernous malformation; brain cavernoma; intracranial cavernoma; cerebral cavernous hemangioma
I67.1 unruptured ICA aneurysm; unruptured MCA aneurysm; unruptured brain aneurysm; unruptured A-com aneurysm; unruptured P-com aneurysm; incidental cerebral aneurysm
I65.29 ICA stenosis; ICA occlusion; carotid artery stenosis; carotid stenosis
I65.09 vertebral artery stenosis; vertebral artery occlusion
I66.9 MCA stenosis; ACA stenosis; PCA stenosis; intracranial stenosis; intracranial artery stenosis; intracranial arterial stenosis; MCA occlusion
I67.2 intracranial atherosclerosis; cerebral atherosclerosis; ICAD; 腦動脈硬化
I61.9 spontaneous ICH; hypertensive ICH; nontraumatic ICH
I63.50 large artery infarct; large artery atherosclerosis infarct
G40.919 drug-resistant epilepsy; intractable epilepsy; refractory epilepsy; 頑固性癲癇
G96.00 CSF leakage; CSF leak; cerebrospinal fluid leak; cerebrospinal fluid leakage; 腦脊髓液滲漏
G82.50 tetraparesis; quadriparesis; 四肢癱瘓
G54.6 phantom limb pain; phantom pain; 幻肢痛
F80.9 language delay; delayed language development; 語言發展遲緩
F10.231 alcohol withdrawal delirium; delirium tremens; alcohol withdrawal with delirium; 酒精戒斷性譫妄
J44.1 COPD with AE; COPD with acute exacerbation; COPD AE; AECOPD; COPD in acute exacerbation; 慢性阻塞性肺病急性發作
I71.010 aortic dissection, type A; type A aortic dissection; aortic dissection type A; Stanford type A aortic dissection
I71.012 aortic dissection, type B; type B aortic dissection; aortic dissection type B; Stanford type B aortic dissection
T07.XXXA multiple trauma; polytrauma; major trauma; 多重外傷; 多發性外傷
K40.30 incarcerated inguinal hernia; incarcerated IH; 嵌頓性腹股溝疝氣
T78.40XA allergic reaction; allergy, unspecified; 過敏反應
M75.100 rotator cuff full thickness tear; full thickness rotator cuff tear; partial thickness rotator cuff tear; rotator cuff partial thickness tear; supraspinatus tear; supraspinatus tendon tear; 肩旋轉袖破裂; 旋轉肌袖破裂; 旋轉肌破裂; 旋轉肌斷裂; 肩旋轉肌袖破裂
M46.26 lumbar vertebral osteomyelitis
M51.24 thoracic HIVD; thoracic disc herniation; T-spine HIVD
Q07.00 Arnold-Chiari malformation; Chiari malformation type II
M24.50 joint contracture; flexion contracture; knee flexion contracture; knee contracture; elbow contracture; hip flexion contracture; 關節攣縮
M17.9 DJD of knee; knee DJD; DJD knee; degenerative joint disease of knee; degenerative OA of knee; degenerative osteoarthritis of knee
M41.50 degenerative scoliosis; degenerative lumbar scoliosis; 退化性脊椎側彎
M93.20 OCD of knee; OCD knee; osteochondritis dissecans; 剝離性骨軟骨炎
M93.003 SCFE; slipped capital femoral epiphysis; 股骨頭骨骺滑脫
Q66.89 talipes; 杵狀足
M54.2 頸部疼痛; 脖子痛
M43.16 腰椎滑脫
M43.10 脊椎滑脫; degenerative spondylolisthesis; isthmic spondylolisthesis
M47.816 腰椎退化; 腰椎退化性關節炎
M47.812 頸椎退化; 頸椎退化性關節炎
M40.209 駝背; kyphosis
F88 全面性發展遲緩; global developmental delay
I63.9 缺血性腦中風; 缺血性腦梗塞
M87.059 股骨頭缺血性壞死; 股骨頭壞死
M65.30 扳機指
G97.1 post-dural puncture headache; postdural puncture headache; PDPH; post-LP headache; post lumbar puncture headache; spinal headache
G57.30 peroneal neuropathy; peroneal nerve palsy; peroneal palsy; common peroneal neuropathy; 腓神經麻痺; 腓神經病變
I60.9 spontaneous SAH; nontraumatic SAH; non-traumatic SAH; aneurysmal SAH; 自發性蜘蛛網膜下腔出血
I62.00 spontaneous SDH; nontraumatic SDH; non-traumatic SDH
I62.03 nontraumatic chronic SDH; spontaneous chronic SDH; non-traumatic chronic SDH
I82.409 femoral DVT; popliteal DVT; femoral vein DVT; popliteal vein DVT; iliac vein DVT; proximal DVT; 下肢深部靜脈栓塞
M96.1 postlaminectomy syndrome; post laminectomy syndrome; 椎板切除術後症候群
M18.9 CMC OA; thumb CMC OA; thumb CMC joint OA; CMC joint OA; first CMC OA; 1st CMC OA; thumb base OA; CMC joint arthritis; basal joint arthritis
I60.9 aneurysmal SAH; aneurysmal subarachnoid hemorrhage
I63.9 MCA infarction; MCA infarct; PCA infarction; PCA infarct; ACA infarction; ACA infarct; MCA stroke
D35.2 pituitary macroadenoma; 腦下垂體腺瘤
F80.1 expressive language delay; expressive language disorder
M51.26 HIVD; lumbar disc herniation; lumbar HIVD; 腰椎間盤突出
M51.36 lumbar disc degeneration; degenerative disc disease lumbar
M65.30 trigger finger; 板機指
M65.4 媽媽手; 狄奎凡氏症; de Quervain
M67.40 digital mucous cyst; digital mucoid cyst; myxoid cyst; 指端黏液囊腫
M72.0 掌筋膜攣縮症
M72.2 plantar fasciitis; plantar fascitis; 足底纖維瘤病
M72.4 結節性筋膜炎
M72.6 necrotizing fasciitis; 壞死性筋膜炎; nec fasc
M79.3 脂膜炎; nonsuppurative panniculitis; non-suppurative panniculitis; lobular panniculitis; septal panniculitis; sclerosing panniculitis
M80.00XA 骨質疏鬆性骨折; osteoporotic fracture; osteoporosis with pathological fracture
M81.8 steroid-induced osteoporosis; steroid induced osteoporosis; glucocorticoid-induced osteoporosis; drug-induced osteoporosis
M85.80 骨質缺乏; osteopenia
M86.30 pustulotic arthro-osteitis
M87.059 AVN of femoral head; avascular necrosis of hip; avascular necrosis of femoral head; osteonecrosis of femoral head
M91.10 calve perthes; calve-perthes; legg perthes; legg-perthes; legg calve perthes; legg-calve-perthes
M94.1 復發性多軟骨炎
N02.8 A型免疫球蛋白腎病變; IgA nephropathy; IgAN
N13.30 水腎; hydronephrosis
N13.70 vesicoureteral reflux; VUR; 膀胱輸尿管逆流
N18.2 慢性腎臟病第二期; chronic kidney disease stage 2
N18.30 慢性腎臟病第三期; chronic kidney disease stage 3
N18.4 慢性腎臟病第四期; chronic kidney disease stage 4; 慢性腎衰竭第4期; 慢性腎衰竭第四期
N18.5 慢性腎臟病第五期; chronic kidney disease stage 5; 慢性腎衰竭第5期; 慢性腎衰竭第五期
N18.6 末期腎臟病; ESKD; 末期腎病
N18.9 慢性腎病; CRF; CRI; 慢性腎衰竭
N20.1 UVJ stone; UPJ stone; ureteral stone; ureter stone; 輸尿管結石
N20.2 renal stone with ureteral stone
N20.9 尿路結石; urolithiasis
N25.81 renal hyperparathyroidism; secondary hyperparathyroidism of renal origin
N28.9 腎功能不全; renal insufficiency
N32.0 bladder outlet obstruction
N40.0 良性前列腺增生
N40.1 BPH with urinary retention; BPH with lower urinary tract symptoms; BPH with urinary obstruction; BPH with LUTS
N45.3 副睪睪丸炎; epididymo-orchitis
N47.8 包皮過長; redundant prepuce
N48.0 乾燥性閉塞性龜頭炎
N48.1 Zoon's balanitis; Zoon balanitis; plasma cell balanitis; 漿細胞性龜頭炎; balanitis circinata; circinate balanitis; balanitis circumscripta plasmacellularis
N48.5 penile ulcer
N48.6 peyronie
N48.89 pearly penile papules; pearly penile papule; PPP of penis; 珍珠狀陰莖丘疹; 珍珠樣陰莖丘疹
N49.3 福耳尼埃氏壞疽
N50.89 scrotal ulcer; 陰囊潰瘍
N52.9 erectile dysfunction; impotence; 勃起功能障礙
N76.0 bacterial vaginosis; vaginitis; 陰道炎
N76.2 vulvar dermatitis; 外陰炎; plasma cell vulvitis
N76.6 vulvar ulcer; Lipschutz ulcer; acute vulvar ulcer; 外陰潰瘍
N80.03 adenomyosis; 子宮腺肌症
N80.109 巧克力囊腫; 子宮內膜異位瘤; ovarian endometrioma; endometrioma; chocolate cyst
N80.9 endometriosis
N81.9 骨盆器官脫垂; pelvic organ prolapse
N83.8 allen masters; allen-masters
N85.6 asherman
N90.4 vulvar lichen sclerosus; kraurosis vulvae; VLS; 外陰硬化性苔癬
N90.7 vulvar epidermal cyst; epidermal cyst of vulva
N91.2 無月經; amenorrhea
N92.0 menorrhagia; heavy menstrual bleeding; 月經過多
N92.6 irregular menses; 月經不規則
N94.819 外陰疼痛
N95.1 menopausal syndrome; climacteric syndrome; 更年期症候群; menopause syndrome
N95.2 萎縮性陰道炎; atrophic vaginitis
O03.9 自然流產; spontaneous abortion
O10.919 pregnancy with chronic hypertension; chronic hypertension in pregnancy
O13.9 妊娠高血壓; pregnancy-induced hypertension; gestational hypertension
O21.9 孕吐; vomiting of pregnancy; nausea and vomiting of pregnancy; nausea and vomiting in pregnancy; morning sickness
O24.119 pregnancy with type 2 DM; type 2 DM in pregnancy; pregnancy with DM
O24.419 GDM; gestational diabetes; 妊娠糖尿病
O26.619 obstetric cholestasis; cholestasis of pregnancy; 妊娠肝內膽汁鬱積
O26.86 妊娠搔癢性蕁麻疹樣丘疹及斑塊
O26.899 pruritus of pregnancy; pruritus gravidarum
O91.22 postpartum mastitis
O99.019 anemia in pregnancy; anemia complicating pregnancy
P83.0 新生兒硬腫症
P83.1 erythema toxicum neonatorum; ETN; neonatal toxic erythema; erythema toxicum
P83.88 transient neonatal pustular melanosis; subcutaneous fat necrosis of newborn; subQ fat necrosis of newborn; subcutaneous fat necrosis of the newborn; neonatal lupus erythematosus; 新生兒紅斑性狼瘡
Q07.8 marcus gunn; marcus-gunn
Q17.0 副耳; 副耳珠
Q18.0 branchial cleft fistula; 鰓裂瘻管
Q18.1 preauricular pit
Q21.3 tetralogy of Fallot
Q27.9 動靜脈畸形; arteriovenous malformation; vascular malformation; 血管畸形; 靜脈畸形
Q32.4 mounier kuhn; mounier-kuhn
Q36.9 唇裂; cleft lip; 兔唇
Q37.9 唇顎裂; cleft lip and palate
Q38.0 congenital lip pits
Q38.6 Fordyce granules; ectopic sebaceous glands of lip; 福代斯斑
Q43.1 先天性巨結腸症; Hirschsprung disease
Q44.7 alagille
Q61.02 multiple renal cysts congenital
Q61.2 ADPKD; autosomal dominant polycystic kidney disease
Q65.89 developmental dysplasia of the hip
Q74.3 guerin stern; guerin-stern
Q75.1 crouzon
Q75.4 treacher collins; treacher-collins
Q78.0 adair dighton; adair-dighton
Q78.1 mccune albright; mccune-albright
Q78.3 camurati engelmann; camurati-engelmann
Q78.5 bakwin krida; bakwin-krida
Q78.8 caffey
Q79.60 ehlers danlos; ehlers-danlos
Q80.0 尋常性魚鱗病
Q80.1 X性聯魚鱗癬; 性聯遺傳型魚鱗癬
Q80.2 火棉膠嬰兒; 膠膜兒
Q80.4 斑色魚鱗癬; 丑角樣魚鱗癬
Q81.0 EB simplex; EBS; 單純性表皮分解性水皰症; 單純型表皮分解性水疱症; Dowling-Meara epidermolysis bullosa simplex
Q81.1 Herlitz junctional epidermolysis bullosa
Q81.2 dystrophic EB; dystrophic epidermolysis bullosa; 失養型表皮分解性水疱症
Q81.8 Kindler syndrome
Q81.9 congenital epidermolysis bullosa; 表皮分解性水疱症; 先天性表皮分解性水疱症; 遺傳性表皮分解性水疱症
Q82.1 著色性乾皮症
Q82.3 Bloch-Sulzberger; 色素失禁症
Q82.4 Christ-Siemens-Touraine syndrome; 外胚層發育不良
Q82.5 火焰痣; 焰色痣; nevus flammeus; 酒色斑; 皮脂腺母斑; slate gray nevus; nevus simplex; salmon patch; 鮭魚斑; linear epidermal nevus; 疣狀表皮痣; nevus sebaceus; nevus sebaceus of Jadassohn; organoid nevus; 面皰痣
Q82.8 rothmund thomson; rothmund-thomson; vohwinkel; hereditary PPK; hereditary palmoplantar keratoderma; inherited PPK; 汗孔角化症; porokeratosis; dyskeratosis follicularis; disseminated superficial porokeratosis; 家族性良性天疱瘡; 家族性良性慢性天疱瘡; 達里爾氏病; 慢性家族性良性天疱瘡; acrokeratosis verruciformis; dyskeratosis congenita; linear porokeratosis; keratosis pilaris rubra; familial skin tags; 遺傳性掌蹠角化症; 皮膚鬆弛症; Dowling-Degos disease; 遺傳性對側性色素異常症; reticulate acropigmentation of Dohi; erythrokeratodermia variabilis; 先天性毛細血管擴張性大理石樣皮膚
Q83.1 axillary accessory breast
Q83.3 polythelia; 多乳頭
Q84.0 congenital triangular alopecia; temporal triangular alopecia
Q84.1 wooly hair nevus; woolly hair nevus; loose anagen syndrome; loose anagen hair syndrome; 捲髮症
Q84.3 congenital anonychia
Q84.5 pachyonychia congenita; 先天性厚甲症
Q84.8 先天性皮膚發育不全; 先天性皮膚缺損
Q85.01 NF-1; NF1
Q85.81 Cowden syndrome; Cowden disease; Cowden's disease
Q85.83 von hippel lindau; von-hippel-lindau
Q85.89 peutz jeghers; peutz-jeghers; sturge weber; sturge-weber
Q87.0 freeman sheldon; freeman-sheldon; gorlin chaudry moss; gorlin-chaudry-moss; hallerman streiff; hallerman-streiff; ullrich feichtiger; ullrich-feichtiger; apert; goldenhar
Q87.19 bonnevie ullrich; bonnevie-ullrich; cockayne; noonan
Q87.2 holt oram; holt-oram; klippel trenaunay; klippel-trenaunay; rubinstein taybi; rubinstein-taybi; KTS
Q87.3 beckwith wiedemann; beckwith-wiedemann
Q87.40 marfan; 馬凡氏症候群; 馬凡氏症; Marfan syndrome
Q87.81 alport
Q87.89 biedl bardet; biedl-bardet; bardet biedl; bardet-biedl; birt hogg dube; birt-hogg-dube; laurence moon biedl; laurence-moon-biedl
Q89.8 coffin lowry; coffin-lowry; kabuki; stickler
Q93.3 wolff hirschorn; wolff-hirschorn
Q93.51 angelman
Q93.88 miller dieker; miller-dieker
Q96.9 透納氏症; Turner syndrome
R23.1 livedo racemosa; livedo annularis; livedo; 網狀皮斑; 大理石樣皮膚
R32 enuresis
R62.50 發展遲緩; developmental delay
R64 cachexia; 惡病質
R73.01 impaired fasting glucose
R73.02 impaired glucose tolerance
R73.03 prediabetes; pre-diabetes; 糖尿病前期
R91.1 solitary pulmonary nodule; pulmonary nodule; lung nodule; 肺結節
R97.20 PSA過高; elevated PSA; PSA elevation; 攝護腺特異抗原升高
S52.539A Colles fracture; Colles' fracture
S83.209A meniscus tear; meniscal tear; 半月板撕裂
T67.01XA heat stroke; 中暑
T86.11 kidney transplant rejection; renal transplant rejection; renal graft rejection
T86.12 kidney transplant failure; renal allograft failure
U07.1 新冠病毒感染; COVID-19; 新冠肺炎; COVID
U09.9 長新冠; long COVID
Z21 asymptomatic HIV infection; HIV positive; HIV carrier
Z22.7 latent TB; latent tuberculosis; latent TB infection; LTBI; 潛伏結核感染; 潛伏性結核
Z78.0 menopause; postmenopausal status
Z86.73 old CVA; old stroke; 陳舊性中風; 陳舊性腦中風; old cerebral infarction; old CVA without sequelae
Z94.0 s/p KT; kidney transplantation; renal transplantation; s/p renal transplant; 換腎; 腎臟移植; 腎移植
Z94.4 s/p LT; liver transplantation; liver transplant; s/p OLT; 換肝; 肝臟移植; 肝移植
"""

MANY: str = """
B20 Z21: HIV
B20 Z21: HIV infection
D75.A D55.0: favism
F10.10 F10.20: alcohol use disorder
F10.10 F10.20: AUD
M45.9 M45.A0: axial spondyloarthritis
M45.9 M45.A0: axSpA
S90.229A S60.10XA: subungual hematoma
S90.229A S60.10XA: 甲下血腫
S90.229A S60.10XA: 甲下出血
A69.20 A26.0: erythema migrans
A79.89: bacillary angiomatosis
A79.89: 桿菌性血管瘤病
B08.5 J02.9: 咽峽炎
C18.9 C20 C19: colorectal cancer
C18.9 C20 C19: 大腸直腸癌
C22.1 C24.0: 膽管癌
C41.9: sarcoma of bone
C44.92 C06.9: verrucous carcinoma
C49.9 C44.99: pleomorphic dermal sarcoma
C67.9 C65.9: urothelial carcinoma
D04.9 A63.0: bowenoid papulosis
D16.9 M89.8X9: subungual exostosis
D17.39 D22.9: nevus lipomatosus
D18.1: cystic lymphangioma
D22.9 Q82.5: giant congenital melanocytic nevus
D22.9 Q82.5: giant congenital nevus
D23.30 D22.30: fibrous papule
D23.9: angiofibroma
D23.9: 血管纖維瘤
D23.9 L85.8: clear cell acanthoma
D23.9 L85.8: 透明細胞棘皮瘤
D23.9 L85.8: warty dyskeratoma
D23.9 L85.8: large cell acanthoma
D23.9 L85.8: acquired digital fibrokeratoma
D23.9 L85.8: digital fibrokeratoma
D23.9 L98.8: verruciform xanthoma
D23.9 L98.8: collagenoma
D23.9 L98.8: connective tissue nevus
D48.1 C44.90: atypical fibroxanthoma
D48.1 C44.90: AFX
D48.5 C44.99: 非典型纖維黃色瘤
D49.2: 皮下腫瘤
D49.2: subcutaneous tumor
D49.2: soft tissue tumor
D49.2: 軟組織腫瘤
D49.6 C71.9: brain tumor
D49.6 C71.9: 腦瘤
D49.6 C71.9: brain tumour
D69.2: purpura
D69.2: 紫斑
E11.3299: NPDR
G51.2 K13.0: granulomatous cheilitis
G51.2 K13.0: cheilitis granulomatosa
G51.2 K13.0: 肉芽腫性唇炎
I27.20 I27.21 I27.0: PAH
I42.0 D47.01: DCM
I70.25 L97.909: 下肢缺血性潰瘍
I70.25 L97.909: arterial ulcer
I70.25 L97.909: ischemic ulcer
L03.019 L60.8: onychia
L03.019 L60.8: perionyxis
L08.9: secondary bacterial infection
L10.0 L40.0: P. vulgaris
L23.0 L24.81: nickel contact dermatitis
L23.7 L25.5 L24.7: plant dermatitis
L23.7 L25.5 L24.7: 植物性皮膚炎
L23.89 L92.3: allergic reaction to tattoo
L26 L53.9: exfoliative erythroderma
L27.0: SDRIFE
L28.0 L30.9: lichenified eczema
L28.2: insect bite reaction
L28.2: 蟲咬反應
L28.2: 蟲咬皮膚炎
L28.2: insect bite dermatitis
L29.8 G54.8: brachioradial pruritus
L30.8 L25.9: systemic contact dermatitis
L30.8 L30.9: winter eczema
L30.8 L40.9: psoriasiform dermatitis
L30.8 L43.9: lichenoid dermatitis
L30.9 N76.3: vulvar eczema
L40.8 L21.9: sebopsoriasis
L42 B08.20: 玫瑰疹
L42 B36.0 L30.5 L21.0: pityriasis
L43.2 L30.8: lichenoid eruption
L44.8 L21.0: pityriasis amiantacea
L44.8 L21.0: 石棉狀糠疹
L53.1 L53.3: annular erythema
L53.8 L30.8: papuloerythroderma
L56.8: pseudoporphyria
L58.9 L59.8: radiation recall dermatitis
L60.0 L60.8: retronychia
L60.8 D03.9: LM
L60.8 L03.019: green nail syndrome
L60.8 L03.019: green nail
L70.1 L70.8: acne fulminans
L70.1 L70.8: 猛暴性痤瘡
L70.1 L70.8: 暴發性痤瘡
L71.8: morbihan disease
L71.8 A18.4: lupus miliaris disseminatus faciei
L72.0 L72.3: infected cyst
L72.8 K11.6: 黏液囊腫
L72.8 K11.6: mucous cyst
L76.34: seroma
L81.1 M32.9: 蝴蝶斑
L81.6: clear cell papulosis
L81.6: achromic naevus
L81.6 Q82.5: achromic nevus
L81.6 Q82.5: hypomelanosis of Ito
L82.1 L43.8: lichen planus-like keratosis
L82.1 L43.8: lichenoid keratosis
L82.1 L43.8: benign lichenoid keratosis
L85.3 Q82.1: 乾皮病
L85.8 Q82.8: 毛囊角化症
L87.8 L73.9: perforating folliculitis
L92.3: suture granuloma
L92.3 L23.89: tattoo granuloma
L92.9: granulomatous dermatitis
L92.9: interstitial granulomatous dermatitis
L92.9: 肉芽腫性皮膚炎
L95.9: lymphocytic vasculitis
L95.9 I77.6: vasculitis
L95.9 I77.6: 血管炎
L98.8 L98.6: pseudolymphoma
L98.8 L98.6: 假性淋巴瘤
L98.8 M72.8: infantile digital fibromatosis
M31.8 L95.8: hypocomplementemic urticarial vasculitis
M32.9 L93.0: lupus
M32.9 L93.0: 狼瘡
M32.9 L93.0: 紅斑性狼瘡
B20 Z21: HIV
B20 Z21: HIV infection
M35.89 D89.89: VEXAS
M35.89 M33.20: antisynthetase syndrome
M48.56XA S32.000A: lumbar compression fracture
M48.56XA S32.010A: L1 compression fracture
N48.5 N76.6: 生殖器潰瘍
N48.5 N76.6: genital ulcer
N76.6 N48.5: 陰部潰瘍
N91.2 Z78.0: 停經
O99.719: prurigo of pregnancy
P83.88 L93.2: neonatal lupus
Q28.8 D18.01: PHACE syndrome
Q81.1 Q81.8: junctional epidermolysis bullosa
Q81.1 Q81.8: junctional EB
Q82.8 Q82.5: dermal melanocytosis
Q82.8 Q82.5: Mongolian spot
Q82.8 Q82.5: Mongolian spots
Q85.01 D36.10: plexiform neurofibroma
Q85.1 D23.9: adenoma sebaceum
Q85.1 L81.6: ash leaf spot
Q85.1 L98.8: shagreen patch
Q85.89 Q82.5: phakomatosis pigmentovascularis
T81.41XA L02.91: stitch abscess
T81.31XA T81.30XA: wound dehiscence
T81.31XA T81.30XA: 傷口裂開
T81.49XA: surgical site infection
T81.49XA L08.9: wound infection
T81.49XA L08.9: 傷口感染
T88.7XXA D72.12: 藥物超敏反應
T88.7XXA L27.0: 藥物過敏
T88.7XXA L27.0: drug allergy
Z15.09: Muir-Torre syndrome
Z15.09: Muir Torre
Z86.73 I69.30: after stroke
Z86.73 I69.30: post stroke
Z86.73 I69.30: post-stroke
Z86.73 I69.30: s/p CVA
Z86.73 I69.30: s/p stroke
Z86.73 I69.30: 中風後
Z88.9: 藥物過敏史
Z91.018 T78.1XXA: food allergy
Z91.018 T78.1XXA: 食物過敏
K08.59 K08.50: dislodged dental restoration
M93.1 M92.219: Kienbock disease
M93.1 M92.219: Kienbock's disease
M93.1 M92.219: Kienböck's disease
T86.821 T86.828: flap necrosis
T86.821 T86.828: partial flap necrosis
T86.821 T86.828: flap loss
T86.821 T86.828: graft necrosis
H61.119 S01.319A: split earlobe
H61.119 S01.319A: torn earlobe
N90.89 Q52.5: labial adhesion
N90.89 Q52.5: labial adhesions
N90.89 Q52.5: labial fusion
N90.89 Q52.5: 陰唇沾黏
R11.10 P92.1: 溢奶
R11.10 P92.1: 吐奶
R11.10 P92.1: infant regurgitation
L98.7 M62.08: abdominal wall laxity
E34.31 R62.50: constitutional growth delay
E34.31 R62.50: constitutional delay of growth
G43.A0 R11.15: cyclic vomiting syndrome
G43.A0 R11.15: cyclic vomiting
P59.3 P59.9: breastfeeding jaundice
P59.3 P59.9: breast feeding jaundice
P59.3 P59.9: jaundice breast feeding
M43.6 Q68.0: 斜頸
R11.10 P92.1: infantile regurgitation
Q27.8 Q27.9: venous malformation of limb
"""


def rows() -> list[tuple[str, list[str]]]:
    """（代碼, 說法）；`MANY` 的不在這裡。"""
    return [(code, names.split("; ")) for code, names in (line.split(" ", 1) for line in NAMES.strip().split("\n"))]


def many() -> dict[str, str]:
    """說法 → 可能的代碼（空白隔開，最可能的在前面）。"""
    return {name: codes for codes, name in (line.split(": ", 1) for line in MANY.strip().split("\n"))}
