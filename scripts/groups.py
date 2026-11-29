"""Sticker groups: the taxon, folders, poses and prompt wording that differ between collections.

The scripts work on one group at a time, chosen with the STICKER_GROUP environment variable
(default "mammals"), e.g.  STICKER_GROUP=butterflies python3 scripts/build.py --count 1000
"""
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

MAMMAL_POSES = {
    "standing": {
        "canvas": "1536x1024 landscape",
        "text": "standing, side view: all four legs visible, near and far legs slightly apart; all four feet "
        "flat on an invisible horizontal ground line, soles at the same height; head held at its natural "
        "height; tail in its natural relaxed carry for this species; no ground, grass, rock or snow drawn.",
    },
    "upright-kangaroo": {
        "canvas": "1024x1536 portrait",
        "text": "resting upright on its long hind feet, side view: hind feet flat on an invisible horizontal "
        "ground line, the tail lying along that line behind it so feet and tail form a tripod; forearms held "
        "loosely in front of the chest; no ground drawn.",
    },
    "walking-primate": {
        "canvas": "1536x1024 landscape",
        "text": "walking on all fours, side view: both hands and both feet flat on an invisible horizontal "
        "ground line; tail in its natural carry for this species; the groin covered by the hind leg, no genitals "
        "visible; no branch or ground drawn.",
    },
    "swimming": {
        "canvas": "1536x1024 landscape",
        "text": "swimming, seen exactly from the side: body horizontal and straight, mouth closed with no teeth showing, flippers "
        "relaxed, tail flukes horizontal and seen edge-on; no water, splash, bubbles or light rays drawn.",
    },
    "hauled-out-seal": {
        "canvas": "1536x1024 landscape",
        "text": "lying on its belly, side view, on an invisible horizontal ground line; head and chest raised "
        "on the front flippers; hind flippers together behind; no rock, sand or water drawn.",
    },
    "upright-sea-lion": {
        "canvas": "1536x1024 landscape",
        "text": "propped upright on its front flippers, side view, on an invisible horizontal ground line; "
        "head raised; hind flippers turned forward under the body; no rock or water drawn.",
    },
    "floating-back": {
        "canvas": "1536x1024 landscape",
        "text": "floating on its back, seen from the side: head raised and turned toward the viewer, front "
        "paws resting on the chest, hind feet raised at the far end; no water drawn.",
    },
    "flying-bat": {
        "canvas": "1536x1024 landscape",
        "text": "in flight, seen from below and slightly in front, wings fully spread and symmetrical so the "
        "wing membranes, fingers and the membrane between the legs are visible; head turned toward the viewer "
        "with the face, ears and nose leaf (if any) fully visible; no background drawn.",
    },
    "hanging": {
        "canvas": "1536x1024 landscape",
        "text": "hanging below one short, straight, horizontal branch by all four limbs, back toward the "
        "ground, head turned toward the viewer; draw only that plain bare branch, cut off cleanly at both "
        "ends just beyond the hands and feet; no leaves.",
    },
    "clinging-trunk": {
        "canvas": "1024x1536 portrait",
        "text": "clinging to a short upright section of a smooth tree trunk, side view, head turned toward "
        "the viewer; draw only that plain trunk section, cut off flat at the top and bottom; no leaves.",
    },
}

BUTTERFLY_POSES = {
    "open-dorsal": {
        "canvas": "1536x1024 landscape",
        "text": "wings fully open and flat, seen from directly above (upperside view), like a set specimen but "
        "alive: body vertical in the centre with the head at the top, the four wings spread symmetrically, the "
        "hind edge of each forewing just overlapping the front of the hindwing so no part of either wing is "
        "hidden; antennae spread up and outward in a V; legs tucked out of sight; no flower, leaf or ground drawn.",
    },
    "closed-lateral": {
        "canvas": "1536x1024 landscape",
        "text": "perched with the wings closed together above the back, seen exactly from the side so the whole "
        "underside of the forewing and hindwing is visible, head toward the left; standing on its legs on an "
        "invisible horizontal line; antennae raised forward; proboscis coiled; no flower, leaf or ground drawn.",
    },
}

MAMMAL_PROMPT = {
    "rule": """TAIL: draw the whole tail at its true length and shape for this species. The canvas
has room on purpose: never shorten, curl or crop the tail, ears, horns or antlers to
make them fit.""",
    "image_note": """Image 1: reference photos of this species (several may be combined). Use them only
to check coat colour, markings, head, ears, horns or antlers, legs, feet, tail and
proportions; pose and angle follow the written rules, don't copy the photos; don't
draw watermarks, text, collars, tags or people from the photos.""",
    "text_only_note": """No reference photo: draw this species from the description below and what is
known about it; where the description is silent, keep to the plainest look typical
of its genus rather than inventing marks.""",
    "style": """{canvas} canvas. Draw only one animal, complete and centred, with space all around;
nose, ears, feet and tail tip inside the frame. The whole background flat light grey
#D9D9D9, no shadow; no white outline or sticker border around the animal. Realistic
photographic look, crisp fur, like a standard image in an authoritative field guide;
not an illustration, not a cartoon. Rules: head toward the left of the frame, camera
at the animal's eye level, body turned slightly toward the viewer, about 15 degrees;
head in profile or three-quarter view, with the eye, ears and muzzle fully visible;
mouth closed. No text, labels, captions, diagrams, comparison panels or insets anywhere. Fur lies naturally and follows the body; don't add grid, scale or
ring textures the species doesn't have; spots and stripes vary naturally in size and spacing like on a real
animal, never in neat dot grids or a checkerboard.""",
    "subject": "animal",
    "review": """Score 0–4 on each: identification, coat and markings, head (eyes, ears, muzzle,
horns or antlers), legs, feet and tail, proportions. Passes only if every score is
at least 3, identification is 4, and it would work as this species' plate in a field
guide. If it fails, write 1–3 corrections as sentences that can go straight into the
prompt (e.g. "tail about a third of the body length, held low"), add them under
"Corrections (these win over anything above):" and generate again.""",
}

BUTTERFLY_PROMPT = {
    "rule": """WINGS: draw all four wings complete, at their true shape for this species, with any
hindwing tails, lobes or scalloped edges. The canvas has room on purpose: never crop,
shorten or fold the wings, tails or antennae to make them fit.""",
    "image_note": """Image 1: reference photos of this species (several may be combined). They are the
authority on how this butterfly looks: copy the upperside wing pattern and colours from
the photos that show the wings open, faithfully (ground colour, every band, spot,
eyespot and border, wing shape and tails). Where the written description below
disagrees with the photos, follow the photos. If a photo shows only the closed wings,
use it for body, antennae and wing shape, not for the upperside pattern. Pose and
angle follow the written rules, don't copy the photos; don't draw flowers, leaves,
fingers, pins, labels or text from the photos.""",
    "text_only_note": """No reference photo: draw this species from the description below and what is
known about it; where the description is silent, keep to the plainest pattern typical
of its genus rather than inventing marks.""",
    "style": """{canvas} canvas. Draw only one butterfly, complete and centred, with space all
around; wing tips, hindwing tails and antenna tips inside the frame. The whole
background flat light grey #D9D9D9, no shadow; no white outline or sticker border
around the butterfly. Realistic photographic look, crisp wing scales and a furry
body, like a standard plate in an authoritative field guide; not an illustration,
not a cartoon. The left and right wings are mirror images of each other. Copy the
wing pattern of this species faithfully: the number, shape and position of bands,
spots, eyespots and veins; never invent eyespots, bands, colours or iridescence the
species doesn't have, and never draw patterns as neat grids. No text, labels,
captions, pins, diagrams, comparison panels or insets anywhere.""",
    "subject": "butterfly",
    "review": """Score 0–4 on each: identification, wing pattern and colours, wing shape and tails,
body, head and antennae, proportions. Passes only if every score is at least 3,
identification is 4, and it would work as this species' plate in a field guide. If
it fails, write 1–3 corrections as sentences that can go straight into the prompt
(e.g. "a single white band across the forewing, not two"), add them under
"Corrections (these win over anything above):" and generate again.""",
}

GROUPS = {
    "mammals": {
        "taxon": 40151,  # Mammalia
        "label": "mammal",
        "data": ROOT / "data",
        "prompts": ROOT / "prompts",
        "stickers": "stickers/{order}/{family}/{stem}.webp",
        "poses": MAMMAL_POSES,
        "prompt": MAMMAL_PROMPT,
        # iNat annotation values that rule a photo out: dead, scat, track, bone, molt, hair, construction, juvenile
        "skip_values": {19, 25, 26, 27, 28, 31, 35, 8},
        "body_mass": True,  # EltonTraits covers mammals
        "commons_skip_extra": "",
    },
    "butterflies": {
        "taxon": 47224,  # Papilionoidea
        "label": "butterfly",
        "data": ROOT / "butterflies" / "data",
        "prompts": ROOT / "butterflies" / "prompts",
        "stickers": "butterflies/stickers/{family}/{stem}.webp",
        "poses": BUTTERFLY_POSES,
        "prompt": BUTTERFLY_PROMPT,
        # dead, teneral (crumpled wings), pupa, nymph, larva, egg, juvenile, egg (evidence), molt, construction
        "skip_values": {19, 3, 4, 5, 6, 7, 8, 30, 28, 35},
        "body_mass": False,
        # file names of caterpillars, chrysalises, eggs, pinned or set specimens and genitalia preparations
        "commons_skip_extra": r"caterpillars?|larvae?|pupae?|chrysalis|chrysalides|eggs?|ova|genitalia|pinned|"
                              r"collection|drawer|cabinet|holotype|paratype|mating|copula",
    },
}

NAME = os.environ.get("STICKER_GROUP", "mammals")
if NAME not in GROUPS:
    raise SystemExit(f"STICKER_GROUP must be one of {', '.join(GROUPS)}, not {NAME!r}")
GROUP = GROUPS[NAME]
