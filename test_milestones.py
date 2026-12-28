import unittest
from unittest.mock import patch
import milestones as m


class Milestones(unittest.TestCase):
    def test_owner(self):
        x = dict(slot_id="BS-01",issue=949,contributor="me",status="accepted")
        self.assertTrue(m.accepted([x],"Me"))
        for change in [dict(issue=950),dict(contributor="other"),dict(status="active")]:
            self.assertFalse(m.accepted([dict(x,**change)],"me"))

    def test_cutover(self):
        b = dict(claim_form_available=True,accepted_for_cutover=104,claims_open=False)
        self.assertFalse(m.opened(b))
        b.update(universal_claims_open=True,claims_open=True)
        self.assertTrue(m.opened(b))

    def test_separate_alerts(self):
        with patch.object(m.r,"send") as send,patch.object(m.time,"sleep"),patch.object(m.r,"remember",side_effect=lambda s,k,v:s.update({k:v})):
            for first in [(True,False),(False,True),(True,True)]:
                sent={}
                send.reset_mock()
                for state in [(False,False),first,(True,True),(None,None),(True,True)]:
                    m.notify(sent,1,*state)
                self.assertEqual(send.call_count,2)
                m.notify(sent,2,True,False)
                m.notify(sent,3,True,True)
                self.assertEqual(send.call_count,3)
