"""Check duplicate abstention under exact quarter-turns of public scan ink maps."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from sheetrelink.documents import read_pdf
from sheetrelink.model import match

SHA256 = "375a98ecafdb245bd828a1b23285bf153ee731c75de06dda78253d183f72131c"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.source.read_bytes()).hexdigest() != SHA256:
        parser.error("source SHA-256 differs from the pinned LOC snapshot")
    pages, _ = read_pdf(args.source)
    cases = []
    for number, page in enumerate(pages, 1):
        if page is None:
            continue
        for k in (1, 2, 3):
            result = match([page], [page, np.rot90(page, -k)])["before"][0]
            cases.append(
                {
                    "page": number,
                    "rotation": 90 * k,
                    "state": result["state"],
                    "scores": [c["score"] for c in result["candidates"]],
                }
            )
    print(
        json.dumps(
            {
                "cases": len(cases),
                "states": Counter(c["state"] for c in cases),
                "unequal_scores": sum(c["scores"][0] != c["scores"][1] for c in cases),
                "details": cases,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
