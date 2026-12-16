import os, runpy
os.environ["PART"] = "meteo"
runpy.run_path("scripts/checks/probe_sweep.py", run_name="__main__")
