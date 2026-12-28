"""Index of foreign words in the full diary (docs/words.html).

The English of the full diary (data/fr/uNN.json) gives the foreign word of the Hebrew text in round brackets after
its translation: "a spyglass (cannocchiale)". This script collects those glosses, finds the Hebrew spelling in the
same paragraph by a rough sound match, and takes the language and a checked meaning from data/index/words.json
(hand-made; a word that is not there is listed under "Language not set").

    py -3.13 scripts/words_index.py            # report: words with no entry in words.json, words with no Hebrew form
"""
import difflib
import json
import re
import sys
import unicodedata
from html import escape as e
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FR = ROOT / "data" / "fr"
WORDS = ROOT / "data" / "index" / "words.json"
LANGS = [("it", "Italian"), ("es", "Spanish, Portuguese and Ladino"), ("fr", "French"), ("tr", "Turkish"),
         ("ar", "Arabic"), ("nl", "Dutch, German and Yiddish"), ("la", "Latin and Greek"), ("other", "Language not set")]
GLOSS = re.compile(r"\(([a-zà-ÿçşğıöüâîûăāīūḥṣṭéèñ' -]{3,40})\)")
STOP = set("a an the of in on at by with and or to for from his her my our their its this that these those some two three "
           "four five six seven eight nine ten was were is are had have i he she we they as into over under called named".split())
PREFIX = "והבלמשכד"
# sound classes, Latin and Hebrew
LAT = {"b": "B", "p": "B", "f": "B", "v": "B", "w": "B", "c": "K", "k": "K", "q": "K", "g": "K", "x": "S", "s": "S",
       "z": "S", "j": "S", "ç": "S", "ş": "S", "t": "T", "d": "T", "l": "L", "r": "R", "m": "M", "n": "N", "ñ": "N", "ğ": ""}
HEB = {"ב": "B", "פ": "B", "ף": "B", "ק": "K", "כ": "K", "ך": "K", "ג": "K", "ס": "S", "ש": "S", "צ": "S", "ץ": "S",
       "ז": "S", "ט": "T", "ת": "T", "ד": "T", "ל": "L", "ר": "R", "מ": "M", "ם": "M", "נ": "N", "ן": "N", "ח": "K"}


def lat_key(w):
    w = unicodedata.normalize("NFD", w.lower())
    w = "".join(ch for ch in w if not unicodedata.combining(ch))
    out = []
    for i, ch in enumerate(w):
        k = LAT.get(ch, "")
        if ch in "cg" and i + 1 < len(w) and w[i + 1] in "ei":
            k = "S" if ch == "c" else "K"
        if ch == "h":
            continue
        if k and (not out or out[-1] != k or (i and w[i - 1] != ch)):
            out.append(k)
    return "".join(out)


def heb_key(w):
    return "".join(HEB.get(ch, "") for ch in w)


def heb_words(he):
    he = re.sub(r"\{f\d+\}", " ", he)
    return [w for w in re.split(r"[\s.,:;()\[\]־\-]+", he) if w]


def clean(w):
    return w.strip("\"'׳״")


def find_hebrew(gloss, he):
    """best Hebrew word group of the paragraph for a Latin-letter gloss, or ''"""
    parts = [p for p in re.split(r"[ -]+", gloss) if p not in ("di", "de", "del", "la", "le", "el", "da", "du", "en", "a")]
    target = lat_key("".join(parts))
    if len(target) < 2:
        return ""
    ws = heb_words(he)
    best = (0.0, "")
    for n in (1, 2, 3):
        if n > 1 and len(gloss.split()) < 2:
            break
        for i in range(len(ws) - n + 1):
            grp = ws[i:i + n]
            raw = "".join(grp)
            cands = {heb_key(raw)}
            w0 = grp[0]
            for cut in (1, 2):
                if len(w0) > cut + 2 and all(ch in PREFIX for ch in w0[:cut]):
                    cands.add(heb_key(w0[cut:] + "".join(grp[1:])))
            for k in cands:
                if not k or abs(len(k) - len(target)) > 2:
                    continue
                r = difflib.SequenceMatcher(None, target, k).ratio()
                if r > best[0]:
                    best = (r, " ".join(clean(x) for x in grp))
    return best[1] if best[0] >= 0.78 else ""


def meaning_before(en, pos):
    """the English words just before the bracket"""
    left = re.sub(r"\[[^\]]*\]|⚠\d+|\"", "", en[max(0, pos - 80):pos]).rstrip()
    toks = re.findall(r"[A-Za-z'’\-]+|[^\sA-Za-z]", left)
    out = []
    for t in reversed(toks):
        if not re.match(r"[A-Za-z]", t) or t.lower() in STOP or len(out) >= 4:
            break
        out.append(t)
    return " ".join(reversed(out)).lower()


def collect(paras, cur=None):
    """{word: {"hits": [(no, anchor)], "he": Counter-like dict, "mean": dict}}"""
    words = {}
    for p in paras:
        # also the form of the rule of 23-Dec-2026, "piatta [flat boat]", for a word that words.json has with its "form"
        swapped = [m for k, c in (cur or {}).items() if isinstance(c, dict) and c.get("form")
                   for m in re.finditer(rf"(?<=\b{re.escape(c['form'])} \[)({re.escape(k)})(?=\])", p.get("en", ""))]
        for m in [*GLOSS.finditer(p.get("en", "")), *swapped]:
            g = m.group(1).strip()
            if g in STOP or " or " in g or g.startswith(("the ", "a ", "an ", "in ", "of ", "so ", "as ", "for ", "that ", "with ")):
                continue
            w = words.setdefault(g, {"hits": [], "he": {}, "mean": {}})
            if (p["no"], p["href"]) not in w["hits"]:
                w["hits"].append((p["no"], p["href"]))
            rx = (cur or {}).get(g, {}).get("rx")
            if rx:
                mm = re.search(rx, re.sub(r"\{f\d+\}", " ", p["he"]))
                h = " ".join(clean(x) for x in mm.group(0).strip(".,:;()").split()) if mm else ""
            else:
                h = find_hebrew(g, p["he"])
            if h:
                w["he"][h] = w["he"].get(h, 0) + 1
            mn = meaning_before(p["en"], m.start())
            if mn:
                w["mean"][mn] = w["mean"].get(mn, 0) + 1
    return words


def load_paras():
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_full
    paras = build_full.load_paras()
    starts = [build_full.pl(x["start"]) for x in json.loads((FR / "parts.json").read_text(encoding="utf-8"))]
    for p in paras:
        k = sum(1 for s in starts if s <= build_full.pl(p["start"]))
        p["href"] = f"full-{k:02d}.html#{p['anchor']}"
    return paras


def entries(paras):
    """sorted list of index entries, merged with data/index/words.json"""
    cur = json.loads(WORDS.read_text(encoding="utf-8")) if WORDS.exists() else {}
    out = []
    dflt = cur.get("_default_lang", "other")
    for g, w in collect(paras, cur).items():
        c = cur.get(g, {})
        if c.get("skip"):
            continue
        he = c.get("he") or " / ".join(k for k, _ in sorted(w["he"].items(), key=lambda kv: -kv[1])[:3])
        mean = c.get("mean") or (max(w["mean"].items(), key=lambda kv: kv[1])[0] if w["mean"] else "")
        out.append({"word": c.get("form", g), "lang": c.get("lang", dflt), "he": he, "mean": mean, "hits": w["hits"],
                    "note": c.get("note", ""), "known": g in cur})
    key = lambda s: "".join(ch for ch in unicodedata.normalize("NFD", s.lower()) if ch.isalpha())
    return sorted(out, key=lambda x: key(x["word"]))


def page(ents):
    out, jump = [], []
    for code, lab in LANGS:
        items = []
        for x in (x for x in ents if x["lang"] == code):
            he = f' <span class="he" lang="he" dir="rtl">{e(x["he"])}</span>' if x["he"] else ""
            mean = f' <span class="desc">{e(x["mean"])}{". " + e(x["note"]) if x["note"] else ""}</span>' if x["mean"] or x["note"] else ""
            links = ", ".join(f'<a href="{h}">{n}</a>' for n, h in x["hits"])
            items.append(f'<li><b><i>{e(x["word"])}</i></b>{he}{mean}<div class="hits">{links}</div></li>')
        if not items:
            continue
        jump.append(f'<a href="#l-{code}">{lab}</a> ({len(items)})')
        out.append(f'<h2 id="l-{code}">{lab} <span class="cnt">({len(items)})</span></h2>\n<ul class="idx">\n' + "\n".join(items) + "\n</ul>")
    return '<p class="toc">' + " · ".join(jump) + "</p>\n" + "\n".join(out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ents = entries(load_paras())
    print(f"{len(ents)} words; no entry in words.json: {sum(1 for x in ents if not x['known'])}; no Hebrew form: {sum(1 for x in ents if not x['he'])}")
    for x in ents:
        print(f"{x['word']} | {x['lang']} | {x['he']} | {x['mean']} | {len(x['hits'])} {x['hits'][0][0]}")
