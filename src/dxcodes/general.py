"""皮膚科以外的俗名、縮寫與舊稱。寫法和 `catalog.ALIASES` 一樣，但不會被當成皮膚科的診斷往前排。"""
from __future__ import annotations

#: 官方名稱不寫、大家卻都這樣說的。代碼開頭（可以好幾個）→ 俗名、縮寫
ALIASES = {
    # 內分泌、代謝
    "E11": "DM、T2DM、type 2 DM、NIDDM、糖尿病、第二型糖尿病", "E10": "T1DM、type 1 DM、IDDM、第一型糖尿病", "E11.3": "糖尿病視網膜病變、DR",
    "E11.4": "糖尿病神經病變", "E11.2": "糖尿病腎病變、DKD", "E16.2": "低血糖、hypoglycemia", "R73.03": "糖尿病前期、prediabetes",
    "R73.9": "高血糖、hyperglycemia", "E78": "高血脂、血脂異常、hyperlipidemia、dyslipidemia", "E78.0": "高膽固醇、膽固醇過高",
    "E78.1": "高三酸甘油脂、三酸甘油脂過高、hypertriglyceridemia", "E05": "甲亢、甲狀腺亢進、甲狀腺機能亢進、hyperthyroidism",
    "E05.0": "Graves disease、葛瑞夫茲病、凸眼性甲狀腺腫", "E03": "甲低、甲狀腺低下、甲狀腺機能低下、hypothyroidism", "E04": "甲狀腺腫大、goiter",
    "E04.1": "甲狀腺結節、thyroid nodule", "E06.3": "橋本氏甲狀腺炎、Hashimoto", "E66": "肥胖症、obesity", "E87.6": "低血鉀、hypokalemia",
    "E87.5": "高血鉀、hyperkalemia", "E87.1": "低血鈉、hyponatremia", "E24": "庫欣氏症、Cushing", "E27.4": "腎上腺功能不全、adrenal insufficiency",
    "E22.1": "高泌乳激素", "E86.0": "脫水、dehydration", "E46": "營養不良、malnutrition", "E55.9": "維生素D缺乏、vitamin D deficiency",
    # 血液
    "D50": "缺鐵性貧血、IDA", "D64.9": "貧血、anemia", "D56": "海洋性貧血、地中海型貧血、thalassemia", "D51": "維生素B12缺乏性貧血", "D51.0": "惡性貧血、pernicious anemia",
    "D61.9": "再生不良性貧血、aplastic anemia", "D69.6": "血小板低下、血小板過低、thrombocytopenia", "D70": "嗜中性球低下、neutropenia",
    "D72.829": "白血球過多、leukocytosis", "D66": "血友病、A型血友病、hemophilia", "D45": "真性紅血球增多症、polycythemia vera",
    "D47.3": "原發性血小板增多症、essential thrombocythemia", "D46": "骨髓增生不良症候群、MDS",
    # 感染
    "A15": "TB、肺結核、tuberculosis", "A41.9": "敗血症、sepsis", "A09": "腸胃炎、急性腸胃炎、AGE、gastroenteritis", "A90": "登革熱、dengue",
    "B15": "A肝、A型肝炎", "B16": "急性B型肝炎", "B18.1": "B肝帶原、B型肝炎帶原、HBV carrier", "J09 J10 J11": "流感、flu、influenza",
    "U07.1": "新冠、新冠肺炎、武漢肺炎、COVID、COVID-19", "B34.9": "病毒感染、viral infection", "B27": "傳染性單核球增多症、EBV、mono",
    "B25": "CMV、巨細胞病毒", "A49.02": "MRSA", "M86": "骨髓炎、osteomyelitis",
    # 神經
    "G40": "癲癇、epilepsy", "R56.9": "抽搐、痙攣發作、seizure", "G43": "偏頭痛、migraine", "G44.2": "緊縮型頭痛、壓力型頭痛、tension headache、TTH",
    "R51": "頭痛、headache", "R42": "頭暈、頭昏、眩暈、dizziness、vertigo", "H81.1": "耳石脫落、姿勢性眩暈、BPPV", "H81.0": "梅尼爾氏症、美尼爾氏症、Meniere",
    "G20": "帕金森氏症、巴金森氏症、Parkinson、PD", "G30": "阿茲海默症、老年癡呆、Alzheimer、AD", "F03": "失智症、失智、癡呆、dementia",
    "G47.0": "失眠、睡不著、insomnia", "G47.3": "睡眠呼吸中止症、sleep apnea", "G47.33": "OSA、OSAS、阻塞性睡眠呼吸中止症", "G56.0": "腕隧道症候群、CTS、carpal tunnel",
    "G51.0": "顏面神經麻痺、面癱、Bell palsy、Bell's palsy、facial palsy", "G50.0": "三叉神經痛、trigeminal neuralgia、TN", "G35": "多發性硬化症、multiple sclerosis",
    "G70.0": "重症肌無力、myasthenia gravis", "G61.0": "GBS、格林巴利症候群、Guillain-Barre", "G62.9": "多發性神經病變、周邊神經病變、polyneuropathy、peripheral neuropathy",
    "G25.0": "原發性顫抖、手抖、essential tremor", "G25.81": "不寧腿、RLS、restless legs", "G91": "水腦、hydrocephalus", "R55": "昏倒、暈厥、syncope",
    "I63": "CVA、中風、腦中風、腦梗塞、缺血性中風、stroke、ischemic stroke、cerebral infarction", "I61": "腦出血、出血性中風、ICH、stroke",
    "I60": "蜘蛛膜下腔出血、SAH", "I69": "中風後遺症、old CVA、old stroke、陳舊性中風", "G45.9": "TIA、小中風、暫時性腦缺血",
    # 精神
    "F32 F33": "憂鬱症、憂鬱、MDD、depression", "F41.9": "焦慮症、焦慮、anxiety", "F41.1": "廣泛性焦慮症、GAD", "F41.0": "恐慌症、panic disorder",
    "F31": "躁鬱症、雙極性疾患、bipolar", "F20": "思覺失調症、精神分裂症、schizophrenia", "F42": "強迫症、OCD", "F43.1": "創傷後壓力症候群、PTSD",
    "F43.2": "適應障礙、adjustment disorder", "F90": "過動症、注意力不足過動症、ADHD", "F84.0": "自閉症、autism", "F10.2": "酒癮、酗酒、酒精成癮、alcoholism",
    "F17.2": "菸癮、抽菸、吸菸、smoking", "F05": "譫妄、delirium",
    # 心血管
    "I10": "HTN、H/T、高血壓、血壓高、hypertension", "R03.0": "血壓偏高", "I95.9": "低血壓、hypotension", "I95.1": "姿勢性低血壓、起立性低血壓",
    "I25": "CAD、IHD、冠心病、冠狀動脈疾病、缺血性心臟病、coronary artery disease", "I20": "心絞痛、狹心症、angina", "I21": "MI、AMI、心肌梗塞、心肌梗死、NSTEMI、STEMI",
    "I48": "AF、Af、心房顫動、心房纖維顫動、心房震顫、atrial fibrillation", "I50": "CHF、HF、心衰竭、心臟衰竭、心衰、heart failure", "I42": "心肌病變、cardiomyopathy",
    "I34.0": "二尖瓣逆流、二尖瓣閉鎖不全", "I34.1": "二尖瓣脫垂、MVP", "I47.1": "PSVT、SVT、陣發性上心室頻脈", "I49.3": "VPC、PVC、心室早期收縮", "I49.1": "APC、心房早期收縮",
    "I49.9": "心律不整、arrhythmia", "R00.2": "心悸、palpitation", "R00.0": "心跳過快、tachycardia", "R00.1": "心跳過慢、bradycardia",
    "I82": "DVT、深部靜脈栓塞、深層靜脈血栓", "I26": "PE、肺栓塞、pulmonary embolism", "I73.9": "PAOD、PAD、周邊動脈阻塞、周邊血管疾病", "I71": "主動脈瘤、AAA、aortic aneurysm",
    "I33.0": "感染性心內膜炎、IE、endocarditis", "K64": "痔瘡、痔、hemorrhoid",
    # 呼吸、耳鼻喉
    "J00": "感冒、普通感冒、傷風、common cold", "J06.9": "URI、URTI、感冒、上呼吸道感染", "J02": "咽喉炎、喉嚨發炎、咽炎、pharyngitis", "R07.0": "喉嚨痛、sore throat",
    "J03": "扁桃腺炎、扁桃腺發炎、tonsillitis", "J01 J32": "鼻竇炎、sinusitis", "J30": "過敏性鼻炎、鼻過敏、AR、allergic rhinitis", "J33": "鼻息肉、nasal polyp",
    "J34.2": "鼻中隔彎曲、NSD", "J45": "氣喘、哮喘、asthma", "J44": "COPD、慢性阻塞性肺病、慢性阻塞性肺疾病", "J43": "肺氣腫、emphysema", "J47": "支氣管擴張症、bronchiectasis",
    "J20": "急性支氣管炎、acute bronchitis", "J18": "肺炎、pneumonia", "J84": "間質性肺病、肺纖維化、ILD", "J84.112": "IPF、特發性肺纖維化", "J90": "肋膜積水、胸腔積液、胸水、pleural effusion",
    "J93": "氣胸、pneumothorax", "J96": "呼吸衰竭、respiratory failure", "R05": "咳嗽、cough", "R06.0": "呼吸困難、喘、dyspnea、SOB", "R91.1": "肺結節、lung nodule、pulmonary nodule",
    "R04.0": "流鼻血、鼻出血、epistaxis", "R04.2": "咳血、hemoptysis", "H66": "中耳炎、AOM、otitis media", "H60": "外耳炎、otitis externa", "H61.2": "耳垢、耳屎、cerumen",
    "H93.1": "耳鳴、tinnitus", "H91.9": "聽力損失、重聽、hearing loss", "H72": "耳膜破裂、耳膜穿孔",
    # 腸胃、肝膽
    "K21": "GERD、胃食道逆流、胃酸逆流、逆流性食道炎", "K25": "胃潰瘍、GU、gastric ulcer", "K26": "十二指腸潰瘍、DU、duodenal ulcer", "K27": "消化性潰瘍、PU、PUD、peptic ulcer",
    "K29": "胃炎、胃發炎、gastritis", "K30": "消化不良、dyspepsia", "K58": "IBS、大腸激躁症、腸躁症", "K59.0": "便秘、便祕、constipation", "R19.7": "腹瀉、拉肚子、diarrhea",
    "K50": "克隆氏症、克隆氏病、Crohn disease、IBD", "K51": "潰瘍性結腸炎、潰瘍性大腸炎、UC、ulcerative colitis、IBD", "K35 K37": "盲腸炎、闌尾炎、appendicitis", "K40": "腹股溝疝氣、疝氣、脫腸、inguinal hernia",
    "K46": "疝氣、hernia", "K57": "憩室炎、憩室症、diverticulitis", "K56": "腸阻塞、ileus", "K60.0 K60.1 K60.2": "肛裂、anal fissure", "K60.3": "肛門廔管、肛門瘻管、anal fistula", "K63.5": "大腸息肉、colon polyp",
    "K70": "酒精性肝病", "K73.9": "慢性肝炎、chronic hepatitis", "K74.6": "肝硬化、LC、liver cirrhosis", "K76.0": "脂肪肝、fatty liver", "K75.4": "自體免疫性肝炎、autoimmune hepatitis",
    "K80": "膽結石、膽囊結石、膽石症、gallstone、GB stone", "K81": "膽囊炎、cholecystitis", "K83.0": "膽管炎、cholangitis", "K85": "急性胰臟炎、胰臟炎、acute pancreatitis",
    "K92.2": "腸胃道出血、消化道出血、GI bleeding、UGIB", "R10": "腹痛、肚子痛、胃痛、abdominal pain", "R11": "噁心、嘔吐、想吐、vomiting", "R17": "黃疸、jaundice", "R18.8": "腹水、ascites",
    "R74.01": "肝功能異常、肝指數過高、GOT、GPT", "K02": "蛀牙、齲齒、dental caries", "K05": "牙周病、牙周炎、periodontitis",
    # 腎臟、泌尿
    "N18": "CKD、慢性腎臟病、慢性腎衰竭、腎衰竭、chronic kidney disease", "N18.6": "ESRD、末期腎病、末期腎衰竭、尿毒症、洗腎", "Z99.2": "洗腎、血液透析、腹膜透析、hemodialysis、dialysis",
    "N17": "AKI、ARF、急性腎衰竭、急性腎損傷", "N04": "腎病症候群、nephrotic syndrome", "N39.0": "UTI、泌尿道感染、尿路感染、urinary tract infection", "N30": "膀胱炎、cystitis",
    "N10": "APN、急性腎盂腎炎、pyelonephritis", "N20": "腎結石、尿路結石、輸尿管結石、renal stone、kidney stone", "N13.3": "腎水腫、hydronephrosis", "N28.1": "腎囊腫、renal cyst",
    "N40": "BPH、攝護腺肥大、前列腺肥大、良性攝護腺肥大", "N41": "攝護腺炎、前列腺炎、prostatitis", "N52": "ED、勃起功能障礙、陽痿、陽萎、erectile dysfunction", "N32.81": "膀胱過動症、OAB",
    "R31": "血尿、hematuria", "R80": "蛋白尿、proteinuria", "R35.0": "頻尿、urinary frequency", "R32": "尿失禁、漏尿、incontinence",
    # 婦產
    "D25": "子宮肌瘤、myoma、uterine fibroid", "N80": "子宮內膜異位、endometriosis", "E28.2": "多囊性卵巢、PCOS、PCO", "N76": "陰道炎、vaginitis", "N94.6": "經痛、痛經、dysmenorrhea",
    "N95.1": "更年期、停經症候群、menopause", "N97": "不孕症、不孕、infertility", "N83.2": "卵巢囊腫、ovarian cyst", "N63": "乳房腫塊、乳房硬塊、breast lump、breast mass",
    "D24": "乳房纖維腺瘤、fibroadenoma", "Z33.1": "懷孕、妊娠、孕婦、pregnancy、pregnant", "Z34": "產檢、懷孕、pregnancy", "O24.4": "妊娠糖尿病、GDM", "O14": "子癲前症、妊娠毒血症、preeclampsia",
    "O03": "流產、abortion",
    # 風濕、骨科
    "M05 M06": "RA、類風濕性關節炎、類風濕、rheumatoid arthritis", "M10": "痛風、gout、gouty arthritis", "E79.0": "高尿酸、高尿酸血症、hyperuricemia",
    "M15 M16 M17 M18 M19": "OA、退化性關節炎、骨關節炎、關節退化、osteoarthritis", "M17": "膝關節炎、膝蓋退化、OA knee", "M45": "AS、僵直性脊椎炎、ankylosing spondylitis",
    "M35.0": "乾燥症、修格蘭氏症候群、Sjogren", "M35.3": "風濕性多肌痛症、PMR", "M79.7": "纖維肌痛症、fibromyalgia", "M81": "骨質疏鬆、骨鬆、osteoporosis",
    "M50 M51": "HIVD、椎間盤突出、椎間盤凸出", "M48.0": "脊椎狹窄、椎管狹窄、spinal stenosis", "M43.1": "脊椎滑脫、spondylolisthesis", "M47": "骨刺、脊椎退化、spondylosis",
    "M41": "脊椎側彎、scoliosis", "M54.5": "下背痛、腰痛、LBP、low back pain", "M54.3": "坐骨神經痛、sciatica", "M54.2": "頸痛、脖子痛、neck pain", "M75.0": "五十肩、冰凍肩、沾黏性肩關節囊炎、frozen shoulder",
    "M75.1": "旋轉肌破裂、旋轉肌袖、rotator cuff", "M65.4": "媽媽手、De Quervain", "M65.3": "板機指、扳機指、trigger finger", "M77.1": "網球肘、tennis elbow", "M77.0": "高爾夫球肘、golfer elbow",
    "M72.2": "足底筋膜炎、plantar fasciitis", "M79.1": "肌肉痛、肌肉痠痛、myalgia", "M25.5": "關節痛、arthralgia、joint pain", "M87": "骨頭壞死、缺血性骨壞死、AVN", "M20.1": "拇趾外翻、大拇趾外翻、hallux valgus",
    "S72.0": "髖關節骨折、髖部骨折、hip fracture", "S52.5": "遠端橈骨骨折、手腕骨折、Colles", "S22.3": "肋骨骨折、rib fracture", "S06.0": "腦震盪、concussion", "S93.4": "腳踝扭傷、踝扭傷、翻船、ankle sprain",
    # 眼
    "H25 H26": "白內障、cataract", "H40": "青光眼、glaucoma", "H10": "結膜炎、紅眼症、conjunctivitis", "H04.12": "乾眼症、dry eye", "H52.1": "近視、myopia", "H52.4": "老花眼、老花、presbyopia",
    "H35.3": "黃斑部病變、AMD、macular degeneration", "H00.01": "針眼、麥粒腫、hordeolum、stye", "H00.1": "霰粒腫、chalazion", "H11.0": "翼狀贅片、眼翳、pterygium", "H43.39": "飛蚊症、floaters",
    "H20": "虹彩炎、葡萄膜炎、iritis、uveitis",
    # 癌症（官方寫「惡性腫瘤」）
    "C": "cancer、癌症", "C34": "肺癌、lung ca、lung cancer、NSCLC", "C50": "乳癌、breast ca、breast cancer", "C22": "肝癌", "C22.0": "HCC、肝細胞癌", "C18": "大腸癌、結腸癌、CRC、colon ca",
    "C20": "直腸癌、大腸直腸癌、CRC、rectal ca", "C16": "胃癌、gastric ca", "C15": "食道癌、esophageal ca", "C25": "胰臟癌、胰腺癌、pancreatic ca", "C23": "膽囊癌", "C61": "攝護腺癌、前列腺癌、prostate ca",
    "C53": "子宮頸癌、cervical ca", "C54": "子宮內膜癌、子宮體癌、endometrial ca", "C56": "卵巢癌、ovarian ca", "C67": "膀胱癌、bladder ca", "C64": "腎癌、腎臟癌、腎細胞癌、RCC", "C65 C66": "泌尿上皮癌、UTUC",
    "C73": "甲狀腺癌、thyroid ca", "C11": "鼻咽癌、NPC", "C02": "舌癌、tongue ca", "C00 C02 C03 C04 C05 C06": "口腔癌、oral ca、oral cancer", "C32": "喉癌、laryngeal ca", "C62": "睪丸癌", "C71": "腦癌、腦瘤、brain tumor、GBM",
    "C81 C82 C83 C84 C85": "淋巴癌、淋巴瘤、惡性淋巴瘤、lymphoma", "C85": "NHL", "C90.0": "多發性骨髓瘤、multiple myeloma", "C91 C92 C95": "白血病、血癌、leukemia", "C91.0": "ALL", "C91.1": "CLL", "C92.0": "AML", "C92.1": "CML",
    "C78.0": "肺轉移、lung metastasis", "C78.7": "肝轉移、liver metastasis", "C79.51": "骨轉移、bone metastasis", "C79.31": "腦轉移、brain metastasis",
    # 症狀、其他
    "R50.9": "發燒、發熱、fever", "R53.83": "疲倦、疲勞、fatigue", "R63.4": "體重減輕、體重下降、weight loss", "R60": "水腫、edema", "R59": "淋巴結腫大、淋巴腫大、lymphadenopathy、LAP", "R07.9": "胸痛、胸口痛、chest pain",
    "Z00.0": "健康檢查、健檢、health exam", "Z51.11": "化療、化學治療、chemotherapy", "Z51.0": "放療、電療、放射治療、radiotherapy", "Z23": "打疫苗、預防接種、vaccination", "Z09 Z48": "術後追蹤、術後回診",
    "Z94.0": "換腎、腎臟移植、kidney transplant", "Z94.4": "換肝、肝臟移植、liver transplant", "Z95.0": "心律調節器、pacemaker", "Z95.5": "心臟支架、stent", "Z87.891": "戒菸、ex-smoker",
}

#: 同一種病有好幾個代碼時，最常用的那個排前面
COMMON = ("I10 E11.9 E78.5 E78.00 N18.9 I25.10 I48.91 I50.9 I63.9 J44.9 J45.909 K21.9 K74.60 G40.909 F03.90 G47.00 F32.A F32.9 F41.9 A41.9 D69.6 D50.9 "
          "J11.1 J18.9 N39.0 N40.0 M06.9 M10.9 M19.90 M17.9 M81.0 M45.9 M51.26 M54.50 M54.30 K40.90 K46.9 K80.20 K29.70 K25.9 K26.9 K27.9 K58.9 K59.00 K50.90 K51.90 K64.9 "
          "C34.90 C50.919 C22.0 C18.9 C16.9 C15.9 C25.9 C56.9 C67.9 C64.9 C85.90 C95.90 C06.9 E05.90 E03.9 D25.9 N80.9 I21.9 I20.9 I82.409 I26.99 G43.909 F33.9 F31.9 F20.9 "
          "J01.90 J32.9 J03.90 J02.9 J30.9 H26.9 H40.9 H10.9 H66.90 R10.9 R11.2 N20.0 N17.9 N18.6").split()
