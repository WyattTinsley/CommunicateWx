"""For android/test.js on GitHub: answers map requests at localhost:8099 straight from storage, because the map server's public address gives
GitHub's machines a robot check. Needs the read-only R2 settings (see scripts/r2read.py)."""
import http.server, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "scripts"))
import r2read

S3 = r2read._client() or sys.exit("no storage settings")


class Maps(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        rng = self.headers.get("Range")
        try:
            o = S3.get_object(Bucket=os.environ["R2_BUCKET"], Key=self.path.split("?")[0].lstrip("/"), **({"Range": rng} if rng else {}))
            code, body, kind = 206 if o.get("ContentRange") else 200, o["Body"].read(), o.get("ContentType") or "application/octet-stream"
        except Exception as e:
            code, body, kind = 404 if "NoSuchKey" in str(e) else 502, b"", "text/plain"
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a): pass


http.server.ThreadingHTTPServer(("127.0.0.1", 8099), Maps).serve_forever()
