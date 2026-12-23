"""Hurricane Hunter flights for the Tropical page, from the National Hurricane Center's public archive of aircraft reports.

https://www.nhc.noaa.gov/archive/recon/{year}/ : AHONT1/AHOPN1 = flight data every 30 seconds (HDOB), REPNT2/REPPN2 = vortex
messages (center fixes), REPNT3/REPPN3 = dropsondes. Formats: the National Hurricane Operations Plan, appendix G.
"""
import datetime as dt, html, math, re, requests
from concurrent.futures import ThreadPoolExecutor

B = "https://www.nhc.noaa.gov/archive/recon"
DIRS = {"al": ("AHONT1", "REPNT2", "REPNT3"), "ep": ("AHOPN1", "REPPN2", "REPPN3"), "cp": ("AHOPN1", "REPPN2", "REPPN3")}
PLANE = {"AF": "Air Force WC-130J", "NOAA2": "NOAA P-3", "NOAA3": "NOAA P-3", "NOAA9": "NOAA jet"}
_S = requests.Session()

def _files(year, d, t0, t1):
    r = _S.get(f"{B}/{year}/{d}/", timeout=40)
    if r.status_code != 200: return []
    out = []
    for n in sorted(set(re.findall(rf'({d}-[A-Z]+\.\d{{12}}\.txt)"', r.text))):
        t = dt.datetime.strptime(n.split(".")[1], "%Y%m%d%H%M")
        if t0 <= t <= t1: out.append((t, f"{B}/{year}/{d}/{n}"))
    return out

def _texts(L):
    def one(x):
        for _ in range(2):
            try:
                r = _S.get(x[1], timeout=25)
                if r.status_code == 200: return x[0], html.unescape(r.text).replace("\r", "")
            except Exception: pass
        return x[0], ""
    with ThreadPoolExecutor(8) as p: return [x for x in p.map(one, L) if x[1]]

num = lambda s: int(s) if re.fullmatch(r"[+-]?\d+", s) else None
def _deg(s): v = int(s[:-3]) + int(s[-3:-1]) / 60; return round(v if s[-1] in "NE" else -v, 3)
def _near(day, hh, mi, ref, ss=0):
    """Date for a day-of-month and time: the one closest to when the message was sent."""
    c = []
    for m in (-1, 0, 1):
        y, mo = ref.year, ref.month + m; y, mo = (y - 1, 12) if mo < 1 else (y + 1, 1) if mo > 12 else (y, mo)
        try: c.append(dt.datetime(y, mo, day, hh, mi, ss))
        except ValueError: pass
    return min(c, key=lambda x: abs(x - ref))
Z = lambda t: int(t.replace(tzinfo=dt.timezone.utc).timestamp() // 60)          # times are stored as minutes since 1970

def hdob(text, name, F):
    """Adds a flight-data message to F[mission] = {time: row}. Row: [minute, lat, lon, wind dir, wind kt, surface pressure mb, temp C, dew point C, surface wind kt]."""
    m = re.search(r"^(\S+) +(\S+) +(\S+) +HDOB +\d+ +(\d{8})", text, re.M)
    if not m or m[3].upper() != name: return
    day = dt.datetime.strptime(m[4], "%Y%m%d"); R = F.setdefault((m[1], m[2]), {}); last = None
    for l in text.splitlines():
        p = l.split()
        if len(p) != 13 or not re.fullmatch(r"\d{6}", p[0]) or not re.fullmatch(r"\d{4}[NS]", p[1]) or not re.fullmatch(r"\d{5}[EW]", p[2]): continue
        t = day + dt.timedelta(hours=int(p[0][:2]), minutes=int(p[0][2:4]), seconds=int(p[0][4:]))
        if last and t < last - dt.timedelta(hours=12): t += dt.timedelta(days=1)                    # the message ran past midnight
        last = t
        q = p[12]; pos_bad, met = q[0] in "13", q[1] if len(q) > 1 else "0"                         # quality flags: position; 1/4 temperature, 2/4/5... wind, 3/5 surface wind
        if pos_bad: continue
        fl = num(p[3]); fl = None if fl is None else (fl / 10 + 1000 if fl < 2000 else fl / 10)
        sp = num(p[5]); sp = None if sp is None or fl is None or fl < 550 else (sp / 10 + 1000 if sp < 2000 else sp / 10)   # above ~550 mb this column is not surface pressure
        T, Td = num(p[6]), num(p[7]); T = None if T is None or met in "1459" else T / 10; Td = None if Td is None or T is None else min(Td / 10, T)
        wd, ws = num(p[8][:3]), num(p[8][3:])
        if met in "2469": wd = ws = None
        sf = num(p[10])
        if met in "3569": sf = None
        R[t] = [Z(t), _deg(p[1]), _deg(p[2]), wd, ws, sp, T, Td, sf]

def vortex(text, sent, bb):
    """One center fix from a vortex data message."""
    if not re.search(rf"VORTEX DATA MESSAGE\s+{bb}", text): return None
    a = re.search(r"^A\. (\d\d)/(\d\d):(\d\d)", text, re.M); b = re.search(r"^B\. ([\d.]+) deg ([NS]) 0*([\d.]+) deg ([EW])", text, re.M); u = re.search(r"^U\. (\S+) (\S+) .*?OB (\d+)", text, re.M)
    if not a or not b or not u: return None
    d = re.search(r"^D\. (?:EXTRAP )?(\d+) mb", text, re.M); f = re.search(r"^F\. (.+)$", text, re.M); g = re.search(r"^G\. (.+)$", text, re.M); w = re.search(r"MAX FL WIND (\d+) KT", text)
    i = text.index("VORTEX DATA MESSAGE")
    eye = None
    if g and re.match(r"C\d+$", g[1].strip()): eye = round(int(g[1].strip()[1:]) * 1.15078)
    return {"t": Z(_near(int(a[1]), int(a[2]), int(a[3]), sent)), "lat": round(float(b[1]) * (1 if b[2] == "N" else -1), 2), "lon": round(float(b[3]) * (1 if b[4] == "E" else -1), 2),
            "mb": int(d[1]) if d else None, "ex": bool(re.search(r"^D\. EXTRAP", text, re.M)), "eye": f[1].strip().capitalize() if f and f[1].strip() != "NA" else None, "mi": eye, "kt": int(w[1]) if w else None,
            "ac": u[1], "ms": u[2], "ob": int(u[3]), "raw": "\n".join(x.strip() for x in text[i:].splitlines() if x.strip() and "$$" not in x)}

def _prs(s): v = int(s); return v + 1000 if v < 100 else v
def sonde(text, sent, name):
    """One dropsonde (TEMP DROP code): levels [[mb, temp C, dew point C]], winds [[mb, dir, kt]]."""
    h = re.search(r"^61616 +(\S+) +(\S+) +(\S+) +OB +(\d+)", text, re.M)
    if not h or h[3].upper() != name or "XXAA" not in text: return None
    a = text[text.index("XXAA"):].split("=")[0].split(); s = re.search(r"SPG (\d{4})([NS])(\d{5})([EW]) (\d{6})", re.sub(r"\n", "", text)) or re.search(r"REL (\d{4})([NS])(\d{5})([EW]) (\d{6})", re.sub(r"\n", "", text))
    if not s or "XXBB" not in text: return None
    day = int(a[1][:2]) - 50
    if day < 1: return None                              # (day + 50 means winds in knots, which these always are)
    hh = s[5]; t = _near(day, int(hh[:2]), int(hh[2:4]), sent)
    if abs(t - sent) > dt.timedelta(hours=12): t += dt.timedelta(days=1 if t < sent else -1)
    b = text[text.index("XXBB"):].split("31313")[0].split(); k = b.index("21212") if "21212" in b else len(b)
    L, W = [], []
    for q, r in zip(b[5:k:2], b[6:k:2]):
        if not re.fullmatch(r"\d{5}", q) or not re.fullmatch(r"\d{5}", r): continue
        T = int(r[:3]) / 10 * (-1 if int(r[2]) % 2 else 1); d = int(r[3:]); L.append([_prs(q[2:]), round(T, 1), round(T - (d / 10 if d <= 50 else d - 50), 1)])
    for q, r in zip(b[k + 1::2], b[k + 2::2]):
        if not re.fullmatch(r"\d{5}", q) or not re.fullmatch(r"\d{5}", r): continue
        d, v = int(r[:3]), int(r[3:]); W.append([_prs(q[2:]), d - d % 5, v + 100 * (d % 5)])
    if not L: return None
    where = re.search(r"\b(EYEWALL(?: +\d{3})?|CENTER|EYE|RAINBAND|MAXWINDBAND|MXWNDBND(?: +\d{3})?)\b", text); w = None
    if where:
        x = where[1].split(); w = {"CENTER": "Center", "EYE": "Eye", "EYEWALL": "Eyewall", "RAINBAND": "Rain band"}.get(x[0], "Strongest winds")
        if len(x) > 1: w = ["North", "Northeast", "East", "Southeast", "South", "Southwest", "West", "Northwest"][round(int(x[1]) / 45) % 8] + " " + w.lower()
    sg = lambda v, h_: round((int(v) / 100) * (1 if h_ in "NE" else -1), 2)
    sfc = "00" + str(L[0][0])[-3:] in b[5:6] or b[5].startswith("00")                     # group 00PPP = the sensor reached the surface
    return {"t": Z(t), "lat": sg(s[1], s[2]), "lon": sg(s[3], s[4]), "at": w, "sfc": bool(sfc), "lv": L, "wn": W, "ac": h[1], "ms": h[2], "ob": int(h[4])}

def storm(sid, name, now, hours=36, most=6):
    """Every flight into one storm in the last `hours`: {"flights": [...], "fixes": [...]}. None if no plane has flown."""
    name, bb, t0 = name.upper(), sid.upper(), now - dt.timedelta(hours=hours); D = DIRS[sid[:2]]
    H, V, S = (_files(now.year, d, t0 - (dt.timedelta(hours=48) if i == 1 else dt.timedelta(0)), now) for i, d in enumerate(D))
    F, fixes, drops = {}, {}, {}
    for _, x in _texts(H): hdob(x, name, F)
    for t, x in _texts(V):
        v = vortex(x, t, bb)
        if v: fixes[(v["ac"], v["ms"], v["ob"])] = v                                      # a corrected message replaces the first one
    for t, x in _texts(S):
        d = sonde(x, t, name)
        if d: drops[(d["ac"], d["ms"], d["ob"])] = d
    fl = []
    for (ac, ms), R in F.items():
        T = [R[k] for k in sorted(R)]
        if len(T) < 20: continue
        fl.append({"ac": ac, "ms": ms, "type": PLANE.get(ac) or PLANE.get(ac[:2], "Aircraft"), "t0": T[0][0], "t1": T[-1][0], "kt": max([r[4] or 0 for r in T]), "d": T,
                   "drops": [{k: v for k, v in d.items() if k not in ("ac", "ms")} for q, d in sorted(drops.items(), key=lambda q: q[1]["t"]) if q[:2] == (ac, ms)]})
    fl.sort(key=lambda f: -f["t1"])
    if not fl and not fixes: return None
    return {"id": sid, "at": Z(now), "flights": fl[:most], "fixes": sorted(fixes.values(), key=lambda v: v["t"])}
