"""眼科、耳鼻喉、牙科病歷常寫的病名：一行一個代碼（沒寫哪一側的那個），後面是說法（分號隔開）；左右、分期由 `eyeent.py` 換。

`MANY` 是一個說法有兩種以上可能的：讀到時列成「不確定」，不勾。逐條對過健保署碼表和官方索引。
"""

NAMES: str = """
A69.1 necrotizing gingivitis; 急性壞死性潰瘍性牙齦炎; 壞死性潰瘍性牙齦炎; 奮森氏咽峽炎
B00.2 HSV gingivostomatitis; 疱疹性齒齦口炎; 皰疹性齒齦口炎; 疱疹性口齦炎; 皰疹性牙齦口腔炎; 疱疹性口腔炎
B00.52 dendritic ulcer; 疱疹性角膜炎; 皰疹性角膜炎; 單純疱疹性角膜炎; 樹枝狀角膜炎; 單純皰疹性角膜炎
B00.53 HSV conjunctivitis
B02.21 Hunt syndrome; 耳帶狀疱疹; 耳帶狀皰疹
B30.0 流行性角膜結膜炎; 紅眼症
B30.1 腺病毒結膜炎
B30.2 咽結膜熱
B30.3 出血性結膜炎; 急性出血性結膜炎
B36.9 fungal otitis externa; mycotic otitis externa; 耳黴菌症; 黴菌性外耳炎; 黴菌性外耳道炎; 耳黴菌感染; 外耳道黴菌感染; 耳黴症
B37.0 oral candida infection; pseudomembranous candidiasis; erythematous candidiasis; oral candidosis
B49 fungus ball of maxillary sinus; sinus fungus ball; fungal sinusitis; fungal ball of sinus; 黴菌性鼻竇炎; 鼻竇黴菌球
B60.13 Acanthamoeba keratitis; 棘阿米巴角膜炎
C01 tongue base cancer; base of tongue cancer; tongue base SCC; SCC of tongue base; 舌根癌
C02.1 tongue border cancer; lateral tongue cancer; SCC of lateral tongue; lateral tongue SCC; tongue lateral border SCC; tongue SCC, lateral border; tongue cancer, lateral border; SCC of lateral border of tongue
C03.0 SCC of upper gingiva; SCC, upper gingiva; upper gum SCC; 上牙齦癌; 上齒齦癌
C03.1 SCC of lower gingiva; SCC, lower gingiva; lower gum SCC; 下牙齦癌; 下齒齦癌
C03.9 gingival carcinoma
C04.9 SCC of mouth floor; mouth floor SCC; SCC of floor of mouth; floor of mouth SCC; 口底癌; 口腔底癌
C05.0 SCC of hard palate; hard palate SCC; 硬顎癌
C05.1 SCC of soft palate; soft palate SCC; 軟顎癌
C05.9 palate cancer; palatal SCC; 上顎癌
C06.0 SCC of buccal mucosa; squamous cell carcinoma of buccal mucosa; buccal carcinoma
C06.2 retromolar cancer; retromolar trigone cancer; retromolar SCC; retromolar trigone SCC; 臼齒後三角癌; 磨牙後區癌
C09.9 tonsillar SCC; tonsillar carcinoma; 扁桃癌; 扁桃體癌
C11.9 NP cancer
C12 pyriform sinus SCC; SCC of pyriform sinus; 梨狀窩癌
C31.0 maxillary sinus SCC; 上頷竇癌
C32.0 glottic cancer; glottic SCC; glottic carcinoma; vocal cord cancer; vocal cord SCC; 聲門癌; 聲帶癌
C32.1 supraglottic cancer; supraglottic SCC; supraglottic carcinoma; 聲門上癌
D10.0 lip fibroma; fibroma of lip; papilloma of lip
D10.1 tongue fibroma; papilloma of tongue; tongue papilloma; fibroma of tongue
D10.30 oral papilloma; benign tumor of oral cavity; 口腔乳突瘤; 口腔良性腫瘤
D10.39 oral fibroma; irritation fibroma; traumatic fibroma of oral mucosa; buccal fibroma; fibroma of buccal mucosa; irritative fibroma; 口腔纖維瘤; 刺激性纖維瘤
D11.0 pleomorphic adenoma of parotid gland; parotid pleomorphic adenoma; Warthin's tumor of parotid gland; Warthin tumor of parotid; parotid Warthin tumor; Warthin's tumor, parotid; Warthin tumor, parotid; 腮腺多形性腺瘤; 腮腺混合瘤
D11.7 pleomorphic adenoma of submandibular gland; benign tumor of submandibular gland
D11.9 pleomorphic adenoma; Warthin's tumor; Warthin tumor
D14.0 inverted papilloma of nose; sinonasal inverted papilloma; inverted papilloma; nasal papilloma; 反轉性乳突瘤; 鼻腔乳突瘤
D14.1 laryngeal papilloma; recurrent respiratory papillomatosis; laryngeal papillomatosis; 喉乳突瘤; 喉乳頭狀瘤; 喉部乳突瘤
D16.4 ameloblastoma of maxilla; maxilla ameloblastoma; osteoma of maxilla
D16.5 mandible ameloblastoma; mandibular ameloblastoma; compound odontoma; complex odontoma; osteoma of mandible; keratocystic odontogenic tumor; 齒瘤; 造釉母細胞瘤; 牙瘤
D31.00 結膜痣
D31.30 choroidal nevus; 脈絡膜痣
D33.3 前庭神經鞘瘤
E05.00 thyroid eye disease; thyroid associated orbitopathy; thyroid-associated ophthalmopathy; Graves orbitopathy; 甲狀腺眼疾; 甲狀腺眼病變; 甲狀腺凸眼症
F45.8 globus sensation; globus pharyngeus; globus; globus hystericus; 梅核氣
G47.33 阻塞型睡眠呼吸中止症; 阻塞型睡眠呼吸中止; 睡眠呼吸中止症; 阻塞型睡眠呼吸暫停
G47.63 sleep bruxism; nocturnal bruxism; 夜間磨牙; 夜間磨牙症; 睡眠磨牙; 睡眠磨牙症
G51.0 peripheral facial palsy; 顏面神經失調; 周邊性顏面神經麻痺; 7th CN palsy; facial nerve weakness
H00.019 eyelid hordeolum; hordeolum of eyelid; lid hordeolum
H00.029 internal stye; 內針眼; hordeolum internum; 內麥粒腫
H00.039 lid abscess; 眼瞼膿瘍
H00.19 meibomian gland cyst; 霰粒種; lid chalazion
H01.009 lid margin blepharitis; 瞼緣發炎; 眼皮發炎; marginal blepharitis; 瞼緣炎
H01.029 squamous blepharitis; seborrheic blepharitis
H02.009 lid entropion; eyelid entropion; 眼瞼內翻症; 眼皮內翻; entropion; 眼瞼內翻
H02.039 senile entropion; 老年性眼瞼內翻
H02.059 睫毛倒插
H02.109 lid ectropion; 眼皮外翻; ectropion
H02.209 眼瞼閉合不全
H02.409 blepharoptosis; lid ptosis; acquired ptosis; 眼皮下垂; 提眼瞼肌無力
H02.419 mechanical ptosis
H02.429 myogenic ptosis
H02.439 neurogenic ptosis; paralytic ptosis
H02.839 redundant eyelid skin; blepharochalasis senilis; 眼皮鬆垂
H02.889 meibomitis; meibomianitis; 瞼板腺阻塞; 瞼板腺炎; 麥氏腺功能障礙; 瞼板腺功能不全; meibomian gland dysfunction; 瞼板腺功能障礙
H04.129 aqueous deficient dry eye; 乾眼; 乾燥性眼睛; 眼睛乾燥症
H04.209 tearing; watery eye; watery eyes; 流淚症
H04.309 淚囊炎
H04.329 急性淚囊炎
H04.339 lacrimal canaliculitis; 淚小管炎
H04.419 慢性淚囊炎
H04.549 canaliculitis stenosis; canalicular stenosis
H04.569 punctal stenosis; 淚點狹窄
H05.019 眼窩蜂窩性組織炎; 眼窩蜂窩組織炎; 眼眶蜂窩組織炎; 眼眶蜂窩性組織炎
H10.10 seasonal allergic conjunctivitis; 過敏性結膜炎; 季節性過敏性結膜炎
H10.30 acute bacterial conjunctivitis; bacterial conjunctivitis; 細菌性結膜炎; 急性細菌性結膜炎
H10.419 giant papillary conjunctivitis; 巨大乳突性結膜炎; 巨乳頭結膜炎; 巨乳突性結膜炎
H10.45 atopic keratoconjunctivitis; perennial allergic conjunctivitis; 常年性過敏性結膜炎; 慢性過敏性結膜炎
H11.009 pterygia; 翼狀胬肉; 翼狀膜; 翼狀贅肉
H11.069 復發性翼狀胬肉; 復發翼狀贅片; 復發性翼狀贅片
H11.129 conjunctival lithiasis; conjunctival stone; conjunctival stones; 結膜結石; 眼結石; conjunctival concretion; conjunctival concretions
H11.159 pingueculitis; 瞼裂斑炎; 結膜黃斑; 瞼裂斑
H11.30 subconj hemorrhage; subconjunctival bleeding
H11.429 conjunctival edema; chemosis; 結膜水腫
H11.449 conjunctival cyst; 結膜囊腫
H11.829 conjunctivochalasis; 結膜鬆弛
H15.019 前鞏膜炎
H15.039 後鞏膜炎
H15.109 表層鞏膜炎; 鞏膜表層炎
H15.129 結節性上鞏膜炎
H16.009 bacterial corneal ulcer; 細菌性角膜潰瘍; 角膜感染潰瘍; K ulcer; infectious corneal ulcer
H16.019 central corneal ulcer; 中央角膜潰瘍
H16.049 marginal corneal ulcer; marginal keratitis; 邊緣性角膜潰瘍
H16.079 perforated corneal ulcer; corneal ulcer with perforation; 角膜潰瘍穿孔
H16.129 絲狀角膜炎
H16.139 光照性角膜炎; 電光性眼炎; 雪盲
H16.149 superficial punctate keratopathy; punctate epithelial erosion; punctate keratopathy; punctate epithelial erosions; 點狀角膜病變; 淺層點狀角膜病變; 表淺性點狀角膜炎; 點狀角膜炎; 淺層點狀角膜炎
H16.219 lagophthalmic keratopathy; 暴露性角膜病變; 暴露性角膜炎
H16.229 keratoconjunctivitis sicca; 乾燥性角結膜炎
H16.239 neurotrophic keratitis; neurotrophic keratopathy; 神經營養性角膜炎; 神經營養性角膜病變
H16.269 春季型角結膜炎
H16.309 角膜實質炎
H16.409 角膜新生血管
H17.819 minor corneal opacity
H17.9 corneal opacity; corneal scar; corneal leukoma; 角膜白斑; 角膜結疤; 角膜疤痕; 角膜混濁
H18.10 pseudophakic bullous keratopathy; aphakic bullous keratopathy; 水皰性角膜病變; 大泡性角膜病變; 水泡性角膜病變; 大皰性角膜病變
H18.20 K edema
H18.429 帶狀角膜病變
H18.459 nodular corneal degeneration
H18.509 角膜失養症
H18.519 Fuchs endothelial corneal dystrophy; 福氏角膜失養症; 福克斯角膜內皮失養症; Fuchs' corneal dystrophy; 福氏角膜內皮失養症
H18.839 反覆性角膜糜爛; 復發性角膜上皮糜爛; 復發性角膜糜爛
H20.00 急性葡萄膜炎; 急性虹膜炎; 急性前葡萄膜炎; 急性虹彩炎; 急性虹膜睫狀體炎
H20.029 recurrent acute anterior uveitis; recurrent anterior uveitis; 復發性前葡萄膜炎; 復發性虹彩炎
H20.059 前房蓄膿
H20.10 granulomatous anterior uveitis; 慢性前葡萄膜炎; 慢性葡萄膜炎; 慢性虹膜炎; chronic anterior uveitis; 慢性虹彩炎
H20.819 Fuchs uveitis
H20.829 Vogt-Koyanagi-Harada syndrome; Harada disease; 原田氏病; Vogt-Koyanagi-Harada disease; 原田氏症
H20.9 色素膜炎
H21.00 前房積血
H21.1X9 iris neovascularization; 虹膜新生血管; 虹膜紅變
H21.529 goniosynechiae; peripheral anterior synechiae
H21.549 posterior synechiae; posterior synechia; 虹膜後沾黏
H25.019 age-related cortical cataract; cortical cataract; 皮質型白內障; 老年性皮質性白內障; 皮質性白內障
H25.039 anterior subcapsular cataract; ASC cataract; anterior subcapsular opacity; 前囊下白內障
H25.049 posterior subcapsular cataract; PSC cataract; posterior subcapsular opacity; posterior subcapsular age-related cataract; 後囊下混濁; 後囊性白內障; 後囊下型白內障; 後極白內障; 後囊下白內障
H25.099 mature senile cataract; total cataract; white cataract; mature cataract; immature senile cataract; 成熟期白內障; 初發性白內障; 早期老年性白內障; 成熟白內障
H25.10 nuclear sclerotic cataract; nuclear sclerosis; NS cataract; 核硬化性白內障; 核質性白內障; 老年性核性白內障; 老年核性白內障; 核型白內障; nuclear cataract; 核性白內障
H25.20 過熟期白內障; 過熟白內障
H25.819 combined forms of age-related cataract; mixed type cataract; combined type cataract; 混合型老年性白內障; 混合性白內障; mixed cataract; combined cataract; mixed type senile cataract; 混合型白內障
H25.9 年齡相關性白內障
H26.009 developmental cataract; 青少年白內障; 早發性白內障
H26.30 steroid-induced cataract; steroid induced cataract; 類固醇性白內障; 藥物性白內障
H26.40 posterior capsular opacity; posterior capsule opacity; 後發性白內障; 次發性白內障; 二次白內障
H27.00 aphakic; 無晶體眼; 無水晶體
H27.10 dislocated lens
H27.119 subluxated lens; ectopia lentis; 水晶體半脫位; 水晶體脫位不全
H30.20 intermediate uveitis; pars planitis; 中間葡萄膜炎
H30.90 脈絡膜炎; 後葡萄膜炎
H33.009 rhegmatogenous retinal detachment; rhegmatogenous RD; 裂孔性視網膜剝離; 孔源性視網膜剝離
H33.109 retinoschisis; 視網膜分裂症
H33.20 exudative RD; serous RD; exudative retinal detachment; 滲出性視網膜剝離; 視網膜脫離
H33.309 retinal tear; retinal break; retinal breaks; 視網膜破孔; 視網膜裂孔; 視網膜破洞
H33.319 horseshoe tear of retina; horseshoe tear; flap tear; horseshoe retinal tear; retinal horseshoe tear; 馬蹄型裂孔; 馬蹄形裂孔; 視網膜馬蹄形裂孔
H33.329 retinal hole; retinal round hole; atrophic retinal hole; atrophic hole; round hole; 視網膜圓孔; 視網膜萎縮孔
H33.40 tractional retinal detachment; tractional RD; traction RD; 牽拉性視網膜剝離; traction retinal detachment
H34.10 視網膜中心動脈阻塞
H34.239 分支視網膜動脈阻塞; 視網膜動脈分支阻塞; 視網膜分支動脈阻塞
H34.8190 CRVO with ME; 視網膜中央靜脈阻塞合併黃斑部水腫; 視網膜中央靜脈阻塞併黃斑部水腫; central retinal vein occlusion with macular edema
H34.8192 中心視網膜靜脈阻塞; 視網膜中心靜脈阻塞
H34.8390 視網膜分支靜脈阻塞合併黃斑部水腫; 視網膜分支靜脈阻塞併黃斑部水腫; branch retinal vein occlusion with macular edema
H34.8392 分支視網膜靜脈阻塞; 視網膜靜脈分支阻塞
H34.9 retinal vascular occlusion
H35.039 高血壓視網膜病變; 高血壓性視網膜病變
H35.049 retinal macroaneurysm
H35.059 retinal neovascularization; 視網膜新生血管
H35.069 retinal vasculitis; retinal periphlebitis; 視網膜血管炎
H35.109 早產兒視網膜病變
H35.30 黃斑部退化病變; 老年性黃斑退化
H35.3190 dry type AMD; atrophic AMD; nonexudative AMD; non-exudative AMD; nonexudative age-related macular degeneration; nonexudative macular degeneration; 乾性老年性黃斑部病變; 乾性老年性黃斑部退化; 乾性黃斑部退化; 乾性黃斑部病變; 乾性黃斑部退化症; 乾性老年黃斑部病變
H35.3290 wet type AMD; exudative AMD; neovascular AMD; nAMD; exudative age-related macular degeneration; exudative macular degeneration; 濕性老年性黃斑部病變; 濕性老年性黃斑部退化; 濕性黃斑部退化; 濕性黃斑部病變; 濕性黃斑部退化症; 濕性老年黃斑部病變
H35.349 lamellar macular hole; macular pseudohole; 黃斑部破孔; 黃斑裂孔; 黃斑部破洞
H35.359 cystoid macular edema; cystoid macular degeneration; Irvine-Gass syndrome; 黃斑部囊狀水腫; 囊樣黃斑水腫; 囊狀黃斑部水腫
H35.369 macular drusen; drusen; drusen of macula; 隱結; 黃斑部隱結; 黃斑隱結
H35.379 idiopathic epiretinal membrane; 黃斑部皺褶; 黃斑皺褶; 黃斑前膜; 黃斑部前膜; 視網膜上膜; 視網膜表面增生膜
H35.40 視網膜周邊退化
H35.419 lattice degeneration; lattice degeneration of retina; peripheral lattice degeneration; 格狀退化; 視網膜格子狀退化; 格子狀變性; 視網膜格子狀變性; 格子狀退化; 視網膜格狀變性; 周邊視網膜格子狀退化
H35.50 視網膜失養症
H35.52 色素性視網膜炎; 色素性視網膜病變; 視網膜色素變性
H35.60 intraretinal hemorrhage
H35.719 中心性漿液性脈絡膜視網膜病變; 中漿; 中心漿液性脈絡膜視網膜病變; 中央漿液性視網膜病變
H35.729 pigment epithelial detachment; RPE detachment; 色素上皮剝離
H35.81 macular edema; 黃斑部水腫; 黃斑水腫
H40.009 pre-glaucoma; 青光眼高危險群; 青光眼疑似; 青光眼疑似症
H40.019 open angle with borderline findings, low risk; glaucoma suspect, low risk
H40.029 glaucoma suspect, high risk
H40.039 narrow angle; narrow angles; angle closure suspect; 隅角狹窄; 窄隅角; 前房隅角狹窄; 解剖性隅角狹窄
H40.049 類固醇反應者
H40.059 high IOP; 高眼壓; 高眼壓症; 眼壓過高; 眼壓高
H40.069 primary angle closure; 原發性隅角閉鎖
H40.10X0 隅角開放性青光眼; 隅角開放型青光眼; 開放性青光眼; 開角型青光眼; 開放角青光眼
H40.1190 原發性隅角開放型青光眼; 原發性隅角開放性青光眼; 原發性開放性青光眼; 原發性開放角青光眼; 原發性開角型青光眼; 原發性隅角開放青光眼
H40.1290 normal pressure glaucoma; 正常眼壓青光眼; 正常眼壓型青光眼; 正常眼壓性青光眼; 低眼壓性青光眼; 低眼壓青光眼; 低壓性青光眼
H40.1390 色素性青光眼
H40.1490 pseudoexfoliation glaucoma; pseudoexfoliative glaucoma; exfoliation glaucoma; 假性剝落性青光眼; 偽剝落性青光眼
H40.20X0 隅角閉鎖型青光眼; 隅角閉鎖性青光眼; 閉鎖性青光眼; 閉角型青光眼; 原發性隅角閉鎖型青光眼; 閉鎖角青光眼
H40.219 acute angle closure; acute angle closure crisis; acute angle closure attack; acute primary angle closure; acute glaucoma; 急性隅角閉鎖型青光眼; 急性青光眼; 急性閉鎖性青光眼; 急性閉角型青光眼
H40.2290 慢性隅角閉鎖性青光眼; 慢性隅角閉鎖型青光眼; 慢性閉鎖性青光眼
H40.30X0 angle recession glaucoma; 外傷性青光眼; 隅角後退性青光眼
H40.40X0 uveitic glaucoma; inflammatory glaucoma; glaucoma secondary to uveitis; 葡萄膜炎性青光眼
H40.50X0 neovascular glaucoma; 新生血管性青光眼; 新生血管型青光眼
H40.60X0 steroid glaucoma; drug-induced glaucoma; 類固醇引起的青光眼; 類固醇性青光眼; 類固醇青光眼; 藥物性青光眼
H43.10 玻璃體內出血
H43.399 vitreous opacities; muscae volitantes; vitreous opacity; 飛蚊; 玻璃體混濁; 玻璃體混濁症
H43.819 後玻璃體脫離; 玻璃體剝離; 玻璃體後剝離; 後玻璃體剝離; 玻璃體退化
H43.829 黃斑部牽引症候群; 玻璃體黃斑部牽引; 玻璃體黃斑牽引
H44.009 bacterial endophthalmitis; postoperative endophthalmitis; 細菌性眼內炎; 眼內感染
H44.119 pan-uveitis; 全葡萄膜炎
H44.20 pathologic myopia; myopic degeneration; myopic maculopathy; 變性近視; 病理性近視; 高度近視性視網膜病變; 高度近視合併視網膜退化; high myopia with degeneration
H44.2A9 myopic CNV; myopic choroidal neovascularization; mCNV; 近視性脈絡膜新生血管
H44.519 絕對性青光眼
H44.529 眼球癆; 眼球萎縮
H44.819 hemophthalmos
H46.00 視神經乳頭炎
H46.10 球後視神經炎
H47.019 non-arteritic anterior ischemic optic neuropathy; 前部缺血性視神經病變; 缺血性視神經病變; 前缺血性視神經病變
H47.10 optic disc edema; disc edema; optic disc swelling; 視神經盤水腫; 視乳頭水腫; 視乳突水腫
H47.20 optic nerve atrophy
H47.329 視神經盤隱結
H49.00 third cranial nerve palsy; 3rd cranial nerve palsy; 第三對腦神經麻痺; 第三腦神經麻痺; 動眼神經麻痺; 3rd CN palsy; third CN palsy
H49.10 CN4 palsy; superior oblique palsy; 第四對腦神經麻痺; 滑車神經麻痺; 上斜肌麻痺; 4th CN palsy; fourth CN palsy; CN 4 palsy
H49.20 CN6 palsy; 6th cranial nerve palsy; sixth cranial nerve palsy; lateral rectus palsy; 第六對腦神經麻痺; 第六腦神經麻痺; 外旋神經麻痺; 外展神經麻痺; 6th CN palsy; sixth CN palsy; CN 6 palsy; CN VI paresis; sixth nerve paresis; 第六對腦神經麻痹
H50.00 鬥雞眼
H50.30 intermittent strabismus
H50.34 intermittent exotropia; 間歇性外斜視; 間歇性外斜; 間歇外斜視
H50.43 調節性內斜視
H50.51 內斜位
H50.52 外斜位
H51.11 輻輳不足; 內聚不足; 集合不足
H52.10 high myopia
H52.209 myopic astigmatism; hyperopic astigmatism; mixed astigmatism; 近視散光; 亂視
H52.219 不規則散光
H52.229 with-the-rule astigmatism; 規則散光
H52.31 兩眼度數差異; 不等視
H52.4 老視
H52.539 pseudomyopia; 假性近視; 調節痙攣
H52.7 屈光不正
H53.029 屈光性弱視
H53.039 斜視性弱視
H53.129 transient visual loss; transient monocular vision loss; 暫時性視力喪失
H53.139 sudden visual loss; sudden vision loss; 突發性視力喪失
H53.149 photophobia; asthenopia; eyestrain; visual fatigue; 眼睛疲勞; 眼疲勞; 畏光
H53.40 VF defect
H53.469 同側偏盲
H53.47 bitemporal hemianopia; 雙顳側偏盲
H53.50 color deficiency; 色盲; 色弱; 辨色力異常
H53.60 nyctalopia
H53.8 blurred vision; blurry vision; blurring of vision; 視力模糊; 視物模糊
H54.7 poor vision; low vision, unspecified; 視力不良
H55.00 眼振
H57.02 瞳孔不等大
H57.10 eyeball pain; 眼球痛; 眼睛痛; 眼痛
H60.00 ear canal furuncle; furuncle of ear canal; furunculosis of ear canal; 外耳道癤; 外耳癤
H60.20 necrotizing external otitis; skull base osteomyelitis; 惡性外耳道炎; 壞死性外耳炎
H60.319 diffuse otitis externa; acute diffuse otitis externa; 瀰漫性外耳道炎; 瀰漫性外耳炎
H60.339 游泳耳
H60.399 infective otitis externa; infectious otitis externa; bacterial otitis externa; 感染性外耳炎; 細菌性外耳炎
H60.40 external ear canal cholesteatoma; EAC cholesteatoma; keratosis obturans
H60.509 急性外耳炎; 急性外耳道炎
H60.90 外耳道炎
H61.009 perichondritis of external ear; auricular perichondritis; 耳軟骨炎; 耳廓軟骨膜炎; 耳殼軟骨膜炎
H61.129 hematoma of pinna; othematoma; cauliflower ear; 耳廓血腫; 耳血腫; 耳殼血腫
H61.20 earwax impaction; ear wax impaction; 耵聹; 耵聹栓塞
H61.309 EAC stenosis; ear canal stenosis; external auditory canal stenosis; 外耳道狹窄
H61.819 exostosis of external auditory canal; 外耳道骨瘤; 外耳道外生骨疣
H65.00 acute secretory otitis media; 急性積液性中耳炎; acute serous OM; 急性中耳積水
H65.199 acute otitis media with effusion; acute nonsuppurative otitis media
H65.20 慢性積液性中耳炎; chronic serous OM; CSOM serous type
H65.30 膠耳
H65.499 chronic OME; 慢性中耳積液; 慢性中耳積水
H65.90 middle ear effusion; effusion of middle ear; 中耳積液; 積水性中耳炎; 積液性中耳炎; 分泌性中耳炎; 中耳滲液; serous OM; middle ear fluid; OM with effusion; OM with middle ear effusion
H66.009 acute suppurative OM; 急性膿性中耳炎; acute purulent OM
H66.019 acute suppurative otitis media with rupture of ear drum; acute suppurative otitis media with perforation; acute otitis media with perforation; acute otitis media with TM perforation; AOM with perforation; AOM with TM perforation; perforated acute otitis media; 急性化膿性中耳炎併耳膜破裂; 急性化膿性中耳炎併耳膜穿孔; 急性中耳炎併耳膜穿孔; 急性中耳炎合併耳膜穿孔; acute suppurative otitis media with rupture; acute suppurative otitis media with spontaneous rupture; acute otitis media with rupture; AOM with rupture
H66.10 tubotympanic CSOM
H66.20 atticoantral CSOM
H66.3X9 chronic suppurative OM; 慢性化膿性中耳炎; 慢性膿性中耳炎
H66.40 suppurative OM; purulent OM
H66.90 acute OM; chronic OM
H68.009 eustachitis
H69.00 開放性耳咽管; 耳咽管過度開放; 耳咽管閉鎖不全; 開放性歐氏管; 歐氏管開放症
H69.80 ET dysfunction; eustachian dysfunction; 耳咽管功能不良; 耳咽管功能異常; 耳咽管功能失調; 歐氏管功能障礙
H70.009 acute mastoiditis; 急性乳突炎
H71.90 珍珠瘤
H72.00 central perforation of TM; central TM perforation; TM central perforation; central perforation; 耳膜中央穿孔; 耳膜中央性穿孔
H72.10 attic perforation
H72.90 ear drum perforation; perforated eardrum; perforated ear drum; TM perforation; perforated TM; perforated tympanic membrane; 耳膜破洞; 耳膜破孔; 鼓膜破裂
H73.009 急性耳膜炎
H73.019 大皰性耳膜炎; 水皰性耳膜炎; 大皰性鼓膜炎
H73.20 耳膜炎
H73.899 retraction of tympanic membrane; retracted tympanic membrane; retracted TM; TM retraction; 耳膜內陷; 耳膜凹陷
H74.09 鼓膜硬化; 耳膜硬化
H74.19 沾黏性中耳炎; 粘連性中耳炎; adhesive OM
H81.09 梅尼爾症; 內淋巴水腫; 梅尼爾病
H81.10 benign positional vertigo; positional vertigo; canalithiasis; 良性陣發性位置性眩暈; 良性陣發性頭位眩暈; 良性姿勢性眩暈; 耳石症
H81.399 other peripheral vertigo; peripheral vestibulopathy; vestibulopathy; acute peripheral vestibulopathy; 周邊性眩暈; 末梢性眩暈; 周邊型眩暈
H81.90 vestibular disorder; vestibular hypofunction; 前庭功能障礙; 前庭功能異常
H83.09 內耳炎
H83.3X9 noise induced hearing loss; noise-induced hearing loss; acoustic trauma; 噪音性聽力損失; 噪音性聽損; 噪音性聽障; 噪音引起的聽力損失; 噪音型聽力損失; 噪音性耳聾
H90.2 conductive hearing impairment; 傳導性聽損; 傳導性聽障; 傳導性耳聾; 傳導性聽力障礙
H90.5 sensorineural hearing impairment; SN hearing loss; 感音性聽力損失; 感覺神經性聽力損失; 感音神經性聽損; 感音性聽損; 感音性聽障; 感覺神經性聽障; 感覺神經性聽損; 神經性聽力損失; 神經性耳聾
H90.8 mixed type hearing loss; mixed deafness; 混合性聽力損失; 混合性聽損; 混合型聽力損失; 混合性聽障; 混合型聽損
H91.10 presbyacusis; age-related hearing loss; senile deafness; 老年性聽力損失; 老年性聽障; 老年性重聽; 老年性耳聾; 老年聽力損失; 老年性聽損; 老年重聽
H91.20 idiopathic sudden sensorineural hearing loss; sudden SNHL; 突發性聽力損失; 突發性聽損; 突發性感音神經性聽力損失; 突發性聽障; 突聾; 耳中風
H91.90 聽損; 聽力受損
H92.09 ear pain; earache; 耳朵痛
H92.10 耳朵流膿
H93.19 ringing in ears
H93.8X9 ear fullness; aural fullness; 耳悶; 耳塞感
H93.A9 搏動性耳鳴
J01.00 急性上頜竇炎
J01.90 acute rhinosinusitis; acute bacterial rhinosinusitis; acute bacterial sinusitis; acute paranasal sinusitis; 急性副鼻竇炎; 急性鼻副鼻竇炎
J02.9 acute pharyngolaryngitis; 急性咽喉炎
J03.90 exudative tonsillitis; acute exudative tonsillitis; 急性扁桃體炎; 扁桃體炎; 急性化膿性扁桃腺炎
J03.91 復發性急性扁桃腺炎
J05.10 會厭炎; 急性會厭軟骨炎
J06.9 upper respiratory tract infection
J30.0 血管運動性鼻炎; 血管運動型鼻炎
J30.2 seasonal allergic rhinitis; 季節性過敏性鼻炎
J30.89 house dust mite allergic rhinitis; 常年性過敏性鼻炎; 經年性過敏性鼻炎
J30.9 nasal allergy
J31.0 nonallergic rhinitis; non-allergic rhinitis; 鼻炎
J31.2 慢性咽喉炎
J32.0 odontogenic sinusitis; odontogenic maxillary sinusitis; 上頷竇炎; 齒源性鼻竇炎; 齒源性上頷竇炎
J32.1 額竇炎
J32.3 蝶竇炎
J32.4 pan-sinusitis; 全鼻竇炎
J32.9 rhinosinusitis; 慢性鼻副鼻竇炎; 副鼻竇炎; 慢性副鼻竇炎; 鼻蓄膿
J33.0 antrochoanal polyp; septal polyp; 後鼻孔息肉
J33.9 nasal polyposis; NP polyp
J34.0 nasal vestibulitis; nasal furuncle; nasal septal abscess; nasal vestibule furuncle; 鼻前庭炎; 鼻癤; 鼻前庭癤; 鼻膿瘡
J34.1 maxillary sinus cyst; maxillary mucocele; maxillary sinus retention cyst; mucous retention cyst of maxillary sinus; paranasal sinus mucocele; 鼻竇黏液囊腫; 上頷竇囊腫; 鼻竇囊腫; 上頷竇黏液囊腫
J34.2 鼻中隔偏曲; 鼻中膈歪曲
J34.3 inferior turbinate hypertrophy; hypertrophic turbinates; hypertrophic inferior turbinate; hypertrophic rhinitis; chronic hypertrophic rhinitis; hypertrophy of inferior turbinates; 肥厚性鼻炎; 慢性肥厚性鼻炎; 肥大性鼻炎; 鼻甲肥厚
J34.89 nasal septal perforation; septal perforation; empty nose syndrome; 鼻中隔穿孔; 空鼻症
J35.01 慢性扁桃體炎
J35.03 chronic adenotonsillitis
J35.1 扁桃體肥大; 扁桃腺腫大
J35.2 adenoid vegetation; 腺樣體增生; 腺樣增殖體肥大; 增殖腺肥大
J35.3 adenotonsillar hypertrophy; hypertrophy of tonsils with hypertrophy of adenoids; tonsil and adenoid hypertrophy; tonsillar and adenoid hypertrophy; adenoid and tonsillar hypertrophy; adenoid and tonsil hypertrophy; T&A hypertrophy; 扁桃腺和腺樣體肥大; 扁桃腺腺樣體肥大; 腺樣體及扁桃腺肥大
J35.8 tonsillolith; tonsil stone; tonsil stones; tonsilloliths; tonsillar stone; tonsillar cyst; 扁桃腺結石; 扁桃體結石
J36 扁桃周圍膿瘍; 扁桃腺周圍膿腫; 扁桃體周圍膿瘍; 扁桃腺旁膿瘍; 扁桃腺膿瘍
J38.00 vocal fold paralysis; vocal fold palsy; vocal cord paresis; 聲帶癱瘓
J38.01 unilateral vocal cord palsy; unilateral vocal fold paralysis; 單側聲帶麻痺; left vocal cord palsy; right vocal cord paralysis; 左側聲帶麻痺
J38.02 bilateral vocal fold paralysis
J38.1 vocal fold polyp; laryngeal polyp
J38.2 vocal fold nodules; vocal fold nodule; 聲帶小結; 聲帶長繭; 聲帶繭
J38.3 vocal cord cyst; vocal fold cyst; vocal process granuloma; vocal cord atrophy; vocal atrophy; presbylarynx; sulcus vocalis; laryngeal leukoplakia; spasmodic dysphonia; 聲帶白斑; 聲帶囊腫; 聲帶萎縮; 聲帶肉芽腫; 聲帶溝
J38.4 Reinke's edema; Reinke edema; laryngeal edema; vocal cord edema; 聲帶水腫; 喉水腫; 喉頭水腫
J38.7 epiglottic cyst; vallecular cyst; laryngeal cyst; laryngeal granuloma; 會厭囊腫
J39.0 咽後膿瘍; 咽旁膿瘍; 咽後壁膿瘍
J39.1 pharyngeal abscess
J39.2 pharyngeal cyst; oropharyngeal cyst; nasopharyngeal cyst; 咽部囊腫; 鼻咽囊腫
K00.0 congenital missing tooth; congenitally missing teeth; congenitally missing tooth; congenital missing teeth; hypodontia; oligodontia; 先天缺牙; 先天性缺牙; 先天性缺齒
K00.1 mesiodens; hyperdontia; paramolar; distomolar; 多生牙; 多生齒; 贅生牙; 過剩齒
K00.2 microdontia; peg lateralis; peg-shaped lateral incisor; macrodontia; 小齒症; 齒中齒; 牙齒型態異常
K00.3 氟斑牙
K00.4 molar incisor hypomineralization; 琺瑯質發育不全; 牙釉質發育不全
K00.6 delayed eruption of tooth; delayed tooth eruption; retained deciduous tooth; retained deciduous teeth; prolonged retention of deciduous tooth; over-retained deciduous tooth; premature loss of deciduous tooth; eruption disturbance; 乳牙滯留; 乳牙晚期滯留; 萌發異常; 乳牙遲脫; 牙齒萌發異常; 恆牙遲萌
K00.7 teething; 長牙
K01.0 埋伏齒
K01.1 impacted wisdom tooth; impacted wisdom teeth; impacted third molar; impacted third molars; horizontal impaction; mesioangular impaction; distoangular impaction; vertical impaction; bony impaction; full bony impaction; partial bony impaction; soft tissue impaction; horizontal impacted tooth; mesial impaction; impacted canine; 阻生牙; 近心阻生; 水平阻生; 阻生智慧齒
K02.3 arrested caries; 停滯性齲齒
K02.53 occlusal caries with pulp exposure; pit and fissure caries into pulp; 咬合面深齲齒及牙髓
K02.7 root surface caries; 根部齲齒; 牙根蛀牙; 根面齲
K02.9 caries; decayed tooth; deep caries; deep dental caries; secondary caries; 齲病; 深齲; 續發性齲齒; 蛀齒
K03.0 attrition; dental attrition; occlusal attrition; 牙齒磨耗; 咬耗; 牙齒咬耗; 咬合面磨耗
K03.1 cervical abrasion; wedge-shaped defect; wedge shaped defect; abfraction; toothbrush abrasion; noncarious cervical lesion; non-carious cervical lesion; 牙頸部磨損; 楔狀缺損; 齒頸部磨損; 牙頸部楔狀缺損
K03.2 牙齒酸蝕; 牙齒侵蝕; 酸蝕症
K03.3 root resorption; external root resorption; internal root resorption; 牙根吸收; 牙根外吸收; 牙根內吸收
K03.6 tartar; calculus deposition; dental plaque; dental calculus deposition; heavy calculus; supragingival calculus; subgingival calculus; 牙結石; 齒石; 牙菌斑; 牙石
K03.7 tooth staining; discolored tooth; stained teeth; 牙齒變色; 牙齒染色
K03.81 crack tooth; crack tooth syndrome; tooth crack; 牙齒裂痕; 牙齒裂開; 牙裂; 牙齒裂; 牙齒隱裂
K03.89 dentin hypersensitivity; dentine hypersensitivity; tooth hypersensitivity; dentinal hypersensitivity; sensitive teeth; tooth sensitivity; 牙本質過敏; 牙齒敏感; 敏感性牙齒; 牙齒過敏; 象牙質敏感; 牙本質敏感; 象牙質過敏
K04.01 可復性牙髓炎
K04.02 symptomatic irreversible pulpitis; asymptomatic irreversible pulpitis; 不可復性牙髓炎; 症狀性不可逆牙髓炎
K04.1 pulpal necrosis; pulp gangrene; 牙髓壞死
K04.2 pulp stone; 髓石; 牙髓鈣化
K04.4 symptomatic apical periodontitis; acute periapical periodontitis; 急性根尖牙周炎; 急性根尖周炎; 症狀性根尖牙周炎
K04.5 asymptomatic apical periodontitis; 慢性根尖牙周炎; 根尖牙周炎; 根尖周炎; 慢性根尖周炎; 根尖肉芽腫; 根尖病變; 根尖炎
K04.6 periapical abscess with sinus tract; chronic apical abscess; chronic apical abscess with sinus tract; chronic periapical abscess; periapical abscess with fistula; dental abscess with fistula; 根尖膿瘍併瘻管; 牙齒瘻管; 慢性根尖膿瘍; 齒槽瘻管; 根尖膿瘍合併瘻管; 根尖周膿瘍併瘻管
K04.7 odontogenic infection; odontogenic abscess; 牙齒膿瘍; 根尖周膿腫; 齒槽膿腫; 根尖膿腫; 根尖周膿瘍; 牙膿瘍; 齒源性感染
K04.8 根尖囊腫; 根尖周囊腫; 殘餘囊腫
K04.99 failed root canal treatment; failed RCT; 無髓牙
K05.00 急性牙齦炎
K05.10 齒齦炎
K05.20 急性牙周炎; 急性冠周炎; 急性智齒冠周炎; 猛暴性牙周炎
K05.219 gingival abscess; gum abscess; parulis; 牙周膿瘍; 牙周膿腫; 牙齦膿腫; 牙齦膿瘍
K05.30 智齒冠周炎; 牙冠周圍炎; 冠周炎; 智齒周圍炎
K05.319 localized chronic periodontitis; chronic periodontitis, localized; 局部性慢性牙周炎
K05.322 generalized moderate chronic periodontitis; chronic periodontitis, generalized, moderate; 廣泛性中度慢性牙周炎
K05.323 generalized severe chronic periodontitis; chronic periodontitis, generalized, severe; 廣泛性重度慢性牙周炎
K05.329 chronic periodontitis, generalized; generalized chronic periodontitis; 廣泛性慢性牙周炎; 全口慢性牙周炎
K06.010 gingival recession, localized; 局部性牙齦萎縮; 局部牙齦萎縮
K06.020 gingival recession, generalized; 廣泛性牙齦萎縮; 全口牙齦萎縮
K06.1 drug-induced gingival overgrowth; drug-induced gingival hyperplasia; drug-induced gingival enlargement; 牙齦增生; 牙齦肥大; 齒齦增生; 藥物性牙齦增生; 藥物引起牙齦增生
K06.8 gingival bleeding; gum bleeding; bleeding gums; gingival fibroma; 牙齦瘤; 牙齦流血; 牙齦出血; 齒齦瘤; 纖維性牙齦瘤
K08.109 edentulous; fully edentulous; full mouth edentulous; complete edentulous; 全口無牙; 無牙; 全口缺牙; 全口無牙症; 無牙症
K08.20 alveolar bone atrophy; alveolar ridge atrophy; ridge resorption; 齒槽骨萎縮; 齒槽脊萎縮
K08.3 retained root; residual root; retained roots; residual roots; root rest; retained root tip; remaining root; 殘根; 殘留牙根; 殘餘牙根; 殘存牙根; 牙根殘留
K08.409 missing tooth; missing teeth; partial edentulism; tooth loss; partially edentulous; teeth missing; partial edentulous; loss of tooth; 缺牙; 牙齒缺失; 缺齒; 局部缺牙; 部分無牙
K08.50 defective restoration; defective filling; unsatisfactory restoration; old defective restoration; 不良補綴物; 填補物不良; 不良填補物
K08.51 open margin of restoration; open restoration margins; open margin of crown; 補綴物邊緣不密合
K08.52 overhanging filling; overhang of restoration; restoration overhang; overhanging restoration; 填補物懸突
K08.539 fractured filling; filling fracture; fractured restoration; restoration fracture; fractured dental restoration; 補綴物斷裂; 填補物破裂; 填補物斷裂; 補綴物破裂
K08.89 tooth mobility; mobile tooth; mobile teeth; dental pain; odontalgia; 牙齒動搖; 牙齒鬆動; 牙齒痛; 牙搖; 牙齒搖動; 牙齒疼痛
K09.0 odontogenic cyst; eruption hematoma; follicular cyst of jaw; 齒源性囊腫; 萌發囊腫; 含牙囊腫
K09.1 鼻顎管囊腫
K11.20 submandibular sialadenitis; parotid sialadenitis; submandibular gland infection; 頷下腺炎; 腮腺發炎
K11.21 acute sialadenitis; acute parotitis; acute suppurative parotitis; 急性腮腺炎
K11.23 chronic sialadenitis; chronic parotitis
K11.3 腮腺膿瘍
K11.5 submandibular stone; salivary duct stone; Wharton's duct stone; submandibular gland stone; submandibular duct stone; parotid stone; 唾液腺管結石; 唾液結石; 頷下腺結石; 涎石症
K11.6 mucous cyst of oral mucosa; mucous retention cyst of lip; 黏液囊腫; 口腔黏液囊腫; 下唇黏液囊腫; 唇黏液囊腫; 蝦蟆腫; 粘液囊腫
K11.7 dry mouth
K12.0 復發性口腔潰瘍
K12.1 oral ulcer; traumatic ulcer of oral mucosa; oral mucosal ulcer; oral ulceration; denture ulcer; traumatic ulcer of buccal mucosa; 口內炎; 假牙性口炎; 創傷性口腔潰瘍; 口腔黏膜潰瘍; 嘴破; 口角潰瘍
K12.2 oral cellulitis; cellulitis of floor of mouth; submandibular space abscess; buccal space abscess; submandibular space infection; buccal space infection; sublingual space infection; masticator space abscess; masticator space infection; facial space infection; odontogenic space infection; buccal abscess; 口底蜂窩性組織炎; 頷下膿瘍; 頰側間隙感染; 頷下間隙感染; 口底膿瘍; 口腔蜂窩性組織炎; 口底蜂窩組織炎; 口腔膿瘍; 頰側膿瘍; 頰間隙感染
K12.31 化療引起口腔黏膜炎
K12.33 radiation-induced oral mucositis; radiation mucositis; radiation oral mucositis; 放射性口腔黏膜炎; 放射治療引起口腔黏膜炎
K13.1 lip biting; 咬頰
K13.21 leukoplakia of buccal mucosa; buccal mucosa leukoplakia; leukoplakia of oral cavity; verrucous leukoplakia; 舌白斑; 頰黏膜白斑
K13.29 oral erythroleukoplakia; erythroleukoplakia; 口腔紅白斑
K13.5 口腔纖維化; 口腔黏膜纖維化
K13.79 oral mucosa cyst; buccal mucosa mucocele
K14.0 舌潰瘍; 舌頭潰瘍
K14.8 macroglossia; lingual tonsil hypertrophy
K21.9 reflux laryngitis; 喉咽逆流; 胃酸逆流性咽喉炎
L03.213 眶隔前蜂窩性組織炎
L43.9 oral lichen planus; 口腔扁平苔癬
M26.09 micrognathia; mandibular hypoplasia; 小下巴; 小顎症
M26.19 mandibular prognathism; mandibular retrognathism; retrognathia; 下顎前突; 下顎後縮
M26.211 第一級咬合不正; 一級咬合不正; 第一類咬合不正; class I malocclusion
M26.212 第二級咬合不正; 二級咬合不正; 二級異常咬合; 第二類咬合不正; class II malocclusion; malocclusion, class II
M26.213 第三級咬合不正; 三級咬合不正; 三級異常咬合; 第三類咬合不正; class III malocclusion; Angle's class III
M26.220 open bite; openbite; anterior openbite; 開咬; 前牙開咬; 開咬合
M26.221 後牙開咬
M26.23 excessive overjet; increased overjet; overjet; 過大水平覆蓋
M26.24 crossbite; anterior crossbite; posterior crossbite; cross bite; cross-bite; 錯咬; 前牙反咬; 前牙錯咬; 後牙錯咬; 反咬; 錯位咬合
M26.29 deep bite; excessive overbite; 深咬; 深咬合
M26.31 dental crowding; crowding; tooth crowding; crowding of teeth; teeth crowding; crowded teeth; anterior crowding; 齒列擁擠; 牙齒擁擠; 齒列不整
M26.32 dental spacing; diastema; excessive spacing of teeth; interdental spacing; 齒縫過大; 牙齒空隙
M26.4 dental malocclusion; 齒列不正; 齒顎異常
M26.609 temporomandibular joint dysfunction; TMJ dysfunction; TMJ syndrome; temporomandibular joint syndrome; 顳顎關節症候群; 顳顎關節疾患; 顳顎關節疾病; 顳顎關節異常; 顳顎障礙; 顳顎關節紊亂; 顳顎關節功能障礙; 顳頜關節障礙
M26.619 TMJ ankylosis; ankylosis of temporomandibular joint; temporomandibular joint ankylosis; 顳顎關節黏連; 顳顎關節沾黏
M26.629 temporomandibular joint pain; arthralgia of temporomandibular joint; TMJ arthralgia; temporomandibular joint arthralgia; TMJ arthritis pain; 顳顎關節痛; 顳顎關節疼痛
M26.639 TMJ disc displacement; articular disc disorder of temporomandibular joint; TMJ internal derangement; internal derangement of TMJ; internal derangement of temporomandibular joint; disc displacement of TMJ; disc displacement with reduction; disc displacement without reduction; anterior disc displacement with reduction; anterior disc displacement without reduction; anterior disc displacement; ADDwR; ADDwoR; 顳顎關節盤移位; 顳顎關節盤前移位; 關節盤移位
M27.0 palatal torus; mandibular torus; mandibular tori; 骨隆突; 下顎隆突; 顎隆突; 上顎骨隆突; 下顎骨隆突; 齶隆突
M27.2 osteomyelitis of mandible; osteomyelitis of maxilla; mandible osteomyelitis; mandibular osteomyelitis; mandible osteoradionecrosis; mandibular osteoradionecrosis; osteonecrosis of jaw; ORN of mandible; ORN of jaw; ORN, mandible; 顎骨骨髓炎; 下顎骨骨髓炎; 放射性骨壞死; 下顎骨放射性骨壞死; 顎骨放射性骨壞死; 上顎骨骨髓炎; 顎骨壞死
M27.3 alveolitis; 乾性齒槽炎; 乾槽症; 齒槽炎; 齒槽骨炎; 乾性齒槽骨炎
M27.40 mandibular cyst; 顎骨囊腫
M27.61 implant osseointegration failure
M27.62 peri-implantitis; periimplantitis; peri implantitis; dental implant failure; 植體周圍炎; 種植體周圍炎; 植牙周圍炎
M27.63 植體斷裂
M87.180 medication-related osteonecrosis of jaw; medication related osteonecrosis of jaw; medication-related osteonecrosis of the jaw; bisphosphonate-related osteonecrosis of jaw; bisphosphonate related osteonecrosis of jaw; bisphosphonate-related osteonecrosis of the jaw; drug-related osteonecrosis of jaw; 藥物相關顎骨壞死; 雙磷酸鹽相關顎骨壞死; 藥物相關性顎骨壞死; 雙磷酸鹽類顎骨壞死; 藥物引起的顎骨壞死
P39.1 新生兒結膜炎
Q10.0 先天性上眼瞼下垂
Q10.3 epiblepharon with cilia touch; 眼瞼贅皮; 下眼瞼內贅皮; 眼皮倒插; epiblepharon; 下眼瞼贅皮
Q10.5 congenital NLDO; 先天性鼻淚管阻塞
Q18.0 鰓弓囊腫
Q18.1 congenital preauricular fistula; 耳前廔管; 先天性耳前瘻管
Q38.0 high labial frenum
Q38.1 short lingual frenulum; 舌繫帶過短; 舌繫帶過緊; 舌繫帶短
Q89.2 甲狀舌骨囊腫; 甲狀舌囊腫
R04.0 nose bleeding; nose bleed; nosebleed; nasal bleeding; 鼻出血; 鼻衄
R06.83 snoring; habitual snoring; simple snoring; 打鼾; 打呼
R09.81 nasal congestion; nasal obstruction; nasal stuffiness; 鼻塞
R09.82 postnasal drip; post-nasal drip; 鼻涕倒流
R13.10 dysphagia; 吞嚥困難
R19.6 halitosis; oral malodor; 口臭
R25.2 trismus; limited mouth opening; 張口困難; 牙關緊閉; 開口困難; 張口受限
R42 眩暈症
R43.0 anosmia; loss of smell; 嗅覺喪失; 失嗅; 嗅覺喪失症
R43.1 parosmia
R43.9 嗅覺異常
R49.0 hoarseness; dysphonia; hoarse voice; muscle tension dysphonia; 聲音沙啞; 沙啞; 聲音嘶啞; 失聲
S02.2XXA nasal bone fracture; nasal fracture; nose fracture; fracture of nasal bone; nasal bones fracture; 鼻骨骨折; 鼻樑骨折
S02.5XXA tooth fracture; crown fracture of tooth; fractured tooth; dental fracture; crown fracture; teeth fracture; broken tooth; tooth crown fracture; root fracture of tooth; tooth root fracture; vertical root fracture; crown-root fracture; crown root fracture; enamel fracture; complicated crown fracture; uncomplicated crown fracture; chipped tooth; root fracture; 牙齒斷裂; 牙冠斷裂; 牙齒骨折; 牙冠斷折; 牙齒斷折; 牙根斷裂; 牙裂斷; 斷牙; 牙齒撞斷
S02.609A mandibular fracture; mandible fracture; fracture of mandible; 下顎骨骨折; 下顎骨折
S03.00XA TMJ dislocation; jaw dislocation; dislocation of jaw; temporomandibular joint dislocation; dislocation of TMJ; mandible dislocation; 下巴脫臼; 下顎脫臼; 顳顎關節脫臼
S03.2XXA tooth avulsion; tooth luxation; avulsed tooth; tooth subluxation; avulsion of tooth; dental avulsion; luxated tooth; luxation of tooth; tooth extrusion; extrusive luxation; lateral luxation; intrusive luxation; tooth intrusion; subluxation of tooth; dental luxation; tooth dislocation; dislocation of tooth; 牙齒脫落; 牙齒脫位; 外傷性牙齒脫落; 牙齒半脫位; 牙齒撞掉
S05.00XA corneal abrasion; corneal epithelial defect after trauma; traumatic corneal erosion; corneal abrasion without foreign body; 角膜擦傷; 角膜刮傷; 角膜破皮; 角膜損傷; 眼角膜擦傷; 眼角膜破皮
S05.10XA traumatic hyphema; ocular contusion; eyeball contusion; contusion of eyeball; blunt ocular trauma; blunt eye injury; blunt trauma of eye; 眼球鈍挫傷; 眼球挫傷; 眼睛鈍傷; 外傷性前房出血
S09.20XA traumatic TM perforation; traumatic tympanic membrane perforation; traumatic eardrum perforation; traumatic perforation of eardrum; traumatic rupture of ear drum; 外傷性耳膜穿孔; 外傷性耳膜破裂
T15.00XA corneal foreign body; foreign body in cornea; cornea foreign body; foreign body, cornea; corneal FB; cornea FB; 角膜異物; 眼角膜異物; K foreign body
T15.10XA conjunctival foreign body; foreign body in conjunctival sac; foreign body, conjunctiva; conjunctival FB; conj FB; subtarsal foreign body; 結膜異物
T15.90XA foreign body in eye; eye foreign body; foreign body in external eye; 眼睛異物; 眼內異物; 眼部異物
T16.9XXA foreign body in ear; ear foreign body; foreign body, ear; foreign body of ear; foreign body of external ear; foreign body in external auditory canal; EAC foreign body; ear canal foreign body; FB in ear; insect in ear; 外耳道異物; 耳朵異物; 耳內異物; 耳異物
T17.1XXA nasal foreign body; foreign body in nose; foreign body in nostril; foreign body, nose; nose foreign body; FB in nose; 鼻腔異物; 鼻內異物; 鼻子異物
T17.228A fish bone in throat; fishbone in throat; fish bone impaction, throat; fish bone foreign body, throat; pharyngeal foreign body, fish bone; fish bone foreign body in throat; throat fish bone; 魚刺卡喉; 喉嚨魚刺; 魚刺卡住喉嚨; 魚骨卡喉; 魚刺哽喉; 喉嚨卡魚刺
T26.60XA chemical burn of cornea; alkali burn of cornea; corneal chemical burn; 角膜化學性灼傷
T85.22XA IOL dislocation; dislocated IOL; intraocular lens dislocation; 人工水晶體脫位
T86.8419 corneal graft failure; corneal transplant failure; 角膜移植失敗
Z94.7 s/p PKP; 角膜移植術後
Z96.1 pseudophakia; pseudophakic eye; intraocular lens in place; IOL in situ; PCIOL in place; PC-IOL in place; IOL status; IOL in place; 人工水晶體植入; 人工水晶體植入術後; 人工水晶體植入狀態; 人工水晶體眼; 偽晶體; 人工水晶體; pseudophakic
"""

MANY: str = """
H34.9 H47.019: 眼中風
K06.010 K06.020: gingival recession
K06.010 K06.020: gum recession
K06.010 K06.020: 牙齦萎縮
K06.010 K06.020: 牙齦退縮
K11.20 B26.9: 腮腺炎
F45.8 G47.63: bruxism
F45.8 G47.63: 磨牙
F45.8 G47.63: teeth grinding
F45.8 G47.63: 磨牙症
L02.11 J39.0 L03.221: deep neck infection
L02.11 J39.0: deep neck abscess
L02.11 J39.0 L03.221: 深頸部感染
H16.009 H16.8: bacterial keratitis
H16.009 H16.8: infectious keratitis
H16.009 H16.8: microbial keratitis
H16.009 H16.8: 細菌性角膜炎
H16.009 H16.8: 感染性角膜炎
F45.8 R09.89: 喉嚨異物感
F45.8 R09.89: 咽喉異物感
M26.213 M26.19: 戽斗
J33.8 J33.9: sinus polyp
L43.8 K13.79: oral lichenoid lesion
J38.3 D14.1: vocal cord lesion
S05.00XA H18.839: corneal erosion
H34.8192 H34.8392: retinal vein occlusion
H34.8192 H34.8392: 視網膜靜脈阻塞
H34.8192 H34.8392: RVO
H34.10 H34.239: 視網膜動脈阻塞
H34.10 H34.239: retinal artery occlusion
"""


def rows() -> list[tuple[str, list[str]]]:
    """（代碼, 說法）"""
    return [(code, names.split("; ")) for code, names in (line.split(" ", 1) for line in NAMES.strip().split("\n"))]


def many() -> list[tuple[str, str]]:
    """（說法, 可能的代碼）"""
    return [(name, codes) for codes, name in (line.split(": ", 1) for line in MANY.strip().split("\n"))]
