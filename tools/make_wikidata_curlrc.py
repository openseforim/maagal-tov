"""Write tools/wikidata_places.curlrc: one Wikidata search per place of data/index/entities.json.

    py -3.13 tools\\make_wikidata_curlrc.py

The owner then runs curl with that file (see the head of the file). No network is used here.
Stage 2 (coordinates of the chosen items) is written after the search results are read.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = "C:/Users/ezrab/Ezra Brandt/Claude/_corpora/wikidata/search"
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
    "# Wikidata search for the places of Ma'agal Tov (issue 9, the map). Run in a terminal:",
    '#   curl --config "C:/Users/ezrab/Ezra Brandt/Claude/maagal-tov/tools/wikidata_places.curlrc"',
    "# One small JSON file per place is written to the output-dir. About %d requests." % len(rows),
    "location", "create-dirs", "silent", "show-error", "retry = 3",
    'user-agent = "maagal-tov-map/0.1 (research script)"',
    f'output-dir = "{OUT_DIR}"',
]
for pid, name in rows:
    lines.append(f'url = "https://www.wikidata.org/w/api.php?action=wbsearchentities&search={quote(name)}&language=en&uselang=en&type=item&limit=7&format=json"')
    lines.append(f'output = "{pid}.json"')
(ROOT / "tools" / "wikidata_places.curlrc").write_text("\n".join(lines) + "\n", encoding="utf-8")
(ROOT / "tools" / "wikidata_places.tsv").write_text("\n".join(f"{a}\t{b}" for a, b in rows) + "\n", encoding="utf-8")
print(len(rows), "places written")
