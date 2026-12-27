"""全院門診醫師，由 tools/doctor_directory/build.py 產生，不要手動修改（不加參數執行會列出內容）。

來源：中國醫藥大學附設醫院與兒童醫院網站的門診表，2026-12-24 讀取。
"""
import base64
import lzma

_DATA = (
    "{Wp48S^xk9=GL@E0stWa8~^|S5YJf5;NL4SGhF~83_`=Uw&SxjwSVBN9hEa;z&Bs6KhYoE{EQH3bSI5c5|E3J@TM09O+E)ZZ5e|8=jtSFPRobE>!%V?EKJ@E"
    "z>=v6N{sUC`~DnZ_ul73Q}AKm#HSuV{79^Nm$sW~-e2>Kj41I6iQN;<x{L5|+y2-jRWpL7b=b2GoKwT*MB%VYh6m4s<qe64#2E)nbD&3iUmqM92KOW%=K9XO"
    "Bn3q(W(jFCg!k|`60zvIkY0w)KEWAOj$0W(cq3aGB9_@-T_BdAw<SK-2-sIT2A_S;olKBVp6ta;&hY9f5LA*$*VMFSSiGE{Ru<|b%}t^@5Y;<lhGx3R3Q%R?"
    "PAp~t@G*nC&ufPwc)RgDv+%kx^&Q#uLb-h4D>9~-0r+f1E!hR*6=A?nU#lOYsu3Oelp?(~KrUCMe60x0Gex9GfisWN<Au(lUTW^Fg$v5?NiD&{bpz@t0q4|l"
    "Tgso53cxyke1xOvx3*36WZKMBSNh!-DT!0n&HH^zY3H7bKzN;^)BP)VMBFaR>rUD=Gp)A>)be#!Sg~9;>J5u77e7aF94<!;H66HjFw3gb)w|FhS%2QeLR}m%"
    "8}thE^M`a*5L|1336$yBMm~sVH4%BE7>Yi<X!&ET@Vk9G|F*_XPkmYn_6_jOzj>H(I|j0{(Coc$hg=Wu?3s9VT7*NCd9YxA@LXd{Zz=GqX_-7ygHKSPediSY"
    "oAF#7SVV(ng`PD|+8BZl4@Tws>%jb``gVOhEs_Nx!EkohtHb<~7@f%363}|$Xh44pG9s>8%l#*ms_>d`_uzCh{Tnmz*AqaLE8+{-pTJhGTUUHdiZ%UeEzbt$"
    "3;EIccoq^^1FD|bEnp}>5!REQ4i#e79^?cxOTk2SUCcbH5@rK4(X)B$rI3*=!UvE1VR6<DAwQw$H==(2b7A`Fv1(Cij!5s5#w&u{{N4nQmWY8WU0&ixCifSS"
    "oZ+I((tA~49g8rsaJ{#l*`Q+*1zl(5xmW8k;1{mVft3Q~${c=*rMWEjFQQUIz_v@^cJnU?CGI+~noeQ^&C7D@0d2ntZ1`iKB(?JIFICk;jMVDGM)Hq%&Bnz%"
    "+vxRcQY{@|n>$!J050U|r;o`gwcq@I|CC<~C`a#<>o;+t12L72TZ%tWDsgQX^?B6Upx+>bAiadg#Gn;LtDK{Tb9mYP3m{h%_c+yg#kQULJ!kd=>ds;;f8UgS"
    "_t1>RSy#1Itbpl_^s^1IXrVwwCE(mZYdNMhx>IL{xi5|+H)D0fQSs4OTKggkxN1<U_d8i=O?g?$Hg+2lV{4NWTUexM!L%KvUDOz*w;g9r-ZQD;mdSkw0RJC~"
    "v5sJ0mBsWDKg%1)QSV6CFG!SoLkvZ6Pb?Z^S5`KJeO3=FRKZ*&Xl5`)!DczDCaIeZ<OjwA(Wo>DHddn?d)G`iA%mHxrX`UwS!4D50+s=)V<&v$7x54KWd@I)"
    "e3Wy#hA9<U%yBjC(pWhaidTD*)z}_tsNYgF5sp2f;|7rZskQ@-lcM`r5YBR*uQ!M=tImP>B20XS3cgk{gsn9p|Dcq@d}p?QscX7|1d==}(eGha-vD4XSleLe"
    "wdZN;+Fwx$!C1u;P)qZ|r!sJ+X17Py-=o@s!acX#M68if+T7xSg*Z;|824I}ehQz}!);2$ww1&Nn;2D`0SV>7LQaOoG+}37Xkxdzc=Tt$@WL#JaUW-W{mW{i"
    "yO6w;t@&_9xDj|9-+b<8B$%x*$`OYDw>MbDvfmeULnxlVojz5HQ^ccM(Fx_wh{D+G021uh>-E(5iR{zt)=2VND-1k0FDa#MBkyVoc}#NNBJj)}%am%|valp4"
    "IVI}?<tRTJlu^IXmeo9{Cx*yvw-!zB#H>}lq>S*U2A&9i_-@p7OQhNT|AMUq{t&Fu?-+Eb)CW4IQLyYDZ5_1u8R>sfF{vej^?s1}+`}93NzM0Ma<XE+{kK|q"
    "7+A&Rg9N9=`zXL(H_PP|NYWx%O1qCjAVL#B$FqZuwLK!e9O|#x3}RCvC~BldUBd=1a-iuG%4R$#kk_5)Ie5Ebm>#4L>t<2vt~jcUQLVIc<R#L9lee#HD|4c_"
    "Jlje1TG&$<)SqkcGhuzRsH*`y-KEJc&uw=Ik)=(rs2Pp&-5e_QRA86goA3v&j(nqYtpJ5>UZ!w-`V~%riMy*?Yztlr8A;~|n{`7wcDjM3ttc{I(y;a?`zBF!"
    "GH4G&Jm~#CD^H`@m@iRpfl?cL3yI=W1u0bkxr*P%gR(PwpDwE<;$oz2pozFOE=sHvD&~rzrt^RoyBm!w`<>AM@SZ68N2|0|KwIQ?|I|Zx7Ihaw>G0a&cnHTe"
    "#6ad5P~H>kG9RUndG<54o=Lp8Vq}Zkv^LUbPpjhCZWZ;i24rorqZi}uzh?aY^Tx>Db{Img&xhslw|i;cB8}xmYua}=qlwA<iU+l!l4tbVE^!!Y@(i4{LQ|*v"
    "ZJb`9$tnd-!=A8)e;PN%l#C42@WWd!D=OzM=-F#m)DB!$%0+mbrDhq?jRq%%y*5iS#GROXKz3{<Pm1Mb+>_8Y1i-5gI%>Xx!aAtya1-?+76EfubUrl2Rh7Y_"
    "MT(4W?0WbL<^2+H_y>o+o1aA}_}u=t%Qr_l)$isJ{3-?#q&1e2=JGtNO6yQq`Yb_XD5Tk`l#&;Qu9MpMd|kRk(-c2pzhV?02UyWY0@}lhhDM6VHaw0{m8ajv"
    "Sa8uiEJ;21YyMfwIc{kCK%OM2$sMOiYv%$rtZ$KV061y${%zpJi>Im`vW4)EYv5n&tr84H&E&NYx{EX0)B8rDb_fiQYPN#$q6S9E_nmT|tqd5k%wO8kdE#t%"
    "iiB)<TYvm{5%U>=l0v9Zwo5wMUH#Nq_};YVKtabb2q<la>1epNB;Z`fdt>#6FbdH}N|+_Bq7JSS<tjbq@^tAElD^MeLRak7fqjihDKktS6wbh7iJH3{9-P};"
    "!cj7*FG`S89xHa2Iro*pTSUfdM?2#V^Ze-A&t&w+S0P7<G<qnX0sf~)>pndvw!A`t)JbM8FoO8H9R=i!C0x5&w2G_rd?(dj(U^}kzqD-fD05Mgk6Z_C{!BE{"
    "7+n+XH<f7;H!aj4mpy8G*8+M5)rUGsR7iI!&!VmIr8I^}2iUOX^lVaE0sHPmR-ABkezGsW`5!Q!%Z>kyo?hchAdX4g@C~albo%n`vZ~wNhy_Th0sv_4d(r_L"
    "!x8kpmhRu?&xYPfM$bPFKi10c7OoM8Hhk0|wMi33$KF%-hlCTo->!1qQ5F49Z@Yz=s^Q>B?rjH0ZFaLppr_a{$DlbQn-sY_^%{8Lg5Ep|AFio#f*CDkk?o;a"
    "?(y$s>!;8~{~yCW0U)>R@si8IH}TNY+p6yN(Ix{B=#DV9Hi#CkGgG+s0Sf~@U#^DVw9&QkW5MU<jzr&@l=YkT21(Q1K$$QZt!NOez5}wjXlPRM)h2hy49eyK"
    "D%nxZpo_|0pt6_i(8C&f$LHH>+6PSb<B+MeA>{rAU2#YqD1sp>mZ4iJmm-EE={#1X&I9d91<I1HO<}8b&M)C|8>B`i#?TP&%nl{oH-+evf2;sj#`te%M)r>3"
    "?DLF#U=N%pV*m^5cb5Flj3m&>$o6DogR>{&;OTAchoh0plL3L_vu?K`c4`+%za#nmu(Cq=1cW_C1_c5L`@=dS9j5l`|Ey17VYlD2*+l#WP?=Jvykt{%B~jmW"
    "@0ln?^jr2S2g*#T&Rp=sVm~&uZlQeEFPcGDy%PIf4pk_mR~dM!{S|^MqrFNYmr`j%Q9baY5}d|;f!9hg_6o>xSI@S2V+F$5(n;UOV3(Mn$E!{WU<Uc_i&60("
    "!a_3b{sgNU0|!Nq6wI6w7Hc{wY>BrgKo)xmJJyl3WH03sONy17jBHhVtDAex4a@a<=?7JEpj^6hUfC?PAqAVneZU<y-wkxDm>x;wIlWT{+Z@K3^{HTero3)k"
    "8eWIuNz+_{j4VV*bzqM_&34-SPwT#cpcv!OPbk1eqpau^jA_=pF<&5Nj8!h94Ulorz<zSl!iG&cqMm@vFON+H>)E`OkE2bX<OpOl{*-5;uMf#9&z4T<l8wS$"
    "tF;X9EgW{FvdXMa(iBdlV-b(=(tnQVBXZJnD^#9#bjJ`NGapc@tAx$dlS#&hZ6u<S-it4r$WTMBcw!i?kxjJ<Up(%Tm>yu0VMHGyS?ZjR5W^7r#~y{0@JwAs"
    "zpms)G-)xEm-^5%HA2RM(vH%pqa#hhMv2<U&{I58IBnNCzDVsI?wGYtsIBU4p&<(TJ``{~a$u^8+HtHCZ}r_9>#v$^9Dw8#){O^gozF!t1`eDBtp&Z}u12d("
    "A>4j3YD7_&qq&3V&|TnIQmIYTp)K>7g#muPLO^{o;B)`<;8mpI>ihdQ`eE-K+76ILpfdBr13L1WHtW$?v+w4T*5kXFae$pIB7^@wh*ejuQ6N${6U+QruDIgr"
    "($EDio^US?75WP$Y|DllnS~Xrkgq75^f@~IsOrN+$iNl;mvcvJ&)ln!kvv9cTzTO122;8O@?>0Wb+h3>gV~|++sjcpAf~}D&{IH(-A-z~NRzQ8m~4#<>C7Fi"
    "aad9)<lVcdM-WjF`&h6J3Y)U+L#zu@gSt#lDOPB7r73u4eN%x`n|l$c2Zgqqo}OXP6HGfZT0(N0Q>Hoy3R;`?PBM!yhzu#tOVSR@`XrP&Qrv9Z!H!5tt90^g"
    "29R(D9&iJJQ}ZQQf*N0=A#;9rm#L>qJSoik+d(G3DY;a(B?;N#$38iA(n#|}fb1iH{xm5pzQ|<!L&Nf802F5Np0FgZ?NR1TKt?E3$F_9q9^X`fYdR6&3t72I"
    "ezI%CuuIt*4~ax|5nLOrASGn6^8UJs!Gd3yXZM=~OHVLxNOa%DtLmYAn`*sW=)Ql)JdUHK)zp6Hf2P_CTBu++g56Pl=akq=a@>V#C}AQ1flu2u>gO$%?ru8e"
    "l$g2e_Qt?GL>(Nr2kQ53%`uLTd{U(#g%n5l!U)>86aSpwMcp*mY*rBoLG7XKa(Wt%DW4xL;ZX*U0<HVT02+yMx&?0D!AEBa8#;q5s3R;qpe{kfjhf&vs;8}-"
    "%v^ta^JA2zQCD%1QWtacUXrT9Mkv(>U$OLV0wF3#tIU`d7pm=nFUo^)W<9~z{<n851$EV8a-_+ds$<!lX}2X`<t@1Z=s@wM#VuoKa93%}2!>3>;%>rgonXq^"
    "5!eH$R=GPYyfO|S+aCU}3Nx@We4=nD3hLxj!@>cNq_|G0Zlq9P4_jcI2|O&vp*E+HJjgzz4Lc9CM`YsNDsXx>_*jONRcbbVIR|`5b9-_#&_7hn*koxX6Af$7"
    "B7k1d5J|jCW7CDeOm700N-{FaBb-FS@|Oc6T*66+-YpWU^mj$?HBi_J>8y;S@X8m~)n9hSQA!yg8e&mCNp7erpZuyyR`a4#oM%>o>vk`I=*iCw*m6W7C;g*H"
    "Pme+HCf_J*Zz*>8HL|>CT`wT4_lD2Qn$o6RmB1hxv&0M`=0^BchoYR^+NCGs0o0PArM+kz(`VO<J^ml=F2~;DpKn%VnE<V+w$KMsg!bAtBru~#3@?9pgY>^r"
    "Ha+V!^Zu#*&oeiLTZ<t36on4uPn!w-ggA_&rI1~BZ$r$03fXIPIs+ZF?ZII<GGy>J(Ad=;fyd`~hj+<?*O$8{>ZuBqmaSBaZl<D*z?&N?YRqdWRXn*n2gE*G"
    "Z$2~>yy+K6IcnfvA)PGR({ww_026Uun*@%f@@sn%DonK%s%W-5O*tHhv&@-&H+6Gx!L7n+;b+a%p=u%2XFmZ+Ld}`M--<$J;ZVl8AJUofCx=cB`*Umo`=GRg"
    "iXi$54UNd-sG~9jLE~hrT51nToGg2CKt2lD3ci8RX}x7?&es>XX6wnU%(<242P9!_5s`LB$ddc)OotrVG*{=b2r4V)f_!^<su~(LY+(7H*<%j%*-W$~vWQf~"
    "T2Q=>IGbS}=4gPg+0MGxb&OM~ess!ns8+IE+QAnr)T~XJQLDZTXb->@vo0}CsAUu%JTpkJt=_2*oW!K@ny3xF3sA0G)9L+~V#6JLIiT)$c)iN`;ZN$B)mNpu"
    "`$Moi;vOWh#pRiMLDUTiySN0&8PJQf<biy4!(V~LCPpJ4_Mieme5F@{LvGh8aydp`K~dt2!=jfwYD^-k<Ihpk&OEv_*`8wt4Vvj>@A~M9Ej|9-EY<pOeC4m5"
    "dNa?FKtYcQqjTs|R*8WCFo;1zT^7&GR;YLh6k3Qjxa?U?7tWyji8>@AeG6fQ=*uZdx|Gp<-xszUrO~pJ*C1?f690;c5+tCoD1_ar4V*%$*oX%OY3DBeu(g@_"
    "celjkN84O@z*l#;LZB>Ho^*|5F8TOpJI;OkUd%_(yVC&+!MdgUIo1=H2F|w}MQ@_t>fL{`4z6nF09c>ca*9yeQa{PrdN$|~CB(UD^^(Owl@)+}WiM#BuF;R2"
    "0HQHZG%{%vo->r4Zc1l-|IWB4kp-10Z2B!`BXWSQD0B<JC*NM;HfbvsPKYm15zGm-L4n}K3AO;))%yC#^Dsra*p`ZNQd7N}Q(20A9U;5zZ=q|Vf2{bxSl@-;"
    "0nXO;@Bu3o&9D-Q0#$Supn&%5s$KW2u<rKJIetusbPyqe0WbZe!5Zw}_!KB^3f<_VEx*0Pq4u)lFWw(6`6*M`%)a-KJot=kRHB;UqhPSr0}V0kD+TpGcmh1*"
    "iE{D$6>Wl`9d_B(CW&KcF?!@z0G)U+2NB<&<8M7Q*Tu8-JZ;k?=ff?0a8HNjYR6|BPnpCV$D8G~lZ#IgpK`LQvVed9rEUr_D+MDD2kioukHxN@V{~!;??q4&"
    "49j{tljNoe>&RJ|5?(p=A;kuH)pPLe$_01o9qsA`pI^sup(3Bi&6x!U@%%B;i~Qqx+bs0e;U&`#f0?JqzRFcik0;*7;C3<+ENi`E$SkUL9{<8Wm{5E8keL1i"
    "-l}xc^fznc%8^O6S_6^zq9(<6T7X7ATpzSweE*8+ZMgAS_hbDQ++B07_&ar!9XgCjd1;ckk44IKK!FwBF4*F@_cZsKovSb10XtYCTCdOacB%kDT(ID|Fl9_&"
    "-MBOtTDxZ-eU1A)10tfQZD6B-v*8ta#*ThEnFufuxnU=SB3qbl-t)G^O!L|DW_pNtX4V|D%+oGMA}Qr+xT%(e&0T)@gRcZkrY|SO*U3Gku(7G`SFo)8&V$nJ"
    "HTR)s$hU|k@A~D*xY`$(;bW~caYJ#$!=U`cV@8jm7FJ!jLt=CdgWU>GjS?w&a$~qvom^~C5dS-=M73sJF%r4%WtcXezjEu>OYsmRk?=|P5Sw0_gZ8ki^m@{a"
    "EjPP3gt&KkUA2wAbjXd!&kMLG!LRL!J#1;A?2!~yckMFXE<Rn-g)G$0$e@^Mk<=rks9f>l5s4(n+fI&d`>(2*c%<*qPC5u5Y<`5lwP1l5BXh~`Y`r*rrrRCI"
    "hnbc@i0%_((HDQ(2>-c($Cq)*_X*cQ5cM5hX1gF1j9{GAh%WA1BL1j(V~dY>xLd#&>%jK1_TGWLMixr=<VhuP%yuYYklx9PJGAPqF=20F9VRb<wF3Bo>szE5"
    "WX}<Rzy;!>IL9O|iLi+AsMR!S&*v2qm(i1ai_f+0yF6T(Y0NQ8kuG!L-68$11%hHT8tIaxmij_g4L(ZMTTU{HcUnb=qFX=^^HauTGb}LT#UZgy^;eQeVlp1#"
    "z^1A{F-)7@{0+XhvhCLGJ0&7CpLqEIm(}}{Q%E$eN8yTLe9up?BC|hy513X!wUeq$zQmk$+j;76d9O{yRZ3Ca*~zN_hkK&AQBX=KSbo0D7}JHDOe({D`IQ_I"
    "V$47}4iHuRx%x%IC#}`SYu*EJzs6z}Cyp!_?61|xd<av5^Y$<oA`VHu1Mkx>3F3`Yn&V*=k(Pct!H^GU4+%uz8O+$qklj8%LV&UeYAgIM{i>&4D4l@oAuJyG"
    "we_Hg`Cw(cyF}A^DzlZTnu?VQS$O5T>rLm%#2j*I5WKG!q4+oxC?$F&s>Y#53H)_zuA-{dE#GP(?C-witcCx^Ep0|(={m;oOLg+(*X5|%3ly{x9>i0A#Kzk6"
    "#PA4xi{_+)>i+}`W~MXP0M(Ua-j<c8!`kjTn)DKfcnEiRv)20kNJcc%gA3P)ChABYMux-2mCT6_2fi}DXJTVGpgGfrg8PiCYBJ;|#136yUGPaae#HI@&v&Un"
    "mcHpsI$=9j0>c)E9O9SKWH{rh0ot=;DtF>admzj=BTiy?8S=!Z(Y{jpu;|a$&s&t97x!VREHV>0x1eX<HdX<!!A5H5J=@L(cLd<syq_!}$_brXI1zw=Vb2?g"
    "y=mBJ<X_zK&o9tdKiV%AZS9z9EQmX7s4Sa0RG`;&G~vPF+CBJ5?xCYTobYlVu3qhtp+%=q(Vpps`}(&A8uD?90EEf3cnTB^ahrwpiI~yLIlI7M5E;eo`y4V2"
    "aBBk10IohuY4@zO<BN{X;h=~At(-;bU&}JQ_x;Np$>A-G(l1#Oy8f5fN0rzf&ms`td0->>J#%7Qr-nMK<-%}{{L^=D_==uS-J|MeJdi%|+lGS|;042(N4xZR"
    "P;P40*?<Ut!C8Cc2e6#`hVBSK%al<do*x!|MI5Mvo|UiJ(&-j5ANNT@xaNvtOAjZ~;HW4K0Y3mS4*aCauQ)Q2;F?T9*9q0_2MMGIm5u~2toP-KX$1e<;4Sjq"
    "t(Mx@TQwZts3FHOf!N;{SE5?XyhpZOL^Ln5bm&lL!LPh}Z|RoQ;bTo-8V7*6!AXOR;@?zmcje?ECRhAqg#W}|^@U9`))K8jpws5omf*+tMmLOR{eqV@+dD-_"
    "&~9i3{$ud5tt7M<uv=$<vUl3^2_{`)&_TW8gtslk%1#WDe=1o=vVIb4d^ababr`@h?9Hx~AsnllnAkX%<=6ttF+cL%;nsqPz$RzIQiwy$IohYb<n$74BJZWl"
    "?uw1V0lpmkQstxb^W6=_D-x<r68c3KF+$XIKipq02j%(dRX@$D2PqeYURm%hf2#9pF|JCyXg3d6ovc`HEI}c|aTsL46nvcOB`)0{&ugj!JiN)QTUlN>;b+6?"
    "0z{Na&BV-qMGl}@Wp<@2K;a2@k*Yx>(4{CibQRn0U!cQl%ADT^+Y-iQMKXgN?++)rKVn^yZ#>~kCI&t^RT`rBZQ3QR*oDyzqk_7@VxbsgBC^y|jB&BFGubrg"
    "4lON0p#FO$S)LcI1FN8YM{fDlsR61m)^K$7m#zeTu6){BtS{e`MldK(yhI?ZGX9VcA=z<nJr#(h!#4U8F$Ur1n2-jhyizrMJ4pzE`ct^CN}xs^q9W<8Z2a+%"
    "=3U0i6S&}U?OqzI$u^kR(XgS<ibR)z9%C+u&m-pW#naFkhv8kjzXyg|iRjc`akZiW*98RKf;!b1sMYgAbxyqYdnyQEmtNm;w_>lM7@Be#+G@Xjz+1T&oOz7u"
    "Y$ziiMiYnlx#uL*dQPU9T(UV?S!ypFXq5Ega7`6rR*9KA!zzSBmTm?9-(tW%ADWXHmh{ia$Vr?q_z0e!PSi?*wxSNmQF4_c5N8;`*IOr2O}UjiTn1p?;xqiu"
    "pDY0>=_SuDH*GhNIGsCSK$vDi<^dnxnZXdi>%j`WWBg_BGznY@1VZ8V;?dx9m3NSgaxgWRCW(}RK9N(;_<93|^1!hao2CRo=-Z6fAcS*sElOTiC5F^&mjsy2"
    "a;t>1vBQvfeY%@^ENTLCTd}e)a#G=Z$_>>ZU0DB5q#W=!=KniCbh1kvKSnj<>ZE^*?5#Ad79n>G8OP{dfa)XgnrfmX4&9ZkCOlQ$huMd#pfOO3JUf&i1CunQ"
    "!X%s`X-OJ`761mUfYWs+h^`GuieT~}X~vHKA9GpRXk3ed=*f$k6Xz9!P^!Kzy2bq5pYyVjLk^haP85!qW3fM~$zm~US0$G*ogO@BQ)9nVLVtholHW#QpxljJ"
    "%(W1A!F|WQxfuD3i)IM7>PH>L8Vqc~nV=~mEDD6z$v>A?=-Q_7>?eA!lpe<~%8%n3-c7LjI{>o7rgO3vkW6BhG|2|qyF5}QyNmHmB8~V$GvNXts`<`vtpxDO"
    "CJMn4^;6poSjA9L`dWbS#P{sSTE$=QZ^hKgzQlD=_@#^@u>KtzIQ+}#?fqm{8*t9opN@h;;6a6tNEp(agrYia6*naS*o*ia2wcu!HSiS6Tr#5GJ90?o+H&TQ"
    "y>ynH^Y8LKv7ciiFlt0Llh;;EA9LR!c7Vi!t~iygNx1?fq9l>B^l5+XHICHTxcemri0@iUNP}?HAT>#F)HG)w*2vO)KO;4Xxzv=vbxOMGs+)O3+8y*V>nA6_"
    "WU|7HFefAlhbQ*4D6j@|I;|x^gqj+3v%U{IQG6fTHnP1)((7h#!TabI*nFfmq~7mCT<p(oh7KZyQ`X+UNFaY(<55fH^R3((O!8|$w?Lw>l3Am;AyU_<;kOUJ"
    "QnSLY7qav|R6Owekoz@_{OjbI_-3U6dPiZK_UE-Gnhc*H^5;2Em~D4oJV!-!;<`AECtiQf;^}s<$rNvEfyD$UIL2RqO*My<K&c$7Yb#6NG}{PbW#Ole-Ohe1"
    "HJM^hyXlTh@PAjz!mvw@+N=H*n3K;R$~cL_HuBeAzG~DrpxbwY09_<|V(E>0h`Nt&vWXUZR)0p4-5H=qv^PaGlky)STLrA1oIKFwblWlNf8P6$QQ>HL#1r@S"
    "{`lDCi47&>{lWgmZVT_hcL;dePF=Cpp-HyVdP`p9aXjgNy$=zwTQV0N_mn5)+XZ}`&gP0_B0aI3-$IW~cjHoz$u6DDi3P6PqDOah<<P~$77PH|GJrkeS)h@Z"
    "i4ex*&<8$J{J0PA5MmEvk7`0*!&e2E2agggpateTr~DdpUa49A9r=VF{L}S6sBUDFAJf9uh88TW6VIi_nX>_DXTN)~+O26AdE|5fMcsFncB07<Mp}~-&*Vdi"
    "QdL+PK=bB@CjeHCRTS>-RmyyU-o`AlpROx@0D+C;&^QzAi-q*ED+O>UtSG~(+#7%8am}>mWCk8mjCfxXvw+6w8alhLCu;4P6}teko==d11zxL7>7^xT>~eCb"
    "bV0-|pF9$)uzL;)1KMz2Z|_Z6K^ZwzRJAN!yD%35B0HKrq+?OD3_JF$s<$8mUe~{^ICV#9Bz6IKK|H6&(tKof%#N(n?hzzSG#RKH?CQgySr<I4+Xv)3f>Pmv"
    "?&pXf@qr>iP&VNbN&;U3%797)BKnj#5e)B66TR=Qnr+r@+Y~H3jA1L5LW#mP<UB!PG%f=#K^eU6uQs=Bx?e2A25pMj=#c8-k5rL|aubQLNb*m&5j>|Y5$g}^"
    "SmKxz3k%)Xb4;H%F&PV)&4`r|XT$GXFDW-V-!7CCwv=S6B=yl!1)7Id=4Zz$zkF^RKC55>fW5LWRfjm#1<FNI$M0AdnhJ!mx!T7)jm6Mj*o9z^-ufKdlq>Q<"
    "Dya{$`FlvYBl=o@l#f~-5O+rO`Hkt%<VZ6xKnD^KA$q4y7uz4rlMw#~+&IAAf=43H#5;UZO52LD?=`)J27RprWZa?!VKlkhhQ=09d^RW1DOJ3Or)|#NjOgLY"
    "R=m|!u=Acp=UV&t*U8z)ZA?V)gadM!$^9!9kuwk4+{pk;dQ;x^m|bg`s?{7(gpSRR@1B{PNb~8SPmO4u8o9^?a?Q)R*48$^Od03tI^h~WF%YL$OP`VL-YVyq"
    "eU$OIu<)xrqJ)8NhSV@C;sb-5H=H`WG2n7VKXOH$iLZ4<SL*q3?5TfceKw(H1}~dY4LV9`euiemx18Rg>sI-eklr150QnxDbyTPcmZ5=m0Madv@^J*hTREt|"
    "x#eR98ery~<LQUV+vE}ptGjQK1|j@ebbj?_I}P(wD|fw>xpc$HQsN0dl@3y$i+I=q#+1L_dcKm*#i*MeVxc=3FazY>z`^#>2kQ`r1gEZMX2<m&O=)GF-M{(A"
    "E(W-AX#anZj}+e%S<gD0V55Ql_5N(j%sUAz0n{Ly;@FqM%6i|0s)=s;*BQv2aq$kqK;7(9%BjPtx&jmVowm4p%s0ABntyaj{YTF5iS(P(#g~_Q9<!ED?rvO+"
    "YA@<c2V*97g3Pe#_bDO8>BD<ndZ3ZCHv5yr2iOm{+sUl4^#chP1wc>M5e)AdJu=~Wkb|>`><_!W5GkIbLq#YPgnF=vhzCywVaE*JSGb#p%y!Zx>-KFc{6A*N"
    "%xWy!r(fh)F*r*LP=~;<XR#5SgOCxTFXH|0=rRJ{-_1oG-MK?h&O)sF2{~iMT8JM2nhI)2g(j#3LKZ5$wuTmv?$ZprG?}C*T25?UZ7K+~5+<}C8&Buy7<-yE"
    "&I9)tk{%=$RYquVhcWR|`Aats^x#mxCF3ne+vTgL@7rRUlzXWwfmI0v6Bx3ksDYX!e9B~&^{GxmpvSGcK3JHEw-Go?1iG#5YXfYc%`o|!y5`VaLxLRu|Ju<n"
    "BH2S_ux!~1uTz2uuQedBHzI=y8-8Y9^m-CT5!HrK?uGAfnsu|U%N}$!k3gPUiWd*PCsUmG3mSo(TS52p8+7D@6Bz;H+zBMRU5c4>V-A0e>@Uj-sd+JZ(k7vZ"
    "#~*r|YAQE(=#_0<ajT44XkfuH{zxm(FyQ5A_z39>SRO{jUKajCd!P=`>eGYPB^%gw@+~>9ro>vu4_xs{fi6(srJ5<Xf$ev>7<0B!w2+l4*)Y-@l&}Rv*Ld4s"
    "-%-c0)>eS_b1wvZjU^i6XJHfi2JV)ZibB|7X3K3|hK}k@n%*0?S%O;INO{z~67kShAI2GPkpWMfzh<&-1Ii|^#p|4<CfE;p9y3B%Da+<0t#C#i(-3(mGaLAw"
    "`I?_70Vls&z$yp#yrEa%!h|>1wQ2{U-?1LEjblt_G(od*$phk&wVgti;yD|V1t@>@PX%s7_&&DrPS>wTI22~E!9Z9D(>9#Re_FpUTcM<H@D|)OH`?RaYWo5#"
    "RwT_Q8Y@q1)Bl<df+;WO?dG687?Db@@llGT=2crWBTZ>eiK>6()nxFAW7YXd5PsnAYSiT1I=JU=e%T#Py>o@U2_1|kU>|)^v5G=;`Vh^Yj1S5bdIuPacOFx*"
    "Y4Kp#Uw8hpAabqWjQUc?q;+S9&nwry(|k)V?fBW6l|7V@T5Sqx)o}=t6PljEdClcZ6bI5!5^oC=O{K#h6**^A21JaV1cQF+3VQ%X(aDvMI!B)-Tn=+e&z}nN"
    "$=^(?8+l(%!nzr{)RgCpcXz1^n}NF%XBt7Ymq<Xll|%KwQfnCKGOsO_)s8YA;U<UH0=Tr$ovXvu5MXV<??Cr(fzNb5ukb`sXB~i|gy|D4G#dAJ^9d5-!jC#D"
    "P|KCt*J&XXGmpL9h2_lKmA6YK*Ew_}HAStcHX)2uo0MoPD4R-+^RAWy`;Y)1St=|0xT-i`rihswlV(>r+8)CbucG^m*g5UHB~1j8^%jzKclb@+55Yo1lqWS9"
    "U3L@o@zei*d~ul-tKrUy@)p|2!TKcD-}EZ=3dms44#efyz<9+sB;MxpCjO=I5sA{TYV5Y+5v*r;@!m#9bpRQu7)Sz~ok1O}71X+wF4P+{&5C*o+W-w18PScc"
    "1|#hL0UZt`;V>|Fs+BS$Ob?jgSatKxBszw*RIm?WzcFJ>n;^{umF#khF)^zU`%K1TaQ}hiKEJq0#{-X$_uA}laQfzOx`~<3Z$+>5gdMRQI%nvCjBR&ZiEt81"
    "yBn<Z73u66iL4*E{REfcXszaiE%4E0RBur!Bo{KE&jSIzWr31(xhy}*&<**gD~dipN|&(C4e$m|_^Feeo+kT4KrY|RwZPjB04&=?Uhdh>KYzuwxMEk&rMHFr"
    "$$Ai5tM_=4X2zq70TzuADL7WTL;DOn_%#YQh`5g%a~rT3ro4pxbBgHcqc|f$5xj52QEt@O8cS?7dt(j*I*_q)@oY@|`Yr)yJ5FQSZdTFX;$^sr19p>O!np08"
    "C?*<!Tp2QsXpCb7+0|jWV4!r@S8-A?r*+;x*@O6Aa6#UmB{lgAw#EtU{_X?`=DXdv3rS{S1t<Ua!o1NF+!*StNfrBhN0?skAKUh#jE=>%4CA`kbfBqARve|W"
    "hAO|&{$Z%dc)GFJJMT8iUV9hsF%Hk|zYB#~k`El@9HN)fWS!RPbjVfQ`>19Cv9jYjRwW}g;mEIb($-O|kSvx@!B3M`n+!=>L@a0f6%Cchsh{ZWcUtmT$Iar)"
    "J$nD7C(C|!Ryo#0Y2YCo-`jRfWOPqm;gno0o%*<<<YOjJ63fh8rI6kT=4HT)zKo+}G0*d4g4G;zYy|qY4dJa8@`5#Y%|>V;x0x+?4IFtwwasjF62Dm_ZoU=0"
    "i~y)nJi~E=YtFR;CuQy<FrIJAybz^zPV~E_LRD;?w!gQ_{z{kSfw^697PoNdzq2D7Nb~G|b-DdTsoCenkjQKazc^+kybjydobF@<?!&2gCL}&(4@XJ_oyDJR"
    "j_m2Mc}=}q7QcLwf?Rmr(<P%*U()b5)BeDM)SLr)hVLyU3B*EkEI`C`sBj>Hh1BTRMA55j!_{P?V`=R9r`p^S$YxjLlq=pwYPOqecLq?DzwLdgrbcuPfj%BV"
    "X2ANkBG~X8l>d9E$*z4n&gvG3+~A&Z5zIx2CDu{`Sv|yAVWHg1wIu)-V1ICo|I`tfRBMS>$ez&R-Q^SS17)Z8^k#~8R|^C5#4=KPyL1C(+q#NJK*RHVp}8!m"
    "9HBH?;v0fgKzNt#P?DugwoF_#vg->SZ&eZCx_fW(WkcdRTL0WCoa7z>oY{HcKALU(BPkS&J!n4scYQ|B_6T`e<ZbJ+^7X(vJ!IR;>YZA2NhH9_MS&d@ds5Ir"
    "1TH$WfZZ<*P#;<5GjHS7O`=)5H>d=$K=fh*z{-L$QJ-fz@Z)ZlDtTtCP-9XYLk!Gv9JB+bVtgTdh=-DJ|6lmD%LQE*u+hMq!xlS3YU@FYk94g{Pg(W{D7d>F"
    "=)Sl2js1f8op<j8&KpD-nc2j69A1QLgm-fE!dFmCSQuM7I+Q)URU0c3kB0#hjxdB0reuJYQsl~$2HHkik>xz2P{deBZ;ir4_a;?1EhSC+?BQA?@2@ui`QL1h"
    "@4r&$g=QIERAn7)Nh73U_5&$OVl%CqvsDy8d<jZL<&3}X@z3xSCp~l(j)m+4yq30(fzdiCmBX3-VMgyyleYyyiz2T}W@!vvU24ex+vWJ?1}iVSLfNZUjf3Q4"
    "w#u*n?!mRT-T6-n)jvzci;h4NqZAmWzxn3=A89>sI+&CMa(`R<H(^p$2M@4kT?u;z3p7TT$4)6?Dsc8-&X2#vIPe(`EQ1|4O+#JeL_ngUU+uT!dTZ4u<o$qK"
    "2cIs#KYSWJq|*9g>8Qag48BUOHnp#0S&ehGB@-RO+8p2oz4^LY)n%ymxRx{PxZdPIF`nANIKe#RD}5>q<_H@<@1SBf)u$dI-Q-#tt$gZVfz(@@iFTYJjZ4}%"
    ";LlDt0*2~OU}qBTkE*-GWS~U=(=yeKi}kre3sRD?z5>C;yUgfT5ZAC=xi!uhV&|_78aFMnmmyYMgZTTg{5Rj^7Nb34GuT^6xVBqq<3RXz;2#fdgo|STz~~5f"
    "FDiT1(%vH$_kcY%&q{>K<>t}XsJ2(Su`=f6tB&7qs8WmkPty4aszdE<CyU9Uo`JLLm@TssolDr}<mQar)Y|F@Cs45b@C4eD#b6R{T|YFoI3WOPedn5wvrMl_"
    "9XM{*7e+hMEqpT4W^dq46N%bCii4CA_9xT898UkZlMsOe9{Vw7N0OGjyw*9;(bhsI-fMz_6AeDMo@UhiWfUsPAv7VeRHWLE$JCq07U>ApL0Y!+uc1`C8tEM}"
    "j1>LdDC28Y0+3vQvj8VncJ@!^@=dHM2I{E&gSd+rEmpPHC=)JS5<y$Fk}xBEY{ZBrsRnQPm0`<oxEDd^<?2^z?_ukq(D+WHfNyZsn)Fkt4Zh0DZ+T1qj(fE("
    "OKu4D8q5k}6|%wk!L=TwcB{Mo0P4boz`W@kl0v~J2mv1BPypk9W^#BevRcJgQ%l7nngJTv1TF)mvLAV?{s)EKT~p2{{qX3Cxx40XI%WU>9Id12$M=G<00GZn"
    "tiA&Pl_`l?vBYQl0ssI200dcD"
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
