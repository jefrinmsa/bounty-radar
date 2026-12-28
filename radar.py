"""Read public GitHub issues. Send private alerts, never applications."""
import datetime as dt
import html
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

STATE = Path(".radar/sent.json")
TEAM = {"OWNER", "MEMBER", "COLLABORATOR"}
CRUST = "Solizardking/Crust"
MAX_PEOPLE = 2
WINDOW = 7 * 86400
MONEY = re.compile(r"(?i)(?:\$\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(USDC|USD|USDT|SOL)\b)")
BLOCK = re.compile(r"(?i)bounty proposal|bounty alert|funding.{0,20}pending|no committed reward|proposed bounty|no (?:generative )?ai\b|ai.{0,18}(?:forbidden|not (?:permitted|allowed)|prohibited)|human.only|no compensation|unpaid|pay (?:a |an )?(?:fee|deposit)|registration fee|upfront fee|buy credits|must (?:stake|deposit)|bug bounty|penetration test|vulnerability hunting|exploit development")
ASSIGNED = re.compile(r"(?i)activat(?:ed|ing) (?:for|as|@)|officially activated|assigned to @|slot (?:is )?(?:taken|filled|claimed)|approved by the owner|no longer available|bounty (?:closed|cancelled|paid)|please proceed")
PLANS = [
    (r"timing|arithmetic|conversion", "check the documented units against the pinned source and add independently checked calculation examples", "1–3 h"),
    (r"manifest|artifact", "build a portable manifest and test both passing and missing artifacts with local fixtures", "2–4 h"),
    (r"taxonomy|promise.driven", "map each claim to evidence and document the limits with a small reproducible local example", "2–4 h"),
    (r"docs|documentation|readme", "check the existing instructions against the current source and validate the revised examples locally", "1–3 h"),
    (r"api|integration|webhook", "confirm the interface and test a minimal integration using local fixtures for success and error responses", "2–4 h if small"),
    (r"fix|bug|ui|react|css", "reproduce the issue, make a focused fix and verify it with a regression check", "1–4 h if isolated"),
]

def fetch(url, headers=None, data=None):
    try:
        with urlopen(Request(url, headers=headers or {}, data=data), timeout=18) as response:
            return json.load(response)
    except Exception as exc:
        raise RuntimeError("Request failed: " + type(exc).__name__ + " " + str(getattr(exc, "code", ""))) from None

def github(path, **params):
    headers = {"Accept": "application/vnd.github+json"}
    if os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    return fetch("https://api.github.com/" + path + "?" + urlencode(params), headers)

def send(message):
    data = urlencode(dict(chat_id=os.environ["TELEGRAM_CHAT_ID"].strip(), text=message,
                          parse_mode="HTML", disable_web_page_preview="true")).encode()
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    if not fetch("https://api.telegram.org/bot"+token+"/sendMessage", data=data).get("ok"):
        raise RuntimeError("Telegram rejected message")

def price(text, sol):
    for m in MONEY.finditer(text):
        amount = float(m[1] or m[2])
        unit = (m[3] or "USD").upper()
        usd = amount * sol if unit == "SOL" else amount
        if 10 <= usd <= 50 or (unit == "SOL" and not sol and 0.1 <= amount <= 1):
            return f"{amount:g} {unit}" + (f" (~US$ {usd:.2f})" if unit == "SOL" and sol else "")
    return None

def eligible(item, sol):
    if (item.get("pull_request") or item.get("assignees") or item.get("locked")
        or item["state"] != "open" or item["author_association"] not in TEAM):
        return None
    body = item.get("body") or ""
    title = item["title"]
    text = title + "\n" + body
    if re.search(r"(?i)listing-submission|gas to commit|requires? (?:gas|a deposit)|activation invitation|allocated .{0,40}for you|reserved for @|already assigned", text):
        return None
    if re.search(r"(?i)bounty[-_](plaza|bot|board|scout)|floky-board|lateralus-lang|sn-monetization-runtime",item["repository_url"]):
        return None
    if re.search(r"(?i)\w+/[\w.-]+#\d+|\[bounty\].*\[bounty",title):
        return None
    if BLOCK.search(text) or re.search(r"(?i)proposal|bounty.watch|radar|bounty request|bounty scout", title):
        return None
    if not re.search(r"(?i)bounty|reward|payout", text):
        return None
    if any(re.search(r"(?i)claimed|assigned|in.progress|paid.out", x["name"]) for x in item["labels"]):
        return None
    return price(text, sol)

def applicants(comments):
    people = set()
    for c in comments:
        body = c.get("body") or ""
        if c["author_association"] in TEAM:
            if ASSIGNED.search(body) or re.search(r"(?i)approved as your|your (?:one )?active (?:assignment|slot)", body):
                return None
        elif c["user"]["type"] != "Bot" and re.search(
            r"(?i)attempt|claim|activat|assign|request|queue|interested|work on|take this|apply|proposal|my plan|pick this|i.d like|backup", body):
            people.add(c["user"]["login"].lower())
    return len(people)

def alert(repo, issue, reward, count):
    number = issue["number"]
    title = " ".join(issue["title"].split())[:165]
    body = issue.get("body") or ""
    url = f"https://github.com/{repo}/issues/{number}"
    plan, effort = next(((p, t) for pattern,p,t in PLANS if re.search(pattern,title,re.I)),
                        ("confirm the acceptance criteria, implement the smallest scoped change and include reproducible checks", "Unknown — check scope"))
    deadline = re.search(r"(?i)deadline\s*:?\s*([A-Za-z]+ \d{1,2},? 20\d\d|20\d\d-\d\d-\d\d)",body)
    ai = "Disclosure required" if re.search(r"(?i)ai disclosure|disclose.{0,10}ai",body) else "Confirm AI permission first"
    note = "Check your active slot before applying. Star and fork required. " if repo.lower() == CRUST.lower() else ""
    risk = "Unescrowed" if re.search(r"(?i)no escrow|not escrowed",body) else "Payment unverified"
    from tailored import compose
    draft = compose(title,body,plan)+" I use AI assistance. Is that permitted, and is there any upfront cost?"
    return (f"<b>UNVERIFIED · NO APPLICATION SENT</b>\n<b>{html.escape(title)}</b>\n{repo} #{number} · {issue['created_at'][:16].replace('T',' ')} UTC\n"
            f"{reward} · ~{count} applicants · {effort}\n"
            + ("Deadline: "+deadline[1]+"\n" if deadline else "")
            + f"{risk} · {ai}\n{note}Never pay to apply or claim.\n"
            f'<a href="{url}">Read issue</a> · <a href="{url}#new_comment_field">Apply on GitHub</a>\n'
            f"<b>DRAFT · NOT SENT · verify requirements</b>\n<pre>{html.escape(draft)}</pre>")

def discover(since):
    yield from github(f"repos/{CRUST}/issues", state="open", sort="created", direction="desc", since=since, per_page=100)
    for query in ["label:bounty", "bounty in:title"]:
        query += " -repo:bad-antics/lateralus-lang -repo:zhangjiayang6835-cyber/bounty-plaza -repo:Bx1-dev/bounty-board -repo:alfrexo95/bounty-bot"
        # Always cover newest first, rotate overflow pages across runs.
        pages = [1,2] if query.startswith("label:") else [1,2,3]
        for page in pages:
            result = github("search/issues",q=f"is:issue is:open no:assignee comments:<3 created:>={since} "+query,
                            sort="created",order="desc",per_page=100,page=page)
            yield from result["items"]
            if page*100 >= result["total_count"]:
                break
            if page == 1:
                last=min(10,(result["total_count"]+99)//100)
                if last>pages[-1]:
                    pages[-1]+=int(time.time()//300)%(last-pages[-1]+1)

def remember(sent, key, now):
    sent[key] = now
    STATE.parent.mkdir(exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(sent))
    tmp.replace(STATE)
    if os.getenv("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"],"a") as f:
            print("STATE_CHANGED=yes",file=f)

def main():
    live = bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID")) and "--preview" not in sys.argv
    if not live:
        print("Preview only. Telegram secrets missing or preview selected.")
    now = int(time.time())
    since = dt.datetime.fromtimestamp(now-WINDOW, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sent = {k:v for k,v in json.loads(STATE.read_text()).items() if k=="connected" or k.startswith(("watch:","track:","crust-lock:")) or now-v < WINDOW + 86400} if STATE.exists() else {}
    auto = live and bool(os.getenv("BOUNTY_APPLY_TOKEN","").strip()) and os.getenv("AUTO_APPLY")=="enabled"
    print("Auto-apply enabled" if auto else "Auto-apply inactive")
    if live and ("connected" not in sent or os.getenv("TEST_ALERT")=="true"):
        send("✅ <b>Bounty Radar is connected</b>\nFive-minute schedule · GitHub issues up to 7 days old · under 3 visible candidates · prior payout proof required. Auto-apply: "+("on" if auto else "off"))
        remember(sent,"connected",now)
    try:
        sol = float(fetch("https://api.coingecko.com/api/v3/simple/price?ids=solana&vs_currencies=usd")["solana"]["usd"])
    except (RuntimeError,ValueError,KeyError,TypeError):
        sol = 0
    import crust_lock
    crust_ok = auto and crust_lock.report(sent,now,os.getenv("GITHUB_REPOSITORY_OWNER",""))
    seen, candidates = set(), []
    errors = 0
    try:
        for item in discover(since):
            key = str(item["id"])
            if item["created_at"] < since or key in seen or (key in sent and not auto):
                continue
            seen.add(key)
            reward = eligible(item,sol)
            if not reward:
                continue
            repo = item["repository_url"].split("/repos/")[-1]
            if not re.fullmatch(r"[\w.-]+/[\w.-]+",repo):
                continue
            try:
                if item["comments"] > 100:
                    continue
                comments = github(f"repos/{repo}/issues/{item['number']}/comments", per_page=100) if item["comments"] else []
            except RuntimeError as exc:
                print(exc)
                errors += 1
                continue
            n = applicants(comments)
            if n is None or item["comments"] != len(comments):
                continue
            n = max(n,len({c["user"]["login"].lower() for c in comments if c["author_association"] not in TEAM}))
            import reputation
            terms = item["title"]+" "+(item.get("body") or "")
            if reputation.FEES.search(reputation.FREE.sub("",terms)) or any(
                re.search(r"(?i)payment dispute|never paid|not paid|scam|deposit required|fee required", c.get("body") or "") for c in comments):
                continue
            from applications import SKILLS
            if not any(re.search(pattern,item["title"]+" "+(item.get("body") or ""),re.I) for pattern,_,_ in SKILLS):
                continue
            if auto and n is not None and n < 3 and (not crust_lock.is_crust(repo) or crust_ok):
                from applications import plan, attempt, account
                if plan(item,repo,comments,sol,account()):
                    try:
                        if attempt(repo,item["number"],sol,sent):
                            time.sleep(2)
                            continue
                    except RuntimeError as exc:
                        print(exc)
                        errors += 1
                        auto = False
                        send("⚠️ Auto-application could not be confirmed. Check GitHub activity and token permissions.")
            if key in sent:
                continue
            if n is not None and n <= MAX_PEOPLE:
                candidates.append((n, -item["id"], key, alert(repo,item,reward,n)))
    except RuntimeError as exc:
        print(exc)
        errors += 1
    print(f"Scanned {len(seen)} recent issues. {len(candidates)} matches. {errors} source errors.")
    for _,_,key,message in sorted(candidates)[:8]:
        if live:
            time.sleep(1.1)
            send(message)
            remember(sent,key,now)
            if "https://github.com/" in message:
                link=re.search(r'https://github.com/[\w.-]+/[\w.-]+/issues/\d+',message)
                if link:
                    remember(sent,link[0],now)
        else:
            print(message.encode("ascii","replace").decode() if "--preview" in sys.argv else "Match ready")
    if errors:
        raise SystemExit("Incomplete GitHub scan. Retry next run.")

if __name__ == "__main__":
    main()
