"""Crust's official ledger owns the lock. Cache stores notification history only."""
import html
import re
import os
import time
import radar as r

def is_crust(repo):
    return repo.casefold() == r.CRUST.casefold()

def decide(data, login):
    if not login or data["schema"] != "crust-bounty-ledger/v1" or data["repo"] != r.CRUST:
        return False, "unrecognized ledger or account"
    slots = data["slots"]
    original = [x for x in slots if x["slot_id"] == "BS-01" and x["issue"] == 949]
    if len(original) != 1 or (original[0]["contributor"] or "").lower() != login.lower():
        return False, "BS-01 ownership unverified"
    for x in slots:
        if (x["contributor"] or "").lower() == login.lower():
            if x["status"] not in ("accepted", "paid"):
                return False, "active or pending assignment"
            if not (x.get("accepted_at") or x.get("paid_at")):
                return False, "completion not confirmed"
    return True, "BS-01 completed, no active slots"

def check(login):
    # Missing/unavailable variables must never silently lift the payout hold.
    if os.getenv("CRUST_PAYMENT_HOLD") != "released":
        return False, "payment verification hold, manual release required"
    return assignment_check(login)

def assignment_check(login):
    try:
        headers = {"Accept":"application/vnd.github.raw+json","Cache-Control":"no-cache"}
        if os.getenv("GH_TOKEN"):
            headers["Authorization"] = "Bearer "+os.environ["GH_TOKEN"]
        data = r.fetch("https://api.github.com/repos/"+r.CRUST+"/contents/bounties/ledger.json",headers)
        return decide(data,login)
    except (RuntimeError,KeyError,ValueError,TypeError,AttributeError):
        return False, "ledger unavailable or invalid"

def report(sent,now,login):
    allowed, reason = check(login)
    state = "ELIGIBLE" if allowed else "PAUSED"
    print(f"Crust applications: {state} ({reason}). Other repositories: normal filters.")
    key = "crust-lock:"+state+(":payment" if "payment verification hold" in reason else "")
    if key not in sent:
        try:
            r.send(f"<b>Crust applications · {state}</b>\n{reason}. Other repositories keep their usual filters. "
                   '<a href="https://github.com/Solizardking/Crust/issues/949">BS-01</a>')
            for old in list(sent):
                if old.startswith("crust-lock:"):
                    del sent[old]
            r.remember(sent,key,now)
        except RuntimeError:
            print("::warning::Crust lock notification failed")
    return allowed

def reviews(login, since, sent):
    """Watch the applicant's BS-01 PR, including reviews after it closes."""
    path = "repos/"+r.CRUST
    pulls = r.github(path+"/pulls",state="all",sort="updated",direction="desc",per_page=100)
    count=0
    for pr in pulls:
        if pr["user"]["login"].lower()!=login.lower() or pr["created_at"]<since:
            continue
        if not re.search(r"(?i)\bBS[-_ ]?01\b|#949\b|/issues/949\b",pr["title"]+" "+(pr.get("body") or "")+" "+pr["head"]["ref"]):
            continue
        n=int(pr["number"])
        count+=1
        url=f"https://github.com/{r.CRUST}/pull/{n}"
        def notify(key,label,body,anchor=""):
            key=f"watch:bs01-pr:{n}:"+key
            if key in sent:
                return
            r.send(f"<b>BS-01 PR #{n} · {label}</b>\n{html.escape(body[:1200])}\n"
                   f'<a href="{url}{anchor}">Open pull request</a>')
            r.remember(sent,key,int(time.time()))
            time.sleep(1.1)
        state="merged" if pr.get("merged_at") else pr["state"]
        notify(state,state,"Crust's ledger determines when applications resume.")
        from watch import pages
        for endpoint,anchor in [(f"pulls/{n}/reviews","pullrequestreview-"),(f"pulls/{n}/comments","discussion_r"),(f"issues/{n}/comments","issuecomment-")]:
            for item in pages(path+"/"+endpoint):
                author=(item.get("user") or {}).get("login","")
                if author.lower()==login.lower() or not author or item.get("user",{}).get("type")=="Bot":
                    continue
                label=item.get("state","comment").replace("_"," ").lower()
                ident=anchor+str(item["id"])
                notify(ident+":"+label+":"+str(item.get("updated_at","")),html.escape(label),
                       "@"+author+"\n"+(item.get("body") or ""), "#"+ident)
    print(f"BS-01 pull requests monitored: {count}")
