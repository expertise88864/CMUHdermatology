"""全院門診醫師，由 tools/doctor_directory/build.py 產生，不要手動修改（不加參數執行會列出內容）。

來源：中國醫藥大學附設醫院與兒童醫院網站的門診表，2027-01-01 讀取。
"""
import base64
import lzma

_DATA = (
    "{Wp48S^xk9=GL@E0stWa2mk;8*bgHU;NO5SI$Z!F3_`=Uw&SxjwSVBN9hEa;z&Bs6KhYoE{EQH3bSI5c5|E3J@TM09O+E)ZZ5e|8=jtSFPRobE>!%V?EKJ@E"
    "z>=v6N{sUC`~DnZ_ul73Q}AKm#HSuV{79^Nm$sW~-e2>Kj41I6iQN;<x{L5|+y2-jRWpL7b=b2GoKwT*MB%VYh6m4s<qe64#2E)nbD&3iUmqM92KOW%=K9XO"
    "Bn3q(W(jFCg!k|`60zvIkY0w)KEWAOj$0W(cq3aGB9_@-T_BdAw<SK-2-sIT2A_S;olKBVp6ta;&hY9f5LA*$*VMFSSiGE{Ru<|b%}t^@5Y;<lhGx3R3Q%R?"
    "PAp~t@G*nC&ufPwc)RgDv+%kx^&Q#uLb-h4D>9~-0r+f1E!hR*6=A?nU#lOYsu3Oelp?(~KrUCMe60x0Gex9GfisWN<Au(lUTW^Fg$v5?NiD&{bpz@t0q4|l"
    "Tgso53cxyke1xOvx3*36WZKMBSNh!-DT!0n&HH^zY3H7bKzN;^)BP)VMBFaR>rUD=Gp)A>)be#!Sg~9;>J5u77e7aF94<!;H66HjFw3gb)w|FhS%2QeLR}m%"
    "8}thE^M`a*5L|1336$yBMm~sVH4%BE7>Yi<X!&ET@Vk9G|F*_XPkmYn_6_jOzj>H(I|j0{(Coc$hg=Wu?3s9VT7*NCd9YxA@LXd{Zz=GqX_-7ygHKSPediSY"
    "oAF#7SVV(ng`PD|+8BZl4@Tws>%jb``gVOhEs_Nx!EkohtHb<~7@f%363}|$Xh44pG9s>8%l#*ms_>d`_uzCh{Tnmz*AsK5?6(S~CilFcs{TLP2Go!t;TulY"
    "z>XBeIoZvFe#>*kBJ@(cnQi8p|CX{ToP~B8{lXEUHT98KcS$t_j5%($tE!7Z?yotyh>rODb3qnzF$ojl+V)O2y7XeBIt*<)h6sLJDS4j+j;IFkmDpLL#Cor-"
    "pkq_<uiaZNbzK)U#lX`UGCPHF-*ENN+V!eJ*eFi190-eCb;~Y;@?M_f;nD#l?pNT820L^rfHVb_dc1FB4<>j?9K<m@Ep+xeIYdcAO}H*d(p%Bh6j>=nA4MbQ"
    "%r5I4Jpo($DH%%fU&_J(x<aXG!|AJMLihv;$#OP0Q8u9$IP1i4++2K&@H59kjm7nBKkPKHb6NBHb%#5Vj)%M>#F}R>n$~qpDnFS5mY?EfQ%+vS(gC3;igj}}"
    "pnr?b33wF!T~Rqb{%SKMImDV9K)@eiOI^ZsY}b+PV{zm|E(6oh^-zrV7gD<YP3%eusEUG3sbsAyN6io2aKV+<Ndf2%&j>22&ZETANQ-RHgRl%?P(S+Bfe2Z3"
    "jj*?BX2nz81bP%=Y+H)4-S}SzBy^WNYPG&PmO=}}TfR@alfQ3q2WTv%^Dc>TciKcMDr)VqY%N~~u07$&?m2U<*^8}R`SlSq<lqC~XJEoe#t<liT2CC}^TaG*"
    "uEkOr9oR&-Aj#=@Bf~90s>*84GNpFF(IdNrrRLCLjs$;zTMP@X1(5mUZV%Ibr>7|Fau_bhy<2KBrRP^5C5fuOg)7WUsGRLYO{KxHmThXn(St7b*OQwcX7kW-"
    "uz-#%2vNW1^%SaK3iH#<L0EL?hJkc=UV%*=MuM&R;<@b+Fl|xj&@jqeeivKahF*P8j5vr25J%Up5q&D(TV-lc7EOA|_=bC2LG3t=1o?YoWH%<#%a@wF82pr{"
    "p4u)!e%ni@4-)jgF#@F~zn6+2;l1B_(EB;jAipwkf1X>&gU75Xml#yH{elvM6wMhndXt^n-5v?z7?ud(-`AeOKxWWm$RTPW2?7PCF1k8axlS8&a1dH#M`y5e"
    "zGSnEh#2ef&dm3KxJ}2gnp9K<(nnS7go2JHNt0dnJEgNK!X>1&N>9(TN4lhc-}t^Vr00hD4CINlDzghIWiQgcATdQ?^RAJbphs5nOpOu3v`p1JAYd1ViFJv="
    "C##mdxU_mFX4pTj>UP)i1sx#A$0f3!+}XVM!em$@hyrVY<R8_!q2d%FPo?gN&um%NL-zvHae8k@ZR<br6zy(ovgOU5;{}`RxlN!SPuNa<K4H`-LB&@JKH1}0"
    "tYx_9nObR*_ESf-SbPJ<fnhKbQ|J<oGTu=LXg%)-$Lk-1xs^L~<lbRnKA+B|-Jp;WGH0k46fOdBxb9~4NFJXr<K<0<+4bI+PV{md=|pwZB8uGqiw|E*!Ahn;"
    "#Lss;;H|%A=fG6-k$a@QIYTfmN5o$pEUhgE;|tmms<DsH6MpzdF&rwOO`T=Mp8p5@zHDM_{*AgK`myYY7I}14u(M<<NwCCbduv>R+noR7KEWrSP405N%Y+=#"
    "-cPw-%C#D#YobIM7d{n-tR5H?TCcsOIbVKe8a}vITmubG+ylBYZ954$Z4o~HUoka%_IR6%p!)cTfMT~i6~i6WZ3}T_k;HQaiPhDg{GF~`(0Po~=ruU1u45Mp"
    "BXxG;+AHp-gVjsDjfiQV;Sur;9OOMC5)kvDIsD-gQmms|sGSfly<imt?)aDqVql+-EEEdQOWT1}RCLgta~vX6EIeTFzF$J<r*Vk(*eYN8DBWdTQ;Pwr5y{Gw"
    "R!Je4Qp7b>rFg<hA|e&nZLZ)X#mFHxxvZfmZo7v>WQMgaB>s9uXj=7t(d@o$-zQRonZOSv4z>A!^PuRd<*w+6v6?d|JR<sku?ydj@-a61va(7#jT(XcJ0yB?"
    "+xz(=p8>u_xC8nOs)Rdly5>KcEK@}71abq>T*#_g!M(fKd%ezH^ZhJ%&bT9=nh5pC68oKz23S%RmQQ89um=e)RjnwrslK@AK64CYCNT!HO%Pm@=_~%7{$K(X"
    "mpiHNRYceFk2>O~&VBw6_#+Nw;Z2hK>c8k|Y-VXd%zVv0;zEx0!;n%;U_!KL^NQX%e_Z`2fjWPhR>xz;Y;3Kr8lf5pTefThK8}=!gu<yEOGh(JBVu2?T@yiL"
    "^k&P_sM&U<)5GN^1cShBwEt^G`Ia@Dyp;5}JstxAqQRQ(6HURulI^=q30iFDu&d;o*;fXz%k}p<<Pp#p(#Hco`+nf!&q!BGg6Z@(U#xTP$r*uybP1bQ__qnW"
    "#{QS#$TU<R`i?4$sr5O)`m+lu)Hr28>3P9^)!K0<WvsxNI|{oh_->8OTCbV61+K(N(`DL3E-b1|W2Nrh7h9b;=|aULKq+92%^o2SmsF^YVq|IE`61e$YwDaW"
    "fDM3=8S^Ip*U7|m41$I|u4Stmo?gr1c{?ExSjAq61WbD?JjX&q3u?E>L;JJ*u|I8(kJB#0&0~|kcDc`j<&AQ0JFgoPxOMYiPbR`o%`aU4`oAx3CuG)wpe^E~"
    "SxPPloi_6AN$_^WeXY5lKgxXQ5^J^Xm4!Q7asJ=7ZSQuk79cEv3U!@7T~SD<Nz|N16py%);a|9-HY#_VkQRty>P<as;aD>P@d40s0fQ>%!1R_&kWMLe5Mzct"
    "x2r22lxzslC!mi(ya}cw3`6sYq7;`7F89p{LS?6$TCSxvG`2S?!+K0omRET{4&7rsG~t?Y6PK-dt*>FYW_su4zz*i1pazrL^~!bRw(Ei^?q_azL34T-hSRrE"
    "fAV7&eDjIVDQ|=V<L$&K5Otou6umo;MjU^%wqYnpwV=Wg5dP!+<gO1BWd$@i7ndhIE}w5OMM+OBp3zYnh)lXzB4PCC2sN1jgEp+!>>DFo0g#81Y6uEIWF&p;"
    ")fy;Co1Q*NW9&AZR?II!hQ7f>Ft-r}3y?CmcH-oP#bbRrr`=n<yz)q90HHJ<S)u4;L!pmI(4&3?%-gN<g}9Uzw|K*hKU+FQHXs0IlPODb)ljY>k{oy30UTgy"
    "D0A>fo-3G~e5zX$D0AQDSlENsk4S!fS(6OzF7CK>t#u@u;}P`+DEJ<wcX=d6K00&b+TElgeEoHKKL!f^&3Wt*y`Em9!|V=ejwg5rkxup`{D2law_A2uqoXvy"
    "2OFvcfhNSbR)11H(itJ75d}i$R)L<*0svslt8_-`r3?s>^uF8I{~?gighxnU(aTntC0^K6zLlI0)u4sT?_rt2`pD(uw&1E_|7=JExz}LIq&0h-9Bm*J41Enl"
    "#q*bT?Rrl#AYU-(MVjqcVHst_PKo*odGfHgCCc@5DNNB>=0@-}QgyOtOK~eZX8bn4SF><};CsXmtI`%io+hgS(h;ps45R~m=#A}r6-$=P_04!g23$)FA!uC4"
    "98x87t$+3iLy1AOVp~X4u^tRXxX>jZJD8o}rWbQy6Cg7vv7Oa}4RuxbEIL!%-^9FzB#F!<N>PAW*g-PfyCckAr%m^ODfmYZFP&fgoGx_lO)A~7(=9g;m0LNH"
    "vS`_&e+#2QRTr3MyHX{ahZa^SL!!2asIR2cR}J2AKi=W!V`2GM^ZGwV@W7@=4g*k0VEd3JwG1r@r=JG~+z!GMncuC+6@`~p?|HiSh%(yGIKjLKe?*D*Pr{c("
    "eFnn$3&DJA=xwc*;2vRa7R7Hm49=!+D#e@Wcva-uZsWE>Qaf3t3^*~c-43Ksy-CtufmLl*FgoMYzEP_~(7`Db6h$s5Z`G)0r8kq68~7&}9wA-7Ky4k;i~2Yl"
    "!XfYn5gD}6^L0}FIPzOI_KU9G?(6Ts#JkPkbNsW9Fe>Y&e1eont%?4h01DVysSn_u^jP6w3m<>0rgd%|8s58GqM{d$#8n=H?($_q6IzS&U`J2+kHyok84TPQ"
    "*j|KI+sHJeB%*mk$e1l-;tc1BzyK3`C84vn#i?>Tzwd?lPydrt>FIY%9|hgjH<rOhDmxfSw4P4FvB$7N2@vo85!qDTBs#CUDyF3Och7(G0b@5IYM-|Gq0WsN"
    "S|3RkRrGpk2GGwR6}P><)C4#WE)M-zZ-X=UGRk;~xPb`??eh6A4C=0?t<nIqtpRZAFKr<>9{IC&1&vG=xt#NomjRI*5LLB(4o0>vgtX<L`5|&boD!<4S!zp-"
    "a~b1r3w6iZj_->>zB0qXX!}gIj{?(23ATgR;I+DY^4qv17Ra+=HsZGIsSi#%8rIVD3Q1-5;N1ixB}N$9=#bKc_E*do?P&}?yiv-gAps~~C?5&nJZ7)?G2|FQ"
    "KKC`*BJADC1~+P-1Om!$mYi*IMnlR)SPK)2?4wdm^_OET$N_}`YYD_;nu>o~t(#dfQ+tt%Z4!{NNZlo(ZQ~933Q?A6zGUtDKd5+{70*!A917%)wkF%6z?fPw"
    "&-|xe4<uIl@1aACGn<LIlz#u~8!(kcwJlKe872fkea~c;wvuZ=+2VhQ;%>$GEq1|SxS2|pbq4$Hf_7{uf>Cnz;-^*twOBmXXGS{eIo}<C3meZ?mfu`kS$ced"
    "fD|_73I&3KFB<`IxT^7!Jw{(phDgi)iNr`(%V_P+0ZB_W_OSJ3u;VbUr8t)ojiaF@VuJ1<*vCq#9QeMJtXl+Fp26W+l$qFo&#{_MiF@3aFzEwcgmkDCCvNdX"
    "Q^_5@3HY$yu|5}MN5x&QO3+Reb+;JvKd-PX+1v~orQI{)i}DHxM+!@>VX{1|vb2{`6NId?&2rcWz2|-=&8WXBs$2dz9IUZO(AXw<uv1Yc_)YQ1B*HrCp8f(o"
    "2nw4&I^eY{`*cX6m7*kaL(2{0Q7_EeJv>jbnkDdJ2pA?}LtFO78JF`RO$yC3#_L{6AGGI|rd(&4Zliz!+<yx0W|&NA8>86^9H&Y>+Sc`SbYFq>4xtb!RYoGO"
    "f!gftYK%`*V7sd;33?wjomif(9+pOiedcX8blIPI5#Q<9xX0)Yf6N$dHq_5!;?*eN37-TxIbz9_0=TZGYS=eIspT-Y5)0lpp{$LpZrxTdoZOcAg+K*@9ltHc"
    "uMBQOu_N4oBS6SC<PQMUKJU@Wpcr<rEx+i$gUg9>*T$~*$75mOxS)t_7;?mj`x|{$At6cEpN_lo#Jr!EkfP?Q#ZD^qfi{2vF!YIqH+@1Oru%{GL+0x+70=xC"
    "AE5s?%yzQK%{A8(cU2Pjwe6*Rp&DgC;IC$mytcseX}Z>1)p5^_t>J({Ei2-3wP(!MRn?5-eK`w9NzsDJ27#N2jZm~Dn_@kwxn%?ffLqod%G3hD->J|yiQe>_"
    "21Gh@>1b!X^t!yIoxQ4zP`5?~qi5+&T39agz@=T6+C3ADR?C4dRr*&Wjaxkz0_50Y54>hUmiK}%Yp=0HQ?)m|>8i!D%$1J^u*LBi|KHS<%s)Id%rk&t#P8GG"
    "&dVV?_4bwq>HBLKb!1&8XO6?neU-9V{->$)wYIU={&m-uqGeoqFODzAX&?}s=$InDae$09Sj~}Gf?mP(P6hja4~8K<K7n3}EpmQ<Urw`fUeIVyv^^H_{&Ad8"
    "%)*g6AJPQzWbIqZVV~<9oP4=wrb6~IXy(N=PX;f}cdcW924G8I1mSx#iUtaBYkmwDNPyRmlg|SaZCR|*GmUcSlnm86O;7Aj0eb*Fwx~Y&>6R|d4Gfp&^BXWl"
    "{&UujF6+$9_+tLvkT>p-9T+YqOU^LxHM7{151GPXdc_KUt+N#OzdudeX4(YdgD0@?AH@aB$aT2$iREDg*S(Y)e!9@7?b8=7SqpSXxZ!p-T`G55-IqR#rJE5T"
    "9(UMyt}-!Kj4s(Fe`hVST&`YBu*nDQjlyl>_V)A+1Pxtg60CxWqC(YRiAQK3RXhV@b$(RlW^^zcqhLqE%ejg4L_%s<a$)Wu>rG{S6|1%_Z+*C@rz^QH_b3Z5"
    "Pf0u=0vfu(*$}q=n_joaiF;p0${+0b6!u;x0rOCIL$rd$T`mlSL+a6Z$%_z=qu9r6L%-$<Z0I*&w(ma0?Vm?mp-Vx=+p4Rx0pvTfzw#&)chYR3TT94^#bMyA"
    "VZ5TlecHATdCV9E1+IAiTPjEgZB_0A49knU<R$Mu%%$YXDV!Z)r^}ht(q~F8_oyoj)fmWC|0_oP?CW_QTf3azd9D3ipV<~%Xzm~+TQ>(KTh1sN8sV=kwHIV2"
    "xU&uh0_4I{upa!<^Y9&Ad`w!~%H%kwF{wv?hwCtM)68E%?{})=hNmaz1~(x>vr&?*&$OA(oW$kS>A~&9syurN@E>=e&VIw}RQB}lbo$yr@l&E=Y@(SufFhn#"
    "pnAfR7FBrQuN6H?8q#ob^Al}4_5+>NJ<Bu`wwhb`NyON<NTV0PcO6^;u}GE$uF`V8;d*LAEe>2*I|-v=lB;X`iggnt%h)sTrY_EsPiBS0qTM?|xzzDVS>}Un"
    "=SMmP7TT?$)&~ycEj%^s=D-j9=vfhMRVc<?ajhoJ)!Jv0$L=^2HkdQam+&O2uc5W18Y*oxJTPmR^9>e1bhUDdJdBi&vEkSjj;W6<RR>lpoNDdAAf$fEXl_?("
    ">(&Fm{s(rJ9KxZ2L*}JNwXCgb3bcI!`1~N}alY_<Gl|v2^{!1kNbVIfpb=sT8xpoIeb}k=hDZ)S;QRz_>IpF0qRiUAcOwfnfw13-a$CowNKJy`KSA}h$xWqZ"
    "K^9&ikUBcM^Ys?1(U&<@>b}ACP&o)h|F@Vw;O>UTj&zvQ=#%cnI7XjX<wVvtL}SKLRj0HJI+qY{ARi{0Zm+hoD=Mt_5HXXsr}@Ey)^TQ4su^7JJSa$;QxYMk"
    "bL<i5k7f(V^dfHwNtjYSSr&KXH`x5van&9qDH6JVuX3<lEdPCXuwkhI-mwoF@UN`D3^oI`{04d}!M4b#4Fv-)v|YC)fI_Y~7M{GhRZDG4$*odJRVqY&P~D7#"
    "t*94|#|C%|&m4Bx3V-rdTD*smV=AkH1$tp3yQ(;LHyLHan5)O5vCxO1N7Pn-VzcI&WFo)8uab?R*NUVpzV+r8j*HH>ZcJ2d8)#hZU6_`C@z*QM9h+Mt2PT^H"
    "T<CS1U)0rp9iB52jNZ#SjHQEADSjcP!c<r#@m3SxOtH=WMrJ{xQzi-Dj&TGJ*X7lp0=*M++RWcg+tG4a>AH|&K;`<-WK$JtjI31(@3(K<O}SzV;DgF5XmB^5"
    "y3fLqTFdB$RB>^`)~hoAxqc~G9_cFaG-(Wn*9$|?r!(gH0RKp5?suv4xPGoevpCdmd9|P-++QeP$6t<-=4PL9?=qj^cwT0_^d=^b6OT`2#vDKNUzVsAsHY~x"
    "hXa=R(}0608L=kwFDi<tM`DbT;$xxvl!royp}^!Y+?XvyJSlV+PjHjmsX)Lm0xmoxv`9mQ*HY~Ykg3L`7_Mp)H5>0JdnOv)qcjDG`kBJ5QTSkZObYa_Xczy3"
    "<k<^ZUKiuw3%?V2ivl&2-Tl+@gqCyqa603|aP$JL)^BfVQd%>-c8ce?rQN;r0|~?ZBw9x^wL^3(!mT`~S&la$bfqB1pBjzt+dGcRgJ0E0hG+9}+gWlmR%*fz"
    "k;0v-F;nf~h<!XMkCKTR#@#Y6lA>9^ugw)Tm2E)=$2QW&*oR<9dGV4@k%*^tCi_k<-lpV5?y<&;2BO^>77!)69)n&ld6d#k`Y)yT_PKS`pyPy%r#>c<EKMWI"
    "7#yqF1RJf0q{clyE708e@7vtQkLw^dXL70e7a{|icp5!Kyg8z~Za${jwsMGm?nnwxHXH8%v?)U_khXdff`})@zH=;8wzx0>=DNP+pv74jGZwkzqN*q?Q*Caw"
    "v8u(_ZJt6#nDRsY;2BaZ3NV?F;+I9+Drp6u<qbsZsXm#-6s#*c?W&%~BEmBSPOKa?Dh%#XnBkp$9z!=tiyx3Uz-487vb0J{V}R54KPR=qITEbABAsBunD`qg"
    "s7eg$y<KDktJEBcK={2H8!&l`xPP^2H+9t?o$VQX&u#i}QYn1Oe2lN_@qxCq5H5}1?!e;DP6e>~t(8{TREWN59ajPhR^GNE+{vYRIC8~bLpZ250naXB*hync"
    "z&~KgHo5Nsz3<Dk^!pk>2m?gHy2<GarboQTes*u1ekG(o-aZh78iQR(<QH8m=36G1<hGQZWrb(F{oDTeMH`q!K1B&UC5}P1GzNL?bSUa}@|C`=VyD-gdhZkR"
    "qB?j_;pvSJoW|YifaVrZBg88t5Fxk$#bJf%EJd>d2EK|3F91F#%cdPubQpwX`f<ARh?3lyd;c~DlM}%N<2GT=qR*4h`Lo$`;0!krm>-4}_}9<x0WIs7V}EZ>"
    "*GI*iRS!4sq>!gb!(9I&6`S2NsB$5I9sp`XzSc>FuDuEP1v_UL=U597qtSoZ$JbloW>@2@D*}X_d3I-~_I6%eX#7+&AwLLrmXchs40MTg_fvQh921<Jx!2y^"
    "7ebvj%T;lx7a&3<H220(YVkN`cuq^EsAMsfeB6wP8LGgRP^IeZgW;i`fT4epf4swQZ;%!;M>FoB;D@LP1H+t!l)mW}-l4C$$1NC<!wIWOZdYdVrBf;KW!BNz"
    "IKH+fYg4aKk<6v^i_BMyUKCA?HS0SvfJ`&Szl_D$3ydSoU)>>6X+wHVDgh<VXW<GdLr)N~Q2Zmje7K2^copKI?Cgg=;8+b;(dyoQ0WHxy2jmY$NLW5PRb&G7"
    "1oo+Bt(f{M?&x<8V7+@xGY^_>e4qvKv0rxa7j6s|3h_eg3f7?NEmpE(lXOi%#ULM6r&NKEL!ikkcr?4&+eZ%@>(w=tzTAmudFQ$biajfDT@2cbt80RDZ_B8I"
    "#5|v!s&=0LcaC;sf_$n3<Lbmy-|$>IvYdph4WDg?oODDE<USFey2DQr>_IX0*7WG-&{cAM(x2D+K^bXQ_|cmRq3H|+;jv}L#}GB3D{<{wo=6vmgks^PRc|*3"
    "vh4gpKUhW}(c_ABbw7u@{j>__Nne-F^r_HwRb7hro|ZAgkpc)t!B~n5J^&-3IqkN-pK4DiaHQ7=9pe6U=FT!-noJ5Xk?25H;aLD^Scu4MTolnG$hnL*Ieoci"
    "(?aU!#7<U|`8qx+23?l@M-(crXs{nk15y6hW`b{-DeTn?0DSxGW8+`Bb`+!klWno#m*;|U1B75=$^uWfNObuA0h=6*un8bioj6&%Q8IkHG0?Kf7Z_I@K=-5`"
    "d{AO*&Qi8nJ*NvA-FO*1r|o~hf@);P5!0qgBjLzvBY9@mCWn7v^R_EyEs(?B^b&=@0eEY7dSHw4pWPck#rKpb#z)Ac-EtRGQ|ZPG35@A;n3@IJY}2H(*(F$`"
    "nfhaP((S@$x?7sX<L6X_bsmFDHrzn%|4|xjTE-|hNH7QB?_xvCc<?IpgYv!)70365GOYty`?)S_>_Q~|L2{FR^{>61eb-frzu$oD(}6VqNTjVhHCu-}Sl6BC"
    "gbsU)A2H=2rKEPP1zZg;S&z#~guY%ZD$zcy{yk}Ql6yL$c@hptJN(Fc?aEhAhUU;sWZy*hgj-{!@2NH41A7<Akwr4Qz5$L33<W8%N4sR|CHaAS@bU5^JjgNL"
    "7*%~JUm1AESYHpgM;1fP-9o=37jhP4|BbK<>lxu@yI@NNRmXN^kM6uhL}Ap|u&fl6aHCPj*+$N!UKlxBL#i8Om9s*7;EL8G7Rc;%!(i3^8IB*9hL&~V3!7n0"
    ";n5@hYwU17cSBue$UTCe#%bpERPqbzsnAMZ8)OkZ5dT#BAtYy~Wvpj<^pE0GAT%$nTPX0B>|esnkHnlRT}tD%G)wshIt2Rdef$Je1K)A6TJFm~$Cy5&^)x^R"
    "HV(EEa1->4R#AG0*{5V(DeLQMHp(MpUYqm|h?RApH6I6n5ao(ma-&n0>u`6ar5J$<k&52%pYmbYe)sDexa3XeM!)79eoH`I)H}T-{M^P9ewg#t<jkdO8>T<%"
    "q#6evXq>Wp2BnsW>>Kmgky~VbqUdH>QSTss6qcxujYLIvq07hF>sOAHyyq!o6jmkhW@qN(>#0FwK;dXB=GI;iS|Sb*<+U5-8Wq|rXa7IYMhMn!@J#bkae)x>"
    "<MA-*QA36fVXC^@n@nrW)f_pe*=L&%skuLv`zwuikj4hG<T|X-Rk=J+>z<T27i>INCvZB5wW76VW>p<cQ*S81{bkIdT`Qx}`%vo=L9{Oq9l>B6BdfEuR`#Z`"
    "LxH^kAN2GP_u0oE;?cpTW_;N2@J=TxTb}1L5rd5xy3cOt{?x5OQjA_0?p}Ml|G<h`TuI7e%HN(rygsGta}Gt%v!fux=KYS3s3aLEhZya;Z^tj&2Kz{|1CkMA"
    "(RXPi--y`Wf^GB{nc{N`2R2iNLQD6ke&MfX7j%qcmo-FfcNdwwf$a+O|J-};WDtEJCJFjwSBlW(UB^>C=}w(e=;sQyVk|Ybgdi&W=%VrH%GIsq&Q}yVy)Si8"
    "L4!l?>uJ)Lyla1M8cFh&A-Wfx(!ifW89c~!^ZjHrF-b(r)zgd@c!nfFHRr4leacyM)@~$SS2l~fY>G#U_Qz8rU2oi3E}PwaMEX-}gk9%^ytG5eh?=FB``+$j"
    "N%;DR;Sw+Kh&|?clUe4mZqsZME#yKLg=`VqKPyLkX5ko5PMNU88T%8&Z)}|o{;y^w?6Ty1#)Z!`3&%`An?fA7BvA0+!$VuRV10&aA7k5^GA{7-M29|JN|h3^"
    "cPT92Z7Crfi-vK{nMKA^Rg$<pN*VH~>0s~?7#?@Pt^XDP!b@n3B{>zx0cMW$Jb<{7g2Ndjrli;Ia>t^WxpJ<+)%1BWFj*hj2&feP^nugdC;LT`ZUV60=}F8$"
    "5h8aNb-h_4YHmxDi6pNoO~}%+u~2y3x}5AfyioyzU|+EI;2R8$1f1`r@`_Wi03<LaZFaZa#sy(MNQhw?Aqr=Lad;Jd(IYf3ii?wr_MMhG<~bJjuoaCXj{pBM"
    "FmQBBT0X;;hWiU5G3L3(B{;yerZZ^j5l2z*Imgs>NSuRP-pJ`R(pF}c&b;=b9hbXQh$cc(h|@7*8y9;JfIdlsL6=m!_OkmUNPb7urt4TSX<84)ZXMC3{rSP%"
    "?};Pf;|oABa{Ca^jk=+%MkgFKSQ#~L4b+&(ytdzbVH%_qdBVU$tN4Q3pQwD$h_*oh8O>!~NZt6s&=vSDmpw-vixr1PcWF7cgUleRnqdU}X=X@WM9TVU(q0;d"
    "Ly0zBBpKX#hMlVZJlhagqj)+TT&IicR`EE96=UNSJ9<kGm)z|YYu~)c52jZ?zaIEQo2Kcd5M7<5rZ~q>gm#P}WP1ymnRgn!e9XmX{A`J|5v{b|Ho>GkFcX|A"
    "Gyn)aOTV4>Mk0JXr2s8Bpc)nkca+_dP=|fH<fz?%P|?>fa0-04Alwo{NcT~c2_`pSbNLiWl7u>)AQ9%kUFIwzcxFw92*c~Mp7sTIGH)rI%^qtOtb*FB`?pXe"
    "Y#%oM4dKw{>L|}FtMoWp$L$sxCJyB3Z96!fNP5w1t%j$iJ<J7VykhlJIklrQlIUNOlsQz^v>9a`)wp0^6E34;7OVly_ln~8cyt${vL(W&83&^~fJTlpci0iF"
    "WLjeCWDk5c)9}2?5Sfd`z}oKknFsy6bsbkbtNzqlvQp>yn!?*@6Sp6_&B?B4mB3yF2B=fQ!oDYPjhzp0Vx?F4J;;au!83~3@Q7=`0Bssk?siT>U9&hPSr@IE"
    "mZ?wcZF@L_JHXn?U9}Q(#q@UZhb`sJ=KJ2>JLQ*kZDDi#khDv_ZT})@4s5L9XWozmG;+d2qH15qj$dH$eu(hUo=s0@DPY>g2Q#*8c-%1{2_ncdgp)yK<XGq3"
    "fVJnd(}jwxVgQ`-J^AU6_nHH={$!myENH?2^{?<4ncCKJ<GD%>uHX$D3|aXB$CQZlih1<G>U+{JIw3Z^u{bgZUenLq7n4$=%EEc@;yTZ3xDdYZ$ok~?Kg^FR"
    "GuXdid~yd@P9iL`X^W(C69U1VHO40RSBN~%_><@bX!66N{whf^&}AdF60?u=5M5vwPz5&K5P1n6-TcFLm_{lcN0YYrRuOx}bV0A-(LAg#%=mmrhap~$ql*i7"
    "vKpj4^@4{t)SFVFx?0+aH2YmZ3(5|uH%=l+S99eXA9h}VwpxvU368x$_p4^^OkgMK$88DysPeGLM0~WYwv?csZacEnFI+J71)3HI)?y)PUx5c@75$+Hk&t&l"
    "F=<62H3w-IE)j3^*LflXZ~e|B{9_@%3`Ds-Q+v;Db7x4~Jm7Odn`a=N4f%Fqv2d!jrV_yxtN6nt?`^reeD$rB@u_myD3yd#yk@$?qSnyPIF}+RF8wW+RP_zV"
    "?VA8MXd$H7sAdbCjgrb;tGX52J7TLAnv|=(XfX(JhIZnA1dgyQvLCJ<i!F)V@Vblu<T^8<5;b8&Z)Ia(6lkeAn^-{w?A;6$7aiF-g1si~0c&;1{Hg-XcnACd"
    "lo=HZm1kXZS{x;rsIzA5h0^FSy~2m@hve9Q$fhh*M&$dDdqVxZ9Y8x$%uC0~!51^i@ut*ib#>z0;6Zj;!VR_o)^BD$C7z^i^Bse0@o?b@^_ha+oy5*wltWtp"
    "VdKUTq_Yv1H}qTfAcO`#yLN}21^&O`CVsDfIK94kZqe83Va;I4`jtWo#7$7F>6GEen`I_&*NE3ly-(^4Ka(EC)vqBKaR8&H9hnl*_(cKw!WObg4XuPcyQTY_"
    "2!5&W$4N!w>)XgaVqQ&$2bh`VV%Dds(~qu&n*3?&1RRg}Pon}MY7LeWW*OS<X#GNybSjUT<duM6o>)_@u(x>yDh;JD9n<uynlHRN6NbrLi3{6&BFq@lrv&NO"
    "&fE>0D4ghy_Cr31lBQaQ-9pK1zYMA#)_vbBEZt;ujrA1agqikU%-ELnK0D_v@WL!FjnC!?>$KxO6e$E-c5B{gqZniZ>;B>|ZTy%4i1$9Mpr<!^y6XFBUm%oC"
    "I;GMdIg&1xZOFnIXUfb4me(15ZK!5C3XK|W1tGG6-R9<u)4kVQpO4t|l|db<4<`hp<gB#R+^;yDtq(bBS+a1x?~kEyz3<-nGT348Nlz*z{R^?Cqp2*BT<`L+"
    "Ry_vWYhAcua9UzyJw9JDVPnwkwmYG+=cF%0FI>i8?R#p;x3$ebV_*a8#e>0zA$}X`7pNvN)-Q_+diYRDWIT@nK*CA%V!~j22}FjuADF5dC`Cmf+E>=a;a0G!"
    "72Q=}08Tjy4?Q(TD@Apt1eF~j!$>oY#3$iYZNc*kEcYq*1d97i^c!A>k!%lPuQi5v-(2(ZWtj3(xH396<yeq9-0?n~KVbRX7RD1Cg8p?VaVE?zqqvsgWoj?+"
    "6t|Jon-gVC(NmrFX%nXorex%=4T{Hmcbdf$m(v9RY8Q`Y{}El+RC}7c1HUlXi!LUs6IYWSqG)S~9yCWq4e_<9Vec9NKku*gNJXP@O}qKuAJTOseTTVZjIGEC"
    "icMXyKgOD0iPQT?JXqS28Pa1n>#<@_!dyw8L30;bK~q8@_W>-D-y^N>=5~bcE_c$n$8tMLz-q7j<vo)PeG3Bll}{u>&%(o7<tgGTUlEYs(fTvDXPFK8rn_|T"
    "4K{^bT*zK3XbQ1~-B#)fA*XHp>i#&+Fhh-+y-4bbbOT~`&qZCzptet&oYh$m9ln>v<mM35Au+hHAYC30if>?oO~MX1)lXa>&om-*P*i!g?QUzI0uj&X0-{PG"
    "f@<k^9>c!|RJ6Fc64~&NeJX$!jIs$3G6UqpP~^NR%#4iRvVuWgUsMq~E9)>G8IfSSrQ9}SlvA*tt2i=Q^RI8%WB%-E1vVP5ips^SHyWs=I)$`&D~`@}dKGx8"
    "Emq14IQ*Evjz6`HMe4yWHT5l_-D$_t6cUD%gKh;_G4y`s*L*{EGtv#rQaLDb&qEg#M7uw)ydNz*LeSbif|S^1U?i2FG#I;YTH&N$=-+Z@F$KEpaG@9NJd~X|"
    "v1gzY<&ZLz4l>`q5jQ|#eH|@6+h*l`Xo=`HKDb$FwuaH{TLX$Nj6b?gCWGOXstuVbX%n;dEvWj%m&zf#1lbM#UZAOup+qJ%y=r>?mTQ%;NXh)Zmj26+LBjHA"
    "nnsDh(N)NSY1HyETM=UXl$n$tYF6C1QP<eD5H;^5Q19-Ij?pQ5E3^E?9=@o1p}g7!%wH@21D|JcyxNi5L5H97{Pm=}acRCE4{;U9%;d#%;6B!B(<q@Jr0}Py"
    "ic%yaI^ufz3qbp=maltw$w5x?wd62Db#>MgYjmP2-z=q7UCZTamBy9Py4>*L=W$L<QR!{eDr2%ck80_Vsdtd@#AeFlXjlPK9rN&b7*{RRWWli&Pv_#l)6?OM"
    "ryIK<tL*aT>=e2MvuzbcuWDV*DGnLnvp7<G$nnU>^@H3NUs+)L>7zXkdY#k|Rkjd%_ai-fISkP?c!NhFpq!t;xyOULlb%E>B^@9L)1Jqb1jHvDX}p>%bp~e9"
    "q0$8wPfT!Y5_`+~2<@aM>4iryzN7jWf(80#t2suP1d0Zf#6z&N$SmKZJAkwUY(js{4Mq<eJuyW}9O$MPe1f(t?GVpx^=4Y$kud=AJ5H6d9>xP_1+>WWkz$TD"
    "iG2o9g|q{|{WjYu0m7=I*}?-b<s)Y1Jq3*Ga^Xsh?27XaH6J4r5XN5)4^QayPC!x^4H14TVA=4AK06S<ufIYp-S;s3;^i#nktlgSx@;_v-3@LxZpH1p>az@-"
    "x1Z+s*9_`c1nL!}&C)6xo#PfLLbA$YK(p6He^7YqSI3ni0HB_`f5JX)u3Ht{ODjBD<beEdQj39+e>ykzrlXBok0Vz|FenWCbd)DN#lM=tZ%S*2AGN{sB8LFv"
    "JA~cXlzD*7zOl@6MW`R0T2z>lqg#v&T5Ufq(M(hWZu8vqnhLv~EXtkLx6*)vA1yft$5Z`1Y^n(*cqrP@o^i?5RPaqWs)U9D9XOa7u+LAbO_l$Tz7s*e^BuD>"
    "LJ|(tOuQO{7*>ZwZJ91x=Guz*F}UiS1<jz{%_UZ9f=K@mYFLwDKi!o)DohlawaH#IG_?944+Eh_jMOYX*kdLqiDmmh+HSYr9rh{vz^T{UbnyI$&IrLB5>&Nv"
    "Eqcjw()8MF`lpr&p;1Aq-bdf;*(|$<^%L}vP1pVmbS}fJYMP^aLI5c2(iCr^SXmF105&t^a_ps2IaPA?3s7$eXW}Z4?fXlJ&30h<0_Z`<)}z3jPv4o0(iHsw"
    "Tgxn16Wd!8C|B95Hj3?)Ku=w3J+~4XTLuAJ3_I>oi9R6i75JlVR|CRgz(wr8qGbx%`9xhE2g$UWvz<597IdXDd>{EzSzc7zAOZ%*IIc>Q%OV@!00000`VWTF"
    "zy4z;00GuufxiO)5@*UTvBYQl0ssI200dcD"
)

#: 代號、姓名、科別、固定看診時間（1 是星期一）
DOCTORS = tuple(tuple(line.split("\t")) for line in lzma.decompress(base64.b85decode(_DATA)).decode("utf-8").split("\n"))

#: 分類 → 科別，照院方網頁的順序
GROUPS = (
    ('內科', ('一般內科', '內分泌新陳代謝科', '心臟科', '感染科', '消化內科', '胸腔科', '腎臟科', '血液腫瘤科', '風濕免疫科', '呼吸重症暨睡眠整合科', '復健科', '神經內科', '神經內科失智門診', '一般家庭醫學科', '緩和醫療科', '戒菸門診', '職業醫學科', '體重控制特別門診', '成人疫苗注射暨旅遊醫學特別門診', '老人特別門診')),
    ('外科', ('一般外科', '乳房腫瘤', '急症外科', '大腸直腸肛門外科', '心臟外科', '胸腔外科', '神經外科部', '骨科部', '婦女泌尿特別門診', '泌尿科', '泌尿腫瘤', '一般整形', '植髮 健髮', '美容中心')),
    ('婦產科', ('一般婦產科', '不孕症門診', '女性整合門診', '婦癌腫瘤', '婦產科約診', '產科')),
    ('皮膚、眼、耳鼻喉、牙科', ('皮膚科', '眼科', '耳鼻喉科', '全方位聽覺健康中心', '口腔顎面外科', '齒顎矯正科', '贗復補綴牙科', '牙髓病科', '牙周病科', '家庭牙醫科', '兒童牙科暨青少年齒顎矯正科', '特殊需求牙科')),
    ('癌症', ('放射腫瘤科', '口腔咽喉頭頸部腫瘤', '中醫腫瘤', '疼痛中心', '腫瘤營養')),
    ('中醫', ('中醫輝躍門診', '中醫自費埋線特別門診', '中醫家庭暨社區醫學科', '中醫一般內科', '中醫胸腔及耳鼻喉', '中醫肝膽腸胃科', '中醫新陳代謝科', '中醫皮膚科', '中醫心臟血管科', '中醫腎臟泌尿科', '中醫風濕免疫科', '中醫血液腫瘤科', '中醫神經精神科', '中醫眼科', '中醫高齡醫學', '中西醫結合高齡醫學科', '中西醫結合兒科', '中西醫結合皮膚科', '中西醫結合耳鼻喉科', '中西醫結合婦科', '中西醫結合心臟血管科', '中西醫結合一般科', '中西醫結合肌少骨鬆抗老/復健醫學科', '中西醫結合腎泌尿科', '中西醫結合胸腔科', '中西醫結合血液腫瘤科', '中西醫結合新陳代謝科', '中西醫結合神經科', '中西醫結合腸胃肝膽科', '中西醫結合精神科', '中西醫結合風濕免疫科', '針灸科', '中醫三伏貼（成人）', '中醫兒科：一般兒科', '中醫兒科：兒童過敏免疫', '中醫兒科：兒童皮膚疾病', '中醫兒科：兒童生長發育', '中醫兒科：兒童妥瑞氏症', '中醫兒科：注意力不足過動症/自閉症類群障礙/情緒障礙', '中醫三伏貼（兒童）', '中醫兒科：小兒優質治療門診', '中醫兒科：兒童腸胃', '中醫兒科：發展遲緩/腦性麻痺/罕病照護門診', '中醫兒科：兒童後新冠整合照護門診', '中醫一般傷科', '中醫傷科：退化性關節炎', '中醫傷科：肩關節疾病', '中醫傷科：髖關節疾病', '中醫傷科：膝關節疾病', '中醫傷科：足踝疾病', '中醫傷科：頸椎疾病', '中醫傷科：腰椎疾病', '中醫傷科：運動傷害', '中醫傷科：傷口照護', '中醫傷科：骨折脫臼特別門診', '中醫傷科：小針刀特別門診', '中醫傷科：浮針特別門診', '中醫傷科：磁圓梅針特別門診', '中醫傷科：整脊錘特別門診', '中醫一般婦科', '中醫婦科：癌症免疫放化療調理', '中醫婦科：減重形體代謝', '中醫婦科：安胎與產後調理', '中醫婦科：男女性不孕症', '中醫婦科：痛經與子宮內膜異位症', '中醫婦科：多囊性卵巢症候群', '中醫婦科：更年期', '中醫婦科：婦女泌尿疾病', '中醫婦科：婦女陰道感染', '中醫婦科：經前症候群與月經調理', '中醫婦科：婦女身心與自律神經失調', '中醫婦科：不孕症雷射針灸特別門診', '中醫婦科：產後腰痠骨盆矯正特別門診', '中醫婦科：美顏針特別門診', '中醫婦科：埋線特別門診')),
    ('精神科', ('精神科', '精神科兒童青少年', '精神科失智評估門診', '精神科居家特別門診約診', '精神科成人門診', '精神科特別門診', '精神科老人身心門診')),
    ('其他', ('哺乳諮詢自費門診', '輝躍門診', '臨床營養科', '放射診療科特別門診', '高壓氧特別門診', '國際代謝形體醫學中心', '三高整合門診', '老人整合門診', '失智整合門診', '染疫康復者整合門診（西醫）', '染疫康復者整合門診（中醫）')),
    ('兒童醫院', ('健兒門診', '兒童發展篩檢門診', '一般兒科', '新生兒科', '兒童心臟科', '兒童肝膽腸胃科', '兒童感染科', '兒童腎臟科', '兒童過敏免疫風濕科', '兒童血液腫瘤科', '兒童遺傳及內分泌科', '兒童胸腔科', '兒童神經科', '兒少發展暨心智行為科', '兒童復健科', '兒童後新冠特別門診', '兒童外科', '兒童骨科', '兒童泌尿科', '兒童眼科', '兒童牙科', '兒童整形外科', '兒童心臟外科')),
)

#: 科別 → 總院門診表的代碼；兒童醫院的表在另一個網站，留空
TABLES = {
    '一般內科': '31800A',
    '內分泌新陳代謝科': '30600A',
    '心臟科': '30200A',
    '感染科': '30800A',
    '消化內科': '30100A',
    '胸腔科': '30300A',
    '腎臟科': '30500A',
    '血液腫瘤科': '31000A',
    '風濕免疫科': '31100A',
    '呼吸重症暨睡眠整合科': '30301A',
    '復健科': '39000A',
    '神經內科': '31700A',
    '神經內科失智門診': '31701A',
    '一般家庭醫學科': '31400A',
    '緩和醫療科': '31402A',
    '戒菸門診': '31404A',
    '職業醫學科': '31403A',
    '體重控制特別門診': '31401A',
    '成人疫苗注射暨旅遊醫學特別門診': '31405A',
    '老人特別門診': 'A0003A',
    '一般外科': '32100A',
    '乳房腫瘤': '41700A',
    '急症外科': '42301A',
    '大腸直腸肛門外科': '32500A',
    '心臟外科': '41200A',
    '胸腔外科': '32600A',
    '神經外科部': '32400A',
    '骨科部': '32200A',
    '婦女泌尿特別門診': '32302A',
    '泌尿科': '32300A',
    '泌尿腫瘤': '32301A',
    '一般整形': '41100A',
    '植髮 健髮': '41102A',
    '美容中心': '41101A',
    '一般婦產科': '34000A',
    '不孕症門診': '34001A',
    '女性整合門診': '34004A',
    '婦癌腫瘤': '34002A',
    '婦產科約診': '34003A',
    '產科': '34005A',
    '皮膚科': '37000A',
    '眼科': '38000A',
    '耳鼻喉科': '35000A',
    '全方位聽覺健康中心': '35000C',
    '口腔顎面外科': '36005A',
    '齒顎矯正科': '36001A',
    '贗復補綴牙科': '36006A',
    '牙髓病科': '36003A',
    '牙周病科': '36007A',
    '家庭牙醫科': '36002A',
    '兒童牙科暨青少年齒顎矯正科': '36004A',
    '特殊需求牙科': '36008A',
    '放射腫瘤科': '51500A',
    '口腔咽喉頭頸部腫瘤': '35000B',
    '中醫腫瘤': '21800A',
    '疼痛中心': '42100A',
    '腫瘤營養': '54000B',
    '中醫輝躍門診': '20000A',
    '中醫自費埋線特別門診': '20500B',
    '中醫家庭暨社區醫學科': '20301A',
    '中醫一般內科': '20100A',
    '中醫胸腔及耳鼻喉': '20101A',
    '中醫肝膽腸胃科': '20102A',
    '中醫新陳代謝科': '20103A',
    '中醫皮膚科': '20104A',
    '中醫心臟血管科': '20105A',
    '中醫腎臟泌尿科': '20106A',
    '中醫風濕免疫科': '20107A',
    '中醫血液腫瘤科': '20108A',
    '中醫神經精神科': '20109A',
    '中醫眼科': '20110A',
    '中醫高齡醫學': '20111A',
    '中西醫結合高齡醫學科': '20303A',
    '中西醫結合兒科': '20304A',
    '中西醫結合皮膚科': '20302A',
    '中西醫結合耳鼻喉科': '20305A',
    '中西醫結合婦科': '20306A',
    '中西醫結合心臟血管科': '20307A',
    '中西醫結合一般科': '20308A',
    '中西醫結合肌少骨鬆抗老/復健醫學科': '20309A',
    '中西醫結合腎泌尿科': '20310A',
    '中西醫結合胸腔科': '20311A',
    '中西醫結合血液腫瘤科': '20312A',
    '中西醫結合新陳代謝科': '20313A',
    '中西醫結合神經科': '20314A',
    '中西醫結合腸胃肝膽科': '20315A',
    '中西醫結合精神科': '20316A',
    '中西醫結合風濕免疫科': '20317A',
    '針灸科': '20500A',
    '中醫三伏貼（成人）': '20501A',
    '中醫兒科：一般兒科': '21109A',
    '中醫兒科：兒童過敏免疫': '21100A',
    '中醫兒科：兒童皮膚疾病': '21104A',
    '中醫兒科：兒童生長發育': '21105A',
    '中醫兒科：兒童妥瑞氏症': '21106A',
    '中醫兒科：注意力不足過動症/自閉症類群障礙/情緒障礙': '21107A',
    '中醫三伏貼（兒童）': '21101A',
    '中醫兒科：小兒優質治療門診': '21102A',
    '中醫兒科：兒童腸胃': '21103A',
    '中醫兒科：發展遲緩/腦性麻痺/罕病照護門診': '21110A',
    '中醫兒科：兒童後新冠整合照護門診': '21111A',
    '中醫一般傷科': '20400A',
    '中醫傷科：退化性關節炎': '20401A',
    '中醫傷科：肩關節疾病': '20402A',
    '中醫傷科：髖關節疾病': '20403A',
    '中醫傷科：膝關節疾病': '20404A',
    '中醫傷科：足踝疾病': '20405A',
    '中醫傷科：頸椎疾病': '20406A',
    '中醫傷科：腰椎疾病': '20407A',
    '中醫傷科：運動傷害': '20408A',
    '中醫傷科：傷口照護': '20409A',
    '中醫傷科：骨折脫臼特別門診': '20410A',
    '中醫傷科：小針刀特別門診': '20411A',
    '中醫傷科：浮針特別門診': '20412A',
    '中醫傷科：磁圓梅針特別門診': '20413A',
    '中醫傷科：整脊錘特別門診': '20414A',
    '中醫一般婦科': '20200A',
    '中醫婦科：癌症免疫放化療調理': '20201A',
    '中醫婦科：減重形體代謝': '20202A',
    '中醫婦科：安胎與產後調理': '20203A',
    '中醫婦科：男女性不孕症': '20204A',
    '中醫婦科：痛經與子宮內膜異位症': '20205A',
    '中醫婦科：多囊性卵巢症候群': '20206A',
    '中醫婦科：更年期': '20207A',
    '中醫婦科：婦女泌尿疾病': '20208A',
    '中醫婦科：婦女陰道感染': '20209A',
    '中醫婦科：經前症候群與月經調理': '20210A',
    '中醫婦科：婦女身心與自律神經失調': '20211A',
    '中醫婦科：不孕症雷射針灸特別門診': '20212A',
    '中醫婦科：產後腰痠骨盆矯正特別門診': '20213A',
    '中醫婦科：美顏針特別門診': '20214A',
    '中醫婦科：埋線特別門診': '20215A',
    '精神科': '31601A',
    '精神科兒童青少年': '31603A',
    '精神科失智評估門診': '31607A',
    '精神科居家特別門診約診': '31606A',
    '精神科成人門診': '31601A',
    '精神科特別門診': '31604A',
    '精神科老人身心門診': '31608A',
    '哺乳諮詢自費門診': '34006A',
    '輝躍門診': 'A0001A',
    '臨床營養科': '54000A',
    '放射診療科特別門診': '51501A',
    '高壓氧特別門診': '56100A',
    '國際代謝形體醫學中心': '42300A',
    '三高整合門診': 'A0004A',
    '老人整合門診': 'A0005A',
    '失智整合門診': 'A0006A',
    '染疫康復者整合門診（西醫）': 'A0007A',
    '染疫康復者整合門診（中醫）': 'A0007B',
    '健兒門診': '',
    '兒童發展篩檢門診': '',
    '一般兒科': '',
    '新生兒科': '',
    '兒童心臟科': '',
    '兒童肝膽腸胃科': '',
    '兒童感染科': '',
    '兒童腎臟科': '',
    '兒童過敏免疫風濕科': '',
    '兒童血液腫瘤科': '',
    '兒童遺傳及內分泌科': '',
    '兒童胸腔科': '',
    '兒童神經科': '',
    '兒少發展暨心智行為科': '',
    '兒童復健科': '',
    '兒童後新冠特別門診': '',
    '兒童外科': '',
    '兒童骨科': '',
    '兒童泌尿科': '',
    '兒童眼科': '',
    '兒童牙科': '',
    '兒童整形外科': '',
    '兒童心臟外科': '',
}
