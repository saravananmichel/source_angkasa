import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ocr"))
from membership_intake import propose

class MappingTests(unittest.TestCase):
    def test_no_unverified_status_or_attachments(self):
        data={
          "A":{"cooperative_name":"Synthetic Test","registration_number":"TEST-001","status":{"active":True},
               "category":{"primary":True},"cluster":{"small":True},"functions":{"consumer":True},
               "members":{"male":2,"female":3},"board_members":{"male":1,"female":0},"employees":{"male":0,"female":0}},
          "B":{"state":"SELANGOR","registered_address":"Test address","same_mailing_address":True},
          "C":{"sectors":{"finance":{"selected":True,"activity":"unmatched text"}},"target_groups":{"women":True,"civil_servants":True},"assets":100},
          "D":{"board":[{"row":1,"name":"Test Member","position":"PENGERUSI","telephone":"0100000000"}],"audit":[]},
          "E":{"payment_reference":"TEST-REF","payment_amount":100},"F":{"name":"Test Signer","position":"PENGERUSI"},
          "G":{"skm_certificate":True,"payment_proof":True},"H":{"member_number":"TEST-APPROVED"},
          "evidence":{"name":{"confidence":93,"page":1,"crop":"/private/path","raw":"sensitive raw text"}},
          "review_flags":["Verify handwriting"]}
        mapped=propose(data)
        f=mapped["fields"]
        self.assertEqual(f["name"],"Synthetic Test")
        self.assertEqual(f["state"],"Selangor")
        self.assertEqual(f["mailaddress"],f["address"])
        self.assertEqual(f["board"][0]["role"],"Chairman / Pengerusi")
        self.assertEqual(f["groups"],["WANITA"])
        self.assertEqual(f["activities"],[])
        self.assertEqual(f["documents"],{})
        self.assertFalse(f["declaration"])
        self.assertNotIn("member_number",f)
        self.assertTrue(mapped["requiresReview"])
        self.assertNotIn("crop",mapped["evidence"]["name"])
        self.assertNotIn("raw",mapped["evidence"]["name"])
        self.assertTrue(any("civil_servants" in flag for flag in mapped["reviewFlags"]))

if __name__=="__main__": unittest.main()
