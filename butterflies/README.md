# Butterfly stickers

Realistic, white-outlined stickers for the **1,000 butterfly species (Papilionoidea) with the most research-grade observations on iNaturalist**. Each species also has structured data: taxonomy, names in up to ~50 languages, Wikidata and GBIF IDs, IUCN status, and the reference photos its sticker was drawn from.

They are made the same way as the mammal stickers in this repository, with the same scripts. Run them with `STICKER_GROUP=butterflies`.

> **Status: draft.** 1,000 stickers, one for each species, covering the six butterfly families:
> - Nymphalidae: 442
> - Lycaenidae: 203
> - Hesperiidae: 157
> - Pieridae: 106
> - Papilionidae: 72
> - Riodinidae: 20

## How they look

- **Wings open, seen from above:** 822 species. This is how most butterflies are identified and how a set specimen looks.
- **Wings closed, seen from the side:** 178 species whose underside is what identifies them. These are:
  - the eighty-eights (*Callicore*, *Diaethria*) and relatives
  - hairstreaks, silverlines and pierrots
  - satyrs and rings
  - glasswings
  - owl butterflies and leafwings
  - Jezebels (*Delias*)
- The reference photos are the authority on the wing pattern. Where the drafted field-mark card disagrees with the photos, the prompt tells the model to follow the photos.

## Reference photos

The policy is the same as for the mammals:
- **Open licences first.** Photos under CC0, CC BY or CC BY-SA are used first: from Wikimedia Commons, then iNaturalist.
- **Other licences only as a fallback.** iNaturalist photos under other licences fill a board only when fewer than two open ones exist. In practice, every one of these 1,000 species had enough openly licensed photos: `referenceTerms` is `open` for all of them.
- **Excluded photos.** Photos of eggs, caterpillars, pupae, freshly emerged (teneral) adults, mating pairs, pinned or set specimens, and dead butterflies are skipped.

## Cards and review

- **Field-mark cards.** Four were written by hand: Monarch, Red Admiral, Green Hairstreak and Eastern Tiger Swallowtail. The rest were drafted by `gpt-5.5`, are marked `"drafted"` and have not been checked by a lepidopterist.
- **Review.** Claude checked every sticker against its reference photos, twice; the second pass was stricter. 56 stickers were redrawn with corrections that are saved in their cards. Some examples:
  - glasswings drawn opaque
  - a swallowtail drawn with tiger stripes
  - checkered skippers drawn plain
  - Jezebels whose identifying underside was not shown

  This is an AI check, not an expert one.

## Files

| | |
|---|---|
| `stickers/<Family>/<Genus_species>.webp` | The stickers: transparent WebP, white outline, 1,000 px on the long side, tagged as AI-generated in XMP metadata |
| `prompts/Lepidoptera/<Family>/<Genus_species>.md` | The prompt for each species, with its reference photos and the review rubric |
| `data/species.json`, `species.csv`, `names.csv`, `stickers.json` | The data, in the same format as the mammals (see `../data/README.md`) |
| `data/field-marks.json` | The field-mark cards, with reviewer corrections |
| `data/review.json` | Review results |

## Rebuilding

Each script reads the group from the `STICKER_GROUP` environment variable, so every command starts with it:

```bash
STICKER_GROUP=butterflies python3 scripts/build.py --count 1000
```

```bash
STICKER_GROUP=butterflies python3 scripts/generate.py Danaus_plexippus
```

```bash
STICKER_GROUP=butterflies python3 scripts/finish.py .cache/generated/Danaus_plexippus/round1.png Danaus_plexippus --score 90 --pass
```

Stickers are CC BY 4.0, and the data and scripts are MIT, as for the rest of the repository.
