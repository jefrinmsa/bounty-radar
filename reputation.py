"""Require independently checkable same-sponsor payment history before posting."""
import datetime as dt
import re
import time
from decimal import DecimalException
import payouts
import radar as r

LINK = re.compile(r"https://solscan\.io/tx/([1-9A-HJ-NP-Za-km-z]{64,88})(?![\w?])")
AMOUNT = re.compile(r"(?i)(?<![\w.,-])(\d{1,8}(?:\.\d{1,9})?)\s*(SOL|USDC)\b")
RISK = re.compile(r"(?i)\b(?:unpaid|scam|dispute|refund|fake|testnet|devnet|never|not|didn.t|hasn.t|haven.t|pending|waiting|missing|failed|reversed|unconfirmed)\b")
FEES = re.compile(r"(?i)\b(?:deposits?|fees?|gas|purchases?|subscribe|stakes?|staking|membership|buy|paid plan|paywall|pay first|send (?:us|funds)|pay to|invest|collateral|bond required|non.refundable|paid access|registration charge|premium account|upfront|must pay|need to pay|requires? payment|application costs?)\b")
FREE = re.compile(r"(?i)\b(?:free to (?:apply|participate|enter)|no (?:upfront (?:costs?|payment|fees?)|fees?|costs?)|zero upfront (?:costs?|payment|fees?))\b")


def paid_record(repo, old, comments, sponsor):
    # Both accounts must refer to the same mainnet receipt.
    if not any(c["user"]["id"] == sponsor for c in comments):
        return None
    if len(comments) != old["comments"] or any(RISK.search(c.get("body") or "") for c in comments):
        return None
    prices = AMOUNT.findall(old["title"])
    if len(prices) != 1:
        return None
    amount, asset = prices[0]
    winners = {u["id"]:u["login"] for u in old["assignees"] if u["id"] != sponsor}
    for c in comments:
        body = c.get("body") or ""
        if c["user"]["id"] != sponsor or not re.search(r"(?i)\b(?:paid|sent|transferred)\b",body):
            continue
        links = LINK.findall(body)
        if len(links)!=1:
            continue
        sig = links[0]
        for reply in comments:
            name = winners.get(reply["user"]["id"])
            text = reply.get("body") or ""
            if not name or not re.search(r"@"+re.escape(name)+r"(?![\w-])",body,re.I):
                continue
            if sig not in LINK.findall(text) or not re.search(r"(?i)\b(?:i (?:have )?received|payment received|received the (?:payment|bounty)|payout received)\b",text):
                continue
            if reply["created_at"] < c["created_at"] or reply["user"].get("type")!="User":
                continue
            tx = payouts.transaction(sig)
            if tx["blockTime"] > time.time() or tx["blockTime"] < dt.datetime.fromisoformat(old["created_at"].replace("Z","+00:00")).timestamp():
                continue
            if payouts.match(dict(tx_signature=sig,paid_at=c["created_at"],paid_amount=amount,
                                  paid_asset=asset.upper(),reward_sol=amount),tx):
                return f'https://github.com/{repo}/issues/{old["number"]}',sig
    return None


def verify(repo, issue):
    try:
        age = time.time()-dt.datetime.fromisoformat(issue["created_at"].replace("Z","+00:00")).timestamp()
        if not 0 <= age <= r.WINDOW:
            return None
        sponsor = issue["user"]["id"]
        rows = r.github(f"repos/{repo}/issues",state="closed",sort="updated",direction="desc",per_page=100)
        checked = 0
        for old in rows:
            if (old.get("pull_request") or old["user"]["id"]!=sponsor or old["author_association"] not in r.TEAM
                or old["number"]==issue["number"] or old["state"]!="closed" or old.get("state_reason")!="completed"
                or not old["assignees"] or not 2<=old["comments"]<100 or not AMOUNT.search(old["title"])
                or not re.search(r"(?i)bounty|reward",old["title"]+" "+(old.get("body") or ""))):
                continue
            comments=r.github(f"repos/{repo}/issues/{old['number']}/comments",per_page=100)
            proof=paid_record(repo,old,comments,sponsor)
            if proof:
                return proof
            checked+=1
            if checked>=5:
                break
    except (RuntimeError,AttributeError,KeyError,IndexError,ValueError,TypeError,DecimalException):
        print("::warning::Incomplete payout evidence, no automatic application")
    return None
