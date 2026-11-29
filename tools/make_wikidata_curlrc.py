"""Write tools/wikidata_coords.curlrc: the Wikidata items (with coordinates) of the places in data/index/entities.json.

    py -3.13 tools\\make_wikidata_curlrc.py

The file asks for 50 places in one request (wbgetentities by the title of the English Wikipedia article), so the whole
list needs about nine requests, two seconds apart. A place whose name is not the title of an article, or is the title
of a list of several places, comes back with no coordinate; those are looked up one by one afterwards.
The owner runs curl with the file (see its first lines). No network is used here.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = "C:/Users/ezrab/Ezra Brandt/Claude/judaica/corpora/wikidata/coords"
SKIP = re.compile(r"^(Sights|Congregations|Synagogues|The |Land of|Holy Land)", re.I)

ents = json.loads((ROOT / "data" / "index" / "entities.json").read_text(encoding="utf-8"))
rows = []
for x in ents:
    if x["type"] != "place" or SKIP.match(x["name"]):
        continue
    name = re.split(r"\s*[(,;]", x["name"])[0].strip()
    if name:
        rows.append((x["id"], name))
lines = [
    "# Wikidata items and coordinates for the places of Ma'agal Tov (issue 9, the map). Run in a terminal:",
    '#   curl.exe --config "C:/Users/ezrab/Ezra Brandt/Claude/judaica/maagal-tov/tools/wikidata_coords.curlrc"',
    "# %d requests of 50 places, two seconds apart. One JSON file per request is written to the output-dir." % ((len(rows) + 49) // 50),
    "location", "create-dirs", "show-error", "retry = 5", "retry-delay = 10", 'rate = "30/m"',
    'user-agent = "maagal-tov-map/0.2 (research script)"',
    f'output-dir = "{OUT_DIR}"',
]
for i in range(0, len(rows), 50):
    titles = "|".join(n for _, n in rows[i:i + 50])
    lines.append("url = \"https://www.wikidata.org/w/api.php?action=wbgetentities&sites=enwiki&titles="
                 + quote(titles, safe="") + "&props=claims%7Clabels%7Cdescriptions%7Csitelinks&languages=en&sitefilter=enwiki&format=json\"")
    lines.append(f'output = "batch{i // 50 + 1:02d}.json"')
(ROOT / "tools" / "wikidata_coords.curlrc").write_text("\n".join(lines) + "\n", encoding="utf-8")
(ROOT / "tools" / "wikidata_places.tsv").write_text("\n".join(f"{a}\t{b}" for a, b in rows) + "\n", encoding="utf-8")
old = ROOT / "tools" / "wikidata_places.curlrc"
if old.exists():
    old.unlink()
print(len(rows), "places,", (len(rows) + 49) // 50, "requests")
