import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import po_evid_watch as w


class TestPoEvidWatch(unittest.TestCase):
    def test_pr_review_merge_and_acceptance_are_independent_and_deduplicated(self):
        pr = {"number": 1155, "user": {"login": "jefrinmsa"}, "state": "open", "merged": False}
        owner = {"login": "Solizardking", "type": "User"}
        review = {"id": 1, "user": owner, "author_association": "OWNER", "state": "CHANGES_REQUESTED", "body": "Fix <hash>", "submitted_at": "2026-12-29T18:00:00Z"}
        self_reply = dict(review, id=2, user={"login": "jefrinmsa"})
        other = dict(review, id=3, user={"login": "other"}, author_association="NONE")
        issue_reply = dict(review, id=4, body="@jefrinmsa please update #1155", state="", updated_at="2026-12-29T18:01:00Z")
        irrelevant = dict(issue_reply, id=5, body="@another thanks for applying")
        row = {"slot_id": "PO-EVID-02", "issue": 1146, "contributor": "jefrinmsa", "status": "active"}
        def page(path):
            if path.endswith("/reviews"):
                return [review, self_reply, other]
            if path.endswith("issues/1146/comments"):
                return [issue_reply, irrelevant]
            return []
        with tempfile.TemporaryDirectory() as tmp, patch("radar.STATE", Path(tmp) / "sent.json"), patch("radar.github", return_value=pr), patch("po_evid_watch.pages", side_effect=page), patch("po_evid_watch.ledger", return_value=[row]), patch("po_evid_watch.time.sleep"), patch("radar.send") as send:
            self.assertTrue(w.monitor())
            self.assertTrue(w.monitor())
            self.assertEqual(send.call_count, 3)
            self.assertIn("Changes requested", send.call_args_list[0].args[0])
            self.assertIn("&lt;hash&gt;", send.call_args_list[0].args[0])
            self.assertIn("#issuecomment-4", send.call_args_list[1].args[0])
            self.assertIn("Monitoring enabled", send.call_args_list[2].args[0])
            pr.update(merged=True, state="closed")
            self.assertTrue(w.monitor())
            self.assertEqual(send.call_count, 4)
            self.assertIn("Merged", send.call_args.args[0])
            row["status"] = "accepted"
            self.assertTrue(w.monitor())
            self.assertTrue(w.monitor())
            self.assertEqual(send.call_count, 5)
            self.assertIn("Bounty officially accepted", send.call_args.args[0])

    def test_wrong_ledger_owner_is_not_acceptance(self):
        row = {"slot_id": "PO-EVID-02", "issue": 1146, "contributor": "other", "status": "accepted"}
        with patch("po_evid_watch.ledger", return_value=[row]), patch("po_evid_watch.notify") as notify:
            w.check_acceptance({})
            notify.assert_not_called()

    def test_delivery_failure_does_not_mark_sent(self):
        with tempfile.TemporaryDirectory() as tmp, patch("radar.STATE", Path(tmp) / "sent.json"), patch("radar.send", side_effect=RuntimeError("offline")):
            state = {}
            with self.assertRaises(RuntimeError):
                w.notify(state, "merged", "Merged", "body", w.PR_URL)
            self.assertEqual(state, {})
            self.assertFalse(w.r.STATE.exists())
