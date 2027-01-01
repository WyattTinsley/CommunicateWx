import glob, hashlib, sys
sys.path.insert(0, "scripts/blend"); from run import Store
b = b"".join(open(f, "rb").read() for f in sorted(glob.glob("up/*.part*"))); assert hashlib.sha256(b).hexdigest() == "bfb4132dfa7309fae06e34f011dea1662fad6aaa13c1531ddcd47779a0a7b4bc"
st = Store(""); st.c.put_object(Bucket=st.b, Key="model/ptype-net-1.onnx", Body=b, ContentType="application/octet-stream", CacheControl="no-store"); print("stored", len(b), "bytes")
