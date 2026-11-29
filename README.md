# Mammal stickers

Realistic, white-outlined stickers for the **mammal species with the most research-grade observations on iNaturalist**, with structured data for each: taxonomy, names in up to ~60 languages, Wikidata and GBIF IDs, body mass, IUCN status, and the reference photos each sticker was drawn from.

It follows the model of [huashu-bird-sticker](https://github.com/alchaincyf/huashu-bird-sticker), whose bird stickers power the [Bird Collage](https://glauberramos.github.io/inat/bird-collage.html), so the same kind of collage can work for mammals.

> **Status: draft.** **4,532 stickers**, one for **every mammal species with research-grade observations on iNaturalist** (Brazil's top 100 are all among them).
>
> Like [huashu-bird-sticker](https://github.com/alchaincyf/huashu-bird-sticker), species without openly licensed photos are drawn from iNaturalist photos under other licenses, or from the written description alone. By reference terms: 3,177 `open`, 16 `mixed`, 1,281 `restricted`, 58 `none` (text only).

- **Reference photos:** stickers are drawn from a board of up to four photos.
  - Openly licensed photos (CC0 / CC BY / CC BY-SA) come first: from Wikimedia Commons, with iNaturalist filling in when Commons doesn't have enough.
  - When a species has fewer than two of those, the board is filled with iNaturalist photos under any license (CC BY-NC, ND, all rights reserved), as [huashu-bird-sticker](https://github.com/alchaincyf/huashu-bird-sticker) does.
  - A species with no photo anywhere is drawn from its written description alone. Those stickers are more likely to contain mistakes.
  - `sticker.referenceTerms` says which case applies: `open`, `mixed`, `restricted` or `none`. Filter on it if the license of the references matters for your use.
  - The photos are only shown to the image model, never included here. Whether a drawing made from a photo is bound by that photo's license is not settled law.
- **Images:** `gpt-image-2.5-flare` (medium quality), via the OpenAI Images API.
- **Field-mark cards:** about 300 were written one at a time. The rest were drafted in batches by `gpt-5.5` and are marked `"drafted"`. None have been checked by an expert.
- **Review:** each sticker was reviewed by Claude against its reference photos and card. That is an AI check, not an expert one.

On iNaturalist, mammal observations are concentrated in few species: the top 100 cover about 73% of research-grade mammal observations and the top 500 about 94%. So the list grows in order of observations, and even a small set fills most of a typical user's mammal collage.

## Butterflies

The same pipeline also makes **1,000 butterfly stickers** for iNaturalist's top 1,000 butterfly species, in [`butterflies/`](butterflies/README.md).

## What's inside

| | |
|---|---|
| `stickers/<Order>/<Family>/<Genus_species>.webp` | The finished stickers: transparent WebP, white outline, 1,000 px on the long side, tagged as AI-generated in XMP metadata (IPTC `trainedAlgorithmicMedia`) |
| `prompts/<Order>/<Family>/<Genus_species>.md` | The prompt for each species, with its reference photos and the review rubric |
| `data/species.json` | One record per species, the complete dataset. Fields: [data/README.md](data/README.md) |
| `data/species.csv`, `data/names.csv`, `data/stickers.json` | Flattened and index versions of the same |
| `data/field-marks.json` | The field-mark cards the prompts are built from, with reviewer corrections |
| `data/review.json` | Review results of finished stickers |
| `data/rejected-references.json` | Reference photos rejected in review (museum skins, skulls, paintings, maps, dead animals), with the reason; the picker never uses them |
| `data/mdd/` | The Mammal Diversity Database v2.5, the full global mammal checklist (CC BY 4.0) |
| `scripts/build.py` | Fetches the species list, data and reference photos, and writes everything in `data/` and `prompts/` |
| `scripts/generate.py` | Generates a sticker image from a species' prompt and reference board with the OpenAI Images API |
| `scripts/finish.py` | Turns a generated image into a finished sticker and records its review |
| `scripts/draft_cards.py` | Drafts field-mark cards with an OpenAI text model for species that have none |
| `scripts/check_stickers.py` | Lists stickers with transparent gaps enclosed by the animal, to check the cut-out |
| `docs/how-the-stickers-are-made.md` | The method: loop, poses, review rubric, what to watch for |

## Making a sticker

Requires Python 3.9+, `pip install requests pillow numpy`, and an OpenAI API key in `OPENAI_API_KEY` or in a `.env` file (`OPENAI_API_KEY=...`, which is git-ignored).

```bash
python3 scripts/generate.py Procyon_lotor              # writes .cache/generated/Procyon_lotor/round1.png
# review it with the rubric at the bottom of the prompt; if it fails:
python3 scripts/generate.py Procyon_lotor --round 2 --corrections "Tail about half the body length, held low."
python3 scripts/finish.py .cache/generated/Procyon_lotor/round2.png Procyon_lotor --score 90 --pass
python3 scripts/build.py                                # update the data files
```

Each prompt also works by hand: attach its reference photos and send it to any image model that takes reference images. Details in [docs/how-the-stickers-are-made.md](docs/how-the-stickers-are-made.md).

## Rebuilding the data

```bash
python3 scripts/build.py --count 4600        # every species with research-grade observations; uses the cache in .cache/
python3 scripts/build.py --refresh           # fetch everything again
python3 scripts/build.py --count 3500        # extend the list
python3 scripts/build.py --place 6878:100    # also include a place's top species (here Brazil's top 100)
```

A species that already has a sticker keeps the reference board it was drawn from, so its photo credits stay correct. Species without a card in `data/field-marks.json` get data but no prompt; the script lists them. A hand-picked board in `references/<Genus_species>/` (photos, `board.jpg` and `references.json`) overrides the automatic one. None are included at the moment.

## License and credits

Stickers CC BY 4.0, data and scripts MIT; see [LICENSE.md](LICENSE.md).

- **Taxonomy and names:** iNaturalist.
- **IDs:** Wikidata (CC0).
- **Body mass:** EltonTraits 1.0 (CC0).
- **Global checklist:** the Mammal Diversity Database (CC BY 4.0).
- **Reference photos:** by the Wikimedia Commons and iNaturalist photographers credited for each species.
- **Method:** adapted from huashu-bird-sticker.

Full credits in [NOTICE.md](NOTICE.md).
