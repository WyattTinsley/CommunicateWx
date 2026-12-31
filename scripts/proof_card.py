"""The weekly report card as a 1080 x 1350 picture, for posting. draw(week) -> PNG bytes. Used by proof.py when a week is final."""
import datetime as dt, io, os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); FONTS = os.path.join(HERE, "..", "ios", "vendor", "fonts"); _f = {}
SHORT = {"cwxai": "CommunicateWeather AI", "cwxhr": "CommunicateWeather Short Range", "cwxnws": "Ours + Weather Service", "nws": "Weather Service", "gfs": "GFS", "ifs": "Euro", "aifs": "Euro AI", "aigfs": "AI GFS", "gefs": "GFS ensemble", "gdps": "Canadian", "ukmo": "UK Met Office", "hrrr": "HRRR", "rrfs": "RRFS"}
ROWS = (("hi", "Highs", lambda v: f"{v:.1f}°"), ("lo", "Lows", lambda v: f"{v:.1f}°"), ("pr", "Rain", lambda v: f"{v:.2f}″"), ("sn", "Snow", lambda v: f"{v:.1f}″"))
def font(name, size):
    if name not in _f:
        from fontTools.ttLib import TTFont
        t = TTFont(os.path.join(FONTS, name + ".woff2")); t.flavor = None; b = io.BytesIO(); t.save(b); _f[name] = b.getvalue()
    return ImageFont.truetype(io.BytesIO(_f[name]), size)
def draw(w, sample=False):
    im = Image.new("RGB", (1080, 1350), "#050d18"); d = ImageDraw.Draw(im); H, B, S = "BarlowCondensed-700", "Barlow-400", "Barlow-600"; day = lambda s: f"{dt.datetime.strptime(s, '%Y-%m-%d'):%B} {int(s[8:])}"
    d.text((72, 70), "Weather model report card", font=font(H, 92), fill="#f4f8fc"); d.text((72, 178), f"{day(w['from'])} to {day(w['to']) if w['from'][:7] != w['to'][:7] else int(w['to'][8:])}: who was closest, one day ahead", font=font(B, 33), fill="#b3c3d5")
    R = w["r"].get("1", {}); y = 258
    for k, name, f in ROWS:
        d.rounded_rectangle((56, y, 1024, y + 214), 34, fill="#0b1a2c", outline="#1c2f45", width=2); r = R.get(k); d.text((92, y + 28), name, font=font(S, 34), fill="#b3c3d5")
        if not r or not r.get("win"): d.text((92, y + 84), "Not enough to grade" if not r else "Too few to name a winner", font=font(H, 56), fill="#9db0c5"); y += 232; continue
        win = r["win"]; t = " and ".join(SHORT.get(m, m) for m in win) if len(win) < 3 else f"{len(win)}-way tie"; size = 68
        while d.textlength(t, font=font(H, size)) > 700: size -= 2
        d.text((92, y + 74 + (68 - size) // 2), t, font=font(H, size), fill="#f2a900" if "cwxai" in win or "cwxhr" in win else "#f4f8fc"); d.text((988, y + 60), f(r["m"][0][1]), font=font(H, 92), fill="#f4f8fc", anchor="ra")
        i = next((n for n, x in enumerate(r["m"]) if x[0] == "cwxai"), None)
        if "cwxai" in win: x = next((x for x in r["m"] if x[0] not in win), None); s = f"Next closest: {SHORT.get(x[0], x[0])}, {f(x[1])}" if x else ""
        else: s = "" if i is None else f"Our AI model: {f(r['m'][i][1])}, {({1: '1st', 2: '2nd', 3: '3rd'}).get(i + 1, f'{i + 1}th')} of {len(r['m'])}"
        d.text((92, y + 160), s, font=font(B, 30), fill="#9db0c5")
        y += 232
    d.text((72, 1206), "Average miss at 114 towns. Every forecast was locked before the day began", font=font(B, 28), fill="#b3c3d5"); d.text((72, 1242), "and graded against the National Weather Service's daily reports.", font=font(B, 28), fill="#b3c3d5"); d.text((72, 1286), "communicatewx.com/scoreboard.html", font=font(S, 30), fill="#f2a900")
    if sample: d.text((1008, 1290), "Sample numbers", font=font(S, 26), fill="#e8705f", anchor="ra")
    b = io.BytesIO(); im.save(b, "PNG", optimize=True); return b.getvalue()
