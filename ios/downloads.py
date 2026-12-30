"""How many people got the iPhone app, for stats.html (run each day by .github/workflows/app-downloads.yml).
Apple's daily sales report comes out the next morning, about 8 AM Pacific, and a day runs midnight to midnight Pacific. It can't be live.
  R2 social/app.json   {"at": unix time, "days": [["2026-12-29", first-time downloads], ...]}, only days Apple has finished
Needs the App Store key's four secrets plus ASC_VENDOR (the vendor number). Neither the key nor that number is printed: these logs are public."""
import csv, datetime as dt, gzip, io, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
import apple_key as ak

APP, OUT = "6852573990", "social/app.json"
FIRST = dt.date(2026, 12, 29)      # the day it came out
FRESH = 4      # days read again each time, in case Apple corrects one

def count(raw):
    """First-time downloads of the app in one report. Types that start with 1 are first downloads; 3 is getting it again, 7 is an update."""
    return sum(int(float(r["Units"])) for r in csv.DictReader(io.StringIO(gzip.decompress(raw).decode()), delimiter="\t")
               if r["Apple Identifier"].strip() == APP and r["Product Type Identifier"].startswith("1"))

def ask(day, vendor, token, version):
    """Apple's answer: the report, or the error number and its reason with the vendor number taken out."""
    q = {"frequency": "DAILY", "reportType": "SALES", "reportSubType": "SUMMARY", "vendorNumber": vendor, "reportDate": day, **({"version": version} if version else {})}
    q = "&".join(f"filter%5B{k}%5D={urllib.parse.quote(v)}" for k, v in q.items())
    try:
        with urllib.request.urlopen(urllib.request.Request("https://api.appstoreconnect.apple.com/v1/salesReports?" + q, headers={"Authorization": "Bearer " + token, "Accept": "application/a-gzip"}), timeout=60) as r: return r.read(), ""
    except urllib.error.HTTPError as e:
        try: why = "; ".join(x.get("detail") or x.get("title", "") for x in json.load(e)["errors"])
        except Exception: why = ""
        return e.code, why.replace(vendor, "(vendor number)")[:300]

def report(day, vendor, token):
    """That day's number, or None while Apple has no report for it."""
    got, why = ask(day, vendor, token, "1_0")
    if got == 404: return None
    if isinstance(got, bytes): return count(got)
    # Apple blames the vendor number for other mistakes too, so say what each form of the question gets
    for v in ("1_1", ""): c, w = ask(day, vendor, token, v); print(f"  version {v or 'left out'}:", c if isinstance(c, int) else "a report", w)
    c, w = ask(day, "10000000", token, "1_0"); print("  a made-up number:", c, w); print("  the saved number has", len(vendor), "digits; vendor numbers normally have 8")
    backup(token)
    ak.stop(f"Apple's report for {day}: {got} {why}")

def backup(token):
    """Apple's other download numbers (App Store analytics) need no vendor number. Asks Apple to start making them once, which takes a day or two, then says what is there."""
    def api(what, body=None):
        q = urllib.request.Request(what if what.startswith("https") else "https://api.appstoreconnect.apple.com/v1/" + what, json.dumps(body).encode() if body else None, {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(q, timeout=60) as r: return json.load(r)["data"]
        except urllib.error.HTTPError as e: print("  analytics:", e.code, e.read()[:300]); return None
    have = api(f"apps/{APP}/analyticsReportRequests?filter[accessType]=ONGOING".replace("[", "%5B").replace("]", "%5D"))
    if have is None: return
    if not have:
        r = api("analyticsReportRequests", {"data": {"type": "analyticsReportRequests", "attributes": {"accessType": "ONGOING"}, "relationships": {"app": {"data": {"type": "apps", "id": APP}}}}})
        return print("  analytics: asked Apple to start" if r else "  analytics: not started")
    for r in api(f"analyticsReportRequests/{have[0]['id']}/reports?limit=200") or []:
        if "ownload" in r["attributes"]["name"]: print("  analytics:", r["attributes"]["name"], [(i["attributes"]["granularity"], i["attributes"]["processingDate"]) for i in api(f"analyticsReports/{r['id']}/instances?limit=50") or []])

def merge(days, got):
    """Kept days plus the ones just read. A day with no report counts as 0 only once a later day has one."""
    days = {**days, **{d: n for d, n in got.items() if n is not None}}
    if days: days.update({d: 0 for d, n in got.items() if n is None and d not in days and d < max(days)})
    return dict(sorted(days.items()))

def main():
    vendor = os.environ.get("ASC_VENDOR", "").strip()
    if not vendor: print("::notice::No vendor number yet (the secret ASC_VENDOR), so there is nothing to read."); return
    if not vendor.isdigit(): ak.stop("ASC_VENDOR should be numbers only")
    import boto3
    s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], region_name="auto"); B = os.environ.get("R2_BUCKET", "wyattsweather")
    try: days = dict(json.loads(s3.get_object(Bucket=B, Key=OUT)["Body"].read())["days"])
    except s3.exceptions.NoSuchKey: days = {}
    _, kid, iss = ak.four(); token = ak.token(kid, iss)
    last = dt.datetime.now(ZoneInfo("America/Los_Angeles")).date() - dt.timedelta(1)
    want = [str(FIRST + dt.timedelta(i)) for i in range((last - FIRST).days + 1)] or [str(last)]      # before the first full day this only checks that Apple takes the key and the number
    days = merge(days, {d: report(d, vendor, token) for d in want if d not in days or d in want[-FRESH:]})
    if not days: print("Apple has no report yet."); return
    s3.put_object(Bucket=B, Key=OUT, Body=json.dumps({"at": int(time.time()), "days": list(days.items())}).encode(), ContentType="application/json", CacheControl="no-store")
    print("first-time downloads", list(days.items())[-7:], "total", sum(days.values()))

if __name__ == "__main__": main()
