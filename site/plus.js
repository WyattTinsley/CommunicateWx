/* Plus (plus.html): the price, the sign-in by emailed code and the account. plus.json is the switch and the Stripe links; until "on" is true the page only says it isn't open. */
/* Coming back from Google or Apple: what they signed is in the address, so it is taken out of there before anything else on the page runs. A sign-in that started in the iPhone app goes back to the app. */
const plusBack=(()=>{const h=location.hash.slice(1),q=new URLSearchParams(h),st=q.get("state")||"";if(!st||!(q.get("id_token")||q.get("error")))return null;history.replaceState(null,"",location.pathname);if(st.startsWith("app.")){const u="communicatewx://plus#"+h;location.replace(u);return{app:u}}return{q}})();
window.plusPage=async function(){
const $=id=>document.getElementById(id),say=t=>{$("plSay").textContent=t||""};if(plusBack&&plusBack.app){const m=$("plShut");m.hidden=false;m.querySelector("h1").textContent="You’re signed in";m.querySelector("p").textContent="Going back to the app…";const a=m.querySelector("a");a.href=plusBack.app;a.textContent="Open the app";return}
let C={},ME=null,yearly=true,mail="";
try{C=await fetch("plus.json?t="+Date.now(),{cache:"no-store"}).then(r=>r.json())}catch(e){}
if(C.on!==true){$("plShut").hidden=false;return}$("plOpen").hidden=false;
const NO={email:"That email doesn't look right. Check it and try again.",wait:"That's a lot of tries. Wait an hour, then try again.",mail:"The email didn't go out. Try again in a few minutes.",code:"That code isn't right. Check the newest email from us.",expired:"That code has run out. Ask for a new one.",signin:"You've been signed out. Sign in again.",keys:"Google or Apple didn't answer. Try again in a minute.",signature:"That sign-in didn't go through. Try again.",offline:"We couldn't reach our server. Check your connection and try again."};
const oops=e=>{console.warn(e);say(NO[e.why]||"Something went wrong on our side. Try again in a few minutes.");if(e.why==="signin")show(null)};
const only=id=>{for(const x of["plA","plB","plC1","plD"])$(x).hidden=x!==id;$("plSteps").hidden=id==="plD"&&!paid;[...$("plSteps").children].forEach((l,i)=>{const n=id==="plC1"?1:id==="plD"?3:0;l.className=i<n?"done":"";i===n?l.setAttribute("aria-current","step"):l.removeAttribute("aria-current")})};
let paid=new URLSearchParams(location.search).has("paid");const tap=!!(C.google||C.apple);$("plG").hidden=!C.google;$("plAp").hidden=!C.apple;const mailOn=on=>{$("plTap").hidden=on;$("plF").hidden=!on;$("plTapB").hidden=!tap;$("plAt").textContent=on?"We’ll email you a 6-digit code. There’s no password to remember.":"One tap. No new password and no code to wait for."};mailOn(!tap);
function buy(){$("plM").setAttribute("aria-pressed",String(!yearly));$("plY").setAttribute("aria-pressed",String(yearly));$("plP").textContent=yearly?"$29.99":"$4.99";$("plPer").textContent=yearly?"a year":"a month";$("plNote").textContent=yearly?"About $2.50 a month":"$59.88 over a year";
  const u=new URL(yearly?C.year:C.month,location.href);if(ME&&ME.id){u.searchParams.set("client_reference_id",ME.id);if(ME.email)u.searchParams.set("prefilled_email",ME.email)}$("plPay").href=u.href;$("plY1").setAttribute("aria-pressed",String(yearly));$("plM1").setAttribute("aria-pressed",String(!yearly))}
function show(m){ME=m;buy();$("plBuy").hidden=!!(m&&m.plus);$("plIn").hidden=!!m;if(!m)return only("plA");const w=(m.with||[])[0],who=m.email?`Signed in as ${m.email}.`:w?`Signed in with ${w==="apple"?"Apple":"Google"}.`:"";if(!m.plus&&!paid){$("plWho1").textContent=who;return only("plC1")}only("plD");
  const day=m.until&&new Date(m.until*1e3).toLocaleDateString([],{month:"long",day:"numeric",year:"numeric"});
  $("plWho").textContent=who;$("plPhone").hidden=!m.plus;$("plS").textContent=m.plus?"You have Plus":"Your payment is on its way";
  $("plU").textContent=!m.plus?"This can take a minute. The page checks by itself.":(m.renews===false?`Cancelled. It works until ${day}.`:`Paid through ${day}.`)+(m.via==="apple"?" Bought in the iPhone app, so change it in your iPhone's Settings, under Subscriptions.":"");
  $("plMg").hidden=!m.plus||m.via!=="stripe"||!C.manage;if(C.manage)$("plMg").href=C.manage;$("plGo").hidden=!m.plus;sure=false;$("plDel").textContent="Delete";$("plDelT").textContent="This erases your sign-in from our list."}
let sure=false;
const busy=(b,f)=>async e=>{e.preventDefault();if(b.disabled)return;b.disabled=true;say("");try{await f()}catch(x){oops(x)}finally{b.disabled=false}};
$("plM").onclick=()=>{yearly=false;buy()};$("plM1").onclick=$("plM").onclick;$("plY").onclick=()=>{yearly=true;buy()};$("plY1").onclick=$("plY").onclick;
// Google and Apple: off to their page, and back here with what they signed. "start" gives a number only this browser knows, so nobody else's sign-in can be slipped in.
const KEEP="cwx.plus.in",go=w=>async()=>{const a=await PLUS.call("start",{}),st="web."+a.nonce.slice(0,24);sessionStorage.setItem(KEEP,JSON.stringify({w,key:a.key,st,yearly}));
  location.assign((w==="google"?"https://accounts.google.com/o/oauth2/v2/auth?":"https://appleid.apple.com/auth/authorize?")+String(new URLSearchParams({client_id:C[w],redirect_uri:location.origin+"/plus.html",response_type:w==="google"?"id_token":"code id_token",response_mode:"fragment",nonce:a.nonce,state:st,...(w==="google"?{scope:"openid email",prompt:"select_account"}:{})})).replace(/\+/g,"%20"))};
$("plG").onclick=busy($("plG"),go("google"));$("plAp").onclick=busy($("plAp"),go("apple"));$("plMail").onclick=()=>{say("");mailOn(true);$("plE").focus()};$("plTapB").onclick=()=>{say("");mailOn(false)};
$("plF").onsubmit=busy($("plF").querySelector("button"),async()=>{mail=$("plE").value.trim();await PLUS.call("code",{email:mail});$("plTo").textContent=mail;$("plC").value="";only("plB");$("plC").focus()});
$("plB").onsubmit=busy($("plB").querySelector("button"),async()=>{const a=await PLUS.call("signin",{email:mail,code:$("plC").value});PLUS.token(a.token);show(a)});
$("plBack").onclick=()=>{say("");only("plA");mailOn(true);$("plE").focus()};
const out=b=>busy(b,async()=>{await PLUS.call("out",{token:PLUS.token()});PLUS.token("");show(null);say("You're signed out.")});$("plOut").onclick=out($("plOut"));$("plOut1").onclick=out($("plOut1"));
$("plDel").onclick=busy($("plDel"),async()=>{
  if(!sure){sure=true;$("plDel").textContent="Yes, delete it";$("plDelT").textContent=ME.plus&&ME.renews!==false?"Your plan keeps charging until you cancel it, so cancel first. Deleting also ends Plus here right away.":ME.plus?"This also ends Plus here right away.":"This can't be undone.";return}
  try{await PLUS.call("delete",{token:PLUS.token(),sure:$("plDel").dataset.sure==="1"})}catch(e){if(e.why!=="cancel")throw e;$("plDel").dataset.sure="1";say("Your plan would keep charging your card. Tap Change or cancel first, or tap Yes, delete it again to delete anyway.");return}
  PLUS.token("");delete $("plDel").dataset.sure;show(null);say("Your account is deleted.")});
show(null);
if(plusBack){$("account").scrollIntoView();let k=null;try{k=JSON.parse(sessionStorage.getItem(KEEP));sessionStorage.removeItem(KEEP)}catch(e){}const q=plusBack.q;
  if(q.get("error"))say("");else if(!k||q.get("state")!==k.st)say(NO.signature);else{yearly=k.yearly!==false;say("One moment…");try{const a=await PLUS.call("idp",{with:k.w,key:k.key,id_token:q.get("id_token")});PLUS.token(a.token);say("");show(a)}catch(e){oops(e)}}return}
if(PLUS.token())try{let m=await PLUS.call("me",{token:PLUS.token()});show(m);if(paid){$("account").scrollIntoView();for(let i=0;i<20&&!m.plus;i++){await new Promise(r=>setTimeout(r,3000));m=await PLUS.call("me",{token:PLUS.token()});show(m)}}}catch(e){oops(e)}
if(location.hash==="#account")$("account").scrollIntoView()};
