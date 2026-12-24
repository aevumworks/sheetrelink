"""Compare decision rows across SheetRelink 0.1.1 JSON, CSV and PDF reports."""
import argparse
import csv
import json
from pathlib import Path

import pypdfium2 as pdfium

STATES = {'paired', 'review', 'unpaired', 'blank'}


def expected_rows(report):
    rows = {}
    for side in ('before', 'after'):
        for page, row in enumerate(report[side], 1):
            state, partner = row['state'], row.get('partner')
            if type(row['page']) is not int or row['page'] != page or state not in STATES:
                raise ValueError('unexpected JSON decision row')
            if (state == 'paired' and (type(partner) is not int or partner < 1)) or (state != 'paired' and partner is not None):
                raise ValueError('unexpected JSON partner')
            rows[(side, str(page))] = (state, '' if partner is None else str(partner))
    for (side, page), (state, partner) in rows.items():
        other = 'after' if side == 'before' else 'before'
        if state == 'paired' and rows.get((other, partner)) != ('paired', page):
            raise ValueError('JSON links are not reciprocal')
    return rows


def csv_rows(path):
    rows = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames is None or len(set(reader.fieldnames)) != len(reader.fieldnames) or not {'source','page','status','partner'} <= set(reader.fieldnames):
            raise ValueError('missing or duplicate CSV headers')
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError('malformed CSV row')
            key = (row['source'], row['page'])
            if key in rows:
                raise ValueError('duplicate CSV row')
            rows[key] = (row['status'], row['partner'])
    return rows


def pdf_decisions(path):
    result = []
    with pdfium.PdfDocument(path) as doc:
        if len(doc) > 100:
            raise ValueError('review PDF exceeds 100 pages')
        for page in doc:
            try:
                if page.get_size() != (760,920):
                    raise ValueError('unsupported review PDF layout')
                tp = page.get_textpage()
                try:
                    for slot in range(6):
                        y = 760 - 114 * slot
                        text = tp.get_text_bounded(405,y-75,540,y-30)
                        result.append(' '.join(text.split()))
                finally:
                    tp.close()
            finally:
                page.close()
    return result


def review(folder):
    for name in ('pairs.json','pairs.csv','review.pdf'):
        if (folder/name).stat().st_size > 32*1024*1024:
            raise ValueError('report exceeds 32 MiB example limit')
    rows = expected_rows(json.loads((folder/'pairs.json').read_text(encoding='utf-8')))
    actual = csv_rows(folder/'pairs.csv')
    csv_diff = sorted([list(k) for k in rows.keys() | actual.keys() if rows.get(k) != actual.get(k)])
    labels = []
    for (side, page), (state, partner) in rows.items():
        if side == 'after' and state == 'paired':
            continue
        suffix = f'{page} to {partner}' if state == 'paired' else f'{side.capitalize()} {page}'
        labels.append(f'{state.capitalize()} {suffix}')
    expected = labels + [''] * (-len(labels) % 6)
    extracted = pdf_decisions(folder/'review.pdf')
    pdf_diff = [i+1 for i in range(max(len(expected),len(extracted)))
                if (expected[i] if i < len(expected) else None) != (extracted[i] if i < len(extracted) else None)]
    return {'json_decisions':len(rows),'expected_pdf_decisions':len(labels),
            'csv_decision_differences':csv_diff,'pdf_slot_differences':pdf_diff,
            'consistent': not csv_diff and not pdf_diff}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    a=p.parse_args()
    try:
        result=review(a.folder)
        print(json.dumps(result,indent=2))
    except (ValueError, TypeError, KeyError, OSError, csv.Error, pdfium.PdfiumError) as exc:
        p.error(str(exc))
    return int(not result['consistent'])


if __name__=='__main__':
    raise SystemExit(main())
