"""Can our Google service account read WeatherNext 3's free summary files, and what's in them? Never prints the key."""
import json, os, requests
from google.auth.transport.requests import Request
from google.oauth2 import service_account
try: k = json.loads(os.environ.get("WEATHERNEXT_KEY") or "{}")
except ValueError: raise SystemExit("WEATHERNEXT_KEY isn't the whole JSON file")
if k.get("type") != "service_account": raise SystemExit("WEATHERNEXT_KEY is " + ("empty" if not k else "JSON, but not a service account key"))
try:
    c = service_account.Credentials.from_service_account_info(k, scopes=["https://www.googleapis.com/auth/devstorage.read_only"]); c.refresh(Request())
except Exception as e: raise SystemExit("Google refused the key: " + type(e).__name__)
print("signed in"); H = {"Authorization": "Bearer " + c.token}
def ls(b, p="", n=40):
    r = requests.get(f"https://storage.googleapis.com/storage/v1/b/{b}/o", params={"prefix": p, "delimiter": "/", "maxResults": n}, headers=H, timeout=60)
    if r.status_code != 200: print(b, p, r.status_code, r.json().get("error", {}).get("message", "")[:160]); return [], []
    j = r.json(); return j.get("prefixes", []), [(o["name"], int(o["size"]), o["updated"][:16]) for o in j.get("items", [])]
def get(b, n): r = requests.get(f"https://storage.googleapis.com/{b}/{n}", headers=H, timeout=120); return r.content if r.status_code == 200 else print(n, r.status_code)
for b in ("weathernext3_statistics_spatial", "weathernext_3_0_0_statistics", "weathernext_3_0_0_ensembles"):
    P, F = ls(b, n=1000); print("==", b, len(P), P[:3], P[-4:], F[:5]); d = 0
    while P and d < 6:
        p = P[-1]; P, F = ls(b, p, 1000); d += 1; print("  ", p, len(P), P[:3], P[-3:], len(F), F[:6])
        z = next((n for n, _, _ in F if n.endswith("zarr.json")), None)
        if z:
            m = json.loads(get(b, z) or b"{}"); C = (m.get("consolidated_metadata") or {}).get("metadata", {}); print("   zarr", z, str(m.get("attributes"))[:600])
            for v, a in C.items(): print("     ", v, a.get("shape"), a.get("dimension_names"), a.get("data_type"), (a.get("chunk_grid") or {}).get("configuration"), str(a.get("codecs"))[:260])
            break
