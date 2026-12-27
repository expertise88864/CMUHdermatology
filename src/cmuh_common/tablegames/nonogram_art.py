"""數織的圖案。由 tools/nonogram_art/build.py 從 art.txt 產生，不要直接改。

大寫要塗，小寫解完才上色，「-」是白色，「.」是空白。
"""
ART = """heart 愛心
.EE....EE.
ERRE..ERRE
ERrRE.RRRE
RrRRRRRRRE
RRRRRRRRRE
ERRRRRRRE.
.ERRRRRE..
..ERRRE...
...ERE....
....E.....

star 星星
....OO....
....YY....
...OYYO...
OOOYYYYOOO
OYYYYYYYYO
.OYYYYYYO.
..OYYYYO..
..OYYYYO..
.OYYOOYYO.
.OOO..OOO.

moon 月亮
...OOOO...
..OYYO....
.OYYO.....
OYYO......
OYYO....O.
OYYO...OYO
OYYYO...O.
.OYYYOOOO.
..OyYYYO..
...OOOO...

cup 熱咖啡
..S..S....
...S..S...
..S..S....
WWWWWWWW..
WnnnnnnWWW
WWWWWWWW.W
WWWWWWWW.W
WWWWWWWWWW
.WWWWWW...
SSSSSSSSS.

umbrella 雨傘
....KK....
..RRRRRR..
.RRwRRwRR.
RRwwRRwwRR
RRwwRRwwRR
R.R.KK.R.R
....KK....
....KK....
..K.KK....
..KKK.....

mushroom 香菇
...EEEE...
..ERRRRE..
.ER--RRRE.
ERR--RR--E
ERRRRRR--E
ER--RRRRRE
.EEEEEEEE.
...TwwT...
...TwwT...
..TTwwTT..

cherry 櫻桃
......DDD.
.....DggD.
....DDDD..
...D..D...
..D....D..
.EEE...D..
ERRRE.EEE.
ER-RRERRRE
ERRREER-RE
.EEE..EEE.

apple 蘋果
.....NN...
....Nggg..
.EEENEggE.
ERRREERRRE
ER-RRRRRRE
ER-RRRRRRE
ERRRRRRRRE
ERRRRRRRRE
.ERRRRRRE.
..EEEEEE..

fish 小魚
....BBB...
...BBBBB..
B..BCCCCB.
BBBCCCCCCB
BBBCCBCkCB
.BBCCBCCCB
BBBCCCCCCB
B..BCCCCB.
...BBBBB..
....BB....

cat 貓咪
OO......OO
OmO....OmO
OOOOOOOOOO
OOOOOOOOOO
OOkOOOOkOO
OOkOOOOkOO
OOOOmmOOOO
--O----O--
.OO----OO.
..OOOOOO..

rabbit 兔子
.SS....SS.
.SmS..SmS.
.SmS..SmS.
.SmS..SmS.
.SSSSSSSS.
SSSSSSSSSS
SSkSSSSkSS
SmSSmmSSmS
.SSSSSSSS.
..SSSSSS..

duck 鴨子
...YYYY...
..YYYYYY..
..YYkYYY..
oooYYYYY..
.ooYYYYY..
...YYYY..Y
.YYYYYYYYY
YYYoooYYYY
YYYYYYYYY.
.YYYYYYY..

house 小房子
....RR..n.
...RRRR.n.
..RRRRRRn.
.RRRRRRRR.
RRRRRRRRRR
.TttTTttT.
.TttTTttT.
.TTTTTTTT.
.TTTnnTTT.
.TTTnnTTT.

cactus 仙人掌
....DD....
...DGGD...
D..DGGD..D
GD.DGGD.DG
GG.DGGD.GG
.GGDgGDGG.
...DGGD...
...DGGD...
..NNNNNN..
...NNNN...

key 鑰匙
.YYYY.....
YYYYYY....
YY..YY....
YY..YY....
YYYYYY....
.YYYYYY...
....YYYY..
.....YYYY.
....YY.YYY
.....Y..YY

note 音符
...PPPPPPP
...PPPPPPP
...P.....P
...P.....P
...P.....P
...P.....P
.PPP...PPP
PPPP..PPPP
PPPP..PPPP
.PP....PP.

gift 禮物
.YYY..YYY.
Y..YYYY..Y
.YYYYYYYY.
RRRRyyRRRR
R-RRyyRR-R
RRRRyyRRRR
RR-RyyR-RR
RRRRyyRRRR
R-RRyyRR-R
RRRRyyRRRR

icecream 冰淇淋
...MMMM...
..MMMMMM..
.MM-MMMMM.
.M-MMMMMM.
.MMMMMMMM.
MMMMMMMMMM
.nTnTnTnT.
..nTnTnT..
...nTnT...
....nT....

boat 帆船
.....N....
....WNr...
...WWNrr..
..WWWNrrr.
.WWWWNrrrr
WWWWWN....
.....N....
NNNNNNNNNN
.NNNNNNNN.
BBbBBBbBBB

tulip 鬱金香
.M..MM..M.
.MM.MM.MM.
.MMMMMMMM.
.MMMMMMMM.
..MMmMMM..
....DD....
GG..DD..GG
.GG.DD.GG.
..GGDDGG..
....DD....

butterfly 蝴蝶
PP......PP
PPPK..KPPP
PmmPKKPmmP
PmmPKKPmmP
.PPPKKPPP.
..PPKKPP..
.PPPKKPPP.
PyyPKKPyyP
PyyP..PyyP
.PP....PP.

mite 小蟎
..NNNNNN..
.NLLLLLLn.
NL--LLLLLN
NL-LLLLLLN
NLLLLkLLkL
NLLLLkLLkn
NLtLLLmmLn
NLLLLLLLLn
.NNNNNNNN.
.NN.NN.NN.

egg 小蟎的蛋
...NNNN...
..NLLLLN..
.NLLLLLLN.
NLLLLLLLLN
NLLLLLLLLN
NLkkLLkkLN
NmLLrrLLmN
NtLLLLLLtN
.NttttttN.
..NNNNNN..

bell 鈴鐺
....OO....
...OYYO...
..OYYYYO..
..OY-YYO..
..O-YYYO..
.OYYYYYYO.
.OYYYYYYO.
OOOOOOOOOO
...NNNN...
....NN....

pill 膠囊
......RRR.
.....RRRRR
....RR-RRR
...RR-RRRR
..WRRRRRR.
.WWWRRRR..
WWWWWRR...
WWWWWW....
WWWWW.....
.WWW......

plaster OK繃
.......TTT
......TTTT
.....TTTTT
...TlNTTT.
..TlNlNT..
..TNlNlT..
.TTTllT...
TTTTT.....
TTTT......
TTT.......

riceball 飯糰
....WW....
...WWWW...
..WWWWWW..
..WWWWWW..
.WWWWWWWW.
.WWWWWWWW.
WWWKKKKWWW
WWWKKKKWWW
WWWKKKKWWW
.WWKKKKWW.

melon 西瓜
DgRRRRRRgD
DgRkRRkRgD
DgRRRRRRgD
DgRRkRRRgD
.DgRRRkgD.
.DgRRRRgD.
..DgRRgD..
..DDggDD..
...DDDD...
....DD....

penguin 企鵝
...KKKK...
..KKKKKK..
.KKk--kKK.
.K--OO--K.
KK------KK
KK------KK
KK------KK
.K------K.
.KK----KK.
.OOO..OOO.

ghost 小幽靈
...PPPP...
.PPwwwwPP.
PPwwwwwwPP
PwwKwwKwwP
PwwKwwKwwP
PwmwwwwmwP
PwwwKKwwwP
PwwwwwwwwP
PwPPwwPPwP
PP..PP..PP

crown 皇冠
Y...YY...Y
YY..YY..YY
YYY.YY.YYY
YYYYYYYYYY
YYrYYYYrYY
YYYYbbYYYY
YYYYbbYYYY
YYYYYYYYYY
OOrrOOrrOO
O-O-OO-O-O

dice 骰子
.ssssssss.
sWWWWWWWWS
sWkkWWkkWS
sWkkWWkkWS
sWWWWWWWWS
sWWWWWWWWS
sWkkWWkkWS
sWkkWWkkWS
sWWWWWWWWS
.SSSSSSSS.

owl 貓頭鷹
N........N
NN.NNNN.NN
NNNNNNNNNN
N---NN---N
N-K-NN-K-N
N---OO---N
NNNNOONNNN
.NttttttN.
.NNttttNN.
..OO..OO..

lantern 燈籠
....KK....
...YYYY...
..RRRRRR..
.RReReeRR.
RReRRRReRR
RReRRRReRR
.RReReeRR.
..RRRRRR..
...YYYY...
...Y..Y...

phone 手機
KKKKKK....
KccccK.R.R
Kc-ccK.RRR
K-cccK..R.
KccccK....
KccccKM.M.
Kcc-cKMMM.
Kc-ccK.M..
KKssKK....
KKKKKK....

bulb 靈感
O..YYYY..O
..YYYYYY..
.YY-YYYYY.
OY-YYYYYYO
.YYYYYYYY.
.YYYYYYYY.
..YYYYYY..
O..KKKK..O
...SSSS...
....KK....

fried 荷包蛋
.WWWW.....
WWWWWWWW..
WWWyyyWWW.
WWyyyyyWWW
WWy-yyyWWW
WWyyyyyWWW
.WWyyyWWWW
.WWWWWWWW.
..WWWWWW..
...WWW....

donut 甜甜圈
..MMMMMM..
.MMyMMMbM.
MMMMMMMMMM
MbMM..MMyM
MMM....MMM
MMM....MMM
MyMM..MMMM
TMMMMbMMMT
.TTMMMMTT.
..TTTTTT..

carrot 胡蘿蔔
......DD.D
.......DDD
.....OODDD
....OOOOD.
...OOeOOO.
..OOOOOO..
.OOeOoO...
.OOOOO....
OOOO......
OO........

chick 小雞
...YYYY...
..YYYYYY..
.YYkYYkYY.
.YYYOOYYY.
YYYYOOYYYY
YYYYYYYYYY
YYYYYYYYYY
.YYYYYYYY.
..YYYYYY..
..OO..OO..

frog 青蛙
.GG....GG.
G-kG..Gk-G
GkkGGGGkkG
GGGGGGGGGG
GGGGGGGGGG
GeeeeeeeeG
GGGGGGGGGG
.GGllllGG.
GG.llll.GG
GGG....GGG

panda 熊貓
KK......kk
KKKWWWWkkk
.WWWWWWWW.
WWWWWWWWWW
WkkWWWWkkW
Wk-kWWk-kW
WkkWkkWkkW
WWWWWWWWWW
.WWWkkWWW.
..WWWWWW..

pig 小豬
MM......MM
MMMMMMMMMM
.MMMMMMMM.
MMkMMMMkMM
MMMMMMMMMM
MMllllllMM
MMlkllklMM
MMllllllMM
.MMMMMMMM.
..MMMMMM..

fox 狐狸
OO......OO
OKO....OKO
OOOOOOOOOO
OOOOOOOOOO
OOKOOOOKOO
wwOOOOOOww
wwwOOOOwww
.wwwOOwww.
..wwKKww..
....KK....

bee 蜜蜂
.......K.k
..CC.CC.K.
.CCCCCCC..
..CCCCC...
.YYkYYkYY.
YYYkYYkYYY
kYYkYYkYkY
YYYkYYkYYY
.YYkYYkYY.
..K..K..K.

ladybug 瓢蟲
...KKKK...
..K-KK-K..
.RRRKKRRR.
RRRRKKRRRR
RkkRKKRkkR
RkkRKKRkkR
RRRRKKRRRR
RRkRKKRkRR
.RRRKKRRR.
..RRKKRR..

turtle 烏龜
..DDD.....
.DgDgD.GG.
DggDggDGkG
DggDggDGGG
DDDDDDDGGG
DggDggDGG.
DggDggDG..
DDDDDDDG..
GGG.GGG...
GG...GG...

crab 螃蟹
RR......RR
R.R....R.R
RRR....RRR
.R.K..K.R.
.RRRRRRRR.
RRRRRRRRRR
R.RRRRRR.R
RRRRRRRRRR
R.R.RR.R.R
..R....R..

octopus 章魚
..PPPPPP..
.PpPPPPPP.
PpPPPPPPPP
PPkPPPPkPP
PPkPPPPkPP
PPPPmmPPPP
.PPPPPPPP.
PP.PPPP.PP
P.PP..PP.P
.PP.PP.PP.

car 小汽車
..RRRRR...
.RccRccR..
.RccRccRR.
RRRRRRRRRR
RRRRRRRRRy
RRRRRRRRRR
eKKKeeKKKe
.KSK..KSK.
.KKK..KKK.
SSSSSSSSSS

diamond 鑽石
..CCCCCC..
.CbCCCCbC.
CCCbCCbCCC
bbCbbbbCbb
CCCbCCbCCC
.CCbCCbCC.
..CCbbCC..
..CCbbCC..
...CCCC...
....CC....

cup1 獎盃
YYYYYYYYYY
Y.YY-YYY.Y
Y.Y-YYYY.Y
YYYYYYYYYY
..YYYYYY..
...YYYY...
....OO....
....OO....
..NNNNNN..
..NNNNNN..

rainbow 彩虹
..RRRRRR..
.ROOOOOOR.
ROOyyyyOOR
ROyyGGyyOR
ROyGGGGyOR
ROyGbbGyOR
ROyGbbGyOR
WWWGbbGWWW
WWWW..WWWW
WWWW..WWWW

sun 太陽
O...OO...o
.o.YYYY.O.
..YYYYYY..
.YYkYYkYY.
OYYYYYYYYo
OYYYYYYYYo
.YYkYYkYY.
..YYkkYY..
.O.YYYY.o.
o...OO...O

rain 下雨
...WWWW...
..WWWWWWW.
.WWWWWWWWW
WWWWWWWWWW
.SSSSSSSS.
..bb..BB..
.bb..BB...
bb..BB..BB
...BB..BB.
..BB..BB..

bolt 閃電
....YYYYYY
...YYYYYY.
..YYYYY...
.YYyYY....
YYYYYYYYY.
...YYYYY..
...YYYY...
..YYY.....
.YYY......
.Y........

maple 楓葉
....RR....
R..RRRR..R
RR.RooR.RR
RRRRooRRRR
.RoRooRoR.
RRRooooRRR
.RRRooRRR.
..RRooRR..
....NN....
....NN....

lock 鎖頭
...SSSS...
..SS..SS..
..S....S..
..S....S..
YYYYYYYYYY
YYYYkkYYYY
YYYYkkYYYY
YYYYkkYYYY
YYYYYYYYYY
.OOOOOOOO.

sand 沙漏
NNNNNNNNNN
.SYYYYYYS.
.SYYYYYYS.
..SYYYYS..
...SYYS...
...SYYS...
..S.YY.S..
.S.YYYY.S.
.SYYYYYYS.
NNNNNNNNNN

clock 鬧鐘
RR.RRRR.RR
.RR----RR.
RR--K---RR
R---K----R
R---KKK--R
R--------R
RR------RR
.RR----RR.
..RRRRRR..
.RR....RR.

phones 耳機
..KKKKKK..
.KK....KK.
KK......KK
K........K
K........K
PP......PP
PPP....PPP
PPP....PPP
PPP....PPP
PP......PP

pad 遊戲手把
....KK....
.....K....
..SSSSSS..
.SSSSSSSS.
SSKSSSSrSS
SKKKSSySbS
SSKSSSSgSS
SSSSSSSSSS
SSS....SSS
SS......SS

shirt 條紋上衣
..BB..BB..
.BBBBBBBB.
BBBBBBBBBB
BBwwwwwwBB
BBBBBBBBBB
..WWWWWW..
..BBBBBB..
..WWWWWW..
..BBBBBB..
..WWWWWW..

anchor 船錨
...BBBB...
...B..B...
...BBBB...
....BB....
.BBBBBBBB.
....BB....
B...BB...B
BB..BB..BB
.BBBbBBBB.
..BBBBBB..

magnet 磁鐵
..RRRRRR..
.RRRRRRRR.
RRRRRRRRRR
RRRR..RRRR
RRR....RRR
RRR....RRR
RRR....RRR
SSS....SSS
SSS....SSS
SSS....SSS

lens 放大鏡
..SSSS....
.SCCCCS...
SC-CCCCS..
SCCCCCCS..
SCCCCCCS..
SCCCCCCS..
.SCCCCS...
..SSSSNN..
.......NNN
........NN

burger 漢堡
..OOOOOO..
.OOyOOyOO.
OOOOyOOOOO
OyOOOOOyOO
GGGGGGGGGG
rGrrrGrrGr
NNNNNNNNNN
yyNyyyNyyN
OOOOOOOOOO
.OOOOOOOO.

pizza 披薩
OOOOOOOOOO
OYYYYYYYYO
.YrrYYYYY.
.YrrYYrrY.
..YYYYrr..
..YYYYYY..
...YrrY...
...YrrY...
....YY....
....YY....

cupcake 杯子蛋糕
....RR....
...RRRR...
...MMMM...
..MMyMMM..
.MMMMMbMM.
MMgMMMMMMM
MMMMMyMMMM
.NtNtNtNt.
.NtNtNtNt.
..NtNtNt..

toast 吐司
..NNNNNN..
.NTTTTTTN.
NTTTTTTTTN
NTTTTTTTTN
.NTkTTkTN.
.NTkTTkTN.
.NmTTTTmN.
.NTTkkTTN.
.NTTTTTTN.
.NNNNNNNN.

eggplant 茄子
........DD
......DDD.
.....DDDD.
....PDPDD.
...PPPPPP.
..PPPPPPP.
.PP-PPPPP.
PP-PPPPP..
PPPPPPPP..
.PPPPPP...

banana 香蕉
.......NN.
.......YY.
......YYYO
.....YYYYO
.....YYYYO
....YYYYYO
Y.YYYYYYO.
YYYYYYYYO.
NYYYYYOO..
..OOOO....

grape 葡萄
....N.GG..
...NNGGG..
.PmPPmPPm.
PPPPPPPPPP
PmPPmPPmPP
.PPPPPPPP.
.PmPPmPPm.
..PPPPPP..
...PmPP...
....PP....

orange 柳橙
..OOOOOO..
.OYY--YYO.
OYYY--YYYO
O-YY--YY-O
O--------O
O--------O
O-YY--YY-O
OYYY--YYYO
.OYY--YYO.
..OOOOOO..

bird 小鳥
....BBBB..
...BBBBBB.
...BBkBBOO
B..BBBBBB.
BBBBBBBB..
.BcccBBBB.
.BBcccBcB.
..BBBBBB..
...BBBB...
....O.O...

bear 小熊
NN......NN
NtNNNNNNtN
NNNNNNNNNN
.NNNNNNNN.
NNkNNNNkNN
NNNNttNNNN
NNNtkktNNN
NNNttttNNN
.NNNttNNN.
..NNNNNN..

tree 大樹
...GGGG...
.GGGdGGGG.
GGdGGGGdGG
GGGGGdGGGG
GdGGGGGGGG
.GGGGdGGG.
...GNNG...
....NN....
....NN....
..NNNNNN..

tv 電視
kk......KK
..K....k..
...K..K...
NNNNNNNNNN
NccccccNyN
Nc-ccccNNN
NccccccNyN
NccccccNNN
NNNNNNNNNN
.NN....NN.

ufo 飛碟
...CCCC...
..CC-CCC..
..CCCCCC..
.SSSSSSSS.
SYSSYYSSYS
.SSSSSSSS.
...YYYY...
..YYYYYY..
.YYYYYYYY.
YYYYYYYYYY

pumpkin 南瓜
....DD....
..OODDOO..
.OOOOOOOO.
OOkOOOOkOO
OkkkOOkkkO
OOOOkkOOOO
OOOOOOOOOO
OkOkOOkOkO
.OkkkkkkO.
..OOOOOO..

bigcat 睡著的貓
...........BBB.
.OO.....OO..B..
.OmO...OmO.BBB.
.OOOOOOOOO.....
OOOOOOOOOOO....
OkkOOOOkkOOOO..
OOOOmmOOOOOOOO.
O---mm---OOOOOO
.O------OOOOOOO
..OOOOOOOOOOOOO
.OOOOOOOOOOOOOO
OO--OOOOOOOOOOO
O---OOOOOOOOnnn
.OOOOOOOOnnnnO.
...nnnnnnnOOO..

ramen 拉麵
...S...S...S...
..S...s...S....
...S...S...S...
............NN.
..........NN.NN
...GG...NN.NN..
.TTyWWyTrrNNTT.
EyyyyyyrrrryyyE
EEEEEEEEEEEEEEE
ERRRRRRRRRRRRRE
EwRwRwRwRwRwRwE
.ERRRRRRRRRRRE.
..ERRRRRRRRRe..
....EEEEEEE....
....EEEEEEE....

whale 鯨魚
..CC..CC.......
...CCCC........
....CC......B.B
...........BBBB
..BBBBBBB...BB.
.BBBBBBBBBB.BB.
BBBBBBBBBBBBBB.
BBkBBBBBBBBBBB.
BBBBBBBBBBBBBB.
BBBBBBBBBBBBB..
-----BBBBBBBB..
C-C-C-BBBBBB...
.C-C-C-BBBB....
..CCCCCBBB.....
.....BBB.......

rocket 火箭
.......R.......
......RRR......
.....RRRRR.....
.....WWWWW.....
....WWWWWWW....
....WWbbbWW....
....WbCCCbW....
....WbCCCbW....
....WWbbbWW....
...RWWWWWWWR...
..RRWWWWWWWRR..
.RRRWWWWWWWRRR.
RRR..sssss..RRR
.....YOOOY.....
......YYY......

balloon 熱氣球
....RRRRRRR....
..RRRYYYYYRRR..
.RRRYYYYYYYRRR.
RRRRYYYYYYYRRRR
RRRRYYYYYYYRRRR
RRRRYYYYYYYRRRR
RRRRYYYYYYYRRRR
.RRRYYYYYYYRRR.
..RRRYYYYYRRR..
...RRYYYYYRR...
.....N...N.....
.....N...N.....
.....NNNNN.....
.....NtNtN.....
.....NNNNN.....

robot 機器人
.......R.......
.......S.......
...SSSSSSSSS...
...SccSSSccS...
S..SckSSSkcS..S
S..SSSSSSSSS..S
S..SSkkkkkSS..S
S..SSSSSSSSS..S
SS....SSS....SS
.SSBBBBBBBBBSS.
..SByyBBBRBBS..
...ByyBBBRBB...
...BBBBBBBBB...
...SSS...SSS...
..SSSS...SSSS..

teapot 茶壺
.......B.......
......BBB......
.....BBBBB.....
..BBBBBBBBBB...
.BWWWWWWWWWWB..
.BWWWBBBWWWWBBB
BBWWBWWWBWWWB.B
B.BWBWBWBWWWB.B
BBBWBWWWBWWWB.B
.BBWWBBBWWWWBBB
..BWWWWWWWWWB..
..BBWWWWWWWBB..
...BBBBBBBBB...
....BBBBBBB....
...NNNNNNNNN...

xmastree 聖誕樹
.......Y.......
......YYY......
.......D.......
......DGD......
.....DGRGD.....
....DGGGGGD....
...DDDGGGDDD...
....DGGGYGD....
...DGRGGGGGD...
..DDDDGGGDDDD..
...DGGGGRGGD...
.DGGYGGGGGGGGD.
DDDDDDDDDDDDDDD
......NNN......
....RRRRRRR....

snowman 雪人
.....KKKKK.....
.....KKKKK.....
...KKKKKKKKK...
....SwwwwwS....
...SwKwwwKwS...
...SwwwOOOwS...
...SwwwwwwwS...
....RRRRRRR....
...sWWWWRRWs...
N.SWWWWWRRWWS.N
.NSWWWkWWWWWSN.
..SWWWWWWWWWS..
..SWWWkWWWWWS..
...SWWWWWWWs...
....SSSSSSS....

strawberry 草莓
.......D.......
...DD..D..DD...
....DDgDgDD....
..EEgggggggEE..
.ERRRgRgRgRRRE.
.ERRRgRgRgRRRE.
ERRyRRRRRRRyRRE
ERRRRRyRRyRRRRE
ERRRRRRRRRRRRRE
.ERRyRRRRyRRRE.
..ERRRRRRRRRE..
...ERRyRRyRE...
....ERRRRRE....
.....ERRRE.....
......EEE......

camera 相機
.....SSSSS.....
....KKKKK......
...KKKKKKK..RR.
KKKKKKKKKKKKKKK
KsssssssssssyyK
KssssKKKKKssyyK
KKKKKKcccKKKKKK
KKKKKc-cccKKKKK
KKKKKcccccKKKKK
KKKKKcccccKKKKK
KKKKKKcccKKKKKK
KssssKKKKKssssK
KsssssssssssssK
KKKKKKKKKKKKKKK
.KKK.......KKK.

dino 小恐龍
.......GGGGGG..
......GGGGGGGG.
......GGkGGGGGG
......GGGGGGGGG
......GGGGG....
......GGGGGGG..
G....GGGGG.....
GG..GGGGGGGG...
GGGGGGGyyG.G...
GGGGGGyyyG.....
.GGGGGyyyG.....
..GGGGGGG......
...GGG.GG......
...GG...G......
...GGG..GG.....

pineapple 鳳梨
......D..D.....
...D..DD.D.D...
DD.DDDDDDDDD.DD
.DDDDDDDDDDDDD.
..DDDDgDgDDDD..
....oYYoYYo....
...oYoYYoYYo...
..oYYYoYYoYYO..
..oYYoYoYYoYO..
..oYoYYYoYYYO..
..ooYYoYYoYOO..
..oYYoyOYYoyO..
...OOyyyoYYO...
....OyyOYYo....
.....OOOOO.....

boba 珍珠奶茶
.........RRR...
.........R.....
........RR.....
........R......
.WWWWWWWWWWWWW.
WWWWWWWWWWWWWWW
..TTTTTTTTTTT..
..TlllllllllT..
..TlllllllllT..
...TlllllllT...
...TlllllllT...
...TKKlKKlKT...
...TKKKlKKKT...
....TKlKKKT....
....TTTTTTT....

scope 顯微鏡
.....KK........
....KSSK.......
....KSSSK......
.....KSSSK.....
......KSSSK....
......KSSKKK...
.......KK..KK..
.......K....KK.
.............KK
....KKKKKKK..KK
.............KK
............KK.
...KKKKKKKKKK..
.KKKKKKKKKKKKK.
KKKKKKKKKKKKKKK

dog 小狗
....TTTTTTT....
.NNNTTTTTTTNNN.
NNNNTTTTTTTNNNN
NNNNTTTTTTTNNNN
NNNTTTTTTTTTNNN
NNNTKKTTTKKTNNN
NNNTKKTTTKKTNNN
.NNTTTTTTTTTNN.
..TTT-KKK-TTT..
..TT--KKK--TT..
..TT---K---TT..
..TT-KK-KK-TT..
...TT--R--TT...
....TTTRTTT....
.....RRRRR.....

house15 毛囊小窩
........NN.....
.......NN......
......NN.......
.llllNNlllllll.
lllllNNllllllll
MMMMMNNMMMMMMMM
MMMMMNNMMMMMMMM
MMMMNNNNMMMMMMM
MMMNN..NNMMMMMM
MMNN....NNMMMMM
MMNNokokNNMMMMM
MMNNooooNNMMMMM
MMMNNNNNNMMMMMM
MMMMNNNNMMMMMMM
.MMMMMMMMMMMMM.

slot 拉霸機
.RRRRRRRRRRR...
RRRyyyyyyyRRR.O
RRyyyyyyyyyRR.O
RRRRRRRRRRRRR.S
RkkkkkkkkkkkR.S
Rk--kk--kk--RSS
Rk-Rkk-Rkk-RRSS
Rk-Rkk-Rkk-RR..
RkkkkkkkkkkkR..
RRRRRRRRRRRRR..
RRyyRRyyRRyyR..
RRRRRRRRRRRRR..
RkkkkkkkkkkkR..
RRRRRRRRRRRRR..
EEEEEEEEEEEEEEE

snail 蝸牛
...........K..K
...........G..G
.....nnnn..G..G
...nnTTTTn.GGGG
..nTTnnnTTnGkGk
..nTnTTTnTTnGGG
.nTTnTnTTnTnGmG
.nTnTTnnTnTnGGG
.nTnTTTTTnTnGG.
.nTTnnnnnTTnGG.
..nTTTTTTTnGGG.
...nnnnnnnGGGG.
.GGGGGGGGGGGGG.
GGGGGGGGGGGGG..
DD.DDDD.DDD.DDD

sunflower 向日葵
....YY.Y.YY....
..YYYYYYYYYYY..
.YYoYnnnnnYoYY.
.YYnnTnTnTnnYY.
YYYnTnTnTnTnYYY
.YonnTnTnTnnoY.
YYYnTnTnTnTnYYY
.YYnnTnTnTnnYY.
.YYoYnnnnnYoYY.
..YYYYYYYYYYY..
....YY.D.YY....
..GGG..D..GGG..
...GGG.D.GGG...
.....GGDGG.....
.......D.......

cake 生日蛋糕
...Y...Y...Y...
...o...O...O...
...C...M...C...
...C...M...C...
.WWWWWWWWWWWWW.
.MWMMWWMMWWMWM.
.MMMMMMMMMMMMM.
.MMrMMMrMMMrMM.
.MMMMMMMMMMMMM.
wwwrwwwRwwwRwww
TwTTwwTTwTTwTTT
TTTTTTTTTTTTTTT
TTrTTTrTTTrTTrT
TTTTTTTTTTTTTTT
.SSSSSSSSSSSSS.

scooter 機車
..........KKK..
...........K.s.
...........RR..
KKKKKKK....RRR.
.KKKKKK....RRY.
.RRRRRR....RRR.
RRRRRRRR...RRR.
eeRRRRRR..RRR..
.RRRRRRRRRRRR..
.RRRRRRRRRRRRR.
.KKKKRRRRRKKKK.
KKssKK...KKssKK
KssssK...KssssK
KKssKK...KKssKK
.KKKK.....KKKK.

castle 城堡
.RR....RR....RR
.K.....k.....K.
PPP...PPP...PPP
PPP..PPPPP..PPP
SSS..SSSSS..SSS
SkS..SSkSS..SkS
SSS..SSkSS..SSS
SSSS.SSSSS.SSSS
SSSSSSSSSSSSSSS
SSkSSSSSSSSSkSS
SSkSSSnnnSSSkSS
SSSSSnnnnnSSSSS
SSSSSnnnYnSSSSS
SSSSSnnnnnSSSSS
GGGGGGTTTgggggg

train 蒸汽火車
..SSS..........
.SSSSS..SS.....
..SSS..........
..KK....KKKKKKK
..KK....RRRRRRR
..KK..y.RccRccR
.KKKKKKKRccRccR
.dddddddRRRRRRR
ydddddddRRRRRRR
.dddddddRRRRRRR
RRRRRRRRRRRRRRR
RRKKKRKKKRKKKRR
R.KyK.KyK.KyK..
..KKK.KKK.KKK..
nSnnSnnSnnSnnSn

elephant 大象
.SSS.......SSS.
SSSSSSSSSSSSSSS
SmmSSSSSSSSSmmS
SmmmSSSSSSSmmmS
SmmmSkSSSkSmmmS
SmmmSkSSSkSmmmS
SmmSSSSSSSSSmmS
.SSSmSSSSSmSSS.
..SSSSSSSSSSS..
....WSSSSSW....
....W.SSS.W....
......SSS......
......SSS.SS...
......SSSSSS...
.......SSSS....

globe 地球儀
....BBBBB..K...
..BBgggBBBB.K..
.BBggggBBBBB.K.
.BgggggBBgBB.K.
BBBgggBBgggBB.K
BBBBgBBBgggBB.K
BBBBBgBBgggBB.K
BBBBgggBBgBBB.K
BBBBgggBBBBBB.K
.BBBggBBBBBB.K.
.BBBgBBBBBBB.K.
..BBBBBBBBB.K..
.KK.BBBBB.KK...
...KKKKKKKK....
....NNNNNNN....

hotpot 火鍋
...S....S...S..
....S..S...S...
...S....S...S..
..GG.WW.RR.GG..
.GGGoWWoRRyGGG.
KKKKKKKKKKKKKKK
KKRRRRRRRRRRRKK
.RRRRRRRRRRRRR.
.RRyRRyRRyRRyR.
.RRRRRRRRRRRRR.
..RRRRRRRRRRR..
...KKKKKKKKK...
....BoByBoB....
..KKKKKKKKKKK..
..KK.......KK..

bowl 金魚缸
...CCCCCCCCC...
....C.....C....
..CC.......CC..
.CBBBBBBBBBBBC.
CBBBBBBBBBBBBBC
CBBBoooBBoBBBBC
CBBoooooooBB-BC
CBoKoooooBBBBBC
CBooooooooBB-BC
CBBooooBBooBBBC
CBBBBBBBBBBBGBC
CBGBBBBBBBBGGBC
.CGGBttttBBGtC.
..CtttttttttC..
...CCCCCCCCC...

washer 洗衣機
SSSSSSSSSSSSSSS
SrbSSSSSSSSkkkS
SSSSSSSSSSSSSSS
WWWWWWWWWWWWWWW
WWWWWkkkkkWWWWW
WWWkkCCCCCkkWWW
WWkCC-CCCCCCkWW
WWkC-CCCCCCCkWW
WkCCCCCrrCCCCkW
WkCCCrrrrrCCCkW
WkCbbbbrrbbCCkW
WWkbbbbbbbbbkWW
WWkbbbbbbbbbkWW
WWWkkbbbbbkkWWW
SSSSSkkkkkSSSSS

parrot 鸚鵡
....RRRRR......
...RRRRRRR.....
..RR--RRRRR....
.KK-K-RRRRR....
KKK---RRRRRR...
KK.RRRRRRRRR...
K..RRRRyyyRRR..
...RRRyyyyyRR..
...RRRGGGGGyR..
...RRRRbbbGGy..
NNNNKKNKKbbbGNN
NNNNNNNNNbbbNNN
........RRbb...
.........RRbb..
..........RRb..

hedgehog 刺蝟
....N.N.N.N....
..N.NNNNNNN.N..
..NNNNtNNNtNNN.
.NNNtNNNtNNNNN.
NNNNNNNNNNtNNNN
.LLNNtNNNtNNNNN
LLLLNNNtNNNtNNN
LLLLLNNNNNNNNNN
LLkLLLNNtNNNtNN
kLLLLLNNNNNNNN.
kkLLmLLNNNNNNN.
.LLLLLLLLLLLLL.
...LLLLLLLLLL..
...NN.....NN...
..NNN....NNN...

plane 飛機
.......B.......
......BBB......
......BcB......
......BcB......
.....BBBBB.....
....BBBBBBB....
..BBBBBBBBBBB..
BBBBBBBBBBBBBBB
BBBB.BBBBB.BBBB
Br....BBB....RB
......BBB......
......BBB......
....BBBBBBB....
...BBBBBBBBB...
.......R......."""

#: 大圖，30×20
MURALS = """snow 下雪的晚上
iIIIIIIIIIIIIIIIIIIIIIIIIIIIII
IiIIIIIIIIyyyIIIyIIIIIIIwIIIII
IIIIIwIIIyyIIyIIIIIIIIIIIIIyII
IIyIIIIIyyyIIIIIIIwIIwwIIIIIII
IIIIIIIIyyyIIIIIIwewIeeIIIIIII
IIIIIyIIIyyIIyIIweeeweeIIIIIII
IIwIIwIIIIyyyIIweeeeeeeIIIyIII
IIIIwddIIIIIIIweeeeeeeeIIIIIII
IyIddddIIIIIIweeeeeeeeewIIkkkI
IIIdddwdIIIwweeeeeeeeeeewIFFFI
iiDwDrDwDiiWWWWWWWWWwwwwwFkFkF
iiiDDDDDiiiiiNNNNNNNNNNNiFFoFF
iiDDwDDDDiiiiNNyyyNNkkNNiiFFFi
iDwDDDDDwDAAANNyyyNNkkNNArrrrr
AADDrDDDDAAAANNyyyNNYkNNAFFFFF
wDDDDDDrDDwwwNNNNNNNkkNNwFFkFF
DDDDDNDDDDDwwNNNNNNNkkNNwFFFFF
wwwwwNwwwwwwwwwwwwwwwwwwwFFkFF
AAAwwwwwwwwwwAAAwwwwwwwAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAA

sea 海邊的黃昏
JJJJJJJJJJJJJJJJJJJJJJJJJJJJJJ
JJJJKrrJJJJJJJJJJJJJJJJJJrrJJJ
mmmmKmmmmmMMMMMMMMMMMMMMrrrrMM
mmmmKfmmmKMkMMMMMMMMyyyMyyyyMM
mmmwKffmmmkMMMMMMMMyyyyMyyyyMM
HHHwKffHHHHHHyyyyyHHhhhKKKKKKh
HHwwKfffHHHHyyyyyyyHhhhhWWWWhh
HHwwKfffHHHyyyyyyyyyKhKhWWWWhh
HwwwKffffHHyyyyyyyyyhKhhrrrrhh
OwwwKffffOyyyyyyyyyyyOOOrrrrOO
OOOOkOOOOOYYYYYYYYYYyOOOwwwwOO
nnnnnnnnnUuuYYYYYYYuUUUUwwwwUU
UnnnnnnnUcCCuYYYYYuuUUUUrrrrUU
UUnnnnnUUUuuYYYYYuuucccUrrrrUU
UUUUUUccccuuuuYYYYYuUUUUwwwwUT
UccccUUUUUuuuuYYYuuuUnnnnnnnnn
UUUUUUUUUcCCuuuuuCCCUnnnnnnnnn
llllllOlllllrllllllTTTTTTTTTTT
TTTfTOOOTTTrrrfTTTTTTTTTTTTTTT
TTTTTOTOTfTrTrTTTTTTTTTTTTTTTT

garden 小蟎的花園
CCCCCCCfffFcccccccccccccccYYYY
CCCCffffffFFcccccccccccccYYYYY
CCCfffffffFFccccFrrrRcccccYYYY
CCCfffffffFFcccFrFrrRRPcPcYYYY
CCCCffffffFccccrrrrrfRmKmccYYY
CCCCCCCCCCcccccrrrFrRRPcPccYcc
CCCCCCCCCCcccccLLLLLLLLccccccc
CCrrrCCCCCcLLLLLLLLLLLLccccccc
CCrYrCCCClLLLLLLLLLLLLcccPPPcc
CCrrrCCClTLtLtLLLLkLLKLccPYPcc
CCCDCCCllTLtLtLLLLLLLLLCCpppCC
CCCDCCCllTLtLtLLLmLeeLMCCCDCCC
gggDDggllTLtLtLLLLLLLLggggDggg
ggDDgggllTLtLtLLLLLLLLMMMgDDgg
gygDggggllLLLLLLLLLLLgMyMDDggg
gggDggggglLLLLLLLLLGggMMMgDggg
gggDgggggTGLtLLtLGtGgggDggDgyg
gFgDgggggTGGtGGtGGtGgggDggDggg
DDDDDDyDDDddYdddddddDDDDDDDfDD
DDDDDDDDDDddddddFdddDDDDDDDDDD

deep 海底潛水艇
CCCCCCCCCCCCCCCCCCCCCCCCCCCCCC
CCCCCCCCCCCCCCCCKKKCCCCCCCCCCC
BBBBBBfBfBbbbbbbKbbbbbbRRRRbRb
BBBBBBBBBBbbbbYYKYbbfbRfkRRRRb
mBmmmBBfBBbbbbYYYYbbbbRRRRRRRb
mmmmkmBBBBbbbYYYYYYbbbbRRRRbRb
mmmmmmBBBBbYwwwYYwwwYbbbbbbbbb
mBmmmBBkBBYYwCwYYwCwYYbbbbbbbb
BBBBBBBkByYYwwwYYwwwYYYbbbbbbb
UUUUUUUkSyYYYYYYYYYYYYYUUUUUfU
uuuGuGuKuOOOOOOOOOOOOOOuuuuuuu
uuuGuGuKuOOOOOOOOOOOOOOuuMuuuu
uuGuGuuuuuuOOOOOOOOOOuuuuMuMuu
uuGuGuFuuuuuuOOOOOOuuuuMuMuMuu
uuuGuGuuuuuuuuuuuuuuuuuMuMuMuu
uuuGuGuuuuuuuuuuuuuuuuuMMMMMuT
uuGuGuuuTuuuRRuuuuuuuuuuTMTTTT
TTGTGTTTTTTRRRRTTTTppTTTTMTTTT
TTTTTTyTTTTTRRTTTTyppTTTTTTTTT
TTTTTTTTTTTTTTTTTTTTTTTTTTTTTT

market 逛夜市
iKKKiiiKKKIIIkkkIIIkKKiiiKKKii
KiiRRRKiiRrrkIIrrrkIiRRRKiiRRR
iiiRyRiiiRYrIIIrYrjIiRyRiiiRyR
iiiRRRJiiRrrIIIrrrjIiRRRJJiRRR
iiiJyJJiiiYjjjjjYjjIiiyJJJiiyi
JJJJyJJiiiIjjjjjjjjjJJJyJJJJJJ
RRffRRffRRFFrrFFjYjjJJJJJJJJJJ
RRffRRffRRFFrrFFjjjjJJJJJJJyJJ
RRffRRffRRFFrrFFjDDFFddFFddFFd
RnnnRRnnRRNNrrNjjDDFFddFFddFFd
InnnFFFFFFFnYnnIIIhhhhhhhhhhhI
InnYllKllKLnnnnIIIhFFhFFhFFhFI
InYnlMlllMLnYnnIIIhnMhnGhnOhnI
InOnlllKllLnOOnIIIhnnhnnhnnhnI
TTTTTTTTTTttttttItttTTTTTTTTTT
InnTTTTTTTtttnnIIInnnnnnnnnnnI
InnTrTTrTTRttnnIIInYnYnYnYnYnI
InnnnnnnnnnnnnnIIInnnnnnnnnnnI
SSSSSSwSSSSSSSSwwSSSSSSSwSSSSS
SSShhSSSShhhSSSSSSSShhSSSShSSS

train 過山的火車
CCCCCCCCCCCCCCCCCCCCCCCCCCCCCC
CCCCCCCCCCCCCCCCCCCCCCfffCCCCC
CCCCfffCCCCCCCCCCCCCfffffffCCC
CCfffffffCCCCfffCCCCCCfffCCCCC
CCCfffffffCCfffffCCCCCCCCCCCCC
CCCCCCCCCCCfffffffCCCCCCCCCCCC
CCCbfbCCCCUUfUfUfUUCCCCCbfAACC
CCbbbbbCCuUUUUUUUUUUCAAAbAAACC
CbbbRRRRRurrrrrUeeeeuAbbbbbbbC
ddbRRCRCRRrCrCreeCCeEKKbbbbbbb
dddRRRRRRRrrrrrEEccEEkkkkkYBBB
dddRRRRRRRrrrrrEEEEEEkkkkkkBBB
dddkYkkYkkyKKyKKyKKykkYkkYkccc
NNNNNNNNNNNNNNNNNNNNNNNNNNNNNN
SSSSSSSSSSSSSSSSSSSSSSSSSSSSSS
SSSSSggSSSSSSggSSSSSSggSSSSSgg
SwSSggdgSSSSggggSSwSgggdSSSSgg
SSSSggggSwSSdgggSSSSggggSwSSgg
SSSSBcBBSSSSBBcBSSSSBcBBSSSSBB
SSSSBBcBSSSSBcBBSSSSBBcBSSSSBB

window 下雨天的貓
EEEEEEEEEEEEEEEEEEEEEEEEEEEEEE
rrrNNNNNNNnnnnnnnnnnNNNNNNNrrr
rrrNuuuuuucUUUUnUUUUuuuuuuNrrr
rErNuCuuuucUUcUnUUcUuuuuuuNrEr
rErNuCuuuuUUUcUnUUcUuuuCuuNrEr
rErNuuuuOCUUUUUnoUUUuuuCuuNrEr
rErNuuCuOOUUUUUoocUUIIIuuuNrEr
rErNuuCIOOoEoEooocUUIyIuuCNrEr
rErNuuuIOOoooooooIIUIIIuuCNrEr
rErNIIIIOkKoooKKoIIUIIgIgINrEr
ReRnIyIIOOOfMfOOOyiUiGGdGGnReR
ReRnIIIIyOOfffOOiiiUiiGdGinReR
ReRnWWWIOOOOOOOOOiiUiRRRRRnReR
RRRnWWWWOeeOOOeeOOiUiiRRRinRRR
RRffWWWfOOOOOOOOOOfOOeRRRfffRR
RtffffffOeeOOOeeOOOOeffffffftR
HHHHHHHHOffOOOffOOOHHHHHHHHHHH
HyyHHyyHHyyHHyyHHyyHHyyHHyyHHy
HHHHHHHHHHHHHHHHHHHHHHHHHHHHHH
HHHyyHHyyHHyyHHyyHHyyHHyyHHyyH

space 小蟎上太空
IIIIIIIIIIIIIIIIIIfIIIIIIIIIII
IyIIIIIIIIIIfIiIIIIIIoooIIIfII
IIIbbbIIIIIIIIIIIIIoooooooIIII
IIbggbbIIIIIIIIyIIIyYYYYYYIIaa
IIbbgbbIIIIIIIIIIIoooooooaaaII
IIbbbgbIIyIIIIIIIIooooaaaooIII
IIIbbbIIIIIIIIIIIIooaaoooooIII
IIIIIIIIIIIIIIIIIaaaYYYYYYIIYI
IIIfIIIfffffffIaaIIoooooooIIII
IIIIIIffffffffIIIIIIIoooRIIIII
iiiiiffCCCCCffIIkrrriiirrrFiii
iiiiifClllLLCffIkrrriiiFFFiiii
iYiiifCKllkLCffIkIIIiiFFcFFiii
iiiiifCllMLLCffIkIIIiiFFcFFiii
iiiiiifCCCCCffoSkSIIiiFFFFFiii
iiiSSSRfffffffSSSSSSSrrFFFrrii
SSSSSSffSffSffaaSSSSSrSoyoSrSS
SaaaSSSSSSSSSSSSSSaaaSSSSSSSSS
SSSSSSSSSaaaaSSSSSSSSSSSSaaaSS
SSSSSSSSSSSSSSSSSSSSSSSSSSSSSS"""
