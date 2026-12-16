import requests
H={"Origin":"https://communicatewx.com"}
import math
def tile(lat,lon,z):
    n=2**z; x=int((lon+180)/360*n); y=int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n); return x,y
for z in (8,10,11,12,13):
    x,y=tile(37.0,-76.5,z)
    for lay in ("ridge::AKQ-N0B-0","ridge::AKQ-N0U-0"):
        r=requests.get(f"https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/{lay}/{z}/{x}/{y}.png",headers=H,timeout=60); print(lay,z,r.status_code,len(r.content))
x,y=tile(37.0,-76.5,6)
for lay in ("hrrr::REFP-F0060-0","hrrr::REFD-F0060-0","hrrr::REFP-F0000-0","nexrad-n0q-900913","ridge::USCOMP-N0Q-0"):
    r=requests.get(f"https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/{lay}/6/{x}/{y}.png",headers=H,timeout=60); print(lay,r.status_code,len(r.content))
r=requests.get("https://mesonet.agron.iastate.edu/json/radar.py?operation=list&radar=AKQ&product=N0U&start=2026-12-16T15:00Z&end=2026-12-16T16:00Z",timeout=60);print(r.text[:200])
r=requests.get("https://mesonet.agron.iastate.edu/api/1/nws/current.json?help",timeout=60) if False else None
