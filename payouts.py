"""Read-only Crust ledger / Solana mainnet reconciliation. No wallet or signing."""
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
import html
import json
import os
import re
import time

import radar as r

START = datetime.fromisoformat("2026-12-30T00:00:00+05:30").timestamp()
END = datetime.fromisoformat("2027-01-01T00:00:00+00:00").timestamp()
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SYSTEM = "11111111111111111111111111111111"
TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
HOSTS = ("https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com")
SIG = re.compile(r"[1-9A-HJ-NP-Za-km-z]{64,88}")


def rpc(method, params):
    payload = json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)).encode()
    for host in HOSTS:
        try:
            response = r.fetch(host, {"Content-Type":"application/json"}, payload)
            if response.get("result") is not None:
                return response["result"]
        except RuntimeError:
            continue
    raise RuntimeError("Mainnet result unavailable")


def transaction(sig):
    return rpc("getTransaction", [sig, dict(commitment="finalized", encoding="jsonParsed",
                                             maxSupportedTransactionVersion=1)])


def match(row, tx):
    meta = tx["meta"]
    message = tx["transaction"]["message"]
    if meta["err"] is not None or tx["transaction"]["signatures"][0] != row["tx_signature"]:
        return False
    paid = datetime.fromisoformat(row["paid_at"].replace("Z", "+00:00"))
    if not paid.tzinfo or abs(tx["blockTime"] - paid.timestamp()) > 86400:
        return False
    asset = row["paid_asset"]
    amount = Decimal(str(row["paid_amount"]))
    if not amount.is_finite() or amount <= 0 or asset not in ("SOL","USDC"):
        return False
    if asset == "SOL" and amount != Decimal(str(row["reward_sol"])):
        return False
    units = amount * (10**9 if asset == "SOL" else 10**6)
    keys = [k["pubkey"] for k in message["accountKeys"]]
    for ix in message["instructions"]:
        parsed = ix.get("parsed")
        if not isinstance(parsed, dict) or parsed.get("type") not in ("transfer","transferChecked"):
            continue
        info = parsed["info"]
        if info.get("source") == info.get("destination"):
            continue
        if asset == "SOL" and ix["programId"] == SYSTEM and info.get("lamports") == units:
            i = keys.index(info["destination"])
            if meta["postBalances"][i] - meta["preBalances"][i] == units:
                return True
        if asset == "USDC" and ix["programId"] == TOKEN and info.get("mint", USDC) == USDC:
            if int(info.get("amount") or info["tokenAmount"]["amount"]) != units:
                continue
            i = keys.index(info["destination"])
            def balance(rows):
                return next((int(b["uiTokenAmount"]["amount"]) for b in rows
                             if b["accountIndex"] == i and b["mint"] == USDC), 0)
            if balance(meta["postTokenBalances"]) - balance(meta["preTokenBalances"]) == units:
                return True
    return False


def ledger():
    headers = {"Accept":"application/vnd.github.raw+json","Cache-Control":"no-cache"}
    if os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer "+os.environ["GH_TOKEN"]
    data = r.fetch("https://api.github.com/repos/"+r.CRUST+"/contents/bounties/ledger.json",headers)
    if data["repo"] != r.CRUST or data["schema"] != "crust-bounty-ledger/v1":
        raise ValueError("Unexpected Crust ledger")
    return data["slots"]


def scan(rows, sent, now):
    counts = Counter(x.get("tx_signature") for x in rows)
    pending = [x for x in rows if x.get("status")=="paid" and x.get("tx_signature")
               and "watch:payout:"+x["tx_signature"] not in sent]
    print(f"Crust ledger: {len(rows)} slots, {len(pending)} new signed payout records")
    for row in pending:
        sig = row["tx_signature"]
        try:
            if counts[sig]!=1 or not SIG.fullmatch(sig) or not match(row, transaction(sig)):
                print("::warning::Unmatched or ambiguous receipt, withholding payment alert")
                continue
        except (RuntimeError, ValueError, KeyError, TypeError, IndexError, InvalidOperation, AttributeError):
            print("::warning::Receipt could not be verified, retry next run")
            continue
        slot = html.escape(row["slot_id"])
        amount = html.escape(str(row["paid_amount"]))
        r.send(f"<b>Crust · finalized transfer matched</b>\n{slot} · {amount} {row['paid_asset']}\n"
               "Crust lists this as paid. Amount and recipient balance change verified on Solana. "
               "Wallet identity is private. Crust applications remain paused for review.\n"
               f'<a href="https://solscan.io/tx/{sig}">View on Solscan</a> · '
               '<a href="https://github.com/Solizardking/Crust/blob/main/BOUNTIES.md">Crust board</a>')
        r.remember(sent,"watch:payout:"+sig,now)
        time.sleep(1.1)


def main():
    now = int(time.time())
    if os.getenv("TEST_ALERT") == "true":
        rows = ledger()
        sig = "3k2Gy87NNxvk3dLadaXcMgwjk9WyxC3JHuNc7DwPmxL4oshAXeNvbrqDYMXcGMrJHiuEbU5ij3XswS9bDcyRqHEH"  # public transport probe only
        if transaction(sig)["transaction"]["signatures"][0] != sig:
            raise RuntimeError("Mainnet read check failed")
        print(f"Read-only mainnet test successful, {len(rows)} ledger entries")
        r.send("Test only · Crust payment monitor connected to Solana mainnet. No payment is being reported.")
    if START <= now < END:
        sent = json.loads(r.STATE.read_text()) if r.STATE.exists() else {}
        scan(ledger(),sent,now)
    else:
        print("Crust payout checks scheduled for Dec 30–31 2026 (IST and UTC)")


if __name__ == "__main__":
    main()
