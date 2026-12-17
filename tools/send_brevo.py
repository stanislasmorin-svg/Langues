#!/usr/bin/env python3
"""Send the daily lesson email with Brevo, right after GitHub has published the lesson.

Runs at the end of .github/workflows/audio.yml. Needs the secret BREVO_API_KEY.
For each language whose latest lesson is dated today (Paris time):
  1. wait until the lesson page is really online on masimera.com,
  2. skip it if today's campaign already exists in Brevo (no double email),
  3. create the campaign: sent at once if it is past SEND_AT (Paris time), otherwise scheduled for SEND_AT.
Before LIVE_FROM, emails go only to the Brevo list "Masimera - Test"; from LIVE_FROM, to the subscribers' lists.
"""
import datetime
import html
import json
import os
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

LIVE_FROM = "2026-12-01"  # from this day (Paris), emails go to the subscribers' lists; before, to "Masimera - Test"
SEND_AT = (6, 30)      # not before 6:30 Paris time; sent as soon as the lesson is online after that
API = "https://api.brevo.com/v3"
SITE = "https://masimera.com"
PARIS = ZoneInfo("Europe/Paris")
SENDER = {"name": "Masimera", "email": "dailylesson@masimera.com"}
ADDRESS = "Masimera · 20 Telesilis, 11635 Athens, Greece"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LANGS = {
    "el": {"file": "lessons.json", "path": "gr", "label": "Greek",
           "list": "Masimera - Greek", "button": "ΤΟ ΜΑΘΗΜΑ ΤΗΣ ΗΜΕΡΑΣ"},
    "it": {"file": "lessons_it.json", "path": "it", "label": "Italian",
           "list": "Masimera - Italian", "button": "LA LEZIONE DEL GIORNO"},
    "fr": {"file": "lessons_fr.json", "path": "fr", "label": "French",
           "list": "Masimera - French", "button": "LA LEÇON DU JOUR"},
    "es": {"file": "lessons_es.json", "path": "es", "label": "Spanish",
           "list": "Masimera - Spanish", "button": "LA LECCIÓN DEL DÍA"},
}
TEST_LIST = "Masimera - Test"


def mode(today):
    """'live' from LIVE_FROM on (subscribers), 'test' before (list Masimera - Test only)."""
    return "live" if today >= LIVE_FROM else "test"


def campaign_name(L, today):
    return f"Masimera {L['label']} {today}" + (" (test)" if mode(today) == "test" else "")


def api(method, path, body=None):
    req = urllib.request.Request(
        API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"api-key": os.environ["BREVO_API_KEY"], "accept": "application/json",
                 "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Brevo {method} {path} → HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")


def norm(s):
    # « Masimera - Test », « Masimera Test » et « masimera – test » sont la même liste
    return " ".join(s.replace("–", " ").replace("—", " ").replace("-", " ").lower().split())


def list_ids():
    found, offset = {}, 0
    while True:
        r = api("GET", f"/contacts/lists?limit=50&offset={offset}")
        for l in r.get("lists", []):
            found[norm(l["name"])] = l["id"]
        offset += 50
        if offset >= r.get("count", 0):
            return found


def existing_campaign_names():
    r = api("GET", "/emailCampaigns?limit=100&offset=0&sort=desc")
    return {c.get("name", "") for c in r.get("campaigns", [])}


def wait_online(url, title, minutes=15):
    for _ in range(minutes * 2):
        try:
            with urllib.request.urlopen(url + "?check=" + str(int(time.time())), timeout=30) as r:
                if title in r.read().decode("utf-8", "replace"):
                    return True
        except Exception:
            pass
        time.sleep(30)
    return False


def email_html(L, lesson, link):
    e = html.escape
    f = "font-family:'Times New Roman',Times,serif"
    return f"""<html><body style="margin:0;padding:0;background:#ffffff">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td align="center" style="padding:16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px">
<tr><td style="{f};font-size:24px;color:#111111;padding:8px 0 18px 0"><b>Masimera</b> <span style="color:#666666;font-size:17px">· {L['label']} of the day</span></td></tr>
<tr><td style="{f};font-size:17px;line-height:26px;color:#1c1f24;padding:0 0 8px 0">Good morning,<br><br>Here's your lesson of the day:</td></tr>
<tr><td style="{f};padding:4px 0 0 0"><div style="font-size:24px;line-height:30px;color:#111111;font-weight:bold">{e(lesson['title'])}</div>
<div style="font-size:17px;line-height:24px;color:#555555;font-style:italic;padding-top:2px">{e(lesson.get('title_en', ''))}</div></td></tr>
<tr><td style="padding:22px 0 0 0"><table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
<td bgcolor="#1a56b4" style="background-color:#1a56b4;border-radius:999px"><a href="{e(link)}" target="_blank" style="display:block;padding:14px 32px;{f};font-size:17px;font-weight:bold;color:#ffffff;text-decoration:none;border-radius:999px"><font color="#ffffff">{L['button']}</font></a></td>
</tr></table></td></tr>
<tr><td style="{f};font-size:17px;line-height:26px;color:#1c1f24;padding:22px 0 26px 0">15 minutes a day to keep making progress.<br>A little every day goes a long way.<br><br>Masimera.com</td></tr>
<tr><td style="border-top:1px solid #e3e8f0;padding:14px 0 6px 0;font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:18px;color:#8a919c;text-align:center">You receive this email because you signed up on masimera.com.<br>
<a href="{{{{ unsubscribe }}}}" style="color:#8a919c">Unsubscribe</a> · {ADDRESS}</td></tr>
</table></td></tr></table></body></html>"""


def main():
    if not os.environ.get("BREVO_API_KEY"):
        print("BREVO_API_KEY absent : pas d'envoi.")
        return
    now = datetime.datetime.now(PARIS)
    today = now.strftime("%Y-%m-%d")
    send_at = now.replace(hour=SEND_AT[0], minute=SEND_AT[1], second=0, microsecond=0)
    lists = None
    names = None
    for lang, L in LANGS.items():
        fp = os.path.join(ROOT, L["file"])
        if not os.path.exists(fp):
            continue
        lessons = json.load(open(fp, encoding="utf-8"))
        lesson = max(lessons, key=lambda s: s["date"]) if lessons else None
        if not lesson or lesson["date"] != today:
            print(f"{lang}: pas de cours daté du {today}.")
            continue
        name = campaign_name(L, today)
        if names is None:
            names = existing_campaign_names()
        if name in names:
            print(f"{lang}: campagne « {name} » déjà créée, rien à faire.")
            continue
        page = f"{SITE}/{L['path']}/cours/{today}.html"
        if not wait_online(page, lesson["title"]):
            print(f"{lang}: la page {page} n'est pas en ligne après 15 min, pas d'envoi.", file=sys.stderr)
            continue
        if lists is None:
            lists = list_ids()
        target = TEST_LIST if mode(today) == "test" else L["list"]
        if norm(target) not in lists:
            print(f"{lang}: liste Brevo « {target} » introuvable, pas d'envoi.", file=sys.stderr)
            continue
        link = page + "?utm_source=newsletter&utm_medium=email&utm_campaign=daily_lesson"
        body = {
            "name": name,
            "subject": f"{L['label']} of the day – {lesson['title']}",
            "previewText": f"Your 15-minute {L['label']} lesson",
            "sender": SENDER,
            "replyTo": SENDER["email"],
            "htmlContent": email_html(L, lesson, link),
            "recipients": {"listIds": [lists[norm(target)]]},
        }
        wait = (send_at - datetime.datetime.now(PARIS)).total_seconds()
        if 0 < wait <= 180:          # trop près de 6 h 30 pour programmer : on attend puis on envoie
            time.sleep(wait + 5)
        late = datetime.datetime.now(PARIS) >= send_at
        if not late:
            body["scheduledAt"] = send_at.isoformat()
        cid = api("POST", "/emailCampaigns", body)["id"]
        if late:
            api("POST", f"/emailCampaigns/{cid}/sendNow")
            print(f"{lang}: campagne {cid} « {name} » envoyée maintenant à « {target} ».")
        else:
            status = api("GET", f"/emailCampaigns/{cid}").get("status")
            print(f"{lang}: campagne {cid} « {name} » programmée à {send_at:%H:%M} (Paris) pour « {target} » (statut : {status}).")


if __name__ == "__main__":
    main()
