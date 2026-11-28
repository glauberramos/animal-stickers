# Data

`species.json` is the complete dataset, one record per species, in order of research-grade observations on iNaturalist (most first). Every file here except `field-marks.json`, `review.json` and `mdd/` is written by `scripts/build.py`; edit the cards and rebuild.

| File | Contents | Edited by |
|---|---|---|
| `species.json` | Everything below | build.py |
| `species.csv` | Taxonomy, main IDs, mass, status, pose, sticker and reference columns, flattened for spreadsheets (a board's pages, authors and licenses are joined with `\|`) | build.py |
| `names.csv` | Common names in every language iNaturalist has, one column per locale | build.py |
| `stickers.json` | Small index for web pages: names, iNat ID, mass, sticker path and status | build.py |
| `field-marks.json` | The field-mark card for each species: pose, what to draw, key marks, the look-alike and how it differs, and reviewer `corrections`. Cards marked `"drafted"` were written by a text model. **Not checked by experts** | by hand, scripts/draft_cards.py, scripts/generate.py (corrections) |
| `review.json` | Review results of finished stickers | scripts/finish.py |

## Fields in `species.json`

| Field | What it is | Source |
|---|---|---|
| `id` | `Genus_species`, used for file names | iNaturalist name |
| `rank` | Position by research-grade observations | iNaturalist |
| `scientificName` | | iNaturalist |
| `taxonomy` | Order, family, genus | iNaturalist |
| `names` | Common names keyed by iNaturalist locale; `en` is iNaturalist's preferred English name | iNaturalist |
| `ids` | iNaturalist taxon ID, Wikidata QID, GBIF key | iNaturalist; Wikidata |
| `inaturalist` | Research-grade observation count when built; English Wikipedia link; `lists`: the species' global rank and its rank in each place added with `--place` | iNaturalist |
| `traits.massG` | Adult body mass in grams; `source.name` is the EltonTraits name it was taken from | EltonTraits 1.0 |
| `conservation.iucn` | Global IUCN Red List category as listed on iNaturalist; `null` for domestic animals and for taxa IUCN assesses under another name (e.g. *Giraffa giraffa*) | iNaturalist |
| `fieldMarks` | The card from `field-marks.json` | this project |
| `sticker` | File path, status (`pending` → `draft` → `approved`), review score and quality-bar flag, license, and the reference board it is drawn from (each photo's `source`, page, author and license, and `"open": false` for a photo that is not CC0 / CC BY / CC BY-SA; `null` when no photo was found and the sticker was drawn from the description alone). `referenceTerms` summarises it: `open`, `mixed`, `restricted` or `none` | this project |

## Notes

- Domestic cat, dog and horse are in the list because their feral and free-roaming observations reach research grade on iNaturalist.
- Taxonomy is iNaturalist's, so names match what the collage gets from the iNaturalist API without aliases. Where EltonTraits uses an older name, the mapping is in `ELTON_ALIASES` in `scripts/build.py`.
- `rank` and observation counts change as iNaturalist grows. Re-running `build.py --refresh` may change the list; finished stickers keep their files, and a species that drops out keeps its record in `review.json`.

## Global mammal checklist (`mdd/`)

The Mammal Diversity Database v2.5 (CC BY 4.0), the full list of 6,904 mammal species, unchanged from <https://doi.org/10.5281/zenodo.21654811>. Column definitions are in `mdd/META_v2.5.csv`. Credit and license: [NOTICE](../NOTICE.md).
