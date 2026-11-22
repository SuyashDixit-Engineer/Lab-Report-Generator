import streamlit as st
import streamlit.components.v1 as components

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&family=Inter:wght@400;500;600&display=swap');
:root{--forest:#173F31;--forest2:#1F5A4B;--teal:#1B6F63;--lime:#C6F61F;--amber:#F5A623;
--bg:__BG__;--glass:__GLASS__;--side:__SIDE__;--inp:__INP__;--bd:__BD__;--tx:__TX__;--mu:__MU__;--ph:__PH__;--pop:__POP__;--sh:__SH__}
@keyframes up{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}
@keyframes right{from{opacity:0;transform:translateX(-20px)}to{opacity:1;transform:none}}
@keyframes float{0%,100%{transform:translateY(0) rotate(3deg)}50%{transform:translateY(-12px) rotate(-1deg)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes pulse{0%,100%{box-shadow:0 0 0 0 rgba(198,246,31,.6)}50%{box-shadow:0 0 0 8px rgba(198,246,31,0)}}
@keyframes twinkle{0%,100%{opacity:.5;transform:scale(.9) rotate(0)}50%{opacity:1;transform:scale(1.2) rotate(15deg)}}
@keyframes marquee{to{transform:translateX(-50%)}}
@keyframes bar{0%,100%{transform:scaleY(1)}50%{transform:scaleY(.7)}}
@keyframes sweep{0%{left:-120%}60%,100%{left:130%}}
@keyframes blob{0%,100%{border-radius:42% 58% 63% 37%/45% 41% 59% 55%}50%{border-radius:58% 42% 37% 63%/55% 59% 41% 45%}}
@keyframes grad{0%{background-position:0 50%}50%{background-position:100% 50%}100%{background-position:0 50%}}
[data-testid="stToolbar"],[data-testid="stDecoration"],#MainMenu,footer{display:none!important}
header[data-testid="stHeader"]{background:transparent!important}
@media(min-width:769px){[data-testid="stSidebarCollapseButton"],[data-testid="collapsedControl"]{display:none!important}
section[data-testid="stSidebar"]{min-width:320px!important;max-width:320px!important;transform:none!important}}
html{scroll-behavior:smooth}
html,body,[class*="css"]{font-family:'Inter',sans-serif}
h1,h2,h3,.hero h1,.sec,.brand,.ttl{font-family:'Plus Jakarta Sans',sans-serif!important}
.stApp{background:var(--bg)!important;color:var(--tx)!important;
background-image:radial-gradient(circle at 90% 5%,rgba(198,246,31,.11),transparent 32%),radial-gradient(circle at 5% 50%,rgba(27,111,99,.07),transparent 35%)!important}
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label,.stApp span,.stApp div{color:var(--tx)}
.stCaption,[data-testid="stCaptionContainer"] p{color:var(--mu)!important}
.block-container{max-width:1380px;padding-top:1rem!important}
#sp{position:fixed;top:0;left:0;height:3px;width:0;z-index:99999;background:linear-gradient(90deg,var(--lime),var(--amber))}

/* Sidebar with Neon Yellow-Lime Accents */
section[data-testid="stSidebar"]{
  background:var(--side)!important;
  background-image:radial-gradient(circle at 18% 4%,rgba(198,246,31,.16),transparent 36%)!important;
  backdrop-filter:blur(22px);
  border-right:2px solid rgba(198,246,31,.55)!important;
  box-shadow:4px 0 28px rgba(198,246,31,.08)!important;
  animation:right .6s both}
section[data-testid="stSidebar"] hr{border-color:rgba(198,246,31,.35)!important}
section[data-testid="stSidebar"] h2{
  border-left:4px solid var(--lime)!important;
  padding-left:10px!important}
section[data-testid="stSidebar"] h3{
  display:inline-block;
  border-bottom:2px solid var(--lime)!important;
  padding-bottom:3px!important}
section[data-testid="stSidebar"] .stButton button{
  background:linear-gradient(135deg,var(--lime),#B4EA14)!important;
  color:#10281f!important;
  border:0!important;
  box-shadow:0 6px 18px rgba(198,246,31,.35)!important}
section[data-testid="stSidebar"] .stButton button *{color:#10281f!important}

/* ticker + navbar */
.ticker{overflow:hidden;background:var(--forest);border-radius:14px;margin-bottom:.7rem;padding:9px 0;animation:up .5s both}
.ticker div{display:flex;width:max-content;animation:marquee 28s linear infinite}
.ticker:hover div{animation-play-state:paused}
.ticker span{color:#fff!important;font-weight:600;font-size:.84rem;padding:0 22px;white-space:nowrap}
.ticker span::after{content:"✳";color:var(--lime);margin-left:44px}
.nav{display:flex;align-items:center;justify-content:space-between;padding:.8rem 1.4rem;margin-bottom:1rem;background:var(--glass);
backdrop-filter:blur(18px);border:1px solid var(--bd);border-radius:18px;box-shadow:var(--sh);animation:up .55s both}
.brand{display:flex;align-items:center;gap:11px;font-weight:800;font-size:1.1rem;color:var(--tx);cursor:pointer}
.badge{width:36px;height:36px;border-radius:11px;background:var(--forest);display:grid;place-items:center;box-shadow:0 6px 14px rgba(23,63,49,.25)}
.pill{display:inline-flex;align-items:center;gap:7px;padding:5px 13px;border-radius:999px;background:rgba(27,111,99,.14);
border:1px solid rgba(27,111,99,.32);color:var(--tx)!important;font-size:.74rem;font-weight:700}
.dot{width:7px;height:7px;border-radius:50%;background:#22C55E;animation:pulse 2s infinite}
.cta{border:0;cursor:pointer;background:var(--lime);color:#10281f!important;padding:9px 20px;border-radius:999px;font-weight:800;
font-size:.82rem;box-shadow:0 4px 14px rgba(198,246,31,.4);transition:.25s}
.cta:hover{transform:translateY(-2px) scale(1.03);box-shadow:0 8px 22px rgba(198,246,31,.55)}
/* hero */
.hero{position:relative;overflow:hidden;padding:2.8rem 3rem 2rem;margin-bottom:1.8rem;border-radius:28px 28px 72px 28px;
background:linear-gradient(120deg,#123228,#1F5A4B,#17463B,#123228);background-size:300% 300%;animation:up .7s .1s both,grad 14s ease infinite;
box-shadow:0 26px 54px rgba(18,50,40,.22)}
.hero::before{content:"";position:absolute;width:340px;height:340px;right:-80px;top:-100px;background:rgba(198,246,31,.16);filter:blur(10px);animation:blob 12s ease-in-out infinite}
.hero::after{content:"";position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.12) 1px,transparent 1px);background-size:22px 22px;opacity:.5;pointer-events:none}
.kick{display:inline-flex;align-items:center;gap:9px;padding:6px 14px;border-radius:999px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2);
color:#E4F7F2!important;font-size:.7rem;font-weight:700;letter-spacing:.13em;margin-bottom:1.1rem;position:relative;z-index:2}
.kick i{width:8px;height:8px;border-radius:50%;background:var(--lime);animation:pulse 2s infinite}
.hl{display:flex;align-items:center;justify-content:space-between;gap:2rem;position:relative;z-index:2}
.hero h1{color:#fff!important;font-size:clamp(2rem,4.2vw,3.5rem);line-height:1.08;letter-spacing:-.04em;font-weight:800;margin:0 0 .9rem}
.hero h1 em{font-style:normal;color:var(--lime);background:linear-gradient(90deg,var(--lime),var(--amber),var(--lime));background-size:200%;
-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;animation:grad 5s linear infinite}
.hero p{color:#CFE8E2!important;max-width:600px;font-size:.98rem;line-height:1.7;margin:0}
.stats{display:flex;gap:30px;margin-top:1.5rem;padding-top:1.1rem;border-top:1px solid rgba(255,255,255,.16);flex-wrap:wrap}
.stats b{display:block;color:#fff!important;font-family:'Plus Jakarta Sans';font-size:1.6rem;font-weight:800}
.stats small{color:#B4D7D2!important;font-size:.72rem}
.art{width:250px;height:230px;flex:0 0 250px;position:relative;display:grid;place-items:center}
.orb{position:absolute;border:1px solid rgba(198,246,31,.4);border-radius:50%;width:230px;height:150px;animation:spin 14s linear infinite}
.orb.b{width:180px;height:210px;border-color:rgba(255,255,255,.25);animation-direction:reverse}
.card{width:160px;height:180px;border-radius:20px;padding:14px;background:linear-gradient(145deg,rgba(255,255,255,.26),rgba(255,255,255,.06));
border:1px solid rgba(255,255,255,.35);backdrop-filter:blur(14px);box-shadow:0 22px 44px rgba(0,0,0,.3);animation:float 6s ease-in-out infinite;z-index:1}
.card .l{height:5px;border-radius:5px;background:rgba(255,255,255,.45);margin:8px 0;width:80%}
.card .ch{height:56px;display:flex;align-items:end;gap:5px;margin-top:16px;border-bottom:1px solid rgba(255,255,255,.3)}
.card .ch i{flex:1;background:linear-gradient(var(--lime),var(--amber));border-radius:4px 4px 0 0;transform-origin:bottom;animation:bar 2.6s ease-in-out infinite}
.card .ch i:nth-child(1){height:35%}.card .ch i:nth-child(2){height:60%;animation-delay:.3s}.card .ch i:nth-child(3){height:48%;animation-delay:.6s}
.card .ch i:nth-child(4){height:85%;animation-delay:.9s}.card .ch i:nth-child(5){height:100%;animation-delay:1.2s}
.spk{position:absolute;color:var(--lime);font-size:1.6rem;animation:twinkle 3s infinite}
/* pillars */
.wh{text-align:center;margin:.3rem 0 1.2rem}.wh .ttl{font-size:1.5rem;font-weight:800;margin:0}.wh div{color:var(--mu);font-size:.86rem}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-bottom:1.6rem}
.why{position:relative;cursor:pointer;background:var(--glass);border:1px solid var(--bd);border-radius:18px;padding:1.5rem;box-shadow:var(--sh);
transition:transform .25s ease,box-shadow .3s,border-color .3s;transform-style:preserve-3d}
.why::before,.why::after{content:"";position:absolute;width:58px;height:46px;border:2.5px solid var(--teal);pointer-events:none;transition:.3s}
.why::before{top:-1px;right:-1px;border-left:0;border-bottom:0;border-top-right-radius:18px}
.why::after{bottom:-1px;left:-1px;border-right:0;border-top:0;border-bottom-left-radius:18px}
.why:hover{box-shadow:0 22px 44px rgba(23,63,49,.22);border-color:rgba(198,246,31,.4)}
.why:hover::before,.why:hover::after{width:84px;height:64px;border-color:var(--amber)}
.ico{width:46px;height:46px;border-radius:13px;background:var(--forest2);display:grid;place-items:center;font-size:1.25rem;margin-bottom:.9rem;transition:.3s}
.why:hover .ico{transform:scale(1.1) rotate(-5deg);background:var(--teal)}
.why h4{font-family:'Plus Jakarta Sans';font-size:1.02rem;font-weight:700;margin:0 0 .4rem;color:var(--tx)}
.why p{font-size:.83rem;line-height:1.6;color:var(--mu)!important;margin:0 0 .7rem}
.why b{font-size:.78rem;color:var(--teal)!important}
.why:hover b{letter-spacing:.02em}
.rail{display:flex;align-items:center;gap:14px;background:var(--glass);border:1px solid var(--bd);box-shadow:var(--sh);border-radius:18px;padding:15px 22px;margin-bottom:1.4rem}
.stp{cursor:pointer;display:grid;grid-template-columns:38px auto;column-gap:11px;align-items:center;transition:.2s}.stp:hover{transform:translateX(4px)}
.stp span{grid-row:span 2;width:38px;height:38px;border-radius:12px;background:var(--forest);color:var(--lime)!important;display:grid;place-items:center;font-size:.78rem;font-weight:800}
.stp b{font-size:.88rem;color:var(--tx)}.stp small{font-size:.73rem;color:var(--mu)}
.con{flex:1;height:2px;min-width:16px;background:linear-gradient(90deg,var(--lime),var(--bd));background-size:200%;animation:grad 3s linear infinite}
.rv{opacity:0;transform:translateY(26px);transition:opacity .7s ease,transform .7s cubic-bezier(.22,1,.36,1)}.rv.in{opacity:1;transform:none}
/* form + contrast overrides */
.sec{background:var(--glass);backdrop-filter:blur(16px);border:1px solid var(--bd);border-left:5px solid var(--lime)!important;border-radius:14px;
padding:12px 18px!important;margin:1.9rem 0 .95rem!important;font-size:1.08rem!important;font-weight:700!important;box-shadow:var(--sh);transition:.25s}
.sec:hover{transform:translateX(4px)}
.sec-field-label{font-weight:600;font-size:.88rem;padding:4px 0;color:var(--tx)!important}
/* Additional Settings popover trigger & popup menu */
[data-testid="stPopover"] button,[data-testid="stPopover"]>div>button{
  min-height:34px!important;height:auto!important;padding:5px 12px!important;font-size:.76rem!important;font-weight:600!important;
  border-radius:10px!important;background:var(--inp)!important;border:1px solid var(--bd)!important;color:var(--tx)!important;transition:.2s!important}
[data-testid="stPopover"] button *,[data-testid="stPopover"] p,[data-testid="stPopover"] span{color:var(--tx)!important}
[data-testid="stPopover"] button:hover{border-color:var(--lime)!important;transform:translateY(-1px)}
[data-testid="stPopoverBody"],[data-baseweb="popover"],[data-baseweb="popover"]>div,[data-baseweb="menu"],ul[data-baseweb="menu"],ul[role="listbox"]{
  background:var(--pop)!important;background-color:var(--pop)!important;border:1px solid var(--bd)!important;color:var(--tx)!important;box-shadow:0 16px 38px rgba(0,0,0,.45)!important}
[data-testid="stPopoverBody"] *,[data-baseweb="menu"] *,[role="option"],li[role="option"]{
  background-color:transparent!important;color:var(--tx)!important;-webkit-text-fill-color:var(--tx)!important}
li[role="option"],[role="option"]{background:var(--pop)!important}
li[role="option"]:hover,[role="option"]:hover,[aria-selected="true"][role="option"],li[aria-selected="true"]{
  background:rgba(27,111,99,.45)!important;background-color:rgba(27,111,99,.45)!important;color:#fff!important;-webkit-text-fill-color:#fff!important}
/* Tabs */
.stTabs [data-baseweb="tab-list"]{background:var(--glass)!important;border:1px solid var(--bd)!important;border-radius:16px!important;padding:6px!important;gap:8px!important;flex-wrap:wrap!important;box-shadow:var(--sh)}
.stTabs [data-baseweb="tab"]{border-radius:11px!important;padding:10px 22px!important;font-weight:700!important;transition:.25s!important}
.stTabs [aria-selected="true"]{background:linear-gradient(135deg,var(--forest),var(--teal))!important;box-shadow:0 6px 18px rgba(23,63,49,.28)!important}
.stTabs [aria-selected="true"] *{color:#fff!important}
.stTabs [data-baseweb="tab-highlight"]{display:none!important}
/* Inputs, textareas, selectboxes, placeholders & date pickers */
[data-baseweb="input"],[data-baseweb="base-input"],[data-baseweb="textarea"],[data-baseweb="select"]>div{
  background:var(--inp)!important;border:1px solid var(--bd)!important;border-radius:12px!important;color:var(--tx)!important}
.stTextInput input,.stTextArea textarea,.stDateInput input,[data-baseweb="select"] input,[data-baseweb="select"] div{
  background:transparent!important;color:var(--tx)!important;-webkit-text-fill-color:var(--tx)!important;caret-color:var(--teal)!important}
.stTextInput input::placeholder,.stTextArea textarea::placeholder,.stDateInput input::placeholder{
  color:var(--ph)!important;-webkit-text-fill-color:var(--ph)!important;opacity:1!important}
[data-baseweb="input"]:focus-within,[data-baseweb="base-input"]:focus-within,[data-baseweb="textarea"]:focus-within{
  border-color:var(--teal)!important;box-shadow:0 0 0 3px rgba(198,246,31,.28)!important}
[data-baseweb="select"] svg,[data-testid="stDateInput"] svg{fill:var(--tx)!important;color:var(--tx)!important}
.stApp label{font-weight:600!important;font-size:.88rem!important;color:var(--tx)!important}
[data-testid="stRadio"] label,[data-testid="stCheckbox"] label{color:var(--tx)!important}
/* General Buttons */
.stButton button,.stDownloadButton button{position:relative;overflow:hidden;border-radius:12px!important;min-height:44px;font-weight:700!important;transition:.25s!important;
background:var(--inp)!important;border:1px solid var(--bd)!important;color:var(--tx)!important}
.stButton button *,.stDownloadButton button *{color:var(--tx)!important}
.stButton button:hover,.stDownloadButton button:hover{border-color:var(--teal)!important;transform:translateY(-2px)}
.stButton button[kind="primary"]{background:linear-gradient(135deg,var(--lime),#A9DD0C)!important;color:#10281f!important;border:0!important;box-shadow:0 8px 22px rgba(169,221,12,.4)!important}
.stButton button[kind="primary"] *{color:#10281f!important}
.stButton button[kind="primary"]::after{content:"";position:absolute;top:0;left:-120%;width:60%;height:100%;background:linear-gradient(90deg,transparent,rgba(255,255,255,.6),transparent);transform:skewX(-22deg);animation:sweep 3.6s infinite}
/* Metrics, Expanders, Alerts & File Uploader (High Contrast in Light & Dark) */
div[data-testid="stMetric"],[data-testid="stExpander"],[data-testid="stAlert"],[data-testid="stDataFrame"]{background:var(--glass)!important;border:1px solid var(--bd)!important;border-radius:16px!important;box-shadow:var(--sh);transition:.25s}
div[data-testid="stMetric"]{padding:1rem 1.1rem!important}div[data-testid="stMetric"]:hover{transform:translateY(-3px)}
div[data-testid="stMetricValue"]{color:var(--teal)!important;font-weight:800!important}
[data-testid="stFileUploader"]{background:var(--glass)!important;border:1.5px dashed var(--teal)!important;border-radius:16px!important;padding:12px!important;transition:.25s}
[data-testid="stFileUploader"]:hover{border-color:var(--amber)!important;transform:translateY(-2px)}
[data-testid="stFileUploaderDropzone"],[data-testid="stFileUploader"] section{
  background:var(--inp)!important;border:1px dashed var(--bd)!important;border-radius:12px!important;color:var(--tx)!important}
[data-testid="stFileUploaderDropzone"] small,[data-testid="stFileUploaderDropzone"]>div>span{color:var(--mu)!important}
[data-testid="stFileUploaderDropzone"] button{
  background:linear-gradient(135deg,#173F31,#1B6F63)!important;
  color:#FFFFFF!important;
  border:1px solid rgba(198,246,31,.5)!important;
  border-radius:10px!important;
  padding:6px 14px!important;
  font-weight:700!important;
  box-shadow:0 4px 12px rgba(23,63,49,.22)!important}
[data-testid="stFileUploaderDropzone"] button *,
[data-testid="stFileUploaderDropzone"] button span,
[data-testid="stFileUploaderDropzone"] button svg{
  color:#FFFFFF!important;
  fill:#FFFFFF!important;
  -webkit-text-fill-color:#FFFFFF!important}
[data-testid="stFileUploaderDropzone"] button:hover{
  background:var(--lime)!important;
  color:#10281f!important}
[data-testid="stFileUploaderDropzone"] button:hover *,
[data-testid="stFileUploaderDropzone"] button:hover span,
[data-testid="stFileUploaderDropzone"] button:hover svg{
  color:#10281f!important;
  fill:#10281f!important;
  -webkit-text-fill-color:#10281f!important}
[data-testid="stFileUploaderFile"]{background:var(--inp)!important;border:1px solid var(--bd)!important;border-radius:10px!important;padding:6px 10px!important}
[data-testid="stFileUploaderFile"] *{color:var(--tx)!important}
.stProgress>div>div>div{background:linear-gradient(90deg,var(--teal),var(--lime))!important}
/* A4 preview */
.a4-sheet{background:#fff!important;max-width:830px;margin:1.2rem auto;padding:52px 60px;border-radius:6px;box-shadow:0 22px 58px rgba(20,53,51,.18);border:1px solid #cbd5e1;font-family:"Times New Roman",serif!important;line-height:1.65;animation:up .6s both}
.a4-sheet,.a4-sheet *{color:#1a202c!important;font-family:"Times New Roman",serif!important}
.a4-logo{max-height:125px;width:auto;margin-bottom:10px}
.a4-header{text-align:center;border-bottom:2px solid #173F31;padding-bottom:16px;margin-bottom:22px}
.a4-dept{font-size:1.05rem;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#173F31!important}
.a4-header h1{font-size:1.6rem;color:#173F31!important;margin:4px 0 12px;font-weight:700}
.a4-student-grid{width:100%;border-collapse:collapse;margin-top:10px;font-size:.9rem;text-align:left}
.a4-student-grid td{border:1px solid #cbd5e1;padding:6px 10px}
.a4-student-grid td.lbl{background:#eef5f4!important;font-weight:700;color:#173F31!important;width:20%}
.a4-section-title{font-size:1.12rem;font-weight:700;color:#173F31!important;border-bottom:1px solid #e2e8f0;padding-bottom:4px;margin:22px 0 10px;text-transform:uppercase}
.a4-sub-title{font-weight:700;margin:14px 0 6px}
.a4-body p{margin:0 0 10px;text-align:justify;font-size:.98rem}
.a4-body ul,.a4-body ol{margin:6px 0 12px 24px;padding:0}
.a4-table{width:100%;border-collapse:collapse;margin:14px 0;font-size:.9rem;display:block;overflow-x:auto}
.a4-table th{background:#173F31!important;color:#fff!important;text-align:left;padding:8px 10px;border:1px solid #173F31}
.a4-table th *,.a4-table th{color:#fff!important}
.a4-table td{padding:7px 10px;border:1px solid #cbd5e1}
.a4-table tr:nth-child(even) td{background:#f8fafc!important}
.a4-figure{text-align:center;margin:18px 0;padding:10px;border:1px solid #e2e8f0}
.a4-figure img{max-width:100%;height:auto}
.a4-caption{font-size:.88rem;font-style:italic;margin-top:6px}
.a4-eq{background:#f8fafc!important;border-left:3px solid #173F31;padding:10px 14px;margin:10px 0;text-align:center;overflow-x:auto}
/* footer */
.ft{margin-top:3rem;border-radius:28px 28px 18px 18px;background:radial-gradient(circle at 85% 15%,rgba(198,246,31,.16),transparent 38%),linear-gradient(135deg,#112D24,#1A4A3D);padding:2.4rem 2.6rem 1.4rem}
.fg{display:grid;grid-template-columns:1.6fr 1fr 1fr;gap:2rem;padding-bottom:1.6rem;border-bottom:1px solid rgba(255,255,255,.15)}
.ft h5{color:#fff!important;font-family:'Plus Jakarta Sans';margin:0 0 .8rem;font-size:.9rem}
.ft p,.ft li,.ft small{color:#B9D8D3!important;font-size:.83rem;line-height:1.65}
.ft ul{list-style:none;padding:0;margin:0}.ft li{margin-bottom:.5rem;cursor:pointer;transition:.2s}.ft li:hover{color:var(--lime)!important;transform:translateX(4px)}
.ft .tags span{display:inline-block;margin:4px 6px 0 0;font-size:.7rem;font-weight:700;padding:4px 10px;border-radius:999px;border:1px solid rgba(255,255,255,.2);color:var(--lime)!important}
.fb{padding-top:1.1rem;text-align:center}
/* responsive */
@media(max-width:960px){.grid{grid-template-columns:1fr}.fg{grid-template-columns:1fr 1fr}.navlinks,.art{display:none}.hero{padding:2rem 1.5rem;border-radius:22px 22px 46px 22px}.rail{flex-wrap:wrap}}
@media(max-width:640px){.block-container{padding:2.6rem .8rem 2rem!important}.pill{display:none}.nav{padding:.7rem 1rem}.rail{flex-direction:column;align-items:flex-start}.con{display:none}
.fg{grid-template-columns:1fr}.ft{padding:1.6rem 1.2rem}.a4-sheet{padding:22px 16px!important}.a4-student-grid{font-size:.76rem}.stats{gap:18px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}.rv{opacity:1;transform:none}}
</style>
"""

_HTML = """
<div id="sp"></div>
<div class="ticker"><div>
<span>Formula-Grounded AI</span><span>Automated Graphs</span><span>A4 PDF &amp; DOCX Export</span><span>Oral Viva Examiner</span>
<span>Formula-Grounded AI</span><span>Automated Graphs</span><span>A4 PDF &amp; DOCX Export</span><span>Oral Viva Examiner</span>
</div></div>
<nav id="top-hero" class="nav">
  <div class="brand" data-nav-target="top-hero"><div class="badge">🧪</div><span>Lab Report Generator</span></div>
  <span class="pill"><span class="dot"></span> Academic Engine Ready</span>
  <button type="button" class="cta" data-nav-target="sec-experiment" data-nav-tab="0">Start Report →</button>
</nav>
<div class="hero">
  <div class="kick"><i></i> INSTITUTIONAL ACADEMIC DOCUMENTATION PLATFORM</div>
  <div class="hl">
    <div>
      <h1>Lab Reports,<br><em>Engineered for Precision.</em></h1>
      <p>Turn raw experimental readings into publication-grade, department-aligned reports with formula-grounded calculations, automated plots and an AI oral examiner.</p>
      <div class="stats">
        <div><b data-count="15" data-suf="+">0</b><small>Report Sections</small></div>
        <div><b data-count="100" data-suf="%">0</b><small>Your Formulas Only</small></div>
        <div><b>PDF + DOCX</b><small>Instant A4 Export</small></div>
      </div>
    </div>
    <div class="art" aria-hidden="true">
      <div class="orb"></div><div class="orb b"></div>
      <div class="card"><div class="l" style="width:40%"></div><div class="l"></div><div class="l" style="width:60%"></div><div class="ch"><i></i><i></i><i></i><i></i><i></i></div></div>
      <div class="spk" style="right:6px;top:14px">✦</div><div class="spk" style="left:4px;bottom:16px;animation-delay:1.3s">✧</div>
    </div>
  </div>
</div>
<section id="capabilities">
  <div class="wh rv"><h2 class="ttl">Built for Engineering Rigor</h2><div>Click a pillar to jump to its module</div></div>
  <div class="grid">
    <div class="why rv" data-nav-target="sec-formulas" data-nav-tab="0"><div class="ico">📐</div><h4>Strict Formula Governance</h4>
      <p>Every calculation uses only your declared LaTeX equations, with no invented constants.</p><b>Go to Formulas →</b></div>
    <div class="why rv" data-nav-target="sec-readings" data-nav-tab="0"><div class="ico">📊</div><h4>Automated Data &amp; Plots</h4>
      <p>Upload CSV or Excel logs to get statistics, efficiency metrics and embedded figures.</p><b>Go to Readings →</b></div>
    <div class="why rv" data-nav-target="sec-viva" data-nav-tab="1"><div class="ico">🎓</div><h4>Typeset &amp; Viva Ready</h4>
      <p>Export Times New Roman A4 files and rehearse with a department-specific AI examiner.</p><b>Start Viva →</b></div>
  </div>
</section>
<div id="workflow" class="rail rv">
  <div class="stp" data-nav-target="sec-experiment" data-nav-tab="0"><span>01</span><b>Define</b><small>Experiment &amp; method</small></div><div class="con"></div>
  <div class="stp" data-nav-target="sec-readings" data-nav-tab="0"><span>02</span><b>Analyze</b><small>Readings &amp; data</small></div><div class="con"></div>
  <div class="stp" data-nav-target="sec-generate" data-nav-tab="0"><span>03</span><b>Generate</b><small>A4 report &amp; files</small></div>
</div>
"""

_FOOTER = """
<footer id="institutional-footer" class="ft">
 <div class="fg">
  <div><h5>🧪 Lab Report Generator</h5><p>Institutional documentation and oral assessment for engineering laboratories.</p>
   <div class="tags"><span>A4 Print</span><span>LaTeX Engine</span><span>PDF + DOCX</span></div></div>
  <div><h5>Modules</h5><ul>
   <li data-nav-target="sec-experiment" data-nav-tab="0">Report Builder →</li>
   <li data-nav-target="sec-formulas" data-nav-tab="0">Formula Modeling →</li>
   <li data-nav-target="sec-readings" data-nav-tab="0">Readings &amp; Graphs →</li>
   <li data-nav-target="sec-viva" data-nav-tab="1">Viva Examiner →</li></ul></div>
  <div><h5>Quick Links</h5><ul>
   <li data-nav-target="sec-generate" data-nav-tab="0">Generate Report →</li>
   <li data-nav-target="top-hero">Back to Top ↑</li></ul></div>
 </div>
 <div class="fb"><small>© 2026 Lab Report Generator. All rights reserved.</small></div>
</footer>
"""

_JS = """
<script>
(function(){
const d=window.parent.document;
function go(id,t){
  if(t!==null&&t!==''){const tabs=d.querySelectorAll('[data-baseweb="tab"]');if(tabs[+t])tabs[+t].click();}
  setTimeout(()=>{const e=d.getElementById(id);if(e)e.scrollIntoView({behavior:'smooth',block:'start'});},100);
}
const io=new IntersectionObserver(es=>es.forEach(e=>{
  if(!e.isIntersecting)return;e.target.classList.add('in');
  const c=e.target.querySelectorAll('[data-count]');
  c.forEach(n=>{if(n.dataset.done)return;n.dataset.done=1;const T=+n.dataset.count,s=n.dataset.suf||'';let v=0;
    const t=setInterval(()=>{v+=Math.ceil(T/40);if(v>=T){v=T;clearInterval(t);}n.textContent=v+s;},30);});
  io.unobserve(e.target);}),{threshold:.15});
function bind(){
  d.querySelectorAll('[data-nav-target]').forEach(el=>{
    if(el.dataset.b)return;el.dataset.b=1;
    el.addEventListener('click',ev=>{ev.preventDefault();go(el.dataset.navTarget,el.dataset.navTab??null);});});
  d.querySelectorAll('.rv,.hero').forEach(el=>{if(el.dataset.o)return;el.dataset.o=1;io.observe(el);});
  d.querySelectorAll('.why').forEach(el=>{if(el.dataset.t)return;el.dataset.t=1;
    el.addEventListener('mousemove',e=>{const r=el.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
      el.style.transform='perspective(700px) rotateX('+(-y*7)+'deg) rotateY('+(x*7)+'deg) translateY(-5px)';});
    el.addEventListener('mouseleave',()=>el.style.transform='');});
}
bind();new MutationObserver(bind).observe(d.body,{childList:true,subtree:true});
const sc=d.querySelector('[data-testid="stMain"]')||d.querySelector('section.main')||window.parent;
(sc===window.parent?window.parent:sc).addEventListener('scroll',()=>{
  const el=sc===window.parent?d.documentElement:sc,bar=d.getElementById('sp');
  if(bar)bar.style.width=(el.scrollTop/Math.max(1,el.scrollHeight-el.clientHeight)*100)+'%';},{passive:true});
})();
</script>
"""


def apply_theme(theme: str) -> None:
    """Inject CSS and render navbar, hero, pillars and workflow rail."""
    dark = theme == "Dark"
    tok = {
        "__BG__": "#091512" if dark else "#FBF7EE",
        "__GLASS__": "rgba(18,43,36,.84)" if dark else "rgba(255,253,248,.92)",
        "__SIDE__": "rgba(12,31,26,.96)" if dark else "rgba(244,238,225,.96)",
        "__INP__": "#132B24" if dark else "#FFFDF9",
        "__BD__": "rgba(180,225,210,.24)" if dark else "rgba(23,63,49,.16)",
        "__TX__": "#F2FBF8" if dark else "#12302A",
        "__MU__": "#A7CEC3" if dark else "#566F68",
        "__PH__": "#89B4A8" if dark else "#788E87",
        "__POP__": "#112822" if dark else "#FFFDF8",
        "__SH__": "0 14px 36px rgba(0,0,0,.42)" if dark else "0 12px 32px rgba(92,76,42,.08)",
    }
    css = _CSS
    for k, v in tok.items():
        css = css.replace(k, v)
    st.markdown(css + _HTML, unsafe_allow_html=True)


def render_footer() -> None:
    """Footer plus the JS bridge (navigation, reveal, counters, tilt, scroll bar)."""
    st.markdown(_FOOTER, unsafe_allow_html=True)
    components.html(_JS, height=0, width=0)