"""How much is in storage, by folder (GB, files, newest file), and what it costs a month over the 10 GB that are free."""
import os, collections, boto3
c = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], region_name="auto"); n = collections.Counter(); k = collections.Counter(); at = {}
for p in c.get_paginator("list_objects_v2").paginate(Bucket=os.environ.get("R2_BUCKET", "wyattsweather")):
    for o in p.get("Contents", []):
        a = o["Key"].split("/"); q = "/".join(a[:3] if a[0] in ("h", "aimodel", "lane", "eu", "eun", "ak", "wd") and len(a) > 3 else a[:1]); n[q] += o["Size"]; k[q] += 1; at[q] = max(at.get(q, ""), f"{o['LastModified']:%Y-%m-%d}")
t = sum(n.values()) / 1e9
for q, v in n.most_common(400): print(f"{v / 1e9:8.2f} GB {k[q]:7d}  newest {at[q]}  {q}")
print(f"total {t:.1f} GB, about ${max(0, t - 10) * .015:.2f} a month")
