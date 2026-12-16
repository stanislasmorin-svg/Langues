"""Retouche 3 (05/12) : niveau KELLY (A1–C2) de chaque mot clé, gardé dans levels_el.json / levels_it.json.

Lancé par GitHub (audio.yml) avant build.py : n'ajoute que les mots clés qui n'y sont pas encore
(les entrées existantes ne sont jamais modifiées). Mot absent de KELLY → « C2+ ».
tools/kelly_el.json / kelly_it.json / kelly_fr.json (FLELex pour le français) : forme de dictionnaire → niveau (les entrées KELLY sans niveau fiable
ont été estimées une fois pour toutes par leur fréquence, voir le commit du 05/12).
Usage : python3 tools/levels.py
"""
import json, os, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = {"el": "lessons.json", "it": "lessons_it.json", "fr": "lessons_fr.json"}
EL = [('ματα','μα'),('ματος','μα'),('ους','ος'),('οι','ος'),('ου','ος'),('ο','ος'),('ο','ο'),('α','ο'),('ια','ι'),('ιά','ι'),('ιά','ί'),
      ('ες','α'),('ες','η'),('ές','ή'),('ές','ά'),('εις','η'),('εων','η'),('ης','η'),('η','ος'),('ή','ός'),('ες','ος'),('ές','ός'),
      ('α','ος'),('ά','ός'),('οί','ός'),('ών','ός'),('ων','ος'),('ων','ο'),('ων','α'),('ων','η'),('άδες','άς'),('έδες','ές'),('ούδες','ούς'),
      ('ηκε','ω'),('ησαν','ω'),('θηκε','ω'),('ει','ω'),('ουν','ω'),('ούν','ώ'),('ούν','άω'),('ει','ώ'),('εί','ώ'),('ταν','ω'),('εται','ομαι'),('ονται','ομαι')]
IT = [('e','a'),('i','o'),('i','e'),('he','a'),('hi','o'),('ate','ata'),('i','io'),('a','o'),('e','o')]
# Français (15/12) : liste FLELex (UCLouvain, niveaux A1–C2), pluriels et féminins ramenés à la forme de base.
FR = [('aux','al'),('eaux','eau'),('s',''),('x',''),('es',''),('ées','é'),('ée','é'),('e',''),('euse','eux'),('ive','if'),('elle','el'),('ienne','ien'),('ère','er'),('ne','n')]
FR_ART = ("l'", "l’", 'le ', 'la ', 'les ', 'un ', 'une ', 'des ', 'du ', 'se ', "s'", "s’")

def strip(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")

def variants(w, lang):
    out = []
    if lang == "fr":
        for a in FR_ART:
            if w.startswith(a):
                out.append(w[len(a):]); w = w[len(a):]; break
    for a, b in {"el": EL, "it": IT, "fr": FR}[lang]:
        if w.endswith(a) and len(w) > len(a) + 2:
            out.append(w[:-len(a)] + b)
    if lang == "it" and " " in w:
        out.append(w.split()[0])
    return out

def main():
    for lang, f in FILES.items():
        kp = os.path.join(ROOT, "tools", f"kelly_{lang}.json")
        lp = os.path.join(ROOT, f"levels_{lang}.json")
        if not os.path.exists(kp) or not os.path.exists(os.path.join(ROOT, f)):
            continue
        K = json.load(open(kp, encoding="utf-8"))
        Ks = {strip(k): v for k, v in K.items()}
        levels = json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}
        added = 0
        for s in json.load(open(os.path.join(ROOT, f), encoding="utf-8")):
            lem = s.get("lemma", {})
            for w in s.get("examples", {}):
                if w in levels:
                    continue
                cands = ([lem[w]] if lem.get(w) else []) + [w] + variants(w.lower(), lang)
                lv = src = None
                for c in cands:
                    if c.lower().strip() in K:
                        lv, src = K[c.lower().strip()], c; break
                if not lv:
                    for c in cands:
                        if strip(c) in Ks:
                            lv, src = Ks[strip(c)], c; break
                levels[w] = {"base": src or lem.get(w) or w, "level": lv or "C2+"}
                added += 1
        json.dump(dict(sorted(levels.items())), open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"{lang}: {added} mot(s) ajouté(s) à levels_{lang}.json")

if __name__ == "__main__":
    main()
