import unittest
from unittest.mock import patch
import feeds
import applications as a
from test_applications import sample, BODY, REPO

class PlatformTests(unittest.TestCase):
    def test_cost_and_details(self):
        for text in [BODY.replace("No upfront payment.",""), BODY+" Must buy credits.", BODY+" Apply via Discord.", BODY.split("Handle")[0]]:
            self.assertIsNone(a.plan(sample(body=text),REPO,[],60,"me"))
        x=sample()
        msg=a.draft(x,REPO,a.plan(x,REPO,[],60,"me"))
        self.assertIn("Handle duplicate deliveries",msg)
        self.assertIn("second pass",msg)
    def test_exclude_crowded(self):
        with patch("feeds.r.fetch",return_value=[dict(slug="test",status="OPEN",_count={"Submission":3})]), patch("feeds.page") as page:
            self.assertEqual(list(feeds.superteam(10)),[])
            page.assert_not_called()
    def test_window(self):
        self.assertTrue(feeds.fresh("1970-01-01T00:00:01Z",86400))
        self.assertFalse(feeds.fresh("1970-01-01T00:00:00Z",604800))
