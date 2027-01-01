
// ---- Storm brief (Wyatt's pick, Dec 26 2026): a clean page to send to a school, team or crew. site/brief.js writes it; communicatewx.com/brief.html shows the newest one to whoever gets the link.
{
let who="school";try{who=localStorage.getItem("cwxapp1.brief")||who}catch(e){}
const WHO=[["school","School"],["team","Team"],["work","Work"]];let ready=0,bad=0;
const get=()=>{if(ready||bad&&Date.now()-bad<5e3)return;bad=Date.now();script("brief.js").then(()=>{ready=1;if(S.sub==="brief")draw(1)}).catch(()=>{})};
const make=c=>{const b=make1(c);if(CA(c))for(const k of["html","text","lead"])b[k]=caSay(b[k]);return b},make1=c=>{const h=HOW[c.id],x=h&&h.raw&&PG.snow.of?PG.snow.of(c):null,d=h&&h.days&&h.days[0];return cwxBrief({n:c.n,st:c.st,tz:c.tz,d:c.d,h:c.h,g:grid(c),a:c.a||[],at:c.at,aud:who,c:S.c,sure:d?h.days.map(x=>[Date.parse(x.p[6]),x.lv]):null,odds:x&&x.three,amts:x&&x.amts,runs:x&&x.used})};
const url=c=>`https://communicatewx.com/brief.html?${new URLSearchParams({n:c.n,st:c.st,la:c.la.toFixed(2),lo:c.lo.toFixed(2),for:who,...(S.c?{c:1}:{})})}`;
PG.brief=()=>{const c=city(),hd=head("Storm brief",c?`${esc(c.n)}, ${c.st}`:"",S.tab==="more"?"tools":"today");if(!ok(c))return hd+'<div class="pg"></div>';aheadLoad();sureLoad();get();if(!ready)return hd+'<div class="pg"><section class="card"><p style="margin:0">Writing your brief…</p></section></div>';const A=AHEAD[c.id];
  return hd+`<div class="pg"><div class="fseg" role="group" aria-label="Who is it for?">${WHO.map(([k,t])=>`<button data-who="${k}" aria-pressed="${k===who}">${t}</button>`).join("")}</div>${c.aerr?`<section class="card"><b>Alerts didn't load</b> <span class="mu">There could be one that isn't in this brief.</span></section>`:""}${!grid(c)&&A&&A.busy?'<p class="mu">Loading the amounts…</p>':""}${make(c).html}
  ${CA(c)?"":`<button class="btn" data-act="brlink">${ic("share",20)}Send a link</button>`}<button class="btn q" data-act="brtext" style="background:var(--card)">Send just the words</button><p class="mu">${CA(c)?"The page behind a link only works for US towns so far.":"The link opens a page anyone can read or print, with the newest forecast each time it's opened."}</p></div>`};
const send=async(text,u)=>{if(navigator.share)try{await navigator.share({title:"Storm brief",text,...(u?{url:u}:{})})}catch(e){}else copy(text+(u?" "+u:""))};
ACT.brlink=()=>{const c=city();if(!ok(c)||!ready)return;const b=make(c);send(b.title+". "+b.lead,url(c))};ACT.brtext=()=>{const c=city();if(ok(c)&&ready)send(make(c).text)};
document.addEventListener("click",e=>{const b=e.target.closest&&e.target.closest("[data-who]");if(!b)return;who=b.dataset.who;try{localStorage.setItem("cwxapp1.brief",who)}catch(x){}draw(1)});
{const t=PG.tools;PG.tools=()=>t().replace('style="padding:4px 16px">',`$&${item("brief","doc","b","Storm brief","A clean page for a school, team or crew")}`)}
ICONS.doc='<path d="M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6"></path>';PLACES2.push(["storm brief school team work send","Storm brief","","brief"]);
}
