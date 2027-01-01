"""Build site/places.json (city search on My Forecast) from site/zips.json.

One row per city + state: [name, state, lat*100, lon*100, number of ZIP codes]. The ZIP count
is a rough size ranking (big cities have many ZIPs), used to sort search matches.
Run again only if zips.json changes: python scripts/make_places.py
"""
import json
import re
from collections import defaultdict
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
Z = json.loads((SITE / "zips.json").read_text())
# ZIP codes that belong to one company or office (mail only) carry its name instead of a town's, so an airport could be
# labelled "Assc Doctors Ins". They are dropped from zips.json; a few postal short forms get the town's real name.
NOT_TOWNS = set("""115 Crm Firms|115 Firms|Aaa,VA|Abmps|Abumps|Alliance Data Systems|Allstate Insurance Co|American Express|American Greeting Card|Ameritrust Card Center|Amsouth Bank|Appalachian Pwr
Ariz Correctional Ctr|Arizona State Lottery|Assc Doctors Ins|At&t|Bank Of America|Bank Of New York|Bell Atlantic Telephone Co|Bendix Corp|Beneficial Natl Bank|Blair Return Center|Blue Cross Blue Shield|Brm
Buffums|Bureau Business Practice|Cablevision|Cancer Fund Of Amer Brm|Cds Brm|Census Bureau|Centerre Bank Of Kc|Citibank|Citicorp Services Inc|City National Bank|Cleveland Elec Ill Co|Contest Mail
Continental Telephone|Damark|Decorative Craft Ideas|Defense Finance Accounting|Dhs|Duguesne Light Co|Eastern States Bkcard Assoc|Express Mail Reporting Syste|Far,CA|Federal Communications Com|Firm Holdouts|Firms
First Consumers Nat Bank|First National Bank|First National Bank Of Fl|First Natl Bank Mail Service|First Union Bank|Gap Inc Direct|Gen Electric|General Telephone|Goodwill Games 1990|Greyhound Dial Corp
Gurneys Seed & Nursery Co|Homeside Lending Inc|Internal Revenue|J C Penney Co|Joseph Horne Co|Kansas Lottery|Kemper Ins Co|Liberty Mutual|Lockheed Corp|Macys Of California|Marden Kane Inc|Marine Corps Institute
Merchants National Bank|Metropolitan Edison Co|Midlantic National Bank|Muscular Dystrophy|National Wildlife Assoc|Nationwide Fulfill Systems|Naval Reserve Pers Ctr|Naval Supply Center|Nw Natural|Ny Telephone|Oxmoor House
Pacific Area Office|Pacific Gas & Electric|Pacific Tel|Parcel Return Service|Parisians Inc|Philip Morris|Roadway Express|Sbc|Sears Roebuck|Sf International Service Ctr|Shared Firm Zip|Shell Oil Box 150|Shell Oil Box 160
Southern California Gas Comp|Spotts Inc|Springfield Bmc|State Board Of Insurance|State Farm Ins|State Farm Insurance|Suburb Maryland Fac|Texas Dept Of Correction|The Mail Box|Tn Dept Of Health Environ|Tn Dept Of Human Svc
Us Bank|Us West|Visa Lottery State Dept|Wa State Lottery|Wachovia Master Chrg|Wells Fargo Bank|West One Bank|Weyerhaeuser Co|World Vision International""".replace("\n", "|").split("|"))
FULL = {"Atl,GA": "Atlanta", "Bham,AL": "Birmingham", "Hon,HI": "Honolulu", "Mem,TN": "Memphis", "Mphs,TN": "Memphis", "Kng Of Prussa,PA": "King Of Prussia"}
FULL |= {"Lees Summit,MO": "Lee's Summit", "Land O Lakes,FL": "Land O' Lakes", "Land O Lakes,WI": "Land O' Lakes", "Winston Salem,NC": "Winston-Salem", "Wilkes Barre,PA": "Wilkes-Barre", "Fe Warren Afb,WY": "F. E. Warren AFB", "Fe Warren AFB,WY": "F. E. Warren AFB"}
def tidy(n):
    """The postal list's names the way people write them: McAllen, O'Fallon, Coeur d'Alene, King of Prussia, Shaw AFB."""
    n = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m[1].upper(), n)
    n = re.sub(r"\bA F B\b|\bAfb\b", "AFB", n)
    n = re.sub(r"^([OD]) (?=[A-Z][a-z])", r"\1'", n); n = re.sub(r" D (?=[A-Z][a-z])", " d'", n)
    n = re.sub(r"(?<=[a-z] )(Of|The|And|On|In|At|By|Or|Du)(?= [A-Z])", lambda m: m[0].lower(), n)
    return re.sub(r"-([a-z])", lambda m: "-" + m[1].upper(), n)
n0 = len(Z)
Z = {z: [la, lo, tidy(FULL.get(f"{c},{st}", c)), st] for z, (la, lo, c, st) in Z.items() if c not in NOT_TOWNS and f"{c},{st}" not in NOT_TOWNS}
(SITE / "zips.json").write_text(json.dumps(Z, separators=(",", ":"), ensure_ascii=False))
print(n0 - len(Z), "business-only ZIP codes dropped")
acc = defaultdict(lambda: [0, 0, 0])
for la, lo, city, st in Z.values():
    if st in ("AE", "AA", "AP"):   # military mail, no real place
        continue
    a = acc[(city, st)]
    a[0] += la; a[1] += lo; a[2] += 1
rows = [[c, s, round(a[0] / a[2]), round(a[1] / a[2]), a[2]] for (c, s), a in acc.items()]
for r in rows:                                                 # New York has ZIP codes out on Long Island (tax offices), which pulled its average 50 miles east
    if r[:2] == ["New York", "NY"]: r[2:4] = [4075, -7398]
rows.sort(key=lambda r: (-r[4], r[0]))
(SITE / "places.json").write_text(json.dumps(rows, separators=(",", ":"), ensure_ascii=False))
print(len(rows), "places")
