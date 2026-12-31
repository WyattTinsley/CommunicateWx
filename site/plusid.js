// Plus on this browser: the sign-in, and addresses for the map files that are in Plus. The other side is server/plus.py. Used by plus.html, and by imap.js when a run has locked hours.
window.PLUS=(()=>{
const API="https://alerts.communicatewx.com:8443/v1/plus/",K="cwx.plus",no=why=>Object.assign(Error(why),{why,plus:["signin","plus"].includes(why)});
const token=t=>{try{if(t===undefined)return localStorage.getItem(K)||"";t?localStorage.setItem(K,t):localStorage.removeItem(K)}catch(e){}return t||""};
async function call(what,j){let r,a={};try{r=await fetch(API+what,{method:"POST",body:JSON.stringify(j)});a=await r.json()}catch(e){if(!r)throw no("offline")}
  if(!r.ok){if(a.no==="signin"&&j.token===token())token("");throw no(a.no||"server")}return a}
// Addresses are asked for together, kept for 50 minutes, and a "no" is remembered for a minute
const have=new Map();let wait=null,shut=0,why="";
async function send(){const q=wait;wait=null;try{const a=await call("files",{token:token(),keys:[...q.keys()]});for(const[k,[ok]]of q)ok(a.urls[k])}catch(e){if(e.plus){shut=Date.now();why=e.why}for(const[k,[,bad]]of q){have.delete(k);bad(e)}}}
function url(k){if(!token())return Promise.reject(no("signin"));if(Date.now()-shut<6e4)return Promise.reject(no(why));const o=have.get(k);if(o&&Date.now()-o.at<3e6)return o.p;
  if(!wait){wait=new Map();setTimeout(send,25)}const p=new Promise((ok,bad)=>wait.set(k,[ok,bad]));have.set(k,{at:Date.now(),p});if(wait.size>=150)send();return p}
return{call,token,url}})();
