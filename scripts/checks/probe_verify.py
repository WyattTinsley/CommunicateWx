"""Test run of the accuracy scorecard into a test folder on storage (wtest/verif/), never the live one."""
import os, sys, pathlib
os.environ["VERIF_PREFIX"] = "wtest/verif/"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import verify, json
s = verify.main()
print(json.dumps(s)[:3000])
