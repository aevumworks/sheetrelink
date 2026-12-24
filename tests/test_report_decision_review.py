import csv
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
import io
import pypdfium2 as pdfium
from examples.report_decision_review import review
from sheetrelink.__main__ import main


class ReportDecisionReviewTests(unittest.TestCase):
    def test_real_reports_same_counts_can_differ(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'out'
            with redirect_stdout(io.StringIO()):
                main(['demo','--out',str(folder)])
            original=review(folder)
            self.assertEqual(original, {'json_decisions':13,'expected_pdf_decisions':10,
                             'csv_decision_differences':[],'pdf_slot_differences':[], 'consistent':True})
            path=folder/'pairs.csv'
            with path.open(encoding='utf-8',newline='') as f:
                reader=csv.DictReader(f); rows=list(reader); fields=reader.fieldnames
            # A sorted CSV represents identical decisions.
            def write_rows(records):
                with path.open('w',encoding='utf-8',newline='') as f:
                    writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(records)
            write_rows(rows[::-1]); self.assertTrue(review(folder)['consistent'])
            # Swap two pairs and their reciprocal partners; counts remain unchanged.
            by_key={(r['source'],r['page']):r for r in rows}
            for side,p,partner in [('before','1','4'),('before','2','3'),('after','3','2'),('after','4','1')]:
                by_key[side,p]['partner']=partner
            write_rows(rows); altered=review(folder)
            self.assertFalse(altered['consistent']); self.assertEqual(len(altered['csv_decision_differences']),4)
            self.assertEqual(altered['pdf_slot_differences'],[])
            # Restore the correct CSV; reorder genuine PDF report pages.
            for side,p,partner in [('before','1','3'),('before','2','4'),('after','3','1'),('after','4','2')]:
                by_key[side,p]['partner']=partner
            write_rows(rows)
            path=folder/'review.pdf'; rotated=folder/'reordered.pdf'
            with pdfium.PdfDocument(path) as src, pdfium.PdfDocument.new() as dst:
                self.assertEqual(len(src),2); dst.import_pages(src,[1,0]); dst.save(rotated)
            rotated.replace(path); altered=review(folder)
            self.assertFalse(altered['consistent']); self.assertEqual(altered['csv_decision_differences'],[])
            self.assertTrue(altered['pdf_slot_differences'])
