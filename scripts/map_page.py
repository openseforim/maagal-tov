"""Map of the Ḥida's two journeys: data/index/itinerary.json and the body of docs/map.html (called by build_site.py).

Input:
  data/index/itinerary.txt     the stops, written by hand from the diary (format in its first lines)
  data/index/places_geo.json   coordinates from GeoNames (tools/match_geonames.py)
  data/index/places_geo_wd.json  coordinates from Wikidata for places that GeoNames cities500 does not have
  data/index/entities.json     the place names

Run alone for the checks:  py -3.13 scripts/map_page.py
It prints the stops with no coordinates, the uncertain places, and every land leg that is too long for the time
between its two dates (a long leg usually means a wrong match or a missing stop).
"""
import difflib
import html
import json
import math
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDX = ROOT / "data" / "index"
e = html.escape
MONTHS = "January February March April May June July August September October November December".split()
DATE = re.compile(r"(\d{1,2}) (" + "|".join(MONTHS) + r") (1[78]\d\d)")
KINDS = ("stay", "pass", "sea", "trip")
JOURNEYS = {1: "First journey, 1753–58", 2: "Second journey, 1772–78"}
KM_PER_DAY = 75  # a land leg above this, per day between the two dates, is reported
# land legs that are long and right
LONG_OK = {
    ("place-cambrai", "place-pont-sainte-maxence"),  # the diligence, a night and a day without a halt
}


def dates_of(text):
    out = []
    for d, m, y in DATE.findall(text):
        try:
            out.append(date(int(y), MONTHS.index(m) + 1, int(d)))
        except ValueError:
            pass
    return out


def fmt_date(iso, short=False):
    if not iso:
        return ""
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{d} {MONTHS[m - 1][:3] if short else MONTHS[m - 1]} {y}"


def plain(t):
    """letters only, no marks: to see that 'Ḥalḥul' and 'Ḩalḩūl' are one name"""
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(ch for ch in t if ch.isalpha() and not unicodedata.combining(ch))


def same_name(a, b):
    a, b = plain(a), plain(b)
    return a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= 0.7


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def load_geo():
    geo = {}
    for k, v in json.loads((IDX / "places_geo.json").read_text(encoding="utf-8")).items():
        geo[k] = {"lat": v["lat"], "lon": v["lon"], "source": f"geonames:{v['geonames']}", "as": v["as"], "check": bool(v.get("check"))}
    wd = json.loads((IDX / "places_geo_wd.json").read_text(encoding="utf-8"))
    for k in wd.get("_confirmed", []):
        geo[k]["check"] = False
    for k, v in wd.items():
        if not k.startswith("_"):
            geo[k] = {"lat": v["lat"], "lon": v["lon"], "source": f"wikidata:{v['wikidata']}", "as": v["as"], "check": bool(v.get("check"))}
    return geo


def short_name(name):
    """the name without a long gloss: 'Moux (printed Mitz, ...)' -> 'Moux'; 'Rosetta (Rashid)' stays"""
    name = re.sub(r"\s*\((?:[^)]*[,;][^)]*|[^)]{22,})\)", "", name)
    return re.split(r"\s*[;,]", name)[0].strip()


def load(paras):
    """paras: build_full paragraphs with "no", "href", "en". Returns (stops, left_out, problems)."""
    by_no = {p["no"]: p for p in paras}
    ents = {x["id"]: x for x in json.loads((IDX / "entities.json").read_text(encoding="utf-8")) if x["type"] == "place"}
    geo = load_geo()
    stops, left, bad, journey, last = [], [], [], 0, None
    for n, line in enumerate((IDX / "itinerary.txt").read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("="):
            journey, last = int(line[1:]), None
            continue
        if line.startswith("~"):
            left.append({"journey": journey, "text": line[1:].strip()})
            continue
        f = [x.strip() for x in line.split("|")] + [""] * 6
        no, pid, kind, by, when, note = f[:6]
        if no not in by_no or pid not in ents or kind not in KINDS or by not in ("", "sea", "river"):
            bad.append(f"itinerary.txt line {n}: {line}")
            continue
        p = by_no[no]
        ds = dates_of(p.get("en", ""))
        if re.fullmatch(r"\d{4}-\d\d-\d\d", when):
            d = date.fromisoformat(when)
        elif re.fullmatch(r"d\d", when) or not when:
            k = int(when[1:]) - 1 if when else 0
            d = ds[k] if k < len(ds) else None
            if d is None:
                bad.append(f"itinerary.txt line {n}: paragraph {no} has no date {k + 1}")
        else:
            bad.append(f"itinerary.txt line {n}: date {when!r}")
            d = None
        if d and last and d < last:
            bad.append(f"itinerary.txt line {n}: {pid} {d} is before the stop above it ({last})")
        last = d or last
        g = geo.get(pid)
        s = {"journey": journey, "place": pid, "name": short_name(ents[pid]["name"]), "para": no, "href": p["href"],
             "date": d.isoformat() if d else None, "kind": kind}
        if by or kind == "sea":
            s["by"] = by or "sea"
        if note:
            s["note"] = note
        if g:
            s.update(lat=g["lat"], lon=g["lon"], source=g["source"], certain=not g["check"])
            if not same_name(short_name(g["as"]), s["name"]):
                s["modern"] = g["as"]
        stops.append(s)
    return stops, left, bad


def long_legs(stops):
    out = []
    for j in JOURNEYS:
        route = [s for s in stops if s["journey"] == j and s["kind"] != "trip" and "lat" in s]
        for a, b in zip(route, route[1:]):
            if b.get("by") or not (a["date"] and b["date"]):
                continue
            days = max(1, (date.fromisoformat(b["date"]) - date.fromisoformat(a["date"])).days)
            d = km(a, b)
            if d / days > KM_PER_DAY and (a["place"], b["place"]) not in LONG_OK:
                out.append(f"{a['para']} {a['name']} ({a['date']}) -> {b['para']} {b['name']} ({b['date']}): {d:.0f} km in {days} day(s)")
    return out


def write_json(stops, left):
    out = {"about": "The stops of the Ḥida's two journeys in the order of the full diary. Built by scripts/map_page.py "
                    "from data/index/itinerary.txt; do not edit by hand. kind: stay, pass, sea (seen or passed from the "
                    "ship), trip (a short visit and back). by: how he came there (sea, river; absent = by land). "
                    "certain: false = the identification of the place is a proposal.",
           "stops": stops, "left_out": left}
    (IDX / "itinerary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


KIND_LABEL = {"stay": "", "pass": "passed", "sea": "from the ship", "trip": "visit"}


def stop_list(stops):
    out = []
    for j, lab in JOURNEYS.items():
        rows = []
        for i, s in enumerate(stops):
            if s["journey"] != j:
                continue
            tags = [KIND_LABEL[s["kind"]]]
            if s.get("by") and s["kind"] != "sea":
                tags.append("by sea" if s["by"] == "sea" else "by boat")
            if "lat" not in s:
                tags.append("not on the map")
            elif not s["certain"]:
                tags.append("place uncertain")
            tag = "; ".join(t for t in tags if t)
            name = f'<a href="#map" class="go" data-i="{i}">{e(s["name"])}</a>' if "lat" in s else e(s["name"])
            modern = f' <span class="desc">({e(s["modern"])})</span>' if s.get("modern") else ""
            note = f' <span class="desc">{e(s["note"][0].upper() + s["note"][1:])}.</span>' if s.get("note") else ""
            rows.append(f'<li class="k-{s["kind"]}"><span class="d">{fmt_date(s["date"], True)}</span> <b>{name}</b>{modern}'
                        + (f' <span class="tag">{e(tag)}</span>' if tag else "") + note
                        + f' <a class="p" href="{s["href"]}">{s["para"]}</a></li>')
        n_places = len({s["place"] for s in stops if s["journey"] == j})
        out.append(f'<h2 id="j{j}">{e(lab)} <span class="cnt">({len(rows)} stops, {n_places} places)</span></h2>\n'
                   f'<ol class="stops">\n' + "\n".join(rows) + "\n</ol>")
    return "\n".join(out)


def page(stops, left):
    """the body of docs/map.html (inside <article>), with its style and script"""
    data = [{k: s[k] for k in ("journey", "name", "para", "href", "date", "kind", "by", "note", "lat", "lon", "certain", "modern", "place") if k in s}
            for s in stops]
    for d in data:
        d["date"] = fmt_date(d["date"])
    left_html = "".join(f"<li>{e(x['text'])}</li>" for x in left)
    return STYLE + f"""
<p class="toc mapkeys"><label><input type="checkbox" id="show1" checked> <span class="sw j1"></span> First journey, 1753–58</label>
<label><input type="checkbox" id="show2" checked> <span class="sw j2"></span> Second journey, 1772–78</label>
<span class="key"><span class="ln"></span> by land</span> <span class="key"><span class="ln dash"></span> by sea or river</span>
<span class="key"><span class="dot"></span> stayed</span> <span class="key"><span class="dot small"></span> passed</span>
<span class="key"><span class="dot open"></span> place uncertain</span></p>
<div id="map" role="application" aria-label="Map of the Ḥida's journeys"><noscript>The map needs JavaScript. The list of the stops is below.</noscript></div>
<p class="toc maphint">Click the map to move it and to zoom with the wheel; click a mark for its dates and paragraphs.</p>
<p class="toc">Stops in order: <a href="#j1">first journey</a> · <a href="#j2">second journey</a> · <a href="#left">not on the map</a></p>
{stop_list(stops)}
<h2 id="left">Not on the map</h2>
<ul class="idx">{left_html}</ul>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>
const STOPS = {json.dumps(data, ensure_ascii=False, separators=(",", ":"))};
""" + SCRIPT + "</script>\n"


STYLE = """<style>
#map { height: min(66vh, 640px); min-height: 340px; border: 1px solid var(--rule); background: var(--hl); margin: .6em 0 1em; z-index: 0; }
article.mappage { max-width: 1100px; }
.mapkeys { display: flex; flex-wrap: wrap; gap: .3em 1.1em; align-items: center; margin: 1em 0 0; }
.maphint { color: var(--muted); margin: -.6em 0 1em; }
.mapkeys label { cursor: pointer; white-space: nowrap; }
.mapkeys .key { white-space: nowrap; color: var(--muted); }
.sw { display: inline-block; width: .9em; height: .9em; border-radius: 50%; vertical-align: -1px; }
.sw.j1 { background: #b4441a; } .sw.j2 { background: #1f6f8b; }
.key .ln { display: inline-block; width: 1.8em; border-top: 3px solid var(--muted); vertical-align: middle; }
.key .ln.dash { border-top-style: dashed; }
.key .dot { display: inline-block; width: .8em; height: .8em; border-radius: 50%; background: var(--muted); vertical-align: -1px; }
.key .dot.small { width: .5em; height: .5em; vertical-align: 1px; }
.key .dot.open { background: none; border: 2px dashed var(--muted); }
ol.stops { list-style: none; padding: 0; margin: .4em 0 1.6em; columns: 2 24em; column-gap: 2.2em; }
ol.stops li { padding: 3px 0 3px 6.2em; text-indent: -6.2em; border-bottom: 1px solid var(--rule); break-inside: avoid; }
ol.stops .d { display: inline-block; width: 7.6em; white-space: nowrap; text-indent: 0; color: var(--muted); font: .8rem system-ui, sans-serif; }
ol.stops li.k-pass b, ol.stops li.k-sea b, ol.stops li.k-trip b { font-weight: 400; }
ol.stops .tag { color: var(--muted); font: .8rem system-ui, sans-serif; }
ol.stops .desc { color: var(--muted); font-size: .9em; }
ol.stops a.p { font: .8rem system-ui, sans-serif; white-space: nowrap; }
ol.stops li.on { background: var(--hl); }
.leaflet-container { font: .85rem system-ui, sans-serif; }
.leaflet-popup-content { margin: 10px 14px; max-height: 240px; overflow-y: auto; }
.leaflet-popup-content b.pn { font: 600 1rem Georgia, serif; }
.leaflet-popup-content ul { list-style: none; margin: .3em 0 0; padding: 0; }
.leaflet-popup-content li { margin: 2px 0; }
.leaflet-popup-content .jt { display: inline-block; width: .7em; height: .7em; border-radius: 50%; margin-right: .3em; }
.leaflet-popup-content .q { color: #777; }
</style>
"""

SCRIPT = r"""
(function () {
  if (!window.L) return;
  const COL = {1: '#b4441a', 2: '#1f6f8b'};
  const touch = L.Browser.mobile;
  const map = L.map('map', {scrollWheelZoom: false, dragging: !touch, worldCopyJump: true});
  map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 15,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  map.on('click', () => { map.scrollWheelZoom.enable(); map.dragging.enable(); });
  const layers = {1: L.layerGroup().addTo(map), 2: L.layerGroup().addTo(map)};
  const all = [];
  // the route lines: one line per leg, dashed where he came by water; a thin line to a place he only visited
  for (const j of [1, 2]) {
    let prev = null;
    STOPS.forEach(s => {
      if (s.journey !== j || s.lat === undefined) return;
      const here = [s.lat, s.lon];
      all.push(here);
      if (prev) {
        const water = !!s.by, trip = s.kind === 'trip';
        L.polyline([prev, here], {color: COL[j], weight: trip ? 1.5 : 3, opacity: trip ? .7 : .8,
          dashArray: water ? '2 7' : null, interactive: false}).addTo(layers[j]);
      }
      if (s.kind !== 'trip') prev = here;
    });
  }
  // one mark per place and journey
  const marks = {}, sized = [];
  STOPS.forEach((s, i) => {
    if (s.lat === undefined) return;
    const key = s.journey + '|' + s.place;
    (marks[key] = marks[key] || {s: s, visits: []}).visits.push(i);
  });
  const byStop = {};
  const esc = t => String(t).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const rank = {stay: 3, trip: 2, pass: 1, sea: 0};
  Object.values(marks).forEach(m => {
    const s = m.s, j = s.journey;
    const best = Math.max(...m.visits.map(i => rank[STOPS[i].kind]));
    const r = best === 3 ? 6 : best === 2 ? 5 : best === 1 ? 4 : 3;
    const mk = L.circleMarker([s.lat, s.lon], {radius: r, color: s.certain ? '#fff' : COL[j], weight: s.certain ? 1.5 : 2,
      dashArray: s.certain ? null : '3 3', fillColor: best === 0 || !s.certain ? '#fff' : COL[j],
      fillOpacity: s.certain ? (best === 0 ? .9 : 1) : .85});
    if (best === 0 && s.certain) mk.setStyle({color: COL[j], weight: 1.5});
    // every visit to the place, in both journeys
    const rows = STOPS.map((t, i) => [t, i]).filter(([t]) => t.place === s.place).map(([t]) => {
      const what = t.kind === 'sea' ? 'seen from the ship' : t.kind === 'pass' ? 'passed' : t.kind === 'trip' ? 'visit' : '';
      return '<li><span class="jt" style="background:' + COL[t.journey] + '"></span>' + esc(t.date || '') +
        (what ? ', ' + what : '') + ' · <a href="' + t.href + '">' + esc(t.para) + '</a>' +
        (t.note ? '<br><span class="q">' + esc(t.note) + '</span>' : '') + '</li>';
    }).join('');
    mk.bindPopup('<b class="pn">' + esc(s.name) + '</b>' + (s.modern ? ' <span class="q">(' + esc(s.modern) + ')</span>' : '') +
      (s.certain ? '' : '<br><span class="q">The identification of this place is uncertain.</span>') + '<ul>' + rows + '</ul>');
    mk.bindTooltip(s.name);
    mk.addTo(layers[j]);
    mk._r = r;
    sized.push(mk);
    m.visits.forEach(i => { byStop[i] = mk; });
  });
  const resize = () => {
    const z = map.getZoom(), f = z <= 4 ? .45 : z <= 5 ? .6 : z <= 7 ? .8 : 1;
    sized.forEach(mk => mk.setRadius(Math.max(2, mk._r * f)));
  };
  map.on('zoomend', resize);
  map.fitBounds(L.latLngBounds(all).pad(.04));
  resize();
  for (const j of [1, 2]) {
    document.getElementById('show' + j).addEventListener('change', ev => {
      ev.target.checked ? layers[j].addTo(map) : map.removeLayer(layers[j]);
    });
  }
  document.querySelectorAll('ol.stops a.go').forEach(a => a.addEventListener('click', ev => {
    const i = +a.dataset.i, mk = byStop[i], s = STOPS[i];
    if (!mk) return;
    const box = document.getElementById('show' + s.journey);
    if (!box.checked) { box.checked = true; layers[s.journey].addTo(map); }
    ev.preventDefault();
    document.getElementById('map').scrollIntoView({behavior: 'smooth', block: 'center'});
    map.setView([s.lat, s.lon], Math.max(map.getZoom(), 9));
    mk.openPopup();
    document.querySelectorAll('ol.stops li.on').forEach(li => li.classList.remove('on'));
    a.closest('li').classList.add('on');
  }));
})();
"""


def report(stops, left, bad):
    n = {j: sum(1 for s in stops if s["journey"] == j) for j in JOURNEYS}
    print(f"itinerary: {len(stops)} stops ({n[1]} + {n[2]}), {len({s['place'] for s in stops})} places")
    for b in bad:
        print("  ERROR " + b)
    miss = sorted({s["name"] for s in stops if "lat" not in s})
    print(f"  no coordinates ({len(miss)}): " + ", ".join(miss))
    unc = sorted({s["name"] + (f" = {s['modern']}" if s.get("modern") else "") for s in stops if "lat" in s and not s["certain"]})
    print(f"  uncertain ({len(unc)}): " + ", ".join(unc))
    legs = long_legs(stops)
    print(f"  long land legs ({len(legs)}):")
    for x in legs:
        print("    " + x)
    print(f"  left out: {len(left)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "scripts"))
    import words_index
    stops, left, bad = load(words_index.load_paras())
    write_json(stops, left)
    report(stops, left, bad)
    sys.exit(1 if bad else 0)
