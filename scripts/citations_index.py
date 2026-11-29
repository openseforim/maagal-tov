"""Index of biblical and rabbinic citations in the full diary (docs/citations.html).

Collects the references that the translation of the full diary gives in brackets ("[Gen 32:3]", "[b. Ber 8a]",
"[m. Avot 2:10]") and the references in the notes, and lists them in the order of the books with links to the
paragraphs. A reference that stands only in a note is marked "n".

    py -3.13 scripts/citations_index.py        # report: counts per group, forms that were not understood
"""
import json
import re
import sys
from html import escape as e
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# (abbreviation used in the index, forms found in the text)
TORAH = [("Gen", "Gen"), ("Exod", "Exod Ex"), ("Lev", "Lev"), ("Num", "Num"), ("Deut", "Deut")]
PROPHETS = [("Josh", "Josh"), ("Judg", "Judg"), ("1 Sam", "1 Sam"), ("2 Sam", "2 Sam"), ("1 Kings", "1 Kings|1 Kgs"),
            ("2 Kings", "2 Kings|2 Kgs"), ("Isa", "Isa"), ("Jer", "Jer"), ("Ezek", "Ezek"), ("Hos", "Hos"), ("Joel", "Joel"),
            ("Amos", "Amos"), ("Obad", "Obad"), ("Jonah", "Jonah"), ("Mic", "Mic"), ("Nah", "Nah"), ("Hab", "Hab"),
            ("Zeph", "Zeph"), ("Hag", "Hag"), ("Zech", "Zech"), ("Mal", "Mal")]
WRITINGS = [("Ps", "Ps"), ("Prov", "Prov"), ("Job", "Job"), ("Song", "Song"), ("Ruth", "Ruth"), ("Lam", "Lam"),
            ("Eccl", "Eccl"), ("Esth", "Esth"), ("Dan", "Dan"), ("Ezra", "Ezra"), ("Neh", "Neh"), ("1 Chr", "1 Chr"),
            ("2 Chr", "2 Chr")]
# tractates in the order of the Mishnah: (abbreviation, forms)
TRACTATES = [
    ("Ber", "Ber Berakhot"), ("Pe'ah", "Pe'ah Peah"), ("Kil", "Kil Kilayim"), ("Shevi", "Shevi Shevi'it Sheviit"),
    ("Ter", "Ter Terumot"), ("Shab", "Shab Shabbat"), ("Eruv", "Eruv Eruvin"), ("Pes", "Pes Pesaḥim Pesachim"),
    ("Yoma", "Yoma"), ("Suk", "Suk Sukkah"), ("Betzah", "Betzah Beitzah"), ("RH", "RH|Rosh Hashanah"),
    ("Ta'an", "Ta'an Taan Ta'anit Taanit"), ("Meg", "Meg Megillah"), ("MK", "MK|Moed Katan"), ("Ḥag", "Ḥag Ḥagigah"),
    ("Yev", "Yev Yevamot"), ("Ket", "Ket Ketubot Ketubbot"), ("Ned", "Ned Nedarim"), ("Naz", "Naz Nazir"),
    ("Sot", "Sot Sotah"), ("Git", "Git Gittin"), ("Kid", "Kid Kiddushin"), ("BK", "BK|Bava Kamma"),
    ("BM", "BM|Bava Metzia"), ("BB", "BB|Bava Batra"), ("Sanh", "Sanh San Sanhedrin"), ("Mak", "Mak Makkot"),
    ("Shevu", "Shevu Shevuot"), ("AZ", "AZ|Avodah Zarah"), ("Avot", "Avot"), ("Hor", "Hor Horayot"), ("Zev", "Zev Zevaḥim"),
    ("Men", "Men Menaḥot"), ("Ḥul", "Ḥul Ḥullin"), ("Bekh", "Bekh Bek Bekhorot"), ("Arakh", "Arakh Arakhin"),
    ("Tem", "Tem Temurah"), ("Ker", "Ker Keritot"), ("Tam", "Tam Tamid"), ("Nid", "Nid Niddah"), ("Uktz", "Uktz Uktzin"),
]


def forms(spec):
    return spec.split("|") if "|" in spec else spec.split()


BOOKS = {}       # form -> (section, order, abbreviation)
for sec, lst in (("Torah", TORAH), ("Prophets", PROPHETS), ("Writings", WRITINGS)):
    for i, (ab, spec) in enumerate(lst):
        for f in forms(spec):
            BOOKS[f] = (sec, i, ab)
TR = {}
for i, (ab, spec) in enumerate(TRACTATES):
    for f in forms(spec):
        TR[f] = (i, ab)

SECTIONS = [("Torah", "Torah"), ("Prophets", "Prophets"), ("Writings", "Writings"), ("Mishnah", "Mishnah"),
            ("Bavli", "Babylonian Talmud"), ("Yerushalmi", "Jerusalem Talmud"), ("Midrash", "Midrash")]
MIDRASH = [("Gen. Rabbah", r"Gen(?:esis|\.) Rabbah"), ("Exod. Rabbah", r"Exod(?:us|\.) Rabbah"), ("Lev. Rabbah", r"Lev(?:iticus|\.) Rabbah"),
           ("Num. Rabbah", r"Num(?:bers|\.) Rabbah"), ("Deut. Rabbah", r"Deut(?:eronomy|\.) Rabbah"), ("Mekhilta", r"Mekhilta,? \w+"),
           ("Sifra", r"Sifra,? [\w ]+?"), ("Sifrei", r"Sifrei,? [\w ]+?")]

NAME = r"(?:[12] )?[A-ZḤ][A-Za-zḥḤ'’]+\.?(?: [A-Z][a-zḥ]+)?"
REF = re.compile(r"(?:(?P<pre>[bmy])\. ?)?(?P<book>" + NAME + r") (?P<loc>\d+[ab]?(?::\d+)?(?:[–-]\d+[ab]?)?)")
MID = re.compile("(?P<book>" + "|".join(f"(?:{rx})" for _, rx in MIDRASH) + r") (?P<loc>\d+(?::\d+)?)")


def locnum(loc):
    m = re.match(r"(\d+)([ab])?(?::(\d+))?", loc)
    return (int(m.group(1)), 0 if m.group(2) != "b" else 1, int(m.group(3) or 0))


def parse(text):
    """yield (section, sort key, label)"""
    spans = []
    for m in MID.finditer(text):
        raw = m.group("book")
        for i, (ab, rx) in enumerate(MIDRASH):
            if re.fullmatch(rx, raw):
                lab = ab if ab[-1] == "." or "Rabbah" in ab else raw.replace(",", "")
                yield ("Midrash", (i, lab) + locnum(m.group("loc")), f"{lab} {m.group('loc')}")
                spans.append(m.span())
                break
    for m in REF.finditer(text):
        if any(a <= m.start() < b for a, b in spans):
            continue
        pre, book, loc = m.group("pre"), m.group("book").rstrip("."), m.group("loc")
        daf = bool(re.fullmatch(r"\d+[ab](?:[–-]\d+[ab])?", loc))
        if pre is None and book in BOOKS and ":" in loc:
            sec, i, ab = BOOKS[book]
            yield (sec, (i,) + locnum(loc), f"{ab} {loc}")
        elif book in TR and (pre == "b" or (pre is None and daf)):
            i, ab = TR[book]
            yield ("Bavli", (i,) + locnum(loc), f"b. {ab} {loc}")
        elif book in TR and pre == "m" and ":" in loc:
            i, ab = TR[book]
            yield ("Mishnah", (i,) + locnum(loc), f"m. {ab} {loc}")
        elif book in TR and pre is None and book == "Avot" and ":" in loc:
            i, ab = TR[book]
            yield ("Mishnah", (i,) + locnum(loc), f"m. {ab} {loc}")
        elif book in TR and pre == "y":
            i, ab = TR[book]
            yield ("Yerushalmi", (i,) + locnum(loc), f"y. {ab} {loc}")


def collect(paras):
    """{(section, key, label): {"text": [(no, href)], "note": [(no, href)]}}"""
    refs = {}
    for p in paras:
        seen = set()
        for where, text in [("text", p.get("en", ""))] + [("note", n.get("note", "")) for n in (p.get("notes") or {}).values()]:
            for sec, key, lab in parse(text):
                if (sec, key) in seen:
                    continue
                seen.add((sec, key))
                refs.setdefault((sec, key, lab), {"text": [], "note": []})[where].append((p["no"], p["href"]))
    return refs


def page(refs):
    out, jump, total = [], [], 0
    for sec, title in SECTIONS:
        items = sorted((k for k in refs if k[0] == sec), key=lambda k: k[1])
        if not items:
            continue
        # group by book
        books, order = {}, []
        for k in items:
            b = k[2].rsplit(" ", 1)[0]
            if b not in books:
                books[b] = []
                order.append(b)
            books[b].append(k)
        rows = []
        for b in order:
            lis = []
            for k in books[b]:
                h = refs[k]
                links = [f'<a href="{href}">{no}</a>' for no, href in h["text"]]
                links += [f'<a href="{href}">{no}</a><sup>n</sup>' for no, href in h["note"]]
                lis.append(f'<li><b>{e(k[2].rsplit(" ", 1)[1])}</b> <span class="hits">{", ".join(links)}</span></li>')
            n = len(books[b])
            rows.append(f'<details class="cit" open><summary><b>{e(b)}</b> <span class="cnt">({n})</span></summary>\n<ul class="idx cit">\n'
                        + "\n".join(lis) + "\n</ul></details>")
        total += len(items)
        jump.append(f'<a href="#c-{sec}">{title}</a> ({len(items)})')
        out.append(f'<h2 id="c-{sec}">{title} <span class="cnt">({len(items)})</span></h2>\n' + "\n".join(rows))
    return '<p class="toc">' + " · ".join(jump) + "</p>\n" + "\n".join(out), total


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "scripts"))
    import words_index as wi
    refs = collect(wi.load_paras())
    by = {}
    for (sec, key, lab), h in refs.items():
        by.setdefault(sec, [0, 0])
        by[sec][0] += 1
        by[sec][1] += len(h["text"]) + len(h["note"])
    for sec, _ in SECTIONS:
        if sec in by:
            print(f"{sec}: {by[sec][0]} places, {by[sec][1]} citations")
    top = {}
    for (sec, key, lab), h in refs.items():
        b = lab.rsplit(" ", 1)[0]
        top[b] = top.get(b, 0) + len(h["text"]) + len(h["note"])
    print("most cited:", sorted(top.items(), key=lambda kv: -kv[1])[:12])
