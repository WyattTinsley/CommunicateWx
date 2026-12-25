/* The free weather box other sites can put on their pages. box.html is the box itself (?town=buffalo-ny&show=forecast|snow&color=navy|white),
   weather-box.html is the page where people pick a town and copy the code. Numbers come from the same FC code as My Forecast and Home (app.js). */
(function(){
const J=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}),SITE="https://communicatewx.com/",towns=()=>J("data/towns.json");
const word=d=>{const s=(d.snE??d.sn)||0,q=d.q||0,c=FC.med(d.use.map(z=>z.c));return s>=.5?(q>s*.2?"Snow and rain":s<1?"Light snow":"Snow"):q>=.1?"Rain":q>=.02&&d.any>=.5?(d.hi<=34?"Light snow":"Light rain"):c>70?"Cloudy":c>35?"Some clouds":"Mostly sunny"};
window.boxPage=async function(){const Q=new URLSearchParams(location.search),slug=(Q.get("town")||"").toLowerCase(),snow=Q.get("show")==="snow";
  document.body.classList.add("wb");if(Q.get("color")==="white")document.body.classList.add("wb-w");
  const mark=h("span",{class:"wb-logo"});mark.innerHTML='<svg viewBox="0 0 264 44" width="144" height="24" role="img" aria-label="Communicate Weather">'+LOGO.map(([f,d,w])=>`<path fill="${f}" d="${d}"${w?` stroke="#fff" stroke-width="${w}"`:""}/>`).join("")+"</svg>";
  const name=h("b",{class:"wb-t",text:"…"}),mid=h("div",{class:"wb-m"},h("p",{class:"wb-s",text:"Loading…"})),more=h("span",{class:"wb-f",text:"Full forecast"}),a=h("a",{class:"wb-a",target:"_blank",rel:"noopener",href:SITE},[name,mid,h("span",{class:"wb-b"},[mark,more])]);
  app.replaceChildren(a);
  const sorry=t=>mid.replaceChildren(h("p",{class:"wb-s",text:t}));
  const draw=async()=>{try{
    const L=await towns(),t=L.find(x=>x[0]===slug);if(!t){name.textContent="Communicate Weather";a.href=SITE+"weather-box.html";more.textContent="Get the box";return sorry("This box doesn't have a town yet.")}
    const[,city,st,id]=t;name.textContent=`${city}, ${st}`;a.href=`${SITE}forecast-${slug}.html`;
    if(snow){const S=(await J("https://maps.communicatewx.com/x/snow.json?t="+Math.floor(Date.now()/3e5))).states,r=S&&(S.st[st]||[]).find(x=>x[0]===id);
      if(!r||Date.now()/1000-S.at>864e2)return sorry("Snow chances aren't available for this town right now.");
      return mid.replaceChildren(h("div",{class:"wb-n"},[h("b",{text:r[2]+"%"}),h("span",{text:"chance of an inch or more of snow in the next 7 days"})]),h("div",{class:"wb-d"},[["3 in or more",r[3]+"%"],["Most likely",snowIn(r[4])],["High end",snowIn(r[5])]].map(([k,v])=>h("div",{},[h("span",{text:k}),h("b",{text:v})]))))}
    M=await loadManifest();const s=M.ap&&M.ap[st],p=s&&s.airports.find(x=>x.id===id);if(!p)throw new Error("no airport");const ap={...p,st};
    const[{dets,hrly},o]=await Promise.all([FC.load(ap),nwsObs(ap).catch(()=>null)]);if(!dets.length)throw new Error("no models");
    const tz=dets[0].A.tz,days=FC.days(dets,hrly,tz);await FC.ensSnow(ap,days,tz).catch(()=>{});
    const T=o&&o.temperature&&o.temperature.value,fresh=T!=null&&Date.now()-Date.parse(o.timestamp)<3*36e5,use=days.filter(d=>d.hi!=null&&d.lo!=null).slice(0,3);if(!use.length)throw new Error("no days");
    mid.replaceChildren(fresh?h("div",{class:"wb-n"},[h("b",{text:Math.round(T*9/5+32)+"°"}),h("span",{text:`${o.textDescription||"Right now"}${o.textDescription?" right now":""}`})]):h("div",{class:"wb-n"},[h("b",{text:Math.round(use[0].hi)+"°"}),h("span",{text:`High ${use[0].i===0?"for the rest of today":use[0].label}`})]),
      h("div",{class:"wb-d"},use.map(d=>h("div",{},[h("span",{text:d.i===0?"Rest of today":new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short"}).format(new Date(d.ms))}),h("b",{text:`${Math.round(d.hi)}° / ${Math.round(d.lo)}°`}),h("small",{text:word(d)})]))))
  }catch(e){console.warn("weather box:",e);sorry("The forecast isn't available right now. Tap to see it on Communicate Weather.")}};
  await draw();setInterval(()=>{if(!document.hidden)draw()},30*60*1000)};
const snowIn=v=>v<.1?"0 in":(v<10?String(+v.toFixed(1)):String(Math.round(v)))+" in";

window.boxMaker=async function(){
  app.replaceChildren(h("h1",{text:"Free weather box for your website"}),h("p",{class:"lede",text:"For schools, churches, local news, ski shops and town pages. Pick a town, copy the code, paste it in."}));
  let L;try{L=await towns()}catch(e){app.append(h("p",{class:"note",text:"The town list didn't load. Please try again in a minute."}));return}
  L.sort((a,b)=>a[2]<b[2]?-1:a[2]>b[2]?1:a[1]<b[1]?-1:1);const mine=savedAp(),lab=(t,e)=>h("label",{class:"wb-l"},[h("span",{text:t}),e]);
  const town=h("select",{},L.map(t=>h("option",{value:t[0],text:`${t[2]} · ${t[1]}`}))),show=h("select",{},[["forecast","Forecast"],["snow","Snow chances"]].map(([v,t])=>h("option",{value:v,text:t}))),color=h("select",{},[["navy","Navy"],["white","White"]].map(([v,t])=>h("option",{value:v,text:t})));
  town.value=(L.find(t=>t[3]===mine)||L.find(t=>t[0]==="buffalo-ny")||L[0])[0];
  const code=h("textarea",{class:"wb-code",readonly:true,rows:"8",spellcheck:"false","aria-label":"Code to paste",onclick(){code.select()}}),say=h("p",{class:"note",role:"status"}),fr=h("iframe",{width:"340",height:"270",title:"Preview of the weather box",class:"wb-fr"});
  const upd=()=>{const q=`box.html?town=${town.value}${show.value==="snow"?"&show=snow":""}${color.value==="white"?"&color=white":""}`,t=L.find(x=>x[0]===town.value);fr.src=q;say.textContent="";
    code.value=`<iframe src="${SITE}${q.replace(/&/g,"&amp;")}" width="340" height="270" style="border:0;max-width:100%" loading="lazy" title="${t[1]}, ${t[2]} weather from Communicate Weather"></iframe>`};
  [town,show,color].forEach(s=>s.addEventListener("change",upd));upd();
  const line=w=>{const i=h("i");i.style.width=w+"%";return i};
  app.append(h("div",{class:"wb-g"},[h("section",{class:"wk"},[h("h3",{text:"Make yours"}),lab("Town",town),lab("Show",show),lab("Color",color),lab("Your code",code),
      h("button",{class:"fsb",type:"button",text:"Copy code",async onclick(){try{await navigator.clipboard.writeText(code.value);say.textContent="Copied. Paste it into your page's HTML."}catch(e){code.focus();code.select();say.textContent="Press Ctrl+C (or Cmd+C) to copy the selected code."}}}),say]),
    h("section",{class:"wk"},[h("h3",{text:"How it looks on a page"}),h("p",{class:"ptl-sub",text:"Example page, not a real website"}),h("div",{class:"wb-ex"},[h("div",{class:"wb-tx","aria-hidden":"true"},[92,86,90,57,0,89,92,81].map(line)),fr]),h("p",{class:"note",text:"The box updates by itself, and tapping it opens the full forecast here. It's free, shows no ads and doesn't track your visitors. Please leave the logo and link on. Not for emergency use: for warnings, see the National Weather Service."})])]))};
})();
