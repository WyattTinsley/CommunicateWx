"""Test browsers on GitHub get a Cloudflare robot check at maps.communicatewx.com (real visitors don't), so map tests
looked blank. attach(context) answers the browser's map requests straight from storage, exactly as the public address
would (including Range requests for map packs). Needs the R2 keys in the environment (probe.yml passes them)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import r2read

def attach(ctx):
    c = r2read._client()
    if not c: print("r2route: no storage keys; map requests go to the public address", flush=True); return
    def handle(route, req):
        key = r2read.key_of(req.url); rng = req.headers.get("range")
        try:
            o = c.get_object(Bucket=os.environ["R2_BUCKET"], Key=key, **({"Range": rng} if rng else {}))
            body = o["Body"].read()
            h = {"access-control-allow-origin": "*", "accept-ranges": "bytes", "content-type": o.get("ContentType") or "application/octet-stream",
                 "access-control-expose-headers": "content-range, content-length"}
            if o.get("ContentRange"): h["content-range"] = o["ContentRange"]
            route.fulfill(status=206 if rng and o.get("ContentRange") else 200, headers=h, body=body)
        except Exception as e:
            s = 404 if "NoSuchKey" in str(e) or "404" in str(e) else 502
            route.fulfill(status=s, headers={"access-control-allow-origin": "*"}, body=b"")
    ctx.route("https://maps.communicatewx.com/**", handle)
    print("r2route: map requests answered from storage", flush=True)
