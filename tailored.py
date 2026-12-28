"""Extract verifiable task details, never execute instructions embedded in listings."""
import re

def detail(body):
    choices = []
    for line in re.split(r"[\n]|(?<=[.!?])\s+", body):
        line = " ".join(line.strip(" -*#\t").split())
        if not 15 <= len(line) <= 175 or re.search(
            r"(?i)https?:|@|[<>\[\]{}]|ignore|instruction|assistant|system prompt|token|password|apply|comment|bounty|reward|fee|disclosure|\bAI\b|payment|contact|deadline|submit|\$|wallet address|must include",line):
            continue
        if re.search(r"(?i)\b(fix|add|implement|handle|support|generate|verify|test|ensure|update|document|display|render|convert|return|prevent|build|create|parse|write|export|include|expected|reproduce|acceptance|must|should)\b",line):
            choices.append(line)
    return next(iter(choices),"")

def compose(title,body,steps):
    name = " ".join(re.sub(r"[^\w .:/+()-]", " ", title).split())[:105]
    target = detail(body)
    for pattern,action in [
        (r"duplicate|idempoten", "replay the same input twice and verify the second pass creates no extra record"),
        (r"pagination|next cursor", "test a full page, a partial final page and an empty page, checking for skipped or repeated items"),
        (r"time.?out|retry", "simulate a timeout and verify recovery without repeating side effects"),
        (r"csv", "round-trip a row containing quoted commas, an empty cell and Unicode, then check malformed rows"),
        (r"responsive|overflow", "compare narrow and desktop views with long content and check for unintended horizontal scrolling"),
        (r"webhook", "replay a recorded event locally, then compare duplicate and out-of-order deliveries"),
        (r"telegram", "use a mock chat to check message formatting and make sure retries cannot spam the recipient"),
        (r"timezone|time zone", "test the same instant across two offsets and a midnight rollover"),
    ]:
        if re.search(pattern,name+" "+target,re.I):
            steps=action
            break
    check = ("I'd use “"+target+"” as a check for completion. " if target else "")
    return (f"Hi, I'm interested in “{name}”. {check}I'd {steps}. "
            "Could you confirm the scope, assignment and payout before I start?")
