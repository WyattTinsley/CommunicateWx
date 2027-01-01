"""Fills in the App Store page through Apple's web API (used by .github/workflows/ios-store.yml), from ios/store/listing.json and the pictures beside it.
  store.py look          says what the page has now, changes nothing
  store.py new 1.0.1     starts that version when the newest one is already out, then says what the page has
  store.py fill [build]  texts, pictures, category, age rating, price, country and the reviewer's note, and attaches that build
It can't send the app to Apple's reviewers: that click is Wyatt's. The reviewer's contact details are never printed, because these logs are public.
The privacy answers and the trader question can't be set this way."""
import hashlib, json, pathlib, sys, time, urllib.error, urllib.request
import apple_key as ak

HERE = pathlib.Path(__file__).parent / "store"
TEXT = json.loads((HERE / "listing.json").read_text())
SHOTS = "APP_IPHONE_67"      # Apple's name for the slot that takes 6.7 and 6.9 inch pictures
YES = {"userGeneratedContent", "sharedLocation"}      # the reports on the radar
STILL = "00:00:08:00"      # the frame shown when a video isn't playing: the radar 48 hours ahead
BAD = []

def api(what, body=None, method=None, v="v1", must=True):
    q = urllib.request.Request(f"https://api.appstoreconnect.apple.com/{v}/{what}", json.dumps(body).encode() if body else None,
                               {"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(q, timeout=60) as r: b = r.read(); return json.loads(b) if b else {}
    except urllib.error.HTTPError as e:
        try: why = "; ".join((x.get("detail") or x.get("title", "")) + " " + (x.get("source") or {}).get("pointer", "") for x in json.load(e)["errors"])
        except Exception: why = ""
        if must: BAD.append(what.split("?")[0]); print(f"::error::{method or 'GET'} {what.split('?')[0]}: {e.code} {why[:600]}")
        return None
def get(what, v="v1", must=False): r = api(what, v=v, must=must); return r and r.get("data")
def patch(kind, id, attrs=None, rel=None):
    d = {"type": kind, "id": id, **({"attributes": attrs} if attrs else {}), **({"relationships": rel} if rel else {})}
    r = api(f"{kind}/{id}", {"data": d}, "PATCH"); print(kind, "saved:" if r is not None else "NOT saved:", ", ".join([*(attrs or {}), *(rel or {})])); return r

def page():
    app = get(f"apps?filter[bundleId]={ak.APP}", must=True)[0]
    info = sorted(get(f"apps/{app['id']}/appInfos", must=True), key=lambda x: x["attributes"].get("appStoreState") == "READY_FOR_SALE")[0]      # the one being worked on, before the one that's out
    ver = get(f"apps/{app['id']}/appStoreVersions?filter[platform]=IOS&limit=1", must=True)[0]
    return app, info, ver, get(f"appInfos/{info['id']}/appInfoLocalizations", must=True)[0], get(f"appStoreVersions/{ver['id']}/appStoreVersionLocalizations", must=True)[0]

def look():
    app, info, ver, il, vl = page(); short = lambda a: {k: (v[:60] + "…" if isinstance(v, str) and len(v) > 60 else v) for k, v in a.items()}
    print("app", app["attributes"]["name"], app["attributes"].get("contentRightsDeclaration")); print("version", {k: ver["attributes"].get(k) for k in ("versionString", "appStoreState", "appVersionState", "releaseType", "copyright")})
    print("info", short(il["attributes"])); print("texts", short(vl["attributes"]))
    print("category", (get(f"appInfos/{info['id']}/primaryCategory") or {}).get("id")); print("age", info["attributes"].get("appStoreAgeRating"), json.dumps((get(f"appInfos/{info['id']}/ageRatingDeclaration") or {}).get("attributes")))
    for s in get(f"appStoreVersionLocalizations/{vl['id']}/appScreenshotSets") or []:
        print("pictures", s["attributes"]["screenshotDisplayType"], [(x["attributes"]["fileName"], (x["attributes"].get("assetDeliveryState") or {}).get("state")) for x in get(f"appScreenshotSets/{s['id']}/appScreenshots?limit=50") or []])
    print("placed", [(x["attributes"]["placementType"], x["attributes"]["placementGroup"], x["attributes"]["state"]) for x in get(f"appStoreVersionLocalizations/{vl['id']}/placements?limit=50") or []])
    b = get(f"appStoreVersions/{ver['id']}/build"); print("build", b and b["attributes"]["version"])
    print("builds", [(x["attributes"]["version"], x["attributes"]["processingState"]) for x in get(f"builds?filter[app]={app['id']}&sort=-uploadedDate&limit=4") or []])
    for x in get(f"builds?filter[app]={app['id']}&sort=-uploadedDate&limit=4") or []:      # can testers get it
        d = (get(f"builds/{x['id']}/buildBetaDetail") or {}).get("attributes", {}); print("testflight", x["attributes"]["version"], (get(f"builds/{x['id']}/preReleaseVersion") or {}).get("attributes", {}).get("version"), d.get("internalBuildState"), "expired" if x["attributes"]["expired"] else "")
    print("tester groups", [(g["attributes"]["isInternalGroup"], g["attributes"].get("hasAccessToAllBuilds")) for g in get(f"apps/{app['id']}/betaGroups") or []])
    r = get(f"appStoreVersions/{ver['id']}/appStoreReviewDetail"); a = r["attributes"] if r else {}
    print("reviewer: note", len(a.get("notes") or ""), "letters, sign-in", a.get("demoAccountRequired"), "contact filled in:", {k: bool(a.get(k)) for k in ("contactFirstName", "contactLastName", "contactPhone", "contactEmail")})
    print("price", [(x["attributes"].get("customerPrice")) for x in (api(f"appPriceSchedules/{app['id']}/manualPrices?include=appPricePoint", must=False) or {}).get("included", [])])
    av = get(f"apps/{app['id']}/appAvailabilityV2"); T = (api(f"appAvailabilities/{av['id']}/territoryAvailabilities?limit=200&include=territory", v="v2", must=False) or {}).get("data", []) if av else []
    print("countries", av and av["attributes"], [x["relationships"]["territory"]["data"]["id"] for x in T if x["attributes"]["available"]][:10], "of", len(T))

def pictures(vl):
    sets = [s for s in get(f"appStoreVersionLocalizations/{vl['id']}/appScreenshotSets") or [] if s["attributes"]["screenshotDisplayType"] == SHOTS]
    files = sorted(HERE.glob("[0-9][0-9].png")); sid = sets[0]["id"] if sets else None
    old = get(f"appScreenshotSets/{sid}/appScreenshots?limit=50") or [] if sid else []
    if [(x["attributes"]["fileName"], x["attributes"].get("sourceFileChecksum")) for x in old] == [(f.name, hashlib.md5(f.read_bytes()).hexdigest()) for f in files]: return print("pictures: already there")
    if any(x["attributes"]["fileName"].split(".")[0] not in {f.stem for f in files} for x in old): return BAD.append("pictures") or print("::error::there are other pictures in the slot, so nothing was replaced")
    for x in old: api(f"appScreenshots/{x['id']}", method="DELETE")      # only ones this script put there
    if not sid:
        r = api("appScreenshotSets", {"data": {"type": "appScreenshotSets", "attributes": {"screenshotDisplayType": SHOTS}, "relationships": {"appStoreVersionLocalization": ak.link("appStoreVersionLocalizations", vl["id"])}}})
        if not r: return
        sid = r["data"]["id"]
    ids = []
    for f in files:
        b = f.read_bytes(); r = api("appScreenshots", {"data": {"type": "appScreenshots", "attributes": {"fileName": f.name, "fileSize": len(b)}, "relationships": {"appScreenshotSet": ak.link("appScreenshotSets", sid)}}})
        if not r: return
        for o in r["data"]["attributes"]["uploadOperations"]:
            urllib.request.urlopen(urllib.request.Request(o["url"], b[o["offset"]:o["offset"] + o["length"]], {h["name"]: h["value"] for h in o["requestHeaders"]}, method=o["method"]), timeout=120).read()
        patch("appScreenshots", r["data"]["id"], {"uploaded": True, "sourceFileChecksum": hashlib.md5(b).hexdigest()}); ids.append(r["data"]["id"])
    api(f"appScreenshotSets/{sid}/relationships/appScreenshots", {"data": [{"type": "appScreenshots", "id": i} for i in ids]}, "PATCH")

def wide(app, vl, what, word):
    """header.mp4 (loops at the top of the page) or search.mp4 (loops in search results), for iOS 27 and later: goes in Apple's library first, then on the page."""
    f = HERE / (what + ".mp4")
    if not f.exists(): return
    b = f.read_bytes(); name = what + " " + hashlib.md5(b).hexdigest()[:12]; kind = "appAssetLibraryVideos"
    lib = get(f"apps/{app['id']}/assetLibrary", must=True); ref = (get("appAssetLibraryRefData?fields[appAssetLibraryRefData]=placementTypes", must=True) or [None])[0]
    if not lib or not ref: return
    P, spec = next(((v, x) for x in ref["attributes"]["placementTypes"] for v in x.values() if isinstance(v, str) and word in v), (None, None))
    if not P: print("::error::Apple's list has no place for", what); return BAD.append(what)
    groups = [next(v for k, v in m.items() if k != "specs") for m in spec.get("specMappings", [])]
    print(what, "goes in", P, groups)
    vid = next((x for x in get(f"appAssetLibraries/{lib['id']}/videos?limit=200", must=True) or [] if x["attributes"].get("referenceName") == name and x["attributes"]["state"] not in ("AWAITING_UPLOAD", "FAILED")), None)
    if not vid:
        r = api(kind, {"data": {"type": kind, "attributes": {"fileName": f.name, "fileSize": len(b), "category": "CREATIVE_ASSETS", "referenceName": name}, "relationships": {"assetLibrary": ak.link("appAssetLibraries", lib["id"])}}})
        if not r: return
        vid = r["data"]
        for o in vid["attributes"]["uploadOperations"]:
            urllib.request.urlopen(urllib.request.Request(o["url"], b[o["offset"]:o["offset"] + o["length"]], {h["name"]: h["value"] for h in o["requestHeaders"]}, method=o["method"]), timeout=120).read()
        patch(kind, vid["id"], {"uploaded": True})
    for _ in range(20):
        a = get(f"{kind}/{vid['id']}", must=True)["attributes"]
        if a["state"] not in ("AWAITING_UPLOAD", "UPLOAD_COMPLETE", "PROCESSING"): break
        time.sleep(8)
    print(what, "video:", a["state"], a.get("stateDetails") or "")
    if a["state"] in ("FAILED", "AWAITING_UPLOAD", "UPLOAD_COMPLETE", "PROCESSING"): return BAD.append(what)
    if a.get("previewFrameTimeCode") != STILL and a["state"] in ("COMPLETE", "PREPARE_FOR_SUBMISSION"): patch(kind, vid["id"], {"previewFrameTimeCode": STILL})
    old = get(f"appStoreVersionLocalizations/{vl['id']}/placements?filter[placementType]={P}&include=image,video&limit=50", must=True) or []; there = {}
    for x in old:
        if ((x.get("relationships", {}).get("video") or {}).get("data") or {}).get("id") == vid["id"]: there[x["attributes"]["placementGroup"]] = 1
        else: api(f"appAssetLibraryPlacements/{x['id']}", method="DELETE")      # takes the old one off this version, it stays in the library
    for g in groups:
        if g not in there: print(what, "on", g, bool(api("appAssetLibraryPlacements", {"data": {"type": "appAssetLibraryPlacements", "attributes": {"placementType": P, "placementGroup": g}, "relationships": {"video": ak.link(kind, vid["id"]), "appStoreVersionLocalization": ak.link("appStoreVersionLocalizations", vl["id"])}}})))

def new(v):
    app, _, ver, _, _ = page(); a = ver["attributes"]
    if a["versionString"] == v: return print("version", v, "is already there")
    if a.get("appStoreState") != "READY_FOR_SALE": ak.stop(f"version {a['versionString']} isn't out yet, so {v} wasn't started")
    r = api("appStoreVersions", {"data": {"type": "appStoreVersions", "attributes": {"platform": "IOS", "versionString": v, "releaseType": "MANUAL"}, "relationships": {"app": ak.link("apps", app["id"])}}})
    print("version", v, "started" if r else "NOT started")

def fill(build):
    app, info, ver, il, vl = page(); t = lambda *k: {x: TEXT[x] for x in k}
    if ver["attributes"].get("appStoreState") not in ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED"): ak.stop("the version can't be edited now")
    patch("appInfoLocalizations", il["id"], t("subtitle", "privacyPolicyUrl"))
    patch("appInfos", info["id"], rel={"primaryCategory": ak.link("appCategories", "WEATHER")})
    patch("apps", app["id"], {"contentRightsDeclaration": "USES_THIRD_PARTY_CONTENT"})
    patch("appStoreVersions", ver["id"], {**t("copyright"), "releaseType": "MANUAL"})
    patch("appStoreVersionLocalizations", vl["id"], t("description", "keywords", "promotionalText", "supportUrl", "marketingUrl", *(["whatsNew"] if ver["attributes"]["versionString"] != "1.0" else [])))      # the first version has no "What's New"
    r = get(f"appStoreVersions/{ver['id']}/appStoreReviewDetail"); note = {"notes": TEXT["notes"], "demoAccountRequired": False}
    if r and r["attributes"].get("notes") == note["notes"]: print("reviewer's note: already there")
    elif r: patch("appStoreReviewDetails", r["id"], note)
    else: print("reviewer's note saved" if api("appStoreReviewDetails", {"data": {"type": "appStoreReviewDetails", "attributes": note, "relationships": {"appStoreVersion": ak.link("appStoreVersions", ver["id"])}}}) else "reviewer's note NOT saved")
    age = get(f"appInfos/{info['id']}/ageRatingDeclaration", must=True)
    if age: patch("ageRatingDeclarations", age["id"], ages(age["attributes"]))
    if not (api(f"appPriceSchedules/{app['id']}/manualPrices", must=False) or {}).get("data"):
        free = [p for p in get(f"apps/{app['id']}/appPricePoints?filter[territory]=USA&limit=20", must=True) or [] if float(p["attributes"]["customerPrice"]) == 0]
        r = free and api("appPriceSchedules", {"data": {"type": "appPriceSchedules", "relationships": {"app": ak.link("apps", app["id"]), "baseTerritory": ak.link("territories", "USA"), "manualPrices": {"data": [{"type": "appPrices", "id": "${free}"}]}}},
            "included": [{"type": "appPrices", "id": "${free}", "attributes": {"startDate": None}, "relationships": {"appPricePoint": ak.link("appPricePoints", free[0]["id"])}}]})
        print("price: free" if r else "price NOT saved")
    if not get(f"apps/{app['id']}/appAvailabilityV2"):
        all_ = [x["id"] for x in get("territories?limit=200", must=True) or []]      # Apple wants every country named
        r = api("appAvailabilities", {"data": {"type": "appAvailabilities", "attributes": {"availableInNewTerritories": False}, "relationships": {"app": ak.link("apps", app["id"]), "territoryAvailabilities": {"data": [{"type": "territoryAvailabilities", "id": "${%s}" % c} for c in all_]}}},
            "included": [{"type": "territoryAvailabilities", "id": "${%s}" % c, "attributes": {"available": c == "USA"}, "relationships": {"territory": ak.link("territories", c)}} for c in all_]}, v="v2")
        print("country: United States" if r else "country NOT saved")
    pictures(vl); wide(app, vl, "header", "PRODUCT_PAGE_HEADER"); wide(app, vl, "search", "SEARCH")
    if build:
        b = get(f"builds?filter[app]={app['id']}&filter[version]={build}&filter[processingState]=VALID", must=True)
        if b: print("build attached:", api(f"appStoreVersions/{ver['id']}/relationships/build", {"data": {"type": "builds", "id": b[0]["id"]}}, "PATCH") is not None)
        else: BAD.append("build"); print("::error::Apple hasn't finished with build", build)

def canada():
    """Canada joins the store countries, but only once 1.0.2 is the version people get: older ones have no Canadian weather."""
    app = page()[0]; live = [v["attributes"]["versionString"] for v in get(f"apps/{app['id']}/appStoreVersions?filter[platform]=IOS&filter[appStoreState]=READY_FOR_SALE&limit=5", must=True) or []]
    if not any(tuple(map(int, v.split("."))) >= (1, 0, 2) for v in live): BAD.append("Canada"); return print("::error::Canada waits for 1.0.2; out now:", live)
    av = get(f"apps/{app['id']}/appAvailabilityV2", must=True); T = av and get(f"appAvailabilities/{av['id']}/territoryAvailabilities?limit=200&include=territory", v="v2", must=True) or []
    t = [x["id"] for x in T if x["relationships"]["territory"]["data"]["id"] == "CAN"]
    if t: patch("territoryAvailabilities", t[0], {"available": True})
    else: BAD.append("Canada"); print("::error::Canada isn't on Apple's list")

def ages(now):
    """No to everything, except what the outside reports do. Goes by the questions Apple's own answer lists."""
    flags = {"advertising", "gambling", "datingAndRelationships", "healthOrWellnessTopics", "lootBox", "messagingAndChat", "parentalControls", "ageAssurance", "unrestrictedWebAccess", "socialMedia", "socialMediaAgeRestricted", *YES}
    skip = {"kidsAgeBand", "ageRatingOverride", "ageRatingOverrideV2", "koreaAgeRatingOverride", "gracRatingClassificationNumber", "developerAgeRatingInfoUrl", "gamblingAndContests", "seventeenPlus"}
    return {k: (k in YES) if k in flags or isinstance(v, bool) else "NONE" for k, v in now.items() if k not in skip}

if __name__ == "__main__":
    team, kid, iss = ak.four(); TOKEN = ak.TOKEN = ak.token(kid, iss)
    if sys.argv[1] == "new": new(sys.argv[2])
    if sys.argv[1] == "fill": fill(sys.argv[2] if len(sys.argv) > 2 else ""); print("---- now it has"); time.sleep(20)
    if sys.argv[1] == "canada": canada()
    look()
    if BAD: ak.stop("not saved or not read: " + ", ".join(BAD))
