"""Sentence pairs for the full diary (GitHub openseforim/openseforim.github.io#18).

The Hida's Hebrew has few full stops (rhymed prose, long runs of clauses), so the Hebrew cannot be cut at its own
sentence ends as in Weiss. Instead the English row is cut at its sentence ends (E1..), and for each group of
English pieces the model copies the first Hebrew words of the matching Hebrew. The Hebrew is cut where those words
are found, in order. A cut can so fall at any word.

  py -3.13 -I scripts/seg_align.py dump 4                 -> data/seg/full-04.dump.txt (rows, E pieces, Hebrew)
  py -3.13 -I scripts/seg_align.py run 4 --model M [--out DIR]   -> DIR/full-04.align.txt by the model (OpenRouter)
  py -3.13 -I scripts/seg_align.py apply 4                -> checks data/seg/full-04.align.txt, writes full-04.seg.json
  py -3.13 -I scripts/seg_align.py score 4 --gold DIR --test DIR

Alignment file, one line per row with more than one English piece:
  fr103-2: E1-2 > תמוז ז' יום ה' | E3 > וביום הששי אחר | E4-6 > אבל לפי הנראה
Groups cover E1..En in order; each gives the first 3-6 Hebrew words of its Hebrew. The first group starts at the
start of the row. seg.json keeps the cut positions (characters) and a hash of the Hebrew and English of each row;
when a row's text changes later, the build shows it as one paragraph until it is aligned again.

Key for `run`: C:\\Users\\ezrab\\Ezra Brandt\\Claude\\judaica\\openseforim-key.txt (never printed)."""
import argparse
import hashlib
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parent))
import build_full as bf  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SEG = ROOT / "data" / "seg"
KEY_FILE = ROOT.parent / "openseforim-key.txt"
URL = "https://openrouter.ai/api/v1/chat/completions"
OPEN, CLOSE = "([{", ")]}"
CLOSERS = set(")]”’\"'»")
ABBR = {"p", "pp", "cf", "ch", "chs", "vol", "vols", "ed", "eds", "n", "nn", "v", "vv", "e.g", "i.e", "viz", "etc",
        "ibid", "col", "cols", "fol", "fols", "no", "nos", "lit", "mr", "st", "b", "m", "t", "y", "r", "rav", "sec",
        "ff", "al", "approx", "repr", "trans", "comp", "art", "ps", "gen", "ex", "exod", "lev", "num", "deut", "isa",
        "jer", "ezek", "lam", "prov", "eccl", "neh", "chr", "sam", "kgs", "dan", "esth", "hos", "mic", "zech", "mal"}
PAGE = re.compile(r"\{f\d{1,3}\}")
LOCK = threading.Lock()
SPENT = [0.0]


def h(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


# ---------- English pieces

def en_cuts(text):
    out, depth, i, n = [], 0, 0, len(text)
    while i < n:
        c = text[i]
        if c in OPEN:
            depth += 1
        elif c in CLOSE:
            depth = max(0, depth - 1)
        elif c in ".?!" and depth == 0:
            j = i + 1
            while j < n and text[j] in CLOSERS:
                j += 1
            if j < n and text[j] == " ":
                k = j
                while k < n and text[k] == " ":
                    k += 1
                # a ⚠ mark or a [reference] right after the stop stays with the sentence before
                while k < n and (text[k] == "⚠" or text[k] == "["):
                    m = re.match(r"⚠\d+\s*|\[[^\]]*\]\s*", text[k:])
                    if not m:
                        break
                    k += m.end()
                word = re.search(r"([^\W\d_]+(?:\.[^\W\d_]+)*)$", text[:i])  # any letters: "Ḥ." is an initial
                w = word.group(1).lower() if word else ""
                ok = k < n
                if ok and c == "." and (w in ABBR or len(w) == 1 or re.search(r"\d$", text[:i]) and text[k].islower()):
                    ok = False
                if ok and not (text[k].isupper() or text[k] in "\"“‘'[(" or text[k].isdigit()):
                    ok = False
                if ok:
                    out.append(k)
                i = j
                continue
        i += 1
    keep, start = [], 0  # no piece of fewer than 3 words
    for c in out:
        if len(text[start:c].split()) >= 3:
            keep.append(c)
            start = c
    if keep and len(text[keep[-1]:].split()) < 3:
        keep.pop()
    return keep


def pieces(text, cs):
    b = [0] + cs + [len(text)]
    return [text[b[i]:b[i + 1]].strip() for i in range(len(b) - 1)]


# ---------- Hebrew words and anchors

def norm(w):
    return re.sub(r"[^\u05d0-\u05ea0-9]", "", w)


def he_tokens(he):
    """[(start offset, normalized word)] of the Hebrew words; page marks and bare punctuation are left out."""
    out = []
    for m in re.finditer(r"\S+", he):
        w = m.group(0)
        if PAGE.fullmatch(w):
            continue
        nw = norm(PAGE.sub("", w))
        if nw:
            out.append((m.start(), nw))
    return out


def find_anchor(toks, anchor, after):
    """Index of the first token > after where the normalized anchor words start, or None."""
    aw = [norm(w) for w in anchor.split()]
    aw = [w for w in aw if w][:6]
    if not aw:
        return None
    for i in range(after + 1, len(toks) - len(aw) + 1):
        if all(toks[i + j][1] == aw[j] for j in range(len(aw))):
            return i
    return None


def cut_at(he, toks, i):
    """Character cut before token i; a page mark just before it moves with the new sentence."""
    pos = toks[i][0]
    m = re.search(r"(\{f\d{1,3}\}\s*)+$", he[:pos])
    return m.start() if m else pos


def resolve(line, he, ne):
    """(he_cuts, en_groups) from an alignment line, or raise ValueError with the reason."""
    toks = he_tokens(he)
    groups = [g for g in line.split("|") if g.strip()]
    if not groups:
        raise ValueError("no groups")
    nexte, last_tok, hcuts, ecuts = 1, -1, [], []
    for gi, g in enumerate(groups):
        if ">" not in g:
            raise ValueError(f"group '{g.strip()}' has no '>'")
        l, anchor = g.split(">", 1)
        m = re.fullmatch(r"E(\d+)(?:-E?(\d+))?", l.strip())
        if not m:
            raise ValueError(f"cannot read '{l.strip()}'")
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        if a != nexte or b < a or b > ne:
            raise ValueError(f"'{l.strip()}' does not follow on (expected E{nexte}, row has E1..E{ne})")
        i = find_anchor(toks, anchor, last_tok)
        if i is None:
            raise ValueError(f"the Hebrew words '{anchor.strip()}' of {l.strip()} are not found in the Hebrew "
                             f"after the previous group (copy them exactly, in order)")
        if gi == 0:
            if i != 0:
                i = 0  # the first group always starts at the start of the row
        else:
            hcuts.append(cut_at(he, toks, i))
            ecuts.append(b_prev)
        last_tok, nexte, b_prev = i, b + 1, b
    if nexte != ne + 1:
        raise ValueError(f"the groups end at E{nexte - 1}, the row has E1..E{ne}")
    return hcuts, ecuts


# ---------- rows

def rows_of(num):
    paras = bf.load_paras()
    parts, groups = bf.part_groups(paras)
    out = []
    for rid, head, he, en in bf.rows(groups[num - 1]):
        if head:
            continue
        ec = en_cuts(en)
        if not ec:
            continue
        out.append((rid, he, en, ec))
    return out


def dump(num):
    SEG.mkdir(parents=True, exist_ok=True)
    out = [f"# Full diary part {num}. One line per row: rid: E1-2 > first Hebrew words | E3 > ...", ""]
    for rid, he, en, ec in rows_of(num):
        ep = pieces(en, ec)
        out.append(f"======== {rid}  ({len(ep)} E)")
        out.append("HE: " + PAGE.sub("", he))
        out += [f"E{i}: {p}" for i, p in enumerate(ep, 1)]
        out.append("")
    f = SEG / f"full-{num:02d}.dump.txt"
    f.write_text("\n".join(out), encoding="utf-8")
    print(f"{f}: {len(rows_of(num))} rows to align")


def read_align(f):
    d = {}
    if f.exists():
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip() and not ln.startswith("#"):
                rid, rest = ln.split(":", 1)
                d[rid.strip()] = rest.strip()
    return d


def apply(num):
    lines = read_align(SEG / f"full-{num:02d}.align.txt")
    rows, bad, single = {}, 0, 0
    for rid, he, en, ec in rows_of(num):
        if rid not in lines:
            single += 1
            continue
        try:
            hc, eg = resolve(lines.pop(rid), he, len(ec) + 1)
        except ValueError as err:
            print(f"{rid}: {err}; stays one paragraph")
            bad += 1
            continue
        if hc:
            b = [0] + ec + [len(en)]
            rows[rid] = {"he": h(he), "en": h(en), "he_cuts": hc, "en_cuts": [b[k] for k in eg]}
    if lines:
        sys.exit(f"rows in the alignment file that are not rows of full diary part {num}: {', '.join(lines)}")
    out = SEG / f"full-{num:02d}.seg.json"
    out.write_text(json.dumps({"part": f"full-{num:02d}", "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    pairs = sum(len(r["he_cuts"]) + 1 for r in rows.values())
    print(f"{out}: {len(rows)} rows split into {pairs} sentence pairs; {single} not aligned, {bad} failed the check")
    return bad


# ---------- the model

PROMPT = """You align a Hebrew paragraph with its English translation, sentence by sentence.
The text is the travel diary Ma'agal Tov of R. Ḥayyim Yosef David Azulai (the Ḥida, 18th century), in rabbinic
Hebrew with few full stops. The English translates the Hebrew in order. The English is cut into numbered pieces.

Hebrew:
{he}

English pieces:
{en}

Group the English pieces in order, and for each group give the Hebrew words where its translation begins.
Rules:
- The groups cover ALL English pieces E1..E{ne}, in order, with no gap and no overlap. Write E2 or E3-5.
- After '>' copy the FIRST 4 to 6 Hebrew words of the Hebrew that the group translates, exactly as they are
  written in the Hebrew above (same spelling, same abbreviation marks), so that they can be found by search.
- The first group starts at the first Hebrew word.
- Make groups as small as possible, but the Hebrew of each group (from its first words up to the next group's first
  words) must be exactly what the English of the group translates. Where the English changes the order, or one
  English piece holds the end of one Hebrew clause and the start of the next, merge into a bigger group.
- Bracketed [references] and ⚠ marks in the English are the translator's additions; ignore them.

Answer with ONE line only, nothing else, for example:
E1 > ויהי ביום השלישי יצאנו | E2-3 > ובערב באנו לעיר | E4 > ושם מצאתי את"""


def call(model, messages, reasoning, key):
    import requests
    body = {"model": model, "messages": messages, "temperature": 0, "usage": {"include": True}}
    if reasoning:
        body["reasoning"] = {"effort": reasoning}
    err = ""
    for attempt in range(4):
        try:
            r = requests.post(URL, headers={"Authorization": "Bearer " + key}, json=body, timeout=600)
        except requests.RequestException as e:
            err = str(e)
        else:
            if r.status_code in (401, 402):
                raise SystemExit(f"STOP: OpenRouter answered {r.status_code} (key refused or no credit)")
            if r.ok and "choices" in r.json():
                d = r.json()
                return (d["choices"][0]["message"].get("content") or ""), float(d.get("usage", {}).get("cost") or 0)
            err = f"HTTP {r.status_code}: {r.text[:300]}"
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(err)


def clean(text):
    for ln in text.strip().splitlines():
        ln = ln.strip().strip("`").strip()
        ln = re.sub(r"^[a-z]+\d+[-\w]*\s*:\s*", "", ln)
        if re.match(r"^E\d", ln):
            return ln
    return ""


def do_row(model, reasoning, key, rid, he, en, ec):
    ep = pieces(en, ec)
    messages = [{"role": "user", "content": PROMPT.format(he=PAGE.sub("", he), ne=len(ep),
                                                          en="\n".join(f"E{i}: {p}" for i, p in enumerate(ep, 1)))}]
    cost, t0, line, err = 0.0, time.time(), "", None
    for attempt in range(2):
        reply, c = call(model, messages, reasoning, key)
        cost += c
        line = clean(reply)
        try:
            resolve(line, he, len(ep))
            err = None
            break
        except ValueError as e:
            err = str(e)
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": f"That line is not valid: {err}. Answer again with ONE valid line."}]
    return {"row": rid, "ne": len(ep), "line": None if err else line, "error": err, "cost": cost,
            "secs": round(time.time() - t0, 1), "model": model}


def run(a):
    key = KEY_FILE.read_text(encoding="utf-8").strip()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    fh = open(ROOT / "logs" / f"seg_{a.model.split('/')[0]}_{datetime.now():%Y-%m-%d_%H%M}.log", "a", encoding="utf-8")

    def log(msg):
        line = f"{datetime.now():%H:%M:%S} {msg}"
        print(line, flush=True)
        fh.write(line + "\n")
        fh.flush()

    for num in a.parts:
        alf = out / f"full-{num:02d}.align.txt"
        cache = out / f"full-{num:02d}.jsonl"
        done = {}
        if cache.exists():
            for ln in cache.read_text(encoding="utf-8").splitlines():
                d = json.loads(ln)
                if d["model"] == a.model:
                    done[d["row"]] = d
        rows = rows_of(num)
        lines = {rid: done[rid]["line"] for rid, *_ in rows if rid in done and done[rid]["line"]}
        jobs = [r for r in rows if r[0] not in done]
        log(f"full {num}: model {a.model}, {len(rows)} rows, {len(jobs)} calls to make")
        with ThreadPoolExecutor(a.workers) as ex, open(cache, "a", encoding="utf-8") as cf:
            futs = {ex.submit(do_row, a.model, a.reasoning, key, *r): r[0] for r in jobs}
            for f in as_completed(futs):
                try:
                    d = f.result()
                except RuntimeError as e:
                    log(f"{futs[f]}: FAILED call: {e}")
                    continue
                with LOCK:
                    cf.write(json.dumps(d, ensure_ascii=False) + "\n")
                    cf.flush()
                    SPENT[0] += d["cost"]
                if d["line"]:
                    lines[d["row"]] = d["line"]
                    log(f"{d['row']} ({d['ne']}E): ok, {d['secs']}s, ${d['cost']:.4f}; total ${SPENT[0]:.3f}")
                else:
                    log(f"{d['row']}: INVALID twice ({d['error']})")
                if SPENT[0] > a.budget:
                    log(f"STOP: spent ${SPENT[0]:.3f} > budget ${a.budget}")
                    ex.shutdown(cancel_futures=True)
                    sys.exit(1)
        alf.write_text("".join(f"{rid}: {lines[rid]}\n" for rid, *_ in rows if rid in lines), encoding="utf-8")
        log(f"full {num}: wrote {alf} ({len(lines)} of {len(rows)} rows); spent ${SPENT[0]:.3f}")
    log(f"done: ${SPENT[0]:.3f}")


def cutpairs(line, he, ne):
    hc, ec = resolve(line, he, ne)
    toks = he_tokens(he)
    starts = [t[0] for t in toks]
    # a Hebrew cut as a word number, so that a moved page mark does not count as a difference
    return {(e, sum(1 for s in starts if s < c)) for c, e in zip(hc, ec)}


def score(a):
    tp = fp = fn = rows = exact = missing = 0
    for num in a.parts:
        g, t = read_align(Path(a.gold) / f"full-{num:02d}.align.txt"), read_align(Path(a.test) / f"full-{num:02d}.align.txt")
        for rid, he, en, ec in rows_of(num):
            if rid not in g:
                continue
            rows += 1
            gs = cutpairs(g[rid], he, len(ec) + 1)
            if rid not in t:
                missing += 1
                fn += len(gs)
                continue
            ts = cutpairs(t[rid], he, len(ec) + 1)
            tp += len(gs & ts); fp += len(ts - gs); fn += len(gs - ts)
            exact += gs == ts
    p = tp / (tp + fp) if tp + fp else 0
    r = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * p * r / (p + r) if p + r else 0
    print(f"{a.test}: rows {rows}, exact {exact}, missing {missing}; cuts P {p:.3f} R {r:.3f} F1 {f1:.3f} "
          f"(tp {tp}, fp {fp}, fn {fn})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["dump", "run", "apply", "score"])
    ap.add_argument("parts", type=lambda s: [int(x) for x in s.split(",")])
    ap.add_argument("--model")
    ap.add_argument("--out", default=str(SEG))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--reasoning")
    ap.add_argument("--budget", type=float, default=2.0)
    ap.add_argument("--gold")
    ap.add_argument("--test")
    a = ap.parse_args()
    if a.cmd == "dump":
        [dump(n) for n in a.parts]
    elif a.cmd == "apply":
        sys.exit(1 if sum(apply(n) for n in a.parts) else 0)
    else:
        {"run": run, "score": score}[a.cmd](a)
