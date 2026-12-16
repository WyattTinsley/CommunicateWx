import os, runpy
os.environ["PART"] = "meteo"
runpy.run_path("scripts/probe_sweep.py", run_name="__main__")
