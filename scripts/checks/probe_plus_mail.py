"""Does the emailed sign-in code go out? Asks the live server to send one to our own address (the first "free" one in server/plus.json), nobody else. Prints the answer only."""
import json, pathlib, urllib.error, urllib.request
to = json.loads((pathlib.Path(__file__).resolve().parents[2] / "server" / "plus.json").read_text())["free"][0]
def ask(what, j):
    try:
        with urllib.request.urlopen(urllib.request.Request("https://alerts.communicatewx.com:8443/v1/plus/" + what, json.dumps(j).encode(), {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}), timeout=40) as r: return r.status, r.read(300).decode() if what != "start" else "ok"
    except urllib.error.HTTPError as e: return e.code, e.read(300).decode()
print("start", ask("start", {})); print("code to our own address", ask("code", {"email": to}), "(200 = Gmail took it)"); print("wrong code", ask("signin", {"email": to, "code": "x"}))
