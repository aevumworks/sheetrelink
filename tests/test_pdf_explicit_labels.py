import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.pdf_explicit_labels import extract
from examples.sheet_id_review import review


@unittest.skipUnless(importlib.util.find_spec('pypdf'), 'optional pypdf')
class ExplicitLabelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def pdf(self, name, ids, labels=(), generated=False):
        from reportlab.pdfgen.canvas import Canvas
        from pypdf import PdfReader, PdfWriter
        from pypdf.constants import PageLabelStyle
        source = self.root / (name + '-bare.pdf')
        canvas = Canvas(str(source), pagesize=(200, 200))
        for sheet in ids:
            canvas.drawString(20, 100, sheet)
            canvas.showPage()
        canvas.save()
        writer = PdfWriter()
        for page in PdfReader(source).pages:
            writer.add_page(page)
        if generated:
            writer.set_page_label(0, len(ids)-1, style=PageLabelStyle.DECIMAL, prefix='A-', start=101)
        else:
            for i, label in enumerate(labels):
                writer.set_page_label(i, i, prefix=label)
        out = self.root / (name + '.pdf')
        writer.write(out)
        return out

    def test_reordered_pdf_without_labels_abstains_instead_of_matching_ordinals(self):
        from pypdf import PdfReader
        ids = ['A-101', 'S-201', 'E-301']
        reordered = [ids[2], ids[0], ids[1]]
        old, new = self.pdf('old', ids), self.pdf('new', reordered)
        a, b = PdfReader(old), PdfReader(new)
        self.assertEqual(a.page_labels, b.page_labels)
        self.assertEqual(a.page_labels, ['1', '2', '3'])
        self.assertTrue(all(x.extract_text().strip() != y.extract_text().strip() for x, y in zip(a.pages,b.pages)))
        self.assertEqual(extract(old)[0], [None]*3)
        self.assertEqual(extract(new)[0], [None]*3)
        old, new = self.pdf('old-labeled', ids, ids), self.pdf('new-labeled', reordered, reordered)
        report = {side: [{'page': i, 'state': 'review'} for i in range(1,4)] for side in ('before','after')}
        prior = json.dumps(report)
        result = review(report, extract(old)[0], extract(new)[0])
        self.assertEqual([r['candidate_pages'] for r in result['suggestions']], [[2],[3],[1]])
        self.assertEqual(result['summary']['single_observed_review_leads'], 3)
        self.assertEqual(json.dumps(report), prior)
        self.assertEqual(result['kind'], 'manual_review_only')
        # Derived page numbers remain unsupported even when a prefix is present.
        generated = self.pdf('generated', reordered, generated=True)
        self.assertEqual(PdfReader(generated).page_labels, ['A-101','A-102','A-103'])
        self.assertEqual(extract(generated)[0], [None]*3)

    def test_complex_or_malformed_number_tree_abstains(self):
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, TextStringObject
        for i, tree in enumerate((DictionaryObject({NameObject('/Kids'): ArrayObject()}),
                                  DictionaryObject({NameObject('/Nums'): ArrayObject([
                                      NumberObject(0), DictionaryObject({NameObject('/P'): TextStringObject('A-101')}),
                                      NumberObject(0), DictionaryObject({NameObject('/P'): TextStringObject('A-102')})
                                  ])}))):
            writer = PdfWriter()
            for _ in range(2):
                writer.add_blank_page(100,100)
            writer.root_object[NameObject('/PageLabels')] = tree
            path = self.root / f'unknown-{i}.pdf'
            writer.write(path)
            labels, info = extract(path)
            self.assertEqual(labels, [None,None])
            self.assertEqual(info['status'], 'unsupported_number_tree')

    def test_repeat_prefixes_remain_ambiguous_and_cli_read_only(self):
        ids = ['A-101','A-102','A-103']
        old = self.pdf('old', ids, ['A-101','A-101','A-103'])
        new = self.pdf('new', ids, ['A-101','A-101','A-103'])
        before = [p.read_bytes() for p in (old,new)]
        r = subprocess.run([sys.executable, '-m','examples.pdf_explicit_labels',str(old),str(new)],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stderr)
        values = json.loads(r.stdout)
        report = {side: [{'page': i, 'state': 'review'} for i in range(1,4)] for side in ('before','after')}
        result = review(report, values['before'], values['after'])
        self.assertEqual(result['suggestions'][0]['metadata_status'], 'ambiguous')
        self.assertEqual(result['summary']['single_observed_review_leads'], 1)
        self.assertEqual(before,[p.read_bytes() for p in (old,new)])


if __name__ == '__main__':
    unittest.main()
