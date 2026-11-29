"""Writes data/index/words.json (language, checked meaning, Hebrew search pattern) for scripts/words_index.py."""
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
OUT = str(__import__("pathlib").Path(__file__).resolve().parents[1] / "data" / "index" / "words.json")

SKIP = """adia baheret beten biddag bishvil churl eḥad eli evangelion ishon kor lefaḥot many mas'et meshatteh mishteh minḥah
mipanav mipnei naḥash peḥetet peten pidyon qeretz sappaḥat sasson se'et sefaḥeni shirim shulḥan tse'akah tseḥikah tsirim
tzur yiḥud yiḥudim zakhar kemitzah keres kinyan ha-gomel derekh eretz ba-shamayim ma'amad mevasser sandak semikha shevil
tevah tza'ir yeshivah""".split()
SKIP += ["gemilut ḥasadim", "raḥam raḥamatayim", "by the name he had given it", "leave that aside"]

LANG = {
 "es": """acciones anchovas azul baúl baúles billete bolsa caja calma campanas cartas corcho cuadros curiosidad dados
 deliberación deputados dobla especieria espineta estatuas estofas estuche fábricas folios gabinete historias jardín lancha
 licores magistrados natural palacios papagayos partidos plaza princesa recado recomendación relogio reloj remos retrato
 telas zamarras avvocatos barco dames rentes bacina""".split() + ["ordre azul", "pan esponjado"],
 "fr": "auberge canapé jardin jardins l'église piliers mont".split() + ["enfants trouvés"],
 "tr": """arzuhal atlas cebeci dibas fincan hazinedar kaik kalkan kaplan kemer kurt matara mücevveze oda topçu üsküf yedek
 yeniçeri sandal captain""".split() + ["büyük imrahor", "küçük imrahor"],
 "ar": ["mauz", "ḥiram", "protection money", "timsah"],
}
# glosses printed the other way round: English in the brackets, the foreign word before them
FORM = {"captain": "reis", "protection money": "ghafar", "flat boat": "piatta", "lock": "chiusa", "ship's boat": "galupa"}
MEAN = {
 "anchovas": "anchovies", "arzuhal": "petition", "biglietti": "tickets", "büyük imrahor": "great master of the horse",
 "küçük imrahor": "lesser master of the horse", "captain": "captain of a ship", "cebeci": "armorers",
 "che strapazzò alla servitù": "who ill-used the servants", "cioccolata": "chocolate", "cuadros": "pictures",
 "ducati correnti": "current ducats", "flat boat": "flat boat", "folios": "printed sheets", "giochi d'acqua": "water-works",
 "gruppi": "sealed money bags", "kalkan": "shield", "kor": "", "licores": "liqueurs", "lock": "lock of a canal",
 "matara": "water flask", "mont": "mount", "moscatello": "muscatel wine", "notaro": "notary", "pappagallo": "parrot",
 "portogalli": "oranges", "protection money": "protection money", "rabarbaro": "rhubarb", "rentes": "funds (annuities)",
 "rinfresco": "refreshment", "ship's boat": "ship's boat", "tabacchiera": "snuffbox", "timsah": "crocodile",
 "zecchini": "sequins", "servito maestri": "sense uncertain", "patron di carretta": "master carter", "bacina": "basin",
 "caja": "case, box", "atlas": "satin", "body blue": "", "azul": "blue", "estuche": "case", "fazzoletti": "handkerchiefs",
 "ditale": "thimble", "campana": "bell", "eco": "echo", "ungari": "Hungarian ducats", "scatola": "box",
 "filatura": "spinning mill", "galletta": "silk cocoons", "bucintoro": "the state barge of Venice", "sanità": "the health office",
 "specola": "observatory", "dobla": "a double piece (coin)", "yedek": "led horse", "üsküf": "a ceremonial cap",
 "mücevveze": "ceremonial turban", "sandal": "a small boat", "kaik": "caique, a small boat", "kemer": "money belt",
 "ḥiram": "blanket", "mauz": "banana", "oda": "room", "fincan": "cup", "auberge": "inn", "canapé": "sofa",
 "enfants trouvés": "the foundling hospital", "piliers": "pillars", "zamarras": "sheepskin coats", "pan esponjado": "sponge cake",
 "remos": "oars", "lancha": "launch", "papagayos": "parrots", "telas": "cloths", "estofas": "stuffs", "cartas": "cards",
 "plaza": "square", "de l'altea": "of marshmallow (the plant)", "vetturino": "coachman", "macchina pneumatica": "air pump",
 "macchina ruinata": "ruined machine", "artificio": "device", "colla": "size (glue)", "moro": "mulberry tree",
 "relogio": "watch", "posate": "sets of cutlery", "veglia": "vigil (the watch night before a circumcision)",
 "lotto": "lottery", "noble": "noble", "natural": "nature", "avvocatos": "advocates", "dames": "ladies",
 "esbirro": "constable", "tassa": "basin, cup", "transito": "transit", "sequestro": "sequestration", "raccolta": "collection",
 "inoculazione": "inoculation (against smallpox)", "ordre azul": "the blue order (a ribbon of knighthood)",
}
# Hebrew search patterns where the sound match fails
RX = {
 "acciones": "א[קכ]?[סצ]יי?ונ\\S*", "anchovas": "\\S*נ[גצ][\"'י]?[יו]וב\\S*", "azul": "אזול\\S*", "bagni": "\\S*באנ?יי?[וי]\\S*",
 "balena": "\\S*בא?לינ\\S*", "baúl": "\\S*בא?[הא]ול\\S*", "baule": "\\S*בא?[הא]ול\\S*", "baúles": "\\S*בא?[הא]ול\\S*",
 "bauli": "\\S*בא?[הא]ול\\S*", "biglietti": "\\S*ביי?לי?יט\\S*", "biglietto": "\\S*ביי?לי?יט\\S*", "caja": "\\S*קא[שחזג][\"']?[אה]\\S*",
 "campana": "\\S*קאמפאנ\\S*", "campanas": "\\S*קאמפאנ\\S*", "captain": "\\S*ראי[זס]\\b", "carretta": "\\S*קארי?ט[אה]\\S*",
 "cebeci": "\\S*גיביגי\\S*", "cioccolata": "\\S*[גצש][\"'י]?ו?קולא?ט\\S*", "colla": "\\S*קול[אה]\\b", "ditale": "\\S*די[טד]אל\\S*",
 "dobla": "\\S*דובל\\S*", "eco": "\\S*איקו\\b", "flat boat": "\\S*פיי?אט[אה]\\S*", "foglio": "\\S*פו[לג]י\\S*",
 "fragole": "\\S*פרא[גו]ול\\S*", "gruppi": "\\S*גרופ\\S*", "ḥiram": "\\S*[חג]יר[\"']?[אם]\\S*", "historias": "\\S*י?סטורי\\S*",
 "jardin": "\\S*[גח][\"']?ארדי\\S*", "jardín": "\\S*[גח][\"']?ארדי\\S*", "jardins": "\\S*[גח][\"']?ארדי\\S*",
 "l'église": "\\S*יגליז\\S*", "licores": "\\S*ליקור\\S*", "liti": "\\S*ליטי[סש]?\\b", "lock": "\\S*[קכ]יו[זס]\\S*",
 "mauz": "\\S*מו?א?וז\\b", "moro": "\\S*מורו\\S*", "mücevveze": "\\S*מוזאביג\\S*", "occhiale": "\\S*אוקי?י?אל\\S*",
 "oda": "\\bאוד[אה]\\b", "passaporto": "\\S*פא?[סש]א?פורט\\S*", "posate": "\\S*פו[זס]א[רד]\\S*",
 "protection money": "\\S*ג[\"']?א?פא?ר\\b", "recomendación": "\\S*ריקו?מי?נ[\"']?ד\\S*", "relogio": "\\S*רי?לו[גז]\\S*",
 "reloj": "\\S*רי?לו[גזח]\\S*", "retrato": "\\S*ריטראט\\S*", "ruota": "\\S*רו[אוי]+ט\\S*", "ruote": "\\S*רו[אוי]+ט\\S*",
 "sala": "\\S*[סש]אל[אה]\\b", "ship's boat": "\\S*[גש]אלופ\\S*", "timsah": "\\S*[תט]י?מסא?ח\\S*", "vele": "\\S*ווי?ל[יאה]\\S*",
 "yedek": "\\S*יידיק\\S*", "enfants trouvés": "\\S*אינפאן טרובי", "veglia": "\\S*ווי?לי?י?[אה]\\S*", "gruppi ": "",
}
out = {}
for w in SKIP:
    out[w] = {"skip": True}
words = set(MEAN) | set(RX) | set(FORM)
for code, ws in LANG.items():
    for w in ws:
        out.setdefault(w, {})["lang"] = code
        words.discard(w)
for w, f in FORM.items():
    out.setdefault(w, {})["form"] = f
for w, m in MEAN.items():
    if m and w in out and out[w].get("skip"):
        continue
    if m:
        out.setdefault(w, {})["mean"] = m
for w, r in RX.items():
    if r:
        out.setdefault(w, {})["rx"] = r

HE = {"jardins": "גיארדינים", "relogio": "רילוייוזו", "oda": "הודה", "timsah": "מימסאח", "vele": "וילאות", "protection money": "גאפאר",
 "mauz": "מואיז", "liti": "ליטאס", "fragole": "פראולאס", "moral": "מוראל", "eco": 'היק"ו', "ballena": "ואלינה",
 "campanas": "קאנפאנאם", "flat boat": 'פיאות"א', "lock": 'גיוז"ה', "ruota": 'רוד"א', "recomendación": "ריקו'",
 "l'église": "אינגליג'ה", "pliego": "פליגו", "retrato": "ביטראטו", "occhiale": "אוג'אל", "ḥiram": 'חי"ראם',
 "anchovas": "אינ'ג'וב'אם", "campana": "קאנפאנה", "ditale": "דיראל", "yedek": "יידיקים", "ruote": "רודאס"}
for w, h in HE.items():
    out.setdefault(w, {})["he"] = h
    out[w].pop("rx", None)
for w in ("moral", "ballena", "pliego"):
    out[w]["lang"] = "es"
out["moral"]["mean"] = "mulberry tree"; out["ballena"]["mean"] = "whale"; out["pliego"]["mean"] = "sheet of paper"
out["fragole"]["note"] = "The Hebrew has the Spanish-sounding form fraulas"
out["timsah"]["note"] = "So printed; the word is timsāḥ"
out["ruota"]["note"] = "The Hebrew has the Spanish or Portuguese form (rueda, roda)"
for w in ("moro", "balena", "foglio"):
    out.pop(w, None)

out["derekh eretz"] = {"skip": True}
out.setdefault("metropoli", {})["lang"] = "la"
SP = {"palazzo": "palacio", "raccomandazione": "recomendación", "governatore": "gobernador", "senato": "senado",
      "stato": "estado", "ufficiali": "oficiales", "diligenza": "diligencia", "torre torta": "torre tuerta",
      "complimento": "cumplimiento", "ditale": "dedal", "quadro": "cuadro", "orologio": "reloj", "privilegio": "privilegio"}
for w, f in SP.items():
    out.setdefault(w, {})["note"] = "The Hebrew follows the Spanish form (" + f + ")"

REN = {'raccomandazione': 'recomendación', 'governatore': 'gobernador', 'senato': 'senado', 'stato': 'estado', 'ufficiali': 'oficiales', 'diligenza': 'diligencia', 'torre torta': 'torre tuerta', 'complimento': 'cumplimiento', 'ditale': 'dedal', 'quadro': 'cuadro', 'orologio': 'reloj', 'liti': 'lites', 'fragole': 'fraulas', 'ruota': 'roda', 'ruote': 'rodas', 'carrozza': 'carroza', 'baule': 'baúl', 'bauli': 'baúles', 'biglietto': 'billete', 'biglietti': 'billetes', 'notaio': 'notario', 'notaro': 'notario', 'rinfresco': 'refresco', 'pavone': 'pavón'}
for old, new in REN.items():
    if old in out:
        e_ = out.pop(old)
        e_.pop("note", None)
        tgt = out.setdefault(new, {})
        for k_, v_ in e_.items():
            tgt.setdefault(k_, v_)
for w in list(REN.values()) + ["palacio", "jardín", "reloj", "baúl", "baúles", "billete", "recomendación", "notario"]:
    out.setdefault(w, {})["lang"] = "es"
    out[w].pop("skip", None)
out["roda"]["note"] = "Portuguese and Ladino for wheel (Spanish rueda)"
out["rodas"]["he"] = "רודאס"; out["roda"]["he"] = 'רוד"א'
out["fraulas"]["note"] = "Ladino for strawberries; Freimann glosses it by Italian fragole"
out["fraulas"]["mean"] = "strawberries"; out["lites"]["mean"] = "lawsuits"; out["dedal"]["mean"] = "thimble"
out["cumplimiento"]["mean"] = "compliment, a visit of courtesy"; out["refresco"]["mean"] = "refreshment"
out["palacio"]["mean"] = "palace"; out["carroza"]["mean"] = "carriage"; out["pavón"]["mean"] = "peacock"
out["notario"]["mean"] = "notary"; out["billetes"]["mean"] = "tickets"; out["torre tuerta"]["mean"] = "the leaning tower (of Pisa)"
out["palazzo"] = {"lang": "it"}
out["recomendación"].pop("he", None)
out["oficiales"]["he"] = "האופיסייאלים"
# everything else that the collector finds is Italian unless listed above: the builder reads "default_lang"
out["_default_lang"] = "it"
json.dump(out, open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1, sort_keys=True)
print(len(out), "entries written")
