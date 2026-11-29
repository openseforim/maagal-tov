"""Download Hebrew source texts from the public Sefaria export (Google Cloud Storage) for the reference checks.

Run it yourself in a terminal (the agent shell may not use the network):

    py -3.13 "C:\\Users\\ezrab\\Ezra Brandt\\Claude\\judaica\\maagal-tov\\tools\\fetch_sefaria_texts.py"

It needs the gcloud CLI. The bucket is public, so no sign-in is used. For each group below it lists
gs://sefaria-export/json/<prefix>/**/Hebrew/merged.json and copies each file to
C:\\Users\\ezrab\\Ezra Brandt\\Claude\\judaica\\corpora\\sefaria\\<group>\\<text>.json. Files that are there already are skipped
(pass --force to download again), so a run that stops can be started again. If a prefix finds nothing, the script
prints the folders that the bucket has at that level, so that the prefix can be corrected.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(r"C:\Users\ezrab\Ezra Brandt\Claude\judaica\corpora\sefaria")
BUCKET = "gs://sefaria-export/json"
GROUPS = [  # (folder name here, prefix in the bucket)
    ("Tanakh", "Tanakh/Torah"), ("Tanakh", "Tanakh/Prophets"), ("Tanakh", "Tanakh/Writings"),
    ("Onkelos", "Tanakh/Targum/Onkelos"),
    ("Rashi", "Tanakh/Rishonim on Tanakh/Rashi"),
    ("Mishnah", "Mishnah"),
    ("Tosefta", "Tosefta"),
    ("Yerushalmi", "Talmud/Yerushalmi"),
    # the six orders only: the Bavli folder also holds commentaries, guides and the minor tractates
    ("Bavli", "Talmud/Bavli/Seder Zeraim"), ("Bavli", "Talmud/Bavli/Seder Moed"), ("Bavli", "Talmud/Bavli/Seder Nashim"),
    ("Bavli", "Talmud/Bavli/Seder Nezikin"), ("Bavli", "Talmud/Bavli/Seder Kodashim"), ("Bavli", "Talmud/Bavli/Seder Tahorot"),
    ("Midrash Rabbah", "Midrash/Aggadah/Midrash Rabbah"),
    ("Midrash Halakhah", "Midrash/Halakhah"),
    ("Siddur", "Liturgy/Siddur"),
]
env = dict(os.environ, CLOUDSDK_AUTH_DISABLE_CREDENTIALS="true")
SHELL = os.name == "nt"


def gcloud(*args):
    r = subprocess.run(["gcloud", "storage", *args], env=env, capture_output=True, text=True, encoding="utf-8", shell=SHELL)
    return r.returncode, r.stdout, r.stderr


done = failed = skipped = 0
for group, prefix in GROUPS:
    code, out, err = gcloud("ls", f"{BUCKET}/{prefix}/**/Hebrew/merged.json")
    files = [x.strip() for x in out.splitlines() if x.strip().endswith("merged.json")
             and not any(c in x for c in (" on Mishnah/", " on Talmud/", "/Commentary/", "Modern Commentary", " on Tosefta/", " on Jerusalem Talmud/"))]
    if code and err.strip():
        print(f"{group}: gcloud said: {err.strip()[:300]}", flush=True)
    if not files:
        parent = prefix.rsplit("/", 1)[0] if "/" in prefix else ""
        _, sib, _ = gcloud("ls", f"{BUCKET}/{parent}/" if parent else f"{BUCKET}/")
        print(f"{group}: nothing found under {prefix}. The bucket has at that level:", flush=True)
        for x in sib.splitlines()[:40]:
            print("   ", x.strip(), flush=True)
        continue
    print(f"{group}: {len(files)} texts under {prefix}", flush=True)
    (OUT / group).mkdir(parents=True, exist_ok=True)
    for i, src in enumerate(files, 1):
        text = src.split("/")[-3]
        dest = OUT / group / f"{text}.json"
        if dest.exists() and dest.stat().st_size > 0 and "--force" not in sys.argv:
            skipped += 1
            continue
        code, _, err = gcloud("cp", src, str(dest), "-q")
        if code or not dest.exists():
            failed += 1
            print(f"  FAILED {text}: {err.strip()[:200]}", flush=True)
        else:
            done += 1
            if i % 10 == 0 or i == len(files):
                print(f"  {i}/{len(files)} {text}", flush=True)
code, out, _ = gcloud("cat", "gs://sefaria-export/last_export.txt")
if out:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "export_date.txt").write_text(out[:10] + "\n", encoding="utf-8")
print(f"downloaded {done}, already there {skipped}, failed {failed}; export date {out[:10]}", flush=True)
if failed:
    print("The run is incomplete. Start it again to try the failed files once more.", flush=True)
