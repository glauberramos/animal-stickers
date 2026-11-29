#!/usr/bin/env python3
"""Turn a generated image into a finished sticker and record its review.

Takes the image the model produced (one animal on flat #D9D9D9 grey, as the prompts ask), and:
  1. cuts the animal out: removes the grey that touches the image edge, so grey fur inside the
     animal is kept;
  2. adds a white sticker outline, trims, and scales to 1,000 px on the long side;
  3. saves stickers/<Order>/<Family>/<Genus_species>.webp with XMP metadata saying it is an
     AI-generated illustration (IPTC Digital Source Type trainedAlgorithmicMedia);
  4. records the review in data/review.json, which build.py merges into the data files.

Requires: numpy, Pillow.
Usage:    python3 scripts/finish.py <generated.png> <Genus_species> --score 88 --pass \
              [--model "gpt-image-2.5-flare (medium)"] [--note "passed on round 2"]
          Leave out --pass for a sticker that has not met the quality bar yet.
"""
import argparse
import datetime
import json
import pathlib

import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
import sys  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from groups import GROUP  # noqa: E402  (STICKER_GROUP picks mammals or butterflies)

DATA = GROUP["data"]
BACKGROUND = np.array([0xD9, 0xD9, 0xD9], float)
TOLERANCE = 18  # max RGB distance from the background grey that still counts as background
THIN = 5  # at the final scale, parts thinner than this (whiskers) get no outline of their own
FLAT = 1.2  # max local standard deviation (5 x 5) of background; fur is above about 1.8
LONG_SIDE = 1000
OUTLINE = 0.007  # white outline width, as a share of the long side (about 11 px at 1,000 px, like huashu-bird-sticker)
REPO = "https://github.com/glauberramos/mammal-stickers"

XMP = """<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/"
 xmlns:xmpRights="http://ns.adobe.com/xap/1.0/rights/">
<Iptc4xmpExt:DigitalSourceType>http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia</Iptc4xmpExt:DigitalSourceType>
<Iptc4xmpExt:AISystemUsed>OpenAI GPT Image ({model})</Iptc4xmpExt:AISystemUsed>
<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>
<dc:description><rdf:Alt><rdf:li xml:lang="x-default">AI-generated illustration of {title}, not a photograph. Made with {model}. Not verified by experts; may contain errors.</rdf:li></rdf:Alt></dc:description>
<dc:rights><rdf:Alt><rdf:li xml:lang="x-default">CC BY 4.0, mammal-stickers, {repo}</rdf:li></rdf:Alt></dc:rights>
<xmpRights:WebStatement>{repo}</xmpRights:WebStatement>
</rdf:Description></rdf:RDF></x:xmpmeta>"""


def local_std(lum, k):
    """Standard deviation of each pixel's k x k neighbourhood, from box sums."""
    pad = np.pad(lum, k // 2, mode="edge")
    c1 = np.pad(pad.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    c2 = np.pad((pad**2).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    h, w = lum.shape

    def box(c):
        return c[k:k + h, k:k + w] - c[:h, k:k + w] - c[k:k + h, :w] + c[:h, :w]

    return np.sqrt(np.maximum(box(c2) / k**2 - (box(c1) / k**2) ** 2, 0))


def grow(seed, within):
    """Flood-fill seed through the True pixels of within (4-connected)."""
    while True:
        g = seed.copy()
        g[1:, :] |= seed[:-1, :]
        g[:-1, :] |= seed[1:, :]
        g[:, 1:] |= seed[:, :-1]
        g[:, :-1] |= seed[:, 1:]
        g &= within
        if (g == seed).all():
            return g
        seed = g


def cut_out(img):
    """Alpha mask. The generated background is flat #D9D9D9: its local standard deviation is about
    0.5, while even the palest fur is above 1.8. So the background is flooded from the image border
    only through pixels that are both near the grey and flat, which stops at fur of any colour
    (a mule deer's pale grey face, a white goat). Flat grey enclosed by the animal (between a
    sloth's arms and its branch) is removed too, if it is big enough not to be a fleck."""
    rgb = np.asarray(img.convert("RGB"), float)
    dist = np.linalg.norm(rgb - BACKGROUND, axis=2)
    flat = (dist < TOLERANCE) & (local_std(rgb.mean(axis=2), 5) < FLAT)
    seed = np.zeros_like(flat)
    seed[0, :], seed[-1, :], seed[:, 0], seed[:, -1] = flat[0, :], flat[-1, :], flat[:, 0], flat[:, -1]
    bg = grow(seed, flat)
    # Enclosed flat grey: components of `flat` not reached from the border, if large.
    rest = flat & ~bg
    min_area = 0.0004 * flat.size
    while rest.any():
        y, x = np.argwhere(rest)[0]
        one = np.zeros_like(rest)
        one[y, x] = True
        comp = grow(one, rest)
        rest &= ~comp
        if comp.sum() >= min_area:
            bg |= comp
    # Between whiskers, quill tips and wisps of fur the background is not flat, but each pixel is
    # still almost exactly the grey. Within 25 px of the background, take those pixels too; a 3 x 3
    # median then drops lone specks, so textured pale fur is not peppered with pinholes.
    near_bg = np.asarray(Image.fromarray((bg * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(51))) > 0
    pockets = (dist < 6) & near_bg & ~bg
    pockets = np.asarray(Image.fromarray((pockets * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))) > 0
    bg |= pockets
    # The anti-aliased rim between background and animal is not flat; take back the 2 px of it
    # that are still close to the background grey, so no grey fringe is left.
    rim = dist < 12
    for _ in range(2):
        g = bg.copy()
        g[1:, :] |= bg[:-1, :]
        g[:-1, :] |= bg[1:, :]
        g[:, 1:] |= bg[:, :-1]
        g[:, :-1] |= bg[:, 1:]
        bg = g & (rim | bg)
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8))
    return alpha.filter(ImageFilter.GaussianBlur(0.7))

def keep_main_body(alpha):
    """Drop specks not attached to the animal (a bit of corner vignette, a stray dot): keep only what
    is connected to the animal's core, found by eroding the mask. Works at half size for speed."""
    small = alpha.resize((alpha.width // 2, alpha.height // 2), Image.BILINEAR).point(lambda v: 255 if v > 8 else 0)
    core = np.asarray(small.filter(ImageFilter.MinFilter(15))) > 0
    if not core.any():
        return alpha
    keep = grow(core, np.asarray(small) > 0)
    keep = Image.fromarray((keep * 255).astype(np.uint8)).resize(alpha.size, Image.NEAREST).filter(ImageFilter.MaxFilter(5))
    return Image.fromarray(np.minimum(np.asarray(alpha), np.asarray(keep)))


def sticker(img):
    alpha = keep_main_body(cut_out(img))
    animal = img.convert("RGBA")
    animal.putalpha(alpha)
    box = alpha.point(lambda a: 255 if a > 8 else 0).getbbox()
    if not box:
        raise SystemExit("Nothing left after removing the background: is it flat #D9D9D9 grey?")
    animal = animal.crop(box)
    pad = round(LONG_SIDE * OUTLINE) + 4
    # Work at the final scale so the outline width is the same on every sticker.
    inner = LONG_SIDE - 2 * pad
    scale = inner / max(animal.size)
    animal = animal.resize((max(1, round(animal.width * scale)), max(1, round(animal.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", (animal.width + 2 * pad, animal.height + 2 * pad), (0, 0, 0, 0))
    canvas.paste(animal, (pad, pad), animal)
    a = canvas.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    # Trace the outline around the body, not around whiskers and single hairs: an opening drops
    # structures thinner than THIN px before the outline grows. Thin parts stay in the picture and
    # simply reach past the white edge, instead of each one getting its own white petal.
    a = a.filter(ImageFilter.MinFilter(THIN)).filter(ImageFilter.MaxFilter(THIN))
    width = round(LONG_SIDE * OUTLINE)
    for _ in range(width):  # grow the silhouette one pixel at a time: a round outline
        a = a.filter(ImageFilter.MaxFilter(3))
    # Blur and re-threshold, so the outline rounds over stray hairs instead of tracing each one.
    a = a.filter(ImageFilter.GaussianBlur(width * 0.6)).point(lambda v: 255 if v > 100 else 0)
    outline = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    outline.putalpha(a.filter(ImageFilter.GaussianBlur(0.7)))
    return Image.alpha_composite(outline, canvas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("id", help="Genus_species, as in data/species.json")
    ap.add_argument("--score", type=int, default=0, help="review score, 0-100 (required unless --recut)")
    ap.add_argument("--pass", dest="passed", action="store_true", help="meets the quality bar")
    ap.add_argument("--model", default="gpt-image-1")
    ap.add_argument("--note", default="")
    ap.add_argument("--recut", action="store_true",
                    help="only rewrite the sticker image; keep the review already in data/review.json")
    args = ap.parse_args()

    if not args.recut and not args.score:
        raise SystemExit("--score is required")
    species = {s["id"]: s for s in json.loads((DATA / "species.json").read_text())["species"]}
    rec = species.get(args.id)
    if not rec:
        raise SystemExit(f"{args.id} is not in data/species.json")
    out = ROOT / rec["sticker"]["file"]
    out.parent.mkdir(parents=True, exist_ok=True)
    title = f"{rec['names'].get('en')} ({rec['scientificName']})"
    review_path = DATA / "review.json"
    review = json.loads(review_path.read_text()) if review_path.exists() else {}
    if args.recut:
        args.model = review.get(args.id, {}).get("model", args.model)
    sticker(Image.open(args.image)).save(
        out, "WEBP", quality=88, method=6, xmp=XMP.format(title=title, model=args.model, repo=REPO).encode()
    )

    if args.recut:
        print(f"rewrote {out.relative_to(ROOT)}")
        return
    import fcntl, os
    with open(review_path.with_suffix(".lock"), "w") as lock:  # several finish.py runs may write at once
        fcntl.flock(lock, fcntl.LOCK_EX)
        review = json.loads(review_path.read_text()) if review_path.exists() else {}
        review[args.id] = {
            "status": "approved" if args.passed else "draft",
            "reviewScore": args.score,
            "meetsQualityBar": args.passed,
            "model": args.model,
            "generated": datetime.date.today().isoformat(),
            **({"note": args.note} if args.note else {}),
        }
        tmp = review_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(sorted(review.items())), indent=1) + "\n")
        os.replace(tmp, review_path)
    print(f"wrote {out.relative_to(ROOT)} and data/review.json; run scripts/build.py to update the data files")


if __name__ == "__main__":
    main()
