"""Build the static site, one sub-site per language (see LANGS).
Usage (from repo root): python3 tools/build.py
lessons.json (grec, dossier gr/ ; avant le 23/11 : grec/, qui ne contient plus que des pages de renvoi) / lessons_it.json (italien, dossier it/):
list of {date, title, title_fr, title_en, source{name,url}, paragraphs[], paragraphs_en[], fr{}, lemma{}, examples?}
paragraphs_en: English translation of each paragraph (bouton « Traduire le texte en anglais »).
lemma: {"<mot>": "<infinitif / forme du dictionnaire>"} for verbs only.
Each paragraph marks translated words as **mot** (English translation).
fr: {"<mot exactement comme dans **mot**>": "<traduction française>"} (pour le lexique mots.html)
examples (optional): {"<mot>": [["phrase grecque", "English translation", "traduction française"], ...]}
"""
import math
import json, re, html, os, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://masimera.com/"
try:  # share images (needs Pillow; without it, pages fall back to the small icon)
    import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import og
except Exception as _e:
    print("og images skipped:", _e)
    og = None

def seo(path, title, desc, kind="website", image="og/home.png"):
    """meta description, canonical and share preview (WhatsApp, Facebook...) for a page at BASE+path.
    image: share image (1200x630, made by tools/og.py) relative to the site root; falls back to the icon if missing."""
    e = lambda x: html.escape(x, quote=True)
    url = BASE + path
    if image and os.path.exists(os.path.join(ROOT, image)):
        img = (f'<meta property="og:image" content="{BASE}{image}"><meta property="og:image:width" content="1200">'
               f'<meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">')
    else:
        img = f'<meta property="og:image" content="{BASE}icon-512.png"><meta name="twitter:card" content="summary">'
    return (f'<meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(url)}">'
            f'<meta property="og:type" content="{kind}"><meta property="og:site_name" content="Masimera">'
            f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">'
            f'<meta property="og:url" content="{e(url)}">{img}'
            '<meta name="msvalidate.01" content="D72A41D42D834EEC49F3CDEBE04030BD">')

SITE_DESC = ("Masimera is a free website for learning Greek, Italian, French and Spanish with short daily stories. "
             "Every morning it publishes one short lesson per language: a story from the local news or from the country's history, rewritten in simple language, "
             "with audio, 24 key words translated (into English and French for Greek and Italian, into English for French and Spanish), example sentences and a short quiz with words and questions about the text. "
             "It takes about 15 minutes a day and keeps you informed about local life.")
ORG = {"@type": "Organization", "@id": BASE + "#org", "name": "Masimera", "url": BASE,
       "logo": BASE + "icon-512.png", "description": SITE_DESC,
       "sameAs": ["https://www.instagram.com/masimera.gr/", "https://www.instagram.com/masimera.italiano/"]}

def ld(data):
    """Structured data (JSON-LD) for search engines and AI assistants. Invisible on the page."""
    data = {"@context": "https://schema.org", **data}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"

LLMS_TXT = f"""# Masimera

> {SITE_DESC}

Site: {BASE}
Languages taught: Greek (Modern Greek), Italian, French and Spanish (South American). Explanations in English; word translations in English and French (in English for the French and Spanish lessons).
Price: free. A new lesson is published every morning (Greek, Italian, French and Spanish), with an optional daily email.

## Method
- About 3,000 words cover around 96% of everyday conversation, roughly level B1 (Nation 2006).
- Lessons train three things: words, sentence structure, and guessing the rest from context.
- Every lesson has audio, because recognizing a word when you hear it is a skill of its own.
- Details and sources: {BASE}method.html

## Main pages
- [Greek of the day]({BASE}gr/): today's Greek lesson, the previous ones and all the others
- [Italian of the day]({BASE}it/): all Italian lessons, newest first
- [Greek vocabulary]({BASE}gr/mots.html): every Greek word from the lessons, in English and French, with example sentences and audio
- [Italian vocabulary]({BASE}it/mots.html): every Italian word from the lessons, in English and French, with example sentences and audio
- [French of the day]({BASE}fr/): all French lessons, newest first
- [French vocabulary]({BASE}fr/mots.html): every French word from the lessons, in English, with example sentences and audio
- [Spanish of the day]({BASE}es/): all Spanish lessons (South American Spanish), newest first
- [Spanish vocabulary]({BASE}es/mots.html): every Spanish word from the lessons, in English, with example sentences and audio
- [Most common Greek words]({BASE}gr/common-greek-words.html): the most frequent Greek words from level A1 to B1, with English and French, example sentences and audio
- [Greek verbs list]({BASE}gr/greek-verbs.html): common Greek verbs in their dictionary form, with English and French, a present-tense example and audio
- [Masimera vs Duolingo for Greek]({BASE}gr/masimera-vs-duolingo.html): what each one does, levels, audio, price, and how to use both
- [The Masimera method]({BASE}method.html): how many words you need and why 15 minutes a day works
"""
LANGS = {
    "el": dict(file="lessons.json", out="gr/", old_out="grec/", title="Greek of the day", eyebrow="Ελληνικά κάθε μέρα", name="Greek", col="Ελληνικά", short="ΕΛ",
               tagline="Every morning, a short story from Greece, from today's news or its history, in simple Greek, with the hard words translated and audio.",
               verbs="verbs_el.json", place="Greece", voice="el-GR-AthinaNeural", gtts="el", other=("it", "Italian of the day →"), legacy=True,
               seo=dict(words="common-greek-words.html", verbs="greek-verbs.html")),
    "it": dict(file="lessons_it.json", out="it/", title="Italian of the day", eyebrow="Italiano ogni giorno", name="Italian", col="Italiano", short="IT",
               tagline="Every morning, a short story from Italy, from today's news or its history, in simple Italian, with the hard words translated and audio.",
               verbs="verbs_it.json", place="Italy", voice="it-IT-ElsaNeural", gtts="it", other=("el", "Greek of the day →")),
    # Français (15/12) : cours pour anglophones ; les mots sont traduits en anglais seulement (fr_tr=False).
    "fr": dict(file="lessons_fr.json", out="fr/", title="French of the day", eyebrow="Du français pour chaque jour", name="French", col="Français", short="FR",
               tagline="Every morning, a short story from France, from today's news or its history, in simple French, with the hard words translated and audio.",
               verbs="verbs_fr.json", place="France", voice="fr-FR-DeniseNeural", gtts="fr", other=("el", "Greek of the day →"), fr_tr=False),
    # Espagnol d'Amérique du Sud (17/12), version légère : pas de séries d'histoire ni de niveaux par mot ; anglais seulement.
    "es": dict(file="lessons_es.json", out="es/", title="Spanish of the day", eyebrow="Español para cada día", name="Spanish", col="Español", short="ES",
               tagline="Every morning, a short story from South America, from today's news, in simple South American Spanish, with the hard words translated and audio.",
               verbs="verbs_es.json", history=False, place="South America", voice="es-CO-SalomeNeural", gtts="es", other=("el", "Greek of the day →"), fr_tr=False),
}
for _k, _L in LANGS.items():
    _L["others"] = [o for o in LANGS if o != _k]
    _L.setdefault("fr_tr", True)
LANG_NAMES = [L["name"] for L in LANGS.values()]  # Greek, Italian, French

def news_or_history(L, suffix):
    """« from today's news » + la mention de l'histoire, sauf pour une langue sans séries d'histoire (espagnol)."""
    return "from today's news" + ("" if L.get("history") is False else suffix)

def tr_langs(L):
    """« English and French » (grec, italien) ou « English » (cours de français)."""
    return "English and French" if L["fr_tr"] else "English"

def ex_audio_name(lang, text):
    """File name (in audio/ex/ of the language folder) of the MP3 of an example sentence."""
    return hashlib.md5((lang + "|" + text.strip()).encode("utf-8")).hexdigest()[:16] + ".mp3"
RX = re.compile(r"\*\*(.+?)\*\*\s*\((.+?)\)")
MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]
DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]

def fr_date(iso):
    import datetime
    d = datetime.date.fromisoformat(iso)
    return f"{DAYS[d.weekday()]}, {d.day} {MONTHS[d.month-1]} {d.year}"

CSS = """
.sitehead{display:flex;align-items:center;gap:10px;padding-bottom:12px;border-bottom:1px solid var(--line);margin-bottom:-6px}
.sitehead .logo{display:inline-flex;align-items:center;gap:8px;font-family:var(--text);font-weight:700;font-size:20px;color:var(--fg);text-decoration:none;white-space:nowrap}
.sitehead .logo img{width:30px;height:30px;border-radius:7px;flex:none}
.hlangs{display:flex;gap:2px;margin-left:auto}
.hlangs a{font-size:13px;font-weight:600;letter-spacing:.04em;color:var(--muted);text-decoration:none;padding:5px 7px;border-radius:8px}
.hlangs a:hover{color:var(--accent)}.hlangs a[aria-current]{color:var(--accent);background:var(--soft)}
.hsign{font-size:14px;font-weight:700;background:#d48806;color:#fff;text-decoration:none;border-radius:999px;padding:7px 14px;white-space:nowrap}.hsign:hover{background:#b87404}
@media (max-width:400px){.sitehead{gap:6px}.sitehead .logo{font-size:18px;gap:6px}.sitehead .logo img{width:26px;height:26px}.hlangs a{padding:5px 4px;font-size:12px}.hsign{padding:6px 11px;font-size:13px}}
.legal h2{font-size:18px;letter-spacing:0;text-transform:none;color:var(--fg);margin:8px 0 6px}.legal p,.legal li{line-height:1.6}.legal ul{padding-left:20px;margin:0}
.sitefoot{border-top:1px solid var(--line);margin-top:8px;padding-top:14px;font-size:14px;color:var(--muted);display:flex;flex-wrap:wrap;gap:6px}
.insta{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}.insta svg{flex:none}
.follow{background:var(--soft);border-radius:12px;padding:14px 16px;margin:0}.follow b{display:block;margin-bottom:8px}.follow span{display:flex;flex-wrap:wrap;gap:8px 22px}.follow a{font-weight:600}
.toplink{float:right;font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--accent);text-decoration:none;margin-top:4px}.toplink:hover{text-decoration:underline}
.topbar{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
.sharetop{background:var(--accent);color:#fff;border:0;border-radius:999px;padding:9px 18px;font:inherit;font-size:16px;font-weight:600;cursor:pointer;margin-left:auto}
.dailylink{margin:12px 0 0;background:#fff4dc;border-left:4px solid #d48806;border-radius:10px;padding:12px 14px}.dailylink b{display:block;font-size:17px;margin-bottom:2px}.dailylink span{font-size:14px;color:#6b4a10}.dailylink a{display:inline-block;margin-top:10px;background:#d48806;color:#fff;border-radius:999px;padding:9px 18px;font-weight:700;font-size:16px;text-decoration:none}@media (prefers-color-scheme:dark){.dailylink{background:#2e2410}.dailylink span{color:#e3c58a}}
.lgs{border:0;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center}.lgs legend{padding:0;margin-bottom:4px;width:100%}.lgs label{display:inline-flex;align-items:center;gap:6px;font-size:16px;cursor:pointer}.lgs input{width:18px;height:18px;accent-color:var(--accent)}.lgs.need legend{color:#b42318;font-weight:600}
.friend{background:var(--soft);border-radius:12px;padding:12px 14px;margin:12px 0 0}.friend b{display:block;margin-bottom:4px}.friend a{font-weight:600}
:root{--bg:#f6f7f9;--surface:#fff;--fg:#1c1f24;--muted:#5b6370;--line:#dde1e8;--accent:#1a56b4;--soft:#e4ecf8;--gloss:#8a5a14;
--text:"Times New Roman",Times,"Liberation Serif","Noto Serif",serif;--ui:"Times New Roman",Times,"Liberation Serif","Noto Serif",serif}
@media (prefers-color-scheme:dark){:root{--bg:#13161b;--surface:#1b1f26;--fg:#e7eaef;--muted:#a0a8b4;--line:#2d333d;--accent:#8ab4f8;--soft:#1f2b3d;--gloss:#e3b469;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font-family:var(--ui);font-size:16px;line-height:1.5}
.wrap{max-width:680px;margin:0 auto;padding-inline:18px;padding-block:20px 48px;display:flex;flex-direction:column;gap:22px}
a{color:var(--accent)}
.eyebrow{font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--accent)}
h1{font-family:var(--text);font-weight:600;font-size:clamp(26px,7vw,36px);line-height:1.15;margin:4px 0;text-wrap:balance}
.sub{color:var(--muted);margin:0}
.topnav{font-size:14px;margin:6px 0 2px;gap:6px}
.player{position:sticky;top:0;z-index:2;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:12px;display:flex;flex-direction:column;gap:10px}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.play{font:inherit;font-size:16px;font-weight:600;padding:10px 20px;border-radius:999px;border:0;background:var(--accent);color:var(--bg);cursor:pointer;text-decoration:none}
.chip{font:inherit;font-size:13px;font-weight:500;padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--fg);cursor:pointer}
.chip[aria-pressed=true]{background:var(--accent);border-color:var(--accent);color:var(--bg)}
.label,.note{font-size:13px;color:var(--muted);margin:0}
.text{font-family:var(--text);font-size:20px;line-height:1.75;display:flex;flex-direction:column;gap:14px}
.text p{margin:0;border-radius:8px}.text[hidden]{display:none}
.para{display:flex;flex-direction:column;align-items:flex-start;gap:4px}
.text p.pen{font-family:var(--ui);font-size:16px;line-height:1.55;color:var(--muted)}.text p.pen[hidden]{display:none}
.enp{font:inherit;font-family:var(--ui);font-size:13px;font-weight:500;color:var(--accent);background:none;border:0;padding:0;cursor:pointer;text-decoration:underline;text-underline-offset:3px}
audio{width:100%}
.w{color:var(--accent);font-weight:600;cursor:pointer}
.g{font-family:var(--ui);font-size:.72em;font-weight:500;color:var(--gloss);white-space:nowrap}
.hide .g{display:none}.hide .w.open+.g{display:inline}
h2{font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:0 0 10px}
.vocab{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:0 18px;margin:0;padding:0;list-style:none}
.vocab li{border-bottom:1px solid var(--line);min-width:0;perspective:600px}
.vocab li.isrev .hint{display:flex;justify-content:space-between;align-items:baseline;gap:10px}.vocab li.isrev .hint::after{content:"review";font-size:10px;font-weight:600;letter-spacing:1px;text-transform:uppercase;white-space:nowrap}
.vocab li.on{grid-column:1/-1}
.card{all:unset;box-sizing:border-box;width:100%;display:flex;flex-direction:column;padding:8px 0;cursor:pointer;border-radius:8px;transition:transform .25s ease,background-color .2s}
.card:disabled{cursor:default}
.card:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.card.spin{transform:rotateX(90deg)}
.on .card{background:var(--soft);padding:10px 12px}
.card .hint{font-size:11px;color:var(--accent);margin-top:2px}
.card .exg{font-family:var(--text);font-size:18px;font-weight:600;line-height:1.4}
.card .exf{color:var(--muted);font-size:14px}
.card .exf2,.vocab .fr2{color:var(--gloss);font-size:14px}
.card .speak{font-size:12px;color:var(--accent);margin-top:4px}
@media (prefers-reduced-motion:reduce){.card{transition:none}}
.vocab .gr{font-family:var(--text);font-size:17px;font-weight:600}.vocab .fr{color:var(--muted);font-size:14px}
.lem{font-weight:400;color:var(--muted);font-size:.85em}
#enBtn[aria-pressed=true]{background:var(--accent);border-color:var(--accent);color:var(--bg)}
.list{list-style:none;margin:0;padding:0}
.list li{border-bottom:1px solid var(--line)}
.list a{display:flex;gap:12px;align-items:baseline;padding:12px 0;text-decoration:none;color:var(--fg)}
.list .d{font-variant-numeric:tabular-nums;color:var(--muted);font-size:13px;min-width:82px}
.list .t{font-family:var(--text);font-size:17px}
.list .f{color:var(--muted);font-size:13px;display:block}
"""
FONTS = ''
FONTS += '<meta name="google" content="notranslate">'
FONTS += '<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">'

GA_ID = "G-GPPTJ2QQFS"
GA = ("<style>#ckb{position:fixed;left:8px;right:8px;bottom:8px;z-index:50;max-width:520px;margin:0 auto;background:var(--surface,#fff);color:var(--fg,#1c1f24);"
      "border:1px solid var(--line,#dde1e8);border-radius:12px;padding:7px 8px 7px 12px;box-shadow:0 4px 16px rgba(0,0,0,.12);display:flex;flex-wrap:nowrap;gap:6px;align-items:center;font-size:13px;line-height:1.3}"
      "#ckb p{margin:0;flex:1 1 auto}#ckb p a{color:inherit}#ckb button{font:inherit;font-weight:600;padding:5px 12px;border-radius:999px;cursor:pointer;border:1px solid var(--accent,#1a56b4);white-space:nowrap}"
      "#ckb .y{background:var(--accent,#1a56b4);color:var(--bg,#fff)}#ckb .n{background:transparent;color:var(--accent,#1a56b4)}</style>"
      "<script>(function(){var K='masimera-consent',ID='" + GA_ID + "';"
      "function get(){try{return localStorage.getItem(K)}catch(e){return null}}function set(v){try{localStorage.setItem(K,v)}catch(e){}}"
      "function load(){if(window.__ga)return;window.__ga=1;window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};"
      "gtag('js',new Date());gtag('config',ID,{send_page_view:false});gtag('event','page_view',{content_group:(function(p){return /^\\/(gr|grec)\\//.test(p)?'Greek':/^\\/it\\//.test(p)?'Italian':/^\\/fr\\//.test(p)?'French':/^\\/es\\//.test(p)?'Spanish':'Site'})(location.pathname)});var s=document.createElement('script');s.async=true;s.src='https://www.googletagmanager.com/gtag/js?id='+ID;document.head.appendChild(s)}"
      "var c=get();if(c==='yes'){load();return}if(c==='no')return;"
      "document.addEventListener('DOMContentLoaded',function(){var b=document.createElement('div');b.id='ckb';b.setAttribute('role','dialog');b.setAttribute('aria-label','Cookies');"
      "b.innerHTML='<p>Analytics cookies, only if you agree. <a href=\"/privacy.html\">Privacy</a></p><button class=\"n\" type=\"button\">Decline</button><button class=\"y\" type=\"button\">Accept</button>';"
      "b.querySelector('.y').onclick=function(){set('yes');b.remove();load()};b.querySelector('.n').onclick=function(){set('no');b.remove()};document.body.appendChild(b)})})();</script>")
FONTS += GA

JS = r"""
(function(){
  var LANG = document.documentElement.dataset.learn || 'el';
  var a = document.getElementById('voice');
  document.querySelectorAll('[data-rate]').forEach(function(b){
    b.addEventListener('click', function(){
      if (a) a.playbackRate = +b.dataset.rate;
      document.querySelectorAll('[data-rate]').forEach(function(x){ x.setAttribute('aria-pressed', x === b); });
    });
  });
  document.addEventListener('click', function(e){ var w = e.target.closest('.w'); if (w) w.classList.toggle('open'); });
  var tts = null, re = new RegExp('^' + LANG, 'i');
  function pickVoice(){ if (!window.speechSynthesis) return; tts = speechSynthesis.getVoices().filter(function(v){ return re.test(v.lang); })[0] || null; }
  pickVoice(); if (window.speechSynthesis) speechSynthesis.onvoiceschanged = pickVoice;
  // Lecture des phrases avec Web Audio : la sortie son reste éveillée en continu (une fois lancée au
  // premier toucher), donc l'iPhone ou le casque ne coupent plus le début. Les MP3 sont préchargés.
  // Si Web Audio n'est pas disponible ou échoue : lecteur audio classique, puis voix du téléphone.
  var player = new Audio(), timer = null, ctx = null, node = null, token = 0, cache = {}, keep = null, keepBuf = null, idle = null;
  player.preload = 'auto';
  try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch (e) {}
  function wake(){
    var C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    if (!ctx) ctx = new C();
    clearTimeout(idle); startKeep();
    if (ctx.state !== 'running') return ctx.resume();
    return null;
  }
  // Souffle de maintien en boucle, très faible, pour que l'iPhone et les casques Bluetooth ne se mettent
  // pas en veille entre deux phrases. Souffle « rose » (moins d'aigus que le blanc, donc moins gênant),
  // même énergie que l'ancien souffle blanc à 0.003 (~ -55 dB, niveau nécessaire pour les casques Bluetooth).
  // Il s'arrête 20 s après la dernière phrase et repart au toucher suivant.
  function startKeep(){
    if (keep || !ctx) return;
    if (!keepBuf) {
      var n = 2 * ctx.sampleRate, d, k, s = 0, b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0;
      keepBuf = ctx.createBuffer(1, n, ctx.sampleRate); d = keepBuf.getChannelData(0);
      for (k = 0; k < n; k++) {
        var w = Math.random() * 2 - 1;
        b0 = 0.99886 * b0 + w * 0.0555179; b1 = 0.99332 * b1 + w * 0.0750759; b2 = 0.96900 * b2 + w * 0.1538520;
        b3 = 0.86650 * b3 + w * 0.3104856; b4 = 0.55000 * b4 + w * 0.5329522; b5 = -0.7616 * b5 - w * 0.0168980;
        d[k] = b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362; b6 = w * 0.115926; s += d[k] * d[k];
      }
      var g = 0.0017 / Math.sqrt(s / n); // même niveau moyen (RMS) que l'ancien souffle blanc
      for (k = 0; k < n; k++) d[k] *= g;
    }
    keep = ctx.createBufferSource(); keep.buffer = keepBuf; keep.loop = true; keep.connect(ctx.destination); keep.start(0);
  }
  function stopKeep(){ if (keep) { try { keep.stop(); } catch (e) {} keep = null; } }
  function idleLater(){ clearTimeout(idle); idle = setTimeout(stopKeep, 20000); }
  function load(url){
    if (!cache[url]) cache[url] = fetch(url).then(function(r){ if (!r.ok) throw r; return r.arrayBuffer(); })
      .then(function(b){ return new Promise(function(ok, ko){ ctx.decodeAudioData(b, ok, ko); }); });
    cache[url].catch(function(){ delete cache[url]; });
    return cache[url];
  }
  function preload(urls){ if (ctx) urls.forEach(function(u){ if (u) load(u); }); }
  function stopAll(){
    token++; player.pause(); clearTimeout(timer);
    if (node) { try { node.stop(); } catch (e) {} node = null; }
    if (window.speechSynthesis) speechSynthesis.cancel();
    if (keep) idleLater();
  }
  function playElement(text, url){
    player.src = url; player.currentTime = 0;
    var pr = player.play(); if (pr && pr.catch) pr.catch(function(){ fallback(text); });
  }
  function say(text, url){
    stopAll();
    if (!url) { fallback(text); return; }
    var waking = wake();
    if (!ctx) { playElement(text, url); return; }
    var my = token;
    // Si l'iPhone avait coupé le son (écran verrouillé, onglet en arrière-plan), on attend qu'il
    // soit vraiment reparti et on attend encore 0,3 s ; l'amorce d'1 s est toujours jouée en entier.
    Promise.all([load(url), waking ? Promise.resolve(waking).catch(function(){}) : null]).then(function(r){
      if (my !== token) return;
      if (ctx.state !== 'running') { playElement(text, url); return; }
      node = ctx.createBufferSource(); node.buffer = r[0]; node.connect(ctx.destination);
      node.onended = function(){ if (my === token) idleLater(); };
      node.start(ctx.currentTime + (waking ? 0.3 : 0)); // toute l'amorce d'1 s avant la voix, même avec un casque
    }).catch(function(){ if (my === token) playElement(text, url); });
  }
  function fallback(text){
    if (!tts) return;
    // 1 s de silence avant la phrase pour ne pas perdre le début
    timer = setTimeout(function(){ var u = new SpeechSynthesisUtterance(text); u.voice = tts; u.lang = tts.lang; u.rate = 0.9; speechSynthesis.speak(u); }, 1000);
  }
  function esc(t){ var d = document.createElement('div'); d.textContent = t; return d.innerHTML; }
  document.querySelectorAll('.card').forEach(function(c){
    var ex = JSON.parse(c.dataset.ex || '[]'), i = -1;
    if (!ex.length) return;
    var head = '<span class="gr">' + esc(c.dataset.gr) + (c.dataset.lem ? ' <span class="lem">(' + esc(c.dataset.lem) + ')</span>' : '') + '</span>';
    c.addEventListener('click', function(){
      if (a && !a.paused) a.pause();
      i = (i + 1) % (ex.length + 1);
      if (i < ex.length) { say(ex[i][0], ex[i][3]); preload(ex.map(function(e){ return e[3]; })); } else stopAll();
      c.classList.add('spin');
      setTimeout(function(){
        var li = c.parentNode;
        if (i === ex.length) { i = -1; li.classList.remove('on'); stopAll();
          c.innerHTML = head + '<span class="fr">' + esc(c.dataset.tr) + '</span>' + (c.dataset.fr ? '<span class="fr2">' + esc(c.dataset.fr) + '</span>' : '') + '<span class="hint">' + ex.length + ' sentence' + (ex.length > 1 ? 's' : '') + ' ↻</span>';
        } else { li.classList.add('on');
          c.innerHTML = '<span class="exg">' + esc(ex[i][0]) + '</span><span class="exf">' + esc(ex[i][1]) + '</span>' + (ex[i][2] ? '<span class="exf2">' + esc(ex[i][2]) + '</span>' : '') + '<span class="hint">' + esc(c.dataset.lem || c.dataset.gr) + ' · ' + (i + 1) + '/' + ex.length + ' — tap for the next one ↻</span>';
        }
        c.classList.remove('spin');
      }, 160);
    });
  });
  var gb = document.getElementById('glossBtn'), eb = document.getElementById('enBtn'), text = document.getElementById('text'), en = document.getElementById('textEn');
  if (gb) gb.addEventListener('click', function(){
    var show = gb.getAttribute('aria-pressed') !== 'true';
    gb.setAttribute('aria-pressed', show); gb.textContent = show ? 'Translations shown' : 'Translations hidden';
    text.classList.toggle('hide', !show);
  });
  if (eb) eb.addEventListener('click', function(){
    var on = eb.getAttribute('aria-pressed') !== 'true';
    eb.setAttribute('aria-pressed', on);
    text.hidden = on; en.hidden = !on;
  });
  // « Show English » à la fin de chaque paragraphe : montre / cache la traduction de ce paragraphe seulement.
  document.querySelectorAll('.enp').forEach(function(b){
    b.addEventListener('click', function(){
      var t = b.previousElementSibling, on = t.hidden;
      t.hidden = !on; b.setAttribute('aria-pressed', on); b.textContent = on ? 'Hide English' : 'Show English';
    });
  });
})();
// Partage : menu natif sur téléphone ; sur ordinateur, le message et le lien sont copiés (« Link copied ✓ »).
function msShare(b,t,u){var mob=/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent)||(navigator.maxTouchPoints>1&&/Mac/.test(navigator.platform));
 try{window.gtag&&gtag('event','share',{content_type:b.id==='shareBtn'?'lesson':b.id==='share'?'quiz_score':b.id==='wqShare'?'words_quiz':'other',method:navigator.share&&mob?'native':'copy',item_id:location.pathname})}catch(_){}
 if(navigator.share&&mob){navigator.share({text:t,url:u}).catch(function(){});return}
 var msg=t+' '+u,lab=b.dataset.lab||b.textContent;b.dataset.lab=lab;
 var ok=function(){b.textContent='Link copied ✓';setTimeout(function(){b.textContent=lab},2500)};
 if(navigator.clipboard)navigator.clipboard.writeText(msg).then(ok,function(){prompt('Copy this link:',u)});else prompt('Copy this link:',u)}
(function(){
  var b = document.getElementById('shareBtn'); if (!b) return;
  b.addEventListener('click', function(){
    var url = location.href.split('?')[0].split('#')[0] + '?from=friend&utm_source=friend&utm_medium=share&utm_campaign=lesson';
    msShare(b, b.dataset.text || document.title, url);
  });
})();
(function(){
  var q = new URLSearchParams(location.search);
  // Bandeau « A friend shared this lesson » : seulement pour les liens partagés / défis.
  var fr = (q.get('from') === 'friend' || q.has('challenge'));
  if (fr) { var t = document.getElementById('friendTop'); if (t) t.hidden = false; }
  // Encadré « I want to receive the daily <langue> lesson » (sauf si le bandeau ami est affiché : redondant) + formulaire du bas : pour tout le monde sauf les abonnés venus de l'e-mail.
  if (q.get('utm_source') === 'newsletter') return;
  (fr ? ['friendSignup'] : ['dailyLink', 'friendSignup']).forEach(function(id){ var e = document.getElementById(id); if (e) e.hidden = false; });
  var a = document.querySelector('#dailyLink a');
  if (a) a.addEventListener('click', function(ev){ var s = document.getElementById('friendSignup'); if (!s) return; ev.preventDefault(); s.scrollIntoView({behavior: 'smooth'}); });
})();
"""


SPEAKER = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
           '<path d="M11 5 6 9H3v6h3l5 4z" fill="currentColor"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>')

QUIZ_CSS = """
.qcard{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:20px;display:flex;flex-direction:column;gap:10px}
.qcard .k{font-size:15px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--accent)}
.qcard .t{font-size:20px;font-weight:600}
#q,#end{display:flex;flex-direction:column;gap:14px}[hidden]{display:none!important}
.qhead{display:flex;justify-content:space-between;align-items:center;font-size:14px;color:var(--muted)}
.bar{height:6px;background:var(--line);border-radius:99px;overflow:hidden}.bar i{display:block;height:100%;background:var(--accent);width:0;transition:width .3s}
.ask{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:20px;display:flex;flex-direction:column;gap:6px;text-align:center}
.ask .en{font-size:26px;font-weight:600}
.isq .ask .en{font-size:21px;line-height:1.35}.isq .ask .fr{font-size:16px}
.isq .opts{grid-template-columns:1fr}.isq .opt{font-size:18px;text-align:left;padding:13px 16px}.ask .fr{color:var(--gloss);font-size:18px}.ask .tag{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.opt{font:inherit;font-size:21px;padding:16px 10px;border-radius:12px;border:1px solid var(--line);background:var(--surface);color:var(--fg);cursor:pointer}
.opt:hover:not(:disabled){border-color:var(--accent)}.opt:disabled{cursor:default}
.opt.ok{background:#e3f4e8;border-color:#2e7d4f;color:#1b5e38}.opt.ko{background:#fbe5e5;border-color:#c0392b;color:#8e2a20}
@media (prefers-color-scheme:dark){.opt.ok{background:#173a26;color:#9fe0b7}.opt.ko{background:#3d1a17;color:#f2aaa2}}
.fb{min-height:64px;font-size:16px;text-align:center}.fb .exg{font-size:18px}.fb .exe{color:var(--muted);font-size:14px}
.say{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;margin-left:6px;vertical-align:middle;border-radius:50%;border:1px solid var(--line);background:var(--surface);color:var(--accent);cursor:pointer;padding:0}
.say:hover{border-color:var(--accent)}.say svg{width:18px;height:18px}
.score{font-size:64px;font-weight:600;text-align:center;line-height:1;margin:8px 0}
.center{text-align:center}.center .row{justify-content:center}
.miss{list-style:none;padding:0;margin:0}.miss li{border-bottom:1px solid var(--line);padding:8px 0;display:flex;justify-content:space-between;gap:10px}
.miss b{font-size:18px}
.isb .opt{font-size:24px;font-weight:600;padding:18px 10px}.opt small{display:block;font-size:13px;font-weight:400;color:var(--muted);margin-top:2px}
.bplay{align-self:center;font-size:18px}.bonus{font-size:17px;color:var(--fg);margin:4px 0 0}
"""

def pick_review(i, lessons):
    """Retouche 2 (05/12) : 4 mots de RÉVISION tirés au hasard (tirage stable par date) parmi les mots clés
    des cours précédents. Seulement pour les cours à 20 mots clés ou moins (nouveau format) : les anciens
    cours (24 mots) ne changent pas. Jamais un mot (ou un lemma) déjà présent dans le cours du jour."""
    import random
    s = lessons[i]; ex = s.get("examples", {})
    if not ex or len(ex) > 20:
        return []
    lem = s.get("lemma", {})
    seen = {w.lower() for w in ex} | {(lem.get(w) or w).lower() for w in ex}
    pool = []
    for e in lessons[i + 1:]:  # lessons est trié du plus récent au plus ancien
        gl = {m.group(1): m.group(2) for p in e["paragraphs"] for m in RX.finditer(p)}
        el = e.get("lemma", {})
        for w, pairs in e.get("examples", {}).items():
            base = (el.get(w) or w).lower()
            if w.lower() in seen or base in seen or not pairs:
                continue
            seen.add(base); seen.add(w.lower())
            pool.append(dict(word=w, en=gl.get(w, ""), fr=e.get("fr", {}).get(w, ""), lem=el.get(w, ""), pairs=pairs, date=e["date"]))
    rng = random.Random(s["date"] + "|" + str(len(pool)))
    return rng.sample(pool, min(4, len(pool)))

# Question bonus audio (oui / non), écrite par la tâche du matin dans s["bonus"] :
# {"q": question dans la langue du cours, "q_en": traduction, "answer": "yes"|"no", "quote": phrase du texte, "quote_en": sa traduction}
YESNO = {"el": ("Ναι", "Όχι"), "it": ("Sì", "No"), "fr": ("Oui", "Non"), "es": ("Sí", "No")}

def bonus_item(s, lang, outdir):
    b = s.get("bonus") or {}
    if not b.get("q") or b.get("answer") not in ("yes", "no"):
        return None
    yes, no = YESNO.get(lang, ("Yes", "No"))
    au = ""
    n = ex_audio_name(lang, b["q"]); f = os.path.join(outdir, "audio", "ex", n)
    if os.path.exists(f):
        au = "../audio/ex/" + n + "?v=" + hashlib.md5(open(f, "rb").read()).hexdigest()[:8]
    return dict(q=b["q"], q_en=b.get("q_en", ""), answer=b["answer"], quote=b.get("quote", ""), quote_en=b.get("quote_en", ""),
                yes=yes, no=no, au=au)

# Niveaux (grec, depuis le 20/12) : un cours peut avoir "levels": {"1": {...}, "3": {...}} (même histoire, autre niveau).
# Le cours lui-même est le niveau 2. Chaque niveau a sa page cours/DATE<suffixe>.html et son quiz quiz/DATE<suffixe>.html.
LVL = {"1": ("-easy", "Easier", "A2+"), "2": ("", "Normal", "B1"), "3": ("-hard", "Harder", "B1+")}
LVL_FIELDS = ("paragraphs", "paragraphs_en", "fr", "lemma", "examples", "quiz", "questions", "audio_q")
LVL_DAYWORDS = {"1": 5, "2": 4, "3": 3}  # mots du jour dans le quiz ; + 1 mot de révision + 3 questions + 1/2/3 questions audio = 10

def fname(s):
    return s["date"] + s.get("_suffix", "")

def level_lessons(s):
    """Le cours (niveau 2) puis ses autres niveaux, comme des cours à part entière."""
    lv = s.get("levels") or {}
    if not lv:
        return [s]
    keys = sorted(set(lv) | {"2"})
    out = [dict(s, _lv="2", _suffix="", _levels=keys)]
    for k in sorted(lv):
        if k not in LVL or k == "2":
            continue
        d = dict(s)
        for f in LVL_FIELDS:
            d[f] = lv[k].get(f, [] if f in ("paragraphs", "paragraphs_en", "quiz", "questions", "audio_q") else {})
        for f in ("title", "title_fr", "title_en"):
            if lv[k].get(f):
                d[f] = lv[k][f]
        d.update(_lv=k, _suffix=LVL[k][0], _levels=keys)
        out.append(d)
    return out

def audio_q_items(s, lang, outdir):
    """Questions audio oui/non d'un cours à niveaux (dans le score)."""
    yes, no = YESNO.get(lang, ("Yes", "No"))
    out = []
    for b in s.get("audio_q") or []:
        if not b.get("q") or b.get("answer") not in ("yes", "no"):
            continue
        au = ""
        n = ex_audio_name(lang, b["q"]); f = os.path.join(outdir, "audio", "ex", n)
        if os.path.exists(f):
            au = "../audio/ex/" + n + "?v=" + hashlib.md5(open(f, "rb").read()).hexdigest()[:8]
        out.append(dict(kind="a", q=b["q"], q_en=b.get("q_en", ""), answer=b["answer"], quote=b.get("quote", ""),
                        quote_en=b.get("quote_en", ""), yes=yes, no=no, au=au, gr=yes if b["answer"] == "yes" else no,
                        en=b.get("q_en", ""), fr="", pool=[], ex=["", "", ""]))
    return out

def lvl_selector(s):
    if not s.get("_levels"):
        return ""
    cur = s.get("_lv", "2")
    b = "".join(f'<a href="{s["date"]}{LVL[k][0]}.html" data-l="{k}" aria-current="{"true" if k == cur else "false"}">{LVL[k][1]}<small>{LVL[k][2]}</small></a>'
                for k in ("1", "2", "3") if k in s["_levels"])
    files = json.dumps({k: s["date"] + LVL[k][0] + ".html" for k in s["_levels"]})
    return (f'<div class="lvl"><span class="lab">Level</span><nav class="seg" aria-label="Level">{b}</nav></div>'
            '<script>(function(){var K="masimera_level",F=' + files + ',C=' + json.dumps(cur) + ';'
            'document.querySelectorAll(".seg a").forEach(function(a){a.addEventListener("click",function(){try{localStorage.setItem(K,a.dataset.l)}catch(e){}})});'
            'if(C!=="2")return;var p=null;try{p=localStorage.getItem(K)}catch(e){}'
            'if(p&&p!=="2"&&F[p])location.replace(F[p]+location.search+location.hash);})();</script>')

LVL_CSS = """
.lnav{display:flex;gap:4px;background:var(--soft);border-radius:12px;padding:4px}
.lnav a{flex:1;text-align:center;font-size:15px;font-weight:600;color:var(--accent);text-decoration:none;padding:8px 6px;border-radius:9px;white-space:nowrap}
.lnav a:hover,.lnav a:focus-visible{background:var(--surface)}
.lhead{text-align:center}.lhead .lvl{margin:0 0 14px;justify-content:center}.lhead .eyebrow{display:block}.lhead h1{margin:4px 0}.lplayer{margin-top:-8px}
.dailylink,.friend,#chalTop{margin-top:0!important}
.sharebox{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;border:1px solid var(--line);background:var(--surface);border-radius:14px;padding:16px}
.sharebox b,.sharebox span{display:block}.sharebox span{font-size:14px;color:var(--muted)}.sharebox .sharetop{margin-left:0}
@media (max-width:430px){.lnav a{font-size:13.5px;padding:8px 2px}}
.lvl{margin:10px 0 2px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}.lvl .lab{font-size:13px;letter-spacing:1.5px;text-transform:uppercase;color:var(--muted)}
.seg{display:inline-flex;border:1.5px solid var(--accent,#1a56b4);border-radius:999px;overflow:hidden}
.seg a{font-size:15px;color:var(--accent,#1a56b4);background:var(--surface,#fff);padding:3px 12px;line-height:1.3;text-decoration:none;text-align:center;white-space:nowrap}
.seg a small{font-size:11px;opacity:.75;margin-left:4px}.seg a+a{border-left:1.5px solid var(--accent,#1a56b4)}.seg a[aria-current=true]{background:var(--accent,#1a56b4);color:#fff}
.lvlnote{font-size:13px;color:var(--muted);margin:0}@media (max-width:560px){.lvlnote{display:none}}
.lvsug{background:var(--soft);border-radius:12px;padding:12px;margin:12px 0 0;font-size:17px;color:var(--fg)}.lvsug a{display:inline-block;margin-top:8px}
"""

def quiz_items(s, lang, outdir, all_lemmas):
    """Up to 10 quiz questions. Uses s["quiz"] (written by the daily task) if present,
    otherwise picks non-verb words of the lesson automatically (older lessons)."""
    words, frm, lem, ex = [], s.get("fr", {}), dict(s.get("lemma", {})), dict(s.get("examples", {}))
    for p in s["paragraphs"]:
        for m in RX.finditer(p):
            words.append((m.group(1), m.group(2)))
    gloss = dict(words)
    if s.get("quiz"):
        base = [(q["word"], q.get("gr") or lem.get(q["word"]) or q["word"], q["en"], q.get("fr", frm.get(q["word"], ""))) for q in s["quiz"] if q.get("word") in gloss]
    else:
        base = [(w, w, en, frm.get(w, "")) for w, en in words if w not in lem][:10]
    rev = s.get("_review") or []
    if rev:  # 5 mots du jour + 2 mots de révision
        vb = s.get("_verbs", {})
        extra = []
        for r in rev[:2]:
            ex[r["word"]] = r["pairs"]
            if r["lem"]:
                lem[r["word"]] = r["lem"]; v = vb.get(r["lem"], {})
                extra.append((r["word"], r["lem"], v.get("en") or r["en"], v.get("fr") or r["fr"]))
            else:
                extra.append((r["word"], r["word"], r["en"], r["fr"]))
        base = base[:LVL_DAYWORDS[s["_lv"]]] + extra[:1] if s.get("_lv") else base[:5] + extra
    nouns = [w for w, _ in words if w not in lem]
    verbs = sorted(set(lem.values()))
    out = []
    qs = [q for q in s.get("questions", []) if q.get("q") and len(q.get("choices", [])) in (3, 4)][:3]
    aq = audio_q_items(s, lang, outdir) if s.get("_lv") else []
    if s.get("_lv") and not rev:
        base = base[:LVL_DAYWORDS[s["_lv"]] + 1]
    for w, gr, en, fr in base[:10 - len(qs) - len(aq)]:
        is_verb = w in lem
        pool = [v for v in (verbs if is_verb else nouns) if v != gr]
        if is_verb and len(pool) < 3:
            pool += [v for v in all_lemmas if v != gr and v not in pool][:3 - len(pool)]
        pairs = ex.get(w, [])
        e = (pairs[1] if is_verb and len(pairs) > 1 else pairs[0]) if pairs else ["", "", ""]
        e = list(e[:3]) + [""] * (3 - len(e[:3]))
        au = ""
        if e[0]:
            n = ex_audio_name(lang, e[0]); fpath = os.path.join(outdir, "audio", "ex", n)
            if os.path.exists(fpath):
                au = "../audio/ex/" + n + "?v=" + hashlib.md5(open(fpath, "rb").read()).hexdigest()[:8]
        out.append(dict(gr=gr, en=en, fr=fr, pool=pool, ex=e, au=au))
    if len(out) < 4:
        return []
    # questions on the text (written by the daily task): choices[0] is the right answer;
    # spread among the words, at positions 3, 6 and 9
    for k, q in enumerate(qs):
        out.insert(min(2 + 3 * k, len(out)), dict(kind="q", gr=q["choices"][0], en=q["q"], fr="", pool=q["choices"][1:],
                        ex=[q.get("quote", ""), q.get("quote_en", ""), ""], au=""))
    if aq:  # cours à niveaux : ordre fixe des mots (w), questions sur le texte (Q) et questions audio (A)
        W = [x for x in out if not x.get("kind")]; Q = [x for x in out if x.get("kind") == "q"]; A = list(aq)
        pat = {1: "wwQwwQwwQA", 2: "wwQwAwQwQA", 3: "wAQwwQAwQA"}.get(len(A), "")
        res = []
        for c in pat:
            src = {"w": W, "Q": Q, "A": A}[c]
            if src:
                res.append(src.pop(0))
        out = res + W + Q + A
    return out

QUIZ_JS = r"""
// Souffle de maintien (comme sur les pages de cours, 26/12) : sans lui, les écouteurs Bluetooth
// s'endorment entre deux questions et coupent le début des questions audio. Il démarre au premier
// toucher dans le quiz et s'arrête 60 s après le dernier toucher.
(function(){var C=window.AudioContext||window.webkitAudioContext,ctx=null,keep=null,buf=null,idle=null;if(!C)return;
 try{if(navigator.audioSession)navigator.audioSession.type='playback'}catch(e){}
 function mk(){var n=2*ctx.sampleRate,d,k,s=0,b0=0,b1=0,b2=0,b3=0,b4=0,b5=0,b6=0;buf=ctx.createBuffer(1,n,ctx.sampleRate);d=buf.getChannelData(0);
  for(k=0;k<n;k++){var w=Math.random()*2-1;b0=0.99886*b0+w*0.0555179;b1=0.99332*b1+w*0.0750759;b2=0.96900*b2+w*0.1538520;
   b3=0.86650*b3+w*0.3104856;b4=0.55000*b4+w*0.5329522;b5=-0.7616*b5-w*0.0168980;d[k]=b0+b1+b2+b3+b4+b5+b6+w*0.5362;b6=w*0.115926;s+=d[k]*d[k]}
  var g=0.0017/Math.sqrt(s/n);for(k=0;k<n;k++)d[k]*=g}
 function stop(){if(keep){try{keep.stop()}catch(e){}keep=null}}
 function wake(){try{if(!ctx)ctx=new C();if(ctx.state!=='running')ctx.resume();if(!keep){if(!buf)mk();keep=ctx.createBufferSource();keep.buffer=buf;keep.loop=true;keep.connect(ctx.destination);keep.start(0)}
  clearTimeout(idle);idle=setTimeout(stop,60000)}catch(e){}}
 ['pointerdown','touchstart','keydown'].forEach(function(t){document.addEventListener(t,wake,true)});})();
function sh(a){for(var i=a.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1));var t=a[i];a[i]=a[j];a[j]=t}return a}
var BD=false,BOK=null,i=0,score=0,miss=[],$=function(x){return document.getElementById(x)},AU=new Audio(),N=D.length;
var CH=parseInt(new URLSearchParams(location.search).get('challenge'),10);if(!(CH>=0&&CH<=N))CH=null;
if(CH!==null){$('chal').hidden=false;$('chal').textContent='A friend scored '+CH+'/'+N+' on this quiz. Can you beat them?';}
function esc(t){var d=document.createElement('div');d.textContent=t;return d.innerHTML}
function play(){if(!D[i].au)return;AU.src=D[i].au;AU.currentTime=0;AU.play().catch(function(){})}
function showA(){var it=D[i];$('q').classList.remove('isq');$('q').classList.add('isb');$('n').textContent='Question '+(i+1)+' / '+N;$('bar').style.width=(i/N*100)+'%';
 $('tag').textContent='🎧 Listen and answer';$('en').innerHTML=it.au?'<button class="play bplay" type="button" onclick="play()">▶ Listen again</button>':'';
 $('fr').textContent=(it.au?'':'The audio is on its way. ')+'Answer '+it.yes+' (yes) or '+it.no+' (no).';$('fb').innerHTML='';$('next').hidden=true;$('opts').innerHTML='';
 [[it.yes,'yes'],[it.no,'no']].forEach(function(o){var b=document.createElement('button');b.className='opt';b.type='button';b.dataset.v=o[1];b.innerHTML=esc(o[0])+'<small>'+o[1]+'</small>';b.onclick=function(){pickA(b,o[1])};$('opts').appendChild(b)});
 play()}
function pickA(btn,v){var it=D[i],ok=v===it.answer;[].forEach.call($('opts').children,function(b){b.disabled=true;if(b.dataset.v===it.answer)b.classList.add('ok')});
 if(ok){score++}else{btn.classList.add('ko');miss.push({gr:it.gr,en:it.q+' · '+it.q_en,fr:''})}
 $('pts').textContent=score+(score===1?' point':' points');
 $('fb').innerHTML=(ok?'<strong>Correct!</strong>':'<strong>The answer: '+esc(it.gr)+'</strong>')
 +'<div class="exg">'+esc(it.q)+(it.au?'<button class="say" type="button" aria-label="Listen" onclick="play()">'+SPK+'</button>':'')+'</div><div class="exe">'+esc(it.q_en)+'</div>'
 +(it.quote?'<div class="exe" style="margin-top:8px">In the story: <i>'+esc(it.quote)+'</i>'+(it.quote_en?' · '+esc(it.quote_en):'')+'</div>':'');
 $('next').hidden=false;$('next').textContent=i==N-1?(B?'Bonus question →':'See my score'):'Next →';$('next').focus()}
function show(){var it=D[i];if(it.kind==='a'){showA();return}$('q').classList.remove('isb');$('n').textContent='Question '+(i+1)+' / '+N;$('bar').style.width=(i/N*100)+'%';
 $('q').classList.toggle('isq',it.kind==='q');$('tag').textContent=it.kind==='q'?'Question about the text':'Choose the '+LANG+' word';
 $('en').textContent=it.en;$('fr').textContent=it.fr;$('fb').innerHTML='';$('next').hidden=true;
 var o=sh([it.gr].concat(sh(it.pool.slice()).slice(0,3)));$('opts').innerHTML='';
 o.forEach(function(w){var b=document.createElement('button');b.className='opt';b.type='button';b.textContent=w;b.onclick=function(){pick(b,w)};$('opts').appendChild(b)})}
function pick(btn,w){var it=D[i],ok=w===it.gr;[].forEach.call($('opts').children,function(b){b.disabled=true;if(b.textContent===it.gr)b.classList.add('ok')});
 if(ok){score++}else{btn.classList.add('ko');miss.push(it)}
 $('pts').textContent=score+(score===1?' point':' points');
 $('fb').innerHTML=(ok?'<strong>Correct!</strong>':'<strong>The answer: '+esc(it.gr)+'</strong>')+(it.ex[0]?'<div class="exg">'+esc(it.ex[0])+(it.au?'<button class="say" type="button" aria-label="Listen" onclick="play()">'+SPK+'</button>':'')+'</div><div class="exe">'+esc(it.ex[1])+(it.ex[2]?' · '+esc(it.ex[2]):'')+'</div>':'');
 $('next').hidden=false;$('next').textContent=i==N-1?(B?'Bonus question →':'See my score'):'Next →';$('next').focus()}
$('next').onclick=function(){AU.pause();if(i>=N){end();return}i++;if(i<N)show();else if(B)showB();else end()};
function playB(){if(!B.au)return;AU.src=B.au;AU.currentTime=0;AU.play().catch(function(){})}
function showB(){$('n').textContent='Bonus';$('bar').style.width='100%';$('q').classList.remove('isq');$('q').classList.add('isb');
 $('tag').textContent='🎧 Bonus · listen and answer';$('en').innerHTML=B.au?'<button class="play bplay" type="button" onclick="playB()">▶ Listen again</button>':'';
 $('fr').textContent=(B.au?'':'The audio is on its way. ')+'Answer '+B.yes+' (yes) or '+B.no+' (no).';$('fb').innerHTML='';$('next').hidden=true;$('opts').innerHTML='';
 [[B.yes,'yes'],[B.no,'no']].forEach(function(o){var b=document.createElement('button');b.className='opt';b.type='button';b.dataset.v=o[1];b.innerHTML=esc(o[0])+'<small>'+o[1]+'</small>';b.onclick=function(){pickB(b,o[1])};$('opts').appendChild(b)});
 playB()}
function pickB(btn,v){BD=true;BOK=v===B.answer;[].forEach.call($('opts').children,function(b){b.disabled=true;if(b.dataset.v===B.answer)b.classList.add('ok')});if(!BOK)btn.classList.add('ko');
 $('fb').innerHTML=(BOK?'<strong>Correct!</strong>':'<strong>The answer: '+esc(B.answer==='yes'?B.yes:B.no)+'</strong>')
 +'<div class="exg">'+esc(B.q)+(B.au?'<button class="say" type="button" aria-label="Listen" onclick="playB()">'+SPK+'</button>':'')+'</div><div class="exe">'+esc(B.q_en)+'</div>'
 +(B.quote?'<div class="exe" style="margin-top:8px">In the story: <i>'+esc(B.quote)+'</i>'+(B.quote_en?' · '+esc(B.quote_en):'')+'</div>':'');
 $('next').hidden=false;$('next').textContent='See my score';$('next').focus()}
function end(){try{window.gtag&&gtag('event','quiz_complete',{quiz_type:'lesson',score:score,level:(typeof LVQ!=='undefined'&&LVQ)?LVQ.lv:''})}catch(_){}$('q').hidden=true;$('end').hidden=false;$('sc').textContent=score+' / '+N;$('bon').hidden=!(B&&BD);$('bon').textContent=BOK?'🎧 Bonus: correct ✓':'🎧 Bonus: missed ✗';
 $('msg').textContent=score==N?'Perfect! '+BRAVO:score>=N*0.7?'Very good! See you tomorrow.':score>=N*0.4?'Not bad. Read the lesson again and retry.':'Keep going: a little every day goes a long way.';
 if(typeof LVQ!=='undefined'&&LVQ){var nx=null;if(score==N&&LVQ.lv<'3')nx=[String(+LVQ.lv+1),'Perfect score! Too easy?','Try '+(LVQ.lv==='1'?'Normal':'Harder')+' →'];
  else if(score<N/2&&LVQ.lv>'1')nx=[String(+LVQ.lv-1),'A bit hard today?','Try '+(LVQ.lv==='3'?'Normal':'Easier')+' →'];
  $('lvs').hidden=!(nx&&LVQ.f[nx[0]]);if(nx&&LVQ.f[nx[0]]){$('lvs').innerHTML=esc(nx[1])+'<br><a class="play" href="../cours/'+LVQ.f[nx[0]]+'">'+esc(nx[2])+'</a>';
  $('lvs').querySelector('a').onclick=function(){try{localStorage.setItem('masimera_level',nx[0])}catch(e){}}}}
 if(CH!==null)$('msg').textContent=score>CH?'You beat your friend ('+CH+'/'+N+')!':score==CH?'Tie with your friend ('+CH+'/'+N+')!':'Your friend wins this time ('+CH+'/'+N+'). Try again!';
 $('rev').hidden=!miss.length;$('miss').innerHTML=miss.map(function(m){return '<li><b>'+esc(m.gr)+'</b><span>'+esc(m.en)+(m.fr?' · '+esc(m.fr):'')+'</span></li>'}).join('')}
$('again').onclick=function(){i=0;score=0;miss=[];BD=false;BOK=null;var W=sh(D.filter(function(x){return !x.kind}));D=D.map(function(x){return x.kind?x:W.shift()});$('end').hidden=true;$('q').hidden=false;$('pts').textContent='0 points';show()};
$('share').onclick=function(){var t='I got '+score+'/'+N+' on today\'s '+LANG+' lesson on Masimera. Read it and try to beat me!',u=location.href.split('?')[0].split('#')[0].replace('/quiz/','/defi/')+'?challenge='+score+'&utm_source=friend&utm_medium=challenge&utm_campaign=quiz';
 msShare($('share'),t,u)};
function msShare(b,t,u){var mob=/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent)||(navigator.maxTouchPoints>1&&/Mac/.test(navigator.platform));
 try{window.gtag&&gtag('event','share',{content_type:b.id==='shareBtn'?'lesson':b.id==='share'?'quiz_score':b.id==='wqShare'?'words_quiz':'other',method:navigator.share&&mob?'native':'copy',item_id:location.pathname})}catch(_){}
 if(navigator.share&&mob){navigator.share({text:t,url:u}).catch(function(){});return}
 var msg=t+' '+u,lab=b.dataset.lab||b.textContent;b.dataset.lab=lab;
 var ok=function(){b.textContent='Link copied ✓';setTimeout(function(){b.textContent=lab},2500)};
 if(navigator.clipboard)navigator.clipboard.writeText(msg).then(ok,function(){prompt('Copy this link:',u)});else prompt('Copy this link:',u)}
show();
"""


SHARE_CSS = """
.brandmini{display:inline-flex;align-items:center;gap:8px;font-weight:600;font-size:16px;color:var(--fg);text-decoration:none;margin-bottom:10px}
.brandmini img{width:24px;height:24px;border-radius:6px}
.pitch{margin:8px 0 0;font-size:15px;color:var(--muted)}
.chal{background:var(--soft);border-radius:12px;padding:12px 14px;font-weight:600;margin-top:10px}
.signup{background:var(--soft);border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:10px;text-align:left;margin-top:16px}
.signup h2{margin:0;color:var(--fg);font-size:17px;letter-spacing:0;text-transform:none}
.signup p{margin:0;font-size:14px;color:var(--muted)}
.signup form{display:flex;flex-direction:column;gap:10px}
.signup input[type=email],.signup select{font:inherit;font-size:16px;padding:10px 14px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--fg);width:100%}
.signup .hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.signup button.play{align-self:flex-start}
"""

# comptes Instagram, un par langue (pied de page, page de remerciement, sameAs des données structurées)
INSTAGRAM = {"el": ("Greek", "https://www.instagram.com/masimera.gr/"),
             "it": ("Italian", "https://www.instagram.com/masimera.italiano/")}
INSTA_ICON = ('<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">'
              '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.2" cy="6.8" r=".6" fill="currentColor"/></svg>')

def insta_link(lang, text):
    if lang not in INSTAGRAM:
        return ""
    return f'<a class="insta" href="{INSTAGRAM[lang][1]}" target="_blank" rel="noopener">{INSTA_ICON}{text}</a>'

HEAD_LANGS = {"el": "GR", "it": "IT", "fr": "FR", "es": "ES"}
CONTACT = "dailylesson@masimera.com"

def header(lang=None, signup=True):
    """En-tête commun : logo, langues, bouton d'inscription (vers le formulaire de la langue, ou de l'accueil)."""
    cur = ' aria-current="page"'
    links = "".join(f'<a href="/{L["out"]}" title="{L["name"]}"{cur if k == lang else ""}>{HEAD_LANGS[k]}</a>'
                    for k, L in LANGS.items())
    target = f'/{LANGS[lang]["out"]}#join' if lang in LANGS else "/#join"
    return (f'<nav class="sitehead" aria-label="Masimera"><a class="logo" href="/"><img src="/icon-192.png" alt="" width="30" height="30">'
            f'<span>Masimera</span></a><span class="hlangs">{links}</span>' + (f'<a class="hsign" href="{target}">Sign up</a>' if signup else "") + '</nav>')

def footer(lang=None):
    """Pied de page : le compte Instagram de la langue, ou les deux sur les pages communes."""
    links = ([insta_link(lang, "Instagram")] if lang in INSTAGRAM else []) if lang else [insta_link(k, f"Instagram · {v[0]}") for k, v in INSTAGRAM.items()]
    sep = "<span>·</span>"
    return ('<footer class="sitefoot"><a href="/method.html">The Masimera method</a>' + sep + '<a href="/about.html">About</a>'
            + sep + '<a href="/privacy.html">Privacy</a>' + sep + f'<a href="mailto:{CONTACT}">Contact</a>' + sep + '<a href="/">Home</a>'
            + "".join(sep + x for x in links) + "</footer>")

def brand_mini():
    return '<a class="brandmini" href="/"><img src="/icon-192.png" alt="">Masimera</a>'

def pitch(L):
    return (f'<p class="pitch"><b>Masimera</b>: every morning, a short story from {L["place"]}, {news_or_history(L, " or its history")}, '
            f'in simple {L["name"]}, with audio. 15 minutes a day.</p>')

def signup_box(L):
    return f"""<section class="signup"><h2>Want a new lesson and quiz every morning?</h2>
<p>A short story in simple {L["name"]}, from the news{"" if L.get("history") is False else " or from history"}, with audio and the hard words translated. Free, one email a day.</p>
<form class="bsub" action="{FORM_ACTION}" method="POST">
{form_hidden(L["name"])}
<input type="email" name="EMAIL" required placeholder="you@example.com" autocomplete="email" aria-label="Your email">
{lang_boxes(L["name"], only=True)}
<button class="play" type="submit">Sign up</button>
</form></section>{SIGNUP_JS}"""

def nq_txt(items):
    nq = sum(1 for x in items if x.get("kind") == "q")
    na = sum(1 for x in items if x.get("kind") == "a")
    nw = len(items) - nq - na
    if na:
        return f"{nw} words, {nq} questions about the text and {na} listening question{'s' if na > 1 else ''}"
    return f"{nw} words" + (f" and {nq} question{'s' if nq > 1 else ''}" if nq else "")

def quiz_page(s, items, lang, L):
    bravo = "Μπράβο!" if lang == "el" else "Bravo!"
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    t = html.escape(s["title"])
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{L["name"]} quiz · {t} · Masimera</title><meta name="robots" content="noindex">{seo(L["out"] + "quiz/" + fname(s) + ".html", "Can you beat my score? " + L["name"] + " quiz · Masimera", (f"A 2-minute {L['name']} quiz: {s['title']}. 7 words and 3 questions about today's story." if s.get("questions") else f"A 2-minute {L['name']} quiz on today's news: {s['title']}. 10 words, 4 choices each."), image=L["out"] + "og/" + s["date"] + ".png")}{FONTS}<style>{CSS}{QUIZ_CSS}{SHARE_CSS}{LVL_CSS}</style></head><body><div class="wrap">
{header(lang)}
<header><span class="eyebrow">{L["name"]} quiz · {fr_date(s["date"])}</span><h1>Quiz of the day</h1>
<p class="sub">{nq_txt(items)}{" + 1 audio bonus" if s.get("_bonus") else ""} from the lesson: <a href="../cours/{fname(s)}.html">{t}</a>{(" · level: " + LVL[s["_lv"]][1]) if s.get("_lv") else ""}</p>{pitch(L)}
<p class="chal" id="chal" hidden></p></header>
<div id="q">
<div class="qhead"><span id="n"></span><span id="pts">0 points</span></div>
<div class="bar"><i id="bar"></i></div>
<div class="ask"><span class="tag" id="tag">Choose the {L["name"]} word</span><span class="en" id="en"></span><span class="fr" id="fr"></span></div>
<div class="opts" id="opts"></div>
<div class="fb" id="fb" aria-live="polite"></div>
<div class="row" style="justify-content:center"><button class="play" id="next" type="button" hidden>Next →</button></div>
</div>
<div id="end" class="center" hidden>
<h2>Your score</h2><div class="score" id="sc"></div><p class="bonus" id="bon" hidden></p><p class="sub" id="msg"></p><div class="lvsug" id="lvs" hidden></div>
<p style="margin:14px 0 4px;color:var(--fg)">Think someone needs a challenge?<br>Just send them the link, no account needed!</p>
<div class="row"><button class="play" id="share" type="button">Send the challenge</button><button class="chip" id="again" type="button">Try again</button></div>
<section id="rev" style="text-align:left;margin-top:12px" hidden><h2>Words to review</h2><ul class="miss" id="miss"></ul></section>
{signup_box(L)}
<p class="row"><a href="../cours/{fname(s)}.html">← Back to the lesson</a> · <a href="../mots.html">All words</a></p>
</div>
{footer(lang)}
</div><script>var LVQ={json.dumps({"lv": s["_lv"], "f": {k: s["date"] + LVL[k][0] + ".html" for k in s["_levels"]}}) if s.get("_lv") else "null"},B={json.dumps(s.get("_bonus"), ensure_ascii=False).replace("</", "<\\/")},D={data},SPK={json.dumps(SPEAKER)},LANG={json.dumps(L["name"])},BRAVO={json.dumps(bravo)};{QUIZ_JS}</script></body></html>"""

def lesson_page(s, prev, nxt, lang, L, outdir, has_quiz=False):
    words, paras_html, plain = [], [], []
    frm = s.get("fr", {})
    for p in s["paragraphs"]:
        out, last = "", 0
        for m in RX.finditer(p):
            out += html.escape(p[last:m.start()])
            f = frm.get(m.group(1), "")
            words.append((m.group(1), m.group(2), f))
            gl = m.group(2) + (f" · {f}" if f else "")
            out += f'<span class="w">{html.escape(m.group(1))}</span><span class="g"> ({html.escape(gl)})</span>'
            last = m.end()
        out += html.escape(p[last:])
        en_p = (s.get("paragraphs_en") or [])[len(paras_html)] if len(s.get("paragraphs_en") or []) > len(paras_html) else ""
        if en_p:  # traduction anglaise de CE paragraphe, sous un petit bouton « Show English »
            paras_html.append(f'<div class="para"><p>{out}</p><p class="pen" lang="en" hidden>{html.escape(en_p)}</p>'
                              f'<button class="enp" type="button" aria-pressed="false">Show English</button></div>')
        else:
            paras_html.append(f"<p>{out}</p>")
        plain.append(RX.sub(r"\1", p))
    chunks = [s["title"] + "."] + plain
    gt = f"https://translate.google.com/?sl={lang}&tl=en&op=translate&text=" + __import__("urllib.parse").parse.quote("\n\n".join(chunks))
    mp3 = os.path.join(outdir, "audio", fname(s) + ".mp3")
    if os.path.exists(mp3):
        ver = __import__("hashlib").md5(open(mp3, "rb").read()).hexdigest()[:8]
        player = (f'<audio id="voice" controls preload="metadata" src="../audio/{fname(s)}.mp3?v={ver}"></audio>'
                  '<div class="row"><span class="label">Speed</span>'
                  '<button class="chip" data-rate="0.85" aria-pressed="false">0.85×</button>'
                  '<button class="chip" data-rate="1" aria-pressed="true">1×</button></div>')
    else:
        player = (f'<p class="note">The audio is on its way (a few minutes). Meanwhile: '
                  f'<a href="{html.escape(gt)}" target="_blank" rel="noopener">listen in Google Translate</a>.</p>')
    ex = s.get("examples", {})
    lem = s.get("lemma", {})
    def with_audio(p):
        p = list(p[:3]) + [""] * (3 - len(p[:3]))
        n = ex_audio_name(lang, p[0])
        f = os.path.join(outdir, "audio", "ex", n)
        if os.path.exists(f):
            ver = __import__("hashlib").md5(open(f, "rb").read()).hexdigest()[:8]
            p.append("../audio/ex/" + n + "?v=" + ver)
        return p
    def card(a, b, f="", pairs=None, lm=None, rev=False):
        pairs = [with_audio(p) for p in (pairs if pairs is not None else ex.get(a, [])) if len(p) >= 2]
        lm = lem.get(a, "") if lm is None else lm
        lm_html = f' <span class="lem">({html.escape(lm)})</span>' if lm else ""
        data = html.escape(json.dumps(pairs, ensure_ascii=False), quote=True)
        hint = f'<span class="hint">{len(pairs)} sentence{"s" if len(pairs) > 1 else ""} ↻</span>' if pairs else ""
        li_cls = ' class="isrev"' if rev else ""
        return (f'<li{li_cls}><button class="card" type="button" data-ex="{data}" data-gr="{html.escape(a)}" data-tr="{html.escape(b)}" data-fr="{html.escape(f)}" data-lem="{html.escape(lm)}"'
                f'{"" if pairs else " disabled"}><span class="gr">{html.escape(a)}{lm_html}</span><span class="fr">{html.escape(b)}</span>{f'<span class="fr2">{html.escape(f)}</span>' if f else ""}{hint}</button></li>')
    # Cards ("The N words"): only the key words that have example sentences. The other words of the
    # text keep their translation in the text but get no card (since 19/11: ~40 glossed, 24 key words).
    cards = [w for w in words if ex.get(w[0])] if ex else words
    vocab = "".join(card(a, b, f) for a, b, f in cards)
    review = s.get("_review") or []  # retouche 2 : 4 mots de révision, à la fin de la liste
    vocab += "".join(card(r["word"], r["en"], r["fr"], pairs=r["pairs"], lm=r["lem"], rev=True) for r in review)
    cards = cards + review
    nav = []
    if prev: nav.append(f'<a href="{prev["date"]}.html">← Previous</a>')
    nav.append('<a href="../index.html">All lessons</a>')
    nav.append('<a href="../mots.html">All words</a>')
    en_html = "".join(f"<p>{html.escape(p)}</p>" for p in s.get("paragraphs_en", []))
    if nxt: nav.append(f'<a href="{nxt["date"]}.html">Next →</a>')
    src = s.get("source")
    quiz_card = (f'<section class="qcard"><span class="k">Quiz of the day</span><span class="t">Ready to test yourself?</span>'
                 f'<span class="sub">{s["_qtxt"] if s.get("_qtxt") else "7 words and 3 questions about the text" if s.get("questions") else "10 words from this lesson"} · about 2 minutes</span><div class="row"><a class="play" id="quizLink" href="../quiz/{fname(s)}.html" onclick="try{{window.gtag&&gtag(&#39;event&#39;,&#39;quiz_start&#39;,{{quiz_type:&#39;lesson&#39;,transport_type:&#39;beacon&#39;}})}}catch(e){{}}">Start the quiz →</a></div></section>\n'
                 '<script>(function(){var c=parseInt(new URLSearchParams(location.search).get("challenge"),10);if(!(c>=0&&c<=10))return;'
                 'var a=document.getElementById("quizLink"),b=document.getElementById("chalTop");if(a)a.href+="?challenge="+c;'
                 'if(b){b.hidden=false;b.textContent="A friend scored "+c+"/10 on today\'s quiz. Read the lesson, then try to beat them!";}})();</script>\n')
    src_html = f'<p class="note">Source: <a href="{html.escape(src["url"])}" target="_blank" rel="noopener">{html.escape(src["name"])}</a></p>' if src else ""
    return f"""<!doctype html><html lang="en" translate="no" data-learn="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(s["title"])} · Easy {L["name"]} reading with audio · Masimera</title>{seo(L["out"] + "cours/" + fname(s) + ".html", s["title"] + " · Easy " + L["name"] + " with audio", (s.get("title_en") or s.get("title_fr","")) + ". A short story from " + L["place"] + " in simple " + L["name"] + ", with audio and " + str(len(words)) + " words translated into " + tr_langs(L) + ".", "article", image=L["out"] + "og/" + s["date"] + ".png")}{ld({
    "@type": ["Article", "LearningResource"], "headline": s["title"], "name": s["title"],
    "alternativeHeadline": s.get("title_en") or s.get("title_fr", ""),
    "description": (s.get("title_en") or s.get("title_fr","")) + ". A short story from " + L["place"] + " in simple " + L["name"] + ", with audio and " + str(len(words)) + " words translated into " + tr_langs(L) + ".",
    "url": BASE + L["out"] + "cours/" + fname(s) + ".html", "datePublished": s["date"], "inLanguage": lang,
    "learningResourceType": "Reading lesson with audio", "teaches": L["name"] + " vocabulary and reading",
    "educationalUse": "Language learning", "educationalLevel": (LVL[s["_lv"]][2] if s.get("_lv") else "B1") + " (CEFR), simple " + L["name"] + " for learners", "timeRequired": "PT15M",
    "isAccessibleForFree": True, "image": BASE + L["out"] + "og/" + s["date"] + ".png",
    "author": {"@id": BASE + "#org"}, "publisher": ORG,
    **({"isBasedOn": {"@type": "NewsArticle", "url": src["url"], "publisher": {"@type": "Organization", "name": src["name"]}}} if src else {})})}{FONTS}<style>{CSS}{SHARE_CSS}{QUIZ_CSS if has_quiz else ""}{LVL_CSS}</style></head><body><div class="wrap">
{header(lang)}
<nav class="lnav" aria-label="Lessons">{"".join(nav)}</nav>
{'<p id="chalTop" hidden style="background:var(--soft);border-radius:12px;padding:12px 14px;font-weight:600;margin:12px 0 0">' + '</p>' if has_quiz else ""}<p class="friend" id="friendTop" hidden><b>A friend shared this lesson with you.</b>Every morning, Masimera sends a short story in simple {L["name"]}, {news_or_history(L, " or from " + ("Greek history" if lang == "el" else L["place"] + "'s history"))}, with audio and the hard words translated. Free. <a href="#friendSignup">Get it every morning by email ↓</a></p>
<header class="lhead">{lvl_selector(s)}<span class="eyebrow">{fr_date(s["date"])}</span><h1>{html.escape(s["title"])}</h1><p class="sub">{html.escape(s.get("title_en") or s.get("title_fr",""))}</p></header>
<section class="player lplayer">
  {player}
</section>
<p class="dailylink" id="dailyLink" hidden><b>✉ I want to receive the daily {L["name"]} lesson</b><span>A short story in simple {L["name"]} every morning, with audio. Free.</span><br><a href="#friendSignup">Sign up — it's free</a></p>
<section><h2>The {len(cards)} words</h2>{'<p class="note" style="margin:-4px 0 10px">Tap a word to see example sentences in ' + L["name"] + ', with ' + tr_langs(L) + ' translations.</p>' if ex else ""}<ul class="vocab">{vocab}</ul></section>
<section><h2>The text</h2><div class="text hide" id="text" lang="{lang}">{"".join(paras_html)}</div></section>
<div class="row"><button class="chip" id="glossBtn" aria-pressed="false">Translations hidden</button></div>
{src_html}
{quiz_card if has_quiz else ""}
<section class="sharebox"><div><b>Know someone learning {L["name"]}?</b><span>Send them this lesson. It's free.</span></div><button class="sharetop" id="shareBtn" type="button" data-text="A short {L["name"]} lesson, with audio. Free, 15 minutes a day.">Share this lesson</button></section>
<div id="friendSignup" hidden>{signup_box(L)}</div>
<nav class="lnav" aria-label="Lessons">{"".join(nav)}</nav>
{footer(lang)}
</div><script>{JS}</script></body></html>"""

def index_page(lessons, lang, L):
    """Language home (/gr/, /it/): like the site home, for one language. Today's lesson card,
    the 3 previous lessons, a button that unfolds all the others (still in the HTML for search engines),
    how it works, and the sign-up form with this language already chosen."""
    def li(s):
        return (f'<li><a href="cours/{s["date"]}.html"><span class="d">{s["date"][8:10]}/{s["date"][5:7]}/{s["date"][:4]}</span>'
                f'<span><span class="t">{html.escape(s["title"])}</span><span class="f">{html.escape(s.get("title_en") or s.get("title_fr",""))}</span></span></a></li>')
    other_links = " · ".join(f'<a href="../{LANGS[o]["out"]}">{LANGS[o]["title"]}</a>' for o in L["others"])
    if lessons:
        s = lessons[0]
        quiz = f'<a href="quiz/{s["date"]}.html">Quiz of the day</a>' if s.get("quiz") else ""
        today = (f'<section><h2>Today\'s lesson</h2><div class="lang"><span class="k">{fr_date(s["date"])}</span>'
                 f'<span class="t">{html.escape(s["title"])}</span><span class="f">{html.escape(s.get("title_en") or s.get("title_fr", ""))}</span>'
                 f'<div class="row"><a class="play" href="cours/{s["date"]}.html">Today\'s lesson →</a>{quiz}</div></div></section>')
    else:
        today = '<section><h2>Today\'s lesson</h2><p class="note">The first lesson is coming soon.</p></section>'
    prev, rest = lessons[1:4], lessons[4:]
    more = (f'<ul class="list" id="more" hidden>{"".join(li(s) for s in rest)}</ul>'
            f'<p class="row"><button class="chip" id="moreBtn" type="button" aria-expanded="false">See all {len(lessons)} lessons</button></p>'
            '<script>document.getElementById("moreBtn").onclick=function(){var m=document.getElementById("more"),o=m.hidden;m.hidden=!o;'
            f'this.setAttribute("aria-expanded",o);this.textContent=o?"Show fewer lessons":"See all {len(lessons)} lessons"}};</script>') if rest else ""
    previous = f'<section><h2>Previous lessons</h2><ul class="list">{"".join(li(s) for s in prev)}</ul>{more}</section>' if prev else ""
    head = ""
    seo_links = (f' · <a href="{L["seo"]["words"]}">Most common {L["name"]} words</a> · <a href="{L["seo"]["verbs"]}">{L["name"]} verbs list</a>' if L.get("seo") else "")
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{L["title"]} · Easy {L["name"]} reading practice with daily stories and audio · Masimera</title>{seo(L["out"], L["title"] + " · Masimera", L["tagline"] + " All lessons, free.", image="og/" + L["out"].strip("/") + ".png")}{ld({
    "@type": "CollectionPage", "name": L["title"], "description": L["tagline"] + " All lessons, free.",
    "url": BASE + L["out"], "inLanguage": "en", "about": L["name"] + " language", "isAccessibleForFree": True,
    "publisher": ORG, "mainEntity": {"@type": "ItemList", "numberOfItems": len(lessons), "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "url": BASE + L["out"] + "cours/" + s["date"] + ".html", "name": s["title"]}
        for i, s in enumerate(lessons[:30])]}})}{FONTS}<style>{CSS}{HOME_CSS}</style></head><body><div class="wrap">
{header(lang)}
<header><a class="toplink" href="/method.html">The Masimera method</a><span class="eyebrow" lang="{lang}">{L["eyebrow"]}</span><h1>{L["title"]}</h1><p class="sub">{L["tagline"]}</p></header>
{today}
{previous}
<section><h2>How it works</h2><ol class="steps">
<li><b>1</b><div><strong>Read a real story</strong><span>News from {L["place"]} every day, rewritten in simple {L["name"]}, with the hardest words translated.</span></div></li>
<li><b>2</b><div><strong>Listen</strong><span>A natural {L["name"]} voice reads the text. Slow it down if you need to. Follow the text as you listen and tap the hardest words to see their translation.</span></div></li>
<li><b>3</b><div><strong>Learn 24 words</strong><span>Each word in {tr_langs(L)}, with short example sentences you can hear and read.</span></div></li>
<li><b>4</b><div><strong>Come back tomorrow</strong><span>A new lesson in your mailbox every morning. All the words you've met stay in <a href="mots.html">All words</a>.</span></div></li>
</ol></section>
<section class="join" id="join"><h2 style="margin:0">Get it every morning</h2>
<p>The lesson arrives in your inbox around 6:30 am (Paris time), with one button to open it.</p>
<form class="bsub" action="{FORM_ACTION}" method="POST">
{form_hidden(L["name"])}
<label class="small" for="em">Your email</label>
<input id="em" type="email" name="EMAIL" required placeholder="you@example.com" autocomplete="email">
{lang_boxes(L["name"], only=True)}
<button class="play" type="submit">Sign up</button>
<p class="small">Free. One email a day. Unsubscribe in one click from any email.</p>
</form></section>{SIGNUP_JS}
<p class="row"><a href="mots.html">All words ({"FR · EN · " + L["short"] if L["fr_tr"] else "EN · " + L["short"]})</a>{seo_links}{VS_LINK if L.get("seo") else ""} · {other_links}</p>
{footer(lang)}
</div></body></html>"""

ARTICLES = re.compile(r"^(?:l'|l’|d'|d’|le |la |les |un |une |des |du |de la |de l'|de l’|de |à |au |aux |se |s'|a |ont |est |sont |va |vont |va |s’)", re.I)

def fr_key(w):
    import unicodedata
    w = w.strip()
    for _ in range(2):
        w = ARTICLES.sub("", w)
    w = unicodedata.normalize("NFD", w.lower())
    return "".join(c for c in w if not unicodedata.combining(c)), w

GLOSS_CSS = """
.search{font:inherit;font-size:16px;width:100%;padding:10px 14px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--fg)}
.lex{width:100%;border-collapse:collapse}
.lex th{text-align:left;font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);padding:6px 8px 6px 0;border-bottom:1px solid var(--line)}
.lex td{padding:8px 8px 8px 0;border-bottom:1px solid var(--line);vertical-align:baseline}
.lex td:first-child{font-weight:500}.lex td:nth-child(2){color:var(--muted)}
.lex td:last-child a{font-family:var(--text);font-size:17px;font-weight:600;text-decoration:none}
.lex tr.letter td{border:0;padding:18px 0 4px;font-size:13px;font-weight:600;color:var(--accent)}
"""


WORDS_QUIZ_JS = r"""
(function(){
var LANG=document.body.dataset.lang, PAGE=location.href.split('?')[0].split('#')[0];
var $=function(x){return document.getElementById(x)};
function esc(t){var d=document.createElement('div');d.textContent=t;return d.innerHTML}
function sh(a){for(var i=a.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1));var t=a[i];a[i]=a[j];a[j]=t}return a}
var ALL=[].map.call(document.querySelectorAll('.vocab .card'),function(c){var ex=JSON.parse(c.dataset.ex||'[]');var e=ex[0]||null;
 return {fr:c.dataset.gr,en:c.dataset.fr,gr:c.dataset.tr.split(' · ')[0],v:c.dataset.v==='1',ex:e?e.slice(0,3):null,au:e&&e[3]?e[3]:''}});
var ch=parseInt(new URLSearchParams(location.search).get('challenge'),10); if(!(ch>=0&&ch<=10))ch=null;
if(ch!==null){$('wqTitle').textContent='A friend scored '+ch+'/10. Can you beat them?';$('wqStart').textContent='Accept the challenge →';}
var D=[],i=0,score=0,miss=[],AU=new Audio(),TAG0=$('tag').textContent;
var DF=(typeof DEFS!=='undefined'&&DEFS.length>=8)?DEFS:[],NODEF={'λέω':'μιλάω','μιλάω':'λέω','χρόνος':'χρονιά','χρονιά':'χρόνος'};
function pickSet(){var nd=DF.length?3:0,dset=sh(DF.slice()).slice(0,nd).map(function(d){return {d:1,gr:d.w,def:d.def,den:d.en,t:d.t}}),used={};
 dset.forEach(function(d){used[d.gr]=1});
 var pool=sh(ALL.slice()),seen={},out=[];for(var k=0;k<pool.length&&out.length<10-nd;k++){var w=pool[k];if(seen[w.gr]||used[w.gr])continue;seen[w.gr]=1;out.push(w)}
 var pos=sh([1,2,3,4,5,6,7,8,9]).slice(0,nd).sort(function(a,b){return a-b});pos.forEach(function(p,j){out.splice(p,0,dset[j])});return out}
function start(){D=pickSet();i=0;score=0;miss=[];$('wqIntro').hidden=true;$('wqEnd').hidden=true;$('wqQ').hidden=false;$('wqPts').textContent='0 points';show();$('wq').scrollIntoView({block:'start'})}
function show(){var it=D[i];$('wqN').textContent='Question '+(i+1)+' / 10';$('wqBar').style.width=(i*10)+'%';
 $('wqFb').innerHTML='';$('wqNext').hidden=true;var others;
 if(it.d){$('tag').textContent='Which word matches?';$('wqEn').textContent=it.def;$('wqEn').lang='el';$('wqFr').textContent='';
  others=sh(DF.filter(function(o){return o.t===it.t&&o.w!==it.gr&&NODEF[it.gr]!==o.w})).map(function(o){return o.w}).slice(0,3);}
 else{$('tag').textContent=TAG0;$('wqEn').textContent=it.fr;$('wqEn').removeAttribute('lang');$('wqFr').textContent=it.en;
 others=sh(ALL.filter(function(o){return o.v===it.v&&o.gr!==it.gr&&o.fr!==it.fr})).map(function(o){return o.gr}).filter(function(g,k,a){return a.indexOf(g)===k}).slice(0,3);}
 var o=sh([it.gr].concat(others));$('wqOpts').innerHTML='';
 o.forEach(function(w){var b=document.createElement('button');b.className='opt';b.type='button';b.textContent=w;b.onclick=function(){pick(b,w)};$('wqOpts').appendChild(b)})}
window.wqPlay=function(){var it=D[i];if(!it.au)return;AU.src=it.au;AU.currentTime=0;AU.play().catch(function(){})};
function pick(btn,w){var it=D[i],ok=w===it.gr;[].forEach.call($('wqOpts').children,function(b){b.disabled=true;if(b.textContent===it.gr)b.classList.add('ok')});
 if(ok)score++;else{btn.classList.add('ko');miss.push(it)}
 $('wqPts').textContent=score+(score===1?' point':' points');
 $('wqFb').innerHTML=(ok?'<strong>Correct!</strong>':'<strong>The answer: '+esc(it.gr)+'</strong>')+(it.d?'<div class="exe">'+esc(it.den)+'</div>':'')+(it.ex?'<div class="exg">'+esc(it.ex[0])+(it.au?'<button class="say" type="button" aria-label="Listen" onclick="wqPlay()">'+SPK+'</button>':'')+'</div><div class="exe">'+esc(it.ex[1])+(it.ex[2]?' · '+esc(it.ex[2]):'')+'</div>':'');
 $('wqNext').hidden=false;$('wqNext').textContent=i==9?'See my score':'Next →'}
$('wqNext').onclick=function(){AU.pause();i++;if(i<10)show();else end()};
function end(){try{window.gtag&&gtag('event','quiz_complete',{quiz_type:'words',score:score})}catch(_){}$('wqQ').hidden=true;$('wqEnd').hidden=false;$('wqBar').style.width='100%';$('wqSc').textContent=score+' / 10';
 var m=score==10?'Perfect!':score>=7?'Very good!':score>=4?'Not bad!':'Keep going: a little every day goes a long way.';
 if(ch!==null)m=score>ch?'You beat your friend ('+ch+'/10)!':score==ch?'Tie with your friend ('+ch+'/10)!':'Your friend wins this time ('+ch+'/10). Try again!';
 $('wqMsg').textContent=m;$('wqShare').textContent='Challenge a friend';
 $('wqRev').hidden=!miss.length;$('wqMiss').innerHTML=miss.map(function(x){return '<li><b>'+esc(x.gr)+'</b><span>'+(x.d?esc(x.def)+' · '+esc(x.den):esc(x.fr)+' · '+esc(x.en))+'</span></li>'}).join('')}
$('wqStart').onclick=function(){try{window.gtag&&gtag('event','quiz_start',{quiz_type:'words'})}catch(_){}start()};$('wqAgain').onclick=start;
$('wqShare').onclick=function(){var u=PAGE+'?challenge='+score+'&utm_source=friend&utm_medium=challenge&utm_campaign=words_quiz#wq',t='I got '+score+'/10 on the Masimera '+LANG+' challenge. Can you beat me?';
 msShare($('wqShare'),t,u)};
function msShare(b,t,u){var mob=/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent)||(navigator.maxTouchPoints>1&&/Mac/.test(navigator.platform));
 try{window.gtag&&gtag('event','share',{content_type:b.id==='shareBtn'?'lesson':b.id==='share'?'quiz_score':b.id==='wqShare'?'words_quiz':'other',method:navigator.share&&mob?'native':'copy',item_id:location.pathname})}catch(_){}
 if(navigator.share&&mob){navigator.share({text:t,url:u}).catch(function(){});return}
 var msg=t+' '+u,lab=b.dataset.lab||b.textContent;b.dataset.lab=lab;
 var ok=function(){b.textContent='Link copied ✓';setTimeout(function(){b.textContent=lab},2500)};
 if(navigator.clipboard)navigator.clipboard.writeText(msg).then(ok,function(){prompt('Copy this link:',u)});else prompt('Copy this link:',u)}
})();
"""

def words_quiz_html(L):
    return f"""<section class="qcard" id="wq">
<div id="wqIntro"><span class="k">{L["name"]} challenge</span><div class="t" id="wqTitle" style="margin:6px 0">Want to take the quiz?</div>
<p class="sub" style="margin:0 0 12px">10 random words from all the lessons. A new quiz every time.</p>
<div class="row"><button class="play" id="wqStart" type="button">Start the quiz →</button></div></div>
<div id="wqQ" hidden style="display:flex;flex-direction:column;gap:14px">
<div class="qhead"><span id="wqN"></span><span id="wqPts">0 points</span></div><div class="bar"><i id="wqBar"></i></div>
<div class="ask"><span class="tag" id="tag">Choose the {L["name"]} word</span><span class="en" id="wqEn"></span><span class="fr" id="wqFr" style="color:var(--muted)"></span></div>
<div class="opts" id="wqOpts"></div><div class="fb" id="wqFb" aria-live="polite"></div>
<div class="row" style="justify-content:center"><button class="play" id="wqNext" type="button" hidden>Next →</button></div></div>
<div id="wqEnd" class="center" hidden><h2>Your score</h2><div class="score" id="wqSc"></div><p class="sub" id="wqMsg"></p>
<div class="row" style="margin-top:10px"><button class="play" id="wqShare" type="button">Challenge a friend</button><button class="chip" id="wqAgain" type="button">New quiz</button></div>
<section id="wqRev" style="text-align:left;margin-top:14px" hidden><h2>Words to review</h2><ul class="miss" id="wqMiss"></ul></section>{signup_box(L)}</div>
</section>"""

def sort_key(w):
    import unicodedata
    w = unicodedata.normalize("NFD", w.lower())
    return "".join(c for c in w if not unicodedata.combining(c))

def gloss_page(lessons, lang, L):
    """One card per French word (French alphabetical order); a card lists every Greek/Italian word with that meaning."""
    outdir = os.path.join(ROOT, L["out"])
    vp = os.path.join(ROOT, L.get("verbs", ""))
    verbs = json.load(open(vp, encoding="utf-8")) if L.get("verbs") and os.path.exists(vp) else {}
    groups = {}
    for s in sorted(lessons, key=lambda s: s["date"]):
        fr = s.get("fr", {}); lem = s.get("lemma", {}); ex = s.get("examples", {})
        for p in s["paragraphs"]:
            for m in RX.finditer(p):
                w, en = m.group(1), m.group(2)
                if ex and not ex.get(w):  # only the key words (with example sentences) go to All words
                    continue
                f_all = fr.get(w, "").strip() or en
                vb = verbs.get(lem.get(w, ""))
                if vb:  # verbs: French infinitive, dictionary form, English infinitive
                    f_all, en = vb["fr"], vb["en"]
                lead = re.match(r"^\([^)]*\)\s*", f_all)
                lead = lead.group(0) if lead else ""
                terms = [t.strip() for t in re.split(r"\s*[,;/]\s*", f_all[len(lead):]) if t.strip()] or [f_all]
                for t in terms:
                    f = (lead + t) if lead else t
                    base = t.lstrip("\"«“ ")
                    skey, plain = fr_key(base)
                    key = (skey.replace("œ", "oe").replace("æ", "ae"), plain.lower())
                    g = groups.setdefault(key, dict(fr=f, words=[], en=[], ex=[], d=s["date"], v=bool(vb)))
                    label = lem[w] if vb else (f"{w} ({lem[w]})" if lem.get(w) else w)
                    if label not in g["words"]: g["words"].append(label)
                    for e_t in [x.strip() for x in en.split(",") if x.strip()]:
                        if e_t.lower() not in [y.lower() for y in g["en"]]: g["en"].append(e_t)
                    for e in ex.get(w, []):
                        if len(e) < 2 or any(x[0] == e[0] for x in g["ex"]): continue
                        e = list(e[:3]) + [""] * (3 - len(e[:3]))
                        n = ex_audio_name(lang, e[0]); fp = os.path.join(outdir, "audio", "ex", n)
                        if os.path.exists(fp):
                            e.append("audio/ex/" + n + "?v=" + hashlib.md5(open(fp, "rb").read()).hexdigest()[:8])
                        g["ex"].append(e)
    rows = sorted(groups.items(), key=lambda kv: kv[0])
    defs_json = "[]"
    dp = os.path.join(ROOT, "defs_" + lang + ".json")
    if lang == "el" and os.path.exists(dp):
        # Définitions grecques (quiz « All words ») : seulement les mots présents dans All words.
        lv = json.load(open(os.path.join(ROOT, "levels_el.json"), encoding="utf-8")) if os.path.exists(os.path.join(ROOT, "levels_el.json")) else {}
        have = set()
        for s in lessons:
            ex = s.get("examples", {}); lem = s.get("lemma", {})
            for p in s["paragraphs"]:
                for m in RX.finditer(p):
                    w = m.group(1)
                    if ex and not ex.get(w): continue
                    have.add(w); have.add(lem.get(w, "")); have.add((lv.get(w) or {}).get("base", ""))
        dd = json.load(open(dp, encoding="utf-8"))
        defs_json = json.dumps([dict(w=k, **v) for k, v in dd.items() if k in have], ensure_ascii=False).replace("</", "<\\/")
    out, cur = [], None
    for key, g in rows:
        ch = (key[0][:1] or "#").upper()
        if ch != cur:
            cur = ch; out.append(f'<li class="letter">{html.escape(ch)}</li>')
        g["ex"] = g["ex"][:6]
        gr, en, n = " · ".join(g["words"]), ", ".join(g["en"]), len(g["ex"])
        hint = f'<span class="hint">{n} sentence{"s" if n > 1 else ""} ↻</span>' if n else ""
        data = html.escape(json.dumps(g["ex"][:6], ensure_ascii=False), quote=True)
        srch = html.escape(" ".join([g["fr"], gr, en, key[0]]).lower(), quote=True)
        out.append(f'<li data-s="{srch}"><button class="card" type="button" data-ex="{data}" data-gr="{html.escape(g["fr"])}" data-tr="{html.escape(gr)}" data-fr="{html.escape(en)}" data-lem="" data-v="{1 if g["v"] else 0}"'
                   f'{"" if n else " disabled"}><span class="gr">{html.escape(g["fr"])}</span><span class="fr">{html.escape(gr)}</span><span class="fr2">{html.escape(en)}</span>{hint}</button>'
                   f'<a class="from" href="cours/{g["d"]}.html">lesson of {g["d"][8:10]}/{g["d"][5:7]}</a></li>')
    js = """(function(){var q=document.getElementById('q');q.addEventListener('input',function(){var v=q.value.trim().toLowerCase();
document.querySelectorAll('.vocab li[data-s]').forEach(function(r){r.hidden=v&&r.dataset.s.indexOf(v)<0;});
document.querySelectorAll('.vocab li.letter').forEach(function(r){r.hidden=!!v;});});})();"""
    seo_links = (f' · <a href="{L["seo"]["words"]}">Most common {L["name"]} words</a> · <a href="{L["seo"]["verbs"]}">{L["name"]} verbs list</a>' if L.get("seo") else "")
    extra = (".vocab li.letter{grid-column:1/-1;border:0;padding:18px 0 2px;font-size:15px;font-weight:600;color:var(--accent)}"
             ".vocab .from{display:block;font-size:12px;color:var(--muted);padding:0 0 8px}.vocab li[hidden]{display:none}"
             ".lexc .card>.gr{font-family:var(--ui);color:var(--gloss)}.lexc .card>.fr{font-family:var(--text);font-size:17px;font-weight:600;color:var(--fg)}"
             ".lexc .card>.fr2{color:var(--muted)}")
    return f"""<!doctype html><html lang="en" translate="no" data-learn="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{L["name"]} vocabulary list with {tr_langs(L)} · Masimera</title>{seo(L["out"] + "mots.html", L["name"] + " vocabulary · Masimera", "All the " + L["name"] + " words from the Masimera daily lessons, translated into " + tr_langs(L) + ", with example sentences and audio.", image="og/" + L["out"].strip("/") + ".png")}{ld({
    "@type": "DefinedTermSet", "name": L["name"] + " vocabulary from the Masimera lessons",
    "description": "All the " + L["name"] + " words from the Masimera daily lessons, translated into " + tr_langs(L) + ", with example sentences and audio.",
    "url": BASE + L["out"] + "mots.html", "inLanguage": [lang, "en", "fr"], "isAccessibleForFree": True, "publisher": ORG})}{FONTS}<style>{CSS}{GLOSS_CSS}{QUIZ_CSS}{SHARE_CSS}{extra}</style></head><body data-lang="{L["name"]}"><div class="wrap">
{header(lang)}
<header><span class="eyebrow">{L["col"]}</span><h1>All words</h1><p class="sub">All the words from the lessons. Tap a word to see and hear example sentences.</p>{pitch(L)}</header>
{words_quiz_html(L)}
<input class="search" id="q" type="search" placeholder="Search ({"French, English" if L["fr_tr"] else "English"} or {L["name"]})…" autocomplete="off">
<ul class="vocab lexc">{"".join(out)}</ul>
<nav class="row"><a href="index.html">All lessons</a>{seo_links} · <a href="../index.html">Home</a></nav>
{footer(lang)}
</div><script>{js}</script><script>var SPK={json.dumps(SPEAKER)},DEFS={defs_json};{WORDS_QUIZ_JS}</script><script>{JS}</script></body></html>"""

SEO_CSS = """
.wl{list-style:none;margin:0;padding:0}
.wl li{border-bottom:1px solid var(--line);padding:10px 0;display:flex;flex-direction:column;gap:3px}
.wl .h{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px}
.wl .gr{font-family:var(--text);font-size:21px;font-weight:600}
.wl .en{font-weight:600}.wl .fr{color:var(--muted)}
.wl .lv{font-size:11px;font-weight:600;letter-spacing:.06em;color:var(--gloss);margin-left:auto}
.wl .ex{font-family:var(--text);font-size:17px;display:flex;align-items:center;flex-wrap:wrap;gap:2px}
.wl .ex .say{width:28px;height:28px;margin-left:4px}.wl .ex .say svg{width:15px;height:15px}
.wl .exe{font-size:14px;color:var(--muted)}
.wl .from{font-size:12px;color:var(--muted)}
.intro p{margin:0 0 10px}.intro p:last-child{margin:0}
.toc{display:flex;flex-wrap:wrap;gap:8px}.toc a{text-decoration:none}
.faq dl{margin:0}.faq dt{font-weight:600;margin-top:12px}.faq dt:first-child{margin-top:0}.faq dd{margin:2px 0 0}
"""
SEO_JS = ("(function(){var A=new Audio();document.addEventListener('click',function(e){var b=e.target.closest('.say');"
          "if(!b||!b.dataset.au)return;A.pause();A.src=b.dataset.au;A.currentTime=0;A.play().catch(function(){})})})();")
LEVEL_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2", "C2+"]

def seo_entries(lessons, lang, L):
    """Key words of all lessons (one entry per word met), with level (KELLY list), translations, examples and audio."""
    outdir = os.path.join(ROOT, L["out"])
    vp = os.path.join(ROOT, L.get("verbs", "")); lp = os.path.join(ROOT, "levels_" + lang + ".json")
    verbs = json.load(open(vp, encoding="utf-8")) if L.get("verbs") and os.path.exists(vp) else {}
    levels = json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}
    def audio(text):
        n = ex_audio_name(lang, text); fp = os.path.join(outdir, "audio", "ex", n)
        return ("audio/ex/" + n + "?v=" + hashlib.md5(open(fp, "rb").read()).hexdigest()[:8]) if os.path.exists(fp) else ""
    out = []
    for s in sorted(lessons, key=lambda s: s["date"]):
        ex = s.get("examples", {}); lem = s.get("lemma", {}); fr = s.get("fr", {})
        for p in s["paragraphs"]:
            for m in RX.finditer(p):
                w, en = m.group(1), m.group(2)
                if not ex.get(w): continue          # only the key words
                lv = levels.get(w, {})
                vb = verbs.get(lem.get(w, ""))
                e = [list(x[:3]) + [""] * (3 - len(x[:3])) for x in ex[w] if len(x) >= 2]
                out.append(dict(form=w, base=lv.get("base") or w, level=lv.get("level") or "C2+", en=en, fr=fr.get(w, ""),
                                lemma=lem.get(w, "") if vb else "", ven=vb["en"] if vb else "", vfr=vb["fr"] if vb else "",
                                ex=[x + [audio(x[0])] for x in e[:2]], d=s["date"]))
    return out

def seo_item(head, en, fr, lv, exs, d):
    say = lambda a: (f'<button class="say" type="button" data-au="{html.escape(a, quote=True)}" aria-label="Listen">{SPEAKER}</button>' if a else "")
    exh = "".join(f'<div class="ex"><span>{html.escape(x[0])}</span>{say(x[3])}</div><div class="exe">{html.escape(x[1])}</div>' for x in exs)
    return (f'<li><div class="h"><span class="gr">{html.escape(head)}</span><span class="en">{html.escape(en)}</span>'
            f'<span class="fr" lang="fr">{html.escape(fr)}</span><span class="lv">{lv}</span></div>{exh}'
            f'<a class="from" href="cours/{d}.html">Read it in a story: lesson of {d[8:10]}/{d[5:7]}/{d[:4]} →</a></li>')

def seo_page(L, lang, path, title, h1, sub, desc, intro, toc, body, faq, terms, other):
    faq_html = "".join(f"<dt>{html.escape(q)}</dt><dd>{a}</dd>" for q, a in faq)
    strip = lambda t: re.sub(r"<[^>]+>", "", t)
    return f"""<!doctype html><html lang="en" translate="no" data-learn="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>{seo(L["out"] + path, h1 + " · Masimera", desc, image="og/" + L["out"].strip("/") + ".png")}{ld({
    "@type": "DefinedTermSet", "name": h1, "description": desc, "url": BASE + L["out"] + path, "inLanguage": [lang, "en", "fr"],
    "isAccessibleForFree": True, "publisher": ORG,
    "hasDefinedTerm": [{"@type": "DefinedTerm", "name": n, "description": dsc} for n, dsc in terms[:150]]})}{ld({
    "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip(a)}} for q, a in faq]})}{FONTS}<style>{CSS}{QUIZ_CSS}{SHARE_CSS}{SEO_CSS}</style></head><body><div class="wrap">
{header(lang)}
<header><span class="eyebrow" lang="{lang}">{L["col"]}</span><h1>{html.escape(h1)}</h1><p class="sub">{sub}</p>
<div class="dailylink"><b>✉ Learn them in a story, every morning</b><span>A short story in simple {L["name"]} from today's news, with audio. Free.</span><br><a href="#signup">Sign up — it's free</a></div></header>
<section class="intro">{intro}</section>
{toc}
{body}
<section class="faq"><h2>Questions</h2><dl>{faq_html}</dl></section>
<div id="signup">{signup_box(L)}</div>
<nav class="row"><a href="index.html">All lessons</a> · <a href="mots.html">All words</a> · {other} · <a href="../index.html">Home</a></nav>
{footer(lang)}
</div><script>{SEO_JS}</script></body></html>"""

def common_words_page(entries, lang, L):
    """« The most common Greek words »: key words of levels A1, A2 and B1 (KELLY list), most used first."""
    seen, count = {}, {}
    for e in entries:
        k = e["lemma"] or e["base"]
        count.setdefault(k, set()).add(e["d"])
        if k not in seen: seen[k] = e
    groups = {lv: [] for lv in ("A1", "A2", "B1")}
    for k, e in seen.items():
        if e["level"] in groups: groups[e["level"]].append((k, e))
    n = sum(len(g) for g in groups.values()); name = L["name"]
    secs, terms = [], []
    labels = {"A1": "Level A1 · the basics", "A2": "Level A2 · everyday life", "B1": "Level B1 · getting fluent"}
    for lv, g in groups.items():
        g.sort(key=lambda kv: (-len(count[kv[0]]), sort_key(kv[0])))
        items = []
        for k, e in g:
            head = e["lemma"] or e["form"]
            en = e["ven"] or e["en"]; fr = e["vfr"] or e["fr"]
            exs = ([x for x in e["ex"] if e["lemma"] and e["lemma"] in x[0]][:1] or e["ex"][:1])  # verbe : la phrase au présent
            items.append(seo_item(head, en, fr, lv, exs, e["d"])); terms.append((head, en))
        secs.append(f'<section id="{lv.lower()}"><h2>{labels[lv]} — {len(g)} words</h2><ul class="wl">{"".join(items)}</ul></section>')
    toc = '<nav class="toc">' + "".join(f'<a class="chip" href="#{lv.lower()}">{lv} · {len(g)} words</a>' for lv, g in groups.items()) + "</nav>"
    intro = (f"<p>Here are <b>{n} of the most common {name} words</b>, from level A1 to B1, sorted by level and by how often they come up. "
             f"Each word has its English and French translation, an example sentence you can listen to, and a link to the short story where it appears.</p>"
             f"<p>The levels come from the <b>KELLY list</b>, a list of the most frequent {name} words graded for learners (A1 = the very first words to learn). "
             f"Verbs are given in their dictionary form, nouns and adjectives as they appear in the story. "
             f"The list grows every day: each new Masimera lesson adds its words.</p>")
    faq = [(f"How many {name} words do you need?",
            "About 3,000 words cover around 96% of everyday conversation, roughly level B1 (Nation 2006). "
            "The A1 and A2 words on this page are the ones you will meet most often. <a href=\"/method.html\">More on the method</a>."),
           ("Where does this list come from?",
            f"Every word was met in a Masimera lesson: a short story from {L['place']}'s news or history, rewritten in simple {name}. "
            "The level of each word (A1, A2, B1) comes from the KELLY list of frequent words."),
           ("What is the best way to learn these words?",
            "In context, a little every day: read a short story, listen to it, then review the words with example sentences. "
            "That is what a Masimera lesson does, in about 15 minutes.")]
    other = f'<a href="{L["seo"]["verbs"]}">{name} verbs list</a>'
    return seo_page(L, lang, L["seo"]["words"], f"Most common {name} words (A1–B1) with audio and examples · Masimera",
                    f"The most common {name} words",
                    f"{n} everyday {name} words from level A1 to B1, with English and French, example sentences and audio.",
                    f"The {n} most common {name} words from level A1 to B1, each with its English and French translation, an example sentence with audio, and the short story where it appears. Free.",
                    intro, toc, "".join(secs), faq, terms, other)

def verbs_page(entries, lang, L):
    """« Greek verbs list »: every verb met in the lessons, dictionary form, English, French, a present-tense example with audio."""
    seen, count = {}, {}
    for e in entries:
        if not e["lemma"]: continue
        k = e["lemma"]; count.setdefault(k, set()).add(e["d"])
        if k not in seen: seen[k] = dict(e)
        if LEVEL_ORDER.index(e["level"]) < LEVEL_ORDER.index(seen[k]["level"]): seen[k]["level"] = e["level"]
    rows = sorted(seen.items(), key=lambda kv: (LEVEL_ORDER.index(kv[1]["level"]), -len(count[kv[0]]), sort_key(kv[0])))
    name = L["name"]; n = len(rows); items, terms = [], []
    for k, e in rows:
        ex = [x for x in e["ex"] if k in x[0]][:1] or e["ex"][:1]   # the present-tense sentence when there is one
        lv = "" if e["level"] == "C2+" else e["level"]
        items.append(seo_item(k, e["ven"], e["vfr"], lv, ex, e["d"])); terms.append((k, e["ven"]))
    intro = (f"<p>Here are <b>{n} common {name} verbs</b>, the most useful first. For each verb: its dictionary form, "
             f"its meaning in English and French, an example sentence in the present tense that you can listen to, and the short story where it appears.</p>"
             + ("<p>Modern Greek has no infinitive: dictionaries list verbs in the first person singular of the present, "
                "so <b>ετοιμάζω</b> means “I prepare” and is translated “to prepare”.</p>" if lang == "el" else "")
             + "<p>The list grows every day: each new Masimera lesson adds its verbs.</p>")
    faq = ([("Why are Greek verbs listed with -ω?",
             "Modern Greek has no infinitive. Dictionaries give the first person singular of the present tense: "
             "τρέχω (I run) is the form you look up for “to run”."),
            ("How do you make the future in Greek?",
             "Put θα before the verb: θα πάω (I will go), θα δούμε (we will see).")] if lang == "el" else []) + [
           ("Where do the example sentences come from?",
            f"They were written for the Masimera lessons: short, everyday sentences in simple {name}, each read aloud by a natural voice.")]
    other = f'<a href="{L["seo"]["words"]}">Most common {name} words</a>'
    return seo_page(L, lang, L["seo"]["verbs"], f"{name} verbs list: {n} common verbs with examples and audio · Masimera",
                    f"{name} verbs list",
                    f"{n} common {name} verbs with English and French, example sentences and audio.",
                    f"{n} common {name} verbs with their dictionary form, English and French meaning, a present-tense example sentence with audio, and the story where they appear. Free.",
                    intro, "", f'<section><h2>{n} verbs</h2><ul class="wl">{"".join(items)}</ul></section>', faq, terms, other)

def challenge_page(s, L):
    """Lien envoyé par « Send this quiz to a friend » : seulement un aperçu de partage « A friend challenges your Greek! »,
    puis renvoi immédiat vers le cours en gardant ?challenge=N."""
    d = s["date"]
    lesson = "../cours/" + fname(s) + ".html"
    title = "A friend challenges your " + L["name"] + "!"
    desc = "Read today's lesson (" + (s.get("title_en") or s.get("title_fr", "")) + "), take the 2-minute quiz and try to beat their score."
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><meta name="google" content="notranslate">
<title>{html.escape(title)} · Masimera</title>{seo(L["out"] + "defi/" + fname(s) + ".html", title, desc, "website", image=L["out"] + "og/defi-" + d + ".png")}
<script>location.replace('{lesson}' + location.search + location.hash);</script>
<noscript><meta http-equiv="refresh" content="0; url={lesson}"></noscript>
</head><body style="font-family:'Times New Roman',serif;padding:24px"><p><a href="{lesson}">{html.escape(s["title"])}</a></p></body></html>"""


def feed_xml(lessons, L, outdir):
    """RSS feed of the latest lessons (read by Brevo to send the daily email)."""
    import email.utils, datetime
    e = lambda t: html.escape(t or "", quote=True)
    items = []
    for s in lessons[:10]:
        url = f'{BASE}{L["out"]}cours/{s["date"]}.html?utm_source=newsletter&utm_medium=email&utm_campaign=daily_lesson'
        d = datetime.datetime.strptime(s["date"], "%Y-%m-%d").replace(hour=5, minute=15, tzinfo=datetime.timezone.utc)
        en = s.get("title_en") or s.get("title_fr", "")
        img = os.path.join(outdir, "og", s["date"] + ".png")
        enc = (f'<enclosure url="{BASE}{L["out"]}og/{s["date"]}.png" length="{os.path.getsize(img)}" type="image/png"/>'
               if os.path.exists(img) else "")
        items.append(f'<item><title>{e(s["title"])}</title><link>{e(url)}</link>'
                     f'<guid isPermaLink="false">masimera-{L["out"].strip("/")}-{s["date"]}</guid>'
                     f'<pubDate>{email.utils.format_datetime(d)}</pubDate>'
                     f'<description>{e(en)}</description>{enc}</item>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
            f'<title>Masimera · {e(L["title"])}</title><link>{BASE}{L["out"]}</link>'
            f'<description>{e(L["tagline"])}</description><language>en</language>'
            + "".join(items) + "</channel></rss>\n")


def build(lang, L):
    path = os.path.join(ROOT, L["file"])
    lessons = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    lessons.sort(key=lambda s: s["date"], reverse=True)
    outdir = os.path.join(ROOT, L["out"])
    os.makedirs(os.path.join(outdir, "cours"), exist_ok=True)
    os.makedirs(os.path.join(outdir, "quiz"), exist_ok=True)
    os.makedirs(os.path.join(outdir, "defi"), exist_ok=True)
    all_lemmas = sorted({v for x in lessons for v in x.get("lemma", {}).values()})
    if og:  # share images: one per lesson (also used by its quiz) + one for /gr/, /it/ and All words
        for s in lessons:
            og.lesson_image(s["title"], s.get("title_en") or s.get("title_fr", ""), L["title"] + " · masimera.com",
                            os.path.join(outdir, "og", s["date"] + ".png"))
            if s.get("examples"):  # image du défi envoyé à un ami (page defi/DATE.html)
                og.challenge_image("A friend challenges your " + L["name"] + "!", s["title"], s.get("title_en") or s.get("title_fr", ""),
                                   "Can you beat their score? · masimera.com", os.path.join(outdir, "og", "defi-" + s["date"] + ".png"))
        og.page_image(L["title"], L["eyebrow"], L["tagline"], "masimera.com/" + L["out"].strip("/"),
                      os.path.join(ROOT, "og", L["out"].strip("/") + ".png"))
    vp = os.path.join(ROOT, L.get("verbs", ""))
    verbs = json.load(open(vp, encoding="utf-8")) if L.get("verbs") and os.path.exists(vp) else {}
    for i, s in enumerate(lessons):
        s["_review"] = pick_review(i, lessons); s["_verbs"] = verbs
    for i, s0 in enumerate(lessons):
        prev = lessons[i + 1] if i + 1 < len(lessons) else None
        nxt = lessons[i - 1] if i > 0 else None
        for s in level_lessons(s0):  # le cours, puis ses niveaux 1 et 3 s'il en a
            items = quiz_items(s, lang, outdir, all_lemmas)
            s["_bonus"] = None if s.get("_lv") else bonus_item(s, lang, outdir)
            if s.get("_lv") and items:
                s["_qtxt"] = nq_txt(items)
            if items:
                open(os.path.join(outdir, "quiz", fname(s) + ".html"), "w", encoding="utf-8").write(quiz_page(s, items, lang, L))
                open(os.path.join(outdir, "defi", fname(s) + ".html"), "w", encoding="utf-8").write(challenge_page(s, L))
            open(os.path.join(outdir, "cours", fname(s) + ".html"), "w", encoding="utf-8").write(lesson_page(s, prev, nxt, lang, L, outdir, bool(items)))
    open(os.path.join(outdir, "index.html"), "w", encoding="utf-8").write(index_page(lessons, lang, L))
    open(os.path.join(outdir, "mots.html"), "w", encoding="utf-8").write(gloss_page(lessons, lang, L))
    open(os.path.join(outdir, "feed.xml"), "w", encoding="utf-8").write(feed_xml(lessons, L, outdir))
    if L.get("seo"):  # pages fixes pour les recherches (mots courants, verbes)
        ent = seo_entries(lessons, lang, L)
        open(os.path.join(outdir, L["seo"]["words"]), "w", encoding="utf-8").write(common_words_page(ent, lang, L))
        open(os.path.join(outdir, L["seo"]["verbs"]), "w", encoding="utf-8").write(verbs_page(ent, lang, L))
    print(f"{lang}: built {len(lessons)} lesson(s)")

def moved(target):
    """Page left at an old address after a folder rename: sends the visitor at once to the new address,
    keeping ?query (challenge links) and #hash; an instant refresh + canonical, which search engines treat as a permanent move."""
    t = html.escape(target, quote=True)
    return (f'<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8">'
            f'<script>location.replace({json.dumps(target)} + location.search + location.hash)</script>'
            f'<meta http-equiv="refresh" content="0; url={t}"><link rel="canonical" href="{t}">'
            f'<title>Moved · Masimera</title></head><body><p><a href="{t}">This page has moved: click here</a></p></body></html>')

def redirect(target):
    t = html.escape(target, quote=True)
    return (f'<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={t}">'
            f'<meta name="robots" content="noindex"><link rel="canonical" href="{t}"><title>Redirecting</title></head><body><p><a href="{t}">This lesson has moved: click here</a></p>'
            f'<script>location.replace({json.dumps(target)} + location.hash)</script></body></html>')

# Formulaire d'inscription : formulaire Brevo « Masimera sign-up » (double confirmation par e-mail).
# Les inscrits arrivent directement dans les listes Brevo « Masimera - Greek » (id 4), « Masimera - Italian » (id 3) et « Masimera - French » (id 8).
FORM_ACTION = ("https://33b37a50.sibforms.com/serve/MUIFAO2c8dv0jOnLkL3-on-MvbpextsCIbJxKcY7yEgOdEohVtWHrneQlkNn59KnOsyUvWNvNcuY_4sNz2nTneG4JnSZastrHhWI84RQfBJ3u5C8YkWEPlzSM0A34pX0ik2oPdRg93dYbSjlVcCLtfUT3CUBtDGQx_A_2ux6P39s7y6YMngTzu8SqIPAnjvGv01NnZdwKp6AumZG8Q==")
BREVO_LISTS = {"Greek": ["4"], "Italian": ["3"], "Greek and Italian": ["4", "3"]}
# Français (15/12) : liste Brevo « Masimera - French », id à remplir quand l'utilisateur l'aura créée
# (et ajoutée au formulaire Brevo). Tant que FR_LIST est vide, la case « French » n'est pas proposée.
FR_LIST = "8"
if FR_LIST:
    BREVO_LISTS["French"] = [FR_LIST]
# Espagnol (17/12) : liste Brevo « Masimera - Spanish » (id 9).
ES_LIST = "9"
if ES_LIST:
    BREVO_LISTS["Spanish"] = [ES_LIST]

def lang_boxes(checked, only=False):
    """Cases à cocher des langues du formulaire (une ou plusieurs), la langue de la page cochée.
    only=True (pages d'une langue) : seulement la langue de la page, cochée et invisible."""
    if only:
        return f'<input type="checkbox" name="lg" value="{checked}" checked hidden>'
    return ('<fieldset class="lgs"><legend class="small">Language</legend>' + "".join(
        f'<label><input type="checkbox" name="lg" value="{n}"{" checked" if n == checked else ""}> {n}</label>'
        for n in LANG_NAMES if n in BREVO_LISTS) + '</fieldset>')

def form_hidden(default):
    """Champs cachés du formulaire Brevo. Sans JavaScript, l'inscription va dans la liste de la page ;
    avec JavaScript (cas normal), SIGNUP_JS envoie la ou les listes choisies dans le menu."""
    lists = "".join(f'<input type="hidden" name="lists_28[]" value="{i}">' for i in BREVO_LISTS.get(default, ["4"]))
    return ('<input type="text" name="email_address_check" value="" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">'
            '<input type="hidden" name="locale" value="en"><input type="hidden" name="html_type" value="simple">' + lists)

SIGNUP_JS = ("<script>(function(){var L=" + json.dumps(BREVO_LISTS) + ";"
  "document.querySelectorAll('form.bsub').forEach(function(f){f.addEventListener('submit',function(e){e.preventDefault();"
  "var b=f.querySelector('button'),d=new URLSearchParams(),ids=[];"
  "f.querySelectorAll('input[name=lg]:checked').forEach(function(c){(L[c.value]||[]).forEach(function(x){if(ids.indexOf(x)<0)ids.push(x)})});"
  "if(!ids.length){var fs=f.querySelector('.lgs');if(fs){fs.classList.add('need');fs.querySelector('legend').textContent='Choose at least one language'}return}"
  "d.append('EMAIL',f.querySelector('input[name=EMAIL]').value.trim());"
  "ids.forEach(function(x){d.append('lists_28[]',x)});"
  "d.append('email_address_check','');d.append('locale','en');d.append('html_type','simple');"
  "b.disabled=true;b.textContent='Sending…';"
  "fetch(f.action,{method:'POST',mode:'no-cors',body:d}).then(function(){"
  "try{gtag('event','sign_up',{method:'brevo',transport_type:'beacon'})}catch(_){}setTimeout(function(){location.href='/confirm.html'},150)})"
  ".catch(function(){b.disabled=false;b.textContent='Sign up';f.submit()})})})})();</script>")

HOME_CSS = """
.brand{font-family:var(--text);font-weight:600;font-size:clamp(40px,12vw,64px);line-height:1;margin:6px 0 4px;letter-spacing:-.01em}
.meaning{font-family:var(--text);font-style:italic;color:var(--muted);margin:0}
.lead{font-size:18px;line-height:1.55;margin:0;text-wrap:pretty}
.langs{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
@media (max-width:560px){.langs{grid-template-columns:1fr}}
.lang{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:13px;display:flex;flex-direction:column;gap:7px;text-align:center;align-items:center}
.lang .k{font-size:11px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--accent)}
.lang .t{font-family:var(--text);font-size:17px;font-weight:600;line-height:1.25}
.lang .f{color:var(--muted);font-size:13px;margin-top:-3px}
.lang .row{margin-top:auto;padding-top:6px;gap:6px;justify-content:center}
.lang .play{font-size:14px;padding:8px 13px}
.lang .row a:not(.play){font-size:13px}
.steps{list-style:none;margin:0;padding:0;display:grid;gap:12px}
.steps li{display:grid;grid-template-columns:28px 1fr;gap:10px;align-items:baseline}
.steps b{font-family:var(--text);font-size:18px;color:var(--accent)}
.steps strong{display:block}.steps span{color:var(--muted);font-size:14px}
.join{background:var(--soft);border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:10px}
.join p{margin:0}
.join form{display:flex;flex-direction:column;gap:10px}
.join input[type=email],.join select{font:inherit;font-size:16px;padding:10px 14px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--fg);width:100%}
.join .hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.join button.play{align-self:flex-start}
.join .small{font-size:13px;color:var(--muted)}
"""

HOME_FAQ = [
    ("Is Masimera free?", "Yes. The lessons, the audio, the quizzes and the daily email are all free."),
    ("What level do I need?", "The stories are written in very simple Greek or Italian, around level B1 for reading. "
     "If you can read the alphabet and know some basic words (A1–A2), you can start: the hard words are translated into English and French."),
    ("How long does a lesson take?", "About 15 minutes: read the story, listen to it, then review the key words and take the short quiz."),
    ("Is there an app?", "There is nothing to install. The lessons work in the browser of your phone or computer, and you can get each new lesson by email every morning."),
    ("How is Masimera different from Duolingo?", "Duolingo teaches the basics with game-like exercises. Masimera gives you one real story a day, "
     "from today's news or from history, to practise reading and listening. Many learners use both. "
     '<a href="/gr/masimera-vs-duolingo.html">Masimera vs Duolingo for Greek</a>.'),
    ("Where do the stories come from?", "From Greek and Italian news sites and from the history of each country. Each story is rewritten in simple language, "
     "and the original article is linked under the lesson."),
]
VS_LINK = ' · <a href="masimera-vs-duolingo.html">Masimera vs Duolingo</a>'

def faq_html(items):
    return "".join(f"<dt>{html.escape(q)}</dt><dd>{a}</dd>" for q, a in items)

def faq_ld(items):
    return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in items]}

def home_page():
    cards = []
    for lang, L in LANGS.items():
        path = os.path.join(ROOT, L["file"])
        lessons = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
        lessons.sort(key=lambda s: s["date"], reverse=True)
        lang_name = L["name"]
        if lessons:
            s = lessons[0]
            body = (f'<span class="t">{html.escape(s["title"])}</span>'
                    f'<span class="f">{html.escape(s.get("title_en") or s.get("title_fr", ""))}</span>'
                    f'<div class="row"><a class="play" href="{L["out"]}cours/{s["date"]}.html">Today\'s lesson →</a>'
                    f'<a href="{L["out"]}index.html">All {len(lessons)} lesson{"s" if len(lessons) > 1 else ""}</a></div>')
        else:
            body = '<span class="f">The first lesson is coming soon.</span>'
        cards.append(f'<div class="lang"><span class="k">{lang_name} · {L["eyebrow"]}</span>{body}</div>')
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Masimera · Learn Greek, Italian, French or Spanish with short daily stories and audio</title>
{seo("", "Masimera · 15 minutes a day to learn Greek, Italian, French or Spanish", "Every morning, a short story from the local news or from history, in simple Greek, Italian, French or Spanish, with the hard words translated and audio. 15 minutes a day, free.")}
{ld({"@graph": [
    ORG,
    {"@type": "WebSite", "@id": BASE + "#site", "name": "Masimera", "url": BASE, "description": SITE_DESC,
     "inLanguage": "en", "publisher": {"@id": BASE + "#org"}},
    {"@type": "Course", "name": "Greek of the day", "url": BASE + LANGS["el"]["out"], "description": "A free daily Greek lesson: a short story from Greece, from the local news or from history, in simple Greek, with audio and the key words translated into English and French.",
     "inLanguage": "el", "isAccessibleForFree": True, "provider": {"@id": BASE + "#org"},
     "offers": {"@type": "Offer", "price": 0, "priceCurrency": "EUR", "category": "Free"},
     "hasCourseInstance": {"@type": "CourseInstance", "courseMode": "Online", "courseSchedule": {"@type": "Schedule", "repeatFrequency": "P1D"}}},
    {"@type": "Course", "name": "Italian of the day", "url": BASE + "it/", "description": "A free daily Italian lesson: a short story from Italy, from the local news or from history, in simple Italian, with audio and the key words translated into English and French.",
     "inLanguage": "it", "isAccessibleForFree": True, "provider": {"@id": BASE + "#org"},
     "offers": {"@type": "Offer", "price": 0, "priceCurrency": "EUR", "category": "Free"},
     "hasCourseInstance": {"@type": "CourseInstance", "courseMode": "Online", "courseSchedule": {"@type": "Schedule", "repeatFrequency": "P1D"}}},
    {"@type": "Course", "name": "French of the day", "url": BASE + "fr/", "description": "A free daily French lesson: a short story from France, from the local news or from history, in simple French, with audio and the key words translated into English.",
     "inLanguage": "fr", "isAccessibleForFree": True, "provider": {"@id": BASE + "#org"},
     "offers": {"@type": "Offer", "price": 0, "priceCurrency": "EUR", "category": "Free"},
     "hasCourseInstance": {"@type": "CourseInstance", "courseMode": "Online", "courseSchedule": {"@type": "Schedule", "repeatFrequency": "P1D"}}},
    {"@type": "Course", "name": "Spanish of the day", "url": BASE + "es/", "description": "A free daily Spanish lesson: a short story from South America, from the news, in simple South American Spanish, with audio and the key words translated into English.",
     "inLanguage": "es", "isAccessibleForFree": True, "provider": {"@id": BASE + "#org"},
     "offers": {"@type": "Offer", "price": 0, "priceCurrency": "EUR", "category": "Free"},
     "hasCourseInstance": {"@type": "CourseInstance", "courseMode": "Online", "courseSchedule": {"@type": "Schedule", "repeatFrequency": "P1D"}}},
    faq_ld(HOME_FAQ)]})}
{FONTS}<style>{CSS}{HOME_CSS}{SEO_CSS}</style></head><body><div class="wrap">
{header()}
<header><a class="toplink" href="/method.html">The Masimera method</a><span class="eyebrow">15 minutes a day</span><h1 class="brand">Masimera</h1>
<p class="meaning">μάθημα (lesson) + σήμερα (today): the lesson of the day</p></header>
<p class="lead">Every morning, a short story from today's news or from history, rewritten in simple sentences, with audio and the hard words translated. Slow and steady: a little every day, and you progress.</p>
<section><h2>Today's lessons</h2><div class="langs">{"".join(cards)}</div></section>
<section><h2>How it works</h2><ol class="steps">
<li><b>1</b><div><strong>Read a real story</strong><span>News from Greece, Italy, France or South America every day, rewritten in simple Greek, Italian, French or Spanish, with the hardest words translated.</span></div></li>
<li><b>2</b><div><strong>Listen</strong><span>A natural voice reads the text. Slow it down if you need to. Follow the text as you listen and tap the hardest words to see their translation.</span></div></li>
<li><b>3</b><div><strong>Learn 24 words</strong><span>Each word in English (and in French for Greek and Italian), with short example sentences you can hear and read.</span></div></li>
<li><b>4</b><div><strong>Come back tomorrow</strong><span>A new lesson in your mailbox every morning. All the words you've met stay in your glossary.</span></div></li>
</ol></section>
<section class="join" id="join"><h2 style="margin:0">Get it every morning</h2>
<p>The lesson arrives in your inbox around 6:30 am (Paris time), with one button to open it.</p>
<form class="bsub" action="{FORM_ACTION}" method="POST">
{form_hidden("Greek")}
<label class="small" for="em">Your email</label>
<input id="em" type="email" name="EMAIL" required placeholder="you@example.com" autocomplete="email">
{lang_boxes("Greek")}
<button class="play" type="submit">Sign up</button>
<p class="small">Free. One email a day. Unsubscribe in one click from any email.</p>
</form></section>{SIGNUP_JS}
<section class="faq"><h2>Questions</h2><dl>{faq_html(HOME_FAQ)}</dl></section>
<p class="row"><a href="gr/common-greek-words.html">Most common Greek words</a> · <a href="gr/greek-verbs.html">Greek verbs list</a> · <a href="gr/masimera-vs-duolingo.html">Masimera vs Duolingo</a></p>
{footer()}
</div></body></html>"""

VS_ROWS = [
    ("What it is", "Game-like lessons: translate, match, listen, repeat", "One short story every morning, rewritten in simple Greek"),
    ("What you read", "Sentences made for the course, step by step", "Real news from Greece and Greek history"),
    ("Level", "From zero to about early A2 (see sources)", "Simple Greek, around B1 for reading; usable from A2"),
    ("Audio", "Yes", "Yes, a natural voice for each story and each example sentence; you can slow it down"),
    ("Translations", "English", "24 key words a day in English and French, with example sentences"),
    ("Grammar and speaking", "Short tips and some speaking exercises", "No grammar course, no speaking practice"),
    ("Format", "App and website, streaks and points", "Website and a daily email, no app to install"),
    ("Price", "Free with ads and a daily limit; a paid plan (Super) removes them", "Free"),
]
VS_FAQ = [
    ("Is Duolingo enough to learn Greek?", "It is a good start, but its Greek course stops around early A2. To go further you need to read and hear a lot of real Greek: "
     "that is the gap Masimera fills, with one short story a day."),
    ("Can I use Masimera as a beginner?", "Yes, once you can read the Greek alphabet and know some basic words. The stories use short sentences and the hard words are translated. "
     "Many learners start Masimera while they are still doing Duolingo."),
    ("Which one should I choose?", "Both, if you can: Duolingo (or a class) for the basics and the grammar, Masimera for 15 minutes of real Greek every morning. "
     "If you already know the basics, Masimera alone keeps you reading every day."),
]

def vs_page():
    """« Masimera vs Duolingo for Greek »: honest comparison, for searches and AI assistants."""
    L = LANGS["el"]; path = L["out"] + "masimera-vs-duolingo.html"
    title = "Masimera vs Duolingo for Greek"
    desc = ("Masimera vs Duolingo for learning Greek: what each one does, levels, audio, price, and how to use both. "
            "Duolingo teaches the basics with games; Masimera gives you one real Greek story a day, in simple Greek, with audio.")
    rows = "".join(f'<tr><th scope="row">{html.escape(a)}</th><td>{html.escape(b)}</td><td>{html.escape(c)}</td></tr>' for a, b, c in VS_ROWS)
    css = (".vs{width:100%;border-collapse:collapse;font-size:15px}.vs th,.vs td{text-align:left;vertical-align:top;padding:10px 8px 10px 0;border-bottom:1px solid var(--line)}"
           ".vs thead th{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.vs tbody th{font-weight:600;width:28%}"
           ".answer{background:var(--soft);border-radius:12px;padding:14px 16px}.answer p{margin:0}.src{font-size:13px;color:var(--muted)}")
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}: which one, and how to use both · Masimera</title>{seo(path, title + " · Masimera", desc, "article", image="og/gr.png")}{ld({
    "@type": "Article", "headline": title, "description": desc, "url": BASE + path, "inLanguage": "en", "dateModified": "2026-12-14",
    "about": "Learning Greek", "author": {"@id": BASE + "#org"}, "publisher": ORG})}{ld(faq_ld(VS_FAQ))}{FONTS}<style>{CSS}{SHARE_CSS}{SEO_CSS}{css}</style></head><body><div class="wrap">
{header("el")}
<header><span class="eyebrow" lang="el">{L["col"]}</span><h1>{title}</h1><p class="sub">What each one does, and how to use both. Checked in December 2026.</p></header>
<section class="answer"><p><b>Short answer:</b> they do different jobs. <b>Duolingo</b> is a game-like app that teaches the basics of Greek step by step, up to about early A2.
<b>Masimera</b> gives you one short real story a day, from today's news in Greece or from Greek history, in simple Greek with audio, to practise reading and listening.
Many learners use Duolingo for the basics and Masimera to read real Greek every morning.</p></section>
<section><h2>Side by side</h2><table class="vs"><thead><tr><th></th><th>Duolingo (Greek)</th><th>Masimera (Greek)</th></tr></thead><tbody>{rows}</tbody></table></section>
<section class="intro"><h2>When to use which</h2>
<p><b>Starting from zero?</b> Duolingo, a class or a textbook will teach you the alphabet and the first grammar. Start Masimera as soon as you can read the alphabet: the hard words are translated.</p>
<p><b>Finished Duolingo, or stuck around A2?</b> This is where reading real Greek every day helps most. A Masimera story takes about 15 minutes and keeps you in touch with life in Greece.</p>
<p><b>What Masimera does not do:</b> there is no grammar course and no speaking practice. Pair it with a class, a tutor or conversations with Greek friends.</p></section>
<section class="faq"><h2>Questions</h2><dl>{faq_html(VS_FAQ)}</dl></section>
<p class="src">Sources for Duolingo: <a href="https://www.duolingo.com/course/el/en/Learn-Greek" rel="noopener">Duolingo Greek course</a>; course size and level (about early A2, July 2025): <a href="https://duolingodata.com/dat/elfen95v2.html" rel="noopener">duolingodata.com</a>. Duolingo is a trademark of Duolingo, Inc.; Masimera is not affiliated with Duolingo.</p>
<div id="signup">{signup_box(L)}</div>
<nav class="row"><a href="index.html">Greek of the day</a> · <a href="common-greek-words.html">Most common Greek words</a> · <a href="greek-verbs.html">Greek verbs list</a> · <a href="../index.html">Home</a></nav>
{footer("el")}
</div></body></html>"""

from math import erf as _erf, sqrt as _sqrt

def _chart_spoken():
    # Nation 2006, Table 13: conversation, cumulative coverage (word families, + proper nouns from 3,000)
    pts = [(0, 0.0), (1000, 84.0), (2000, 89.35), (3000, 96.03), (6000, 97.67), (7000, 97.95)]  # 1,000: measured on Masimera lessons
    L, R, T, B, XM, YLO, XLO = 56, 560, 30, 270, 8000, 0, 0
    x = lambda w: L + (w - XLO) / (XM - XLO) * (R - L)
    y = lambda p: B - (p - YLO) / (100 - YLO) * (B - T)
    out = ['<p class="ctitle"><b>With 3,000 word families, you understand about 96% of everyday conversation</b><br><span>Share of the words of native conversation you know, by vocabulary size</span></p>',
           '<div class="cscroll"><svg viewBox="0 0 760 330" role="img" aria-label="With 3,000 word families, you understand about 96% of everyday conversation" class="chart">']
    for p in (0, 20, 40, 60, 80, 100):
        out.append(f'<line x1="{L}" x2="{R}" y1="{y(p):.1f}" y2="{y(p):.1f}" class="cg"/><text x="{L-8}" y="{y(p)+4:.1f}" text-anchor="end" class="cl">{p}%</text>')
    for w in range(XLO, XM + 1, 1000):
        out.append(f'<text x="{x(w):.1f}" y="{B+18}" text-anchor="middle" class="cl">{w:,}</text>')
    out.append(f'<text x="{R}" y="{B+40}" text-anchor="end" class="cl">Word families you know</text>')
    for p, dy, lab in ((98, -3, ["98%: comfortable"]), (95, 13, ["95%: you can follow", "and guess the rest"])):
        tl = "".join(f'<tspan x="{R+8}" dy="{0 if i == 0 else 17}">{t}</tspan>' for i, t in enumerate(lab))
        out.append(f'<line x1="{L}" x2="{R}" y1="{y(p):.1f}" y2="{y(p):.1f}" class="cr"/><text x="{R+8}" y="{y(p)+dy:.1f}" class="cl">{tl}</text>')
    # smooth trend: least-squares fit of 100 - A·e^(-w/k1) - (100-A)·e^(-w/k2) to the points (dots show the real values)
    fit = lambda w: 100 - 79.5 * math.exp(-w / 300) - 20.5 * math.exp(-w / 2450)
    curve = [(w, fit(w)) for w in range(0, XM + 1, 25)]
    path = " ".join(f"{'M' if i == 0 else 'L'}{x(w):.1f},{y(p):.1f}" for i, (w, p) in enumerate(curve))
    out.append(f'<path d="{path}" class="cline"/>')
    for w, p in pts:
        out.append(f'<circle cx="{x(w):.1f}" cy="{y(p):.1f}" r="4.5" class="{'copen' if w == 1000 else 'cdot'}"><title>{w:,} word families: {p:.0f}%</title></circle>')
        if w == 1000:
            out.append(f'<text x="{x(w)+12:.1f}" y="{y(p)+42:.1f}" class="cv">84%<tspan class="cl"> (measured on Masimera lessons)</tspan></text>')
        elif w and w != 6000:
            out.append(f'<text x="{x(w) + (8 if w == 3000 else 0):.1f}" y="{y(p) + 22:.1f}" text-anchor="{'start' if w == 3000 else 'middle'}" class="cv">{p:.0f}%</text>')
    out.append("</svg></div>")
    return "".join(out)

def _chart_cefr():
    # Milton & Alexiou: learner vocabulary (lemmatised words) per CEFR level, low-high across the languages they report
    # (French, Greek, English); C1-C2 tests were capped at 5,000 words, so those are low estimates.
    lv = [("A1", 1160, 1500), ("A2", 1650, 2500), ("B1", 2420, 3290), ("B2", 2630, 3960), ("C1", 3210, 4500), ("C2", 3525, 5000)]
    L, R, T, B, YM = 70, 740, 30, 270, 5500
    band = (R - L) / len(lv)
    x = lambda i: L + band * (i + 0.5)
    y = lambda w: B - w / YM * (B - T)
    out = ['<p class="ctitle"><b>You reach B1 with roughly 3,000 words</b><br><span>Words learners know at each level (dictionary words): middle point and range across studies</span></p>',
           '<div class="cscroll"><svg viewBox="0 0 760 320" role="img" aria-label="You reach B1 with roughly 3,000 words" class="chart">']
    for w in range(0, 5001, 1000):
        out.append(f'<line x1="{L}" x2="{R}" y1="{y(w):.1f}" y2="{y(w):.1f}" class="cg"/><text x="{L-8}" y="{y(w)+4:.1f}" text-anchor="end" class="cl">{w:,}</text>')
    for i, (name, lo, hi) in enumerate(lv):
        mid = (lo + hi) / 2
        cls = "cdot" if name == "B1" else "cdotm"
        out.append(f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{y(lo):.1f}" y2="{y(hi):.1f}" class="cwh"/>'
                   f'<line x1="{x(i)-8:.1f}" x2="{x(i)+8:.1f}" y1="{y(lo):.1f}" y2="{y(lo):.1f}" class="cwh"/><line x1="{x(i)-8:.1f}" x2="{x(i)+8:.1f}" y1="{y(hi):.1f}" y2="{y(hi):.1f}" class="cwh"/>'
                   f'<circle cx="{x(i):.1f}" cy="{y(mid):.1f}" r="5" class="{cls}"><title>{name}: {lo:,} to {hi:,} words</title></circle>'
                   f'<text x="{x(i)+12:.1f}" y="{y(mid)+5:.1f}" class="cv">{round(mid, -2):,.0f}</text>'
                   f'<text x="{x(i):.1f}" y="{B+20}" text-anchor="middle" class="cl">{name}</text>')
    out.append(f'<text x="{R}" y="{B+42}" text-anchor="end" class="cl">C1 and C2 are likely higher: the tests stopped at 5,000 words</text></svg></div>')
    return "".join(out)

LEVELS = [(1, "A, easy", 97, 99, 100, "4–5", "60–75"), (2, "A", 96, 99, 99, "5", "70–85"), (3, "A", 95, 98, 99, "5–6", "80–95"),
          (4, "B, medium", 92, 97, 98, "6–7", "100–120"), (5, "B (today's lessons)", 89, 95, 97, "7–8", "110–145"),
          (6, "B", 87, 94, 97, "8–9", "125–155"), (7, "B", 85, 93, 96, "9–10", "140–170"), (8, "C, advanced", 82, 91, 95, "10–12", "160–190"),
          (9, "C", 79, 89, 94, "12–14", "175–205"), (10, "C", 76, 87, 93, "14–16", "190–220")]

def _levels_table():
    rows = "".join(f'<tr{" class=cur" if n == 5 else ""}><td>{n}</td><td>{base}</td><td>{a}%</td><td>{b}%</td><td>{c}%</td><td>{sl}</td><td>{ln}</td></tr>' for n, base, a, b, c, sl, ln in LEVELS)
    return ('<div class="tscroll"><table class="lv"><thead><tr><th>Level</th><th>Base text</th><th>Among the 2,000 most common</th><th>Among the 5,000</th><th>Among the 10,000</th>'
            f'<th>Words per sentence</th><th>Text length (words)</th></tr></thead><tbody>{rows}</tbody></table></div>')

CHART_CSS = """
.ctitle{margin:6px 0 0;font-size:16px}.ctitle span{font-size:14px;color:var(--muted)}.cscroll{overflow-x:auto;margin:4px 0}.chart{width:100%;min-width:600px;height:auto;font-family:var(--ui);font-size:15px}
.chart .ct{font-size:19px;font-weight:600;fill:var(--fg)}.chart .cs,.chart .cl{fill:var(--muted)}.chart .cv{fill:var(--fg)}
.chart .cg{stroke:var(--line)}.chart .cr{stroke:var(--muted);stroke-dasharray:3 3}.chart .cline{fill:none;stroke:var(--accent);stroke-width:2.5}
.chart .cdot{fill:var(--accent)}.chart .cdotm{fill:var(--muted)}.chart .cmut{stroke:var(--line);stroke-width:2.5}.chart .clead{stroke:var(--muted);stroke-width:.75}.chart .copen{fill:var(--bg);stroke:var(--accent);stroke-width:2}.chart .cwh{stroke:var(--muted);stroke-width:1.5}
.tscroll{overflow-x:auto}.lv{border-collapse:collapse;width:100%;font-size:14px}.lv th{font-size:12px;font-weight:600;text-align:left;color:var(--muted);padding:6px 8px 6px 0;border-bottom:1px solid var(--line);vertical-align:bottom}
.lv td{padding:7px 8px 7px 0;border-bottom:1px solid var(--line);white-space:nowrap}.lv tr.cur td{font-weight:700}
"""

METHOD_CSS = """
.cards3{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.c3{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px;display:flex;flex-direction:column;gap:8px}
.c3 h3{margin:0;font-size:18px}.c3 .lbl{font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-top:4px}
.c3 p{margin:0;font-size:15px;line-height:1.5}
.nums{width:100%;border-collapse:collapse}.nums td{padding:9px 8px 9px 0;border-bottom:1px solid var(--line);vertical-align:baseline}
.nums td:last-child{text-align:right;font-weight:600;white-space:nowrap}
.big{font-size:20px;line-height:1.5;margin:0}
.keys{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:4px 0 8px}
.key{border-top:3px solid var(--accent);padding:12px 2px 0}
.key b{display:block;font-size:26px;line-height:1.15;color:var(--accent);margin-bottom:6px}
.key p{margin:0;font-size:16px;line-height:1.5}
.src{font-size:13px;color:var(--muted)}.src li{margin:4px 0}
"""

METHOD_FAQ = [
    ("How many words do I need to speak Greek or Italian?",
     "About 1,500 to 2,200 words to get by day to day (level A2), and 2,500 to 3,300 to hold a conversation on everyday topics (B1). With 3,000 word families, you understand about 96% of everyday conversation."),
    ("Can I learn a language by reading the news?",
     "Yes, if the text is simple enough. You can guess unknown words only when you understand 95 to 98% of the words around them. That's why Masimera rewrites real local news in short, simple sentences and translates the harder words."),
    ("How much time does it take each day?",
     "About 15 minutes: read a short story, listen to it, look at the words of the day, then take a 2-minute quiz. A little every day works better than long sessions now and then."),
    ("What level is Masimera for?",
     "Today's lessons are level 5 out of 10, around B1 in reading. If you know a few hundred common words (A2), you can start: the harder words are translated in English and French."),
    ("Why is there audio with every lesson?",
     "Knowing a word is not the same as hearing it. In real speech, words run into each other. Each lesson pairs the text with a recording, so you learn to recognize the words by ear too."),
    ("Is it free? Do I need an account?",
     "Masimera is free and needs no account. You can read the lessons on the site, or get one by email every morning."),
]

def method_page():
    faq_html = "".join(f'<h3 style="margin:18px 0 6px;font-size:18px">{html.escape(q)}</h3><p style="margin:0">{html.escape(a)}</p>' for q, a in METHOD_FAQ)
    faq_ld = ld({"@type": "FAQPage", "url": BASE + "method.html", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in METHOD_FAQ]})
    srcs = [("Brysbaert et al., 2016", "https://pmc.ncbi.nlm.nih.gov/articles/PMC4965448"),
            ("Milton & Alexiou, vocabulary size and CEFR levels", "https://www.enl.auth.gr/gala/14th/Papers/English%20papers/Milton&Alexiou.pdf"),
            ("Nation, 2006", "https://www.wgtn.ac.nz/__data/assets/pdf_file/0018/1626120/2006-How-large-a-vocab.pdf"),
            ("Matsuoka & Hirsh, 2010 (on Hu & Nation, 2000)", "https://files.eric.ed.gov/fulltext/EJ887877.pdf"),
            ("Chen & Feng, 2017", "https://www.degruyterbrill.com/document/doi/10.1515/cjal-2017-0004/html?lang=en"),
            ("Roediger & Karpicke, 2006", "https://psychology.ecu.edu/wp-content/pv-uploads/sites/216/2019/03/Roediger-Karpicke-2006.pdf"),
            ("Ellis, 2002", "https://www.cambridge.org/core/product/C4A2C08A0900E306078B9819D7ABF428"),
            ("Cepeda et al., 2006", "https://pubmed.ncbi.nlm.nih.gov/16719566/")]
    src_html = "".join(f'<li><a href="{html.escape(u)}" target="_blank" rel="noopener">{html.escape(t)}</a></li>' for t, u in srcs)
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The Masimera method · How to learn a language with simple daily news</title>{seo("method.html", "The Masimera method", "How we understand a language: words, sentence structure and working out the rest. How many words you need, and why 15 minutes of simple news a day works.")}{ld({
    "@type": "Article", "headline": "How you really learn to understand a language", "name": "The Masimera method",
    "description": "How we understand a language: words, sentence structure and working out the rest. How many words you need, and why 15 minutes of simple news a day works.",
    "url": BASE + "method.html", "inLanguage": "en", "author": {"@id": BASE + "#org"}, "publisher": ORG,
    "about": ["Vocabulary size", "Language learning", "Listening comprehension"],
    "citation": [{"@type": "CreativeWork", "name": t, "url": u} for t, u in srcs]})}{faq_ld}{FONTS}<style>{CSS}{SHARE_CSS}{METHOD_CSS}{CHART_CSS}</style></head><body><div class="wrap">
{header()}
<header><span class="eyebrow">The Masimera method</span><h1>How you really learn to understand a language</h1>
<p class="big">Understanding a language rests on three things: knowing the words, seeing how sentences are built, and working out what you don't know yet. Masimera trains all three, every day, in 15 minutes.</p></header>

<section class="keys">
<div class="key"><b>3,000 words</b><p>are enough to follow about 96% of everyday conversation, roughly level B1. The most common words do most of the work.</p></div>
<div class="key"><b>Hear, not just read</b><p>Knowing a word is not the same as catching it in a spoken sentence. Text and audio together train both.</p></div>
<div class="key"><b>15 minutes a day</b><p>Meeting words again and again, and recalling them, makes them stick far better than cramming.</p></div>
</section>

<section><h2>How many words do you need?</h2>
<table class="nums"><tbody>
<tr><td>Get by day to day (level A2)</td><td>1,500 – 2,200 words</td></tr>
<tr><td>Hold a conversation on everyday topics (B1)</td><td>2,500 – 3,300 words</td></tr>
<tr><td>Read a novel without a dictionary</td><td>8,000 – 9,000 word families</td></tr>
<tr><td>An educated native speaker understands</td><td>about 42,000 words</td></tr>
</tbody></table>
<p class="note" style="margin-top:10px">A word means a dictionary word: <i>eat, eats, ate, eaten</i> count as one.</p>
<p>The good news: a few thousand common words do most of the work. In our lessons, about <b>9 words in 10</b> are among the 2,000 most common words of the language. We translate the rest.</p></section>

<section><h2>Where do you stand?</h2>
{_chart_spoken()}
<p>The first few thousand words do most of the work: with 2,000 word families you already know 9 words in 10 of what native speakers say. Beyond 3,000, each new word adds little to everyday understanding.</p>
<p style="border-left:3px solid var(--accent);padding:4px 0 4px 14px"><b>But knowing a word is not the same as hearing it.</b> In real speech, words run into each other: there are no gaps between them, and the sentence goes by only once. These percentages assume you can tell where each word starts and ends, and follow how the sentence is built. For most learners, that is the real hurdle. That's why every Masimera lesson pairs the text with its audio: first you see the words, then you learn to hear them.</p>
{_chart_cefr()}
<p>The levels are close together in words: each step is a few hundred to a thousand new words. A short lesson every day, with 24 key words, covers that ground steadily.</p></section>

<section><h2>Three layers, trained every day</h2><div class="cards3">
<div class="c3"><h3>1. Knowing the words</h3>
<span class="lbl">What research says</span><p>A word sticks after meeting it several times: around 10 encounters give strong results. Recalling a word from memory fixes it far better than rereading it (61% remembered a week later, versus 40%).</p>
<span class="lbl">What Masimera does</span><p>The most common words first, the rest translated. Every word comes back in the text, two example sentences, the audio and the quiz, which makes you recall it.</p></div>
<div class="c3"><h3>2. Seeing how sentences are built</h3>
<span class="lbl">What research says</span><p>We pick up grammar by meeting the same patterns again and again, more than by learning rules.</p>
<span class="lbl">What Masimera does</span><p>Short sentences, one idea each, so the structure stands out. The same patterns come back every day. Each verb shows its dictionary form, and a full translation lets you check you understood the sentence, not just the words.</p></div>
<div class="c3"><h3>3. Working out the rest</h3>
<span class="lbl">What research says</span><p>You can guess an unknown word from context only if you understand almost everything around it: 95% of the words for some readers, 98% for most.</p>
<span class="lbl">What Masimera does</span><p>Every text is tuned to stay in that zone. Translations are hidden by default: you try to guess first, then tap the word to check.</p></div>
</div></section>

<section><h2>Our levels</h2>
<p>Coming soon: every lesson in 10 levels. Today's lessons are level 5. Each level up uses a few more rare words and slightly longer sentences; the words outside the most common ones are the ones we translate.</p>
{_levels_table()}
<p class="note" style="margin-top:8px">These are starting targets, adjusted over time with readers' "Too easy? / Too hard?" choices and quiz scores.</p></section>

<section><h2>Little, but every day</h2>
<p>Spreading learning over time makes it stick far better than cramming. That's why Masimera is one short lesson each morning, built on a real local news story: you remember better what actually interests you, and you want to come back tomorrow.</p>
<p class="row"><a class="play" href="/">Read today's lesson →</a><a href="/#join">Get it every morning</a></p></section>

<section><h2>Questions and answers</h2>{faq_html}</section>

<section><h2>Sources</h2><ul class="src">{src_html}</ul></section>
{footer()}
</div></body></html>"""

def simple_page(path, title, desc, eyebrow, h1, sub, body):
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>{seo(path, title, desc)}{FONTS}<style>{CSS}</style></head><body><div class="wrap">
{header()}
<header><span class="eyebrow">{eyebrow}</span><h1>{h1}</h1><p class="sub">{sub}</p></header>
<div class="legal">{body}</div>
{footer()}
</div></body></html>"""

def about_page():
    body = f"""<h2>What Masimera is</h2>
<p>Every morning, Masimera publishes a short story in simple Greek, Italian, French and Spanish, from the day's news or from history. Each lesson comes with audio, the harder words translated, example sentences and a short quiz. It takes about 15 minutes a day.</p>
<p>Masimera is free. There is no account to create and no ads. You can read the lessons on the site or get one by email every morning.</p>
<h2>Who makes it</h2>
<p>Masimera is a small independent project, made in Athens by Stanislas Morin, a Frenchman living in Greece.</p>
<h2>The name</h2>
<p><i lang="el">Μάθημα</i> (lesson) + <i lang="el">σήμερα</i> (today): the lesson of the day.</p>
<h2>Where the stories come from</h2>
<p>From news sites in each country and from the history of each country. Each story is rewritten in simple language, and the original article is linked under the lesson. Masimera is not affiliated with these news sites. To learn more about how the lessons are made, read <a href="/method.html">the Masimera method</a>.</p>
<h2>Contact</h2>
<p>A question, an idea, a mistake in a lesson? Write to <a href="mailto:{CONTACT}">{CONTACT}</a>. You can also follow us on Instagram: {insta_link("el", "Greek")} · {insta_link("it", "Italian")}.</p>"""
    return simple_page("about.html", "About Masimera · Free daily language lessons made in Athens",
                       "Masimera is a free, independent project made in Athens: a short daily story in simple Greek, Italian, French or Spanish, with audio.",
                       "About", "About Masimera", "Free daily lessons in Greek, Italian, French and Spanish, made in Athens.", body)

def privacy_page():
    body = f"""<p>Last updated: 22 December 2026.</p>
<h2>Who is responsible</h2>
<p>Masimera (masimera.com) is run by Stanislas Morin, Athens, Greece. Contact: <a href="mailto:{CONTACT}">{CONTACT}</a>.</p>
<h2>If you sign up for the daily email</h2>
<p>We keep your email address and the languages you chose, only to send you the daily lesson. The list is managed by Brevo, a French email service, which also tells us whether an email was opened or a link clicked. Every email has a one-click unsubscribe link. When you unsubscribe, we no longer send you anything. You can also ask us to delete your address completely.</p>
<h2>Statistics (Google Analytics)</h2>
<p>Google Analytics is loaded only if you click “Accept” on the cookie banner. It tells us which pages are read, from which country and on which type of device, so that we can improve the site. If you decline, nothing is loaded. Google may process this data outside the EU, under the EU-US Data Privacy Framework.</p>
<p><button class="chip" type="button" onclick="try{{localStorage.removeItem('masimera-consent')}}catch(e){{}}location.reload()">Change my cookie choice</button></p>
<h2>What stays on your device</h2>
<p>Your browser remembers your cookie choice and the lesson level you picked (easier, normal or harder). Nothing else.</p>
<h2>Hosting</h2>
<p>The site is hosted by GitHub Pages (GitHub, Inc.), which may record technical data such as IP addresses for security.</p>
<h2>What we never do</h2>
<p>We do not sell or share your email address, and we do not use it for anything other than the daily lesson.</p>
<h2>Your rights</h2>
<p>You can ask to see, correct or delete your data at any time: write to <a href="mailto:{CONTACT}">{CONTACT}</a>. You can also complain to the Greek data protection authority (<a href="https://www.dpa.gr/" target="_blank" rel="noopener">dpa.gr</a>).</p>"""
    return simple_page("privacy.html", "Privacy · Masimera", "How Masimera handles your email address and statistics.",
                       "Masimera", "Privacy", "What we collect, why, and how to change your mind.", body)

def thanks_page():
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Thank you · Masimera</title><meta name="robots" content="noindex">{FONTS}<style>{CSS}</style></head><body><div class="wrap">
{header(signup=False)}
<header><span class="eyebrow">Masimera</span><h1>You're in!</h1>
<p class="sub">Your subscription is confirmed. Your first lesson arrives tomorrow morning, around 6:30 am (Paris time). If you don't see it, check your spam folder.</p></header>
<p class="row"><a class="play" href="index.html">Back to today's lessons</a></p>
<p class="follow"><b>Follow us on Instagram</b><span>{insta_link("el", "Greek: @masimera.gr")}{insta_link("it", "Italian: @masimera.italiano")}</span></p>
{footer()}
</div></body></html>"""

def confirm_page():
    return f"""<!doctype html><html lang="en" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Check your inbox · Masimera</title><meta name="robots" content="noindex">{FONTS}<style>{CSS}</style></head><body><div class="wrap">
{header(signup=False)}
<header><span class="eyebrow">Masimera</span><h1>Almost done!</h1>
<p class="sub">We've sent you an email. Click the link inside to confirm your subscription. If you don't see it within a few minutes, check your spam folder.</p></header>
<p class="row"><a class="play" href="index.html">Back to today's lessons</a></p>
{footer()}
</div></body></html>"""

def main():
    if og:
        og.page_image("Greek & Italian", "Learn with simple local news",
                      "A short lesson every morning: a real story, audio, 24 key words and a quiz. 15 minutes a day, free.",
                      "masimera.com", os.path.join(ROOT, "og", "home.png"))
    for lang, L in LANGS.items():
        build(lang, L)
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(home_page())
    open(os.path.join(ROOT, "thanks.html"), "w", encoding="utf-8").write(thanks_page())
    open(os.path.join(ROOT, "confirm.html"), "w", encoding="utf-8").write(confirm_page())
    open(os.path.join(ROOT, "method.html"), "w", encoding="utf-8").write(method_page())
    open(os.path.join(ROOT, "about.html"), "w", encoding="utf-8").write(about_page())
    open(os.path.join(ROOT, "privacy.html"), "w", encoding="utf-8").write(privacy_page())
    open(os.path.join(ROOT, LANGS["el"]["out"], "masimera-vs-duolingo.html"), "w", encoding="utf-8").write(vs_page())
    # anciennes adresses du grec (avant le dossier grec/) → redirection
    for lang, L in LANGS.items():
        if not L.get("legacy"): continue
        os.makedirs(os.path.join(ROOT, "cours"), exist_ok=True)
        for s in json.load(open(os.path.join(ROOT, L["file"]), encoding="utf-8")):
            open(os.path.join(ROOT, "cours", s["date"] + ".html"), "w", encoding="utf-8").write(redirect(f'../{L["out"]}cours/{s["date"]}.html'))
        open(os.path.join(ROOT, "mots.html"), "w", encoding="utf-8").write(redirect(f'{L["out"]}mots.html'))
    # dossier renommé (grec/ → gr/ le 23/11) : chaque ancienne page .html de old_out devient une page de renvoi
    # vers la même adresse dans out (en gardant ?challenge=… et #…) ; on y ajoute les pages des nouveaux cours.
    for lang, L in LANGS.items():
        old = L.get("old_out")
        if not old: continue
        olddir = os.path.join(ROOT, old)
        rels = set()
        for dp, dn, fn in os.walk(olddir):
            dn[:] = [d for d in dn if d != "audio"]
            rels |= {os.path.relpath(os.path.join(dp, f), olddir) for f in fn if f.endswith(".html")}
        rels |= {"index.html", "mots.html"}
        for dp, dn, fn in os.walk(os.path.join(ROOT, L["out"])):
            dn[:] = [d for d in dn if d != "audio"]
            rels |= {os.path.relpath(os.path.join(dp, f), os.path.join(ROOT, L["out"])) for f in fn if f.endswith(".html")}
        for rel in sorted(rels):
            dst = os.path.join(olddir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            target = "/" + L["out"] + ("" if rel == "index.html" else rel.replace(os.sep, "/"))
            open(dst, "w", encoding="utf-8").write(moved(BASE.rstrip("/") + target))
    open(os.path.join(ROOT, ".nojekyll"), "w").close()
    urls = [(BASE, None), (BASE + "method.html", None), (BASE + "about.html", None), (BASE + LANGS["el"]["out"] + "masimera-vs-duolingo.html", None)]
    for lang, L in LANGS.items():
        ls = sorted(json.load(open(os.path.join(ROOT, L["file"]), encoding="utf-8")), key=lambda s: s["date"], reverse=True)
        last = ls[0]["date"] if ls else None
        urls += [(BASE + L["out"], last), (BASE + L["out"] + "mots.html", last)]
        urls += [(BASE + L["out"] + f, last) for f in L.get("seo", {}).values()]
        urls += [(f'{BASE}{L["out"]}cours/{s["date"]}.html', s["date"]) for s in ls]
        urls += [(f'{BASE}{L["out"]}cours/{s["date"]}{LVL[k][0]}.html', s["date"]) for s in ls for k in sorted(s.get("levels") or {}) if k in ("1", "3")]
    sm = "".join(f"<url><loc>{u}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for u, d in urls)
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + sm + "</urlset>\n")
    open(os.path.join(ROOT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")
    open(os.path.join(ROOT, "llms.txt"), "w", encoding="utf-8").write(LLMS_TXT)

if __name__ == "__main__":
    main()
