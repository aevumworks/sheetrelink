"""Check explicit logical page labels of an ordinary pinned whole-document concatenation."""
import argparse
import json
from pathlib import Path, PurePosixPath
from examples.pdf_merge_navigation_review import read_plan, bounded, digest
from examples.page_label_review import inventory_bytes


def review(plan, source_root, candidate):
    """A source with missing or disputed labels is unavailable, not default numbering."""
    root=Path(source_root).resolve(strict=True);target=Path(candidate).resolve(strict=True)
    expected=[];owners=[];cache={}
    for row in plan:
        p=root
        for component in PurePosixPath(row['path']).parts:
            p=p/component
            if p.is_symlink() or getattr(p,'is_junction',lambda:False)():raise ValueError('linked source path')
        p=p.resolve(strict=True)
        if not p.is_relative_to(root) or p==target:raise ValueError('source path unsupported')
        raw=bounded(p)
        if digest(raw)!=row['sha256']:raise ValueError('source digest mismatch')
        if row['sha256'] not in cache:cache[row['sha256']]=inventory_bytes(raw)
        r=cache[row['sha256']]
        if not r['declared'] or r['labels'] is None or len(expected)+r['page_count']>512:raise ValueError('explicit agreed labels and bounded roster required')
        expected.extend(r['labels']);owners.extend([row['id']]*r['page_count'])
    received=inventory_bytes(bounded(target))
    if received['declared'] and received['labels'] is None:raise ValueError('candidate reader disagreement')
    actual=received['labels'] or []
    changed=[{'page':i+1,'source_id':owners[i] if i<len(owners) else None} for i in range(max(len(expected),len(actual))) if i>=len(expected) or i>=len(actual) or expected[i]!=actual[i]]
    return {'matches':received['declared'] and received['page_count']==len(expected) and not changed,'expected_pages':len(expected),'received_pages':received['page_count'],'candidate_declared':received['declared'],'changed_pages':changed,'scope':'explicit_logical_labels_of_pinned_concatenation'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest',type=Path);p.add_argument('source_root',type=Path);p.add_argument('candidate',type=Path);p.add_argument('--require-manifest-sha256',required=True);a=p.parse_args()
    try:
        from pypdf.errors import PdfReadError
    except ImportError:p.exit(2,'merge label evidence unavailable\n')
    try:r=review(read_plan(a.manifest,a.require_manifest_sha256),a.source_root,a.candidate)
    except (ImportError,OSError,ValueError,TypeError,RuntimeError,AttributeError,KeyError,RecursionError,OverflowError,PdfReadError):p.exit(2,'merge label evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])
if __name__=='__main__':raise SystemExit(main())
