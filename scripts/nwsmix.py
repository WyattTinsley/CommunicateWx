"""Tomorrow's and the next day's high, low and rain from the Weather Service, our 16-day model and four others, weighed by small trees.

Learned from every evening of 2026 at 1,147 airports (data: scripts/blend/data/nws-mix.json.gz, training: project files ai-blend/highlow/mixf.py), next to our trained
highs and lows (blend/highlow.py) as they were for evenings those had not learned from. Every forecast first gets most of its own usual miss of the last 30 days taken out, town by town.
Exam: learned to August, graded September to December 2026 at the report card's towns, average miss Weather Service / ours alone / this: next day's high 1.99 / 1.52 / 1.49 F,
low 2.18 / 1.66 / 1.65, two days ahead 2.30 / 1.75 / 1.75 and 2.34 / 1.85 / 1.85. So it is hardly better than ours alone now.
When the evening's 18Z HRRR and GFS are in, they are used beside the 12Z ones ("inputs" in the lock file), with the 6 PM ET airport reports for the first low. Without them it's the first set of trees. From the third day on it is halfway between the Weather Service and ours.
Rain (two days, liquid): halfway between the Weather Service and what the trees make of all of them. Same kind of test, where 0.10 inch fell or was forecast, average miss
Weather Service / this: 0.215 / 0.199 inch the next day, 0.245 / 0.223 two days ahead. It puts 1 inch or more on fewer towns than really get it (0.7 and 0.5 of them).
Plain Python on purpose: the evening lock must not depend on anything else."""
import datetime as dt, functools, gzip, json, math, os
USE = {0: ("cwxai", "aifs", "gfs", "hrrr", "ifs"), 1: ("cwxai", "aifs", "gfs", "ifs")}
TRAINED = "2027-01-01T12"                                     # our runs from here on have the trained highs and lows: what older ones got wrong says nothing about them
S = lambda d: d.strftime("%Y-%m-%d")
@functools.lru_cache(None)
def data():
    with gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "blend", "data", "nws-mix.json.gz"), "rt") as f: return json.load(f)
def ask(T, x):
    """Sum of trees. A tree: a number, or [which value, limit, tree if at or under the limit, tree if over]."""
    s = 0
    for t in T:
        while isinstance(t, list): t = t[2] if x[t[0]] <= t[1] else t[3]
        s += t
    return s
def misses(first, truth, locks):
    """{(model, town, hi or lo, 0 or 1): 80% of its average miss} from the 30 days before the last one that's over. truth, locks: day -> what happened, that evening's file."""
    old = data()["miss"]; A = {}
    for back in range(2, 32):
        day = first - back * dt.timedelta(days=1); T = truth(S(day)); O = old.get(S(day)) if not T else None
        for lead in (0, 1):
            if O:
                for m, V in O.items():
                    for i, v in V.items():
                        for n, k in enumerate(("hi", "lo")):
                            if (x := v[2 * n + lead]) is not None: A.setdefault((m, i, k, lead), []).append(x / 10)
            L = locks(S(day - lead * dt.timedelta(days=1))) if T else None
            for m in ("nws", *USE[0], "gfs12", "hrrr12", "hrrr36") if L else ():
                if m == "cwxai" and (L["models"].get(m) or {}).get("run", TRAINED) < TRAINED: continue
                for i, f in (L["models"].get(m) or (L.get("inputs") or {}).get(m) or {"f": {}})["f"].items():
                    for n, k in enumerate(("hi", "lo")):
                        v = f.get(k); o = (T.get(i) or [None] * 4)[n]
                        if v and v[lead] is not None and o is not None: A.setdefault((m, i, k, lead), []).append(v[lead] - o)
    return {q: .8 * sum(v) / (len(v) + 5) for q, v in A.items()}
def rain(models, i, l):
    """One town's rain on day l (0 or 1), or None."""
    get = lambda m: (lambda v: v[l] if v else None)(((models.get(m) or {"f": {}})["f"].get(i) or {}).get("pr")); n, c = get("nws"), get("cwxai")
    if n is None or c is None: return None
    F = [n, c, *[(n + c) / 2 if (v := get(m)) is None else v for m in ("aifs", "gfs", "ifs") + (() if l else ("hrrr",))]]; g = sum(F) / len(F)
    if max(F) < .1: return n
    return (n + max(0, math.sqrt(g) + ask(data()["trees"]["pr"][l], [*F, g, *sorted(F), sum(v >= .01 for v in F)])) ** 2) / 2
def fresh(models, W, i, k, l, h):
    """What the 18Z runs add for one town: (values, name of the trees), or None when one is missing. l: 0 or 1."""
    I, V = models.get("_in") or {}, []
    if not I.get("gfs12") or not I.get("hrrr12"): return None
    for m, M in ([("hrrr", models)] if l == 0 else [("hrrr36", I)] if k == "lo" else []) + [("gfs", models)]:
        v = ((M.get(m) or {"f": {}})["f"].get(i) or {}).get(k)
        if not v or v[l] is None: return None
        V.append(v[l] - W.get((m, i, k, l), 0) - h)
    a = (I.get("air") or {}).get(i) if (k, l) == ("lo", 0) else None
    return (V + [a[0], a[1] - h, a[2], a[3], a[4] - h], "lo0a") if a else (V, f"{k}{l}")
def mix(first, models, truth, locks):
    """{town: {"hi": [7 days], "lo": [7 days], "pr": [2 days, then None]}}. models: the evening's forecasts (proof.collect)."""
    N, C = models["nws"]["f"], models["cwxai"]["f"]; out = {}; I = models.get("_in") or {}; W = misses(first, truth, locks); D = data()["trees"]; clean = lambda m, i, k, l, x: x - W.get((m, i, k, l), 0)
    for i in N:
        if i not in C: continue
        for k in ("hi", "lo"):
            if k not in N[i] or k not in C[i]: continue
            o = []
            for l, (n, c) in enumerate(zip(N[i][k], C[i][k])):
                if n is None or c is None: o.append(None); continue
                if l > 1: o.append((n + c) / 2); continue
                a = clean("nws", i, k, l, n); F = [clean("cwxai", i, k, l, c)]; h = (n + F[0]) / 2; new = fresh(models, W, i, k, l, h)
                for m in USE[l][1:]:
                    if new and m in ("gfs", "hrrr"): m += "12"
                    v = ((models.get(m) or I.get(m) or {"f": {}})["f"].get(i) or {}).get(k); F.append(clean(m, i, k, l, v[l]) if v and v[l] is not None else h)
                A = [n, a, *F]; g = sum(A) / len(A); x = [n - h, a - h, *[y - h for y in F], math.sqrt(sum((y - g) ** 2 for y in A) / len(A)), h] + (new[0] if new else []); o.append(h + max(-6, min(6, ask(D["new"][new[1]] if new else D[k][l], x))))
            out.setdefault(i, {})[k] = [None if y is None else round(y, 1) for y in o]
        p = [rain(models, i, l) for l in (0, 1)]
        if i in out and any(x is not None for x in p): out[i]["pr"] = [None if x is None else round(x, 3) for x in p] + [None] * (len(C[i]["hi"]) - 2)
    return out
