"""皮膚科以外的俗名、縮寫與舊稱。寫法和 `catalog.ALIASES` 一樣，但不會被當成皮膚科的診斷往前排。"""
from __future__ import annotations

from .catalog import Section

#: 官方名稱不寫、大家卻都這樣說的。代碼開頭（可以好幾個）→ 俗名、縮寫
ALIASES = {
    # 內分泌、代謝
    "E11": "DM、T2DM、type 2 DM、NIDDM、糖尿病、第二型糖尿病", "E10": "T1DM、type 1 DM、IDDM、第一型糖尿病", "E11.3": "糖尿病視網膜病變、DR",
    "E11.4": "糖尿病神經病變", "E11.2": "糖尿病腎病變、DKD", "E16.2": "低血糖、hypoglycemia", "R73.03": "糖尿病前期、prediabetes",
    "R73.9": "高血糖、hyperglycemia", "E78": "高血脂、血脂異常、hyperlipidemia、dyslipidemia", "E78.0": "高膽固醇、膽固醇過高",
    "E78.1": "高三酸甘油脂、三酸甘油脂過高、hypertriglyceridemia", "E05": "甲亢、甲狀腺亢進、甲狀腺機能亢進、hyperthyroidism",
    "E05.00": "pretibial myxedema、脛前黏液水腫", "E05.0": "Graves disease、葛瑞夫茲病、凸眼性甲狀腺腫", "E03": "甲低、甲狀腺低下、甲狀腺機能低下、hypothyroidism", "E04": "甲狀腺腫大、goiter",
    "E04.1": "甲狀腺結節、thyroid nodule", "E06.3": "橋本氏甲狀腺炎、Hashimoto", "E66": "肥胖症、obesity", "E87.6": "低血鉀、hypokalemia",
    "E87.5": "高血鉀、hyperkalemia", "E87.1": "低血鈉、hyponatremia", "E24": "庫欣氏症、Cushing", "E27.4": "腎上腺功能不全、adrenal insufficiency",
    "E22.1": "高泌乳激素", "E86.0": "脫水、dehydration", "E46": "營養不良、malnutrition", "E55.9": "維生素D缺乏、vitamin D deficiency",
    # 血液
    "D50": "缺鐵性貧血、IDA", "D64.9": "貧血、anemia", "D56": "海洋性貧血、地中海型貧血、thalassemia", "D51": "維生素B12缺乏性貧血", "D51.0": "惡性貧血、pernicious anemia",
    "D61.9": "再生不良性貧血、aplastic anemia", "D69.6": "血小板低下、血小板過低、thrombocytopenia", "D70": "嗜中性球低下、neutropenia",
    "D72.829": "白血球過多、leukocytosis", "D66": "血友病、A型血友病、hemophilia", "D45": "真性紅血球增多症、polycythemia vera",
    "D47.3": "原發性血小板增多症、essential thrombocythemia", "D46": "骨髓增生不良症候群、MDS",
    # 感染
    "A15": "TB、肺結核、tuberculosis", "A41.9": "敗血症、sepsis", "A09": "腸胃炎、急性腸胃炎、AGE、infectious gastroenteritis", "A90": "登革熱、dengue",
    "B15": "A肝、A型肝炎", "B16": "急性B型肝炎", "B18.1": "B肝帶原、B型肝炎帶原、HBV carrier、hepatitis B、HBV infection", "J09 J10 J11": "流感、flu、influenza",
    "U07.1": "新冠、新冠肺炎、武漢肺炎、COVID、COVID-19", "B34.9": "病毒感染、viral infection", "B27": "傳染性單核球增多症、EBV、mono",
    "B25": "CMV、巨細胞病毒", "A49.02": "MRSA", "M86": "骨髓炎、osteomyelitis",
    # 神經
    "G40": "癲癇、epilepsy", "R56.9": "抽搐、痙攣發作、seizure", "G43": "偏頭痛、migraine", "G44.2": "緊縮型頭痛、壓力型頭痛、tension headache、TTH",
    "R51": "頭痛、headache", "R42": "頭暈、頭昏、眩暈、dizziness、vertigo", "H81.1": "耳石脫落、姿勢性眩暈、BPPV", "H81.0": "梅尼爾氏症、美尼爾氏症、Meniere",
    "G20": "帕金森氏症、巴金森氏症、Parkinson、PD、parkinsonism", "G30": "阿茲海默症、老年癡呆、Alzheimer、AD", "F03": "失智症、失智、癡呆、dementia",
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
    "I33.0": "感染性心內膜炎、IE、infective endocarditis", "K64": "痔瘡、痔、hemorrhoid",
    # 呼吸、耳鼻喉
    "J00": "感冒、普通感冒、傷風、common cold", "J06.9": "URI、URTI、感冒、上呼吸道感染", "J02": "咽喉炎、喉嚨發炎、咽炎、pharyngitis、sore throat", "R07.0": "喉嚨痛、throat pain",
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
    "K70": "酒精性肝病", "K73.9": "慢性肝炎、chronic hepatitis", "K74.6": "肝硬化、LC、liver cirrhosis、cirrhosis", "K76.0": "脂肪肝、fatty liver", "K75.4": "自體免疫性肝炎、autoimmune hepatitis",
    "K80": "膽結石、膽囊結石、膽石症、gallstone、GB stone", "K81": "膽囊炎、cholecystitis", "K83.0": "膽管炎、cholangitis", "K85": "急性胰臟炎、胰臟炎、acute pancreatitis",
    "K92.2": "腸胃道出血、消化道出血、GI bleeding、UGIB", "R10": "腹痛、肚子痛、胃痛、abdominal pain", "R11": "噁心、嘔吐、想吐、vomiting", "R17": "黃疸、jaundice", "R18.8": "腹水、ascites",
    "R74.01": "肝功能異常、肝指數過高、GOT、GPT", "K02": "蛀牙、齲齒、dental caries", "K05": "牙周病、牙周炎、periodontitis",
    # 腎臟、泌尿
    "N18": "CKD、慢性腎臟病、慢性腎衰竭、腎衰竭、chronic kidney disease", "N18.6": "ESRD、末期腎病、末期腎衰竭、尿毒症、洗腎、uremia", "Z99.2": "洗腎、血液透析、腹膜透析、hemodialysis、dialysis",
    "N17": "AKI、ARF、急性腎衰竭、急性腎損傷", "N04": "腎病症候群、nephrotic syndrome", "N39.0": "UTI、泌尿道感染、尿路感染、urinary tract infection", "N30": "膀胱炎、cystitis",
    "N10": "APN、急性腎盂腎炎、acute pyelonephritis", "N20": "腎結石、尿路結石、輸尿管結石、renal stone、kidney stone", "N13.3": "腎水腫、hydronephrosis", "N28.1": "腎囊腫、renal cyst",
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
    # ── 以下依科別補充 ──
    # 心臟、血管
    "I11": "高血壓性心臟病、HCVD、hypertensive heart disease", "I12": "高血壓性腎病、hypertensive nephropathy", "I05": "風濕性二尖瓣疾病、MS、mitral stenosis",
    "I35.0": "主動脈瓣狹窄、aortic stenosis", "I35.1": "主動脈瓣逆流、主動脈瓣閉鎖不全、aortic regurgitation", "I07.1 I36.1": "三尖瓣逆流、三尖瓣閉鎖不全、tricuspid regurgitation",
    "I44.0": "一度房室傳導阻滯、first degree AV block", "I44.2": "完全房室傳導阻滯、complete AV block、CAVB", "I45.10": "右束支傳導阻滯、RBBB", "I44.7": "左束支傳導阻滯、LBBB",
    "I49.5": "病竇症候群、sick sinus syndrome、SSS", "I45.6": "預激症候群、WPW、Wolff-Parkinson-White", "I47.2": "心室頻脈、心室心搏過速、ventricular tachycardia", "I49.01": "心室顫動、ventricular fibrillation、Vf",
    "I48.0": "陣發性心房顫動、paroxysmal AF、PAF", "I51.7": "心臟肥大、心室肥厚、LVH、cardiomegaly", "I30": "急性心包膜炎、心包炎、acute pericarditis", "I31.3": "心包膜積液、pericardial effusion", "I40": "急性心肌炎、myocarditis",
    "I46": "心跳停止、心搏停止、cardiac arrest、OHCA、IHCA", "R57.0": "心因性休克、cardiogenic shock", "I70.2": "下肢動脈硬化、下肢動脈阻塞", "I65.2": "頸動脈狹窄、carotid stenosis", "I71.0": "主動脈剝離、aortic dissection",
    "I27.2": "肺動脈高壓、肺高壓、pulmonary hypertension", "I80": "靜脈炎、血栓性靜脈炎、thrombophlebitis", "Z95.1": "冠狀動脈繞道術後、CABG",
    # 胸腔
    "J12": "病毒性肺炎、viral pneumonia", "J69.0": "吸入性肺炎、aspiration pneumonia", "J81.0": "急性肺水腫、肺水腫、pulmonary edema", "J80": "ARDS、急性呼吸窘迫症候群", "J86": "膿胸、empyema", "J85": "肺膿瘍、肺膿腫、lung abscess",
    "J04.0": "喉炎、laryngitis", "J05.0": "哮吼、croup", "J21": "細支氣管炎、bronchiolitis", "J42": "慢性支氣管炎、chronic bronchitis", "J60 J61 J62 J63 J64": "塵肺症、塵肺病、矽肺症、pneumoconiosis", "R06.6": "打嗝、呃逆、hiccup",
    "A31": "非結核分枝桿菌、NTM、MAC", "Z22.7 R76.11": "潛伏結核感染、LTBI、latent TB",
    # 腸胃、肝膽、一般外科
    "K22.0": "食道弛緩不能、賁門失弛緩症、achalasia", "K22.7": "巴瑞特食道、Barrett", "I85.0": "食道靜脈曲張、esophageal varices、EV", "K44": "食道裂孔疝氣、橫膈疝氣、hiatal hernia", "K28": "胃空腸潰瘍、marginal ulcer",
    "K31.84": "胃輕癱、gastroparesis", "K42": "臍疝氣、umbilical hernia", "K43": "腹壁疝氣、切口疝氣、incisional hernia、ventral hernia", "K62.1": "直腸息肉、rectal polyp", "K61.0": "肛門周圍膿瘍、肛門膿腫、perianal abscess",
    "K62.5": "血便、肛門出血、anal bleeding", "K92.1": "黑便、hematochezia、解黑便、melena、tarry stool", "K92.0": "吐血、hematemesis", "K65": "腹膜炎、peritonitis", "K55.0": "缺血性腸炎、腸缺血、ischemic colitis", "K90.0": "乳糜瀉、celiac disease",
    "K72": "肝衰竭、猛爆性肝炎、hepatic failure", "K76.6": "門脈高壓、portal hypertension", "K75.0": "肝膿瘍、肝膿腫、liver abscess", "K76.89": "肝囊腫、liver cyst、FNH", "D18.03": "肝血管瘤、liver hemangioma、hepatic hemangioma",
    "K74.3": "原發性膽汁性肝硬化、原發性膽道膽管炎、PBC", "K83.01": "原發性硬化性膽管炎、PSC", "K82.4": "膽囊息肉、gallbladder polyp、GB polyp", "K80.5": "總膽管結石、膽管結石、CBD stone", "K86.1": "慢性胰臟炎、chronic pancreatitis",
    "K86.2": "胰臟囊腫、pancreatic cyst", "B96.81": "幽門螺旋桿菌、幽門螺旋桿菌感染、幽門桿菌、H. pylori、Helicobacter pylori", "K14": "舌頭疾病、舌炎", "K11.2": "唾液腺炎、sialadenitis", "K08.89": "牙痛、toothache", "K04.0": "牙髓炎、pulpitis", "K04.7": "根尖膿瘍、periapical abscess",
    "D12": "大腸腺瘤、colonic adenoma", "C7A": "神經內分泌腫瘤、NET、carcinoid", "C49.A": "胃腸道基質瘤、GIST",
    # 內分泌、代謝、營養
    "E10.1 E11.1": "糖尿病酮酸中毒、DKA", "E11.0": "高血糖高滲透壓狀態、HHS", "E11.5": "糖尿病周邊血管病變", "E88.81": "代謝症候群、metabolic syndrome", "E21.0": "原發性副甲狀腺機能亢進、primary hyperparathyroidism", "E20": "副甲狀腺低下、hypoparathyroidism",
    "E23.0": "腦下垂體功能低下、hypopituitarism", "E22.0": "肢端肥大症、acromegaly", "E23.2": "尿崩症、diabetes insipidus", "E26.0": "原發性高醛固酮症、primary aldosteronism、PA", "D35.2": "腦下垂體腺瘤、pituitary adenoma", "D35.0": "腎上腺腺瘤、adrenal adenoma",
    "E27.1": "愛迪生氏病、原發性腎上腺功能不全、Addison disease", "E06.1": "亞急性甲狀腺炎、subacute thyroiditis", "E83.5": "高血鈣、低血鈣、hypercalcemia、hypocalcemia", "E87.2": "代謝性酸中毒、乳酸中毒、metabolic acidosis", "E53.8": "B12缺乏、維生素B群缺乏",
    "E61.1": "缺鐵、iron deficiency", "E30.1": "性早熟、precocious puberty", "R62.52": "身材矮小、生長遲緩、short stature", "E29.1": "男性更年期、睪固酮低下、hypogonadism",
    # 腎臟、泌尿
    "N02.8": "IgA腎病、IgA nephropathy、IgAN", "N03": "慢性腎絲球腎炎、chronic glomerulonephritis、CGN", "N00": "急性腎絲球腎炎、acute glomerulonephritis、AGN", "Q61": "多囊腎、polycystic kidney、PKD", "N21.0": "膀胱結石、bladder stone", "N23": "腎絞痛、renal colic",
    "N34": "尿道炎、urethritis", "N35": "尿道狹窄、urethral stricture", "N43.3": "陰囊水腫、hydrocele", "I86.1": "精索靜脈曲張、varicocele", "N44.0": "睪丸扭轉、testicular torsion", "N45.1": "副睪炎、附睪炎、epididymitis", "N45.2": "睪丸炎、orchitis",
    "N47": "包莖、包皮過長、phimosis", "N46": "男性不孕症、male infertility", "R33": "尿滯留、解不出尿、urinary retention、AUR", "N39.3": "應力性尿失禁、壓力性尿失禁、stress incontinence、SUI", "N31.9": "神經性膀胱、神經性膀胱功能障礙、neurogenic bladder", "R39.15": "尿急、urgency",
    "R35.1": "夜尿、nocturia", "R30.0": "小便疼痛、解尿疼痛、dysuria", "N30.1": "間質性膀胱炎、interstitial cystitis", "R97.20": "PSA過高、elevated PSA", "T86.1": "腎移植排斥、kidney transplant rejection",
    # 神經、精神
    "G04.9": "腦炎、encephalitis", "G03.9": "腦膜炎、meningitis", "G31.84": "輕度認知障礙、MCI、mild cognitive impairment", "F01": "血管性失智症、血管型失智症、vascular dementia", "G31.83": "路易氏體失智症、Lewy body dementia、DLB",
    "G44.0": "叢發性頭痛、cluster headache", "G12.21": "漸凍症、肌萎縮性側索硬化症、ALS", "G54.0": "臂神經叢病變、胸廓出口症候群、TOS、thoracic outlet syndrome", "G56.2": "肘隧道症候群、尺神經病變、cubital tunnel", "G57.0": "坐骨神經病變、梨狀肌症候群、piriformis syndrome",
    "G57.5": "跗隧道症候群、tarsal tunnel", "G51.3": "半面痙攣、半邊顏面痙攣、hemifacial spasm", "G24.5": "眼皮痙攣、眼瞼痙攣", "G24.3": "痙攣性斜頸、cervical dystonia", "G47.4": "猝睡症、narcolepsy", "G80": "腦性麻痺、cerebral palsy、CP", "G81": "偏癱、半身不遂、半身癱瘓、hemiplegia",
    "G82.2": "下半身癱瘓、paraplegia", "I62.0": "硬腦膜下出血、SDH、subdural hematoma", "I67.1": "腦動脈瘤、cerebral aneurysm", "Q28.2": "腦動靜脈畸形、AVM", "D32": "腦膜瘤、meningioma", "D33.3": "聽神經瘤、acoustic neuroma、vestibular schwannoma", "G45.4": "暫時性全面失憶症、TGA",
    "R20.2": "麻木感、手麻、腳麻、paresthesia", "R20.0": "numbness、感覺喪失", "R25.1": "顫抖、發抖、tremor", "R47.0": "失語症、aphasia", "F34.1": "輕鬱症、持續性憂鬱症、dysthymia", "F40.1": "社交恐懼症、社交焦慮症、social phobia", "F45": "身心症、身體化症、somatization", "F50.0": "厭食症、神經性厭食症、anorexia nervosa",
    "F50.2": "暴食症、神經性暴食症、bulimia", "F22": "妄想症、delusional disorder", "F95": "抽動症、妥瑞氏症、Tourette、tic disorder", "F80": "語言發展遲緩、speech delay", "F88 F89": "發展遲緩、developmental delay", "F70": "輕度智能障礙、mild intellectual disability",
    # 骨科、復健、風濕
    "M16": "髖關節炎、髖關節退化、OA hip", "M19.0": "關節退化", "M50": "頸椎椎間盤突出、頸椎病、cervical HIVD", "M51.2": "腰椎椎間盤突出、lumbar HIVD", "M54.1": "神經根病變、神經根壓迫、radiculopathy", "M53.3": "尾骨痛、薦髂關節疼痛、coccydynia", "M62.83": "肌肉痙攣、muscle spasm",
    "M54.6": "上背痛、胸背痛", "M75.4": "肩夾擠症候群、肩峰下夾擠、impingement syndrome", "M75.3": "鈣化性肌腱炎、calcific tendinitis", "M75.5": "肩關節滑囊炎、shoulder bursitis", "M70.2": "鷹嘴突滑囊炎、olecranon bursitis", "M70.6": "大轉子滑囊炎、trochanteric bursitis", "M71.9": "滑囊炎、bursitis",
    "M77.9": "肌腱炎、tendinitis", "M76.6": "阿基里斯腱炎、跟腱炎、Achilles tendinitis", "M22.4": "髕骨軟骨軟化症、chondromalacia patellae", "M23": "膝內障、膝關節內部障礙", "S83.2": "半月板破裂、半月板撕裂、meniscus tear", "S83.51": "前十字韌帶斷裂、前十字韌帶撕裂、ACL tear", "S83.52": "後十字韌帶斷裂、PCL tear",
    "M92.52": "脛骨粗隆骨突炎、Osgood-Schlatter", "M67.4": "腱鞘囊腫、ganglion", "M71.2": "貝克氏囊腫、膕窩囊腫、Baker cyst", "M62.81": "肌肉無力、muscle weakness", "M62.84": "肌少症、sarcopenia", "M80": "骨質疏鬆性骨折、osteoporotic fracture", "M48.5": "壓迫性骨折、compression fracture", "S32.0": "腰椎骨折、lumbar fracture",
    "S42.0": "鎖骨骨折、clavicle fracture", "S42.2": "肱骨近端骨折、proximal humerus fracture", "S62": "手部骨折、手指骨折、hand fracture、finger fracture", "S82": "小腿骨折、腳踝骨折、脛骨骨折、ankle fracture、tibia fracture", "S92": "足部骨折、腳趾骨折、foot fracture、toe fracture", "S43.0": "肩關節脫臼、shoulder dislocation",
    "M21.4": "扁平足、flat foot", "M20.4": "槌狀趾、hammer toe", "M00": "化膿性關節炎、septic arthritis", "M02": "反應性關節炎、萊特氏症候群、reactive arthritis、Reiter", "M11.2": "假性痛風、CPPD、pseudogout", "M31.3": "肉芽腫性多血管炎、韋格納肉芽腫、GPA、Wegener", "M31.7": "顯微多血管炎、MPA", "M31.6": "巨細胞動脈炎、顳動脈炎、GCA、temporal arteritis",
    "M31.4": "高安氏動脈炎、Takayasu arteritis", "M08": "幼年型關節炎、幼年性類風濕性關節炎、JIA", "M79.6": "手腳痛、肢體疼痛、limb pain", "M79.2": "神經痛、neuralgia", "D68.61": "抗磷脂症候群、antiphospholipid syndrome、APS",
    # 眼、耳鼻喉、牙
    "H16": "角膜炎、keratitis", "H16.0": "角膜潰瘍、corneal ulcer", "S05.0": "角膜擦傷、corneal abrasion", "H18.6": "圓錐角膜、keratoconus", "H11.3": "結膜下出血、眼睛出血、SCH", "H33": "視網膜剝離、RD、retinal detachment", "H34": "視網膜血管阻塞、CRVO、BRVO、CRAO", "H35.71": "中心性漿液性視網膜病變、CSCR",
    "H43.1": "玻璃體出血、vitreous hemorrhage", "H44.0": "眼內炎、endophthalmitis", "H46": "視神經炎、optic neuritis", "H50": "斜視、strabismus", "H53.0": "弱視、amblyopia", "H52.2": "散光、astigmatism", "H52.0": "遠視、hyperopia", "H04.55": "鼻淚管阻塞、NLDO", "H04.2": "流眼淚、溢淚、epiphora", "H15.0": "鞏膜炎、scleritis", "H15.1": "上鞏膜炎、episcleritis",
    "H61.0": "耳軟骨膜炎", "H65": "中耳積水、OME、漿液性中耳炎", "H71": "膽脂瘤、cholesteatoma", "H90.3": "感音性聽力損失、SNHL", "H91.2": "突發性耳聾、突發性聽力喪失、sudden deafness、ISSHL、SSNHL", "H83.0": "內耳迷路炎、labyrinthitis", "H81.2": "前庭神經炎、vestibular neuritis", "J35.1": "扁桃腺肥大、tonsillar hypertrophy", "J35.2": "腺樣體肥大、adenoid hypertrophy",
    "J36": "扁桃腺周圍膿瘍、peritonsillar abscess", "J38.1": "聲帶息肉、vocal polyp", "J38.2": "聲帶結節、vocal nodule", "J38.0": "聲帶麻痺、vocal cord palsy", "R49.0": "聲音沙啞、沙啞、hoarseness", "R13.1": "吞嚥困難、dysphagia", "R43.0": "嗅覺喪失、anosmia", "R09.81": "鼻塞、nasal congestion", "R09.82": "鼻涕倒流、postnasal drip、PND",
    "J34.3": "鼻甲肥大、下鼻甲肥厚、turbinate hypertrophy", "J31.0": "慢性鼻炎、chronic rhinitis", "K01.1": "阻生齒、智齒、impacted tooth", "M26.6": "顳顎關節障礙、顳顎關節症候群、TMD、TMJ disorder",
    # 婦產、乳房
    "N92.0": "月經過多、menorrhagia", "N92.6": "月經不規則、月經不順、irregular menstruation", "N91.2": "無月經、停經、amenorrhea", "N93.9": "異常子宮出血、陰道出血、AUB、DUB", "N95.0": "停經後出血、postmenopausal bleeding", "N73.9": "骨盆腔發炎、骨盆腔炎、PID", "N84.0": "子宮內膜息肉、endometrial polyp", "N84.1": "子宮頸息肉、cervical polyp",
    "N80.1": "巧克力囊腫、子宮內膜異位瘤、endometrioma、chocolate cyst", "N80.0": "子宮肌腺症、子宮腺肌症、adenomyosis", "N87": "子宮頸上皮病變、子宮頸癌前病變、CIN", "N81": "子宮脫垂、骨盆器官脫垂、uterine prolapse、POP", "N72": "子宮頸炎、cervicitis", "N85.0": "子宮內膜增生、endometrial hyperplasia",
    "D27": "卵巢良性腫瘤、卵巢畸胎瘤、ovarian teratoma", "O00": "子宮外孕、ectopic pregnancy", "O20.0": "先兆性流產、threatened abortion", "O21": "孕吐、妊娠劇吐、hyperemesis gravidarum", "O60": "早產、preterm labor", "O44": "前置胎盤、placenta previa", "O80": "自然產、順產、NSD delivery", "O82": "剖腹產、cesarean section",
    "N61": "乳腺炎、乳房發炎、mastitis", "N60.1": "乳房纖維囊腫、fibrocystic breast", "N64.4": "乳房疼痛、mastalgia", "N62": "男性女乳症、乳房肥大、gynecomastia", "D05.1": "乳管原位癌、DCIS", "Z30": "避孕、contraception", "Z12.4": "子宮頸抹片、抹片、pap smear", "Z12.31": "乳房攝影、mammography",
    # 血液、腫瘤
    "D55.0": "蠶豆症、G6PD、G6PD deficiency", "D57": "鐮刀型貧血、sickle cell", "D59.1": "自體免疫性溶血性貧血、AIHA", "D61.81": "全血球低下、pancytopenia", "D72.819": "白血球過低、白血球低下、leukopenia", "D68.0": "類血友病、von Willebrand disease、VWD", "D65": "瀰漫性血管內凝血、DIC", "D75.1": "紅血球過多、polycythemia",
    "R16.1": "脾臟腫大、脾腫大、splenomegaly", "C17": "小腸癌", "C21": "肛門癌、anal ca", "C24": "膽管癌、壺腹癌、extrahepatic cholangiocarcinoma", "C49.9": "angiosarcoma、血管肉瘤", "C22.1": "肝內膽管癌、cholangiocarcinoma、intrahepatic cholangiocarcinoma", "C37": "胸腺癌、thymic ca", "D15.0": "胸腺瘤、thymoma", "C45": "間皮瘤、mesothelioma", "C48": "後腹腔惡性腫瘤", "C49": "軟組織肉瘤、肉瘤、sarcoma",
    "C40 C41": "骨癌、骨肉瘤、osteosarcoma", "C51": "外陰癌、vulvar ca", "C52": "陰道癌、vaginal ca", "C60": "陰莖癌、penile ca", "C74": "腎上腺癌", "C30 C31": "鼻腔癌、鼻竇癌", "C10": "口咽癌、oropharyngeal ca", "C09": "扁桃腺癌、tonsil ca", "C12 C13": "下咽癌、hypopharyngeal ca", "C07 C08": "唾液腺癌、腮腺癌、parotid ca", "C77": "淋巴結轉移、lymph node metastasis",
    "C80": "原發部位不明癌症、CUP", "C81": "何杰金氏淋巴瘤、Hodgkin", "C83.3": "瀰漫性大B細胞淋巴瘤、DLBCL", "C82": "濾泡性淋巴瘤、follicular lymphoma", "D47.2": "意義未明單株免疫球蛋白增高、MGUS", "D37 D38 D39 D40 D41 D44 D48": "性質未明腫瘤、行為未明腫瘤", "Z85": "癌症病史、history of cancer",
    # 感染、兒科、急診、其他
    "A02": "沙門氏菌感染、salmonella", "A08.0": "輪狀病毒腸炎、rotavirus", "A08.11": "諾羅病毒、norovirus", "A37": "百日咳、pertussis", "A38": "猩紅熱、scarlet fever", "A39": "腦膜炎雙球菌", "A75.3": "恙蟲病、scrub typhus", "A75": "斑疹傷寒、typhus", "A27": "鉤端螺旋體病、leptospirosis", "B17.1": "急性C型肝炎", "B26": "腮腺炎、mumps", "B05": "麻疹、measles", "B06": "德國麻疹、rubella",
    "B08.5": "皰疹性咽峽炎、herpangina", "B30.0": "流行性角結膜炎、EKC", "B44": "麴菌病、aspergillosis", "B45": "隱球菌病、cryptococcosis", "B50 B51 B52 B53 B54": "瘧疾、malaria", "B59": "肺囊蟲肺炎、PJP、PCP pneumonia", "B80": "蟯蟲、pinworm", "A74.9": "披衣菌感染、chlamydia infection", "R78.81": "菌血症、bacteremia", "R65.21": "敗血性休克、septic shock",
    "J12.1 J21.0": "呼吸道融合病毒、RSV", "M30.3": "川崎氏症、川崎病、Kawasaki", "R56.0": "熱性痙攣、febrile convulsion、febrile seizure", "P59": "新生兒黃疸、neonatal jaundice", "P07": "早產兒、prematurity", "Q21.0": "心室中膈缺損、VSD", "Q21.1": "心房中膈缺損、ASD", "Q25.0": "開放性動脈導管、PDA", "Q90": "唐氏症、Down syndrome", "Q35 Q36 Q37": "唇顎裂、兔唇、cleft lip、cleft palate",
    "Q66.0 Q66.89": "馬蹄足、clubfoot", "Q53": "隱睪症、cryptorchidism、undescended testis", "N39.44": "尿床、夜尿症、enuresis", "R53.1": "虛弱、全身無力、weakness、general weakness", "R53.81": "倦怠、全身不適、malaise", "R63.0": "食慾不振、食慾差、poor appetite、anorexia", "R63.5": "體重增加、weight gain", "R14.0": "腹脹、脹氣、abdominal distension、bloating", "R12": "火燒心、胃灼熱、heartburn",
    "R19.00": "腹部腫塊、abdominal mass", "R22.1": "頸部腫塊、neck mass", "R40.20": "昏迷、coma", "R41.0": "意識混亂、confusion", "R41.3": "記憶力減退、健忘、memory loss", "R41.82": "意識改變、consciousness change、AMS", "R26": "步態不穩、走路不穩、gait disturbance", "R29.6": "反覆跌倒、falls", "R45.851": "自殺意念、suicidal ideation", "R57.9": "休克、shock",
    "T67.0": "中暑、heat stroke", "T67.5": "熱衰竭、heat exhaustion", "T58": "一氧化碳中毒、CO intoxication", "T17": "異物梗塞、噎到、呼吸道異物", "T18": "吞入異物、食道異物、魚刺", "S09.90": "頭部外傷、head injury", "S13.4": "頸部扭傷、甩鞭症、落枕、whiplash", "S33.5": "腰部扭傷、閃到腰、lumbar sprain", "T07": "多處外傷、multiple trauma",
    "Z00.1": "嬰幼兒健康檢查、well baby", "Z02": "體檢、行政體檢", "Z20": "接觸傳染病、密切接觸者", "Z21": "無症狀HIV感染", "Z43 Z93": "造口照護、造口、ostomy、colostomy", "Z47": "骨科術後追蹤、拆除內固定、removal of implant", "Z51.5": "安寧療護、緩和醫療、palliative care、hospice", "Z79.01": "長期使用抗凝血劑、warfarin", "Z79.4": "長期使用胰島素、insulin use",
    "Z79.52": "長期使用類固醇、long term steroid", "Z79.899": "長期用藥、long term medication", "Z79.02": "長期使用抗血小板藥物", "Z79.82": "長期使用阿斯匹靈、aspirin use", "Z88.0": "青黴素過敏、盤尼西林過敏、penicillin allergy", "Z88": "藥物過敏史、drug allergy history", "Z90": "器官切除術後", "Z96.6": "人工關節、joint replacement、TKR、THR", "Z98.89": "手術後狀態、s/p operation", "Z74.0": "長期臥床、臥床、bedridden",
}

#: 同一種病有好幾個代碼時，最常用的那個排前面

#: 病歷常寫、官方名稱和英文索引都沒有，或索引給的不合用的寫法：整個詞就是這個意思時用這個代碼
MEANS = {
    "A04.72": "C. difficile colitis、CDI、pseudomembranous colitis", "A15.0": "pulmonary TB、pulmonary tuberculosis", "A18.2": "tuberculous lymphadenitis、TB lymphadenitis、scrofula、淋巴結核",
    "A41.9": "sepsis、敗血症", "A49.02": "MRSA infection", "A49.9": "bacterial infection", "A53.9": "syphilis", "A92.5": "Zika、Zika virus infection", "A98.4": "Ebola", "B18.1": "B型肝炎、B肝、慢性B型肝炎",
    "B18.2": "C型肝炎、C肝、慢性C型肝炎", "B20": "HIV、HIV infection、愛滋病", "B25.9": "CMV infection", "B27.90": "infectious mono、IM infection、傳染性單核球增多症", "B34.9": "viral infection、病毒感染", "B54": "malaria、瘧疾",
    "B96.81": "H. pylori infection、HP infection、幽門螺旋桿菌感染、Helicobacter pylori infection", "B97.4": "RSV infection", "C11.9": "NPC、nasopharyngeal carcinoma、鼻咽癌", "C22.0": "HCC、hepatoma",
    "C34.90": "lung adenocarcinoma、lung cancer、lung ca、肺腺癌、NSCLC、SCLC", "C41.9": "Ewing sarcoma、osteosarcoma、骨肉瘤", "C49.9": "sarcoma、soft tissue sarcoma、STS、hemangiosarcoma",
    "C49.A0": "GIST、gastrointestinal stromal tumor", "C49.A2": "gastric GIST、stomach GIST", "C54.1": "endometrial cancer、endometrial ca、子宮內膜癌", "C64.9": "RCC",
    "C71.9": "glioblastoma、GBM、brain tumor malignant", "C74.90": "neuroblastoma、神經母細胞瘤", "C78.00": "lung metastasis、lung mets、肺轉移", "C78.7": "liver metastasis、liver mets、肝轉移",
    "C79.31": "brain metastasis、brain mets、腦轉移", "C79.51": "bone metastasis、bone mets、骨轉移", "C83.30": "DLBCL", "C85.90": "lymphoma、淋巴瘤", "C91.00": "ALL leukemia", "C91.10": "CLL", "C92.00": "AML",
    "C92.10": "CML", "D13.7": "insulinoma、胰島素瘤", "D21.9": "leiomyoma", "D25.9": "uterine leiomyoma、uterine myoma、子宮平滑肌瘤", "D35.00": "pheochromocytoma、嗜鉻細胞瘤", "D46.9": "MDS、myelodysplastic syndrome",
    "D47.2": "MGUS", "D56.9": "地中海貧血、地中海型貧血、thalassemia", "D59.30": "HUS、hemolytic uremic syndrome", "D69.3": "ITP、immune thrombocytopenia", "D75.1": "secondary polycythemia",
    "E03.9": "hypothyroid、hypothyroidism、甲狀腺低下、甲狀腺功能低下", "E04.1": "thyroid nodule、甲狀腺結節", "E05.90": "hyperthyroid、hyperthyroidism、thyrotoxicosis", "E05.91": "thyroid storm、甲狀腺風暴",
    "E06.3": "Hashimoto disease、Hashimoto's disease、橋本氏甲狀腺炎", "E10.9": "T1DM、type 1 DM、type I DM、第一型糖尿病", "E11.00": "HHS、hyperosmolar hyperglycemic state", "E11.10": "DKA、diabetic ketoacidosis、糖尿病酮酸中毒",
    "E11.21": "diabetic nephropathy、DM nephropathy、糖尿病腎病變", "E11.22": "diabetic kidney disease、DKD、diabetic CKD", "E11.319": "diabetic retinopathy、DM retinopathy、糖尿病視網膜病變",
    "E11.40": "diabetic neuropathy、DM neuropathy、糖尿病神經病變", "E11.51": "diabetic PAD", "E11.65": "hyperglycemia due to DM、poorly controlled DM", "E11.9": "T2DM、type 2 DM、type II DM、第二型糖尿病",
    "E16.2": "hypoglycemia、低血糖", "E22.2": "SIADH", "E55.0": "rickets、佝僂病", "E55.9": "維生素D缺乏、vitamin D insufficiency", "E70.0": "phenylketonuria、PKU、苯酮尿症", "E78.00": "hypercholesterolemia、高膽固醇血症",
    "E78.1": "hypertriglyceridemia、高三酸甘油酯血症", "E83.42": "hypomagnesemia、低血鎂", "E87.20": "metabolic acidosis、代謝性酸中毒", "F10.20": "alcoholism、alcohol use disorder、AUD、酒癮", "F20.9": "schizophrenia、思覺失調症",
    "F31.9": "bipolar affective disorder、BAD、躁鬱症", "F32.9": "MDD、major depression、major depressive disorder、重度憂鬱症", "F33.9": "recurrent MDD", "F41.1": "GAD",
    "F42.9": "OCD、obsessive-compulsive disorder、強迫症", "F43.10": "PTSD、創傷後壓力症候群", "F45.8": "psychogenic pruritus", "F80.81": "stuttering、口吃", "F90.9": "ADHD、過動症", "F98.0": "遺尿症",
    "G12.21": "ALS、amyotrophic lateral sclerosis、漸凍人", "G30.9": "AD dementia", "G31.84": "MCI、mild cognitive impairment、輕度認知障礙", "G35": "MS、multiple sclerosis",
    "G36.0": "NMO、neuromyelitis optica、NMOSD", "G40.901": "status epilepticus、癲癇重積狀態", "G43.109": "migraine with aura", "G43.909": "migraine、偏頭痛", "G44.1": "vascular headache",
    "G47.33": "OSA、OSAS、睡眠呼吸中止症、阻塞性睡眠呼吸中止症", "G56.20": "cubital tunnel syndrome、ulnar neuropathy", "G56.30": "radial nerve palsy", "G57.10": "meralgia paresthetica", "G57.50": "tarsal tunnel syndrome",
    "G61.81": "CIDP", "G70.00": "MG、myasthenia gravis、重症肌無力", "G91.2": "NPH、normal pressure hydrocephalus", "G91.9": "水腦症", "H02.409": "ptosis、眼瞼下垂", "H04.129": "dry eye disease、乾眼症",
    "H25.9": "senile cataract", "H26.9": "cataract、白內障", "H35.3190": "dry AMD", "H35.3290": "wet AMD", "H35.349": "macular hole、黃斑部裂孔", "H40.9": "青光眼", "H43.399": "floaters、vitreous floaters、飛蚊症",
    "H50.9": "斜視、squint", "H61.20": "cerumen、耳垢栓塞、earwax", "H69.80": "eustachian tube dysfunction、ETD、耳咽管功能障礙", "H72.90": "tympanic membrane perforation、eardrum perforation、耳膜破裂、耳膜穿孔",
    "H81.10": "BPPV、良性陣發性姿勢性眩暈、耳石脫落", "H90.2": "CHL、conductive hearing loss", "H90.3": "SNHL、sensorineural hearing loss、感音性聽力障礙", "H91.10": "presbycusis、老年性聽力障礙", "H92.09": "otalgia、耳痛",
    "I06.0": "rheumatic aortic stenosis", "I10": "essential hypertension、高血壓病", "I21.4": "NSTEMI、非ST段上升心肌梗塞", "I21.9": "heart attack、心肌梗塞、acute MI", "I25.10": "CAD、coronary heart disease、CHD",
    "I25.2": "old MI、OMI、陳舊性心肌梗塞", "I34.0": "mitral regurgitation、MR、二尖瓣逆流", "I35.0": "aortic stenosis", "I35.1": "aortic regurgitation、aortic insufficiency", "I36.1": "tricuspid regurgitation、三尖瓣逆流",
    "I42.2": "HCM、hypertrophic cardiomyopathy、肥厚性心肌病變", "I44.2": "complete AV block、CAVB、third degree AV block", "I44.30": "AV block、AVB、atrioventricular block、房室傳導阻滯", "I45.6": "WPW syndrome、WPW",
    "I48.91": "atrial fibrillation、Af", "I48.92": "atrial flutter、AFL、心房撲動", "I49.1": "APC、PAC、atrial premature contraction", "I49.9": "arrhythmia、心律不整", "I50.20": "HFrEF、systolic heart failure",
    "I50.30": "HFpEF、diastolic heart failure", "I50.9": "CHF、心臟衰竭、心衰竭", "I61.9": "ICH、intracerebral hemorrhage、腦出血、hemorrhagic stroke、出血性中風",
    "I63.9": "stroke、CVA、中風、腦中風、ischemic stroke、缺血性中風、腦梗塞、cerebral infarction", "I67.1": "cerebral aneurysm、腦動脈瘤", "I71.40": "AAA、abdominal aortic aneurysm、腹主動脈瘤", "I71.9": "aortic aneurysm、主動脈瘤",
    "I73.9": "PAD、PAOD、peripheral arterial disease、周邊動脈疾病", "I77.6": "arteritis", "I82.409": "深層靜脈栓塞、深部靜脈栓塞、深層靜脈血栓", "J02.9": "acute pharyngitis、急性咽喉炎、急性咽炎、喉嚨發炎", "J15.9": "bacterial pneumonia",
    "J18.0": "bronchopneumonia", "J18.9": "CAP、community acquired pneumonia、HAP、hospital acquired pneumonia", "J30.9": "AR、allergic rhinitis、過敏性鼻炎", "J32.9": "鼻竇炎、sinusitis",
    "J38.00": "vocal cord palsy、聲帶麻痺", "J44.1": "AECOPD、COPD with acute exacerbation、acute exacerbation of COPD、慢性阻塞性肺病急性發作",
    "J45.901": "asthma with acute exacerbation、acute exacerbation of asthma、asthma attack、氣喘急性發作", "J45.909": "bronchial asthma、支氣管氣喘", "J69.0": "aspiration pneumonia、吸入性肺炎",
    "J84.9": "ILD、interstitial lung disease、間質性肺病", "J98.11": "atelectasis、肺塌陷", "K11.7": "xerostomia、口乾症", "K21.9": "胃食道逆流疾病、GERD without esophagitis",
    "K22.6": "Mallory-Weiss tear、Mallory-Weiss syndrome", "K25.9": "gastric ulcer", "K26.9": "duodenal ulcer", "K52.9": "acute gastroenteritis、gastroenteritis", "K57.30": "colon diverticulosis、大腸憩室",
    "K58.9": "IBS、大腸激躁症", "K63.5": "colon polyp、大腸息肉", "K65.2": "SBP、spontaneous bacterial peritonitis", "K68.12": "psoas abscess、iliopsoas abscess",
    "K70.30": "alcoholic cirrhosis、alcoholic liver cirrhosis", "K74.60": "LC、liver cirrhosis", "K75.9": "hepatitis、肝炎", "K76.0": "NAFLD、NASH、MASLD",
    "K80.20": "gallstone、gallbladder stone、GB stone、cholelithiasis、膽結石、膽囊結石", "K83.1": "biliary obstruction、obstructive jaundice", "K92.2": "GI bleeding、GIB、UGIB、LGIB、腸胃道出血",
    "L56.0": "phototoxic dermatitis", "L56.1": "photoallergic dermatitis", "L65.8": "traction alopecia", "L66.3": "dissecting cellulitis of scalp、dissecting cellulitis",
    "L73.8": "sebaceous hyperplasia", "L81.9": "hyperpigmentation、hypopigmentation、色素沉著", "M06.4": "inflammatory polyarthritis", "M06.9": "rheumatoid arthritis、RA、類風濕性關節炎",
    "M08.00": "juvenile idiopathic arthritis、JIA、juvenile rheumatoid arthritis、JRA、幼年型關節炎", "M16.9": "hip OA、OA hip、coxarthrosis", "M17.9": "knee OA、OA knee、gonarthrosis、osteoarthritis of knee、膝關節炎",
    "M19.90": "OA、osteoarthritis、退化性關節炎", "M1A.9XX1": "gouty tophi、tophaceous gout、gout with tophi、tophi、痛風石、gouty tophus", "M30.1": "EGPA、Churg-Strauss syndrome",
    "M31.19": "TTP、thrombotic thrombocytopenic purpura", "M31.30": "GPA、granulomatosis with polyangiitis、Wegener granulomatosis", "M31.6": "giant cell arteritis、GCA、temporal arteritis、巨細胞動脈炎",
    "M31.7": "MPA、microscopic polyangiitis", "M35.00": "Sjögren syndrome、Sjogren syndrome", "M35.1": "MCTD、mixed connective tissue disease",
    "M35.9": "CTD、UCTD、undifferentiated connective tissue disease", "M45.9": "AS、ankylosing spondylitis", "M47.812": "cervical spondylosis、C-spine spondylosis",
    "M47.816": "lumbar spondylosis、L-spine spondylosis", "M48.061": "lumbar spinal stenosis、腰椎狹窄", "M50.20": "cervical HIVD、頸椎椎間盤突出", "M51.26": "HIVD、herniated intervertebral disc、椎間盤突出",
    "M54.12": "cervical radiculopathy、頸椎神經根病變", "M54.16": "lumbar radiculopathy、腰椎神經根病變", "M54.2": "neck pain、cervicalgia、頸痛", "M54.50": "LBP、low back pain、下背痛", "M65.30": "trigger finger、板機指",
    "M75.100": "rotator cuff tear、旋轉肌撕裂", "M75.40": "impingement syndrome of shoulder、shoulder impingement", "M79.10": "myalgia、肌肉痛", "M79.18": "myofascial pain syndrome、MPS、肌筋膜疼痛症候群",
    "M80.08XA": "osteoporotic compression fracture", "M81.0": "osteoporosis、骨質疏鬆", "M87.9": "avascular necrosis、AVN、缺血性骨壞死", "N01.9": "RPGN、rapidly progressive glomerulonephritis",
    "N04.0": "minimal change disease、MCD", "N05.1": "FSGS、focal segmental glomerulosclerosis", "N05.2": "membranous nephropathy、membranous glomerulonephritis、MGN", "N13.30": "腎水腫", "N18.6": "ESRD、末期腎病",
    "N19": "renal failure、腎衰竭、腎功能衰竭", "N20.1": "ureteral stone、ureter stone、輸尿管結石", "N39.0": "urosepsis、泌尿道感染", "N39.3": "SUI、stress urinary incontinence、應力性尿失禁", "N39.41": "urge incontinence、急迫性尿失禁",
    "N40.0": "BPH、benign prostatic hyperplasia、良性攝護腺肥大", "N40.1": "BPH with LUTS", "N43.3": "陰囊水腫", "N73.9": "PID、pelvic inflammatory disease、骨盆腔發炎", "N75.0": "Bartholin cyst、Bartholin's cyst、巴氏腺囊腫",
    "N80.129": "endometrioma", "N80.9": "子宮內膜異位症、endometriosis", "N81.4": "uterine prolapse、子宮脫垂", "N83.209": "ovarian cyst、卵巢囊腫", "N93.9": "AUB、abnormal uterine bleeding",
    "N94.3": "PMS、premenstrual syndrome、經前症候群", "N95.0": "postmenopausal bleeding、停經後出血", "O13.9": "gestational hypertension", "O14.90": "preeclampsia、子癇前症", "O24.419": "GDM、gestational diabetes",
    "O45.90": "placental abruption、abruptio placentae、胎盤早期剝離", "Q28.2": "AVM of brain、cerebral AVM", "Q35.9": "cleft palate、顎裂", "Q44.2": "biliary atresia、膽道閉鎖", "Q54.9": "hypospadias、尿道下裂",
    "R15.9": "fecal incontinence、大便失禁", "E60": "zinc deficiency、缺鋅", "R04.2": "hemoptysis、咳血", "N12": "pyelonephritis、腎盂腎炎", "M14.60": "Charcot joint、Charcot arthropathy", "N94.819": "vulvodynia", "H34.8190": "CRVO、central retinal vein occlusion", "H34.8390": "BRVO、branch retinal vein occlusion", "R32": "urinary incontinence、尿失禁", "R65.21": "septic shock、敗血性休克", "R91.1": "lung nodule、pulmonary nodule、SPN、肺結節", "U07.1": "COVID、COVID-19 infection、新冠肺炎、新冠",
}
#: 「testicular cancer」「cancer of testis」「testicular ca」：官方索引的癌症另成一張表，這裡補常見的
_CANCERS = {
    "C02.9": "tongue", "C06.9": "oral/mouth/oral cavity", "C07": "parotid", "C10.9": "oropharyngeal/oropharynx", "C11.9": "nasopharyngeal/nasopharynx", "C13.9": "hypopharyngeal/hypopharynx",
    "C15.9": "esophageal/esophagus", "C16.9": "gastric/stomach", "C17.9": "small bowel/small intestine", "C18.9": "colon/colorectal", "C20": "rectal/rectum", "C21.0": "anal/anus", "C22.9": "liver", "C23": "gallbladder", "C24.0": "bile duct",
    "C25.9": "pancreatic/pancreas", "C32.9": "laryngeal/larynx", "C34.90": "lung/bronchogenic", "C50.919": "breast", "C51.9": "vulvar/vulva", "C52": "vaginal/vagina", "C53.9": "cervical/cervix", "C54.1": "endometrial/endometrium", "C55": "uterine/uterus",
    "C56.9": "ovarian/ovary", "C60.9": "penile/penis", "C61": "prostate/prostatic", "C62.90": "testicular/testis", "C64.9": "renal/kidney", "C65.9": "renal pelvis", "C66.9": "ureteral/ureter", "C67.9": "bladder", "C68.0": "urethral/urethra",
    "C73": "thyroid", "C74.90": "adrenal", "C44.90": "skin",
}
for _code, _sites in _CANCERS.items():
    MEANS[_code] = "、".join([*filter(None, [MEANS.get(_code)]), *(f"{_site} {_kind}" for _site in _sites.split("/") for _kind in ("cancer", "carcinoma")),
                             *(f"cancer of {_site}" for _site in _sites.split("/")), *(f"cancer of the {_site}" for _site in _sites.split("/"))])
for _code, _names in MEANS.items():
    ALIASES[_code] = f"{ALIASES[_code]}、{_names}" if _code in ALIASES else _names
#: 這幾個字在索引裡是別的意思，照俗名表
NOT_FROM_INDEX = frozenset(("shingles", "bph", "pad", "thrush", "secondary syphilis"))

COMMON = ("I10 E11.9 E78.5 E78.00 N18.9 I25.10 I48.91 I50.9 I63.9 J44.9 J45.909 K21.9 K74.60 G40.909 F03.90 G47.00 F32.A F32.9 F41.9 A41.9 D69.6 D50.9 "
          "J11.1 J18.9 N39.0 N40.0 M06.9 M10.9 M19.90 M17.9 M81.0 M45.9 M51.26 M54.50 M54.30 K40.90 K46.9 K80.20 K29.70 K25.9 K26.9 K27.9 K58.9 K59.00 K50.90 K51.90 K64.9 "
          "C34.90 C50.919 C22.0 C18.9 C16.9 C15.9 C25.9 C56.9 C67.9 C64.9 C85.90 C95.90 C06.9 E05.90 E03.9 D25.9 N80.9 I21.9 I20.9 I82.409 I26.99 G43.909 F33.9 F31.9 F20.9 "
          "J01.90 J32.9 J03.90 J02.9 J30.9 H26.9 H40.9 H10.9 H66.90 R10.9 R11.2 N20.0 N17.9 N18.6").split()


#: 左邊分類最下面的「其他科別」；`first` 是常見的，`rest` 是這一科大致的範圍
CHAPTER: tuple[str, tuple[Section, ...]] = ("其他科別", (
    Section("內分泌與代謝", "E11.9 E10.9 E78.5 E78.00 E78.1 E05.90 E03.9 E04.1 E04.9 E06.3 E66.9 R73.03 E16.2 E87.6 E87.1 E55.9 E88.81", "E0 E1 E2 E3 E4 E5 E6 E7 E8"),
    Section("心臟血管", "I10 I25.10 I20.9 I21.9 I50.9 I48.91 I49.9 I34.0 I34.1 I35.0 I63.9 I73.9 I82.409 I83.90 I26.99 R00.2 K64.9", "I"),
    Section("胸腔", "J45.909 J44.9 J18.9 J20.9 J06.9 J11.1 J43.9 J47.9 J90 J93.9 J84.9 A15.0 R05.9 R91.1 R06.00", "J0 J1 J2 J4 J6 J7 J8 J9 A15 A31"),
    Section("腸胃肝膽", "K21.9 K29.70 K25.9 K26.9 K30 K58.9 K59.00 K50.90 K51.90 K52.9 K35.80 K40.90 K57.90 K63.5 B18.1 B18.2 K74.60 K76.0 K80.20 K81.9 K85.90 K92.2 B96.81", "K2 K3 K4 K5 K6 K7 K8 K9 B15 B16 B17 B18"),
    Section("腎臟泌尿", "N18.9 N18.6 N17.9 N04.9 N39.0 N30.90 N10 N20.0 N20.1 N40.0 N40.1 N41.9 N52.9 N32.81 R31.9 R80.9 N28.1", "N0 N1 N2 N3 N4 N5"),
    Section("神經", "G40.909 G43.909 G44.209 R51.9 R42 G20 G30.9 F03.90 I63.9 I61.9 G45.9 G47.00 G47.33 G56.00 G51.0 G50.0 G62.9 G70.00 G35 R55 R20.2", "G I60 I61 I62 I63 I67 I69"),
    Section("精神", "F32.A F33.9 F31.9 F41.9 F41.1 F41.0 F20.9 F42.9 F43.10 F43.20 F90.9 F84.0 F10.20 F17.200 F51.01", "F"),
    Section("骨科與復健", "M17.9 M16.9 M19.90 M54.50 M54.2 M54.30 M51.26 M48.061 M47.816 M81.0 M75.00 M75.100 M65.4 M65.30 M77.10 M72.2 M25.50 M41.9 M20.10", "M12 M13 M14 M15 M16 M17 M18 M19 M2 M4 M5 M6 M7 M8 M9"),
    Section("風濕免疫", "M06.9 M05.9 M45.9 M32.9 M35.00 M10.9 E79.0 M35.3 M79.7 M33.90 M34.9 L40.50 M31.30 D68.61", "M0 M1A M10 M11 M3 M45 M46"),
    Section("眼科", "H26.9 H40.9 H10.9 H04.129 H52.10 H52.209 H52.4 H00.019 H00.19 H16.9 H11.009 H20.9 H33.20 H35.30 H43.399", "H0 H1 H2 H3 H4 H50 H51 H52 H53 H54 H55 H57 H59"),
    Section("耳鼻喉", "J30.9 J32.9 J01.90 J02.9 J03.90 J34.2 J33.9 H66.90 H60.90 H61.20 H93.19 H91.90 H81.10 H81.09 R04.0 R49.0", "H6 H7 H8 H9 J0 J3"),
    Section("婦產", "D25.9 N80.9 E28.2 N76.0 N94.6 N92.0 N92.6 N91.2 N93.9 N95.1 N83.209 N73.9 N97.9 Z33.1 Z34.90 O24.419 N63.0 N60.19", "N6 N7 N8 N9 O"),
    Section("血液與腫瘤", "D50.9 D64.9 D56.9 D69.6 D70.9 C34.90 C50.919 C22.0 C18.9 C20 C16.9 C15.9 C25.9 C61 C53.9 C56.9 C67.9 C64.9 C73 C11.9 C06.9 C85.90 C90.00 C95.90 C79.51", "C0 C1 C2 C3 C5 C6 C7 C8 C9 D1 D3 D4 D5 D6 D7"),
    Section("感染", "A41.9 A09 B34.9 U07.1 A90 A15.0 B02.9 B20 A53.9 B37.9 A49.9 A49.02 B27.90 A75.3 M86.9", "A B U07"),
    Section("兒科與先天", "R56.00 J21.9 J05.0 B08.4 B08.5 A38.9 M30.3 P59.9 Q21.0 Q21.10 Q25.0 Q90.9 R62.50 F88 E30.1 N39.44", "P Q"),
    Section("骨折與外傷", "S06.0X0A S42.009A S52.509A S22.39XA S72.009A S82.899A S92.909A S62.90XA S93.409A S83.519A S13.4XXA S33.5XXA S09.90XA T07.XXXA T67.01XA", ""),
    Section("症狀", "R50.9 R51.9 R42 R05.9 R07.9 R10.9 R11.2 R19.7 R53.83 R60.9 R63.4 R59.9 R00.2 R06.00 R17 R55", "R"),
    Section("檢查與狀態", "Z00.00 Z23 Z09 Z48.00 Z51.11 Z51.0 Z99.2 Z94.0 Z95.0 Z95.5 Z79.4 Z79.01 Z79.52 Z79.899 Z87.891 Z88.0", "Z"),
))
