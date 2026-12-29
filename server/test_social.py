"""python server/test_social.py   Checks server/social.py without the internet."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import social as s
D, H = s.DAY, 3600
NOW = 1798402471

assert [s.num(x) for x in ("67,993", "25K", "1.2M", "0")] == [67993, 25000, 1200000, 0]
for bad in ("", "a lot", "12 views"):
    try: s.num(bad); raise SystemExit(f"accepted {bad!r}")
    except ValueError: pass
assert s.title("Rain &amp; snow #shorts #weather\nmore") == "Rain & snow"

assert s.read_youtube('"subscriberCountText":"1 subscriber","viewCountText":"67,993 views","videoCountText":"24 videos"') == {"f": 1, "v": 67993, "n": 24}
reel = {"profile_reel_node": {"node": {"creation_time": 5, "short_form_video_context": {"video": {"id": "77"}, "play_count_reduced": "1.3K"}, "x": {"message": {"text": "Hi #a"}}}}}
got = s.read_facebook(f'<meta content="2,446 followers"><script type="application/json" x>{json.dumps([reel])}</script>')
assert got["f"] == 2446 and got["v"] == 1300 and got["vids"][0]["t"] == "Hi" and got["vids"][0]["u"].endswith("/reel/77"), got
tt = {"a": {"userInfo": {"followerCount": 9, "heartCount": 3}, "videoList": [{"id": str(100 << 32), "desc": "x", "playCount": 4, "privateItem": False}, {"id": "1", "playCount": 9, "privateItem": True}]}}
got = s.read_tiktok(f'<script id="__FRONTITY_CONNECT_STATE__" type="application/json">{json.dumps(tt)}</script>')
assert (got["f"], got["v"], got["vids"][0]["at"]) == (9, 4, 100), got
for f in (s.read_youtube, s.read_facebook, s.read_tiktok, s.read_feed):       # a sign-in or "try later" page must never become a 0
    try: f("<html>Log in</html>"); raise SystemExit(f"{f.__name__} accepted a sign-in page")
    except (ValueError, StopIteration): pass

V = {"at": NOW - D - 600, "v": 50, "pts": [[NOW - D + 60, 3]]}
assert s.gain(V, NOW) == 50 and s.gain({**V, "at": NOW - 2 * D}, NOW) is None
S = s.fresh(); old = {"id": "1", "t": "old", "u": "u", "at": NOW - 5 * D, "v": 100}
s.take(S, "yt", {"f": 5, "v": 9, "n": 1}, NOW); s.take(S, "ytv", {"vids": [dict(old), {**old, "id": "2", "at": NOW - H, "v": 7}]}, NOW)
d = {v["t"] + str(v["v"]): v["d"] for v in s.page(S, NOW)["vids"]}
assert d == {"old100": None, "old7": 7}, d                                    # a day hasn't been watched yet, and a new video
s.take(S, "ytv", {"vids": [{**old, "v": 160}]}, NOW + D + 60)
assert [v["d"] for v in s.page(S, NOW + D + 60)["vids"] if v["v"] == 160] == [60]
assert S["now"]["yt"]["f"] == 5 and S["now"]["yt"]["at"] == NOW               # the video list alone doesn't make the followers look newer

new = s.page(S, NOW + D + 60)["newest"]["yt"]
assert new["u"] == "u" and new["pts"][-1] == [NOW, 7], new

P = [[t, 1, None] for t in range(NOW - 100 * D, NOW, 600)]; T = s.thin(P, NOW)
assert T[-1] == P[-1] and T[0] == P[0] and 1700 < len(T) < 2000, len(T); assert s.thin(T, NOW) == T
print("social: all good")
