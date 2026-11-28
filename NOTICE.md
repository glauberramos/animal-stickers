# Notice

The AI-illustrated stickers are licensed under CC BY 4.0 and the data compiled by this project under MIT, to the extent that we hold rights in them (see [LICENSE.md](LICENSE.md)). The items below come from third parties and keep their own terms.

## Species list, taxonomy and names

The species list (the mammals with the most research-grade observations), taxonomy, common names in every language, Wikipedia links and IUCN categories come from the [iNaturalist](https://www.inaturalist.org/) API. iNaturalist's taxonomy largely follows the [Mammal Diversity Database](https://www.mammaldiversity.org/). **The license of iNaturalist's common names has not been confirmed for redistribution;** check iNaturalist's terms before publishing `data/names.csv` or the `names` field on their own.

Wikidata and GBIF identifiers come from [Wikidata](https://www.wikidata.org/) (CC0), matched on the iNaturalist taxon ID (property P3151).

## Body mass

`traits.massG` comes from **EltonTraits 1.0**: Wilman, H., Belmaker, J., Simpson, J., de la Rosa, C., Rivadeneira, M. M. & Jetz, W. (2014). EltonTraits 1.0: Species-level foraging attributes of the world's birds and mammals. *Ecology* 95: 2027. Data: <https://doi.org/10.6084/m9.figshare.3559887.v1>, [CC0](https://creativecommons.org/publicdomain/zero/1.0/). EltonTraits follows *Mammal Species of the World* 3 (2005). Where the iNaturalist name differs, `traits.source.name` gives the name the mass was taken from; species split since 2005 carry the mass of the species they were split from, and the domestic dog carries the wolf's.

## Reference photos

Each sticker is drawn with a board of up to four photos. Openly licensed photos (CC0, public domain, CC BY or CC BY-SA) come first, from Wikimedia Commons and then iNaturalist. A species with fewer than two such photos gets iNaturalist photos under any license (CC BY-NC, ND, all rights reserved), as huashu-bird-sticker does. A species with no photo at all is drawn from its written description alone.

The page, photographer and license of each photo are listed per species in `data/species.json` (`sticker.reference`, summarised in `sticker.referenceTerms`) and in its prompt file. The photos are only shown to the image model and linked, not included in this repository, and rights in them remain with their photographers. The stickers are newly generated illustrations, not edits of the photos; whether a drawing made from a photo is bound by that photo's license is not settled law.

If one of your photos was used as a reference for a sticker and you would rather it weren't, open an issue and we will replace the sticker.

## Method

The pipeline, pose rules, prompt layout and review rubric are adapted from [huashu-bird-sticker](https://github.com/alchaincyf/huashu-bird-sticker) by Huashu (CC BY 4.0 for its stickers; its method notes are in its `docs/`). This project does not reuse any of its artwork or data, and no affiliation or endorsement is implied.

## Global mammal checklist

`data/mdd/` is release v2.5 (2026-07-28) of the **Mammal Diversity Database** of the American Society of Mammalogists, unchanged: Mammal Diversity Database (2026). Mammal Diversity Database (Version 2.5) [Data set]. Zenodo. <https://doi.org/10.5281/zenodo.21654811>, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `MDD_v2.5_6904species.csv` lists 6,904 species (6,791 living, 113 recently extinct), one row each, with taxonomy, common names, authority, type locality, distribution and IUCN status; `META_v2.5.csv` describes its columns, `Diff_v2.4-v2.5.csv` lists the changes since v2.4 and `release.toml` is the release record. The synonym file (`Species_Syn_v2.5.csv`, 68 MB) is not included.
