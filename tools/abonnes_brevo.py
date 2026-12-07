#!/usr/bin/env python3
"""Morning subscriber report: new and cancelled subscribers of the last 24 h, by e-mail to the owner (Brevo list « Masimera - Test »).

Run by .github/workflows/abonnes.yml (two UTC times, to cover summer and winter time); it only acts
between 4:00 and 4:59 Paris time, once a day, so the report is in Gmail before the 5:28 proposal task,
which copies its lines to the top of the proposal e-mail and archives it.

Privacy: the repository is public, so no address is ever written to it. The state file
abonnes_etat.json only holds HMAC-SHA256 fingerprints of the addresses (keyed with BREVO_API_KEY),
which cannot be reversed without the key. Needs the secret BREVO_API_KEY.
"""
import datetime
import hashlib
import hmac
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import send_brevo as s  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "abonnes_etat.json")


def fp(email):
    key = os.environ["BREVO_API_KEY"].encode()
    return hmac.new(key, email.strip().lower().encode(), hashlib.sha256).hexdigest()[:24]


def list_contacts(lid):
    out, offset = [], 0
    while True:
        r = s.api("GET", f"/contacts/lists/{lid}/contacts?limit=500&offset={offset}")
        cs = r.get("contacts", [])
        out += cs
        offset += 500
        if len(cs) < 500:
            return out


def active(c, lid):
    return (not c.get("emailBlacklisted")) and lid in (c.get("listIds") or []) \
        and lid not in (c.get("listUnsubscribed") or [])


def modified_since(since_iso):
    out, offset = [], 0
    while True:
        r = s.api("GET", f"/contacts?limit=1000&offset={offset}&modifiedSince={since_iso}")
        cs = r.get("contacts", [])
        out += cs
        offset += 1000
        if len(cs) < 1000:
            return out


def parse(ts):
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def main():
    if not os.environ.get("BREVO_API_KEY"):
        print("BREVO_API_KEY absent.")
        return
    now = datetime.datetime.now(s.PARIS)
    force = os.environ.get("FORCE") == "1"
    if now.hour != 4 and not force:
        print(f"{now:%H:%M} à Paris : pas l'heure du relevé.")
        return
    today = now.strftime("%Y-%m-%d")
    state = {}
    if os.path.exists(STATE):
        state = json.load(open(STATE, encoding="utf-8"))
    if state.get("date") == today and not force:
        print("Relevé déjà envoyé aujourd'hui.")
        return
    check = fp("masimera-check")
    baseline_ok = state.get("check") == check  # same key as last time → fingerprints comparable

    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=24)
    since_iso = since.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    lists = s.list_ids()
    recent = None  # contacts modified in the last 24 h, fetched only if needed

    new_lines, gone_lines, totals, snap = [], [], [], {}
    for lang, L in s.LANGS.items():
        lid = lists.get(s.norm(L["list"]))
        if not lid:
            continue
        contacts = list_contacts(lid)
        act = {fp(c["email"]): c for c in contacts if c.get("email") and active(c, lid)}
        snap[lang] = sorted(act)
        totals.append(f"{L['label']} {len(act)}")
        prev = set(state.get("lists", {}).get(lang, [])) if baseline_ok else None
        if prev is not None:
            for h, c in act.items():
                if h not in prev:
                    new_lines.append(f"{c['email']} ({L['label']})")
            removed = prev - set(act)
            if removed:
                by_fp = {fp(c["email"]): c["email"] for c in contacts if c.get("email")}
                missing = [h for h in removed if h not in by_fp]
                if missing:
                    if recent is None:
                        recent = modified_since(since_iso)
                    by_fp.update({fp(c["email"]): c["email"] for c in recent if c.get("email")})
                unknown = 0
                for h in removed:
                    if h in by_fp:
                        gone_lines.append(f"{by_fp[h]} ({L['label']})")
                    else:
                        unknown += 1
                if unknown:
                    gone_lines.append(f"{unknown} adresse(s) supprimée(s) de Brevo ({L['label']})")
        else:
            # First run (or new key): new = created in the last 24 h; cancelled = unsubscribed in the last 24 h.
            for c in contacts:
                if not c.get("email"):
                    continue
                ca, ma = parse(c.get("createdAt", "")), parse(c.get("modifiedAt", ""))
                if active(c, lid) and ca and ca >= since:
                    new_lines.append(f"{c['email']} ({L['label']})")
                elif not active(c, lid) and ma and ma >= since:
                    gone_lines.append(f"{c['email']} ({L['label']})")

    text = ("Masimera – abonnés (dernières 24 h)\n"
            f"Nouveaux : {', '.join(new_lines) if new_lines else 'aucun'}\n"
            f"Annulés : {', '.join(gone_lines) if gone_lines else 'aucun'}\n"
            f"Total : {' · '.join(totals)}\n")
    if not baseline_ok:
        text += "(Premier relevé : nouveaux = inscrits depuis 24 h.)\n"
    # The API key has no transactional-email right: send a one-off campaign to the list "Masimera - Test"
    # (the owner only), like tools/check_brevo.py does.
    test = lists.get(s.norm(s.TEST_LIST))
    if not test:
        raise SystemExit("Liste « Masimera - Test » introuvable : relevé impossible.")
    esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    body_html = "<br>".join(esc(l) for l in text.strip().split("\n"))
    cid = s.api("POST", "/emailCampaigns", {
        "name": f"Abonnés Masimera {today}",
        "subject": f"Masimera – abonnés du {today}",
        "sender": s.SENDER,
        "htmlContent": ("<html><body style=\"font-family:Arial,sans-serif;font-size:15px\">"
                        f"<p>{body_html}</p>"
                        "<p style=\"color:#888;font-size:12px\"><a href=\"{{ unsubscribe }}\">Unsubscribe</a> · "
                        f"{s.ADDRESS}</p></body></html>"),
        "recipients": {"listIds": [test]},
    })["id"]
    s.api("POST", f"/emailCampaigns/{cid}/sendNow")
    # Workflow logs of a public repository are public: never print addresses.
    print(f"Nouveaux : {len(new_lines)} · Annulés : {len(gone_lines)} · Total : {' · '.join(totals)}")
    json.dump({"date": today, "check": check, "lists": snap}, open(STATE, "w", encoding="utf-8"), indent=0)
    print("Relevé envoyé.")


if __name__ == "__main__":
    main()
