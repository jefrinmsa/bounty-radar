import unittest
from unittest.mock import patch
import applications as a
import crust_lock as lock
from test_applications import sample

def slot(**kwargs):
    return dict(dict(slot_id="BS-01",issue=949,contributor="me",status="active"),**kwargs)

def ledger(*rows):
    return dict(schema="crust-bounty-ledger/v1",repo=a.r.CRUST,slots=list(rows))

class LockTests(unittest.TestCase):
    def test_lifecycle(self):
        done=slot(status="accepted",accepted_at="2027-01-01")
        for rows in [[],[slot()],[slot(status="closed")],[slot(status="accepted")],
                     [slot(status="merged")],[done,slot(slot_id="OTHER",issue=123)],
                     [dict(done,contributor="someone")],[done,done]]:
            self.assertFalse(lock.decide(ledger(*rows),"me")[0])
        self.assertTrue(lock.decide(ledger(done),"ME")[0])
        self.assertTrue(lock.decide(ledger(slot(status="paid",paid_at="2027-01-01")),"me")[0])

    def test_payment_hold(self):
        with patch.dict(lock.os.environ, {}, clear=True), patch.object(lock,"assignment_check",return_value=(True,"done")) as ledger_check:
            self.assertFalse(lock.check("me")[0])
            lock.os.environ["CRUST_PAYMENT_HOLD"]="enabled"
            self.assertFalse(lock.check("me")[0])
            ledger_check.assert_not_called()
            lock.os.environ["CRUST_PAYMENT_HOLD"]="released"
            self.assertTrue(lock.check("me")[0])
            ledger_check.return_value=(False,"still active")
            self.assertFalse(lock.check("me")[0])

    def test_fail_closed(self):
        with patch.object(a.r,"fetch",side_effect=[RuntimeError(),{}]):
            for _ in range(2):
                self.assertFalse(lock.assignment_check("me")[0])

    def test_final_write_gate(self):
        for repo,allowed,expected in [(a.r.CRUST,False,False),(a.r.CRUST.lower(),False,False),
                                     (a.r.CRUST,True,True),("test/project",False,True)]:
            x=sample(repository_url="https://api.github.com/repos/"+repo)
            with patch.object(a.reputation,"verify",return_value=("https://github.com/test/project/issues/1","a"*88)),patch.object(a,"account",return_value="me"),patch.object(a,"private_api") as api, patch.object(a.r,"github") as gh, patch.object(a.r,"send"), patch.object(a.r,"remember"), patch.object(lock,"check",return_value=(allowed,"test")) as check:
                api.side_effect=[{"login":"me"},{"created_at":"now","id":4}]
                gh.side_effect=[x]+([{"parent":{"full_name":repo}}] if lock.is_crust(repo) else [])+[[]]
                self.assertEqual(a.attempt(repo,10,60,{}),expected)
                self.assertEqual(api.call_count,1+int(expected))
                self.assertEqual(check.called,lock.is_crust(repo))

    def test_transitions(self):
        sent={}
        with patch.object(lock,"check",side_effect=[(False,"active"),(False,"active"),(True,"done")]), patch.object(a.r,"send") as send, patch.object(a.r,"remember",side_effect=lambda s,k,v:s.update({k:v})):
            for i in range(3):
                lock.report(sent,i,"me")
            self.assertEqual(send.call_count,2)
            self.assertIn("ELIGIBLE",send.call_args.args[0])

    def test_review(self):
        pr=dict(user=dict(login="me"),number=1000,title="BS-01",head=dict(ref="branch"),created_at="2027",state="open")
        review=dict(user=dict(login="owner"),id=123,state="CHANGES_REQUESTED",body="Please fix")
        with patch.object(a.r,"github",return_value=[pr]),patch("watch.pages",side_effect=[[review],[],[]]),patch.object(a.r,"send") as send,patch.object(a.r,"remember"),patch("crust_lock.time.sleep"):
            lock.reviews("me","2026",{})
            self.assertIn("changes requested",send.call_args.args[0])
