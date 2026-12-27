#!/usr/bin/env python3
"""Re-encode every CCITT G4 image XObject as JBIG2 generic region, in place.

For PDFs that are already 1-bit (no OCR inflation to undo) the only lossless
gain left is the bilevel codec itself: JBIG2 generic (`jbig2 -p`, no `-s`)
is context-based arithmetic coding of the same bitmap, so pixels are kept
exactly. Only the image payload is swapped; geometry, object identity,
outlines and page labels are untouched. Non-CCITT images are left alone.

    python tools/pdf_g4_to_jbig2.py in.pdf out.pdf [--jobs 8] [--jbig2-bin PATH]

Always follow with tools/pdf_verify.py and a full decoded-pixel comparison.
"""
import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import pikepdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdf_optimize import (JBIG2_BIN, filters_of, jbig2_generic_encode,  # noqa: E402
                          page_images, set_jbig2)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--jbig2-bin", default=JBIG2_BIN)
    a = ap.parse_args()

    pdf = pikepdf.open(a.src)
    jobs, seen = [], set()
    for page in pdf.pages:
        for img in page_images(page.obj):
            if img.objgen in seen or "CCITTFaxDecode" not in filters_of(img):
                continue
            seen.add(img.objgen)
            jobs.append(img)

    def enc(img):
        im = pikepdf.PdfImage(img).as_pil_image()
        if im.mode != "1":
            raise ValueError("CCITT image decoded to mode %s, expected 1" % im.mode)
        return img, jbig2_generic_encode(im, a.jbig2_bin), im.size

    before = after = 0
    with ThreadPoolExecutor(a.jobs) as ex:
        for img, data, (w, h) in ex.map(enc, jobs):
            before += len(img.read_raw_bytes())
            after += len(data)
            set_jbig2(img, data, w, h)
    pdf.save(a.dst, object_stream_mode=pikepdf.ObjectStreamMode.generate,
             compress_streams=True)
    print("images %d  ccitt %d B  ->  jbig2 %d B  (ratio %.3f)"
          % (len(jobs), before, after, after / before if before else 1))
    print("file %d B -> %d B" % (os.path.getsize(a.src), os.path.getsize(a.dst)))


if __name__ == "__main__":
    main()
