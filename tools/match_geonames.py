"""Match the places of data/index/entities.json to GeoNames (cities500) and write data/index/places_geo.json.

    py -3.13 -I tools\\match_geonames.py

Input: C:\\Users\\ezrab\\Ezra Brandt\\Claude\\judaica\\corpora\\geonames\\cities500.zip (downloaded by the owner from
download.geonames.org; every place of more than 500 people). A place is matched by its name, its ASCII name or one of
its alternate names. Where several places have the name, the one in a country of the Ḥida's journeys with the most
people is taken, and the entry is marked "check": true when a second candidate in those countries is not much
smaller. Hand corrections are in data/index/places_geo_fix.json: {place id: geonames id, or null for "not a town"}.
Its lists "_ok" and "_check" hold the place ids whose first candidate was confirmed, or which stay uncertain.
"""
import io
import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
ZIP = Path(r"C:\Users\ezrab\Ezra Brandt\Claude\judaica\corpora\geonames\cities500.zip")
COUNTRIES = set("IT FR NL DE BE GB CH AT TN EG TR IL PS LB SY GR CY LY DZ HR SI MT MC SM ES PT PL CZ HU JO SA RU UA".split())
SKIP = re.compile(r"^(Sights|Congregations|Synagogues|The |Land of|Holy Land)", re.I)


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", s.replace("ḥ", "h")).strip()


index = {}
rows = {}
with zipfile.ZipFile(ZIP) as z:
    name = [n for n in z.namelist() if n.endswith(".txt")][0]
    for line in io.TextIOWrapper(z.open(name), encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if len(f) < 15 or f[8] not in COUNTRIES:
            continue
        gid = f[0]
        rows[gid] = {"id": gid, "name": f[1], "lat": float(f[4]), "lon": float(f[5]), "cc": f[8], "adm": f[10], "pop": int(f[14] or 0)}
        for n in {f[1], f[2], *f[3].split(",")}:
            k = norm(n)
            if k:
                index.setdefault(k, set()).add(gid)

fixp = ROOT / "data" / "index" / "places_geo_fix.json"
fix = json.loads(fixp.read_text(encoding="utf-8")) if fixp.exists() else {}
ents = json.loads((ROOT / "data" / "index" / "entities.json").read_text(encoding="utf-8"))
out, report = {}, []
for x in ents:
    if x["type"] != "place" or SKIP.match(x["name"]):
        continue
    pid = x["id"]
    name = re.split(r"\s*[(,;]", x["name"])[0].strip()
    alt = re.findall(r"\(([^)]+)\)", x["name"])
    if pid in fix:
        if fix[pid] is None:
            report.append((pid, name, "skip", "", ""))
            continue
        r = rows[str(fix[pid])]
        out[pid] = {"name": name, "lat": r["lat"], "lon": r["lon"], "geonames": int(r["id"]), "as": r["name"], "cc": r["cc"], "check": pid in fix.get("_check", [])}
        report.append((pid, name, "fixed", f"{r['name']} {r['cc']} {r['pop']}", ""))
        continue
    cands = set()
    for n in [name] + alt:
        cands |= index.get(norm(n), set())
    cs = sorted((rows[g] for g in cands), key=lambda r: -r["pop"])
    if not cs:
        report.append((pid, name, "none", "", ""))
        continue
    r = cs[0]
    second = cs[1] if len(cs) > 1 else None
    check = bool(second and second["pop"] * 20 > r["pop"])
    check = (check and pid not in fix.get("_ok", [])) or pid in fix.get("_check", [])
    out[pid] = {"name": name, "lat": r["lat"], "lon": r["lon"], "geonames": int(r["id"]), "as": r["name"], "cc": r["cc"], "check": check}
    report.append((pid, name, "check" if check else "ok", f"{r['name']} {r['cc']} {r['adm']} {r['pop']}",
                   "; ".join(f"{c['id']}={c['name']} {c['cc']} {c['adm']} {c['pop']}" for c in cs[1:4])))
(ROOT / "data" / "index" / "places_geo.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
n = {k: sum(1 for r in report if r[2] == k) for k in ("ok", "check", "none", "fixed", "skip")}
print(n)
want = sys.argv[1] if len(sys.argv) > 1 else "check"
for pid, name, st, a, b in report:
    if st == want or want == "all":
        print(f"{pid} | {name} | {a} | {b}"[:230])
