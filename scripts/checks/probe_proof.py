"""Do the outside time stamp services answer, and do their stamps pass OpenSSL's own check? Then a trial lock and publish, kept on this machine."""
import datetime as dt, os, subprocess, sys, tempfile, time
t = os.environ["VERIF_LOCAL"] = tempfile.mkdtemp(); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import proof, r2read, requests
b = b"CommunicateWeather time stamp test"; open(t + "/d", "wb").write(b); S = proof.stamp(b, "x"); print(S)
print("certificates:", [requests.get(u, timeout=30).status_code for u in ("https://freetsa.org/files/cacert.pem",)]); open(t + "/ca.pem", "wb").write(requests.get("https://freetsa.org/files/cacert.pem", timeout=30).content)
for s in S:
    for ca in ("/etc/ssl/certs/ca-certificates.crt", t + "/ca.pem"): r = subprocess.run(["openssl", "ts", "-verify", "-data", t + "/d", "-in", f"{t}/{s['file']}", "-CAfile", ca], capture_output=True, text=True); print(s["by"], os.path.basename(ca), r.stdout.strip(), r.stderr.strip()[-300:])
now = dt.datetime.utcnow(); led = []; a = time.time(); now = min(now, now.replace(hour=4, minute=50)); proof.lock(now, led, r2read.get_json, stamper=lambda *_: []); print("trial lock:", [x["day"] for x in led], round(time.time() - a), "s")
