"""Rasterize input PDFs with PDFium, one page at a time."""

import numpy as np
import pypdfium2 as pdfium
from PIL import Image

from .model import SIDE


def read_pdf(path, *, draw_annots=True):
    maps, previews = [], []
    with pdfium.PdfDocument(path) as doc:
        for i in range(len(doc)):
            page = doc[i]
            try:
                scale = 960 / max(page.get_size())
                bitmap = page.render(scale=scale, grayscale=True, draw_annots=draw_annots)
                try:
                    image = bitmap.to_pil().convert("L")
                finally:
                    bitmap.close()
            finally:
                page.close()
            # Contrast normalization discounts variations in paper color.
            small = image.resize((SIDE, SIDE), Image.Resampling.LANCZOS)
            raw = np.asarray(small, dtype=np.float32)
            ink = np.maximum(np.percentile(raw, 95) - raw, 0).astype(np.float32)
            maps.append(ink if np.count_nonzero(ink > 6) >= 12 else None)
            image.thumbnail((400, 400), Image.Resampling.LANCZOS)
            previews.append(image)
    return maps, previews
