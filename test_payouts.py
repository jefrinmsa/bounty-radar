import unittest
from unittest.mock import patch
import payouts as p


class Payments(unittest.TestCase):
    def setUp(self):
        self.row=dict(status="paid",slot_id="A",tx_signature="a"*88,paid_amount=0.25,
                      paid_asset="SOL",reward_sol=0.25,paid_at="2026-12-30T00:00:00Z")
        self.ix=dict(programId=p.SYSTEM,parsed=dict(type="transfer",info=dict(
            source="payer",destination="user",lamports=250000000)))
        self.tx=dict(blockTime=p.START+19800,meta=dict(err=None,preBalances=[1],postBalances=[250000001]),
                     transaction=dict(signatures=["a"*88],message=dict(accountKeys=[dict(pubkey="user")],
                                                                        instructions=[self.ix])))

    def test_sol(self):
        self.assertTrue(p.match(self.row,self.tx))
        for edit in [dict(paid_amount=0.01),dict(tx_signature="b"*88),dict(paid_at="2025-01-01T01:00:00Z")]:
            self.assertFalse(p.match(dict(self.row,**edit),self.tx))
        self.tx["meta"]["postBalances"]=[1]
        self.assertFalse(p.match(self.row,self.tx))

    def test_usdc(self):
        self.row.update(paid_amount="15.25",paid_asset="USDC")
        self.ix.update(programId=p.TOKEN,parsed=dict(type="transferChecked",info=dict(
            source="payer",destination="user",mint=p.USDC,tokenAmount=dict(amount="15250000"))))
        token=dict(accountIndex=0,mint=p.USDC,uiTokenAmount=dict(amount="15250000"))
        self.tx["meta"].update(preTokenBalances=[],postTokenBalances=[token])
        self.assertTrue(p.match(self.row,self.tx))
        token["mint"]="different"
        self.assertFalse(p.match(self.row,self.tx))

    def test_alert(self):
        sent={}
        with patch.object(p,"transaction",return_value=self.tx),patch.object(p.r,"send") as send,patch.object(p.time,"sleep"),patch.object(p.r,"remember",side_effect=lambda s,k,v:s.update({k:v})):
            p.scan([self.row,self.row],sent,1)
            self.tx["meta"]["err"]="failed"
            p.scan([self.row],sent,1)
            send.assert_not_called()
            self.tx["meta"]["err"]=None
            for i in range(2):
                p.scan([self.row],sent,1)
            send.assert_called_once()
            self.assertIn("https://solscan.io/tx/"+"a"*88,send.call_args.args[0])

    def test_dates(self):
        with patch.dict(p.os.environ,{},clear=True),patch.object(p,"ledger",return_value=[]),patch.object(p,"scan") as scan:
            for instant in [p.START-1,p.START,p.START+86400,p.END-1,p.END]:
                with patch.object(p.time,"time",return_value=instant):
                    p.main()
            self.assertEqual(scan.call_count,3)
