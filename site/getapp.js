// The get-the-app page (communicatewx.com/app): starts on the steps for this phone, with an iPhone / Android switch to see the other one. Also runs app-added.html.
{
const app=matchMedia("(display-mode: standalone)").matches||navigator.standalone;
if(document.body.dataset.added){try{localStorage.setItem("cwxapp1.added",String(Date.now()))}catch(e){}}
else if(app)location.replace("phone.html");
else{
  const ua=navigator.userAgent,ios=/iPhone|iPad|iPod/.test(ua)||navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1,and=/Android/.test(ua),inapp=/FBAN|FBAV|FB_IAB|Instagram|TikTok|musical_ly|Bytedance|Snapchat|Twitter/i.test(ua);
  const $=id=>document.getElementById(id),all=q=>document.querySelectorAll(q);let bip=null,ph=and?"menu":"ios",top=inapp&&(ios||and)?"inapp":ios||and?"":"desk";
  // top = the box above the switch, ph = the phone picked in the switch
  const draw=()=>{const steps=top!=="inapp"&&top!=="done";$("pick").hidden=!steps;all("[data-ph]").forEach(b=>b.setAttribute("aria-pressed",b.dataset.ph===ph));
    all("[data-for]").forEach(e=>{const k=e.dataset.for;e.hidden=k==="ios"||k==="menu"?!steps||k!==ph:k!==top||k==="prompt"&&ph!=="menu"})},show=k=>{top=k;draw()};draw();
  all("[data-ph]").forEach(b=>b.onclick=()=>{ph=b.dataset.ph;draw()});
  addEventListener("beforeinstallprompt",e=>{e.preventDefault();bip=e;if(and&&!inapp)show("prompt")});
  addEventListener("appinstalled",()=>show("done"));
  $("inst").onclick=async()=>{const e=bip;if(!e)return show("");bip=null;e.prompt();const r=await e.userChoice.catch(()=>({}));if(r.outcome!=="accepted")show("")};
  $("copy").onclick=()=>(navigator.clipboard?navigator.clipboard.writeText("https://communicatewx.com/app"):Promise.reject()).then(()=>$("copy").textContent="Copied",()=>$("copy").textContent="communicatewx.com/app")}
if("serviceWorker"in navigator&&location.protocol==="https:")navigator.serviceWorker.register("sw.js").catch(()=>{});
}
