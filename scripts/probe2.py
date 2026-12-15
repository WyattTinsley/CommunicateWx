import requests, re, tempfile, traceback
def ls(u, n=30, flt=None):
    r = requests.get(u, timeout=40); names = re.findall(r'href="([^"]+)"', r.text)
    if flt: names = [x for x in names if re.search(flt, x)]
    print(u, r.status_code, len(names), names[:n]); return names
B = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
R = "r/2026-12-15T12%3A00/s/"
for v in ("T", "FI", "U", "PMSL", "TOT_PREC", "CAPE_ML", "VMAX_10M"):
    try: ls(B + v + "/" + R, 12, r"PT00[0-9]H|PT006|L")
    except Exception as e: print(v, e)
import xarray as xr
for v, f in (("T_2M", "PT006H00M"), ("TOT_PREC", "PT006H00M"), ("PMSL", "PT006H00M")):
    try:
        u = B + v + "/" + R + f + ".grib2"; r = requests.get(u, timeout=120); print(u, r.status_code, len(r.content))
        fn = "/tmp/x.grib2"; open(fn, "wb").write(r.content)
        ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""}); print(ds)
    except Exception: traceback.print_exc()
