"""One-off reconnaissance: runs on the GitHub runner (open network) and writes site/data/probe.txt."""
import re, datetime as dt, requests, traceback
H = {"User-Agent": "personal-weather-dashboard (GitHub Actions)"}
now = dt.datetime.now(dt.timezone.utc)
D0, D1 = now.strftime("%Y%m%d"), (now - dt.timedelta(days=1)).strftime("%Y%m%d")

def run(out):
    L = []
    def sec(t): L.append("\n## " + t)
    def step(name, fn):
        sec(name)
        try: fn()
        except Exception as e: L.append("FAILED: " + repr(e)[:500]); L.append(traceback.format_exc()[-600:])
    def listing(url, n=14):
        r = requests.get(url, timeout=45, headers=H); L.append(f"{url} -> {r.status_code}")
        if r.status_code != 200: return
        keys = re.findall(r"<Key>(.*?)</Key>", r.text) or re.findall(r'href="([^"?/][^"]*)"', r.text)
        L.append(f"  {len(keys)} entries: " + " | ".join(keys[:n]) + (" ..." if len(keys) > n else ""))
    s3 = lambda b, p, n=8: listing(f"https://{b}.s3.amazonaws.com/?list-type=2&max-keys={n}&prefix={p}", n)

    def herb():
        import herbie, pkgutil, herbie.models as hm
        L.append("herbie " + str(getattr(herbie, "__version__", "?")))
        L.append("models: " + ", ".join(m.name for m in pkgutil.iter_modules(hm.__path__)))
    step("herbie", herb)

    def gfs_inv():
        from herbie import Herbie
        for day in (D0, D1):
            try:
                Hh = Herbie(f"{day} 00:00", model="gfs", product="pgrb2.0p25", fxx=24, verbose=False)
                if not Hh.grib: continue
                inv = Hh.inventory(); L.append(f"GFS {day} 00Z f024 grib={Hh.grib} rows={len(inv)}")
                g = {}
                for v, l in zip(inv.variable, inv.level): g.setdefault(v, []).append(l)
                for v, ls in sorted(g.items()): L.append(f"  {v}: " + "; ".join(ls[:10]) + (" ..." if len(ls) > 10 else ""))
                ds = Hh.xarray(":TMP:2 m above ground"); L.append("sample t2m: " + str(dict(ds.sizes)) + " vars=" + str(list(ds.data_vars)))
                break
            except Exception as e: L.append(f"  {day}: {e!r}"[:300])
    step("gfs 0p25 inventory", gfs_inv)

    def clim():
        import gcsfs, xarray as xr
        fs = gcsfs.GCSFileSystem(token="anon")
        for p in ("weatherbench2/datasets/era5-hourly-climatology", "weatherbench2/datasets/era5"):
            L.append(p + ": " + ", ".join(x.split("/")[-1] for x in fs.ls(p)[:40]))
        cands = [x for x in fs.ls("weatherbench2/datasets/era5-hourly-climatology") if "1440x721" in x and "6h" in x]
        L.append("candidates: " + str(cands))
        if cands:
            ds = xr.open_zarr("gs://" + cands[0], storage_options={"token": "anon"}, chunks=None)
            L.append(str(ds)[:2500])
    step("climatology (WeatherBench2 ERA5)", clim)

    def ecm():
        for d in (D0, D1):
            for sub in ("ifs/0p25/oper/", "aifs-single/0p25/oper/", "ifs/0p25/enfo/"):
                listing(f"https://data.ecmwf.int/forecasts/{d}/00z/{sub}", 10)
        s3("ecmwf-forecasts", f"{D1}/00z/ifs/0p25/oper/", 6)
    step("ecmwf open data", ecm)

    def icon():
        listing("https://opendata.dwd.de/weather/nwp/icon/", 20)
        listing("https://opendata.dwd.de/weather/nwp/icon/grib/00/t_2m/", 8)
        listing("https://opendata.dwd.de/weather/nwp/icon/grib/00/", 12)
    step("dwd icon", icon)

    def cmc():
        for hh in ("00", "12"):
            listing(f"https://dd.weather.gc.ca/today/model_gdps/15km/{hh}/000/", 25)
    step("cmc gdps", cmc)

    step("hrrr (aws)", lambda: s3("noaa-hrrr-bdp-pds", f"hrrr.{D1}/conus/hrrr.t00z.wrfsfcf0", 4))
    step("nam (aws)", lambda: s3("noaa-nam-pds", f"nam.{D1}/nam.t00z.awphys", 6))
    step("gefs (aws)", lambda: (s3("noaa-gefs-pds", f"gefs.{D1}/00/atmos/pgrb2sp25/geavg.t00z", 4), s3("noaa-gefs-pds", f"gefs.{D1}/00/atmos/pgrb2ap5/gec00.t00z", 4)))
    step("gfs (aws)", lambda: s3("noaa-gfs-bdp-pds", f"gfs.{D1}/00/atmos/gfs.t00z.pgrb2.0p25.f024", 4))
    (out / "probe.txt").write_text("\n".join(L))
