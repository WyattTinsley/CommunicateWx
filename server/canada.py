"""Canada for the alert server (alerts.py): warnings and forecasts from Environment and Climate Change Canada's open data, in the shapes alerts.py already uses for weather.gov."""
import datetime as dt, json, math, pathlib, re, time
from zoneinfo import ZoneInfo

ECC = "https://api.weather.gc.ca/collections/"
PROVINCES = {"AB", "BC", "MB", "NB", "NL", "NS", "ON", "PE", "QC", "SK", "YT", "NT", "NU"}
SITES = None
WET = re.compile(r"rain|drizzle|shower|snow(?!ing)|flurr|sleet|ice pellets|thunder|hail|blizzard", re.I)


def here(p): return bool(p) and p["st"] in PROVINCES

def _time(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None

def alert(f, now):
    """One feature of the weather-alerts collection as an alerts.active() entry; None for one that is over."""
    a = f["properties"]; ends = [t for t in (_time(a.get("event_end_datetime")), _time(a.get("expiration_datetime"))) if t]
    if a.get("status_en") == "ended" or not a.get("alert_name_en") or not f.get("geometry") or not ends or max(ends) <= now: return None
    event = " ".join(w[:1].upper() + w[1:] for w in a["alert_name_en"].split()); color = a.get("risk_colour_en") if a.get("risk_colour_en") in ("orange", "red") else ""
    # An alert keeps its name and its area through all its updates. Orange or red is worth telling again.
    return {"event": event, "geo": f["geometry"], "zones": set(), "key": f"ca|{event}|{a['feature_id']}|{color}", "end": max(ends), "ca": True,
            "words": (f"{color.capitalize()} level. " if color else "") + " ".join((a.get("alert_text_en") or "").split())}

def active(web, now=None):
    """Every warning, watch and advisory in Canada."""
    out, start, now = [], 0, now or time.time()
    while True:
        r = web.get(ECC + "weather-alerts/items", params={"f": "json", "limit": 500, "offset": start}, timeout=40); r.raise_for_status(); F = r.json()["features"]
        out += [x for x in (alert(f, now) for f in F) if x]; start += len(F)
        if len(F) < 500 or start >= 5000: return out

def site(p):
    """(city page id, time zone) of the closest place with a forecast; the list is the app's own (ios/canada.py)."""
    global SITES
    if SITES is None: SITES = json.loads((pathlib.Path(__file__).parent.parent / "ios/canada.json").read_text())
    s = min(SITES["sites"], key=lambda s: math.hypot(s[1] - p["la"], (s[2] - p["lo"]) * math.cos(math.radians(p["la"])))); return s[0], SITES["tz"][s[3]]

def periods(page, tz):
    """A city page's days and nights as weather.gov's periods: the same reading as caRead in ios/canada.js."""
    z = ZoneInfo(tz); g = page["forecastGroup"]; out, day, was = [], None, None
    H = [(_time(h["timestamp"]), h["lop"]["value"]["en"] or 0) for h in (page.get("hourlyForecastGroup") or {}).get("hourlyForecasts") or [] if (h.get("lop") or {}).get("value")]
    for x in g["forecasts"]:
        name = x["period"]["textForecastName"]["en"]; night = "night" in name.lower()
        if day is None:
            at = dt.datetime.fromtimestamp(_time(g["timestamp"]["en"]), z); day = at.date() - dt.timedelta(days=night and at.hour < 5)
        elif not night or was: day += dt.timedelta(days=1)
        was = night; T = ((x.get("temperatures") or {}).get("temperature") or [{}])[0].get("value", {}).get("en"); short = ((x.get("abbreviatedForecast") or {}).get("textSummary") or {}).get("en")
        if T is None or not short: continue
        a = dt.datetime.combine(day, dt.time(18 if night else 6), z); b = dt.datetime.combine(day + dt.timedelta(days=night), dt.time(6 if night else 18), z)
        said = [int(n) for n in re.findall(r"(\d+) percent chance", x["textSummary"]["en"])]; wet = WET.search(re.sub("(blowing|drifting) snow", "", short, flags=re.I)) and not re.match("chance|risk", short, re.I)
        out.append({"name": name, "isDaytime": not night, "temperature": float(T) * 1.8 + 32, "shortForecast": short, "startTime": a.isoformat(), "endTime": b.isoformat(),
                    "probabilityOfPrecipitation": {"value": max([80 if wet and not said else 0, *said, *(p for t, p in H if a.timestamp() <= t < b.timestamp())])}})
    return out
