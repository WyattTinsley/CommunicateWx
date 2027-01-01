"""Words written into the pages themselves, for search engines and anyone without JavaScript (called by build.py).

The town pages used to be empty until their scripts ran, so all 725 looked alike to Google, which hides near copies.
Each one now carries its own numbers for the next days (the National Blend of Models file the build has just written
for the Meteograms page), its nearest towns and its state's snow page. Visitors see the same block under the forecast.
"""
import datetime as dt, html, json, math
from zoneinfo import ZoneInfo

E = html.escape
KIND = ("rain", "snow", "sleet", "freezing rain")


def ld(obj):
    """Structured data for search engines (a data block, not a script that runs)."""
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") + "</script>"


def crumbs(*pairs):
    return ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": "https://communicatewx.com/" + u} for i, (n, u) in enumerate(pairs, 1)]})


def snow_url(st, name):
    """Address of a state's snow page, or None for states that have none."""
    if st in ("AK", "HI", "PR"): return None
    return f"snow-{'washington-dc' if st == 'DC' else name.lower().replace(' ', '-')}.html"


def days(D, icao, tz):
    """[(label, high or None, low, precipitation in, snow in, kind or None, gust mph)] for the days the file fully covers.
    High is 7 AM to 7 PM, low is the night after (7 PM to 8 AM), amounts are 7 AM to 7 AM, all in the town's own time."""
    a = (D.get("airports") or {}).get(icao)
    if not a: return []
    v, z = a["v"], ZoneInfo(tz); run = dt.datetime.fromisoformat(D["run"]).replace(tzinfo=dt.timezone.utc)
    T = [(run + dt.timedelta(hours=h)).astimezone(z) for h in D["hours"]]
    if len(v["t2m"]) != len(T): return []
    def total(k, t):                                           # running total at time t; 0 before the first hour
        L = [x for q, x in zip(T, v[k]) if q <= t and x is not None]
        return L[-1] if L else 0.0
    out = []
    for n in range(4):
        d = (run.astimezone(z) + dt.timedelta(days=n)).date(); at = lambda h, k=0: dt.datetime.combine(d + dt.timedelta(days=k), dt.time(h), z)
        pick = lambda k, t0, t1: [x for q, x in zip(T, v[k]) if t0 <= q <= t1 and x is not None]
        if T[-1] < at(7, 1): break                              # the last day isn't covered to the end
        day, night = pick("t2m", at(7), at(19)), pick("t2m", at(19), at(8, 1))
        if not night: continue
        full = T[0] <= at(11)
        if not full and n: continue
        t0, t1 = at(7) if full else at(0), at(7, 1)
        q, s = total("qpft", t1) - total("qpft", t0), total("snow", t1) - total("snow", t0)
        ty = [x for x in pick("ty", t0, t1)]; g = pick("gust", t0, t1)
        kinds = [KIND[i] for i in range(4) if i in ty] if q >= .01 or s >= .1 else []
        out.append((f"{d:%A}" if full else "Tonight", round(max(day)) if full and day else None, round(min(night)), max(0, q), max(0, s), kinds, round(max(g)) if g else None))
    return out


def words(r):
    """One day as a sentence."""
    lab, hi, lo, q, s, kinds, g = r
    t = f"High near {hi}°F, then a low near {lo}°F at night." if hi is not None else f"Low near {lo}°F."
    if not kinds: t += " Dry."
    else:
        k = kinds[0] if len(kinds) == 1 else ", ".join(kinds[:-1]) + " and " + kinds[-1]
        amt = [f"about {q:.2f} in of water"] * (q >= .005) + [f"around {s:.1f} in of snow"] * (s >= .1)
        t += f" {k.capitalize()}: {', with '.join(amt)}."
    if g and g >= 30: t += f" Gusts to about {g} mph."
    return t


def near(a, towns, n=8):
    """The n closest other towns that have a page: [(slug, airport)]."""
    c = math.cos(math.radians(a["lat"]))
    return sorted((x for x in towns if x[1]["id"] != a["id"]), key=lambda x: (x[1]["lat"] - a["lat"]) ** 2 + ((x[1]["lon"] - a["lon"]) * c) ** 2)[:n]


def town_block(a, towns, state, D):
    """The section under a town's forecast."""
    town = f"{a['city']}, {a['st']}"; rows = []; made = ""
    try:
        if D:
            rows = days(D, a["id"], a["tz"])
            t = dt.datetime.fromisoformat(D["run"]).replace(tzinfo=dt.timezone.utc).astimezone(ZoneInfo(a["tz"]))
            made = f'{t:%B} {t.day}, {t.hour % 12 or 12} {t:%p} {t:%Z}'
    except Exception as e: print("town words:", a["id"], type(e).__name__, str(e)[:80]); rows = []
    o = '<section class="town-more">'
    if rows:
        o += f'<h2>{E(town)} weather at a glance</h2><dl>' + "".join(f"<div><dt>{r[0]}</dt><dd>{E(words(r))}</dd></div>" for r in rows) + \
             f'</dl><p class="tm-src">From the National Weather Service\'s National Blend of Models, {made} run, at {E(a["name"])}.</p>'
    u = snow_url(a["st"], state)
    o += f'<h2>Towns near {E(a["city"])}</h2><p class="tm-l">' + "".join(f'<a href="forecast-{s}.html">{E(b["city"])}, {b["st"]}</a>' for s, b in near(a, towns)) + "</p>"
    return o + '<p class="tm-l">' + (f'<a href="{u}">Is it going to snow in {E("Washington, DC" if a["st"] == "DC" else state)}?</a>' if u else "") + '<a href="radar.html">Live radar</a><a href="towns.html">All town forecasts</a></p></section>'


def state_block(st, name, towns):
    """The section under a state's snow page: its town forecasts."""
    L = [(s, a) for s, a in towns if a["st"] == st]
    if not L: return ""
    return f'<section class="town-more"><h2>Town forecasts in {E(name)}</h2><p class="tm-l">' + "".join(f'<a href="forecast-{s}.html">{E(a["city"])}</a>' for s, a in L) + "</p></section>"
