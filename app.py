
import math, random, time
from datetime import datetime, date
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Credit Bond Trading Terminal", page_icon="📈", layout="wide")
st.markdown("""
<style>
.stApp{background:#080d13;color:#e9f0f7}.block-container{max-width:100%;padding-top:.55rem}
[data-testid=stMetric]{background:#111c27;border:1px solid #2b3b4b;border-radius:5px;padding:7px}
[data-testid=stMetricLabel]{color:#91a2b4!important;font-size:.72rem}
[data-testid=stMetricValue]{color:#f2f7fb!important;font-size:1.15rem}
.panel{color:#35c8d5;font:750 .82rem Consolas;padding:5px 8px;background:#172635;border:1px solid #2b3b4b}
.terminal-title{font:800 1.35rem Consolas;letter-spacing:1.4px;color:#f0f6fb}
.terminal-sub{font:.69rem Consolas;color:#93a6b8}
.news-ticker{overflow:hidden;white-space:nowrap;background:#111c27;border:1px solid #394b5d;padding:6px;color:#f2b64d;font:.78rem Consolas}
.news-ticker span{display:inline-block;padding-left:100%;animation:ticker 85s linear infinite}
@keyframes ticker{0%{transform:translateX(0)}100%{transform:translateX(-100%)}}
.stButton>button{background:#172838;color:#eaf4fb;border:1px solid #38566c;border-radius:4px}
</style>
""", unsafe_allow_html=True)

BONDS = [
dict(id="NWD 3.000 10-MAR-2028",issuer="New World Development",ticker="NEWDV",cpn=3.0,mat="2028-03-10",y=13.1367,bid=89.583,ask=92.083,spread=919.9,rating="B-",sector="Real Estate",opt="Bullet",ccy="HKD",notional=10_000_000),
dict(id="CHINA AOYUAN 4.250 2029",issuer="China Aoyuan",ticker="CAOY",cpn=4.25,mat="2029-06-30",y=15.2,bid=66.4,ask=70.1,spread=1250,rating="CCC",sector="Real Estate",opt="Callable",ccy="USD",notional=5_000_000),
dict(id="COUNTRY GARDEN 6.000 2028",issuer="Country Garden",ticker="COGARD",cpn=6.0,mat="2028-01-17",y=18.5,bid=42.2,ask=47.8,spread=1580,rating="CC",sector="Real Estate",opt="Callable",ccy="USD",notional=5_000_000),
dict(id="HYSAN MTN 3.050 2029",issuer="Hysan Development",ticker="HYSAN",cpn=3.05,mat="2029-06-10",y=5.1189,bid=95.538,ask=96.10,spread=845,rating="BBB",sector="Property",opt="Bullet",ccy="HKD",notional=10_000_000),
dict(id="SWIRE PROPERTIES 2.550 2030",issuer="Swire Properties",ticker="SWIRE",cpn=2.55,mat="2030-04-02",y=4.95,bid=93.665,ask=94.10,spread=710,rating="A-",sector="Property",opt="Bullet",ccy="HKD",notional=10_000_000),
dict(id="HLP FINANCE 2.750 2029",issuer="Henderson Land Finance",ticker="HLP",cpn=2.75,mat="2029-01-24",y=5.1444,bid=97.254,ask=97.75,spread=820,rating="A-",sector="Property",opt="Puttable",ccy="HKD",notional=10_000_000),
dict(id="MTR CORP 4.250 2027",issuer="MTR Corporation",ticker="MTR",cpn=4.25,mat="2027-05-30",y=4.0957,bid=100.019,ask=100.22,spread=690,rating="AA-",sector="Transport",opt="Bullet",ccy="HKD",notional=10_000_000),
dict(id="HKCG FINANCE 2.840 2027",issuer="HK & China Gas Finance",ticker="HKCG",cpn=2.84,mat="2027-11-15",y=4.1556,bid=98.934,ask=99.15,spread=705,rating="A+",sector="Utilities",opt="Puttable",ccy="HKD",notional=10_000_000),
dict(id="KOREA DEV BANK 3.125 2031",issuer="Korea Development Bank",ticker="KDB",cpn=3.125,mat="2031-04-15",y=4.72,bid=91.20,ask=91.55,spread=105,rating="AA",sector="Financials",opt="Bullet",ccy="USD",notional=10_000_000),
dict(id="PETRONAS 4.500 2033",issuer="Petronas",ticker="PETMK",cpn=4.5,mat="2033-04-18",y=5.05,bid=96.10,ask=96.55,spread=145,rating="A1",sector="Energy",opt="Bullet",ccy="USD",notional=10_000_000),
]

def years(b): return max((date.fromisoformat(b["mat"])-date.today()).days/365.25,.05)
def raw_price(c,y,t):
    n=max(1,int(math.ceil(t*2))); coupon=100*c/200; r=max(y/200,-.95)
    return sum((coupon if k<n else coupon+100)/(1+r)**k for k in range(1,n+1))
def price(b,y):
    p=raw_price(b["cpn"],y,years(b))
    # Simplified par call cap / investor put floor, not a production option model.
    if b["opt"]=="Callable": p=min(p,100)
    if b["opt"]=="Puttable": p=max(p,100)
    return p
def risk(b,y):
    p=price(b,y); pu=price(b,y+.01); pd=price(b,y-.01)
    d=max(0,(pd-pu)/(2*p*.0001)); c=float(np.clip((pd+pu-2*p)/(p*.0001**2),-1000,1000))
    return p,d,c,1_000_000*d*.0001
def pnl(b,y,bp,n): return (price(b,y+bp/100)-price(b,y))*n/100

if "quotes" not in st.session_state:
    st.session_state.quotes={b["id"]:{"y":b["y"],"bid":b["bid"],"ask":b["ask"],"last":(b["bid"]+b["ask"])/2} for b in BONDS}
if "paused" not in st.session_state: st.session_state.paused=False
if "orders" not in st.session_state: st.session_state.orders=[]
if "positions" not in st.session_state: st.session_state.positions={}
if not st.session_state.paused:
    for b in BONDS:
        q=st.session_state.quotes[b["id"]]; q["y"]=max(.05,q["y"]+random.gauss(0,.006))
        mid=price(b,q["y"]); half=max((b["ask"]-b["bid"])/2,.015)
        q.update(bid=mid-half,ask=mid+half,last=mid)

RSS="https://news.google.com/rss/search?q=Asia+credit+bonds+OR+China+property+bonds+OR+high+yield+credit&hl=en-IN&gl=IN&ceid=IN:en"
def fetch_news():
    try:
        req=Request(RSS,headers={"User-Agent":"Mozilla/5.0"})
        root=ET.fromstring(urlopen(req,timeout=3).read()); out=[]
        for x in root.findall(".//item")[:12]:
            out.append((x.findtext("source","RSS"),x.findtext("title",""),x.findtext("link","")))
        if out:return out
    except Exception: pass
    return [("SIMULATION",x,"") for x in [
      "Asian high-yield property credit remains sensitive to refinancing headlines",
      "Investment-grade spreads hold steady as investors assess primary supply",
      "Secondary liquidity remains issuer- and line-specific",
      "Rates volatility continues to influence duration demand across credit",
      "Maturity walls and new-issue concessions remain key credit themes"]]
if "news" not in st.session_state or time.time()-st.session_state.get("news_ts",0)>300:
    st.session_state.news=fetch_news(); st.session_state.news_ts=time.time()

a,b,c,d=st.columns([3.2,1,1.1,1.2])
with a: st.markdown('<div class="terminal-title">CREDIT BOND MARKETS / TRADING</div><div class="terminal-sub">ASIA CREDIT • CASH BONDS • DEALER QUOTES • SPREADS • RISK & P&L</div>',unsafe_allow_html=True)
with b: st.metric("BONDS","10","2 callable / 2 puttable")
with c: st.metric("MARKET TIME",datetime.now().strftime("%H:%M:%S"))
with d:
    if st.button("⏸ PAUSE / RESUME",use_container_width=True): st.session_state.paused=not st.session_state.paused
    st.caption("Paused" if st.session_state.paused else "Simulated stream")
ticker="　◆　".join(f"{s}: {t}" for s,t,_ in st.session_state.news)
st.markdown(f'<div class="news-ticker"><div class="ticker-track">{ticker}　◆　BID / ASK • YIELD • OAS • DV01 • CONVEXITY　◆　{ticker}</div></div>',unsafe_allow_html=True)

nwd=BONDS[0]; nq=st.session_state.quotes[nwd["id"]]
m=st.columns(6)
for col,label,val in zip(m,["NWD BID / ASK","NWD YIELD","NWD SPREAD","AVG UNIVERSE SPREAD","OPTION BONDS","DATA MODE"],
                         [f'{nq["bid"]:.3f} / {nq["ask"]:.3f}',f'{nq["y"]:.4f}%',"920 bp",f'{np.mean([x["spread"] for x in BONDS]):,.0f} bp',"2 / 2","SIMULATED"]):
    col.metric(label,val)

st.markdown('<div class="panel">01 / ALL 10 BONDS — LIVE UNIVERSE (ALL IN VIEW; NO TABS)</div>',unsafe_allow_html=True)
rows=[]
for x in BONDS:
    q=st.session_state.quotes[x["id"]]; p,dur,cv,dv=risk(x,q["y"])
    rows.append({"Bond":x["id"],"Issuer":x["issuer"],"Coupon %":x["cpn"],"Maturity":x["mat"],"Bid":q["bid"],"Ask":q["ask"],"Bid Yld %":q["y"]+.015,"Ask Yld %":q["y"]-.015,"Mid Yld %":q["y"],"Spread bp":x["spread"],"Rating":x["rating"],"Eff Dur":dur,"Convexity":cv,"DV01 / $1mm":dv,"Type":x["opt"],"Sector":x["sector"],"CCY":x["ccy"]})
st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True,height=300,
 column_config={"Coupon %":st.column_config.NumberColumn(format="%.3f"),"Bid":st.column_config.NumberColumn(format="%.3f"),"Ask":st.column_config.NumberColumn(format="%.3f"),"Bid Yld %":st.column_config.NumberColumn(format="%.4f"),"Ask Yld %":st.column_config.NumberColumn(format="%.4f"),"Mid Yld %":st.column_config.NumberColumn(format="%.4f"),"Eff Dur":st.column_config.NumberColumn(format="%.3f",help="Effective duration in years"),"Convexity":st.column_config.NumberColumn(format="%.3f",help="Price curvature measure; model convention"),"DV01 / $1mm":st.column_config.NumberColumn(format="%.2f")})
st.caption("Quotes and spreads are simulated; NWD starts near the supplied Refinitiv screenshot levels. Hover the relative-value plot below for the full instrument analytics and +/-25bp P&L.")

left,mid,right=st.columns([1.05,1.55,1.1],gap="small")
with left:
    st.markdown('<div class="panel">02 / BOND DETAILS & ORDER TICKET</div>',unsafe_allow_html=True)
    sel=st.selectbox("Instrument",[x["id"] for x in BONDS],index=0,label_visibility="collapsed")
    x=next(x for x in BONDS if x["id"]==sel); q=st.session_state.quotes[sel]
    p,dur,cv,dv=risk(x,q["y"])
    st.markdown(f"**{x['issuer']}** · {x['rating']} · {x['ccy']}"); st.caption(f'{x["sector"]} | {x["opt"]} | {x["mat"]}')
    k1,k2=st.columns(2)
    k1.metric("BID / ASK",f'{q["bid"]:.3f} / {q["ask"]:.3f}'); k2.metric("COUPON",f'{x["cpn"]:.3f}%')
    k1.metric("MID YIELD",f'{q["y"]:.4f}%'); k2.metric("EFF. DURATION",f"{dur:.3f}y")
    k1.metric("CONVEXITY",f"{cv:.3f}"); k2.metric("DV01 / $1mm",f"{dv:,.2f}")
    side=st.radio("Side",["BUY","SELL"],horizontal=True)
    face=st.number_input("Face amount",100_000,500_000_000,1_000_000,100_000)
    limit=st.number_input("Limit clean price",.01,200.0,float(round(q["ask"] if side=="BUY" else q["bid"],3)),.001,format="%.3f")
    if st.button("＋ SUBMIT SIMULATED ORDER",use_container_width=True):
        st.session_state.orders.insert(0,{"Time":datetime.now().strftime("%H:%M:%S"),"Bond":sel,"Side":side,"Face":face,"Limit":limit,"Status":"WORKING"})
        st.success("Order added to simulated blotter.")
with mid:
    st.markdown('<div class="panel">03 / YIELD SHOCK & MARK-TO-MARKET P&L</div>',unsafe_allow_html=True)
    bp=st.slider("Parallel yield shift (bp)",-200,200,25,5)
    notional=st.number_input("P&L notional",100_000,500_000_000,int(x["notional"]),500_000)
    shocked=q["y"]+bp/100; shocked_px=price(x,shocked); pl=pnl(x,q["y"],bp,notional)
    st.metric("SHOCKED YIELD",f"{shocked:.4f}%",f"{bp:+.0f} bp")
    st.metric("MODEL CLEAN PRICE",f"{p:.4f}",f"{shocked_px-p:+.4f} pts")
    st.metric("ESTIMATED P&L",f"{pl:,.0f} {x['ccy']}","Full repricing")
    shocks=[-100,-50,-25,-10,-5,0,5,10,25,50,100]
    sd=pd.DataFrame([{"Yield shift (bp)":z,"Yield %":q["y"]+z/100,"Model price":price(x,q["y"]+z/100),"P&L":pnl(x,q["y"],z,notional)} for z in shocks])
    st.dataframe(sd,use_container_width=True,hide_index=True,height=270,column_config={"Yield %":st.column_config.NumberColumn(format="%.4f"),"Model price":st.column_config.NumberColumn(format="%.4f"),"P&L":st.column_config.NumberColumn(format="%,.0f")})
    st.caption("Clean-price P&L excludes carry, accrued interest, FX, funding and transaction costs. Embedded-option treatment is a simplified par cap/floor proxy, not a production OAS model.")
with right:
    st.markdown('<div class="panel">04 / CREDIT NEWS</div>',unsafe_allow_html=True)
    if st.button("↻ REFRESH NEWS",use_container_width=True):
        st.session_state.news=fetch_news(); st.session_state.news_ts=time.time()
    for src,title,link in st.session_state.news[:8]:
        if link: st.markdown(f"**{src}** · [{title}]({link})")
        else: st.markdown(f"**{src}** · {title}")
        st.markdown("<hr style='margin:4px 0;border-color:#263746'>",unsafe_allow_html=True)
    st.caption("RSS headlines where reachable; SIMULATION fallback otherwise.")

st.markdown('<div class="panel">05 / RELATIVE VALUE MAP — HOVER A BOND FOR COUPON, DURATION, CONVEXITY & P&L</div>',unsafe_allow_html=True)
fig=go.Figure()
for typ,sym in [("Bullet","circle"),("Callable","diamond"),("Puttable","square")]:
    subset=[z for z in BONDS if z["opt"]==typ]
    if not subset: continue
    xx=[]; yy=[]; cd=[]; labels=[]
    for z in subset:
        qz=st.session_state.quotes[z["id"]]; pz,dz,cz,dvz=risk(z,qz["y"])
        xx.append(dz); yy.append(z["spread"]); labels.append(z["ticker"])
        cd.append([z["issuer"],z["id"],z["cpn"],qz["y"],pz,dz,cz,dvz,pnl(z,qz["y"],25,z["notional"]),pnl(z,qz["y"],-25,z["notional"]),z["opt"],z["rating"],z["ccy"]])
    fig.add_trace(go.Scatter(x=xx,y=yy,mode="markers+text",name=typ,text=labels,textposition="top center",
      marker=dict(size=13,symbol=sym,line=dict(width=1,color="#dce7f0")),customdata=cd,
      hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<br>Coupon: %{customdata[2]:.3f}%<br>Yield: %{customdata[3]:.4f}%<br>Model price: %{customdata[4]:.3f}<br>Effective duration: %{customdata[5]:.3f} years<br>Convexity: %{customdata[6]:.3f}<br>DV01 / $1mm: %{customdata[7]:,.2f}<br>P&L +25bp: %{customdata[8]:,.0f} %{customdata[12]}<br>P&L -25bp: %{customdata[9]:,.0f} %{customdata[12]}<br>%{customdata[10]} | %{customdata[11]}<extra></extra>"))
fig.update_layout(height=300,margin=dict(l=8,r=8,t=5,b=8),paper_bgcolor="#0b121a",plot_bgcolor="#0b121a",font=dict(color="#dce7f0",size=11),xaxis_title="Effective duration (years)",yaxis_title="Credit spread (bp)",legend=dict(orientation="h",y=1.12),xaxis=dict(gridcolor="#263746"),yaxis=dict(gridcolor="#263746"),hoverlabel=dict(bgcolor="#172635"))
st.plotly_chart(fig,use_container_width=True,config={"displayModeBar":False})

qcol,pcol,bcol=st.columns([1.2,1,1.7],gap="small")
with qcol:
    st.markdown('<div class="panel">06 / DEALER QUOTES</div>',unsafe_allow_html=True)
    qr=[]
    for z in BONDS:
        qz=st.session_state.quotes[z["id"]]
        qr.append({"Bond":z["ticker"],"Bid":qz["bid"],"Ask":qz["ask"],"Bid Yld":qz["y"]+.015,"Ask Yld":qz["y"]-.015,"Time":datetime.now().strftime("%H:%M:%S")})
    st.dataframe(pd.DataFrame(qr),use_container_width=True,hide_index=True,height=230)
with pcol:
    st.markdown('<div class="panel">07 / POSITIONS</div>',unsafe_allow_html=True)
    if st.session_state.positions: st.dataframe(pd.DataFrame(list(st.session_state.positions.values())),use_container_width=True,hide_index=True,height=230)
    else: st.info("No executed positions yet.")
with bcol:
    st.markdown('<div class="panel">08 / ORDER BLOTTER & EXECUTIONS</div>',unsafe_allow_html=True)
    if st.session_state.orders:
        st.dataframe(pd.DataFrame(st.session_state.orders[:15]),use_container_width=True,hide_index=True,height=180)
        u,v=st.columns(2)
        with u:
            if st.button("EXECUTE TOP ORDER",use_container_width=True):
                order=st.session_state.orders.pop(0); order["Status"]="FILLED"
                old=st.session_state.positions.get(order["Bond"],{"Bond":order["Bond"],"Face":0,"Side":order["Side"],"Avg Price":order["Limit"]})
                old["Face"]+=order["Face"]; old["Side"]=order["Side"]; old["Avg Price"]=order["Limit"]
                st.session_state.positions[order["Bond"]]=old; st.session_state.orders.insert(0,order); st.rerun()
        with v:
            if st.button("CLEAR BLOTTER",use_container_width=True): st.session_state.orders=[]; st.rerun()
    else: st.info("No orders submitted.")
st.markdown("---")
st.markdown('<div class="terminal-sub">EDUCATIONAL SIMULATION • SYNTHETIC QUOTES • PUBLIC RSS NEWS • NOT INVESTMENT ADVICE OR A LIVE EXECUTION SYSTEM</div>',unsafe_allow_html=True)
