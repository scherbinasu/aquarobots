import socket
import threading
import time
import traceback

import cv2
from flask import Flask, Response, render_template_string, request
from werkzeug.serving import make_server


HTML_TEMPLATE = r'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#02040b">
<title>{{ page_title }}</title>
<style>
:root{
  --bg:#02040b;
  --panel:rgba(5,14,30,.88);
  --panel-2:rgba(7,20,40,.76);
  --cyan:#74f4ff;
  --cyan-2:#38d8ff;
  --blue:#2f7cff;
  --violet:#9a6bff;
  --pink:#ff5fb2;
  --warm:#ffe28a;
  --text:#e8f8ff;
  --muted:#86a8cf;
  --dim:#4f6f95;
  --line:rgba(116,244,255,.2);
  --line-strong:rgba(116,244,255,.52);
  --mono:"Consolas","SFMono-Regular","Menlo",ui-monospace,monospace;
  --disp:"Bahnschrift","Segoe UI Variable Display","Segoe UI",system-ui,-apple-system,sans-serif;
  --hand:"Segoe Print","Bradley Hand","Comic Sans MS",cursive;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{
  margin:0;min-height:100vh;color:var(--text);overflow-x:hidden;
  font-family:var(--disp);
  background:
    radial-gradient(1200px 820px at 82% -12%,rgba(47,124,255,.3),transparent 62%),
    radial-gradient(900px 720px at -8% 18%,rgba(154,107,255,.2),transparent 58%),
    radial-gradient(1000px 700px at 52% 118%,rgba(0,180,255,.13),transparent 64%),
    linear-gradient(180deg,#02040b 0%,#040a17 44%,#02050d 100%);
  background-attachment:fixed;
}
::selection{background:rgba(255,95,178,.32);color:#fff}
::-webkit-scrollbar{width:11px;height:11px}
::-webkit-scrollbar-track{background:#02040b}
::-webkit-scrollbar-thumb{
  background:linear-gradient(180deg,rgba(116,244,255,.55),rgba(154,107,255,.4));
  border:3px solid #02040b;border-radius:999px;
}
::-webkit-scrollbar-thumb:hover{background:linear-gradient(180deg,rgba(116,244,255,.85),rgba(255,95,178,.55))}
a{color:var(--cyan)}

.bg-shrine{position:fixed;top:0;right:0;bottom:0;left:0;z-index:0;pointer-events:none;overflow:hidden;isolation:isolate}
.bg-shrine img{
  position:absolute;display:block;width:min(58vw,900px);height:auto;
  mix-blend-mode:screen;opacity:.2;
  filter:saturate(1.25) contrast(1.08) brightness(.95);
  -webkit-mask-image:radial-gradient(ellipse at 50% 50%,#000 24%,transparent 72%);
  mask-image:radial-gradient(ellipse at 50% 50%,#000 24%,transparent 72%);
}
.bg-a{right:-9vw;top:90px;transform:rotate(-2deg)}
.bg-b{left:-14vw;bottom:-16vh;width:min(46vw,700px);opacity:.11;transform:rotate(4deg)}
.bg-face{
  position:fixed;left:36%;bottom:-16vh;z-index:1;width:min(42vw,620px);opacity:.07;
  mix-blend-mode:screen;pointer-events:none;
  -webkit-mask-image:radial-gradient(ellipse at 50% 50%,#000 20%,transparent 70%);
  mask-image:radial-gradient(ellipse at 50% 50%,#000 20%,transparent 70%);
  filter:saturate(1.3) contrast(1.1);
}
.bg-grid{
  position:fixed;top:0;right:0;bottom:0;left:0;z-index:0;pointer-events:none;
  background-image:
    linear-gradient(rgba(100,190,255,.055) 1px,transparent 1px),
    linear-gradient(90deg,rgba(100,190,255,.055) 1px,transparent 1px);
  background-size:54px 54px;
  -webkit-mask-image:radial-gradient(ellipse 90% 78% at 50% 26%,#000 14%,transparent 82%);
  mask-image:radial-gradient(ellipse 90% 78% at 50% 26%,#000 14%,transparent 82%);
  animation:grid-drift 34s linear infinite;
}
.bg-vignette{
  position:fixed;top:0;right:0;bottom:0;left:0;z-index:1;pointer-events:none;
  background:radial-gradient(ellipse at 50% 42%,transparent 34%,rgba(1,3,9,.7) 100%);
}
.cursor-glow{
  position:fixed;left:0;top:0;z-index:1;width:640px;height:640px;margin:-320px 0 0 -320px;
  border-radius:50%;pointer-events:none;opacity:.5;
  background:radial-gradient(circle,rgba(56,216,255,.13),rgba(154,107,255,.06) 42%,transparent 68%);
  transition:opacity .4s;
}
.fx{position:fixed;top:0;right:0;bottom:0;left:0;z-index:1;pointer-events:none;overflow:hidden}
.orb{position:absolute;border-radius:50%;filter:blur(90px);opacity:.28}
.o1{width:460px;height:460px;left:-160px;top:-180px;background:radial-gradient(circle,#1768ff,transparent 70%)}
.o2{width:520px;height:520px;right:-160px;top:14%;background:radial-gradient(circle,#8b3cff,transparent 70%);opacity:.18}
.o3{width:600px;height:600px;left:32%;bottom:-330px;background:radial-gradient(circle,#00c2ff,transparent 70%);opacity:.12}
.ring{position:absolute;border-radius:50%;border:1px solid rgba(116,244,255,.12);box-shadow:0 0 70px rgba(50,150,255,.1)}
.r1{width:620px;height:620px;right:-220px;bottom:-240px;border-style:dashed;animation:spin 70s linear infinite}
.r2{width:420px;height:420px;right:-120px;bottom:-140px}
.r3{width:300px;height:300px;left:-140px;top:44%;border-style:dashed;opacity:.6;animation:spin 55s linear infinite reverse}
.mote{position:absolute;width:3px;height:3px;border-radius:50%;background:#9ff7ff;box-shadow:0 0 10px #4fe3ff;opacity:.7;animation:mote 15s ease-in-out infinite}
.m1{left:10%;top:22%}
.m2{left:27%;top:66%;animation-delay:-4s;width:2px;height:2px}
.m3{left:52%;top:16%;animation-delay:-7s;width:4px;height:4px;opacity:.5}
.m4{left:73%;top:40%;animation-delay:-10s}
.m5{left:90%;top:74%;animation-delay:-5s;width:2px;height:2px}
.m6{left:39%;top:88%;animation-delay:-12s;opacity:.4}
.spark{position:absolute;color:var(--cyan);font:10px var(--mono);opacity:.4;animation:twinkle 6s ease-in-out infinite}
.s1{left:6%;top:38%}
.s2{right:8%;top:58%;animation-delay:-2.4s;color:var(--pink)}
.s3{left:46%;top:8%;animation-delay:-4s;font-size:8px}
.s4{right:22%;bottom:12%;animation-delay:-1.2s}
.fh{position:absolute;color:var(--pink);opacity:.42;font-size:11px;animation:float-heart 9s ease-in-out infinite}
.fh1{left:14%;bottom:16%;animation-delay:-1s}
.fh2{right:18%;top:30%;animation-delay:-4s;font-size:14px}
.fh3{left:61%;top:72%;animation-delay:-6s;font-size:9px}

header{
  position:sticky;top:0;z-index:50;
  background:linear-gradient(180deg,rgba(2,6,14,.97),rgba(3,10,22,.83));
  -webkit-backdrop-filter:blur(18px) saturate(150%);
  backdrop-filter:blur(18px) saturate(150%);
  border-bottom:1px solid rgba(116,244,255,.18);
  box-shadow:0 26px 60px -42px rgba(0,120,255,.9),inset 0 1px 0 rgba(255,255,255,.04);
}
header::after{
  content:"";position:absolute;left:0;right:0;bottom:-1px;height:1px;
  background:linear-gradient(90deg,transparent,rgba(116,244,255,.75),rgba(255,95,178,.32),transparent);
}
.header-inner{
  max-width:1680px;margin:0 auto;padding:12px 30px;
  display:flex;align-items:center;justify-content:space-between;gap:18px;
}
.brand{display:flex;align-items:center;gap:15px;min-width:0}
.sigil{
  position:relative;width:60px;height:60px;flex:0 0 auto;border-radius:50%;padding:3px;
  background:conic-gradient(from 210deg,var(--cyan),var(--violet),var(--pink),var(--cyan));
  box-shadow:0 0 28px rgba(56,216,255,.42),inset 0 0 18px rgba(0,120,255,.3);
}
.sigil::before{
  content:"";position:absolute;top:-7px;right:-7px;bottom:-7px;left:-7px;border-radius:50%;
  border:1px dashed rgba(116,244,255,.5);animation:spin 20s linear infinite;
}
.sigil img{
  width:100%;height:100%;border-radius:50%;object-fit:cover;object-position:50% 18%;
  display:block;border:1px solid rgba(210,250,255,.7);
  filter:saturate(1.18) contrast(1.05);
}
.sigil .onlive{
  position:absolute;right:0;bottom:2px;width:12px;height:12px;border-radius:50%;
  background:#39ffd0;border:2px solid #041021;box-shadow:0 0 14px #39ffd0;animation:pulse 2s infinite;
}
.sigil-badge{
  position:absolute;left:-16px;bottom:-9px;z-index:3;
  font:800 7.5px/1 var(--mono);letter-spacing:.1em;color:#26000f;
  background:var(--pink);padding:3px 6px;border-radius:3px;transform:rotate(-11deg);
  box-shadow:0 0 16px rgba(255,95,178,.65),0 2px 0 rgba(0,0,0,.4);
}
.brand-text{min-width:0}
.brand h1{
  margin:0;font-size:25px;line-height:1.05;font-weight:800;letter-spacing:.26em;
  color:#f2fcff;white-space:nowrap;
  text-shadow:0 0 26px rgba(116,244,255,.45),0 0 60px rgba(47,124,255,.3);
}
.brand h1 em{
  font-style:normal;font-size:9.5px;font-weight:700;letter-spacing:.24em;
  color:var(--cyan);margin-left:9px;vertical-align:middle;opacity:.95;
  text-shadow:0 0 16px rgba(116,244,255,.7);
}
.brand p{
  margin:6px 0 0;font:9px var(--mono);letter-spacing:.16em;text-transform:uppercase;
  color:#7fa6d2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
}
.brand p b{color:#b9e8ff;font-weight:600}
.brand p .pink{color:var(--pink);text-shadow:0 0 12px rgba(255,95,178,.5)}
.toolbar{display:flex;align-items:center;gap:11px;flex-wrap:wrap;justify-content:flex-end}
.hud-status,.hud-clock{
  display:inline-flex;align-items:center;gap:8px;
  font:10px var(--mono);letter-spacing:.1em;text-transform:uppercase;
  color:#97dcff;background:rgba(8,24,48,.62);
  border:1px solid rgba(116,244,255,.24);padding:9px 11px;border-radius:9px;
  box-shadow:inset 0 0 20px rgba(20,90,180,.18);
  white-space:nowrap;
}
.hud-status .pulse{
  width:6px;height:6px;border-radius:50%;background:#39ffd0;
  box-shadow:0 0 10px #39ffd0;animation:pulse 2s infinite;
}
.hud-status b{color:#d8fbff;font-weight:700}
.hud-clock{color:#b9d6f2;min-width:86px;justify-content:center;font-variant-numeric:tabular-nums}
.preset-group{display:flex;align-items:center;gap:9px;min-width:0}
.field-label{
  font:9px var(--mono);font-weight:700;letter-spacing:.2em;text-transform:uppercase;color:#7fa6d2;
}
.select-wrap{position:relative;min-width:0}
.select-wrap::after{
  content:"";position:absolute;right:14px;top:50%;width:6px;height:6px;
  border-right:1.5px solid var(--cyan);border-bottom:1.5px solid var(--cyan);
  transform:translateY(-70%) rotate(45deg);pointer-events:none;
  filter:drop-shadow(0 0 5px rgba(116,244,255,.8));
}
select{
  appearance:none;-webkit-appearance:none;
  min-width:172px;max-width:230px;padding:10px 36px 10px 13px;border-radius:10px;
  border:1px solid rgba(116,244,255,.34);background:rgba(5,16,34,.94);
  font:12px var(--mono);font-weight:600;letter-spacing:.03em;color:#e4f8ff;cursor:pointer;
  box-shadow:inset 0 0 24px rgba(20,120,255,.17),0 0 18px -9px rgba(116,244,255,.9);
  transition:border-color .18s,box-shadow .18s;
}
select:hover{border-color:rgba(116,244,255,.66);box-shadow:inset 0 0 24px rgba(20,120,255,.24),0 0 22px -7px rgba(116,244,255,.95)}
select:focus{outline:none;border-color:var(--cyan);box-shadow:inset 0 0 24px rgba(20,120,255,.22),0 0 0 3px rgba(116,244,255,.13)}
select option{background:#061428;color:#e4f8ff}
button.save{
  position:relative;display:inline-flex;align-items:center;gap:9px;flex:0 0 auto;
  border:1px solid rgba(190,248,255,.62);border-radius:10px;padding:11px 18px;
  background:linear-gradient(135deg,#1f6dff,#38d8ff);
  color:#02101f;font:800 11px/1 var(--mono);letter-spacing:.11em;text-transform:uppercase;
  cursor:pointer;overflow:hidden;
  clip-path:polygon(10px 0,100% 0,100% calc(100% - 10px),calc(100% - 10px) 100%,0 100%,0 10px);
  box-shadow:0 0 26px rgba(56,216,255,.5),inset 0 1px 0 rgba(255,255,255,.55);
  transition:transform .16s,box-shadow .16s,filter .16s,background .2s;
}
button.save::after{
  content:"";position:absolute;top:0;bottom:0;left:-60%;width:42%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.55),transparent);
  transform:skewX(-18deg);transition:left .45s;
}
button.save:hover::after{left:128%}
button.save svg{width:15px;height:15px;flex:0 0 auto;position:relative;z-index:1}
button.save .save-text{position:relative;z-index:1}
button.save:hover{transform:translateY(-1px);filter:brightness(1.07);box-shadow:0 0 34px rgba(56,216,255,.75),inset 0 1px 0 rgba(255,255,255,.55)}
button.save:active{transform:translateY(0) scale(.985)}
button.save:focus-visible{outline:2px solid #fff;outline-offset:3px}
button.save.ok{background:linear-gradient(135deg,#1ecfa0,#4fffe0);box-shadow:0 0 30px rgba(50,255,210,.6)}
button.save.err{background:linear-gradient(135deg,#ff4d88,#ff8fbd);box-shadow:0 0 30px rgba(255,70,130,.62)}

.ticker{
  position:relative;z-index:45;overflow:hidden;white-space:nowrap;
  border-bottom:1px solid rgba(116,244,255,.14);
  -webkit-mask-image:linear-gradient(90deg,transparent 0,#000 3.5%,#000 96.5%,transparent 100%);
  mask-image:linear-gradient(90deg,transparent 0,#000 3.5%,#000 96.5%,transparent 100%);
  background:
    linear-gradient(90deg,rgba(255,95,178,.06),transparent 18%,transparent 82%,rgba(116,244,255,.06)),
    rgba(3,9,19,.82);
  box-shadow:inset 0 -18px 30px -26px rgba(56,216,255,.8);
}
.ticker-track{display:flex;width:max-content;animation:ticker 42s linear infinite}
.ticker:hover .ticker-track{animation-play-state:paused}
.ticker-group{display:flex;align-items:center}
.ticker span{
  display:inline-flex;align-items:center;gap:10px;padding:9px 0;
  font:8.5px var(--mono);font-weight:600;letter-spacing:.22em;text-transform:uppercase;color:#8fc7ef;
}
.ticker i{font-style:normal;color:var(--pink);margin:0 18px;text-shadow:0 0 10px rgba(255,95,178,.7)}
.ticker b{color:var(--cyan);font-weight:700}

main{
  position:relative;z-index:3;
  max-width:1680px;margin:0 auto;padding:26px 30px 0;
  display:grid;grid-template-columns:minmax(0,1fr) 404px;gap:24px;align-items:start;
}
.stage{position:relative;min-width:0}
.stage-ghost{
  position:absolute;top:-46px;right:-2px;z-index:0;pointer-events:none;
  font:800 190px/.8 var(--disp);letter-spacing:-.08em;color:transparent;
  -webkit-text-stroke:1px rgba(116,244,255,.09);
  text-shadow:0 0 90px rgba(56,216,255,.14);
}
.stage-head{
  position:relative;z-index:2;display:flex;align-items:center;justify-content:space-between;
  gap:14px;margin:0 2px 14px;padding:0 2px;
}
.stage-title{display:flex;align-items:center;gap:10px;min-width:0}
.hex{
  width:30px;height:30px;display:grid;place-items:center;flex:0 0 auto;
  color:var(--cyan);font-size:13px;
  background:linear-gradient(160deg,rgba(56,216,255,.22),rgba(154,107,255,.12));
  border:1px solid rgba(116,244,255,.45);
  clip-path:polygon(50% 0,93% 25%,93% 75%,50% 100%,7% 75%,7% 25%);
  filter:drop-shadow(0 0 10px rgba(116,244,255,.45));
}
.stage-title h2{
  margin:0;font-size:13px;font-weight:800;letter-spacing:.25em;text-transform:uppercase;
  color:#d7f2ff;white-space:nowrap;text-shadow:0 0 22px rgba(116,244,255,.3);
}
.stage-sub{
  font:8.5px var(--mono);letter-spacing:.13em;text-transform:uppercase;color:#597a9f;
  padding-left:10px;border-left:1px solid rgba(116,244,255,.16);white-space:nowrap;
}
.stage-tools{display:flex;align-items:center;gap:10px;flex:0 0 auto}
.obs-chip{
  font:800 8px var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--pink);
  border:1px solid rgba(255,95,178,.42);background:rgba(255,95,178,.08);
  padding:5px 8px;border-radius:4px;transform:rotate(-3deg);
  box-shadow:0 0 18px -8px rgba(255,95,178,.9);
}
.live{
  display:inline-flex;align-items:center;gap:7px;flex:0 0 auto;
  font:9.5px var(--mono);font-weight:700;letter-spacing:.12em;text-transform:uppercase;
  color:#5fffe0;background:rgba(20,120,100,.14);
  border:1px solid rgba(57,255,208,.32);padding:6px 10px;border-radius:6px;
  box-shadow:0 0 20px -9px rgba(57,255,208,.95);
}
.live i{width:6px;height:6px;border-radius:50%;background:#39ffd0;box-shadow:0 0 9px #39ffd0;animation:pulse 2s infinite}
.live b{font-weight:800;color:#c8fff4}

.video-grid{position:relative;z-index:2;display:grid;grid-template-columns:1fr 1fr;gap:18px}
#windows:empty::before{
  content:"НЕТ СИГНАЛА  //  ОЖИДАНИЕ КАДРОВ";
  grid-column:1/-1;display:grid;place-items:center;min-height:280px;
  border:1px dashed rgba(116,244,255,.26);border-radius:16px;
  color:#6f9ac4;font:11px var(--mono);letter-spacing:.18em;text-transform:uppercase;
  background:rgba(6,20,40,.35);
}

.window{
  position:relative;border-radius:16px;overflow:hidden;
  background:linear-gradient(180deg,rgba(7,22,46,.95),rgba(3,10,22,.97));
  border:1px solid rgba(80,180,255,.28);
  box-shadow:0 0 0 1px rgba(0,0,0,.5),0 30px 54px -32px rgba(0,0,0,.98),0 0 38px -22px rgba(48,160,255,.8);
  transition:border-color .22s,box-shadow .22s;
}
.window:hover{
  border-color:rgba(116,244,255,.62);
  box-shadow:0 0 0 1px rgba(116,244,255,.14),0 34px 60px -32px #000,0 0 52px -15px rgba(48,190,255,.65);
}
.win-head{
  display:flex;align-items:center;justify-content:space-between;gap:12px;
  padding:10px 14px;border-bottom:1px solid rgba(80,180,255,.16);
  background:linear-gradient(180deg,rgba(11,30,58,.94),rgba(6,18,38,.72));
  border-radius:15px 15px 0 0;
}
.win-name{display:flex;align-items:center;gap:9px;min-width:0}
.win-name .nm{
  font:10.5px var(--mono);font-weight:700;letter-spacing:.13em;text-transform:uppercase;
  color:#b7e2fb;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
}
.dot{
  width:7px;height:7px;flex:0 0 auto;border-radius:50%;background:#39ffd0;
  box-shadow:0 0 0 3px rgba(57,255,208,.12),0 0 9px #39ffd0;animation:pulse 2s infinite;
}
.win-meta{display:flex;align-items:center;gap:11px;flex:0 0 auto}
.sig{display:flex;align-items:flex-end;gap:2px;height:11px}
.sig i{width:2px;border-radius:1px;background:#6cf0ff;box-shadow:0 0 6px rgba(108,240,255,.85)}
.sig i:nth-child(1){height:4px;opacity:.55}
.sig i:nth-child(2){height:7px;opacity:.75}
.sig i:nth-child(3){height:10px}
.tag{
  font:8.5px var(--mono);font-weight:700;letter-spacing:.13em;
  color:#7fdcff;background:rgba(20,90,160,.18);border:1px solid rgba(116,244,255,.27);
  padding:3px 7px;border-radius:4px;
}
.frame{position:relative;background:#02060e;line-height:0;overflow:hidden;border-radius:0 0 15px 15px}
.frame img{display:block;width:100%;height:auto;min-height:130px;object-fit:contain}
.cnr{
  position:absolute;width:15px;height:15px;z-index:4;pointer-events:none;
  border-color:rgba(116,244,255,.85);filter:drop-shadow(0 0 4px rgba(116,244,255,.65));
}
.cnr.tl{top:6px;left:6px;border-top:1px solid;border-left:1px solid;border-top-left-radius:4px}
.cnr.tr{top:6px;right:6px;border-top:1px solid;border-right:1px solid;border-top-right-radius:4px}
.cnr.bl{bottom:6px;left:6px;border-bottom:1px solid;border-left:1px solid;border-bottom-left-radius:4px}
.cnr.br{bottom:6px;right:6px;border-bottom:1px solid;border-right:1px solid;border-bottom-right-radius:4px}

.stage-foot{
  position:relative;z-index:2;display:flex;align-items:center;gap:16px;flex-wrap:wrap;
  margin-top:16px;padding:11px 15px;border-radius:14px;
  border:1px solid rgba(116,244,255,.18);
  background:linear-gradient(135deg,rgba(8,24,48,.72),rgba(4,12,26,.8));
  box-shadow:inset 0 0 30px -22px rgba(56,216,255,.8);
}
.pulse-wrap{flex:1 1 240px;min-width:190px}
.pulse-top{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:5px}
.pulse-top span{font:8px var(--mono);letter-spacing:.18em;text-transform:uppercase;color:#6f95bc}
.pulse-top b{font:8px var(--mono);letter-spacing:.16em;color:#5fffe0}
.ecg{display:block;width:100%;height:34px;overflow:visible}
.ecg-grid{stroke:rgba(116,244,255,.12);stroke-width:1;fill:none}
.ecg-line{
  fill:none;stroke:var(--cyan);stroke-width:2;stroke-linecap:round;stroke-linejoin:round;
  filter:drop-shadow(0 0 5px rgba(116,244,255,.8));
  stroke-dasharray:110 490;animation:ecg 3.4s linear infinite;
}
.fan-badges{display:flex;align-items:center;gap:10px;flex:0 0 auto}
.fan-badge{position:relative;width:40px;height:40px;flex:0 0 auto;border-radius:50%;padding:2px;
  background:linear-gradient(160deg,rgba(116,244,255,.7),rgba(255,95,178,.4));
  box-shadow:0 0 18px rgba(56,216,255,.32);transform:rotate(-6deg)}
.fan-badge:nth-child(2){transform:rotate(5deg)}
.fan-badge:nth-child(3){transform:rotate(-3deg)}
.fan-badge img{width:100%;height:100%;border-radius:50%;object-fit:cover;object-position:50% 18%;display:block;border:1px solid rgba(230,253,255,.8)}
.fan-badge b{
  position:absolute;right:-5px;bottom:-5px;font:800 7px var(--mono);letter-spacing:.06em;
  color:#04202a;background:var(--cyan);padding:2px 4px;border-radius:3px;transform:rotate(4deg);
  box-shadow:0 0 10px rgba(116,244,255,.7);
}
.note{
  flex:0 1 auto;max-width:210px;transform:rotate(2.4deg);
  padding:11px 14px 12px;border-radius:3px;
  font:11px/1.5 var(--hand);color:#ffeab0;
  background:
    linear-gradient(180deg,rgba(255,226,138,.14),rgba(255,226,138,.07)),
    rgba(20,16,6,.55);
  border:1px solid rgba(255,226,138,.32);
  box-shadow:0 10px 26px -18px #000,0 0 22px -14px rgba(255,226,138,.6);
}
.note::before{
  content:"";position:absolute;top:-8px;left:50%;width:58px;height:16px;margin-left:-29px;
  background:rgba(255,226,138,.16);border-left:1px dashed rgba(255,226,138,.35);border-right:1px dashed rgba(255,226,138,.35);
  transform:rotate(-4deg);
}
.note b{display:block;font:800 7px var(--mono);letter-spacing:.16em;color:#ffd77a;margin-bottom:4px;text-transform:uppercase}

.controls{
  position:sticky;top:100px;align-self:start;z-index:4;
  border-radius:18px;overflow:hidden;
  background:linear-gradient(180deg,rgba(7,22,46,.96),rgba(3,10,22,.98));
  border:1px solid rgba(116,220,255,.3);
  box-shadow:0 0 0 1px rgba(0,0,0,.55),0 38px 70px -36px #000,0 0 64px -28px rgba(50,170,255,.95);
}
.controls::before{
  content:"";position:absolute;top:0;left:0;right:0;height:2px;z-index:8;
  background:linear-gradient(90deg,transparent,var(--cyan),var(--pink),var(--violet),transparent);
  opacity:.85;
}
.controls .cnr{width:17px;height:17px;z-index:7;border-color:rgba(116,244,255,.9)}
.controls .cnr.tl{top:8px;left:8px}
.controls .cnr.tr{top:8px;right:8px}
.controls .cnr.bl{bottom:8px;left:8px}
.controls .cnr.br{bottom:8px;right:8px}

.operator{position:relative;height:292px;overflow:hidden;border-bottom:1px solid rgba(116,244,255,.24);background:#041020}
.op-art{
  display:block;width:100%;height:100%;object-fit:cover;object-position:50% 30%;
  transform:translate3d(calc(var(--px,0) * 12px),calc(var(--py,0) * 10px),0) scale(1.045);
  filter:saturate(1.2) brightness(.94) contrast(1.03);
  transition:filter .3s;will-change:transform;
}
.operator:hover .op-art{filter:saturate(1.3) brightness(.99) contrast(1.05)}
.op-veil{
  position:absolute;top:0;right:0;bottom:0;left:0;z-index:1;pointer-events:none;
  background:
    linear-gradient(180deg,rgba(3,10,24,.5) 0%,rgba(3,10,24,.02) 30%,rgba(3,10,24,.1) 55%,rgba(3,10,24,.94) 100%),
    radial-gradient(ellipse at 62% 30%,transparent 20%,rgba(2,8,18,.38) 78%),
    repeating-linear-gradient(180deg,rgba(0,0,0,.14) 0 1px,transparent 1px 3px);
}
.op-top{position:absolute;top:12px;left:13px;right:13px;z-index:4;display:flex;align-items:center;justify-content:space-between;gap:10px}
.op-chip{
  font:800 8px var(--mono);letter-spacing:.16em;color:#021320;
  background:var(--cyan);padding:4px 8px;border-radius:3px;
  box-shadow:0 0 18px rgba(116,244,255,.7);
}
.op-code{
  font:8.5px var(--mono);letter-spacing:.14em;color:#b7ecff;
  border:1px solid rgba(116,244,255,.44);background:rgba(3,14,28,.62);
  padding:4px 7px;border-radius:3px;backdrop-filter:blur(4px);
}
.op-vert{
  position:absolute;left:6px;top:64px;z-index:4;writing-mode:vertical-rl;
  font:700 7px var(--mono);letter-spacing:.3em;color:rgba(205,245,255,.42);
  text-transform:uppercase;pointer-events:none;
}
.op-bubble{
  position:absolute;left:14px;bottom:82px;z-index:5;max-width:196px;
  padding:8px 11px;border-radius:10px 10px 10px 3px;
  font:11.5px/1.45 var(--disp);font-style:italic;color:#e9fbff;
  background:rgba(4,16,32,.78);border:1px solid rgba(116,244,255,.45);
  box-shadow:0 0 24px -10px rgba(116,244,255,.8);
  backdrop-filter:blur(6px);
}
.op-bubble::after{
  content:"";position:absolute;left:13px;bottom:-6px;width:10px;height:10px;
  background:rgba(4,16,32,.9);border-right:1px solid rgba(116,244,255,.45);border-bottom:1px solid rgba(116,244,255,.45);
  transform:rotate(45deg);
}
.op-stamp{
  position:absolute;right:12px;top:56px;z-index:5;width:70px;height:70px;border-radius:50%;
  display:grid;place-items:center;align-content:center;text-align:center;
  font:800 13px/1 var(--mono);letter-spacing:.04em;color:#fff0f8;
  border:1px dashed rgba(255,95,178,.75);background:rgba(255,95,178,.09);
  transform:rotate(9deg);box-shadow:0 0 22px -8px rgba(255,95,178,.9),inset 0 0 18px rgba(255,95,178,.12);
  backdrop-filter:blur(3px);
}
.op-stamp small{display:block;font:700 6.5px var(--mono);letter-spacing:.2em;color:#ffb8da;margin-top:3px}
.op-hearts{position:absolute;top:0;right:0;bottom:0;left:0;z-index:3;pointer-events:none;overflow:hidden}
.op-hearts span{position:absolute;color:var(--pink);opacity:0;text-shadow:0 0 10px rgba(255,95,178,.8);animation:rise 7.5s ease-in infinite}
.op-hearts span:nth-child(1){left:16%;bottom:18%;font-size:10px;animation-delay:0s}
.op-hearts span:nth-child(2){left:74%;bottom:12%;font-size:14px;animation-delay:2.4s}
.op-hearts span:nth-child(3){left:48%;bottom:8%;font-size:8px;animation-delay:4.8s}
.op-attention{
  position:absolute;top:48px;left:50%;z-index:6;transform:translate(-50%,-6px);
  font:800 7.5px var(--mono);letter-spacing:.14em;text-transform:uppercase;color:#2a0013;
  background:var(--pink);padding:4px 7px;border-radius:3px;white-space:nowrap;
  opacity:0;transition:opacity .25s,transform .25s;pointer-events:none;
  box-shadow:0 0 20px rgba(255,95,178,.75);
}
.op-attention.show{opacity:1;transform:translate(-50%,0)}
.op-bottom{position:absolute;left:14px;right:14px;bottom:11px;z-index:5}
.op-bottom strong{
  display:block;font-size:16px;font-weight:800;letter-spacing:.16em;color:#f4fcff;
  text-shadow:0 0 22px rgba(116,244,255,.6);
}
.sync-row{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:6px}
.sync-row span{font:7.5px var(--mono);letter-spacing:.16em;text-transform:uppercase;color:#9cc9e8}
.sync-row b{font:8px var(--mono);letter-spacing:.08em;color:#5fffe0}
.sync-bar{height:3px;margin-top:5px;border-radius:3px;background:rgba(70,110,160,.25);overflow:hidden}
.sync-bar i{
  display:block;height:100%;width:98.7%;border-radius:3px;
  background:linear-gradient(90deg,var(--blue),var(--cyan),var(--pink));
  box-shadow:0 0 10px rgba(116,244,255,.8);animation:sync-shimmer 4s ease-in-out infinite;
}

.controls-head{display:flex;align-items:center;gap:11px;padding:16px 18px 6px}
.ctl-glyph{
  width:29px;height:29px;flex:0 0 auto;display:grid;place-items:center;
  color:var(--cyan);font-size:16px;border:1px solid rgba(116,244,255,.32);
  background:rgba(20,80,150,.16);border-radius:8px;
  box-shadow:0 0 18px -6px rgba(116,244,255,.95);
}
.controls-head h2{margin:0;font-size:10.5px;font-weight:800;letter-spacing:.2em;text-transform:uppercase;color:#d5edff}
.controls-sub{margin:4px 0 0;font:8.5px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:#6084ab}
.ctl-face{
  margin-left:auto;width:32px;height:32px;flex:0 0 auto;border-radius:50%;padding:2px;
  background:linear-gradient(160deg,rgba(116,244,255,.7),rgba(255,95,178,.35));
  box-shadow:0 0 16px rgba(56,216,255,.3);transform:rotate(5deg);
}
.ctl-face img{width:100%;height:100%;border-radius:50%;object-fit:cover;object-position:50% 18%;display:block;border:1px solid rgba(230,253,255,.8)}

#trackbars-list{padding:12px 18px 0;counter-reset:slider}
#trackbars-list:empty::before{
  content:"КАНАЛЫ НЕ ОБНАРУЖЕНЫ  //  робот ещё не создал ползунки";
  display:block;padding:22px 14px;border:1px dashed rgba(116,244,255,.2);border-radius:8px;
  color:#6084ab;font:10px var(--mono);line-height:1.7;text-align:center;letter-spacing:.06em;
  text-transform:uppercase;background:rgba(6,20,40,.45);
}
.slider{position:relative;margin-bottom:15px;counter-increment:slider}
.slider:last-child{margin-bottom:2px}
.slider-header{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px}
.slider-header label{
  font-size:12px;font-weight:600;letter-spacing:.02em;color:#b3d3ef;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
}
.slider-header label::before{
  content:"0" counter(slider) " // ";
  font:8px var(--mono);letter-spacing:.12em;color:#52769c;margin-right:2px;
}
.value{
  flex:0 0 auto;min-width:44px;text-align:center;
  font:10.5px var(--mono);font-weight:700;color:var(--cyan);font-variant-numeric:tabular-nums;
  background:rgba(10,60,100,.34);border:1px solid rgba(116,244,255,.26);
  padding:3px 8px;border-radius:4px;box-shadow:0 0 16px -7px rgba(116,244,255,.9);
}
.rail{position:relative;padding:3px 0}
input[type=range]{
  --fill:50%;
  -webkit-appearance:none;appearance:none;
  display:block;width:100%;height:7px;border-radius:5px;outline:none;cursor:pointer;
  background:linear-gradient(90deg,#2f7cff 0%,#74f4ff var(--fill),rgba(70,110,160,.22) var(--fill),rgba(70,110,160,.22) 100%);
  box-shadow:inset 0 0 8px rgba(0,0,0,.55),0 0 12px -5px rgba(47,124,255,.9);
  transition:box-shadow .2s,filter .2s;
}
input[type=range]:hover{box-shadow:inset 0 0 8px rgba(0,0,0,.55),0 0 18px -4px rgba(116,244,255,.95);filter:brightness(1.08)}
input[type=range]:focus-visible{outline:2px solid rgba(255,255,255,.85);outline-offset:5px;border-radius:5px}
input[type=range]::-webkit-slider-thumb{
  -webkit-appearance:none;width:17px;height:17px;border-radius:50%;
  background:radial-gradient(circle at 34% 28%,#fff,#a9f8ff 46%,#2f7cff);
  border:1px solid rgba(225,253,255,.9);cursor:grab;
  box-shadow:0 0 14px rgba(116,244,255,.95),0 0 30px rgba(47,124,255,.55);
  transition:transform .12s,box-shadow .12s;
}
input[type=range]::-webkit-slider-thumb:hover{transform:scale(1.12);box-shadow:0 0 18px rgba(116,244,255,1),0 0 36px rgba(47,124,255,.65)}
input[type=range]:active::-webkit-slider-thumb{cursor:grabbing;transform:scale(.98)}
input[type=range]::-moz-range-thumb{
  width:15px;height:15px;border-radius:50%;
  background:radial-gradient(circle at 34% 28%,#fff,#a9f8ff 46%,#2f7cff);
  border:1px solid rgba(225,253,255,.9);cursor:grab;
  box-shadow:0 0 14px rgba(116,244,255,.95),0 0 30px rgba(47,124,255,.55);
}
input[type=range]::-moz-range-track{height:7px;border-radius:5px;background:transparent}
.range-meta{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:5px}
.range-meta span{font:7.5px var(--mono);letter-spacing:.12em;color:#4f7197;font-variant-numeric:tabular-nums}
.range-meta .ticks{letter-spacing:.3em;color:rgba(116,244,255,.22)}

.tip{
  position:relative;display:flex;align-items:flex-start;gap:10px;margin:16px 18px 0;
  padding:11px 12px;border-radius:9px;overflow:hidden;
  border:1px solid rgba(116,244,255,.18);
  background:linear-gradient(135deg,rgba(20,80,150,.16),rgba(8,20,40,.55));
}
.tip::after{
  content:"";position:absolute;right:-16px;bottom:-20px;width:78px;height:78px;
  background:url("/static/kitty_face.jpg") center 18%/cover no-repeat;border-radius:50%;
  opacity:.18;filter:saturate(1.2);pointer-events:none;
}
.tip-label{
  flex:0 0 auto;font:8.5px var(--mono);letter-spacing:.11em;color:var(--cyan);
  border-right:1px solid rgba(116,244,255,.28);padding-right:10px;padding-top:2px;
}
.tip p{position:relative;z-index:1;margin:0;font-size:10.5px;line-height:1.55;color:#94b6d7}

.shrine{padding:14px 18px 17px;margin-top:15px;border-top:1px solid rgba(116,244,255,.12);background:rgba(4,12,24,.4)}
.shrine-row{display:flex;align-items:center;justify-content:space-between;gap:10px}
.shrine-row span{font:8px var(--mono);letter-spacing:.16em;text-transform:uppercase;color:#7498bd}
.shrine-row b{font:800 8px var(--mono);letter-spacing:.14em;color:var(--pink);text-shadow:0 0 12px rgba(255,95,178,.6)}
.obs-bar{height:5px;margin-top:7px;border-radius:5px;background:rgba(70,110,160,.2);overflow:hidden}
.obs-bar i{
  display:block;height:100%;width:100%;
  background:repeating-linear-gradient(115deg,var(--blue) 0 8px,var(--cyan) 8px 16px,var(--pink) 16px 24px);
  background-size:200% 100%;box-shadow:0 0 14px rgba(116,244,255,.55);
  animation:obs 5s linear infinite;
}
.shrine-meta{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:9px}
.shrine-meta span{font:7.5px var(--mono);letter-spacing:.12em;text-transform:uppercase;color:#4f7197}
.shrine-meta b{color:#a9dcf7;font-weight:700}
.shrine-meta .hh{color:var(--pink)}

.hud-footer{
  position:relative;z-index:3;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;
  max-width:1680px;margin:10px auto 0;padding:14px 30px 30px;
  font:8.5px var(--mono);letter-spacing:.16em;text-transform:uppercase;color:#42648b;
  border-top:1px solid rgba(116,180,255,.1);
}
.hud-footer b{color:#7ea7cf;font-weight:600}
.hud-footer .foot-face{width:22px;height:22px;border-radius:50%;object-fit:cover;object-position:50% 18%;border:1px solid rgba(116,244,255,.45);vertical-align:middle;margin:0 4px}
.hud-footer .hh{color:var(--pink);text-shadow:0 0 10px rgba(255,95,178,.5)}

@keyframes pulse{
  0%,100%{box-shadow:0 0 0 0 rgba(57,255,208,.4)}
  55%{box-shadow:0 0 0 6px rgba(57,255,208,0)}
}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes grid-drift{to{background-position:54px 54px}}
@keyframes ticker{0%{transform:translate3d(0,0,0)}100%{transform:translate3d(-50%,0,0)}}
@keyframes ecg{0%{stroke-dashoffset:600}100%{stroke-dashoffset:0}}
@keyframes obs{to{background-position:200% 0}}
@keyframes sync-shimmer{0%,100%{filter:brightness(1)}50%{filter:brightness(1.35)}}
@keyframes rise{
  0%{opacity:0;transform:translate3d(0,20px,0) scale(.7)}
  18%{opacity:.75}
  70%{opacity:.35}
  100%{opacity:0;transform:translate3d(10px,-120px,0) scale(1.05)}
}
@keyframes mote{
  0%,100%{transform:translate3d(0,0,0);opacity:.25}
  40%{opacity:.85}
  50%{transform:translate3d(18px,-26px,0)}
  75%{opacity:.5}
}
@keyframes twinkle{0%,100%{opacity:.18;transform:scale(.85)}50%{opacity:.7;transform:scale(1.15)}}
@keyframes float-heart{0%,100%{transform:translate3d(0,0,0) rotate(-8deg);opacity:.22}50%{transform:translate3d(8px,-14px,0) rotate(8deg);opacity:.55}}

@media (max-width:1320px){
  .hud-status{display:none}
  .bg-shrine img{opacity:.16}
}
@media (max-width:1180px){
  main{grid-template-columns:1fr}
  .controls{position:relative;top:auto}
  .operator{height:320px}
  .stage-ghost{font-size:150px;top:-36px}
  .hud-clock{display:none}
  .bg-face{display:none}
}
@media (max-width:900px){
  .header-inner{padding:10px 18px}
  main{padding:20px 18px 0}
  .brand h1{font-size:21px;letter-spacing:.2em}
  .brand p{max-width:52vw}
  .stage-sub{display:none}
  .obs-chip{display:none}
  .op-stamp{width:62px;height:62px;font-size:11px}
}
@media (max-width:760px){
  header{position:sticky}
  .header-inner{flex-wrap:wrap;gap:11px;padding:11px 14px}
  .brand{width:100%}
  .sigil{width:50px;height:50px}
  .sigil-badge{left:-8px;bottom:-7px}
  .brand h1{font-size:19px;letter-spacing:.17em}
  .brand h1 em{display:none}
  .brand p{max-width:none;font-size:8px;letter-spacing:.1em}
  .toolbar{width:100%;justify-content:space-between;gap:9px}
  .field-label{display:none}
  .preset-group{flex:1 1 auto;min-width:0}
  .select-wrap{flex:1 1 auto;min-width:0}
  select{width:100%;min-width:0;max-width:none}
  button.save{padding:11px 14px}
  .ticker span{font-size:7.5px;letter-spacing:.16em}
  .ticker i{margin:0 12px}
  main{padding:18px 14px 0;gap:18px}
  .stage-head{align-items:flex-start;gap:10px}
  .stage-title h2{font-size:11.5px;letter-spacing:.18em}
  .stage-ghost{display:none}
  .video-grid{grid-template-columns:1fr;gap:20px}
  .stage-foot{gap:12px;padding:11px 12px}
  .pulse-wrap{flex:1 1 100%}
  .note{max-width:none;flex:1 1 100%;transform:rotate(1deg)}
  .fan-badges{gap:9px}
  .controls{border-radius:15px}
  .operator{height:260px}
  .op-bubble{max-width:170px;font-size:10.5px;bottom:76px}
  .op-attention{top:44px;font-size:6.5px}
  .op-stamp{top:52px;right:10px}
  .hud-footer{justify-content:center;text-align:center;padding:13px 16px 24px;gap:8px}
}
@media (max-width:430px){
  .brand p{display:none}
  .stage-tools .live{font-size:8px}
  .operator{height:230px}
  .op-stamp{display:none}
  .op-vert{display:none}
  .fan-badge{width:36px;height:36px}
  .shrine-meta{font-size:7px}
}
@media (pointer:coarse){.cursor-glow{display:none}}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:.01ms !important;animation-iteration-count:1 !important;transition-duration:.01ms !important;scroll-behavior:auto !important}
}
</style>
</head>
<body>
<div class="bg-shrine" aria-hidden="true">
  <img class="bg-a" src="/static/kitty_art.jpg" alt="">
  <img class="bg-b" src="/static/kitty_art.jpg" alt="">
</div>
<img class="bg-face" src="/static/kitty_face.jpg" alt="" aria-hidden="true">
<div class="bg-grid" aria-hidden="true"></div>
<div class="bg-vignette" aria-hidden="true"></div>
<div class="cursor-glow" id="cursor-glow" aria-hidden="true"></div>
<div class="fx" aria-hidden="true">
  <span class="orb o1"></span><span class="orb o2"></span><span class="orb o3"></span>
  <span class="ring r1"></span><span class="ring r2"></span><span class="ring r3"></span>
  <span class="mote m1"></span><span class="mote m2"></span><span class="mote m3"></span>
  <span class="mote m4"></span><span class="mote m5"></span><span class="mote m6"></span>
  <span class="spark s1">✦</span><span class="spark s2">✦</span><span class="spark s3">+</span><span class="spark s4">✦</span>
  <span class="fh fh1">♥</span><span class="fh fh2">♥</span><span class="fh fh3">♥</span>
</div>

<header>
  <div class="header-inner">
    <div class="brand">
      <div class="sigil">
        <img src="/static/kitty_face.jpg" alt="Арт оператора">
        <span class="onlive" aria-hidden="true"></span>
        <span class="sigil-badge" aria-hidden="true">100%</span>
      </div>
      <div class="brand-text">
        <h1>DEEPSEEK <em>// MASK CORE</em></h1>
        <p>SIGNAL SHRINE <b>/</b> UNIT 01 <b>/</b> <span class="pink">OBSESSION: MAX</span></p>
      </div>
    </div>
    <div class="toolbar">
      <div class="hud-status"><span class="pulse"></span> SYS.<b>ONLINE</b></div>
      <div class="hud-clock" id="hud-clock">--:--:--</div>
      <div class="preset-group">
        <span class="field-label">Пресет</span>
        <div class="select-wrap">
          <select id="preset-select" aria-label="Пресет"></select>
        </div>
      </div>
      <button class="save" id="save-btn" type="button">
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M7 3.5h10a3 3 0 0 1 3 3v14l-8-4-8 4v-14a3 3 0 0 1 3-3Z" fill="currentColor" opacity=".92"/>
        </svg>
        <span class="save-text">Сохранить</span>
      </button>
    </div>
  </div>
</header>

<div class="ticker" aria-hidden="true">
  <div class="ticker-track">
    <div class="ticker-group">
      <span>SIGNAL SHRINE <i>♥</i> <b>ОНА СМОТРИТ НА ПОЛЗУНКИ</b> <i>✦</i> DO NOT CLOSE THIS TAB <i>♥</i> MASK CORE ONLINE <i>✦</i> НЕ ВЫКЛЮЧАЙ МОНИТОР <i>♥</i> 100% SYNC <i>✦</i> NO THOUGHTS ONLY CALIBRATION <i>♥</i></span>
    </div>
    <div class="ticker-group">
      <span>SIGNAL SHRINE <i>♥</i> <b>ОНА СМОТРИТ НА ПОЛЗУНКИ</b> <i>✦</i> DO NOT CLOSE THIS TAB <i>♥</i> MASK CORE ONLINE <i>✦</i> НЕ ВЫКЛЮЧАЙ МОНИТОР <i>♥</i> 100% SYNC <i>✦</i> NO THOUGHTS ONLY CALIBRATION <i>♥</i></span>
    </div>
  </div>
</div>

<main>
  <section class="stage">
    <span class="stage-ghost" aria-hidden="true">01</span>
    <div class="stage-head">
      <div class="stage-title">
        <span class="hex" aria-hidden="true">◈</span>
        <h2>ВИДЕОПОТОКИ</h2>
        <span class="stage-sub">// LIVE FEED FROM THE SHRINE</span>
      </div>
      <div class="stage-tools">
        <span class="obs-chip">OBSESSED / 24-7</span>
        <span class="live"><i></i><b id="stream-count">0</b>&nbsp;LIVE</span>
      </div>
    </div>
    <div class="video-grid" id="windows"></div>
    <div class="stage-foot">
      <div class="pulse-wrap">
        <div class="pulse-top"><span>PULSE // SIGNAL LOCK</span><b>STABLE</b></div>
        <svg class="ecg" viewBox="0 0 520 40" preserveAspectRatio="none" aria-hidden="true">
          <path class="ecg-grid" d="M0 20H520"/>
          <path class="ecg-line" pathLength="600" d="M0 20h54l6-9 7 18 6-9h58l8-15 9 30 8-15h64l6-8 7 16 6-8h72l8-13 9 26 8-13h96"/>
        </svg>
      </div>
      <div class="fan-badges" aria-hidden="true">
        <span class="fan-badge"><img src="/static/kitty_face.jpg" alt=""><b>01</b></span>
        <span class="fan-badge"><img src="/static/kitty_face.jpg" alt=""><b>♥</b></span>
        <span class="fan-badge"><img src="/static/kitty_face.jpg" alt=""><b>MAX</b></span>
      </div>
      <div class="note">
        <b>липкая записка</b>
        не выключай.<br>я смотрю.
      </div>
    </div>
  </section>

  <aside class="controls">
    <span class="cnr tl"></span><span class="cnr tr"></span><span class="cnr bl"></span><span class="cnr br"></span>
    <div class="operator">
      <img class="op-art" src="/static/kitty_art.jpg" alt="Арт оператора" draggable="false">
      <div class="op-veil"></div>
      <div class="op-top">
        <span class="op-chip">LINK // STABLE</span>
        <span class="op-code">UNIT 01</span>
      </div>
      <span class="op-vert" aria-hidden="true">OBSERVED // OBSERVED // OBSERVED</span>
      <div class="op-hearts" aria-hidden="true"><span>♥</span><span>♥</span><span>♥</span></div>
      <span class="op-stamp" aria-hidden="true">100%<small>REAL</small></span>
      <span class="op-attention" id="attention">ОНА ЗАМЕТИЛА ТЕБЯ</span>
      <div class="op-bubble">«Ты уже сохранил пресет?»</div>
      <div class="op-bottom">
        <strong>СИГНАЛ ЗАХВАЧЕН</strong>
        <div class="sync-row"><span>MASK SYNC</span><b>98.7%</b></div>
        <div class="sync-bar"><i></i></div>
      </div>
    </div>
    <div class="controls-head">
      <span class="ctl-glyph" aria-hidden="true">⌁</span>
      <div>
        <h2>ПАРАМЕТРЫ МАСКИ</h2>
        <p class="controls-sub">калибровка в реальном времени</p>
      </div>
      <span class="ctl-face" aria-hidden="true"><img src="/static/kitty_face.jpg" alt=""></span>
    </div>
    <div id="trackbars-list"></div>
    <div class="tip">
      <span class="tip-label">SYS.NOTE</span>
      <p>Изменения применяются мгновенно. Сохрани в пресет, чтобы не потерять калибровку.</p>
    </div>
    <div class="shrine">
      <div class="shrine-row"><span>OBSESSION LEVEL</span><b>MAX ♥</b></div>
      <div class="obs-bar"><i></i></div>
      <div class="shrine-meta">
        <span>VISITOR <b id="visitor-count">000001</b></span>
        <span class="hh">♥</span>
        <span>SYNC <b>98.7%</b></span>
      </div>
    </div>
  </aside>
</main>

<footer class="hud-footer">
  <span>DEEPSEEK <b>//</b> MASK CORE</span>
  <span>MADE WITH <span class="hh">♥</span> AND ZERO SLEEP <img class="foot-face" src="/static/kitty_face.jpg" alt=""></span>
  <span>MASK EDITOR <b>v2.0</b> <b>//</b> UPLINK <b>STABLE</b></span>
</footer>

<script>
const byId = (id) => document.getElementById(id);
const BASE_TITLE = {{ page_title|tojson }};

let dragging = null;
document.addEventListener('mousedown', (e) => { if (e.target && e.target.type === 'range') dragging = e.target; });
document.addEventListener('mouseup', () => { dragging = null; });
document.addEventListener('touchstart', (e) => { if (e.target && e.target.type === 'range') dragging = e.target; }, { passive: true });
document.addEventListener('touchend', () => { dragging = null; });

function paintRange(inp){
  if (!inp) return;
  const min = Number(inp.min);
  const max = Number(inp.max);
  const val = Number(inp.value);
  const pct = max > min ? ((val - min) * 100) / (max - min) : 0;
  inp.style.setProperty('--fill', Math.max(0, Math.min(100, pct)).toFixed(2) + '%');
}

function flashAttention(){
  const att = byId('attention');
  if (!att) return;
  att.classList.add('show');
  clearTimeout(flashAttention.timer);
  flashAttention.timer = setTimeout(() => att.classList.remove('show'), 1600);
}

function makeStream(url){
  const img = document.createElement('img');
  img.alt = 'видеопоток';
  img.onerror = () => setTimeout(() => { img.src = url + '?r=' + Date.now(); }, 1500);
  img.src = url;
  return img;
}

function fetchWindows(){
  fetch('/windows').then((r) => r.json()).then((data) => {
    const c = byId('windows');
    const cur = new Set(data);
    const count = byId('stream-count');
    if (count) count.textContent = data.length;

    for (const w of data){
      if (!byId('win_' + w)){
        const d = document.createElement('div');
        d.className = 'window';
        d.id = 'win_' + w;
        d.innerHTML = '<div class="win-head">' +
          '<span class="win-name"><i class="dot"></i><span class="nm"></span></span>' +
          '<span class="win-meta"><span class="sig"><i></i><i></i><i></i></span><span class="tag">MJPEG</span></span>' +
          '</div>' +
          '<div class="frame"></div>';
        d.querySelector('.nm').textContent = w;
        d.querySelector('.frame').appendChild(makeStream('/video_feed/' + encodeURIComponent(w)));
        c.appendChild(d);
      }
    }
    [...c.children].forEach((el) => {
      const n = el.id.replace('win_', '');
      if (!cur.has(n)) c.removeChild(el);
    });
  }).catch(() => {});
}

function buildTrackbar(name, tb){
  const d = document.createElement('div');
  d.className = 'slider';
  d.id = 'tb_' + name;
  d.innerHTML = '<div class="slider-header"><label></label><span class="value"></span></div>' +
    '<div class="rail"><input type="range"></div>' +
    '<div class="range-meta"><span class="min"></span><span class="ticks">///</span><span class="max"></span></div>';

  const inp = d.querySelector('input');
  inp.min = tb.min;
  inp.max = tb.max;
  inp.value = tb.value;
  inp.step = 1;
  inp.setAttribute('aria-label', tb.label || name);
  d.querySelector('label').textContent = tb.label || name;
  d.querySelector('.value').textContent = tb.value;
  d.querySelector('.min').textContent = tb.min;
  d.querySelector('.max').textContent = tb.max;
  paintRange(inp);

  inp.addEventListener('input', (e) => {
    const v = e.target.value;
    d.querySelector('.value').textContent = v;
    paintRange(inp);
    updateTB(name, v);
    flashAttention();
  });
  return d;
}

function fetchTrackbars(){
  fetch('/trackbars').then((r) => r.json()).then((data) => {
    const c = byId('trackbars-list');
    const cur = new Set(Object.keys(data));

    for (const name in data){
      const tb = data[name];
      let d = byId('tb_' + name);
      if (!d){
        d = buildTrackbar(name, tb);
        c.appendChild(d);
        continue;
      }
      const inp = d.querySelector('input');
      const valEl = d.querySelector('.value');
      if (dragging !== inp && String(tb.value) !== String(inp.value)){
        inp.value = tb.value;
        paintRange(inp);
      }
      if (dragging !== inp) valEl.textContent = tb.value;
    }

    [...c.children].forEach((el) => {
      const n = el.id.replace('tb_', '');
      if (!cur.has(n)) c.removeChild(el);
    });
  }).catch(() => {});
}

function fetchPresets(){
  fetch('/presets').then((r) => r.json()).then((data) => {
    const s = byId('preset-select');
    const opts = Object.keys(data.options || {});
    const key = opts.join(',');
    if (s.dataset.opts !== key){
      s.innerHTML = '';
      if (opts.length === 0){
        const o = document.createElement('option');
        o.value = '';
        o.disabled = true;
        o.selected = true;
        o.textContent = 'НЕТ ДАННЫХ';
        s.appendChild(o);
      } else {
        for (const k of opts){
          const o = document.createElement('option');
          o.value = k;
          o.textContent = data.options[k];
          s.appendChild(o);
        }
      }
      s.dataset.opts = key;
    }
    if (opts.length && data.value !== null && s.value !== String(data.value) && document.activeElement !== s){
      s.value = String(data.value);
    }
    if (BASE_TITLE) document.title = BASE_TITLE + (data.value ? ' · ' + data.value : '');
  }).catch(() => {});
}

function updateTB(name, value){
  fetch('/trackbar', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: name, value: parseInt(value, 10) })
  }).catch(() => {});
}

function setSaveState(kind, text, delay){
  const b = byId('save-btn');
  const label = b.querySelector('.save-text');
  b.classList.remove('ok', 'err');
  if (kind) b.classList.add(kind);
  label.textContent = text;
  clearTimeout(setSaveState.timer);
  if (delay) setSaveState.timer = setTimeout(() => {
    b.classList.remove('ok', 'err');
    label.textContent = 'Сохранить';
  }, delay);
}

function savePreset(){
  setSaveState('', 'Сохраняю…', 0);
  fetch('/save', { method: 'POST' }).then((r) => {
    if (!r.ok) throw new Error('save failed');
    setSaveState('ok', 'Сохранено', 1000);
  }).catch(() => {
    setSaveState('err', 'Ошибка', 1700);
  });
}

function tickClock(){
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  const el = byId('hud-clock');
  if (el) el.textContent = pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
}

const glow = byId('cursor-glow');
let raf = 0;
document.addEventListener('pointermove', (e) => {
  if (raf) return;
  raf = requestAnimationFrame(() => {
    raf = 0;
    const x = e.clientX;
    const y = e.clientY;
    if (glow) glow.style.transform = 'translate3d(' + x + 'px,' + y + 'px,0)';
    const op = document.querySelector('.operator');
    if (op){
      op.style.setProperty('--px', ((x / innerWidth) - 0.5).toFixed(3));
      op.style.setProperty('--py', ((y / innerHeight) - 0.5).toFixed(3));
    }
  });
}, { passive: true });

let visitors = 1;
setInterval(() => {
  visitors = Math.min(visitors + 1, 999999);
  const el = byId('visitor-count');
  if (el) el.textContent = String(visitors).padStart(6, '0');
}, 9000);

byId('save-btn').addEventListener('click', savePreset);
byId('preset-select').addEventListener('change', (e) => {
  fetch('/preset', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ value: e.target.value })
  }).catch(() => {});
});

setInterval(fetchWindows, 500);
setInterval(fetchTrackbars, 500);
setInterval(fetchPresets, 1000);
setInterval(tickClock, 1000);
fetchWindows();
fetchTrackbars();
fetchPresets();
tickClock();
</script>
</body>
</html>
'''


class WebGUI:
    """Веб-интерфейс: несколько видеопотоков, слайдеры и пресеты (маски).

    Кадры кодируются в JPEG ОДИН раз на кадр (отдельный поток-энкодер), а не
    отдельно каждому клиенту. Поток MJPEG завершается, когда окно пропадает
    или приложение останавливается, поэтому количество потоков не растёт.
    """

    def __init__(self, host='0.0.0.0', port=5000,
                 jpeg_quality=70, stream_fps=12, max_clients=8, title=None):
        self.host = host
        self.port = port
        # Заголовок вкладки браузера: удобно, когда открыто несколько портов.
        self.title = title or 'DEEPSEEK // MASK CORE'
        self.jpeg_quality = int(max(30, min(95, jpeg_quality)))
        self.stream_fps = max(1, int(stream_fps))
        self.max_clients = max(1, int(max_clients))

        self.app = Flask(__name__)
        # Сохраняем порядок пресетов/слайдеров как в исходном файле, а не по алфавиту.
        try:
            self.app.json.sort_keys = False
        except AttributeError:
            self.app.config['JSON_SORT_KEYS'] = False
        self._cond = threading.Condition()
        self._images = {}              # name -> (numpy BGR, version)
        self._jpegs = {}               # name -> (jpeg bytes, version)
        self._watchers = {}            # name -> число активных потоков
        self._version = 0
        self._trackbars = {}           # name -> (min, max, label, callback)
        self._trackbar_values = {}     # name -> текущее значение
        self._presets_options = {}     # key -> label
        self._presets_value = None
        self._presets_callback = None
        self._save_callback = None
        self._running = True
        self._clients = 0
        self._server = None
        self._threads = []
        self._setup_routes()

    # ---------- запуск сервера ----------
    def start(self):
        with self._cond:
            if self._server is not None:
                return
            self._running = True

        enc = threading.Thread(target=self._encode_loop, name='webgui-encoder', daemon=True)
        enc.start()
        self._threads.append(enc)

        self._server = make_server(self.host, self.port, self.app, threaded=True)
        srv = threading.Thread(target=self._server.serve_forever, name='webgui-http', daemon=True)
        srv.start()
        self._threads.append(srv)

        time.sleep(0.2)
        self._print_urls()

    def _print_urls(self):
        hosts = []
        try:
            import netifaces

            def get_ip(ifname):
                try:
                    return netifaces.ifaddresses(ifname)[netifaces.AF_INET][0]['addr']
                except (KeyError, ValueError, IndexError):
                    return None

            for ifname in ('eth0', 'wlan0'):
                ip = get_ip(ifname)
                if ip:
                    hosts.append(ip)
        except Exception:
            pass
        if not hosts:
            try:
                hosts.append(socket.gethostbyname(socket.gethostname()))
            except Exception:
                pass
        if not hosts:
            hosts.append('localhost')
        for ip in dict.fromkeys(hosts):
            print(f'http://{ip}:{self.port}')

    # ---------- поток-энкодер ----------
    def _encode_loop(self):
        interval = 1.0 / self.stream_fps
        while True:
            with self._cond:
                if not self._running:
                    return
                pending = []
                for name, (frame, ver) in self._images.items():
                    if self._watchers.get(name, 0) <= 0:
                        continue          # окно никто не смотрит — не тратим CPU
                    cached = self._jpegs.get(name)
                    if cached is None or cached[1] != ver:
                        pending.append((name, frame, ver))
                if not pending:
                    self._cond.wait(interval)
                    continue

            for name, frame, ver in pending:
                if not self._running:
                    return
                try:
                    ok, buf = cv2.imencode(
                        '.jpg', frame,
                        [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality])
                except Exception:
                    continue
                if not ok:
                    continue
                data = buf.tobytes()
                with self._cond:
                    self._jpegs[name] = (data, ver)
                    self._cond.notify_all()

            time.sleep(interval)

    # ---------- маршруты ----------
    def _setup_routes(self):
        @self.app.route('/')
        def index():
            return render_template_string(HTML_TEMPLATE, page_title=self.title)

        @self.app.route('/windows')
        def list_windows():
            with self._cond:
                return sorted(self._images.keys())

        @self.app.route('/video_feed/<path:winname>')
        def video_feed(winname):
            if not self._acquire_client(winname):
                return Response('too many viewers', status=503, mimetype='text/plain')

            def generate():
                last_sent = None
                try:
                    while True:
                        with self._cond:
                            if not self._running or winname not in self._images:
                                return          # окно исчезло -> поток завершается
                            item = self._jpegs.get(winname)
                            if item is None or item[1] == last_sent:
                                self._cond.wait(0.5)
                                continue
                            data, ver = item
                            last_sent = ver
                        header = (
                            b'--frame\r\n'
                            b'Content-Type: image/jpeg\r\n'
                            b'Content-Length: ' + str(len(data)).encode() + b'\r\n\r\n'
                        )
                        yield header + data + b'\r\n'
                finally:
                    self._release_client(winname)

            resp = Response(generate(),
                            mimetype='multipart/x-mixed-replace; boundary=frame')
            resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
            resp.headers['X-Accel-Buffering'] = 'no'
            return resp

        @self.app.route('/trackbars')
        def get_trackbars():
            with self._cond:
                data = {}
                for name, (minv, maxv, label, _) in self._trackbars.items():
                    data[name] = {
                        'min': minv, 'max': maxv,
                        'label': label or name,
                        'value': self._trackbar_values.get(name, minv),
                    }
                return data

        @self.app.route('/trackbar', methods=['POST'])
        def trackbar_update():
            data = request.get_json(silent=True) or {}
            name = data.get('name')
            if not isinstance(name, str):
                return 'bad request', 400
            try:
                value = int(data.get('value'))
            except (TypeError, ValueError):
                return 'bad value', 400
            with self._cond:
                entry = self._trackbars.get(name)
                if entry is None:
                    return 'unknown trackbar', 404
                minv, maxv, _label, cb = entry
                value = max(minv, min(maxv, value))
                self._trackbar_values[name] = value
            if cb:
                try:
                    cb(value)
                except Exception:
                    traceback.print_exc()
            return '', 204

        @self.app.route('/presets')
        def get_presets():
            with self._cond:
                return {'options': dict(self._presets_options),
                        'value': self._presets_value}

        @self.app.route('/preset', methods=['POST'])
        def set_preset():
            data = request.get_json(silent=True) or {}
            value = data.get('value')
            with self._cond:
                options = dict(self._presets_options)
                if value is None or str(value) not in options:
                    return 'unknown preset', 400
                value = str(value)
                self._presets_value = value
                cb = self._presets_callback
            if cb:
                try:
                    cb(value)
                except Exception:
                    traceback.print_exc()
                    return 'preset switch failed', 500
            return '', 204

        @self.app.route('/save', methods=['POST'])
        def save():
            with self._cond:
                cb = self._save_callback
            if cb:
                try:
                    cb()
                except Exception:
                    traceback.print_exc()
                    return {'status': 'error'}, 500
            return {'status': 'ok'}

    # ---------- учёт клиентов ----------
    def _acquire_client(self, winname):
        with self._cond:
            if self._clients >= self.max_clients:
                return False
            self._clients += 1
            self._watchers[winname] = self._watchers.get(winname, 0) + 1
            self._cond.notify_all()
            return True

    def _release_client(self, winname):
        with self._cond:
            self._clients = max(0, self._clients - 1)
            left = self._watchers.get(winname, 0) - 1
            if left > 0:
                self._watchers[winname] = left
            else:
                self._watchers.pop(winname, None)
            self._cond.notify_all()

    # ---------- OpenCV-совместимый API ----------
    def imshow(self, winname, img):
        if img is None:
            return
        with self._cond:
            self._version += 1
            self._images[winname] = (img.copy(), self._version)
            self._cond.notify_all()

    def createTrackbar(self, trackbarname, winname, value, count, callback=None, label=None):
        try:
            value = int(value)
        except (TypeError, ValueError):
            value = 0
        with self._cond:
            self._trackbars[trackbarname] = (0, int(count), label, callback)
            self._trackbar_values[trackbarname] = max(0, min(int(count), value))

    def setTrackbarPos(self, trackbarname, value):
        with self._cond:
            entry = self._trackbars.get(trackbarname)
            if entry is not None:
                value = max(entry[0], min(entry[1], int(value)))
            self._trackbar_values[trackbarname] = value

    def getTrackbarPos(self, trackbarname):
        with self._cond:
            return self._trackbar_values.get(trackbarname, 0)

    def setPresets(self, options, value, callback):
        """options: {key: label}, value: текущий ключ, callback(key) — переключение."""
        with self._cond:
            self._presets_options = {str(k): v for k, v in dict(options).items()}
            self._presets_value = None if value is None else str(value)
            self._presets_callback = callback

    def setPresetValue(self, value):
        with self._cond:
            self._presets_value = None if value is None else str(value)

    def onSave(self, callback):
        """Callback для кнопки Save (сохраняет текущий col в активный пресет)."""
        with self._cond:
            self._save_callback = callback

    def waitKey(self, delay=1):
        time.sleep(delay / 1000.0)
        return -1

    def isRunning(self):
        return self._running

    def destroyWindow(self, winname):
        """Закрыть окно: активные потоки этого окна завершаются сами."""
        with self._cond:
            self._images.pop(winname, None)
            self._jpegs.pop(winname, None)
            self._cond.notify_all()

    def destroyAllWindows(self):
        with self._cond:
            self._running = False
            self._cond.notify_all()
        srv, self._server = self._server, None
        if srv is not None:
            try:
                srv.shutdown()
            except Exception:
                pass
