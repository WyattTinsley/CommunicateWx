// Runs before everything else in the Android app: gives the page the same "native" door the iPhone app has (ios/extras.js uses it).
try{localStorage.setItem("cwxapp1.added","android")}catch(e){}   // stops phone.js from opening app-added.html, which counts home screen installs of the web app
{const waiting=new Map();let n=0;
window.webkit={messageHandlers:{native:{postMessage:({k,v})=>new Promise((ok,no)=>{waiting.set(++n,[ok,no]);Android.ask(k,String(v),n)})}}};
window.cwxReply=(id,good,value)=>{const w=waiting.get(id);waiting.delete(id);if(w)good?w[0](value):w[1](Error(value||"no"))};
window.cwxInsets=(top,bottom)=>{const s=document.documentElement.style;s.setProperty("--safe-top",top+"px");s.setProperty("--safe-bottom",bottom+"px")};
cwxInsets(...Android.insets().split(",").map(Number));
const ask=(k,v)=>webkit.messageHandlers.native.postMessage({k,v});
Object.defineProperty(navigator,"geolocation",{value:{getCurrentPosition:(ok,no)=>ask("gps","").then(p=>ok({coords:{latitude:p[0],longitude:p[1]}}),()=>no&&no({code:1}))}});
navigator.share=d=>ask("share",[d.text,d.url].filter(Boolean).join(" "));
addEventListener("DOMContentLoaded",()=>{const a=document.querySelector("#app"),
  bar=()=>ask("bar",`${a.dataset.dark==="1"||["today","radar"].includes(a.dataset.scr)?"light":"dark"} ${a.dataset.dark==="1"?"light":"dark"}`);
  new MutationObserver(bar).observe(a,{attributes:true,attributeFilter:["data-scr","data-dark"]});bar()})}
