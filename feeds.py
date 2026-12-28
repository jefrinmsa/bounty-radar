"""Additional public sources. No application token, no automatic platform submissions."""
import datetime as dt
import html
import json
import os
import re
import time
from urllib.request import urlopen, Request
import radar as r
from applications import SKILLS
from tailored import compose

HEADERS={"User-Agent":"BountyRadar/1.0 (+https://github.com/jefrinmsa/bounty-radar)"}

def page(url):
    with urlopen(Request(url,headers=HEADERS), timeout=9) as res:
        return res.read(4000000).decode()

def fresh(date,now):
    return 0 <= now-dt.datetime.fromisoformat(date.replace("Z","+00:00")).timestamp() < r.WINDOW

def superteam(now):
    rows = r.fetch("https://earn.superteam.fun/api/listings", HEADERS)
    if not isinstance(rows,list):
        raise ValueError()
    for row in rows[:12]:
        slug = row["slug"]
        if not re.fullmatch("[a-zA-Z0-9_-]+",slug) or row.get("isPro") or row["status"]!="OPEN":
            continue
        count = row["_count"]["Submission"]
        if count is None or count>=3:
            continue
        url = "https://superteam.fun/earn/listing/"+slug+"/"
        m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>',page(url),re.S)
        if not m:
            raise ValueError()
        x = json.loads(m[1])["props"]["pageProps"]["listing"]
        if (not x["isPublished"] or x["isPrivate"] or x["isPro"] or x["status"]!="OPEN" or
            x["region"] not in ("Global","India") or not fresh(x["publishedAt"],now)
            or not x["rewardAmount"] or x["isWinnersAnnounced"] or
            dt.datetime.fromisoformat(x["deadline"].replace("Z","+00:00")).timestamp()<=now):
            continue
        body=html.unescape(re.sub("<[^>]+>"," ",x["description"]))
        yield url,x["title"],body,f'{count} submissions, applicant count unknown · {x["rewardAmount"]} {x["token"]} listed · {x["agentAccess"]}'

def issuehunt(now):
    raw=page("https://oss.issuehunt.io/issues").split("__NEXT_DATA__ = ",1)[1]
    rows=json.JSONDecoder().raw_decode(raw)[0]["props"]["pageProps"]["issues"]
    for row in rows:
        if (row["status"]=="ready" and row["githubState"]=="open" and row["depositAmount"]>0
            and row.get("fundedAt") and fresh(row["fundedAt"],now) and not row["pullRequestCount"]):
            repo=row["repositoryOwnerName"]+"/"+row["repositoryName"]
            if re.fullmatch(r"[\w.-]+/[\w.-]+",repo):
                yield from linked(r.github(f'repos/{repo}/issues/{int(row["number"])}'),now,"IssueHunt")

def linked(x,now,source):
    if not fresh(x["created_at"],now) or x["state"]!="open" or x["assignees"] or x["locked"] or x["comments"]>=3:
        return
    repo=x["repository_url"].split("/repos/")[-1]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+",repo):
        return
    url=f'https://github.com/{repo}/issues/{int(x["number"])}'
    body=x.get("body") or ""
    if source!="IssueHunt" and (x["author_association"] not in r.TEAM or not r.MONEY.search(x["title"]+body)):
        return
    yield url,x["title"],body,f'{x["comments"]} GitHub comments, platform applicant count unknown'

def mentions(domain,now):
    since=dt.datetime.fromtimestamp(now-r.WINDOW,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results=r.github("search/issues",q=f'is:open is:issue no:assignee created:>={since} "{domain}" in:body',per_page=100)
    for x in results["items"]:
        if domain in (x.get("body") or "").lower() and re.search("bounty|reward",x["title"]+(x.get("body") or ""),re.I):
            yield from linked(x,now,domain)

def main():
    now=int(time.time())
    sent=json.loads(r.STATE.read_text()) if r.STATE.exists() else {}
    live=bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))
    import reputation
    sources={"Superteam":superteam,"IssueHunt":issuehunt}
    for domain in ("algora.io","dorahacks.io","issuehunt.io","superteam.fun"):
        sources[domain+" via GitHub"]=lambda t,d=domain:mentions(d,t)
    for name,source in sources.items():
        try:
            hits=0
            for url,title,body,info in source(now):
                text=title+" "+body
                if url in sent or reputation.FEES.search(reputation.FREE.sub("",text)) or r.BLOCK.search(text) or re.search(r"(?i)deposit required|stake required|must buy|entry fee|subscription required|bounty digest|bounty board",text):
                    continue
                steps=next((steps for pattern,_,steps in SKILLS if re.search(pattern,text,re.I)),None)
                if not steps:
                    continue
                hits+=1
                draft=compose(title,body,steps)+" Is AI assistance permitted and is participation free?"
                msg=(f"<b>UNVERIFIED · NOT SENT · {name}</b>\n{html.escape(title[:155])}\n{html.escape(info)}\n"
                     f'Check costs and rules before applying. <a href="{url}">Read listing</a>\n'
                     f"Private draft for review only\n<pre>{html.escape(draft)}</pre>")
                if live:
                    r.send(msg)
                    r.remember(sent,url,now)
                    time.sleep(1.1)
            print(name,"checked, matches",hits)
        except Exception as exc:
            print("::warning::"+name+" unavailable: "+type(exc).__name__+" "+str(getattr(exc,"code","")))

if __name__=="__main__":
    main()
