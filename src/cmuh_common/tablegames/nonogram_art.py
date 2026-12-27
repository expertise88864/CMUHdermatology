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
..........
...BBBB...
B.BCCCCBB.
BBCCCCCCCB
.BCCBCCkCB
.BCCBCCCCB
BBCCCCCCCB
B.BCCCCBB.
...BBBB...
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
..........
.YYYY.....
YY..YY....
Y....YYYYY
Y....YYYYY
YY..YY.Y.Y
.YYYY..Y.Y
..........
..OOOOOO..
..........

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
.yyy..yyy.
y..yyyy..y
.yyyyyyyy.
RRRRyyRRRR
RRRRyyRRRR
..........
RRRRyyRRRR
RRRRyyRRRR
RRRRyyRRRR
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
.....k....
....WkR...
...WWkRR..
..WWWkRRR.
.WWWWkRRRR
WWWWWk....
.....k....
NNNNNNNNNN
.NNNNNNNN.
BBbBBbBBbB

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
..........
..NNNNNNN.
.NLLLLLLLN
NLLLLLLLLN
NLLLLkLLkL
NLLLLLLLLN
NtLLLmmLLN
.NNNNNNNNN
.N.NN.NN.N
..........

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
..........
RRRRRRRRRR
gRRkRRkRRg
gRRRRRRRRg
gWRRkRRRWg
DgWRRRRWgD
.DgWWWWgD.
..DggggD..
...DDDD...
..........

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
...pppp...
..pWWWWp..
.pWWWWWWp.
pWWkWWkWWp
pWWkWWkWWp
pWmWWWWmWp
pWWWkkWWWp
pWWWWWWWWp
pWWpWWpWWp
.pp.pp.pp.

crown 皇冠
..........
Y...YY...Y
YY.YYYY.YY
YYYYYYYYYY
YYYYYYYYYY
YrYYbbYYrY
YYYYYYYYYY
oooooooooo
.YYYYYYYY.
..........

dice 骰子
.ssssssss.
sWWWWWWWWs
sWkkWWkkWs
sWkkWWkkWs
sWWWWWWWWs
sWWWWWWWWs
sWkkWWkkWs
sWkkWWkkWs
sWWWWWWWWs
.ssssssss.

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
..KKKKKK..
..KccccK..
..KccccK..
..Kc-ccK..
..K-cccK..
..KccccK..
..KccccK..
..KKKKKK..
..KKSSKK..
..KKKKKK..

bulb 靈感
...YYYY...
..YYYYYY..
.YY-YYYYY.
.Y-YYYYYY.
.YYYYYYYY.
..YYYYYY..
...YYYY...
...SSSS...
...SSSS...
....SS....

bigcat 睡著的貓
...............
.OO.....OO.....
.OmO...OmO.....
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
..S...S...S....
...S...S...S...
............nn.
..........nn.nn
...GG...nn.nn..
.TTYwwYTRRnnTT.
EYYYYYYRRRRYYYE
EEEEEEEEEEEEEEE
ERRRRRRRRRRRRRE
EwRwRwRwRwRwRwE
.ERRRRRRRRRRRE.
..ERRRRRRRRRE..
....EEEEEEE....
....EEEEEEE....

whale 鯨魚
...c..c........
....cc.........
....cc......B.B
...........BBBB
..BBBBBBB...BB.
.BBBBBBBBBB.BB.
BBBBBBBBBBBBBB.
BBkBBBBBBBBBBB.
BBBBBBBBBBBBBB.
BBBBBBBBBBBBB..
-----BBBBBBBB..
c-c-c-BBBBBB...
.c-c-c-BBBB....
..cccccBBB.....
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
.RR..sssss..RR.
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
...............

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
..DGYGGGGGGGD..
.DDDDDDDDDDDDD.
......nnn......
....RRRRRRR....

snowman 雪人
.....KKKKK.....
.....KKKKK.....
...KKKKKKKKK...
....SWWWWWS....
...SWKWWWKWS...
...SWWWoooWS...
...SWWWWWWWS...
....rrrrrrr....
...SWWWWrrWS...
N.SWWWWWrrWWS.N
.NSWWWKWWWWWSN.
..SWWWWWWWWWS..
..SWWWKWWWWWS..
...SWWWWWWWS...
....SSSSSSS....

strawberry 草莓
.......D.......
...DD..D..DD...
....DDgDgDD....
..EEgggggggEE..
.ERRRgRgRgRRRE.
.ERyRRRRRRRyRE.
.ERRRRyRRyRRRE.
.ERRRRRRRRRRRE.
.ERRyRRRRyRRRE.
..ERRRRyRRRRE..
..ERRRRRRRRRE..
...ERRyRRyRE...
....ERRRRRE....
.....ERRRE.....
......EEE......

camera 相機
...............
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
...............

dino 小恐龍
.......GGGGGG..
......GGGGGGGG.
......GGkGGGGG.
......GGGGGGGG.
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
...DDDDDDDDD...
....DDDDDDD....
..DDDDgDgDDDD..
....oYYoYYo....
...oYoYYoYYo...
..oYYYoYYoYYo..
..oYYoYoYYoYo..
..oYoYYYoYYYo..
..ooYYoYYoYoo..
..oYYoYoYYoYo..
...ooYYYoYYo...
....oYYoYYo....
.....ooooo.....

boba 珍珠奶茶
.........RRR...
.........R.....
........RR.....
........R......
..WWWWWWWWWWW..
.WWWWWWWWWWWWW.
..TTTTTTTTTTT..
..TLLLLLLLLLT..
..TLLLLLLLLLT..
...TLLLLLLLT...
...TLLLLLLLT...
...TkkLkkLkT...
...TkkkLkkkT...
....TkLkkkT....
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
...............
.NNN.......NNN.
NNNNTTTTTTTNNNN
NNNTTTTTTTTTNNN
NNNTTTTTTTTTNNN
NNNTkkTTTkkTNNN
NNNTkkTTTkkTNNN
.NNTTTTTTTTTNN.
..TTT-KKK-TTT..
..TT--KKK--TT..
..TT---K---TT..
..TT-KK-KK-TT..
...TT--R--TT...
....TTTRTTT....
.....RRRRR.....

house15 毛囊小窩
........nn.....
.......nn......
......nn.......
.LLLLnnLLLLLLL.
LLLLLnnLLLLLLLL
MMMMMnnMMMMMMMM
MMMMMnnMMMMMMMM
MMMMnnnnMMMMMMM
MMMnn..nnMMMMMM
MMnn....nnMMMMM
MMnnOkOknnMMMMM
MMnnOOOOnnMMMMM
MMMnnnnnnMMMMMM
MMMMnnnnMMMMMMM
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
..............."""

#: 大圖，30×20
MURALS = """snow 下雪的晚上
iIIIIIIIIIiiiiiiiiiiIIIIIIIIII
IiIIIIIIIIYYYiiiYiiiIIIIwIIIII
IIIIIwIIIyYiiYiiiiiiIIIIIIIyII
IIyIIIIIyyYiiiiiiiWiIwwIIIIIII
IIIIIIIIyyYiiiiiiWEWIeeIIIIIII
IIIIIyIIIyYiiYiiWEEEweeIIIIIII
IIwIIwIIIIYYYiiWEEEEeeeIIIyIII
IIIIwddIIIiiiiWEEEEEeeeIIIIIII
IyIddddIIIiiiWEEEEEEeeewIIkkkI
IIIdddwdIIiWWEEEEEEEeeeewIFFFI
iiDwDrDwDiIwwwwwwwwwwwwwwFkFkF
iiiDDDDDiiIIINNNNNNNNNNNiFFoFF
iiDDwDDDDiIIINNyyyNNkkNNiiFFFi
iDwDDDDDwDAAANNyyyNNkkNNArrrrr
AADDrDDDDAAAANNyyyNNYkNNAFFFFF
wDDDDDDrDDwwwNNNNNNNkkNNwFFkFF
DDDDDnDDDDDwwNNNNNNNkkNNwFFFFF
wwwwwnwwwwwwwwwwwwwwwwwwwFFkFF
AAAwwwwwwwwwwAAAwwwwwwwAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAA

sea 海邊的黃昏
JJJJJJJJJJJJJJJJJJJJJJJJJJJJJJ
JJJJKrrJJJJJJJJJJJJJJJJJJrrJJJ
mmmmKmmmmmmmmmmmmmmmmmmmrrrrmm
mmmmKfmmmKmkmmmmmmmmYYYmYYYYmm
mmmwKffmmmkmmmmmmmmYYYYmYYYYmm
HHHwKffHHHhhhYYYYYhhhhhKKKKKKh
HHwwKfffHHhhYYYYYYYhhhhhWWWWhh
HHwwKfffHHhYYYYYYYYYKhKhWWWWhh
HwwwKffffHhYYYYYYYYYhKhhrrrrhh
OwwwKffffOYYYYYYYYYYYOOOrrrrOO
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
CCCCCCCffffCCCCCCCCCccccccYYYY
CCCCffffffffCCCCCCCCcccccYYYYY
CCCfffffffffCCCCfRRRRcccccYYYY
CCCfffffffffCCCfRfRRRRPcPcYYYY
CCCCfffffffCCCCRRRRRfRmKmccYYY
CCCCCCCCCCCCCCCRRRfRRRPcPccYcc
CCCCCCCCCCCCCCClllllLLLccccccc
CCrrrCCCCCClllllllllLLLccccccc
CCrYrCCCClllllllllllLLcccPPPcc
CCrrrCCClTlTlTllllKlLKLccPYPcc
CCCDCCCllTLtLtLLLLLLLLLCCpppCC
CCCDCCCllTLtLtLLLmLeeLMCCCDCCC
gggDDggllTLtLtLLLLLLLLggggDggg
ggDDgggllTLtLtLLLLLLLLMMMgDDgg
gygDggggllLLLLLLLLLLLgMyMDDggg
gggDggggglLLLLLLLLLgggMMMgDggg
gggDgggggTgLtLLtLgtggggDggDgyg
gFgDgggggTggtggtggtggggDggDggg
DDDDDDyDDDDDyDDDDDDDDDDDDDDfDD
DDDDDDDDDDDDDDDDfDDDDDDDDDDDDD

deep 海底潛水艇
CCCCCCCCCCCCCCCCCCCCCCCCCCCCCC
CCCCCCCCCCCCCCCCkkkCCCCCCCCCCC
bbbbbbFbFbbbbbbbkbbbbbbRRRRbRb
bbbbbbbbbbbbbbYYkYbbfbRfkRRRRb
MbMMMbbFbbbbbbYYYYbbbbRRRRRRRb
MMMMkMbbbbbbbYYYYYYbbbbRRRRbRb
MMMMMMbbbbbYwwwYYwwwYbbbbbbbbb
MbMMMbbkbbYYwCwYYwCwYYbbbbbbbb
bbbbbbbkbYYYwwwYYwwwYYYbbbbbbb
UUUUUUUkSYYYYYYYYYYYYYYUUUUUfU
uuuGuGuKuOOOOOOOOOOOOOOuuuuuuu
uuuGuGuKuOOOOOOOOOOOOOOuuMuuuu
uuGuGuuuuuuOOOOOOOOOOuuuuMuMuu
uuGuGuFuuuuuuOOOOOOuuuuMuMuMuu
uuuGuGuuuuuuuuuuuuuuuuuMuMuMuu
uuuGuGuuuuuuuuuuuuuuuuuMMMMMuT
uuGuGuuuTuuuRRuuuuuuuuuuTMTTTT
TTGTGTTTTTTRRRRTTTTppTTTTMTTTT
TTTTTTyTTTTTRRTTTTyppTTTTTTTTT
TTTTTTTTTTTTTTTTTTTTTTTTTTTTTT"""
