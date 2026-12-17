"""The always-on server's status and recent log (live/status.json), read straight from storage."""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import r2read
s = r2read.get_json("live/status.json") or {}
print("STATUS at", s.get("at"), "started", s.get("started"), "procs", s.get("procs"), "ahead", s.get("ahead"))
print("STATE", json.dumps(s.get("state")))
for l in s.get("log", []): print("LOG", l[:300].replace("\n", " | "))
hb = r2read.get_json("live/live.json") or {}; print("HEARTBEAT", json.dumps(hb)[:600])
