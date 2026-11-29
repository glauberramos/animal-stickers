#!/usr/bin/env python3
"""Draft field-mark cards with an OpenAI text model, for species that have none yet.

The cards go into data/field-marks.json in the same format as the hand-written ones, plus
"drafted": "<model>", so they can be told apart and checked later. Cards that fail validation
(unknown pose, missing fields, similar species = itself) are skipped and listed.

Requires: requests, and OPENAI_API_KEY in the environment or in .env.
Usage:    python3 scripts/draft_cards.py --top 500 [--model gpt-5.5] [--batch 10]
"""
import argparse
import concurrent.futures
import json
import pathlib
import re
import sys
import time
import urllib.parse

import requests

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from build import POSES, TAXON, species_counts  # noqa: E402
from groups import GROUP, NAME as GROUP_NAME  # noqa: E402
from generate import api_key  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CARDS = GROUP["data"] / "field-marks.json"
EXAMPLES = {"mammals": ["Odocoileus hemionus", "Tamias striatus", "Callithrix penicillata", "Artibeus lituratus"],
            "butterflies": ["Danaus plexippus", "Vanessa atalanta", "Callophrys rubi", "Papilio glaucus"]}[GROUP_NAME]

INSTRUCTIONS = {"mammals": """You write field-mark cards for a set of realistic mammal stickers. An image model draws
each species from its card, so the card must say exactly what to draw and how to tell it from the
species the model is most likely to draw instead. Be concrete about proportions and colours
("tail about a third of the body length, held low", not "long tail"); name the obvious parts too.
Describe one typical adult (say which sex if antlers, horns, manes or colour differ).

For each species return an object with:
- "pose": one of {poses}. Use "standing" for most land mammals, "walking-primate" for monkeys and
  apes, "flying-bat" for bats, "swimming" for whales, dolphins, porpoises and sirenians,
  "hauled-out-seal" for true seals, "upright-sea-lion" for sea lions and fur seals,
  "upright-kangaroo" for kangaroos and wallabies, "hanging" for sloths, "clinging-trunk" only for koala-like tree-clingers.
- "draw": what to draw, e.g. "adult male (buck) in summer coat, with antlers" or "adult".
- "marks": the key field marks, as one line of short clauses separated by semicolons.
- "similar": the scientific name of the look-alike species the model is most likely to confuse it with (never the species itself).
- "difference": how it differs from that look-alike, briefly.

Answer with a JSON object {{"cards": {{"<scientific name>": {{...}}, ...}}}} and nothing else.""",
"butterflies": """You write field-mark cards for a set of realistic butterfly stickers. An image model draws
each species from its card, so the card must say exactly what to draw and how to tell it from the
species the model is most likely to draw instead. Be concrete about the wing pattern: the ground colour,
the number, shape and position of bands, spots, eyespots and borders on each wing, and the wing shape and
tails ("a single row of six orange crescents along the hindwing edge", not "orange markings"). Describe
one typical adult; say which sex where they differ, and pick the one most often photographed.

For each species return an object with:
- "pose": always "open-dorsal": every butterfly is drawn with its wings open, seen from above.
- "draw": what to draw, e.g. "adult male, upperside".
- "marks": the key field marks of the UPPERSIDE (wings open), plus body and antennae, as one line of short
  clauses separated by semicolons. For species usually photographed with closed wings, still describe the
  upperside as it really looks; never describe the underside.
- "similar": the scientific name of the look-alike species the model is most likely to confuse it with (never the species itself).
- "difference": how it differs from that look-alike, on the side that is drawn, briefly.

Answer with a JSON object {{"cards": {{"<scientific name>": {{...}}, ...}}}} and nothing else.""",
}[GROUP_NAME]


def top_species(n):
    rows = species_counts({"taxon_id": TAXON, "quality_grade": "research"}, n + 20, False)
    return [(r["taxon"]["name"], r["taxon"].get("preferred_common_name") or "", r["taxon"].get("iconic_taxon_name"))
            for r in rows if r["taxon"]["rank"] == "species"][:n]


def draft(batch, cards, model):
    examples = {k: cards[k] for k in EXAMPLES if k in cards}
    user = ("Examples of good cards:\n" + json.dumps(examples, ensure_ascii=False, indent=1)
            + "\n\nWrite cards for these species (scientific name, English name):\n"
            + "\n".join(f"- {name} ({common})" for name, common, _ in batch))
    for attempt in range(5):
        try:
            r = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key()}"},
                json={"model": model, "response_format": {"type": "json_object"},
                      "messages": [{"role": "system", "content": INSTRUCTIONS.format(poses=", ".join(POSES))},
                                   {"role": "user", "content": user}]},
                timeout=600,
            )
        except requests.exceptions.RequestException as e:  # dropped connection: try again
            print(f"retrying after {e.__class__.__name__}", flush=True)
            time.sleep(15 * (attempt + 1))
            continue
        # Retry rate limits and server errors; out-of-credit errors (insufficient_quota, billing) are final.
        if r.status_code >= 500 or (r.status_code == 429 and "quota" not in r.text and "billing" not in r.text):
            time.sleep(20 * (attempt + 1))
            continue
        break
    else:
        print(f"giving up on a batch of {len(batch)}", flush=True)
        return {}
    if r.status_code != 200:
        print(f"HTTP {r.status_code}: {r.text[:300]}", flush=True)
        return {}
    try:
        return json.loads(r.json()["choices"][0]["message"]["content"]).get("cards", {})
    except (ValueError, KeyError, IndexError):
        return {}


def valid(name, card):
    keys = {"pose", "draw", "marks", "similar", "difference"}
    if not isinstance(card, dict) or not keys <= card.keys():
        return "missing fields"
    if card["pose"] not in POSES:
        return f"unknown pose {card['pose']!r}"
    if not re.fullmatch(r"[A-Z][a-z]+ [a-z-]+", card["similar"].strip()) or card["similar"].strip() == name:
        return f"bad similar {card['similar']!r}"
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=500)
    ap.add_argument("--model", default="gpt-5.5")
    ap.add_argument("--batch", type=int, default=10)
    ap.add_argument("--repose", metavar="POSE",
                    help="draft cards again for species whose card uses another pose than POSE (corrections are dropped)")
    a = ap.parse_args()

    cards = json.loads(CARDS.read_text())
    if a.repose:
        redo = {k for k, v in cards.items() if isinstance(v, dict) and v.get("pose") != a.repose}
        cards = {k: v for k, v in cards.items() if k not in redo}
    todo = [s for s in top_species(a.top) if s[0] not in cards]
    print(f"{len(todo)} species need cards", flush=True)
    batches = [todo[i:i + a.batch] for i in range(0, len(todo), a.batch)]
    added, skipped = 0, []
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for batch, result in zip(batches, pool.map(lambda b: draft(b, cards, a.model), batches)):
            for name, _, _ in batch:
                card = result.get(name)
                problem = valid(name, card) if card else "not returned"
                if problem:
                    skipped.append((name, problem))
                    continue
                cards[name] = {k: card[k].strip().rstrip(".") for k in ("pose", "draw", "marks", "similar", "difference")}
                cards[name]["drafted"] = a.model
                added += 1
    # Merge into the file as it is now (generate.py may have saved corrections meanwhile), under its lock.
    import fcntl, os
    with open(CARDS.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current = json.loads(CARDS.read_text())
        for name, card in cards.items():
            if a.repose and isinstance(current.get(name), dict) and current[name].get("pose") != a.repose:
                current[name] = card
            else:
                current.setdefault(name, card)
        tmp = CARDS.with_suffix(".tmp")
        tmp.write_text(json.dumps(current, ensure_ascii=False, indent=1) + "\n")
        os.replace(tmp, CARDS)
    print(f"added {added} cards; skipped {len(skipped)}: {skipped}")


if __name__ == "__main__":
    main()
