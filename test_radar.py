import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import radar as r

def issue(**changes):
    return dict(dict(id=1, number=10, state="open", author_association="OWNER",
                     title="Timing documentation bounty $25", labels=[], comments=0,
                     body="AI disclosure required.", repository_url="https://api.github.com/repos/test/project",
                     created_at="2099-01-01T00:00:00Z"), **changes)

class TestRadar(unittest.TestCase):
    def test_filters(self):
        self.assertEqual(r.price("0.25 SOL",60),"0.25 SOL (~US$ 15.00)")
        for bad in (dict(author_association="NONE"),dict(assignees=[{}]),dict(state="closed"),
                    dict(title="Bounty proposal $20"),dict(title="Bounty $5"),
                    dict(title="Bounty $100"),dict(body="This is an activation invitation"),
                    dict(body="HYPE gas to commit"),dict(body="No AI"),dict(body="Requires a deposit")):
            self.assertIsNone(r.eligible(issue(**bad),60),bad)

    def test_applicants(self):
        c = dict(author_association="NONE",user=dict(type="User",login="a"),body="May I apply?")
        self.assertEqual(r.applicants([c,c]),1)
        for text in ["Approved as your one active assignment","Officially activated for @a"]:
            self.assertIsNone(r.applicants([c,dict(author_association="OWNER",body=text)]))

    def test_escape(self):
        m = r.alert("test/project",issue(title="<b>test &"),"$25",1)
        self.assertIn("&lt;b&gt;test &amp;",m)
        self.assertIn("https://github.com/test/project/issues/10#new_comment_field",m)

    def test_delivery(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(r,"STATE",Path(tmp)/"sent.json"), \
             patch.dict(os.environ,dict(TELEGRAM_BOT_TOKEN="mock",TELEGRAM_CHAT_ID="mock"),clear=True), \
             patch.object(r,"discover",return_value=[issue(),issue(),issue(id=2,created_at="2002")]), \
             patch.object(r,"fetch",return_value={"solana":{"usd":60}}), \
             patch.object(r.time,"sleep"), patch.object(r,"send") as send:
            send.side_effect = [None, RuntimeError("offline")]
            with self.assertRaises(RuntimeError):
                r.main()
            send.side_effect = None
            r.main()
            r.main()
            self.assertEqual(send.call_count,3)
