// The get-the-app page (communicatewx.com/app): shows the one way to install that fits this phone. Also runs app-added.html.
{
const app=matchMedia("(display-mode: standalone)").matches||navigator.standalone;
if(document.body.dataset.added){try{localStorage.setItem("cwxapp1.added",String(Date.now()))}catch(e){}}
else if(app)location.replace("phone.html");
else{
  const ua=navigator.userAgent,ios=/iPhone|iPad|iPod/.test(ua)||navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1,and=/Android/.test(ua),inapp=/FBAN|FBAV|FB_IAB|Instagram|TikTok|musical_ly|Bytedance|Snapchat|Twitter/i.test(ua);
  const show=k=>document.querySelectorAll("[data-for]").forEach(e=>e.hidden=e.dataset.for!==k),$=id=>document.getElementById(id);let bip=null,on=inapp&&(ios||and)?"inapp":ios?"ios":and?"menu":"desk";show(on);
  addEventListener("beforeinstallprompt",e=>{e.preventDefault();bip=e;if(and&&!inapp)show("prompt")});
  addEventListener("appinstalled",()=>show("done"));
  $("inst").onclick=async()=>{const e=bip;if(!e)return show(on);bip=null;e.prompt();const r=await e.userChoice.catch(()=>({}));if(r.outcome!=="accepted")show(on)};
  $("copy").onclick=()=>(navigator.clipboard?navigator.clipboard.writeText("https://communicatewx.com/app"):Promise.reject()).then(()=>$("copy").textContent="Copied",()=>$("copy").textContent="communicatewx.com/app")}
if("serviceWorker"in navigator&&location.protocol==="https:")navigator.serviceWorker.register("sw.js").catch(()=>{});
}
