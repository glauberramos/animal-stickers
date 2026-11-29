#!/usr/bin/env python3
"""Generate a sticker image for one species with the OpenAI Images API.

Reads the prompt from prompts/<Order>/<Family>/<Genus_species>.md, builds a 2x2 board from
the reference photos (references/<Genus_species>/board.jpg if a hand-picked board exists,
otherwise the photos listed in data/species.json), appends any corrections, and saves the
result to .cache/generated/<Genus_species>/round<N>.png. Then review it and run finish.py.

Requires: requests, Pillow, and OPENAI_API_KEY in the environment or in .env.
Usage:    python3 scripts/generate.py Odocoileus_virginianus [--round 2] \
              [--corrections "Tail about a third of the body length, held low."] [--model gpt-image-2.5-flare]
Defaults: gpt-image-2.5-flare at medium quality. A test on six hard species (2026-11-26) matched the
earlier gpt-image-2 high stickers at roughly a seventh of the cost.
"""
import argparse
import base64
import fcntl
import hashlib
import io
import json
import os
import pathlib
import re
import sys
import time

import requests
from PIL import Image, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from groups import GROUP  # noqa: E402  (STICKER_GROUP picks mammals or butterflies)

DATA = GROUP["data"]
OUT = ROOT / ".cache" / "generated"
UA = "mammal-stickers/0.9 (https://github.com/glauberramos/mammal-stickers) python-requests"
STYLE_NOTE = ("Image 2: an approved sticker of a related species. Use it only for pose, foot structure, "
              "rendering, lighting and fur texture; never copy its colours, markings or shape.")


def api_key():
    if os.environ.get("OPENAI_API_KEY"):
        return os.environ["OPENAI_API_KEY"]
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("OPENAI_API_KEY="):
                return line.split("=", 1)[1].strip()
    sys.exit("Set OPENAI_API_KEY or put it in .env")


def save_corrections(sci_name, corrections):
    """Write reviewer corrections back into the species' card, so the next build keeps them."""
    path = DATA / "field-marks.json"
    # Several generate.py runs can do this at once: lock, then write a temp file and rename it.
    with open(path.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        cards = json.loads(path.read_text())
        card = cards.get(sci_name)
        if card is None:
            return
        fixes = card.setdefault("corrections", [])
        fixes += [c for c in corrections if c not in fixes]
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(cards, ensure_ascii=False, indent=1) + "\n")
        os.replace(tmp, path)


def record(name):
    for s in json.loads((DATA / "species.json").read_text())["species"]:
        if s["scientificName"].replace(" ", "_") == name:
            return s
    sys.exit(f"{name} not in data/species.json")


def prompt_text(s):
    t = s["taxonomy"]
    md = GROUP["prompts"] / t["order"] / t["family"] / (s["scientificName"].replace(" ", "_") + ".md")
    m = re.search(r"```\n(.*?)\n```", md.read_text(), re.S)
    if not m:
        sys.exit(f"No prompt block in {md}")
    return m.group(1)


def board(s, name, size):
    curated = ROOT / "references" / name / "board.jpg"
    if curated.exists():
        return curated.read_bytes()
    w, h = size
    cell = (w // 2, h // 2)
    grid = Image.new("RGB", (w, h), (255, 255, 255))
    cache = OUT / name / "refs"
    cache.mkdir(parents=True, exist_ok=True)
    ref = s["sticker"]["reference"]
    items = ref["items"] if ref.get("type") == "board" else [ref]  # a single reusable photo
    if len(items) == 1:
        cell = (w, h)
    for i, item in enumerate(items[:4]):
        # Cached by URL, so a new reference board never reuses an old board's photos.
        f = cache / (hashlib.sha1(item["image"].encode()).hexdigest()[:16] + ".jpg")
        if not f.exists():
            for attempt in range(6):
                r = requests.get(item["image"], timeout=60, headers={"User-Agent": UA})
                if r.status_code not in (429, 503):
                    break
                # Wikimedia limits downloads of original files per IP: wait as long as it asks.
                time.sleep(max(15 * (attempt + 1), min(int(r.headers.get("Retry-After") or 0), 300)))
            r.raise_for_status()
            Image.open(io.BytesIO(r.content)).convert("RGB").save(f, quality=90)
        photo = ImageOps.fit(Image.open(f), cell, Image.LANCZOS)
        grid.paste(photo, ((i % 2) * cell[0], (i // 2) * cell[1]))
    buf = io.BytesIO()
    grid.save(buf, "JPEG", quality=90)
    (OUT / name / "board.jpg").write_bytes(buf.getvalue())
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("species", help="Genus_species")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--corrections", action="append", default=[])
    ap.add_argument("--model", default="gpt-image-2.5-flare")
    ap.add_argument("--quality", default="medium")
    ap.add_argument("--board-px", type=int, default=768,
                    help="shrink the reference board to this long side before sending: 768 px costs 704 image tokens instead of 1,536, with no visible loss; 0 = as built")
    ap.add_argument("--prompt-file", help="use this exact prompt (e.g. an earlier round's .prompt.txt) instead of building one")
    ap.add_argument("--name", help="output file name without extension (default: round<N>)")
    ap.add_argument("--style", help="Genus_species of an approved related sticker, attached as image 2 "
                    "for rendering, texture, pose and feet only (as the bird project does)")
    a = ap.parse_args()

    s = record(a.species)
    prompt = pathlib.Path(a.prompt_file).read_text() if a.prompt_file else prompt_text(s)
    m = re.search(r"(\d{3,4})x(\d{3,4}) (?:landscape|portrait) canvas", prompt)
    size = (int(m.group(1)), int(m.group(2))) if m else (1536, 1024)
    if a.corrections and not a.prompt_file:
        save_corrections(s["scientificName"], a.corrections)
        new = [c for c in a.corrections if c not in prompt]
        if new:
            if "Corrections (these win over anything above):" not in prompt:
                prompt += "\n\nCorrections (these win over anything above):"
            prompt += "\n" + "\n".join(f"- {c}" for c in new)

    text_only = not s["sticker"].get("reference") and not (ROOT / "references" / a.species / "board.jpg").exists()
    board_bytes = None if text_only else board(s, a.species, size)
    if a.board_px and board_bytes:
        im = Image.open(io.BytesIO(board_bytes)).convert("RGB")
        im.thumbnail((a.board_px, a.board_px), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        board_bytes = buf.getvalue()
    files = [] if text_only else [("image[]", ("board.jpg", board_bytes, "image/jpeg"))]
    if a.style:
        src = next((f for f in (ROOT / "references" / a.style / "generated.png", OUT / a.style / "approved.png") if f.exists()), None)
        if not src:
            sys.exit(f"No approved image for {a.style}")
        files.append(("image[]", ("style.png", src.read_bytes(), "image/png")))
        prompt = prompt.replace("\n\n1536x1024", "\n\n" + STYLE_NOTE + "\n\n1536x1024").replace(
            "\n\n1024x1536", "\n\n" + STYLE_NOTE + "\n\n1024x1536")

    out = OUT / a.species
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or f"round{a.round}"
    (out / f"{name}.prompt.txt").write_text(prompt)
    for attempt in range(5):
        try:
            params = {"model": a.model, "prompt": prompt, "size": f"{size[0]}x{size[1]}", "quality": a.quality, "n": 1}
            if files:
                r = requests.post("https://api.openai.com/v1/images/edits", headers={"Authorization": f"Bearer {api_key()}"},
                                  data={**params, "n": "1"}, files=files, timeout=600)
            else:  # no reference photo: generate from the text alone
                r = requests.post("https://api.openai.com/v1/images/generations",
                                  headers={"Authorization": f"Bearer {api_key()}"}, json=params, timeout=600)
            # Retry rate limits and server errors; out-of-credit errors (insufficient_quota, billing) are final.
            retry = r.status_code >= 500 or (r.status_code == 429 and "quota" not in r.text and "billing" not in r.text)
        except (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError,
                requests.exceptions.Timeout):
            # The connection dropped mid-response: try again.
            time.sleep(15 * (attempt + 1))
            continue
        if not retry:
            break
        time.sleep(20 * (attempt + 1))
    if r.status_code != 200:
        sys.exit(f"{a.species}: HTTP {r.status_code}: {r.text[:500]}")
    png = out / f"{name}.png"
    body = r.json()
    png.write_bytes(base64.b64decode(body["data"][0]["b64_json"]))
    (out / f"{name}.usage.json").write_text(json.dumps({"model": a.model, "quality": a.quality, "usage": body.get("usage")}))
    print(png)


if __name__ == "__main__":
    main()
