#!/usr/bin/env python3
"""Check finished stickers for cut-out problems.

For each sticker in stickers/, finds transparent holes enclosed by the animal (not connected to
the outside) and reports any larger than --min-area of the sticker. Real gaps (between a sloth's
arms and its branch, between a monkey's tail and legs) are enclosed holes too, so the report is a
list to look at, not a list of errors; --sheet draws each flagged sticker on red so holes stand out.

Usage: python3 scripts/check_stickers.py [--min-area 0.002] [--sheet out.png]
"""
import argparse
import pathlib

import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent


def holes(path):
    a = np.asarray(Image.open(path).getchannel("A")) < 128
    outside = np.zeros_like(a)
    outside[0, :], outside[-1, :], outside[:, 0], outside[:, -1] = a[0, :], a[-1, :], a[:, 0], a[:, -1]
    while True:
        g = outside.copy()
        g[1:, :] |= outside[:-1, :]
        g[:-1, :] |= outside[1:, :]
        g[:, 1:] |= outside[:, :-1]
        g[:, :-1] |= outside[:, 1:]
        g &= a
        if (g == outside).all():
            break
        outside = g
    enclosed = a & ~outside
    animal = (~a).sum()
    return enclosed.sum() / max(animal, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-area", type=float, default=0.002)
    ap.add_argument("--sheet")
    a = ap.parse_args()
    flagged = []
    for f in sorted((ROOT / "stickers").rglob("*.webp")):
        share = holes(f)
        if share >= a.min_area:
            flagged.append((f, share))
    for f, share in sorted(flagged, key=lambda x: -x[1]):
        print(f"{share * 100:6.2f}%  {f.relative_to(ROOT)}")
    print(f"{len(flagged)} stickers with enclosed transparent areas of at least {a.min_area:.1%}")
    if a.sheet and flagged:
        cols, cw, ch = 5, 300, 220
        sheet = Image.new("RGB", (cols * cw, -(-len(flagged) // cols) * ch), "white")
        d = ImageDraw.Draw(sheet)
        for i, (f, share) in enumerate(flagged):
            im = Image.open(f).convert("RGBA")
            bg = Image.new("RGBA", im.size, (200, 30, 30, 255))
            bg.alpha_composite(im)
            bg = bg.convert("RGB")
            bg.thumbnail((cw - 6, ch - 20))
            x, y = (i % cols) * cw, (i // cols) * ch
            sheet.paste(bg, (x + 3, y + 18))
            d.text((x + 4, y + 3), f"{f.stem} {share:.1%}", fill="black")
        sheet.save(a.sheet)


if __name__ == "__main__":
    main()
