"""Watch a submitted application independently of discovery criteria."""
import html
import json
import os
import re
import time
from radar import STATE, TEAM, github, remember, send

def pages(path, **params):
    page = 1
    while True:
        items = github(path, page=page, per_page=100, **params)
        yield from items
        if len(items) < 100:
            return
        page += 1

def watch(config):
    match = re.fullmatch(r"([\w.-]+/[\w.-]+)#(\d+)@([\w-]+):(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)", config.strip())
    if not match:
        raise ValueError("Invalid ISSUE_WATCH format")
    repo, number, username, since = match.groups()
    path = f"repos/{repo}/issues/{number}"
    url = f"https://github.com/{repo}/issues/{number}"
    issue = github(path)
    owner = issue["user"]["login"].lower()
    sent = json.loads(STATE.read_text()) if STATE.exists() else {}
    prefix = f"watch:{issue['id']}:"
    def notify(key, title, body, link):
        if prefix+key in sent:
            return
        send(f"<b>{title}</b>\n{repo} #{number}\n{html.escape(body[:1600])}\n"
             f'<a href="{link}">Open on GitHub</a>')
        remember(sent, prefix+key, int(time.time()))
        time.sleep(1.1)

    assigned = any(u["login"].lower() == username.lower() for u in issue["assignees"])
    if assigned:
        notify("assigned", "✅ GitHub assigned this bounty to you",
               "Check the maintainer's activation and payment terms before starting.", url)
    elif sent.pop(prefix+"assigned", None) is not None:
        remember(sent, prefix+"changed", int(time.time()))

    count = 0
    for c in pages(path+"/comments", since=since):
        author = c["user"]["login"]
        if author.lower() != owner and c["author_association"] not in TEAM:
            continue
        count += 1
        body = c.get("body") or ""
        tag = "Maintainer update"
        if re.search(r"(?<![\w-])"+re.escape(username)+r"(?![\w-])",body,re.I):
            tag = "🔔 Maintainer mentioned you"
            if re.search(r"(?i)\b(selected|approved|assigned|activated|please proceed|go ahead)\b",body):
                tag = "🔔 Possible selection · read maintainer reply"
        if c["updated_at"] != c["created_at"]:
            tag += " (edited)"
        notify(f"comment:{c['id']}:{c['updated_at']}", tag, "@"+author+"\n"+body,
               url+"#issuecomment-"+str(c["id"]))
    print(f"Application watch checked: {count} maintainer updates, assigned to applicant: {assigned}")

def monitor():
    from applications import recover
    sent = json.loads(STATE.read_text()) if STATE.exists() else {}
    failed = False
    configs = {os.environ.get("ISSUE_WATCH","")}
    if "connected" not in sent or time.time()-sent.get("recovered",0)>21600:
        try:
            recover(sent)
            remember(sent,"recovered",int(time.time()))
        except RuntimeError:
            print("Watch recovery failed")
            failed = True
    configs.update(k[6:] for k in sent if k.startswith("track:"))
    for config in sorted(configs-{""}):
        try:
            watch(config)
        except RuntimeError:
            print("Watch request failed")
            failed = True
    config = os.getenv("ISSUE_WATCH","")
    if config.lower().startswith("solizardking/crust#949@"):
        from crust_lock import reviews
        login,since = config.split("@",1)[1].split(":",1)
        try:
            reviews(login,since,json.loads(STATE.read_text()) if STATE.exists() else {})
        except RuntimeError:
            print("::warning::BS-01 pull request check unavailable")
    from po_evid_watch import monitor as monitor_po_evid
    if not monitor_po_evid():
        failed = True
    if failed:
        raise SystemExit("Incomplete watch check")

if __name__ == "__main__":
    monitor()
