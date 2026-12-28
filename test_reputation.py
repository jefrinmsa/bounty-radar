import datetime as dt
import unittest
from unittest.mock import patch

import applications as a
import reputation as v
from test_applications import sample, commenters, REPO, BODY
import test_payouts


class SponsorTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime.now(dt.timezone.utc)
        self.issue = sample(user={"id":1,"login":"sponsor"}, created_at=self.now.isoformat())
        self.old = dict(number=8, user={"id":1}, author_association="OWNER",state="closed",
                        state_reason="completed",comments=2,created_at="2025-01-01T00:00:00Z",
                        title="Python bounty 0.25 SOL",assignees=[dict(id=2,login="dev")])
        link="https://solscan.io/tx/"+"a"*88
        self.comments=[
            dict(user=dict(id=1),body="Paid @dev "+link,created_at="2026-01-01T00:00:00Z"),
            dict(user=dict(id=2,type="User"),body="Payment received "+link,created_at="2026-01-01T00:05:00Z")]
        fixture=test_payouts.Payments()
        fixture.setUp()
        self.tx=fixture.tx
        self.tx["blockTime"]=1767225600

    def attempt(self, count=0):
        self.issue["comments"]=count
        with patch.object(a,"account",return_value="me"),patch.object(a,"private_api") as api, \
             patch.object(a.r,"github",side_effect=[self.issue,[self.old],self.comments,commenters(count)]), \
             patch.object(v.payouts,"transaction",return_value=self.tx),patch.object(a.r,"send"),patch.object(a.r,"remember"):
            api.side_effect=[{"login":"me"},dict(id=22,created_at="test")]
            ok=a.attempt(REPO,10,60,{})
            self.assertEqual(api.call_count,1+int(ok))
            return ok

    def test_success_and_limit(self):
        self.assertTrue(self.attempt(2))
        self.assertFalse(self.attempt(3))

    def test_mismatch(self):
        self.tx["meta"]["postBalances"]=[1000]
        self.assertFalse(self.attempt())

    def test_no_winner_receipt(self):
        self.comments[1]["body"]="Thanks"
        self.assertFalse(self.attempt())

    def test_wrong_sponsor(self):
        self.old["user"]["id"]=9
        self.assertFalse(self.attempt())

    def test_stale(self):
        self.issue["created_at"]=(self.now-dt.timedelta(days=8)).isoformat()
        self.assertFalse(self.attempt())

    def test_unknown_or_paid_entry(self):
        for body in [BODY+" Pay a deposit",BODY+" Must pay $5",BODY.replace("No upfront payment.","")]:
            self.issue["body"]=body
            self.assertFalse(self.attempt())

    def test_unverified_message(self):
        self.assertIn("UNVERIFIED",a.r.alert(REPO,self.issue,"25 USD",1))
