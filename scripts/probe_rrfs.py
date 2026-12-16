import requests, re
B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/"
def ls(u):
    r = requests.get(u, timeout=30); print(u, r.status_code)
    return re.findall(r'href="([^"?]+)"', r.text)
top = ls(B); print(top[-8:])
day = [x for x in top if x.startswith("rrfs.")][-1]; hrs = ls(B + day); print(hrs)
h = [x for x in hrs if re.match(r"\d\d/", x)][-1]; files = ls(B + day + h)
print(len(files)); print([f for f in files if "f012" in f][:40])
sub = [f for f in files if f.endswith("/")]; print("subdirs", sub)
for s in sub[:3]:
    ff = ls(B + day + h + s); print(s, len(ff), [f for f in ff if "f012" in f][:20])
