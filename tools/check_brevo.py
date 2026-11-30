#!/usr/bin/env python3
"""7 a.m. check: if today's lesson email has not left, send an alert to the Brevo list "Masimera - Test".

Run by .github/workflows/email-check.yml every morning (two UTC times, to cover summer and winter time);
it only acts between 7:00 and 7:59 Paris time, so it runs once a day. Needs the secret BREVO_API_KEY.
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import send_brevo as s  # noqa: E402


def main():
    if not os.environ.get("BREVO_API_KEY"):
        print("BREVO_API_KEY absent.")
        return
    now = datetime.datetime.now(s.PARIS)
    if now.hour != 7 and os.environ.get("FORCE") != "1":
        print(f"{now:%H:%M} à Paris : pas l'heure du contrôle.")
        return
    today = now.strftime("%Y-%m-%d")
    names = s.existing_campaign_names()
    lists = s.list_ids()
    missing = []
    for lang, L in s.LANGS.items():
        if s.norm(L["list"]) not in lists:
            continue
        expected = f"Masimera {L['label']} {today}" + (" (test)" if s.MODE == "test" else "")
        if expected not in names:
            missing.append(L["label"])
    if not missing:
        print("Les e-mails du jour sont partis (ou programmés).")
        return
    test = lists.get(s.norm(s.TEST_LIST))
    if not test:
        raise SystemExit("Liste « Masimera - Test » introuvable : alerte impossible.")
    what = " and ".join(missing)
    body = {
        "name": f"Alerte Masimera {today}",
        "subject": f"⚠ Masimera : pas d'e-mail {what} à 7 h ({today})",
        "sender": s.SENDER,
        "htmlContent": (
            "<html><body style=\"font-family:Arial,sans-serif;font-size:15px\">"
            f"<p>À 7 h (Paris), l'e-mail du jour n'est pas parti pour : <b>{what}</b>.</p>"
            "<p>Causes possibles : la tâche du matin n'a pas publié le cours, la publication GitHub a échoué, "
            "ou Brevo a refusé l'envoi. Voir l'onglet Actions du dépôt Langues sur GitHub.</p>"
            "<p style=\"color:#888;font-size:12px\"><a href=\"{{ unsubscribe }}\">Unsubscribe</a> · "
            f"{s.ADDRESS}</p></body></html>"),
        "recipients": {"listIds": [test]},
    }
    cid = s.api("POST", "/emailCampaigns", body)["id"]
    s.api("POST", f"/emailCampaigns/{cid}/sendNow")
    print(f"Alerte envoyée (campagne {cid}) : manque {what}.")


if __name__ == "__main__":
    main()
