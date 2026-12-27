"""Makes site/visnorm.json, the usual visibility for each month at about 2,000 US airports (ios/more.js). Run it by hand: python ios/visnorm.py [folder for the yearly pieces]
Source: NOAA's Global Summary of the Day on its public bucket, the average visibility of each day, 2020 to 2024. Airports stop counting at 10 miles, so 10 is as clear as it gets.
Rows are [latitude, longitude, name, 12 monthly averages in tenths of a mile]. A month needs 60 days of readings over the five years."""
import csv, io, json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL, YEARS = "https://noaa-gsod-pds.s3.amazonaws.com/", range(2020, 2025)


def get(path):
    for _ in range(3):
        try:
            return urllib.request.urlopen(URL + path, timeout=40).read().decode()
        except Exception as e:
            err = e
    print("missed", path, err)
    return ""


def names(year):
    out = []
    for block in ("70", "71", "72", "74", "78", "91", "99"):   # the numbers US stations start with
        after = ""
        while True:
            t = get(f"?list-type=2&prefix={year}/{block}&start-after={after}")
            keys = re.findall(r"<Key>([^<]+)</Key>", t)
            out += keys
            if "<IsTruncated>true" not in t:
                break
            after = keys[-1]
    return out


def station(key):
    sums, row = [[0, 0] for _ in range(12)], None
    for row in csv.DictReader(io.StringIO(get(key))):
        if not row["NAME"].endswith(" US") or not row["LATITUDE"]:
            return None
        v = float(row["VISIB"])
        if v < 900 and int(row["VISIB_ATTRIBUTES"] or 0) >= 12:   # a day with at least 12 readings
            m = sums[int(row["DATE"][5:7]) - 1]
            m[0] += min(v, 10)
            m[1] += 1
    return row and [key[5:-4], float(row["LATITUDE"]), float(row["LONGITUDE"]), row["NAME"], sums]


if __name__ == "__main__":
    tmp = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/visnorm")
    tmp.mkdir(exist_ok=True)
    for y in [int(sys.argv[2])] if len(sys.argv) > 2 else YEARS:
        f = tmp / f"{y}.json"
        if not f.exists():
            with ThreadPoolExecutor(24) as ex:
                f.write_text(json.dumps([s for s in ex.map(station, names(y)) if s]))
            print(y, len(json.loads(f.read_text())), "stations")
    if len(sys.argv) > 2:
        raise SystemExit
    all_ = {}
    for y in YEARS:
        for sid, la, lo, name, sums in json.loads((tmp / f"{y}.json").read_text()):
            a = all_.setdefault(sid, [la, lo, name, [[0, 0] for _ in range(12)]])
            for m, (s, n) in zip(a[3], sums):
                m[0] += s
                m[1] += n
    rows = [[round(la, 2), round(lo, 2), re.sub(r"\s+", " ", name.rsplit(",", 1)[0]).title(), [round(s / n * 10) for s, n in ms]]
            for la, lo, name, ms in all_.values() if all(n >= 60 for _, n in ms)]
    print(len(rows), "airports")
    if len(rows) < 800:
        raise SystemExit("too few, so the old file stays")
    (Path(__file__).parent.parent / "site/visnorm.json").write_text(json.dumps(rows, separators=(",", ":")))
