# Rain / Snow / Ice radar: can the browser read IEM's reflectivity tiles and Environment Canada's precip type?
# The layer fetch()es both and reads their pixels, so each needs a CORS header that allows communicatewx.com.
import io, re, time, requests
from PIL import Image

ORIGIN = "https://communicatewx.com"
IEM = "https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/"
GEOMET = "https://geo.weather.gc.ca/geomet"
H = {"Origin": ORIGIN, "User-Agent": "Mozilla/5.0 CommunicateWx check"}

src = open("site/radar.js").read()
hexs = re.search(r'N0Q_HEX="([0-9a-f]+)"', src).group(1)
table = {tuple(int(hexs[i*6+j*2:i*6+j*2+2], 16) for j in range(3)): -32 + i*.5 for i in range(len(hexs)//6)}

def get(url):
    try:
        r = requests.get(url, headers=H, timeout=30)
        return r
    except Exception as e:
        print("  ERROR", url[:120], e); return None

# Zoom-5/6 tiles over the eastern and central US
tiles = [(5, 8, 11), (5, 9, 12), (5, 7, 11), (6, 17, 24), (6, 16, 23), (5, 9, 11), (5, 8, 12)]
now = int(time.time() // 300 * 300)
print("== IEM reflectivity tiles ==")
for m in ["", "-m05m", "-m30m", "-m55m"]:
    z, x, y = tiles[0]
    r = get(f"{IEM}nexrad-n0q-900913{m}/{z}/{x}/{y}.png?t={now}")
    if r is None: continue
    print(f"  n0q{m or ' (now)'}: HTTP {r.status_code}, ACAO={r.headers.get('Access-Control-Allow-Origin')!r}, type={r.headers.get('Content-Type')}, {len(r.content)} bytes")
tot = exact = near = echo = 0
for z, x, y in tiles:
    r = get(f"{IEM}nexrad-n0q-900913/{z}/{x}/{y}.png?t={now}")
    if r is None or not r.ok: continue
    im = Image.open(io.BytesIO(r.content)).convert("RGBA")
    for n, (R, G, B, A) in (im.getcolors(1 << 20) or []):
        if A < 128: continue
        tot += n
        if (R, G, B) in table: exact += n
        elif min((R-a)**2+(G-b)**2+(B-c)**2 for a, b, c in table) < 300: near += n
        if (R, G, B) in table and table[(R, G, B)] >= 12: echo += n
print(f"  opaque pixels {tot}: exact table match {exact}, near match {near}, unmatched {tot-exact-near}; >=12 dBZ {echo}")
for u in [f"{IEM}uscounties/6/17/24.png", "https://mesonet.agron.iastate.edu/c/tile.py/1.0.0/uscounties/6/17/24.png",
          "https://mesonet.agron.iastate.edu/c/c.py/1.0.0/uscounties/6/17/24.png", "https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/usstates/6/17/24.png",
          "https://mesonet.agron.iastate.edu/c/tile.py/1.0.0/usstates/6/17/24.png",
          "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Current/MapServer/export?bbox=-10018754,3757032,-9392582,4383204&bboxSR=3857&imageSR=3857&size=256,256&format=png32&transparent=true&layers=show:84&f=image"]:
    r = get(u)
    if r is not None:
        n = -1
        if r.ok and r.headers.get("Content-Type","").startswith("image"):
            n = sum(c for c, px in Image.open(io.BytesIO(r.content)).convert("RGBA").getcolors(1 << 20) if px[3] >= 128)
        print(f"  {u[:110]}: HTTP {r.status_code}, {r.headers.get('Content-Type')}, line pixels {n}")
r = get("https://mesonet.agron.iastate.edu/c/tile.py/1.0.0/")
if r is not None: print("  TMS list:", ", ".join(sorted(set(re.findall(r'title="([^"]*count[^"]*)"|/1.0.0/([a-z_0-9:-]*count[a-z_0-9:-]*)', r.text, re.I).__iter__().__class__ and [a or b for a, b in re.findall(r'title="([^"]*count[^"]*)"|/1.0.0/([a-z_0-9:-]*count[a-z_0-9:-]*)', r.text, re.I)])))[:500])

print("== Environment Canada precip type ==")
r = get(f"{GEOMET}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities&LAYER=Radar_1km_SfcPrecipType")
last = None
if r is not None:
    m = re.search(r'Radar_1km_SfcPrecipType</Name>[\s\S]*?default="([^"]+)"', r.text)
    last = m and m.group(1)
    print(f"  capabilities HTTP {r.status_code}, ACAO={r.headers.get('Access-Control-Allow-Origin')!r}, latest {last}")
if last:
    size = 40075016.686; z, x, y = tiles[0]; res = size/(256*2**z); x0 = -size/2+x*256*res; y1 = size/2-y*256*res
    bb = f"{x0:.1f},{y1-256*res:.1f},{x0+256*res:.1f},{y1:.1f}"
    r = get(f"{GEOMET}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=Radar_1km_SfcPrecipType&STYLES=&CRS=EPSG:3857&BBOX={bb}&WIDTH=256&HEIGHT=256&FORMAT=image/png&TRANSPARENT=TRUE&TIME={last}")
    if r is not None:
        ok = r.headers.get("Content-Type", "").startswith("image")
        n = sum(c for c, (_, _, _, a) in Image.open(io.BytesIO(r.content)).convert("RGBA").getcolors(1 << 20) if a >= 128) if ok else 0
        print(f"  GetMap HTTP {r.status_code}, ACAO={r.headers.get('Access-Control-Allow-Origin')!r}, typed pixels {n}")
