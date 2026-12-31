/* Plus (plus.html): the price, the sign-in by emailed code and the account. plus.json is the switch and the Stripe links; until "on" is true the page only says it isn't open. */
window.plusPage=async function(){
const $=id=>document.getElementById(id),say=t=>{$("plSay").textContent=t||""};let C={},ME=null,yearly=true,mail="";
try{C=await fetch("plus.json?t="+Date.now(),{cache:"no-store"}).then(r=>r.json())}catch(e){}
if(C.on!==true){$("plShut").hidden=false;return}$("plOpen").hidden=false;
const NO={email:"That email doesn't look right. Check it and try again.",wait:"That's a lot of tries. Wait an hour, then try again.",mail:"The email didn't go out. Try again in a few minutes.",code:"That code isn't right. Check the newest email from us.",expired:"That code has run out. Ask for a new one.",signin:"You've been signed out. Sign in again.",offline:"We couldn't reach our server. Check your connection and try again."};
const oops=e=>{console.warn(e);say(NO[e.why]||"Something went wrong on our side. Try again in a few minutes.");if(e.why==="signin")show(null)};
const only=id=>{for(const x of["plA","plB","plD"])$(x).hidden=x!==id};
function buy(){$("plM").setAttribute("aria-pressed",String(!yearly));$("plY").setAttribute("aria-pressed",String(yearly));$("plP").textContent=yearly?"$29.99":"$4.99";$("plPer").textContent=yearly?"a year":"a month";$("plNote").textContent=yearly?"About $2.50 a month":"$59.88 over a year";
  const u=new URL(yearly?C.year:C.month,location.href);if(ME&&ME.id){u.searchParams.set("client_reference_id",ME.id);u.searchParams.set("prefilled_email",ME.email)}$("plBuy").href=u.href}
function show(m){ME=m;buy();$("plBuy").hidden=!!(m&&m.plus);$("plIn").hidden=!!m;if(!m)return only("plA");only("plD");
  const day=m.until&&new Date(m.until*1e3).toLocaleDateString([],{month:"long",day:"numeric",year:"numeric"});
  $("plWho").textContent=m.email?`Signed in as ${m.email}.`:"";$("plS").textContent=m.plus?"You have Plus":"You don't have Plus yet";
  $("plU").textContent=!m.plus?"If you just paid, it can take a minute. Then reload this page.":(m.renews===false?`Cancelled. It works until ${day}.`:`Paid through ${day}.`)+(m.via==="apple"?" Bought in the iPhone app, so change it in your iPhone's Settings, under Subscriptions.":"");
  $("plMg").hidden=!m.plus||m.via!=="stripe"||!C.manage;if(C.manage)$("plMg").href=C.manage;$("plGo").hidden=!m.plus;sure=false;$("plDel").textContent="Delete";$("plDelT").textContent="This erases your email from our list."}
let sure=false;
const busy=(b,f)=>async e=>{e.preventDefault();if(b.disabled)return;b.disabled=true;say("");try{await f()}catch(x){oops(x)}finally{b.disabled=false}};
$("plM").onclick=()=>{yearly=false;buy()};$("plY").onclick=()=>{yearly=true;buy()};
$("plA").onsubmit=busy($("plA").querySelector("button"),async()=>{mail=$("plE").value.trim();await PLUS.call("code",{email:mail});$("plTo").textContent=mail;$("plC").value="";only("plB");$("plC").focus()});
$("plB").onsubmit=busy($("plB").querySelector("button"),async()=>{const a=await PLUS.call("signin",{email:mail,code:$("plC").value});PLUS.token(a.token);show(a)});
$("plBack").onclick=()=>{say("");only("plA");$("plE").focus()};
$("plOut").onclick=busy($("plOut"),async()=>{await PLUS.call("out",{token:PLUS.token()});PLUS.token("");show(null);say("You're signed out.")});
$("plDel").onclick=busy($("plDel"),async()=>{
  if(!sure){sure=true;$("plDel").textContent="Yes, delete it";$("plDelT").textContent=ME.plus&&ME.renews!==false?"Your plan keeps charging until you cancel it, so cancel first. Deleting also ends Plus here right away.":ME.plus?"This also ends Plus here right away.":"This can't be undone.";return}
  try{await PLUS.call("delete",{token:PLUS.token(),sure:$("plDel").dataset.sure==="1"})}catch(e){if(e.why!=="cancel")throw e;$("plDel").dataset.sure="1";say("Your plan would keep charging your card. Tap Change or cancel first, or tap Yes, delete it again to delete anyway.");return}
  PLUS.token("");delete $("plDel").dataset.sure;show(null);say("Your account is deleted.")});
show(null);if(PLUS.token())try{show(await PLUS.call("me",{token:PLUS.token()}))}catch(e){oops(e)}
if(location.hash==="#account")$("account").scrollIntoView()};
