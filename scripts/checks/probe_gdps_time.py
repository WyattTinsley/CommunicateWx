"""When does Canada post each hour of the GDPS? File times from the public folder listings, for the fields the maps use."""
import datetime as dt, re, sys, requests, time
from concurrent.futures import ThreadPoolExecutor
def ls(day, z, f):
    for u in (f"https://dd.weather.gc.ca/{day}/WXO-DD/model_gdps/15km/{z}/{f:03d}/", f"https://hpfx.collab.science.gc.ca/{day}/WXO-DD/model_gdps/15km/{z}/{f:03d}/"):
        t0 = time.time()
        try:
            r = requests.get(u, timeout=(6, 25))
            if r.status_code == 200: return f, u, time.time() - t0, re.findall(r'href="([^"?/][^"]*grib2)".*?(\d{4}-\d\d-\d\d \d\d:\d\d)', r.text)
            print(u, r.status_code)
        except Exception as e: print(u, type(e).__name__)
    return f, None, 0, []
W = r"(AirTemp|DewPoint|DewPointDepression)_AGL-2m|Pressure_MSL|[UV]Wind_(AGL-10m|IsbL-0(250|500|700|850))|Wind[UV]_|CloudCover|AirTemp_IsbL-0(700|850|925)|GeopotentialHeight_IsbL-(0500|0700|0850|1000)|Accum"
now = dt.datetime.utcnow()
for back in (0, 1):
    d = now - dt.timedelta(days=back)
    for z in ("00", "12"):
        with ThreadPoolExecutor(4) as ex: R = list(ex.map(lambda f: ls(f"{d:%Y%m%d}", z, f), range(0, 241, 6)))
        print("==", f"{d:%Y%m%d}", z, R[0][1])
        for f, u, s, L in R:
            K = [x for x in L if re.search(W, x[0])]
            if K: print(f"F{f:03d} n={len(L)} used={len(K)} first={min(x[1] for x in K)[11:]} last={max(x[1] for x in K)[11:]} all_last={max(x[1] for x in L)[11:]} listing {s:.1f}s")
        if back == 0 and z == "00": print(*[x[0].split("GDPS_")[1] for x in R[2][3]])
