import hashlib,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class DingbatReplayTests(unittest.TestCase):
    def test_pinned_reports(self):
        for suffix,pin,errors in (
                ("6214","96788429c16b282b72c633c215baeda48505c20f852861ae89f9a7d32d7f402e",38),
                ("742","13d3f6ae571df76a362b6ec8d3cfc9b296ae66daa3b66fa5aa4625aba62c02b2",37)):
            raw=(ROOT/"examples"/f"pdf-dingbat-gap-{suffix}.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            r=json.loads(raw)
            rows=r["counts"]
            self.assertEqual(sum(x["calls"] for x in rows.values()),144)
            self.assertEqual(sum(x["geometry_wrong"] for x in rows.values()),0)
            self.assertEqual(sum(x["wrong"] for x in rows.values()),errors)
            self.assertEqual(sum(x["dual_receipt_rejected"] for x in rows.values()),144)
            self.assertEqual(rows["bare/gap6"]["wrong"],24)
            self.assertTrue(all(row["wrong"]==0 for k,row in rows.items() if k.startswith("declared/")))
            selected={(x["gap"],x["declared"]):x for x in r["controls"]}
            self.assertEqual(selected[(6,False)]["pypdf_text"],"✦Violet")
            self.assertEqual(selected[(6,True)]["pypdf_text"],"✦ Violet")
            self.assertEqual(selected[(6,False)]["mupdf_text"],"! Violet\n")
            self.assertTrue(all(x["geometry"] for x in selected.values()))
