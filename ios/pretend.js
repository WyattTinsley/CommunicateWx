// ---- For the test copy only (prepare.py --test): stands in for Apple's payment sheet, Google's and Apple's sign-in and our server, all on this phone. Nothing is charged and nothing is sent.
window.cwxPretend=(()=>{
const K="cwxapp1.pretend",F={buy:"ok",sub:null,web:false,off:false,ran:false,who:null,in:false};try{Object.assign(F,JSON.parse(localStorage.getItem(K)))}catch(e){}
const keep=()=>{try{localStorage.setItem(K,JSON.stringify(F))}catch(e){}},no=why=>Object.assign(Error(why),{why,plus:["signin","plus"].includes(why)}),wait=ms=>new Promise(r=>setTimeout(r,ms)),day=n=>Math.floor(Date.now()/1e3)+n*86400;
const web=()=>F.who&&F.web,plan=()=>F.ran?null:F.sub?{until:F.sub.until,renews:F.sub.renews,via:"apple"}:web()?{until:day(300),renews:true,via:"stripe"}:null;
const state=()=>{const p=plan();return{plus:!!p,until:p?p.until:null,renews:p?p.renews:null,via:p?p.via:null,email:F.who?F.who.email:null,with:F.who&&F.who.with?[F.who.with]:[],id:"test"}};
// a question in a sheet; closing it any other way is a no
let ans=null;const ask=(t,p,yes)=>new Promise(ok=>{ans=ok;sheet(`<h2>${t}</h2><p>${p}</p><p class="mu">Test version. Nothing is charged and nothing is sent.</p><button class="btn" data-act="fakeyes">${yes}</button><button class="btn q" style="margin-top:8px" data-act="close">Cancel</button>`);const t0=setInterval(()=>{if($("#sheet").hidden){clearInterval(t0);if(ans===ok){ans=null;ok(false)}}},150)});
ACT.fakeyes=()=>{const f=ans;ans=null;close();f&&f(true)};
async function call(what,j){await wait(450);if(F.off){setTimeout(()=>toast("Test version: No connection is switched on in Test tools. Turn it off to sign in."),300);throw no("offline")}
  if(what==="start")return{key:"k",nonce:"testtesttesttesttesttesttest"};
  if(what==="code"){if(!/^\S+@\S+\.\S+$/.test(j.email))throw no("email");F.ask=j.email;keep();setTimeout(()=>toast("Test version: the code is 123456"),300);return{}}
  if(what==="signin"){if(j.code.replace(/\s/g,"")!=="123456")throw no("code");F.who={email:F.ask}}
  else if(what==="idp")F.who=j.with==="google"?{with:"google",email:"tester@example.com"}:{with:"apple",email:null};
  else if(what==="out"||what==="delete"){F.who=null;if(what==="delete")F.web=false;keep();return{}}
  else if(what==="me"&&!F.who&&!F.sub)throw no("signin");
  keep();return{token:"test",...state()}}
async function native(k,v){await wait(250);
  if(k==="plus-prices")return F.off?"[]":JSON.stringify([{id:"year",price:"$29.99",year:true},{id:"month",price:"$4.99",year:false}]);
  if(k==="plus-now"||k==="plus-restore")return F.sub&&!F.ran?"pretend":"";
  if(k==="plus-buy"){if(!await ask("Apple's payment sheet opens here",v==="year"?"CommunicateWeather Plus, $29.99 a year.":"CommunicateWeather Plus, $4.99 a month.","Pretend to pay"))throw"cancelled";if(F.buy!=="ok")throw F.buy;F.sub={until:day(v==="year"?365:31),renews:true};F.ran=false;keep();return"pretend"}
  if(k==="plus-manage"){const c=F.sub&&F.sub.renews;if(F.sub&&await ask("Apple's subscription page opens here",c?"Cancel it, and Plus stays on until the day it's paid through.":"Turn renewal back on.",c?"Pretend to cancel":"Pretend to renew"))F.sub.renews=!c;keep();return null}
  if(k==="plus-web"){const g=/google/.test(v),st=new URL(v).searchParams.get("state");if(!await ask(g?"Google's sign-in page opens here":"Apple's sign-in page opens here",g?"You'd pick your Google account.":"You'd use Face ID. Apple doesn't give us your email.",g?"Continue as tester@example.com":"Continue"))throw"cancelled";return`state=${st}&id_token=test`}
  throw"missing"}
const card=()=>`<section class="card"><h2>Test tools</h2><p class="mu">Only in this test version. Payments, sign-in and our server are pretend here. The maps are real. Once you pretend to buy, you see one saved run from Dec 31, not the newest.</p><p style="margin:12px 0 6px"><b>When I buy</b></p><div class="fseg" role="group" aria-label="When I buy">${[["ok","It works"],["pending","Needs OK"],["store","It fails"]].map(([k,t])=>`<button data-act="fakebuy-${k}" aria-pressed="${F.buy===k}">${t}</button>`).join("")}</div>
  <div class="row"><span><b>I paid on the website</b><small>Then sign in here to get Plus</small></span>${sw(F.web,"fakeweb","I paid on the website")}</div><div class="row"><span><b>No connection</b><small>Our server doesn't answer</small></span>${sw(F.off,"fakeoff","No connection")}</div><div class="row"><span><b>My plan ran out</b><small>Plus should turn off</small></span>${sw(F.ran,"fakeran","My plan ran out")}</div><button class="btn q" style="margin-top:8px" data-act="fakenew">Start over</button></section>`;
return{call,native,card,F,keep,ids:{google:"test",apple:"test"},locked:{gl:48,hr:48,ens:0}}})();
PLUS.call=window.cwxPretend.call;
