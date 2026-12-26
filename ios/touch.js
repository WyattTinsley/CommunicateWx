// ---- Wyatt's app fixes of Dec 25 2026: temperature colors, and a radar that follows the fingers. prepare.py puts it after forecast-tab.js.
// Bars take their color from the temperature itself, so the same color always means the same temperature. °F, color.
const TC=[[-10,[88,40,130]],[5,[123,63,181]],[18,[88,86,214]],[31,[45,120,224]],[40,[86,182,234]],[52,[43,178,166]],[65,[76,176,80]],[77,[240,204,44]],[87,[242,138,36]],[97,[220,53,40]],[110,[140,16,32]]];
const tcol=t=>{let i=0;while(i<TC.length-2&&TC[i+1][0]<t)i++;const[a,x]=TC[i],[b,y]=TC[i+1],f=Math.max(0,Math.min(1,(t-a)/(b-a)));return`rgb(${x.map((v,k)=>Math.round(v+(y[k]-v)*f))})`};
const tbar=(a,b)=>{const lo=Math.min(a,b),hi=Math.max(a,b),k=[lo,...TC.map(x=>x[0]).filter(t=>t>lo&&t<hi),hi];return`background:linear-gradient(90deg,${k.map(t=>`${tcol(t)} ${hi>lo?Math.round((t-lo)/(hi-lo)*100):0}%`).join(",")})`};
const tpaint=(html,c)=>{const W=weekD(c);let i=0;return html.replace(/(<span class="rg"><i style="[^"]*)"/g,(m,x)=>{const d=W[i++];return d?`${x};${tbar(d[0][2],d[1][2])}"`:m}).replace(/<h2>(Your week|The week ahead)<\/h2>/,`<div class="sp"><h2>$1</h2><button class="rb ib" data-act="tcolors" aria-label="What the bar colors mean">${ic("info",20)}</button></div>`)};
{const w=B.week;B.week=c=>tpaint(w(c),c);const v=VIEW.weekly;VIEW.weekly=c=>tpaint(v(c),c)}
ACT.tcolors=()=>{const L=[[5,"Bitter cold"],[25,"Below freezing"],[40,"Cold"],[52,"Cool"],[65,"Mild"],[77,"Warm"],[87,"Hot"],[97,"Very hot"]];sheet(`<h2>What the bar colors mean</h2><p>Each bar runs from the low to the high. The color is the temperature, the same in every town and season.</p><div>${L.map(([t,n])=>`<div class="sp" style="min-height:40px;border-top:1px solid var(--line)"><span style="display:flex;align-items:center;gap:12px"><i style="width:34px;height:14px;border-radius:9px;background:${tcol(t)}"></i>${n}</span><b>around ${T(t)}</b></div>`).join("")}</div>`)};

// the map stops where the fingers stop, glides further after a flick, and can't be dragged past its edge
{const f=mapInit;mapInit=()=>{f();const m=M&&M.map;if(!m)return;Object.assign(m.options,{zoomSnap:0,maxBoundsViscosity:1,inertiaDeceleration:1900,inertiaMaxSpeed:2600,easeLinearity:.16,bounceAtZoomLimits:false});m.setMaxBounds([[-32,-180],[82,-30]])}}

// the timeline: put a thumb anywhere on it and slide
const THUMB=26,scx=(i,n)=>`calc(${THUMB/2}px + (100% - ${THUMB}px)*${n?i/n:0})`;let SC=null,FOLD=0;try{FOLD=+localStorage.getItem("cwxapp1.fold")||0}catch(e){}
{const r=PG.radar;PG.radar=()=>r().replace('<section class="mc">',()=>`<section class="mc${FOLD?" fold":""}"><button class="fh" data-act="fold" aria-expanded="${!FOLD}" aria-label="Radar controls"><i></i></button>`).replace(/<input id="sl"[^>]*>/,x=>`<div class="scr">${x}<i class="nw"></i><b class="bub" hidden></b></div>`)}
const scmark=()=>{const m=M,b=$(".scr");if(!m||!b||!m.fr.length)return;const n=m.fr.length-1;b.style.setProperty("--p",scx(m.i,n));b.style.setProperty("--n",scx(m.now,n));if(SC){const e=$(".bub"),t=timeAt(m,m.i);e.textContent=Math.abs(m.i-m.now)<.01?"Now":`${day(t,m.c.tz)} ${m.i>m.now?hr(Math.round(t/H36)*H36,m.c.tz):tm(t,m.c.tz)}`}};
{const s=seek;seek=x=>{s(x);scmark()};const f=frames;frames=async x=>{await f(x);scmark()}}
const scmove=e=>{const m=M,b=$(".scr");if(!m||!b||!m.fr.length)return;const r=b.getBoundingClientRect(),n=m.fr.length-1,w=r.width-THUMB,px=Math.max(0,Math.min(w,e.clientX-r.left-THUMB/2)),x=px/w*n;SC.x=px+THUMB/2;seek(Math.abs(px-m.now/n*w)<9?m.now:x);const u=$(".bub"),h=u.offsetWidth/2;u.style.left=Math.max(h-8,Math.min(r.width-h+8,SC.x))+"px"};
document.addEventListener("pointerdown",e=>{const b=e.target.closest&&e.target.closest(".scr");if(!b||!M||!M.fr.length||SC)return;e.preventDefault();try{b.setPointerCapture(e.pointerId)}catch(x){}pause();SC={id:e.pointerId};b.classList.add("on");$(".bub").hidden=false;scmove(e)});
document.addEventListener("pointermove",e=>{if(SC&&SC.id===e.pointerId)scmove(e)});
const scend=e=>{if(!SC||SC.id!==e.pointerId)return;SC=null;const m=M,b=$(".scr");if(b){b.classList.remove("on");$(".bub").hidden=true}if(!m||!m.fr.length)return;
  if(m.i>m.now){const t=Math.round(timeAt(m,m.i)/H36)*H36;seek(t<=m.fr[m.now].t?m.now:Math.min(m.fr.length-1,posAt(m,t)))}};
document.addEventListener("pointerup",scend);document.addEventListener("pointercancel",scend);

// the small handle folds the radar card down to the play button and the timeline
const fold=v=>{FOLD=v?1:0;try{localStorage.setItem("cwxapp1.fold",FOLD)}catch(e){}const c=$(".mc");if(c){c.classList.toggle("fold",!!FOLD);$(".fh").setAttribute("aria-expanded",!FOLD)}};
let FY=null,used=0;ACT.fold=()=>{if(Date.now()-used>700)fold(!FOLD)};   // a click by itself comes from VoiceOver or a keyboard
document.addEventListener("pointerdown",e=>{const h=e.target.closest&&e.target.closest(".fh");FY=h?e.clientY:null;if(h)try{h.setPointerCapture(e.pointerId)}catch(x){}});
document.addEventListener("pointerup",e=>{if(FY==null)return;const d=e.clientY-FY;FY=null;used=Date.now();fold(Math.abs(d)>14?d>0:!FOLD)});
document.addEventListener("pointercancel",()=>FY=null);
