import glob, hashlib, sys
sys.path.insert(0, "scripts/blend"); from run import Store
b = b"".join(open(f, "rb").read() for f in sorted(glob.glob("up/*.part*"))); assert hashlib.sha256(b).hexdigest() == "24a3452b7115b03c89e126196bac18f81c2a7eff9121175a807a94c443db785b"
st = Store(""); st.c.put_object(Bucket=st.b, Key="model/rain-net-heavy-1.onnx", Body=b, ContentType="application/octet-stream", CacheControl="no-store"); print("stored", len(b), "bytes")
