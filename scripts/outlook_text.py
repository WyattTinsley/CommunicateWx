"""What the national forecasters wrote, for the NWS Outlooks page: one plain sentence or two per outlook day, word for word,
when it was issued and when the day ends. From api.weather.gov. A discussion with no plain sentence gives no quote (never a made-up one)."""
import re
from datetime import datetime, timedelta, timezone

JARGON = re.compile(r"\b(IVT|QPF|CAPE|MUCAPE|SRH|NAEFS|ECENS|ECMWF|AIFS|REFS|HREF|CAMs?|RRFS|EFI|hPa|mb|J/kg|kg/m|FFG|PWATs?|ERC|RH|D\d|Day[ s]\d|climatological|shortwave|isentropic|frontogene\w+|warm conveyor|antecedent|receptive|inherited|NASA)\b|\.{3}", re.I)

def sentences(t):
    return [s.strip() for s in re.split(r"(?<=[a-z0-9\")%][.!])\s+(?=[A-Z])", re.sub(r"\s+", " ", t)) if s.strip()]

def pick(t, want, n=1, top=330):
    """The first n plain sentences that say what we want."""
    got = [s for part in re.split(r"\n\s*\.\.\..*?\.\.\.\s*\n", t, flags=re.S) for s in sentences(part) if want.search(s) and not JARGON.search(s) and 40 <= len(s) <= top]
    return " ".join(got[:n])

def end_time(t, issued):
    """End of 'Valid 021200Z - 031200Z' or 'Valid 12Z Sat Jan 02 2027 - 12Z Sun Jan 03 2027'."""
    m = re.search(r"Valid\s+\d{6}Z\s*-\s*(\d\d)(\d\d)(\d\d)Z", t)
    if m:
        for k in range(0, 10):
            d = issued + timedelta(days=k)
            if d.day == int(m[1]): return d.replace(hour=int(m[2]), minute=int(m[3]), second=0, microsecond=0)
        return None
    m = re.search(r"Valid\s+\d\dZ.*?-\s*(\d\d)Z \w{3} (\w{3}) (\d\d) (\d{4})", t, re.S)
    return datetime.strptime(f"{m[4]} {m[2]} {m[3]} {m[1]}", "%Y %b %d %H").replace(tzinfo=timezone.utc) if m else None

def severe(t):
    m = re.search(r"\.\.\.SUMMARY\.\.\.\s*(.+?)(?:\n\s*\n|\n\.\.)", t, re.S)
    q = re.sub(r"\s+", " ", m[1]).strip() if m else ""
    return q if len(q) <= 420 else " ".join(sentences(q)[:2])

FLOOD = re.compile(r"flash flood|flooding", re.I); FIRE = re.compile(r"fires?\b.*(spread|danger|concern|threat|potential|risk)", re.I)
TEMP = re.compile(r"(above|below|near)[- ]normal temperatures (are|is|continue|remain)", re.I); PREC = re.compile(r"(above|below|near)[- ]normal precipitation (is|are|continues|remains)|active pattern", re.I)

def fetch(get):
    api, out = "https://api.weather.gov/products", {}
    def latest(kind, head, tries=12):
        for p in get(f"{api}/types/{kind}").json()["@graph"][:tries]:
            t = get(f"{api}/{p['id']}").json()["productText"]
            if head in t: return t, datetime.fromisoformat(p["issuanceTime"]).astimezone(timezone.utc)
        raise ValueError(f"no {head}")
    def put(key, q, issued, end):
        out[key] = {"q": q, "at": issued.strftime("%Y-%m-%dT%H:%MZ"), **({"end": end.strftime("%Y-%m-%dT%H:%MZ")} if end else {})}
    def one(name, fn):
        try: fn()
        except Exception as e: print("outlook text", name, type(e).__name__, str(e)[:100])
    def spc(d):
        p = get(f"{api}/types/SWO/locations/DY{d}").json()["@graph"][0]; t = get(f"{api}/{p['id']}").json()["productText"]
        at = datetime.fromisoformat(p["issuanceTime"]).astimezone(timezone.utc); put(f"spc{d}", severe(t), at, end_time(t, at))
    def ero():
        t, at = latest("QPF", "Excessive Rainfall Discussion"); parts = re.split(r"\n\s*Day (\d)(?: and Day \d)?\s*\n", t)
        for d, body in zip(parts[1::2], parts[2::2]): put(f"ero{d}", pick(body, FLOOD), at, end_time(body, at) if int(d) < 4 else None)
    def fire(d):
        t, at = latest("FWD", f"Day {d} Fire Weather Outlook"); put(f"fire{d}", pick(t, FIRE), at, end_time(t, at))
    def cpc():
        t, at = latest("PMD", "6 to 10 and 8 to 14 day outlooks"); a, _, b = t.partition("8-14 DAY OUTLOOK FOR")
        for k, body in (("c610", a), ("c814", b)): put(k + "t", pick(body, TEMP), at, None); put(k + "p", pick(body, PREC), at, None)
    for d in (1, 2, 3): one(f"severe {d}", lambda: spc(d))
    one("flooding", ero); one("fire 1", lambda: fire(1)); one("fire 2", lambda: fire(2)); one("long range", cpc)
    return out

if __name__ == "__main__":
    import json, requests
    def get(u): r = requests.get(u, headers={"User-Agent": "personal-weather-dashboard"}, timeout=30); r.raise_for_status(); return r
    print(json.dumps(fetch(get), indent=1))
