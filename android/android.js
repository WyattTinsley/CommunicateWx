// ---- only in the Android app: prepare.py --android puts this after touch.js, inside phone.js's block.

// No Coffee tab here: Google Play only allows outside tips when all of the money reaches the person, and Buy Me a Coffee keeps a part.
TABS.splice(TABS.findIndex(t=>t[0]==="coffee"),1);PLACES2.splice(PLACES2.findIndex(p=>p[2]==="coffee"),1);delete PG.coffee;if(S.tab==="coffee")S.tab="today";

// Alerts with the app closed need Google's push service, which isn't set up yet. Until then the switch says so instead of pretending.
ACT.almon=()=>sheet("<h2>Not on Android yet</h2><p>Alerts that arrive while the app is closed are still being built for Android. For now, open the Alerts tab to see every warning for your places, and keep your phone's emergency alerts turned on.</p>");ALM.on=false;

window.cwxToast=toast;
// The phone's Back button: closes what is open, then goes back a screen. false means there is nothing left to close, so the app does.
window.cwxBack=()=>{if(TR){tourEnd();return true}if(!$("#sheet").hidden){close();return true}if(S.tab==="today"&&!S.sub)return false;if(history.state)history.back();else go({tab:"today",sub:""});return true};

// Android can put the widget on the home screen from inside the app
ACT.widget=()=>native("widget").catch(()=>sheet("<h2>Add the widget</h2><p>Touch and hold an empty spot on your home screen, tap Widgets, and look for CommunicateWeather.</p>"));
{const m=PG.more;PG.more=()=>m().replace('<section class="card" style="padding:4px 16px">',`$&${doRow("widget","addsq","y","Add the widget","Your town's weather on your home screen")}`)}

// Google Play's rules for things people post that others see: agree to the terms first, and a way to report one
{const s=sheet;sheet=h=>{const m=/^<h2>(.*?)<\/h2><p>(Reported .*?) by someone using the app\./.exec(h);
  if(m)h=h.replace('Add my report</button>',b=>`${b}<a class="btn q" href="mailto:CommunicateWx@gmail.com?subject=${encodeURIComponent("Problem with a report in the app")}&body=${encodeURIComponent(`${m[1].replace(/&amp;/g,"&")}. ${m[2]}, as of ${new Date().toUTCString()}.\n\nWhat's wrong with it: `)}">Report a problem with this</a>`);
  h=h.replace("Nobody checks these reports, so one can be wrong.","Reports aren't checked before they show, so one can be wrong.");
  if(h.includes("data-rep="))h+='<p class="mu">Only add what you really see. By adding a report you agree to the <a href="https://communicatewx.com/terms.html" target="_blank" rel="noopener">Terms of Use</a>.</p>';
  s(h)}}
