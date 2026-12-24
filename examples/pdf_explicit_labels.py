"""Extract explicitly stored one-page PDF labels for manual-review metadata only."""
import argparse
import json
from pathlib import Path


def extract(path):
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, DictionaryObject, NumberObject, TextStringObject
    reader = PdfReader(path)
    count = len(reader.pages)
    labels = [None] * count
    def result(status):
        return labels, {"status": status, "pages": count,
                        "explicit_labels": sum(x is not None for x in labels)}
    root = reader.root_object.get('/PageLabels')
    if root is None:
        return result('absent')
    tree = root.get_object()
    if not isinstance(tree, DictionaryObject) or '/Kids' in tree:
        return result('unsupported_number_tree')
    nums = tree.get('/Nums')
    if nums is None or not isinstance(nums.get_object(), ArrayObject):
        return result('unsupported_number_tree')
    nums = nums.get_object()
    if not nums or len(nums) % 2:
        return result('unsupported_number_tree')
    ranges = []
    for pos in range(0, len(nums), 2):
        index, item = nums[pos].get_object(), nums[pos+1].get_object()
        if (not isinstance(index, NumberObject) or not 0 <= index < count or
                (ranges and index <= ranges[-1][0]) or not isinstance(item, DictionaryObject)):
            return result('unsupported_number_tree')
        ranges.append((int(index), item))
    for i, (start, item) in enumerate(ranges):
        stop = ranges[i+1][0] if i+1 < len(ranges) else count
        # No generated numbering, inferred defaults, or repeated label ranges.
        if stop != start + 1 or '/S' in item or '/St' in item:
            continue
        prefix = item.get('/P')
        if prefix is not None:
            prefix = prefix.get_object()
        if isinstance(prefix, TextStringObject) and prefix and prefix == prefix.strip() and prefix.isprintable():
            labels[start] = str(prefix)
    return result('flat_tree_review_only')


def main():
    from pypdf.errors import PdfReadError
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    args = parser.parse_args()
    try:
        old, old_info = extract(args.before)
        new, new_info = extract(args.after)
    except (OSError, ValueError, TypeError, KeyError, PdfReadError) as error:
        parser.error(str(error))
    print(json.dumps({'before': old, 'after': new,
                      'provenance': {'before': old_info, 'after': new_info}}, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
