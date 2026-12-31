import hashlib,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class DingbatUnicodeTests(unittest.TestCase):
    def test_pinned_factorial_controls(self):
        for suffix,pin in (
                ("6214","75dfe7f4f1c9db11ae35509dce71a7470328510e65c007f30380211e2ab27dcc"),
                ("742","e5276984b2e770bc0a65a6bdc61a6c54040ed202d7db591ee6943f29fc7fcb3b")):
            raw=(ROOT/"examples"/f"pdf-dingbat-unicode-{suffix}.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            report=json.loads(raw);rows=report["counts"]
            self.assertEqual(sum(x["cases"] for x in rows.values()),360)
            self.assertTrue(all(x["geometry_wrong"]==x["pixels_changed"]==0 for x in rows.values()))
            self.assertEqual(rows["width-1/unicode-1"]["pypdf_wrong"],0)
            self.assertEqual(rows["width-1/unicode-1"]["dual_wrong"],48)
            self.assertEqual(rows["width-1/unicode-1/literal-space"]["dual_wrong"],36)
            self.assertEqual(rows["width-1/unicode-1/literal-space"]["pypdf_wrong"],36)
            selected={r["case"]:r for r in report["selected"]}
            self.assertEqual(selected["width-1/unicode-1"]["mupdf"],"✦Violet\n")
            self.assertEqual(selected["width-1/unicode-1/literal-space"]["pypdf"],"✦  Violet")
