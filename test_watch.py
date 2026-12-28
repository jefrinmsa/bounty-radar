import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import watch

class TestWatch(unittest.TestCase):
    def test_replies_edits_assignment(self):
        cfg = "owner/project#42@applicant:2026-12-28T09:54:17Z"
        issue = dict(id=42, user=dict(login="owner"), assignees=[])
        reply = dict(id=11,user=dict(login="owner"),author_association="OWNER",
                     body="@applicant please confirm <details>",created_at="one",updated_at="one")
        other = dict(reply,id=12,user=dict(login="stranger"),author_association="NONE")
        with tempfile.TemporaryDirectory() as tmp, patch("watch.STATE",Path(tmp)/"state"), \
             patch("radar.STATE",Path(tmp)/"state"), patch("watch.github",return_value=issue), \
             patch("watch.pages",return_value=[other,reply]), patch("watch.time.sleep"), patch("watch.send") as send:
            watch.watch(cfg)
            watch.watch(cfg)
            self.assertEqual(send.call_count,1)
            self.assertIn("&lt;details&gt;",send.call_args.args[0])
            self.assertIn("#issuecomment-11",send.call_args.args[0])
            reply["updated_at"]="two"
            issue["assignees"]=[dict(login="Applicant")]
            watch.watch(cfg)
            watch.watch(cfg)
            self.assertEqual(send.call_count,3)
            self.assertIn("assigned",send.call_args_list[1].args[0])
            self.assertIn("edited",send.call_args_list[2].args[0])
