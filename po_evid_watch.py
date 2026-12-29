"""Read-only Telegram watch for Jefrin's PO-EVID-02 submission."""
import hashlib
import html
import json
import re
import time

import radar as r
from payouts import ledger
from watch import pages

PR = 1155
ISSUE = 1146
LOGIN = "jefrinmsa"
SLOT = "PO-EVID-02"
PATH = "repos/" + r.CRUST
BASE = "https://github.com/" + r.CRUST
PR_URL = f"{BASE}/pull/{PR}"
ISSUE_URL = f"{BASE}/issues/{ISSUE}"
PREFIX = f"watch:po-evid-02-pr:{PR}:"
SINCE = "2026-12-29T17:52:37Z"


def notify(sent, key, label, body, url):
    key = PREFIX + key
    if key in sent:
        return
    r.send(f"<b>{SLOT} PR #{PR} · {html.escape(label)}</b>\n"
           f"{html.escape(body[:1400])}\n<a href=\"{url}\">Open on GitHub</a>")
    r.remember(sent, key, int(time.time()))
    time.sleep(1.1)


def maintainer(item):
    user = item.get("user") or {}
    author = (user.get("login") or "").casefold()
    return bool(author and author != LOGIN and user.get("type") != "Bot" and
                (author == "solizardking" or item.get("author_association") in r.TEAM))


def comment(sent, item, kind, url, *, issue=False):
    if not maintainer(item):
        return
    stamp = item.get("updated_at") or item.get("submitted_at") or item.get("created_at") or ""
    if stamp < SINCE:
        return
    body = item.get("body") or ""
    if issue and not re.search(r"(?i)(?<![\w-])jefrinmsa(?![\w-])|#1155\b|/pull/1155\b", body):
        return
    state = item.get("state", "").upper()
    label = {"CHANGES_REQUESTED": "Changes requested", "APPROVED": "Review approved", "DISMISSED": "Review dismissed"}.get(state, "Maintainer reply")
    digest = hashlib.sha256((state + "\0" + body).encode()).hexdigest()[:16]
    key = f"{kind}:{item['id']}:{stamp}:{digest}"
    notify(sent, key, label, "@" + item["user"]["login"] + "\n" + (body or label), url + str(item["id"]))


def check_pr(sent):
    pr = r.github(f"{PATH}/pulls/{PR}")
    if pr.get("number") != PR or (pr.get("user") or {}).get("login", "").casefold() != LOGIN:
        raise ValueError("Unexpected pull request identity")
    if pr.get("merged") is True or pr.get("merged_at"):
        notify(sent, "merged", "Merged", "Your pull request was merged. Bounty acceptance and payout are separate.", PR_URL)
    elif pr.get("state") == "closed":
        notify(sent, "closed", "Closed without merge", "Your pull request was closed. Check the maintainer's decision.", PR_URL)
    for endpoint, kind, url in (
        (f"pulls/{PR}/reviews", "review", PR_URL + "#pullrequestreview-"),
        (f"pulls/{PR}/comments", "inline", PR_URL + "#discussion_r"),
        (f"issues/{PR}/comments", "pr-comment", PR_URL + "#issuecomment-"),
        (f"issues/{ISSUE}/comments", "issue-comment", ISSUE_URL + "#issuecomment-"),
    ):
        for item in pages(PATH + "/" + endpoint):
            comment(sent, item, kind, url, issue=kind == "issue-comment")


def check_acceptance(sent):
    rows = [row for row in ledger() if row.get("slot_id") == SLOT and row.get("issue") == ISSUE
            and (row.get("contributor") or "").casefold() == LOGIN]
    if len(rows) == 1 and rows[0].get("status") in ("accepted", "paid"):
        notify(sent, "accepted", "Bounty officially accepted", "The canonical Crust ledger lists your PO-EVID-02 bounty as accepted. Reward: 0.25 SOL equivalent. Payment is separate.", ISSUE_URL)


def monitor():
    sent = json.loads(r.STATE.read_text()) if r.STATE.exists() else {}
    failed = False
    for check in (check_pr, check_acceptance):
        try:
            check(sent)
        except (RuntimeError, KeyError, ValueError, TypeError, AttributeError):
            print(f"::warning::PO-EVID-02 {check.__name__} unavailable")
            failed = True
    if not failed:
        notify(sent, "enabled", "Monitoring enabled", "Watching maintainer replies, review changes, merge and official bounty acceptance.", PR_URL)
    print(f"PO-EVID-02 PR #{PR} monitor checked; incomplete={failed}")
    return not failed
