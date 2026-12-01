#!/usr/bin/env python3
"""Buduje dane/linie.json z czasów linijek Suno (dane/czasy-suno.json).

Suno podaje czas startu każdej linijki głównego wokalu. Linijki chóru i wtrącenia
dostają czas zerowy w miejscu następnej linijki — rozkładam je równo w luce przed nią.
Uruchom: /usr/bin/python3 build.py
"""
import json, re, pathlib

D = pathlib.Path(__file__).parent / "dane"
src = json.loads((D / "czasy-suno.json").read_text())
fix = json.loads((D / "poprawki.json").read_text()) if (D / "poprawki.json").exists() else {}

TAG = re.compile(r"^\[[^\]]*\]\s*")


def clean(lines):
    out = []
    skip = False
    for l in lines:
        t = l["t"].strip()
        # dwulinijkowe didaskalia Suno: "[Chorus - ..." + "... ]"
        if skip:
            skip = not t.endswith("]")
            continue
        if t.startswith("[") and "]" not in t:
            skip = True
            continue
        if re.fullmatch(r"\[[^\]]*\]", t):
            continue
        t = TAG.sub("", t)
        if not t:
            continue
        out.append({"s": l["s"], "e": l["e"], "t": t})
    return out


def join_broken(lines):
    """Suno łamie długie wersy ('...to kolor' + 'czerwony') — sklejam ogon <=2 słów."""
    out = []
    for l in lines:
        if out and len(l["t"].split()) <= 3 and l["t"][0].islower() \
                and l["s"] - out[-1]["e"] < 0.8 and not re.search(r"[.!?…]$", out[-1]["t"]):
            out[-1]["t"] += " " + l["t"]
            out[-1]["e"] = l["e"]
        else:
            out.append(dict(l))
    return out


def spread(lines):
    """Linijki z zerową długością (chór) rozkładam w luce przed kotwicą."""
    i = 0
    while i < len(lines):
        j = i
        while j < len(lines) and lines[j]["e"] - lines[j]["s"] < 0.5:
            j += 1
        if j > i and j < len(lines):
            prev_end = lines[i - 1]["e"] if i else max(0, lines[j]["s"] - 3)
            a, b = prev_end, lines[j]["s"]
            n = j - i
            if b - a < 1.2 * n:  # brak luki: dzielę wspólnie z kotwicą
                b = lines[j]["e"]
                step = (b - a) / (n + 1)
                for k in range(n + 1):
                    lines[i + k]["s"] = a + k * step
            else:
                step = (b - a) / n
                for k in range(n):
                    lines[i + k]["s"] = a + k * step
        i = max(j, i + 1)
    return lines


out = {}
for k, lines in src.items():
    L = spread(join_broken(clean(lines)))
    f = fix.get(k)  # ręczne poprawki: linie z przedziału [od, do) zastępuję listą
    if f:
        do = f.get("do", 1e9)
        L = [x for x in L if not (f["od"] <= x["s"] < do)] + [{"s": a, "t": b} for a, b in f["linie"]]
    L.sort(key=lambda x: x["s"])
    out[k] = [[round(x["s"], 2), x["t"]] for x in L]

(D / "linie.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
for k, v in out.items():
    print(k, len(v), "linijek")

# składanie strony: szablon.html + dane → index.html
P = pathlib.Path(__file__).parent
h = (P / "szablon.html").read_text()
h = h.replace("/*DANE*/null", json.dumps(out, ensure_ascii=False))
h = h.replace('/*PAPIER*/""', json.dumps((D / "papier.html").read_text(), ensure_ascii=False))
(P / "index.html").write_text(h)
print("index.html", len(h), "B")
