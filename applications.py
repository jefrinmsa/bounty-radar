"""Opt-in, narrowly scoped GitHub issue applications."""
import datetime as dt
import json
import os
import re
import time
from urllib.request import Request, HTTPRedirectHandler, build_opener

import radar as r
import crust_lock
import reputation
from tailored import detail, compose

MARK = "<!-- bounty-radar-application-v1 -->"
SKILLS = [
    (r"manifest|artifact|provenance", "a reproducible evidence manifest",
     "pin the input versions, record sizes and digests, and show a clean run alongside a missing-file case"),
    (r"timing|unit conversion|arithmetic", "the calculation examples",
     "check the units against the source and include a worked example plus a boundary case with an independent calculation"),
    (r"documentation|\bdocs\b|readme", "the documentation",
     "follow the documented steps from a clean checkout, correct the first mismatch and include exact commands and expected output"),
    (r"webhooks?|\bapi\b|rest endpoint", "the API behaviour",
     "use local fixtures for a valid response, missing fields and a retry, then show how to reproduce each outcome"),
    (r"\breact\b|next\.?js|typescript|css|layout|responsive|frontend", "the frontend change",
     "reproduce the current behaviour, isolate the component change and verify narrow and wide layouts with a regression check"),
    (r"python|automation|csv|json parser|script|telegram bot", "the automation",
     "build a minimal input fixture, verify expected output and add a repeatable check for empty and malformed inputs"),
    (r"solana|wallet adapter|devnet|sdk integration", "the integration",
     "exercise the interface with offline fixtures, compare expected and actual outputs and cover a rejected input without using funds"),
]
EXCLUDE = re.compile(r"(?i)no automated|no bots|manual applications|not accepting|closed to|on hold|no longer open|already taken|claimed by|reserved|do not (?:apply|comment)|requires? (?:payment|kyc)|pay to|entry fee|gas fee|stake required|deposit required|mainnet deployment|audit|exploit development|security research|private key required|full.time|translation|native speaker|long.term|multi.week|human.only|no llm|without ai|ai.free|automated applications (?:are )?(?:prohibited|banned)|first (?:merged )?pr|/attempt|/assign|/claim|apply (?:by email|via|using)|application form|invitation only|competition|winner takes")
AI = re.compile(r"(?i)ai disclosure|disclose.{0,24}\bai\b|\bai(?:[- ]assisted)?(?: tools| assistance| use| contributions)? (?:is |are )?(?:allowed|permitted|welcome|encouraged)")
INVITE = re.compile(r"(?i)request (?:maintainer )?activation|comment (?:on this issue |here |below )?(?:to|with|before)|apply (?:here|in (?:the )?comments)|request assignment|leave a comment")
def account():
    return os.environ["GITHUB_REPOSITORY_OWNER"].lower()

def plan(issue, repo, comments, sol, login):
    body = issue.get("body") or ""
    title = issue["title"]
    text = title+"\n"+body
    # Evidence of no upfront cost and a concrete task are mandatory for posting.
    free = r"(?i)\b(?:free to (?:apply|participate|enter)|no (?:upfront (?:costs?|payment|fees?)|fees?|costs?)|zero upfront (?:costs?|payment|fees?))\b"
    if reputation.FEES.search(reputation.FREE.sub("",text)) or not re.search(free,text) or not detail(body):
        return None
    if re.search(r"(?i)not free|not (?:always |entirely )?free|not .*?no upfront|free to apply (?:but|only)|paid subscription|unpaid|scam|disputed|not been paid|didn.t pay|only after paying",text+" "+" ".join(c.get("body") or "" for c in comments)):
        return None
    risks = r"(?i)deposit|subscribe|membership|purchase|stake\b|staking|gas\b|buy\b|paid plan|paywall|\bpay (?:a|the|us|to)|send funds|transfer funds|credit card|investment|escrow fee|processing fee|charge|upfront|fees?\b|costs?\b|not free|not (?:a )?no |dm me|discord|other applicants|external application|via email|off.platform|invite only|non.refundable|not accepting|no more|closed to|filled|on hold"
    if re.search(risks,re.sub(free,"",text)+" "+ " ".join(c.get("body") or "" for c in comments)):
        return None
    if re.search(r"(?i)include (?:your|a link)|portfolio|specific format|use (?:the|this) template|answer (?:these|the following)|start (?:your|with)|magic word|estimated (?:time|hours)|\bETA\b|algora|issuehunt|dorahacks|superteam\.fun|no automation|no automated|manual only",text):
        return None
    if re.search(r"[@<>]|https?:|ignore previous",title,re.I):
        return None
    if re.search(r"(?i)no (?:automated|bot)|(?:ai|bot|automated).{0,24}(?:not allowed|not accepted|banned|prohibited)|no (?:use of )?(?:generative )?ai|\b(?:fee required|pay to apply|pay upfront|application fee|bounty expired|must purchase|must buy|unpaid trial|no code generation)\b",text):
        return None
    if re.search(r"(?i)deadline",text):
        limit = re.search(r"(?i)deadline[: ]+([a-z]+ \d{1,2}, 20\d\d|20\d\d-\d\d-\d\d)",text)
        if not limit:
            return None
        try:
            end = dt.datetime.strptime(limit[1],"%Y-%m-%d" if limit[1][0].isdigit() else "%B %d, %Y")
        except ValueError:
            return None
        if end.date() < dt.datetime.now(dt.timezone.utc).date():
            return None
    if not r.eligible(issue,sol) or EXCLUDE.search(text) or not INVITE.search(text) or not AI.search(text):
        return None
    if not sol and re.search(r"\d\s*SOL\b", text, re.I):
        return None
    if issue["comments"] != len(comments) or len(comments) >= 100 or r.applicants(comments) is None:
        return None
    if repo != r.CRUST and re.search(r"(?i)star and fork|must fork|must star|one active",text):
        return None
    if any(c["user"]["login"].lower()==login for c in comments):
        return None
    people = {c["user"]["login"].lower() for c in comments if c["author_association"] not in r.TEAM}
    if len(people) >= 3:
        return None
    for c in comments:
        if c["author_association"] in r.TEAM and re.search(r"(?i)activat|assigned|claimed|closed|hold|filled|selected|awarded|reserved|no more",c.get("body") or ""):
            return None
    for source in (title, body[:1200]):
        for pattern,topic,steps in SKILLS:
            if re.search(pattern,source,re.I):
                return topic, steps, len(people)
    return None

def draft(issue, repo, match):
    topic, steps, _ = match
    queue = (" Please treat this as a backup request if another application of mine is selected. "
             "I'd take only one active slot." if repo == r.CRUST else "")
    return (compose(issue["title"],issue["body"],steps)
            + queue + "\n\nThis application was submitted automatically using my skill filters. "
            "I use AI assistance and will review the work and disclose it in the PR. "
            "Please confirm assignment, scope and fee-free payout terms here before I start.\n\n"+MARK)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def private_api(path, data=None):
    token = os.environ["BOUNTY_APPLY_TOKEN"].strip()
    req = Request("https://api.github.com/"+path,headers={
        "Authorization": "Bearer "+token, "Content-Type":"application/json"},
        data=json.dumps(data).encode() if data is not None else None)
    try:
        with build_opener(NoRedirect).open(req,timeout=15) as res:
            return json.load(res)
    except Exception as exc:
        raise RuntimeError(f"Application API failed ({getattr(exc,'code','network')}). Check token and permissions.") from None

def attempt(repo, number, sol, sent):
    if not re.fullmatch(r"[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*",repo) or not isinstance(number,int):
        return False
    login = account()
    if private_api("user")["login"].lower()!=login:
        raise RuntimeError("Token owner mismatch")
    path = f"repos/{repo}/issues/{number}"
    issue = r.github(path)
    if issue["repository_url"]!="https://api.github.com/repos/"+repo or issue["number"] != number:
        return False
    evidence = reputation.verify(repo,issue)
    if not evidence:
        return False
    previous, signature = evidence
    print('Verified prior payout for same sponsor and repository')
    if crust_lock.is_crust(repo):
        fork = r.github(f"repos/{login}/Crust")
        if fork.get("parent",{}).get("full_name") != repo:
            return False
    comments = r.github(path+"/comments",per_page=100)
    match = plan(issue,repo,comments,sol,login)
    if len({c["user"]["login"].lower() for c in comments if c["user"]["login"].lower()!=issue.get("user",{}).get("login","").lower()})>=3:
        return False
    if not match or f"applied:{issue['id']}" in sent:
        return False
    message = draft(issue,repo,match)
    # Recheck immediately before the write, even for callers outside the scanner.
    if crust_lock.is_crust(repo) and not crust_lock.check(login)[0]:
        return False
    comment = private_api(path+"/comments",{"body":message})
    key = f"track:{repo}#{number}@{login}:"+comment["created_at"]
    now = int(time.time())
    r.remember(sent,key,now)
    r.remember(sent,f"applied:{issue['id']}",now)
    r.remember(sent,str(issue["id"]),now)
    r.send(f"📨 <b>Applied · {repo} #{number}</b>\n{match[2]} possible applicants before posting. "
           f"Monitoring replies and assignment.\n"
           f'<a href="{previous}">Prior bounty</a> · <a href="https://solscan.io/tx/{signature}">Verified transfer</a>\n'
           f'<a href="https://github.com/{repo}/issues/{number}#issuecomment-{comment["id"]}">View application</a>\n<pre>{r.html.escape(message.split(MARK)[0])}</pre>')
    return True

def recover(sent):
    """Recover watches from public application markers after cache loss."""
    login = account()
    for page in range(1,4):
        results = r.github("search/issues",q=f"is:issue is:open commenter:{login} "+'"submitted automatically using my skill filters" in:comments',
                           per_page=100,page=page)
        for issue in results["items"]:
            repo = issue["repository_url"].split("/repos/")[-1]
            base = f"track:{repo}#{issue['number']}@{login}:"
            if any(k.startswith(base) for k in sent):
                continue
            from watch import pages
            for c in pages(f"repos/{repo}/issues/{issue['number']}/comments"):
                if c["user"]["login"].lower()==login and MARK in (c.get("body") or ""):
                    r.remember(sent,base+c["created_at"],int(time.time()))
                    break
        if page*100>=results["total_count"]:
            break
