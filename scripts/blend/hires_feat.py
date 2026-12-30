# features for the short-range model, the same code for training and live
import numpy as np
def wet(t,d):           # wet-bulb temperature (C) from temperature and dew point (C), Stull
    rh=100*np.exp(17.625*d/(243.04+d)-17.625*t/(243.04+t));rh=np.clip(rh,5,100)
    return t*np.arctan(.151977*(rh+8.313659)**.5)+np.arctan(t+rh)-np.arctan(rh-1.676331)+.00391838*rh**1.5*np.arctan(.023101*rh)-4.686035
def dew(t,rh):
    g=np.log(np.clip(rh,1,100)/100)+17.625*t/(243.04+t);return 243.04*g/(17.625-g)
def dewq(q,p):
    e=np.clip(q,1e-6,1)*p/(.622+.378*np.clip(q,1e-6,1));g=np.log(e/6.112);return 243.04*g/(17.625-g)
STAT=("oro","oro5","oro15","oro41","oromax","oromin","land","gx","gy","lat","lon")
def step(get,P,h,hour,doy,acc=True):
    """get(name) -> values at hour h, or None. acc: the 6 hours ending at h. Returns {feature: values}."""
    n=len(P["lat"]);nan=np.full(n,np.nan,"f4");F={}
    g=lambda k:(lambda v:nan if v is None else v)(get(k,h));K=273.15
    d6=lambda k:(np.maximum(g(k)-(get(k,h-6) if h>6 and get(k,h-6) is not None else 0),0) if get(k,h) is not None and(h<=6 or get(k,h-6) is not None) else nan)
    for m in"hgai":
        t,d=g(m+"_t2")-K,g(m+"_d2")-K;F[m+"t"]=t;F[m+"d"]=d;F[m+"w"]=wet(t,d)
    for k in("h_t2m","h_t2w"):F[k]=g("h_t2")-g(k)
    F["hu"]=g("h_u");F["hv"]=g("h_v");F["hg"]=g("h_gu");F["gg"]=g("g_gu");F["hcl"]=g("h_cl");F["hpbl"]=g("h_pbl");F["hcape"]=g("h_cape");F["hrefm"]=g("h_refcm")
    T=np.stack([F[m+"t"] for m in"hgai"]);F["tm"]=np.nanmean(T,0);F["tsd"]=np.nanstd(T,0);F["wm"]=np.nanmean(np.stack([F[m+"w"] for m in"hgai"]),0)
    if acc:
        for m,s in(("h",1),("g",1),("a",1),("i",1000)):F[m+"p"]=d6(m+"_tp")*s
        F["hpm"]=d6("h_tpm");F["hpw"]=d6("h_tpw");F["hpx"]=d6("h_tpx")
        for k,s in(("h_we",1),("h_fz",1),("h_as",1000)):F[k]=d6(k)*s
        F["asf"]=d6("a_sf");F["isf"]=d6("i_sf")*1000;F["gcs"]=g("g_cs")
        S=np.stack([F[m+"p"] for m in"hgai"]);F["pm"]=np.nanmean(S,0);F["px"]=np.nanmax(S,0);F["pn"]=np.nanmin(S,0)
        for l,p in((925,925.),(850,850.),(700,700.)):
            ht,hd=g(f"h_t{l}")-K,g(f"h_d{l}")-K;gt=g(f"g_t{l}")-K;gd=dew(gt,g(f"g_r{l}"));at=g(f"a_t{l}")-K;ad=dewq(g(f"a_q{l}"),p);it=g(f"i_t{l}")-K
            F[f"ht{l}"]=ht;F[f"gt{l}"]=gt;F[f"at{l}"]=at;F[f"it{l}"]=it;F[f"tm{l}"]=np.nanmean(np.stack([ht,gt,at,it]),0)
            F[f"wm{l}"]=np.nanmean(np.stack([wet(ht,hd),wet(gt,gd),wet(at,ad)]),0)
        F["wmax"]=np.nanmax(np.stack([F[f"wm{l}"] for l in(925,850,700)]),0)
        # how dry and mild it was before the precipitation: that is what cools the air
        if h>6:
            b=lambda m,k:(lambda v:nan if v is None else v)(get(f"{m}_{k}",h-6))-K
            F["dt"]=np.nanmean(np.stack([F[m+"t"]-b(m,"t2") for m in"hg"]),0);F["w0"]=np.nanmean(np.stack([wet(b(m,"t2"),b(m,"d2")) for m in"hg"]),0)
        else:F["dt"]=nan;F["w0"]=nan
        F["w850"]=np.hypot(g("h_u850"),g("h_v850"));F["up"]=g("h_u850")*P["gx"]+g("h_v850")*P["gy"];F["w700"]=g("h_w700")
        F["fr"]=np.nanmean(np.stack([np.where(F["hp"]>.3,F["h_we"]/np.maximum(F["hp"],.3),np.nan),np.where(F["ap"]>.3,F["asf"]/np.maximum(F["ap"],.3),np.nan),np.where(F["ip"]>.3,F["isf"]/np.maximum(F["ip"],.3),np.nan)]),0)
    for k in STAT:F[k]=P[k]
    F["v5"]=P["oro"]-P["oro15"];F["v41"]=P["oro"]-P["oro41"];F["lead"]=np.full(n,h,"f4");F["sh"]=np.full(n,np.sin(np.pi*hour/12),"f4");F["ch"]=np.full(n,np.cos(np.pi*hour/12),"f4");F["cy"]=np.full(n,np.cos(2*np.pi*(doy-15)/365),"f4")
    return {k:np.asarray(v,"f4") for k,v in F.items()}
PLAIN=("lat","lon","sh","ch","lead")        # left out of the snowfall model
# the odds of snow in 24 hours: four 6 h steps and our own snowfall, summed up for one spot
SUM=("px","pm","hp","gp","ap","h_as","gcs","asf","wm","tm","w0","wmax","tm925","ht","gt","at","hw","gw","aw","fr","up","tsd")
def odds(g,ours,oro,v41,lead,have):
    """g(name) -> (spots, 4 steps); ours: our inches in the 24 hours; have: models in this version. Returns {feature: values}."""
    s=lambda k:np.nan_to_num(g(k));W=s("px")+1e-3;t=W.sum(1);wa=lambda k:(s(k)*W).sum(1)/t;n=len(ours);no=np.full(n,np.nan)
    D=dict(ours=ours,hr=s("h_as").sum(1)/25.4,gf=(s("gp")*s("gcs")).sum(1)/2.54 if "g" in have else no,ai=s("asf").sum(1)/2.54 if "a" in have else no)
    D.update({k:s(k).sum(1) for k in("hp","gp","ap","px","pm")});D.update({k:wa(k) for k in("wm","tm","w0","wmax","tm925","ht","gt","at","hw","gw","aw","fr","up","tsd")});D.update(v41=v41,oro=oro)
    M=np.stack([D["hr"],D["gf"],D["ai"]]);D.update(d_hr=ours-D["hr"],d_ai=D["ai"]-ours,d_gf=D["gf"]-ours,mx=np.nanmax(M,0),mn=np.nanmin(M,0),lead=np.full(n,lead))
    return {k:np.asarray(v,"f4") for k,v in D.items()}
ODDS=("hi","p3","p6","p12")
# snowfall also looks at the 6 hours before and after, how much falls in the whole 24 hours, and how fluffy each model makes its snow
NEAR=("px","wm","tm","gp","asf","tm925")
def near(F,S,j):
    """F: the step's own features; S: the 24 hours' four steps {name: values}; j: which of them this one is. Adds to F."""
    nan=np.full(len(F["px"]),np.nan,"f4");Z=[np.nan_to_num(s["px"]) for s in S]
    for a,i in(("b_",j-1),("n_",j+1)):
        for k in NEAR:F[a+k]=S[i][k] if 0<=i<4 else nan
    r=lambda p,s:np.where(np.nan_to_num(p)>.5,s/np.maximum(p,.5),np.nan).astype("f4")
    F["px24"]=sum(Z);F["px0"]=sum(Z[:j],0*Z[0]);F["g_r"]=np.where(np.nan_to_num(F["gp"])>.5,F["gcs"],np.nan);F["a_r"]=r(F["ap"],F["asf"]);F["h_r"]=r(F["hp"],F["h_as"]);F["ga_r"]=np.fmax(F["g_r"],F["a_r"])
    return F
