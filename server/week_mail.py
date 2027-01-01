"""The Week Ahead: draws one member's copy of the Sunday email. server/week.py sends it.
  python server/week_mail.py FOLDER OUT.html [--name Alex] [--town "Hampton, VA" --at 37.03,-76.35]     a preview; FOLDER has issue.json and the pictures"""
import argparse,datetime as dt,html,json,pathlib,time,urllib.request
e=html.escape
B="font-family:Barlow,Arial,Helvetica,sans-serif;";H="font-family:'Barlow Condensed','Arial Narrow',Arial,sans-serif;font-weight:bold;"
def p(t,s=""):
    c=dict(x.split(":",1) for x in s.split(";") if x)
    if "margin-top" in c: c["margin"]=c.pop("margin-top")+" 0 0"
    return '<p style="'+";".join(f"{k}:{v}" for k,v in ({"margin":"10px 0 0"}|c).items())+f'">{t}</p>'
h=lambda t,z:f'<div style="{H}font-size:{z}px;line-height:1.12;color:#f4f8fc">{e(t)}</div>'
label=lambda t:f'<table width="100%" cellpadding="0" cellspacing="0" style="margin:36px 0 14px"><tr><td style="border-top:3px solid #f2a900;padding-top:10px;font-size:15px;font-weight:bold;color:#f2a900">{e(t)}</td></tr></table>'
small="font-size:14px;color:#9db0c5;"
sure=lambda s:p(f'<b style="color:#f4f8fc">How sure I am: {e(s["sure"])}.</b> {e(s["why"])}')
when=lambda t:p(e(t),"margin-top:6px;font-size:16px;color:#f2a900;font-weight:bold")
box=lambda x:f'<table width="100%" cellpadding="0" cellspacing="0"><tr><td bgcolor="#142a44" style="background:#142a44;border-radius:20px;padding:18px 20px">{x}</td></tr></table>'
# two boxes side by side on computers, stacked on phones, without needing a style sheet
pair=lambda x,y:'<div style="font-size:0;margin:0 -6px">'+"".join(f'<div style="display:inline-block;width:calc((480px - 100%)*480);min-width:50%;max-width:100%;vertical-align:top"><div style="padding:6px">{box(z)}</div></div>' for z in (x,y))+'</div>'
def get(u):
    """Weather only: nothing about a member but the town's map position ever goes out."""
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"weather-newsletter"}),timeout=25))
def icon(t):
    t=t.split(" then ")[0].lower()
    for k,w in (("storm","thunder"),("snow","snow"),("rain","rain"),("rain","shower"),("rain","drizzle"),("partly","partly"),("partly","mostly sunny"),("partly","mostly clear"),("cloud","cloud")):
        if w in t: return k
    return "sun"
BLEND=[0,None,None]
def blend():
    """(run, its two text files) of the newest full-length National Blend run. They are big and the same for everyone, so they are kept for an hour."""
    if time.time()-BLEND[0]<3600: return BLEND[1:]
    now=dt.datetime.now(dt.timezone.utc);BLEND[:]=[0,None,None]
    for back in range(2,26):
        run=(now-dt.timedelta(hours=back)).replace(minute=0,second=0,microsecond=0)
        if run.hour not in (1,7,13,19): continue
        try: BLEND[:]=[time.time(),run,[urllib.request.urlopen(f"https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{run:%Y%m%d}/{run:%H}/text/blend_{k}tx.t{run:%H}z",timeout=60).read() for k in ("nbe","nbx")]];break
        except OSError: continue
    return BLEND[1:]
def nbm(stations):
    """{(date, "hi"/"lo"): (temp, rain chance, sky)} for days past the Weather Service's seven-day forecast."""
    run,txt=blend()
    for st in stations if run else []:
        got={}
        for t in txt:
            i=t.find(f"\n {st} ".encode())
            if i<0: continue
            R={l[1:4].strip():[int(x) if x.lstrip("-").isdigit() else None for x in l[5:].replace("|"," ").split()] for l in t[i+1:i+8000].decode("ascii","replace").split("\n")[1:26]}
            for f,v,r,c in zip(R["FHR"],R["TXN"],R["P12"],R["SKY"]):
                e_=run+dt.timedelta(hours=f);day=e_.date()-dt.timedelta(days=1)        # 00Z ends the day before; 12Z ends that day's night
                got[(day.isoformat(),"hi" if e_.hour==0 else "lo")]=(v,r,c)
        if got: return got
    return {}
def forecast(at,date):
    """(the town's seven days, whether the National Blend filled the last ones). Raises when the Weather Service doesn't answer: nothing is ever made up."""
    pt=get(f"https://api.weather.gov/points/{at}")["properties"];P=get(pt["forecast"])["properties"]["periods"]
    day0=dt.datetime.strptime(date,"%A, %B %d, %Y").date().isoformat();rows=[];blended=False
    for i,q in enumerate(P):
        if q["isDaytime"] and q["startTime"][:10]>=day0 and len(rows)<7:
            lo=P[i+1]["temperature"] if i+1<len(P) else None;rows.append((dt.date.fromisoformat(q["startTime"][:10]).strftime("%A"),q["shortForecast"],q["probabilityOfPrecipitation"]["value"] or 0,q["temperature"],lo))
    assert rows,"no forecast days"
    if len(rows)<7 or rows[-1][4] is None:
        N=nbm([x["properties"]["stationIdentifier"] for x in get(pt["observationStations"])["features"][:8]]);d0=dt.date.fromisoformat(day0);key=lambda i,k:N.get(((d0+dt.timedelta(days=i)).isoformat(),k))
        if rows[-1][4] is None and key(len(rows)-1,"lo"): rows[-1]=rows[-1][:4]+(key(len(rows)-1,"lo")[0],)
        for i in range(len(rows),7):
            x=key(i,"hi")
            if not x: break
            v,r,c=x;lo=key(i,"lo")
            rows.append(((d0+dt.timedelta(days=i)).strftime("%A"),("Chance of rain" if v>40 else "Chance of rain or snow") if r>=30 else "Mostly Sunny" if c<35 else "Partly Sunny" if c<70 else "Mostly Cloudy",r,v,lo[0] if lo else None));blended=True
    return rows,blended
def draw(d,name="",town="",week=None,link="",preview=False):
    """{"subject", "html", "text", "pics"}: pics are the pictures to attach, in cid:attN order. d is issue.json, week is what forecast() gave."""
    pics=[]
    def src(n):
        if n not in pics: pics.append(n)
        return n if preview else f"cid:att{pics.index(n)}"
    img=lambda n,alt:f'<img src="{src(n+".png")}" width="548" alt="{e(alt)}" style="display:block;width:100%;height:auto;border:0;border-radius:16px;margin-top:16px">'
    T=[];sources=d["sources"];hi="Good morning"+(", "+name if name else "");place=town
    if town and week:
        rows,blended=week
        if blended: sources=sources.replace("Your town’s forecast: National Weather Service.","Your town’s forecast: National Weather Service, with its National Blend of Models for the last days.")
        wet=[r for r in rows if r[2]>=30];warm=max(rows,key=lambda r:r[3])
        say=(f"The first day with a real chance of rain or snow is {wet[0][0]}, at {wet[0][2]}%." if wet else "No day has more than a 30% chance of rain or snow.")+f" {warm[0]} is the warmest, near {warm[3]}°."
        tb="".join(f'<tr><td width="48" style="border-top:1px solid #27405e;padding:8px 8px 8px 0"><img src="{src(icon(f)+".png")}" width="40" height="40" alt="" style="display:block;border:0"></td><td style="border-top:1px solid #27405e;padding:8px 8px 8px 0;font-size:16px;line-height:1.35"><b style="color:#f4f8fc">{n}</b><br>{e(f)}{f", {r}%" if r>=15 else ""}</td><td align="right" style="border-top:1px solid #27405e;padding:8px 0;white-space:nowrap;{H}font-size:24px;color:#f4f8fc">{x}°<span style="color:#9db0c5">{f" / {l}°" if l is not None else ""}</span></td></tr>' for n,f,r,x,l in rows)
        town=label(f"Your week in {place}")+box(p(e(say),"margin:0 0 14px;color:#f4f8fc")+f'<table width="100%" cellpadding="0" cellspacing="0">{tb}</table>')
        T+=[f"YOUR WEEK IN {place.upper()}\n{say}\n"+"\n".join(f"{n}: {f}, {x}°"+(f" / {l}°" if l is not None else "") for n,f,r,x,l in rows)]
    else:
        ask=f"The forecast for {place} didn’t load this morning. You can see it any time at weather.gov." if place else "Pick your town, and this spot will have your own forecast every Sunday."
        go=f'<table cellpadding="0" cellspacing="0" style="margin-top:14px"><tr><td bgcolor="#f2a900" style="border-radius:99px;padding:12px 24px"><a href="{e(link)}" style="{H}font-size:19px;color:#111;text-decoration:none">Pick my town</a></td></tr></table>' if link and not place else ""
        town=label(f"Your week in {place}" if place else "Your town goes here")+box(p(e(ask),"margin:0;color:#f4f8fc")+go);T+=[ask+(" "+link if go else "")]
    L=d["lead"]
    o=p(e(hi)+".","margin:0;font-size:22px;font-weight:bold;color:#f4f8fc")+p(e(d["intro"]))+town
    o+=label("The big story")+h(L["head"],38)+when(L["when"])+"".join(p(e(t)) for t in L["text"])+sure(L)+img(L["img"],L["alt"])+p(e(L["cap"]),small)
    o+=label("Also on my map")+pair(*[h(s["head"],24)+when(s["when"])+p(e(s["text"]),"font-size:16px")+p(f'<b style="color:#f4f8fc">How sure I am: {e(s["sure"])}.</b> {e(s["why"])}',"font-size:16px") for s in d["also"]])
    o+=label("The number this week")+h(d["number_big"],64)+p(e(d["number_text"]))+img(d["number_img"],d["number_alt"])+p(e(d["number_cap"]),small)
    o+=label("What changed since last Sunday")+pair(h("Last Sunday",24)+p(e(d["then"]),"font-size:16px"),h("Now",24)+p(e(d["now"]),"font-size:16px"))
    o+=label("Looking further out")+h(d["later_head"],30)+p(e(d["later"]))
    o+=f'<table width="100%" cellpadding="0" cellspacing="0" style="margin-top:36px;border-top:1px solid #27405e"><tr><td width="84" style="padding-top:20px"><img src="{src("wyatt.jpg")}" width="68" height="68" alt="Wyatt" style="display:block;border:0;border-radius:34px"></td><td style="padding-top:20px">{p("Thanks for being a member. Questions about this forecast? Just reply.","margin:0")}{p("<b>Wyatt</b>, CommunicateWeather","margin-top:4px;color:#f4f8fc")}</td></tr></table>'
    foot="You get this every Sunday because you joined The Week Ahead on Buy Me a Coffee. You can cancel there any time."
    o+=p(e(sources)+"<br><br>For warnings, always follow the National Weather Service and your local officials.<br><br>"+foot+(f'<br><a href="{e(link)}" style="color:#f2a900">Change your name or town, or stop these emails</a>' if link else "")+"<br>CommunicateWeather LLC, 110 Coliseum Crossing Unit 790, Hampton, VA 23666",small+"margin-top:28px")
    strip=f'<table width="100%" cellpadding="0" cellspacing="0" bgcolor="#f2a900"><tr><td style="{B}padding:9px 24px;font-size:15px;font-weight:bold;color:#0a1b30">{e(d["date"])}</td><td align="right" style="{B}padding:9px 24px 9px 0;font-size:15px;font-weight:bold;color:#0a1b30;white-space:nowrap">Issue {d["number"]}</td></tr></table>'
    mast=f'<img src="{src("mast.png")}" width="600" alt="The Week Ahead, by CommunicateWeather" style="display:block;width:100%;height:auto;border:0">'
    page=(f'<div style="background:#050d18"><table width="100%" cellpadding="0" cellspacing="0" bgcolor="#050d18"><tr><td align="center"><table width="100%" cellpadding="0" cellspacing="0" bgcolor="#0b1a2c" style="max-width:600px;text-align:left;background:#0b1a2c"><tr><td>{mast}</td></tr><tr><td>{strip}</td></tr><tr><td style="{B}padding:26px 24px 30px;font-size:17px;line-height:1.5;color:#d3deea">{o}</td></tr></table></td></tr></table></div>')
    T=["THE WEEK AHEAD\n"+d["date"]+f', issue {d["number"]}',hi+".\n"+d["intro"]]+T+["THE BIG STORY\n"+L["head"]+" ("+L["when"]+")\n"+"\n".join(L["text"])+f'\nHow sure I am: {L["sure"]}. {L["why"]}',"ALSO ON MY MAP"]+[f'{s["head"]} ({s["when"]})\n{s["text"]}\nHow sure I am: {s["sure"]}. {s["why"]}' for s in d["also"]]+["THE NUMBER THIS WEEK: "+d["number_big"]+"\n"+d["number_text"],"WHAT CHANGED\nLast Sunday: "+d["then"]+"\nNow: "+d["now"],"LOOKING FURTHER OUT: "+d["later_head"]+"\n"+d["later"],"Thanks for being a member. Questions about this forecast? Just reply.\nWyatt, CommunicateWeather",sources,"For warnings, always follow the National Weather Service and your local officials.",foot+("\nChange your name or town, or stop these emails: "+link if link else "")+"\nCommunicateWeather LLC, 110 Coliseum Crossing Unit 790, Hampton, VA 23666"]
    s=d["subject"];return {"subject":name+", "+s if name else s[0].upper()+s[1:],"html":page,"text":"\n\n".join(T),"pics":pics}
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("folder");a.add_argument("out");a.add_argument("--name",default="");a.add_argument("--town",default="");a.add_argument("--at",default="");a=a.parse_args()
    d=json.loads((pathlib.Path(a.folder)/"issue.json").read_text());m=draw(d,a.name,a.town,forecast(a.at,d["date"]) if a.town else None,"https://communicatewx.com/week.html#example",True)
    pathlib.Path(a.out).write_text(m["html"]);print(m["subject"]);print(m["text"])
