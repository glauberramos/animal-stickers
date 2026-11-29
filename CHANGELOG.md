# Changelog

## Butterflies 0.1.0-draft (2026-11-29)

- **1,000 butterfly stickers**, one for each of the 1,000 butterfly species (Papilionoidea) with the most research-grade observations on iNaturalist, in `butterflies/`. See [butterflies/README.md](butterflies/README.md).
- `scripts/groups.py`: the scripts now serve more than one collection. `STICKER_GROUP` picks `mammals` (the default) or `butterflies`. The group sets the taxon, folders, poses, prompt wording, review rubric and which photo annotations rule a reference out. All 4,532 mammal prompts render byte-identical.
- Two butterfly poses: wings open seen from above (822), and wings closed seen from the side for species identified by the underside (178).
- The butterfly prompt treats the reference photos as the authority on the wing pattern.
- `draft_cards.py --repose POSE` redrafts cards that use another pose.

## 0.10.0-draft (2026-11-28)

- **A sticker for every mammal species with research-grade observations on iNaturalist: 4,532**, up from 2,755 for the top 3,000 (1,777 new).
- 1,532 more field-mark cards drafted by `gpt-5.5`.
- **Reference policy follows huashu-bird-sticker.** Openly licensed photos (CC0 / CC BY / CC BY-SA, from Commons first) are still preferred. A species with fewer than two of them gets iNaturalist photos under any license (CC BY-NC, ND, all rights reserved). Those photos are only shown to the image model, never redistributed, and each is marked `"open": false`. A species with no photo at all is drawn from its card alone.
- `sticker.referenceTerms` gives the case for each species: `open` (3,177), `mixed` (16), `restricted` (1,281) or `none` (58, drawn from the text alone and more likely to contain mistakes). Filter on it if the references' licenses matter for your use.
- Every new sticker was reviewed by Claude against its reference board (or only its card, for text-only ones). About 40 needed a second or third round:
  - primates with genitals showing, or a tail drawn on a gibbon
  - a babirusa's tusks drawn coming out of the mouth instead of through the snout
  - drafted cards that got a coat colour wrong (a cuscus, an uacari, a titi)
  - bats with faces hidden, tongues out or the wrong nose leaf
  - gliding membranes drawn as a cord
  - moles drawn as shrews
- About 90 photos were rejected in review as not showing the animal: skulls, spectrograms, range maps, burrows, droppings, statues, paintings and plates.
- `data/rejected-references.json`: photos rejected in review, by page URL, with the reason. `build.py` never picks them again.
- `build.py`:
  - Any-license iNaturalist fallback (see above), text-only prompts, `referenceTerms`, `--research-missing` (search again for species that had no photo) and `--no-commons FILE` (iNaturalist-only boards for species whose Commons files Wikimedia refuses to serve to automated clients).
  - Wikidata items, GBIF IDs and chosen images are looked up 50 species at a time, and one request checks 50 Commons categories, so empty ones are skipped. Picking boards takes about 12 times fewer Wikimedia API requests.
  - Commons thumbnails always use a standard width: Wikimedia refuses downloads of original files from automated clients.
  - Requests to `thumb.wikimedia.org` are paced, and `WIKIMEDIA_INTERVAL` sets the pace.
  - A `Retry-After` longer than two minutes fails fast.
  - Wikidata SPARQL queries are chunked (one GET with every ID returned HTTP 414); when the query service is down, IDs come from the Wikidata API.
- `generate.py` draws species without a reference photo with the generations endpoint, and waits as long as Wikimedia's `Retry-After` asks when downloading reference photos.
- `draft_cards.py` retries dropped connections and server errors instead of losing the whole run.

## 0.9.0-draft (2026-11-27)

- Global ranks 2,501–3,000 from Wikimedia Commons-first boards: **2,755 stickers** in total (350 new). Commons was thin for these (15 boards with four Commons photos, 231 mixed, 104 iNaturalist only); 150 of the 500 have no reusable photo, 245 in all. 345 of 350 passed on round 1; 5 needed more (primates with genitals or a coloured rump showing, an animal on a branch, a bat with a doubled head).
- `build.py`: species the last build found no reusable photo for are not searched again unless `--refresh`; prompts fall back to the scientific name when a species has no English name.
- Cleared about 24 GB of working cache (downloaded API responses and photos, rejected and superseded generation rounds, reference boards); the approved originals are kept.
- Moved to its own repository, <https://github.com/glauberramos/mammal-stickers>: the stickers' XMP rights link, the scripts' User-Agent and the docs point there (the XMP was rewritten in place, the images are unchanged). `build.py --count` now defaults to 3,000, the current set. LICENSE.md includes the MIT text.

## 0.8.0-draft (2026-11-27)

- Global ranks 2,001–2,500, all from Wikimedia Commons-first reference boards: **2,405 stickers** in total (425 new). Commons was thinner for these rarer species (36 boards with four Commons photos, 294 mixed, 95 iNaturalist only); 75 of the 500 have no reusable photo anywhere, 95 in all. 416 of 425 passed on round 1; 9 needed a second round (primates with a coloured rump, bats with odd poses, a shrew's oversized ears).
- 500 more field-mark cards drafted by `gpt-5.5`.

## 0.7.0-draft (2026-11-27)

- **Wikimedia Commons first**: reference boards now come from Commons (the Wikidata image, Featured/Quality/Valued images, the male category for male cards, then the species category), with iNaturalist photos only filling in. Skips skulls, maps, tracks, dead or stuffed animals, juveniles, paintings, book plates, costumes, toys and statues (by file name and Commons category), unnamed authors, near-greyscale and mostly-white images. Each photo records its `source`. 1,111 species have four Commons photos, 677 a mix, 192 iNaturalist only.
- **All stickers redone** from the new boards: **1,980 stickers** for the global top 2,000 (465 of them new). 1,959 passed on round 1; 21 needed a second round, mostly primates with genitals or a bare rump showing, animals drawn on a branch, and two bats. The 20 species left have no reusable photo anywhere.
- The `walking-primate` pose now asks for the groin to be covered by the hind leg.
- `build.py`: references picked 8 species at a time with a shared iNaturalist rate limiter (about 4x faster); `--fresh-references-global N` and `--keep-references-top M` redo boards for a rank range; existing stickers keep the board they were made from; Wikimedia requests are paced to its limit for a contact User-Agent (the project URL), and 429s honour Retry-After.
- `generate.py`: retries dropped connections; caches reference photos by URL; sends the project User-Agent.
- `finish.py` writes `review.json` under a lock, so parallel runs no longer lose records.

## 0.6.0-draft (2026-11-26)

- **544 stickers**: the global top 500 and the Brazil top 100 (264 new). 254 of the 264 passed on round 1; the 10 redone were mostly images with text or comparison insets drawn in, plus a vole tail, a sperm whale's teeth and a horseshoe bat's nose leaf.
- `scripts/draft_cards.py`: drafts field-mark cards with `gpt-5.5`; 259 cards drafted this way are marked `"drafted": "gpt-5.5"` and not checked by an expert.
- Review against the reference photos: each drawing is reviewed next to its reference board, not only against the card.
- Corrections are written back into the card (`corrections` in `data/field-marks.json`) and carried into the prompt on every build; the 20 corrections from earlier second rounds were backfilled.
- Prompts now forbid text, labels, diagrams, comparison panels and insets.
- **Cut-out fix**: the background is removed only where it is both the background grey and flat; before, pale grey fur touching the background (a mule deer's face, a mountain goat, grey squirrels) was cut away. Whiskers no longer get their own white outline petals, and specks not attached to the animal are dropped. All stickers were re-cut except the Common Raccoon, whose source image is missing.
- `scripts/check_stickers.py`: lists stickers with enclosed transparent gaps, to check cut-outs.
- XMP metadata now includes `Iptc4xmpExt:AISystemUsed`, as the bird stickers do.

## 0.5.0-draft (2026-11-26)

- Stickers for global ranks 151–200: **280 stickers** in total, one for every species in the dataset (global top 200 + Brazil top 100). 42 of 44 passed on round 1; Mexican Free-tailed Bat and Richardson's Ground Squirrel needed a second round.
- `data/mdd/`: the Mammal Diversity Database v2.5 (6,904 species, CC BY 4.0), the full global mammal checklist, with its column metadata and changes since v2.4. Credit in NOTICE.

## 0.4.0-draft (2026-11-26)

- Stickers for global ranks 21–150: **236 stickers** in total (global top 150 + Brazil top 100). 116 of the 117 made with the new settings passed on round 1; Pallas's Squirrel and Chacma Baboon needed a second round.
- Cheaper generation: `generate.py` now defaults to `gpt-image-2.5-flare` at medium quality and shrinks the reference board to 768 px (`--board-px`), about $0.015 per image instead of about $0.18. Chosen after a side-by-side test on six hard species against the approved `gpt-image-2` high stickers. It also saves the API's token usage next to each image, and has `--prompt-file` and `--name` for comparisons.
- The `swimming` pose now asks for no teeth showing (the 2.5 models drew teeth on dolphins).
- Field-mark cards for global ranks 101–200 (draft, unreviewed); prompts for 151–200 are built but not generated.
- More EltonTraits name aliases (jackal, Maasai giraffe, ground squirrels, least chipmunk, donkey, goat, Galápagos sea lion).

## 0.3.0-draft (2026-11-26)

- Stickers for the **top 100 mammal species in Brazil** (iNaturalist place 6878), 99 new (the cat was already done): 94 passed on round 1 and 5 on round 2 after corrections (Jaguar, Crab-eating Raccoon, Southern Tigrina, Pallas's Long-tongued Bat, Common Vampire Bat). 119 stickers in total.
- `build.py --place PLACE_ID:COUNT` adds a place's top species to the dataset; each record has `inaturalist.lists` with its global and per-place rank.
- New `flying-bat` pose for bats.
- 116 new field-mark cards for Brazilian species (draft, unreviewed), including cards for Brazil ranks 101–130 that are not yet generated.
- The Wikidata lookup no longer stops the build when the Wikidata Query Service is down; it keeps the IDs from the last build, so the new Brazilian species have no Wikidata or GBIF IDs yet.
- `generate.py` retries rate limits and server errors.
- `finish.py` also removes background grey enclosed by the animal (between a sloth's arms and the branch, between a monkey's tail and legs), and has `--recut` to redo a sticker without touching its review. All 119 stickers were re-cut.
- Thinner white outline, about 11 px on a 1,000 px sticker (was about 30 px), to match huashu-bird-sticker.

## 0.2.0-draft (2026-11-26)

- Stickers for the top 20 species (19 new), made with `gpt-image-2` and reviewed by Claude with the rubric: 14 passed on round 1, 5 on round 2 after corrections (Mule Deer, Moose, Eastern Chipmunk, Eastern Cottontail, American Beaver).
- New `scripts/generate.py`: builds the reference board, calls the OpenAI Images API, and saves rounds to `.cache/generated/`. `--corrections` appends reviewer corrections; `--style` attaches an approved sticker of a related species as image 2 for rendering and pose only, as huashu-bird-sticker does.

## 0.1.0-draft (2026-11-22)

- First draft: the 100 mammal species with the most research-grade iNaturalist observations.
- Data: taxonomy and names (iNaturalist), Wikidata and GBIF IDs, body mass (EltonTraits 1.0), IUCN status.
- Field-mark cards for all 100 species (unreviewed), reference boards of up to four CC0 / CC BY / CC BY-SA photos each, and one prompt per species.
- Scripts: `build.py` (data and prompts) and `finish.py` (cut-out, outline, metadata, review record).
- First sticker: Common Raccoon, from a hand-picked reference board (`references/Procyon_lotor/`), review score 95.
- `build.py` uses hand-picked boards in `references/<Genus_species>/` when they exist.
