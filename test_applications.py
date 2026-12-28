import unittest
from unittest.mock import patch
import applications as a
from test_radar import issue

REPO = "test/project"
BODY = "Request activation. AI disclosure required. No upfront payment. Handle duplicate deliveries."
def sample(**changes):
    return issue(**dict(dict(title="Bounty: API webhook fix $25",body=BODY),**changes))

def commenters(n):
    return [dict(user=dict(login=str(i),type="User"),body="Interested",author_association="NONE") for i in range(n)]

class Applications(unittest.TestCase):
    def test_threshold(self):
        for n in range(5):
            self.assertEqual(bool(a.plan(sample(comments=n),REPO,commenters(n),60,"me")),n<3)
        self.assertFalse(a.plan(sample(comments=1),REPO,commenters(1),60,"0"))
        self.assertFalse(a.plan(sample(comments=2),REPO,commenters(1),60,"me"))

    def test_skip(self):
        for text in ["deposit of $10", "subscribe first", "no bots", "deposit required","do not apply","deadline: 2022-01-01","human only","no AI"]:
            self.assertIsNone(a.plan(sample(body=BODY+" "+text),REPO,[],60,"me"))
        for change in [dict(title="Bounty: poster $20"),dict(assignees=[1]),dict(body="Request activation."),dict(body="AI allowed"),dict(state="closed")]:
            self.assertIsNone(a.plan(sample(**change),REPO,[],60,"me"))

    def test_application_and_tracking(self):
        sent = {}
        with patch.object(a.reputation,"verify",return_value=("https://github.com/test/project/issues/1","a"*88)),patch.object(a,"account",return_value="me"),patch.object(a,"private_api") as api, \
             patch.object(a.r,"github") as gh,patch.object(a.r,"send") as send, \
             patch.object(a.r,"remember",side_effect=lambda s,k,v:s.update({k:v})):
            api.side_effect = [{"login":"me"},{"id":99,"created_at":"2026-12-28T00:00:00Z"},{"login":"me"}]
            gh.side_effect = [sample(comments=2),commenters(2),sample(comments=3),commenters(3)]
            self.assertTrue(a.attempt(REPO,10,60,sent))
            self.assertIn("track:test/project#10@me:2026-12-28T00:00:00Z",sent)
            self.assertIn(a.MARK,api.call_args.args[1]["body"])
            self.assertIn("issuecomment-99",send.call_args.args[0])
            self.assertFalse(a.attempt(REPO,10,60,{}))
            self.assertEqual(api.call_count,3)
