"""Monitor public BS-01 acceptance and claim signals independently of applications."""
import json
import os
import time

import radar as r
from payouts import ledger

BOARD = "https://bounty.crust.trade/api/bounties"
ISSUE = '<a href="https://github.com/Solizardking/Crust/issues/949">BS-01 #949</a>'
PORTAL = '<a href="https://crust.trade/claim">Official claim portal</a>'
ACCEPTED = "watch:bs01:accepted"
OPEN = "watch:bs01:universal"


def accepted(rows, login):
    return any(x.get("issue") == 949 and x.get("slot_id") == "BS-01"
               and login and (x.get("contributor") or "").lower() == login.lower()
               and x.get("status") in ("accepted", "paid") for x in rows)


def opened(board):
    return all(board.get(k) is True for k in
               ("claim_form_available", "universal_claims_open", "claims_open"))


def notify(sent, now, approved, window):
    def alert(key, message):
        if key not in sent:
            r.send(message)
            r.remember(sent, key, now)
            time.sleep(1.1)

    if approved:
        alert(ACCEPTED, f"✅ <b>BS-01 officially accepted</b> · 0.25 SOL reward\n"
              f"Crust lists your work as accepted. Payment is separate. {ISSUE}")
    if window:
        note = ("BS-01 is accepted. Check your eligibility privately."
                if approved else "BS-01 acceptance is not yet confirmed by this check.")
        alert(OPEN, f"🔔 <b>Crust universal claims are open</b>\n{note}\n"
              f"{PORTAL} · Never pay a fee or share a seed phrase.")
    if window is False and sent.pop(OPEN, None) is not None:
        r.remember(sent, "watch:bs01:closed", now)


def main():
    now = int(time.time())
    sent = json.loads(r.STATE.read_text()) if r.STATE.exists() else {}
    login = os.environ["GITHUB_REPOSITORY_OWNER"]
    approved = window = None
    try:
        approved = accepted(ledger(), login)
    except (RuntimeError, ValueError, KeyError, TypeError):
        print("::warning::BS-01 GitHub ledger unavailable")
    try:
        board = r.fetch(BOARD, {"Cache-Control":"no-cache"})
        if board["repo"] != r.CRUST or not isinstance(board["claims_open"], bool):
            raise ValueError()
        window = opened(board)
        if accepted(board["slots"], login):
            approved = True
    except (RuntimeError, ValueError, KeyError, TypeError):
        print("::warning::Crust public window check unavailable")
    print(f"BS-01 accepted={approved}, universal claims open={window}")
    notify(sent, now, approved, window)
    if os.getenv("STATUS_TEST") == "true" and None not in (approved, window):
        r.send("BS-01 monitor enabled · " + ("accepted" if approved else "acceptance pending")
               + " · universal claims " + ("open" if window else "closed") + ".\n" + ISSUE)


if __name__ == "__main__":
    main()
