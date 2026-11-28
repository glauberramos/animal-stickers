#!/usr/bin/env python3
"""Build the mammal sticker draft: species list, data files and one image prompt per species.

Picks the N mammal species with the most research-grade observations on iNaturalist, then for each:
  - taxonomy, names in every language iNat has, IUCN status        (iNaturalist API)
  - Wikidata and GBIF IDs                                            (Wikidata, CC0)
  - body mass                                                        (EltonTraits 1.0, CC0)
  - a reference board of up to 4 photos, each CC0 / CC BY / CC BY-SA, by different photographers
    (Wikimedia Commons first, iNaturalist when Commons has too few)
and joins them with the hand-written cards in data/field-marks.json to write:
  data/species.json, data/species.csv, data/names.csv, data/stickers.json,
  prompts/<Order>/<Family>/<Genus_species>.md

API responses are cached in .cache/ so a re-run is cheap; pass --refresh to fetch again.
Requires: Python 3.9+, no packages.
Usage:    python3 scripts/build.py [--count 3000] [--place 6878:100] [--refresh]
"""
import argparse
import contextlib
import csv
import hashlib
import json
import os
import pathlib
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PROMPTS = ROOT / "prompts"
CACHE = ROOT / ".cache"
REFERENCES = ROOT / "references"  # hand-picked boards, one folder per species
INAT = "https://api.inaturalist.org/v1"
MAMMALIA = 40151
ELTON_URL = "https://ndownloader.figshare.com/files/5631084"  # EltonTraits 1.0 MamFuncDat.txt, CC0
UA = "mammal-stickers/0.9 (https://github.com/glauberramos/mammal-stickers) python-urllib"
VERSION = "0.10.0-draft"
REF_LICENSES = "cc0,cc-by,cc-by-sa"  # photo licenses that allow reuse and adaptation, including commercial
REF_PHOTOS = 4
# A species with fewer open photos than this gets its board filled with iNaturalist photos under any
# license (CC BY-NC, ND, all rights reserved), as huashu-bird-sticker does. They are only looked at by
# the image model, never redistributed; each item records its license and "open": false.
MIN_OPEN = 2

# EltonTraits follows Mammal Species of the World 3 (2005). Where iNat's current name differs, the
# MSW3 name it maps to. Species split since 2005 take the mass of the species they were split from.
ELTON_ALIASES = {
    "Otospermophilus beecheyi": "Spermophilus beecheyi",
    "Otospermophilus variegatus": "Spermophilus variegatus",
    "Callospermophilus lateralis": "Spermophilus lateralis",
    "Cervus canadensis": "Cervus elaphus",  # MSW3 lumped wapiti into red deer
    "Dasypus mexicanus": "Dasypus novemcinctus",  # split 2023
    "Neogale vison": "Neovison vison",
    "Bos bison": "Bison bison",
    "Giraffa giraffa": "Giraffa camelopardalis",  # split 2016
    "Notamacropus rufogriseus": "Macropus rufogriseus",
    "Cebus imitator": "Cebus capucinus",  # split 2013
    "Canis familiaris": "Canis lupus",
    "Equus caballus": "Equus caballus",
    "Erinaceus roumanicus": "Erinaceus concolor",  # split from E. concolor
    "Macaca fascicularis": "Macaca fascicularis",
    "Lupulella mesomelas": "Canis mesomelas",
    "Giraffa tippelskirchi": "Giraffa camelopardalis",
    "Urocitellus columbianus": "Spermophilus columbianus",
    "Otospermophilus douglasii": "Spermophilus beecheyi",  # split from California ground squirrel
    "Neotamias minimus": "Tamias minimus",
    "Equus asinus": "Equus africanus",
    "Capra hircus": "Capra aegagrus",
    "Zalophus wollebaeki": "Zalophus californianus",
}

# Pose rules, the mammal version of the bird repo's standard poses. canvas: width x height.
POSES = {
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
TALL = {"Giraffa giraffa", "Giraffa tippelskirchi"}  # standing, but needs a portrait canvas


_api_lock = threading.Lock()
_api_inflight = threading.Lock()
_api_next = [0.0]


def _wait_for_api_slot():
    """iNat asks for about one API request a second: space API calls 1.1 s apart across all threads.
    Photo files are static and are not limited."""
    with _api_lock:
        now = time.monotonic()
        wait = _api_next[0] - now
        _api_next[0] = max(now, _api_next[0]) + 1.1
    if wait > 0:
        time.sleep(wait)


# Seconds between Wikimedia requests. Thumbnails that have to be rendered fresh (rarely viewed files) are
# limited harder than the API: raise this (e.g. WIKIMEDIA_INTERVAL=1.5) for a pass that retries 429s.
WIKIMEDIA_INTERVAL = float(os.environ.get("WIKIMEDIA_INTERVAL", 0.35))
_commons_lock = threading.Lock()
_commons_next = [0.0]


def _wait_for_commons_slot():
    """Wikimedia allows a client with a contact User-Agent 200 requests a minute; stay under it."""
    with _commons_lock:
        now = time.monotonic()
        wait = _commons_next[0] - now
        _commons_next[0] = max(now, _commons_next[0]) + WIKIMEDIA_INTERVAL
    if wait > 0:
        time.sleep(wait)


def fetch(url, refresh=False, binary=False):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if path.exists() and not refresh:
        data = path.read_bytes()
    else:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        api = "api.inaturalist.org" in url or "query.wikidata.org" in url
        if "/w/api.php" in url or "upload.wikimedia.org" in url or "thumb.wikimedia.org" in url:  # Wikimedia APIs and image files
            _wait_for_commons_slot()
        # One API request in flight at a time (iNat stalls parallel connections from one client), at most
        # about one a second; static photo files are fetched in parallel.
        with _api_inflight if api else contextlib.nullcontext():
            for attempt in range(4):
                if api:
                    _wait_for_api_slot()
                try:
                    with urllib.request.urlopen(req, timeout=30) as r:
                        data = r.read()
                    break
                except urllib.error.HTTPError as e:
                    retry_after = int(e.headers.get("Retry-After") or 0)
                    # A server asking for more than two minutes (the Wikidata Query Service during an
                    # outage asks for 1,000 s) is better skipped: callers have a fallback.
                    if attempt == 3 or e.code not in (429, 500, 502, 503, 504) or retry_after > 120:
                        raise
                    # Throttled: wait as long as the server asks (Retry-After), at least 10 s.
                    time.sleep(max(10, retry_after) * (attempt + 1))
                except Exception:  # noqa: BLE001 - retry any network error, then give up
                    if attempt == 3:
                        raise
                    time.sleep(5 * (attempt + 1))
        tmp = path.with_name(path.name + f".{threading.get_ident()}.tmp")
        tmp.write_bytes(data)
        tmp.replace(path)

    return data if binary else json.loads(data)


def species_counts(params, count, refresh):
    """species_counts rows, paging past iNaturalist's limit of 500 per request."""
    rows, page = [], 1
    while len(rows) < count:
        q = urllib.parse.urlencode({**params, "per_page": min(count, 500), "page": page})
        batch = fetch(f"{INAT}/observations/species_counts?{q}", refresh)["results"]
        rows += batch
        if len(batch) < min(count, 500):
            break
        page += 1
    return rows


def top_species(count, refresh):
    rows = species_counts({"taxon_id": MAMMALIA, "quality_grade": "research"}, count + 20, refresh)
    return [(r["taxon"]["id"], r["count"]) for r in rows if r["taxon"]["rank"] == "species"][:count]


def place_species(place, count, refresh):
    """The top species in one iNaturalist place, as taxon IDs in order."""
    q = urllib.parse.urlencode({"taxon_id": MAMMALIA, "quality_grade": "research", "place_id": place, "per_page": 200})
    rows = fetch(f"{INAT}/observations/species_counts?{q}", refresh)["results"]
    return [r["taxon"]["id"] for r in rows if r["taxon"]["rank"] == "species"][:count]


def global_counts(ids, refresh):
    """Worldwide research-grade observation counts for the given taxon IDs."""
    out = {}
    for i in range(0, len(ids), 30):
        q = urllib.parse.urlencode({"taxon_id": ",".join(map(str, ids[i : i + 30])), "quality_grade": "research", "per_page": 30})
        for r in fetch(f"{INAT}/observations/species_counts?{q}", refresh)["results"]:
            out[r["taxon"]["id"]] = r["count"]
    return out


def taxa_details(ids, refresh):
    out = {}
    for i in range(0, len(ids), 30):
        batch = ",".join(str(x) for x in ids[i : i + 30])
        for t in fetch(f"{INAT}/taxa/{batch}?all_names=true", refresh)["results"]:
            out[t["id"]] = t
    return out


def names_by_locale(taxon):
    names = {}
    for n in sorted(taxon.get("names") or [], key=lambda n: n.get("position", 0)):
        loc = n.get("locale")
        if not n.get("is_valid") or loc in (None, "sci", "und") or loc in names:
            continue
        names[loc] = n["name"]
    if taxon.get("preferred_common_name"):
        names["en"] = taxon["preferred_common_name"]
    return dict(sorted(names.items(), key=lambda kv: (kv[0] != "en", kv[0])))


def iucn_status(taxon):
    for s in taxon.get("conservation_statuses") or []:
        if s.get("place") is None and "iucn" in (s.get("authority") or "").lower():
            return s.get("status", "").upper()
    s = taxon.get("conservation_status")
    if s and s.get("place") is None:
        return (s.get("status") or "").upper()
    return None


def wikidata_ids(inat_ids, refresh):
    def sparql_url(chunk):
        values = " ".join(f'"{i}"' for i in chunk)
        query = (
            "SELECT ?inat ?item ?gbif WHERE { VALUES ?inat {" + values + "} ?item wdt:P3151 ?inat. "
            "OPTIONAL { ?item wdt:P846 ?gbif } }"
        )
        return "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"format": "json", "query": query})

    out = {}
    try:
        # In chunks: one GET with every ID is longer than the service accepts (HTTP 414) past ~3,000.
        bindings = []
        for i in range(0, len(inat_ids), 500):
            bindings += fetch(sparql_url(inat_ids[i:i + 500]), refresh)["results"]["bindings"]
    except Exception as e:  # noqa: BLE001 - Wikidata Query Service is down or rate-limiting: keep the IDs we had
        print(f"Wikidata query failed ({e}); keeping the Wikidata/GBIF IDs from the last build and looking up "
              "the rest with the Wikidata API", flush=True)
        old = DATA / "species.json"
        for r in json.loads(old.read_text())["species"] if old.exists() else []:
            ids = {k: v for k, v in r["ids"].items() if k != "inaturalist"}
            if ids:
                out[r["ids"]["inaturalist"]] = ids

        return out
    for b in bindings:
        inat = int(b["inat"]["value"])
        out.setdefault(inat, {"wikidata": b["item"]["value"].rsplit("/", 1)[1], "gbif": b.get("gbif", {}).get("value")})
    return out


def elton_masses(refresh):
    text = fetch(ELTON_URL, refresh, binary=True).decode("latin-1")
    rows = list(csv.DictReader(text.splitlines(), delimiter="\t"))
    return {r["Scientific"]: float(r["BodyMass-Value"]) for r in rows if r.get("BodyMass-Value")}


# iNat annotation value IDs (GET /v1/controlled_terms). A reference must show a live animal, not
# tracks, scat or bones, and not a juvenile; where the card draws a male, annotated females are
# skipped and annotated males come first.
SKIP_VALUES = {19, 25, 26, 27, 28, 31, 35, 8}  # dead, scat, track, bone, molt, hair, construction, juvenile
MALE, FEMALE = 11, 10


def looks_like_colour_photo(photo, refresh):
    """Reject GIFs and near-greyscale images (mostly night trail-camera shots). Needs Pillow; without
    it every JPEG/PNG passes."""
    url = photo["url"]
    if not url.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png")):
        return False
    small = re.sub(r"/\d+px-", "/330px-", url) if photo.get("commons") else url.replace("/square.", "/small.")
    try:
        import io

        from PIL import Image
    except ImportError:
        return True
    im = Image.open(io.BytesIO(fetch(small, refresh, binary=True)))
    small_rgb = im.convert("RGB").resize((64, 64))
    sat = small_rgb.convert("HSV").getchannel("S")
    if sum(sat.tobytes()) / (64 * 64 * 255) <= 0.08:
        return False
    # Range maps, charts and scans are mostly flat white or one flat colour: skip them.
    px = list(small_rgb.getdata())
    white = sum(1 for r, g, b in px if min(r, g, b) > 235) / len(px)
    return white < 0.35


def author_of(photo, fallback):
    name = (photo.get("attribution_name") or "").strip()
    if name:
        return name
    m = re.match(r"\(c\)\s*(.+?)\s*, (some|all|no) rights", photo.get("attribution") or "", re.S)
    return m.group(1) if m else fallback or "unknown"


COMMONS = "https://commons.wikimedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
# Files whose names say they don't show a whole, live, adult animal in the flesh.
COMMONS_SKIP = re.compile(
    r"\b(skulls?|skeletons?|bones?|cranium|jaws?|teeth|tooth|maps?|ranges?|distribution|tracks?|footprints?|"
    r"scat|dung|feces|faeces|droppings|dead|roadkill|carcass|killed|taxidermy|taxidermied|mounted|stuffed|"
    r"specimens?|museum|drawings?|illustrations?|painting|engraving|lithograph|plates?|stamps?|coins?|logo|"
    r"diagram|x-ray|hunting|hunted|trophy|juveniles?|fawns?|calf|calves|cubs?|baby|babies|pups?|joeys?|"
    r"leucistic|albino|melanistic|spectrogram|sonogram|audio|costumes?|toys?|plush|statues?|sculptures?|"
    r"mascots?|dolls?|figurines?|easter|cartoon|emoji|tattoo)\b|\.(svg|gif|tiff?|webm|ogg|ogv|pdf|djvu)$",
    re.I,
)


# Commons categories that mark artwork, scans and specimens rather than photographs of live animals.
NOT_A_PHOTO = re.compile(
    r"paintings?|illustrations?|drawings?|engravings?|lithographs?|book plates?|plates from|"
    r"Biodiversity Heritage Library|scanned|old books|taxidermy|specimens|museum|skulls?|skeletons?|"
    r"costumes?|toys|plush|statues|sculptures|mascots|dolls|figurines|"
    r"maps|distribution|range of|signs|road signs|logos|diagrams|"
    r"dead animals|roadkill|stamps of|coins of|art by|artworks?",
    re.I,
)


# Photos rejected in review (a museum skin, a specimen plate, a photo of the wrong animal) by page URL,
# with the reason: the picker never uses them again.
REJECTED_PATH = DATA / "rejected-references.json"
REJECTED = set(json.loads(REJECTED_PATH.read_text())) if REJECTED_PATH.exists() else set()


def commons_api(params, refresh):
    q = urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    return fetch(f"{COMMONS}?{q}", refresh)


WD_BATCH = {}  # iNat taxon ID -> {"wikidata": QID, "gbif": ID or None, "p18": [file names]}, see prefetch_wikidata
CAT_FILES = {}  # Commons category title -> number of files in it, see prefetch_categories


def prefetch_wikidata(inat_ids, refresh):
    """Wikidata item, GBIF ID and chosen image(s) for many iNat taxa, 50 at a time: one search for 50
    iNat IDs and one wbgetentities for the items found. Wikimedia rate-limits per IP, so this is far
    cheaper than a search and two claim lookups per species."""
    for i in range(0, len(inat_ids), 50):
        chunk = inat_ids[i:i + 50]
        q = urllib.parse.urlencode({"action": "query", "list": "search", "srlimit": 50, "srprop": "", "format": "json",
                                    "srsearch": "haswbstatement:" + "|".join(f"P3151={x}" for x in chunk)})
        try:
            qids = [h["title"] for h in fetch(f"{WIKIDATA_API}?{q}", refresh).get("query", {}).get("search", [])]
            if not qids:
                continue
            q = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(qids), "props": "claims", "format": "json"})
            entities = fetch(f"{WIKIDATA_API}?{q}", refresh).get("entities", {})
        except Exception as e:  # noqa: BLE001 - these species fall back to the per-species lookup
            print(f"Wikidata batch failed ({e})", flush=True)
            continue

        def values(claims, prop):
            return [c["mainsnak"]["datavalue"]["value"] for c in claims.get(prop, []) if c.get("mainsnak", {}).get("datavalue")]

        for qid, ent in entities.items():
            claims = ent.get("claims", {})
            for inat in values(claims, "P3151"):
                if inat.isdigit() and int(inat) in chunk:
                    WD_BATCH.setdefault(int(inat), {"wikidata": qid, "gbif": (values(claims, "P846") or [None])[0],
                                                    "p18": values(claims, "P18")})
        if (i // 50) % 10 == 9:
            print(f"wikidata: {i + 50}/{len(inat_ids)}", flush=True)


def species_categories(name, wants_male):
    cats = [f"Featured pictures of {name}", f"Quality images of {name}", f"Valued images of {name}"]
    if wants_male:
        cats.append(f"{name} (male)")
    return cats + [name]


def prefetch_categories(cats, refresh):
    """How many files each Commons category has, 50 categories per request, so that empty ones (most
    Featured/Quality/Valued categories of rarer species, and missing categories) are not listed."""
    titles = [f"Category:{c}" for c in dict.fromkeys(cats)]
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        try:
            r = commons_api({"action": "query", "titles": "|".join(chunk), "prop": "categoryinfo"}, refresh)
        except Exception as e:  # noqa: BLE001 - these categories are simply listed as before
            print(f"Commons category batch failed ({e})", flush=True)
            continue
        norm = {n["to"]: n["from"] for n in r.get("query", {}).get("normalized", [])}
        for page in r.get("query", {}).get("pages", []):
            title = norm.get(page["title"], page["title"])
            CAT_FILES[title] = 0 if page.get("missing") else page.get("categoryinfo", {}).get("files", 0)
        if (i // 50) % 20 == 19:
            print(f"categories: {i + 50}/{len(titles)}", flush=True)


def wikidata_item(inat_id, refresh):
    """The Wikidata item for an iNaturalist taxon ID, via the search API (the SPARQL service is often
    down)."""
    q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": f"haswbstatement:P3151={inat_id}",
                                "format": "json"})
    hits = fetch(f"{WIKIDATA_API}?{q}", refresh).get("query", {}).get("search", [])
    return hits[0]["title"] if hits else None


def commons_files(name, inat_id, wants_male, refresh):
    """Commons file titles for a species, best first: the image(s) chosen on its Wikidata item, then
    Featured, Quality and Valued images of it, then (for a male card) its male category, then the
    species category itself."""
    titles = []
    if inat_id in WD_BATCH:
        titles += ["File:" + v for v in WD_BATCH[inat_id]["p18"]]
    elif qid := wikidata_item(inat_id, refresh):
        q = urllib.parse.urlencode({"action": "wbgetclaims", "entity": qid, "property": "P18", "format": "json"})
        for c in fetch(f"{WIKIDATA_API}?{q}", refresh).get("claims", {}).get("P18", []):
            value = c.get("mainsnak", {}).get("datavalue", {}).get("value")
            if value:
                titles.append("File:" + value)
    for cat in species_categories(name, wants_male):
        if CAT_FILES.get(f"Category:{cat}") == 0:  # known to be empty or missing
            continue
        members = commons_api({"action": "query", "list": "categorymembers", "cmtitle": f"Category:{cat}",
                               "cmtype": "file", "cmlimit": 50}, refresh)
        titles += [m["title"] for m in members.get("query", {}).get("categorymembers", [])]
    seen, out = set(), []
    for t in titles:
        if t not in seen and not COMMONS_SKIP.search(t):
            seen.add(t)
            out.append(t)
    return out[:60]


def commons_license(meta):
    lic = (meta.get("License", {}).get("value") or "").lower()
    if lic in ("cc0", "pd") or lic.startswith("cc-zero") or lic.startswith("pd-"):
        return "CC0" if lic.startswith("cc") else "Public domain"
    if re.fullmatch(r"cc-by(-sa)?(-\d(\.\d)?)?(-[a-z]+)?", lic):
        return (meta.get("LicenseShortName", {}).get("value") or lic).strip()
    return None  # NC, ND, GFDL-only, fair use, unknown


THUMB_SIZES = (1280, 960, 500, 330)  # standard Wikimedia thumbnail widths


def standard_thumb(ii):
    """A thumbnail URL in a standard width. For a photo narrower than the requested 1,200 px the API
    returns the original file instead, and Wikimedia refuses (HTTP 429) downloads of originals from
    automated clients; build a standard-width thumbnail URL for those."""
    url = ii.get("thumburl") or ii["url"]
    if "/thumb/" in url or "/commons/" not in ii["url"]:
        return url
    width = next((w for w in THUMB_SIZES if w < ii.get("width", 0)), None)
    if not width:
        return url
    base, name = ii["url"].split("?")[0].rsplit("/", 1)
    return f"{base.replace('/commons/', '/commons/thumb/', 1)}/{name}/{width}px-{name}"


def commons_items(name, inat_id, wants_male, refresh):
    """Reusable Commons photos of a species, by different people, in order of preference."""
    titles = commons_files(name, inat_id, wants_male, refresh)
    info = {}
    for i in range(0, len(titles), 50):
        r = commons_api({"action": "query", "titles": "|".join(titles[i:i + 50]), "prop": "imageinfo",
                         "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1200,
                         "iiextmetadatafilter": "License|LicenseShortName|Artist|Categories"}, refresh)
        for page in r.get("query", {}).get("pages", []):
            if page.get("imageinfo"):
                info[page["title"]] = page["imageinfo"][0]
    items, authors = [], set()
    for t in titles:
        ii = info.get(t)
        if not ii or ii.get("mime") not in ("image/jpeg", "image/png") or min(ii.get("width", 0), ii.get("height", 0)) < 500:
            continue
        meta = ii.get("extmetadata", {})
        lic = commons_license(meta)
        if not lic or NOT_A_PHOTO.search(meta.get("Categories", {}).get("value") or ""):
            continue
        author = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value") or "").strip()
        author = re.sub(r"\s+", " ", author)[:120]
        if not author or author.lower() in ("unknown", "anonymous") or author in authors:
            continue
        thumb = standard_thumb(ii)
        page = ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{t.replace(' ', '_')}"
        if page in REJECTED:
            continue
        if not looks_like_colour_photo({"url": thumb, "commons": True}, refresh):
            continue
        authors.add(author)
        items.append({
            "source": "commons",
            "page": page,
            "image": thumb,
            "author": author,
            "license": lic,
            "attribution": f"{author}, {lic}, via Wikimedia Commons",
        })
        if len(items) == REF_PHOTOS:
            break
    return items


NO_COMMONS = set()  # scientific names to skip Commons for (--no-commons)


def reference_board(taxon, wants_male, refresh):
    """Up to REF_PHOTOS reusable photos by different people: Wikimedia Commons first (the Wikidata
    image, Featured/Quality/Valued images, then the species category), filled up with iNaturalist
    photos only when Commons doesn't have enough."""
    try:
        commons = [] if taxon["name"] in NO_COMMONS else commons_items(taxon["name"], taxon["id"], wants_male, refresh)
    except Exception as e:  # noqa: BLE001 - Commons throttled or down: use iNaturalist for this species
        print(f"Commons failed for {taxon['name']} ({e}); using iNaturalist photos", flush=True)
        commons = []
    if len(commons) >= REF_PHOTOS:
        return {"type": "board", "items": commons}
    inat = inat_board(taxon, wants_male, refresh, skip_authors={i["author"] for i in commons})
    inat_items = (inat["items"] if inat["type"] == "board" else [inat]) if inat else []
    items = commons + [{"source": "inaturalist", **i} for i in inat_items][:REF_PHOTOS - len(commons)]
    if len(items) < MIN_OPEN:
        # Too few openly licensed photos: fill up with iNaturalist photos under any license.
        more = inat_board(taxon, wants_male, refresh, skip_authors={i["author"] for i in items}, any_license=True)
        more_items = (more["items"] if more["type"] == "board" else [more]) if more else []
        seen = {i["page"] for i in items}
        items += [{"source": "inaturalist", **i} for i in more_items if i["page"] not in seen][:REF_PHOTOS - len(items)]
    if not items:
        return None
    return {"type": "board", "items": items} if len(items) > 1 else {"type": "photo", **items[0]}


def inat_board(taxon, wants_male, refresh, skip_authors=(), any_license=False):
    """Up to REF_PHOTOS reusable iNaturalist photos by different people: the curated photos on the
    taxon's iNat page first, then the most-faved research-grade observations. With any_license, photos
    under any license (or none) qualify, open ones still first."""
    allowed = set(REF_LICENSES.split(","))
    if any_license:
        allowed = None
    candidates = [
        (tp["photo"], f"https://www.inaturalist.org/photos/{tp['photo']['id']}", author_of(tp["photo"], None))
        for tp in taxon.get("taxon_photos") or []
    ]
    base = {
        "taxon_id": taxon["id"],
        "quality_grade": "research",
        **({} if any_license else {"photo_license": REF_LICENSES}),
        "order_by": "votes",
        "per_page": 50,
    }
    # Observations annotated "Life Stage: Adult" first (term 1, value 2): votes alone let in fawns,
    # pups and nests of babies. Unannotated ones only fill the board if the adults run out.
    results = fetch(f"{INAT}/observations?{urllib.parse.urlencode({**base, 'term_id': 1, 'term_value_id': 2})}", refresh)
    results = results["results"] + fetch(f"{INAT}/observations?{urllib.parse.urlencode(base)}", refresh)["results"]
    observations = []
    for obs in results:
        values = {a.get("controlled_value_id") for a in obs.get("annotations") or []}
        if values & SKIP_VALUES or (wants_male and FEMALE in values):
            continue
        observations.append(((MALE not in values) if wants_male else False, obs))
    observations.sort(key=lambda pair: pair[0])  # stable: annotated males first, then adults, then the rest
    for _, obs in observations:
        page = f"https://www.inaturalist.org/observations/{obs['id']}"
        name = obs["user"].get("name") or obs["user"]["login"]
        candidates += [(p, page, author_of(p, name)) for p in obs.get("photos", [])[:1]]

    # Pre-check the first candidates' photos in parallel (static files, no rate limit); the loop below
    # then reads them from the cache.
    def ok(photo):
        return allowed is None or photo.get("license_code") in allowed

    if any_license:  # open photos first, then the rest; stable, so each keeps its order
        candidates.sort(key=lambda c: (c[0].get("license_code") or "") not in REF_LICENSES.split(","))
    first, firsts_authors, firsts_ids = [], set(), set()
    for photo, page, author in candidates:
        if ok(photo) and photo["id"] not in firsts_ids and author not in firsts_authors:
            first.append(photo)
            firsts_ids.add(photo["id"])
            firsts_authors.add(author)
        if len(first) >= REF_PHOTOS * 2:
            break
    with ThreadPoolExecutor(8) as pool:
        colour = dict(zip([p["id"] for p in first], pool.map(lambda p: looks_like_colour_photo(p, refresh), first)))

    items, authors, seen = [], set(skip_authors), set()
    for photo, page, author in candidates:
        if (not ok(photo) or photo["id"] in seen or author in authors
                or page in REJECTED or f"https://www.inaturalist.org/photos/{photo['id']}" in REJECTED):
            continue
        seen.add(photo["id"])
        if not (colour[photo["id"]] if photo["id"] in colour else looks_like_colour_photo(photo, refresh)):
            continue
        authors.add(author)
        items.append(
            {
                "page": page,
                "image": re.sub(r"/(square|medium|small|original)\.", "/large.", photo["url"]),
                "author": author,
                "license": (photo.get("license_code") or "all rights reserved").upper().replace("CC-", "CC ")
                if photo.get("license_code") else "All rights reserved",
                "attribution": photo.get("attribution"),
                **({} if photo.get("license_code") in REF_LICENSES.split(",") else {"open": False}),
            }
        )
        if len(items) == REF_PHOTOS:
            break
    if not items:
        return None
    return {"type": "board", "items": items} if len(items) > 1 else {"type": "photo", **items[0]}


def ancestor(taxon, rank):
    return next((a["name"] for a in taxon.get("ancestors", []) if a["rank"] == rank), None)


def corrections_block(card):
    """Reviewer corrections saved in the card (by generate.py --corrections), so a fix outlives one prompt."""
    fixes = card.get("corrections") or []
    return ("\n\nCorrections (these win over anything above):\n" + "\n".join(f"- {c}" for c in fixes)) if fixes else ""


IMAGE_NOTE = """Image 1: reference photos of this species (several may be combined). Use them only
to check coat colour, markings, head, ears, horns or antlers, legs, feet, tail and
proportions; pose and angle follow the written rules, don't copy the photos; don't
draw watermarks, text, collars, tags or people from the photos."""
TEXT_ONLY_NOTE = """No reference photo: draw this species from the description below and what is
known about it; where the description is silent, keep to the plainest look typical
of its genus rather than inventing marks."""


def render_prompt(rec, card, similar_name):
    pose = POSES[card["pose"]]
    image_note = IMAGE_NOTE if rec["sticker"]["reference"] else TEXT_ONLY_NOTE
    canvas = "1024x1536 portrait" if rec["scientificName"] in TALL else pose["canvas"]
    sim = f"{similar_name}, {card['similar']}" if similar_name else card["similar"]
    return f"""# {rec['names'].get('en') or rec['scientificName']} · *{rec['scientificName']}*

`{rec['taxonomy']['order']} / {rec['taxonomy']['family']}` · sticker: `{rec['sticker']['file']}`

{"Attach the reference photos listed below as image 1 (one image, or a board of several)." if rec["sticker"]["reference"] else "No reference photo was found: generate from the text alone."}

```
TAIL: draw the whole tail at its true length and shape for this species. The canvas
has room on purpose: never shorten, curl or crop the tail, ears, horns or antlers to
make them fit.

{image_note}

{canvas} canvas. Draw only one animal, complete and centred, with space all around;
nose, ears, feet and tail tip inside the frame. The whole background flat light grey
#D9D9D9, no shadow; no white outline or sticker border around the animal. Realistic
photographic look, crisp fur, like a standard image in an authoritative field guide;
not an illustration, not a cartoon. Rules: head toward the left of the frame, camera
at the animal's eye level, body turned slightly toward the viewer, about 15 degrees;
head in profile or three-quarter view, with the eye, ears and muzzle fully visible;
mouth closed. No text, labels, captions, diagrams, comparison panels or insets anywhere. Fur lies naturally and follows the body; don't add grid, scale or
ring textures the species doesn't have; spots and stripes vary naturally in size and spacing like on a real
animal, never in neat dot grids or a checkerboard.

This animal: {rec['names'].get('en') or rec['scientificName']}, {rec['scientificName']}. Draw the {card['draw']}.
Pose: {pose['text']}
Key points: {card['marks']}.
Difference from the most similar species (must be shown): {card['difference']}
(most similar: {sim}).{corrections_block(card)}
```

## References

{reference_lines(rec['sticker']['reference'])}

## Review

Score 0–4 on each: identification, coat and markings, head (eyes, ears, muzzle,
horns or antlers), legs, feet and tail, proportions. Passes only if every score is
at least 3, identification is 4, and it would work as this species' plate in a field
guide. If it fails, write 1–3 corrections as sentences that can go straight into the
prompt (e.g. "tail about a third of the body length, held low"), add them under
"Corrections (these win over anything above):" and generate again.
"""


def reference_terms(ref):
    """"open" when every reference photo is CC0 / public domain / CC BY / CC BY-SA, "restricted" when none
    is, "mixed" otherwise, and "none" for a sticker drawn from the written description alone."""
    if not ref:
        return "none"
    items = ref["items"] if ref["type"] == "board" else [ref]
    closed = sum(1 for i in items if i.get("open") is False)
    return "open" if not closed else "restricted" if closed == len(items) else "mixed"


def curated_board(stem):
    """A board picked by hand, in references/<Genus_species>/references.json, wins over the automatic one."""
    path = REFERENCES / stem / "references.json"
    if not path.exists():
        return None
    meta = json.loads(path.read_text())
    items = [{**i, "file": f"references/{stem}/{i['file']}"} for i in meta["items"]]
    board = REFERENCES / stem / "board.jpg"
    return {
        "type": "board",
        "curated": True,
        **({"board": f"references/{stem}/board.jpg"} if board.exists() else {}),
        "items": items,
    }


def reference_lines(ref):
    if not ref:
        return "None found on Wikimedia Commons or iNaturalist. Generate from the description alone, or pick a photo by hand."
    items = ref["items"] if ref["type"] == "board" else [ref]
    lines = []
    if ref.get("curated"):
        where = f"`{ref['board']}` (all four in one image)" if ref.get("board") else "the files below"
        lines.append(f"Picked by hand; attach {where}.\n")
    lines += [f"- [{i['author']}]({i['page']}), {i['license']} · [image]({i['image']})" for i in items]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=3000)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--no-commons", metavar="FILE",
                    help="file of scientific names (one per line) to pick iNaturalist-only boards for, e.g. species "
                    "whose Commons files Wikimedia refuses to serve to this client; their old boards are dropped")
    ap.add_argument("--research-missing", action="store_true",
                    help="search again for species the last build found no reference photo for")
    ap.add_argument("--fresh-references-global", type=int, default=0, metavar="N",
                    help="pick new reference photos for the global top N even if their stickers exist "
                    "(they must then be regenerated, so the credits match the images)")
    ap.add_argument("--keep-references-top", type=int, default=0, metavar="M",
                    help="with --fresh-references-global, keep the boards of the global top M")
    ap.add_argument("--place", action="append", default=[], metavar="PLACE_ID:COUNT",
                    help="also include the top COUNT species of an iNaturalist place, e.g. 6878:30 for Brazil")
    args = ap.parse_args()

    cards = json.loads((DATA / "field-marks.json").read_text())
    if args.no_commons:
        NO_COMMONS.update(n.strip() for n in pathlib.Path(args.no_commons).read_text().splitlines() if n.strip())
    top = top_species(args.count, args.refresh)
    lists = {tid: {"global": rank} for rank, (tid, _) in enumerate(top, 1)}
    for spec in args.place:
        place, count = (int(x) for x in spec.split(":"))
        extra = []
        for rank, tid in enumerate(place_species(place, count, args.refresh), 1):
            if tid not in lists:
                lists[tid] = {}
                extra.append(tid)
            lists[tid][f"place:{place}"] = rank
        counts = global_counts(extra, args.refresh)
        top += [(tid, counts.get(tid, 0)) for tid in extra]
    ids = [tid for tid, _ in top]
    taxa = taxa_details(ids, args.refresh)
    wd = wikidata_ids(ids, args.refresh)
    masses = elton_masses(args.refresh)
    review_path = DATA / "review.json"  # written by scripts/finish.py
    reviews = json.loads(review_path.read_text()) if review_path.exists() else {}
    english = {}

    # Reference boards for every species, 8 at a time: API calls stay 1.1 s apart, photo checks overlap.
    # A sticker that is already made keeps the board it was made from, whatever the photo picker would
    # choose today: the reference credits must match the image.
    previous, no_photo = {}, set()
    old_path = DATA / "species.json"
    if old_path.exists():
        made = set(reviews) | {d.name for d in (CACHE / "generated").glob("*") if (d / "round1.png").exists()}
        if args.fresh_references_global:  # a targeted redo: leave every other species' board as it is
            made |= {r["id"] for r in json.loads(old_path.read_text())["species"]}
        old_species = json.loads(old_path.read_text())["species"]
        previous = {r["id"]: r["sticker"]["reference"] for r in old_species
                    if r["id"] in made and r["sticker"].get("reference")}
        # Species the last build found no reusable photo for: don't search again unless --refresh.
        no_photo = set() if args.refresh or args.research_missing else {r["id"] for r in old_species if not r["sticker"].get("reference")}

    def pick_references(tid):
        t = taxa[tid]
        stem = t["name"].replace(" ", "_")
        rank = lists.get(tid, {}).get("global", 10**9)
        fresh = args.keep_references_top < rank <= args.fresh_references_global
        if t["name"] in NO_COMMONS and stem not in reviews:
            fresh = True
        if stem in previous and not fresh:
            return tid, previous[stem]
        if stem in no_photo and not fresh:
            return tid, None
        card = cards.get(t["name"])
        return tid, curated_board(stem) or reference_board(
            t, bool(re.search(r"\bmale\b", (card or {}).get("draw", ""))), args.refresh)

    # Species that need a reference board picked, or have no Wikidata ID yet: look them up in batches.
    def needs_board(tid):
        stem = taxa[tid]["name"].replace(" ", "_")
        rank = lists.get(tid, {}).get("global", 10**9)
        fresh = args.keep_references_top < rank <= args.fresh_references_global
        return fresh or (stem not in previous and stem not in no_photo and not curated_board(stem))

    board_ids = [tid for tid in ids if needs_board(tid)]
    prefetch_wikidata(list(dict.fromkeys(board_ids + [tid for tid in ids if tid not in wd])), args.refresh)
    for tid, v in WD_BATCH.items():
        wd.setdefault(tid, {"wikidata": v["wikidata"], "gbif": v["gbif"]})
    prefetch_categories([c for tid in board_ids for c in species_categories(
        taxa[tid]["name"], bool(re.search(r"\bmale\b", (cards.get(taxa[tid]["name"]) or {}).get("draw", ""))))],
        args.refresh)
    print(f"{len(board_ids)} species need a reference board", flush=True)

    references = {}
    with ThreadPoolExecutor(8) as pool:
        for n, (tid, ref) in enumerate(pool.map(pick_references, [tid for tid, _ in top]), 1):
            references[tid] = ref
            if n % 50 == 0:
                print(f"references: {n}/{len(top)}", flush=True)

    records, missing_cards, missing_mass = [], [], []
    for rank, (tid, obs_count) in enumerate(top, 1):
        t = taxa[tid]
        name = t["name"]
        english[name] = t.get("preferred_common_name")
        order, family, genus = ancestor(t, "order"), ancestor(t, "family"), ancestor(t, "genus")
        stem = name.replace(" ", "_")
        elton_name = ELTON_ALIASES.get(name, name)
        mass = masses.get(elton_name)
        if mass is None:
            missing_mass.append(name)
        card = cards.get(name)
        if card is None:
            missing_cards.append(name)
        records.append(
            {
                "id": stem,
                "rank": rank,
                "scientificName": name,
                "taxonomy": {"system": "iNaturalist", "order": order, "family": family, "genus": genus},
                "names": names_by_locale(t),
                "ids": {"inaturalist": tid, **wd.get(tid, {})},
                "inaturalist": {"researchGradeObservations": obs_count, "wikipedia": t.get("wikipedia_url"),
                                "lists": lists[tid]},
                "traits": {
                    "massG": mass,
                    "source": {"dataset": "EltonTraits 1.0", "name": elton_name} if mass is not None else None,
                },
                "conservation": {"iucn": iucn_status(t)},
                "fieldMarks": card,
                "sticker": {
                    "file": f"stickers/{order}/{family}/{stem}.webp",
                    "status": "pending",
                    "kind": "ai-illustration",
                    "reviewScore": None,
                    "meetsQualityBar": False,
                    "license": "CC-BY-4.0",
                    **reviews.get(stem, {}),
                    "reference": references[tid],
                    "referenceTerms": reference_terms(references[tid]),
                },
            }
        )

    for rec in records:
        card = rec["fieldMarks"]
        if not card:
            continue
        path = PROMPTS / rec["taxonomy"]["order"] / rec["taxonomy"]["family"] / f"{rec['id']}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_prompt(rec, card, english.get(card["similar"])))

    meta = {"version": VERSION, "taxonomy": "iNaturalist", "count": len(records), "built": time.strftime("%Y-%m-%d")}
    (DATA / "species.json").write_text(json.dumps({**meta, "species": records}, ensure_ascii=False, indent=1) + "\n")

    index = [
        {
            "id": r["id"],
            "scientificName": r["scientificName"],
            "en": r["names"].get("en"),
            "inaturalist": r["ids"]["inaturalist"],
            "massG": r["traits"]["massG"],
            "file": r["sticker"]["file"],
            "status": r["sticker"]["status"],
        }
        for r in records
    ]
    (DATA / "stickers.json").write_text(json.dumps({**meta, "stickers": index}, ensure_ascii=False) + "\n")

    with open(DATA / "species.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            ["rank", "id", "order", "family", "scientific_name", "name_en", "inaturalist", "wikidata", "gbif",
             "rg_observations", "mass_g", "iucn", "pose", "sticker_file", "sticker_status", "reference_type",
             "reference_pages", "reference_authors", "reference_licenses"]
        )
        for r in records:
            ref = r["sticker"]["reference"]
            items = (ref["items"] if ref["type"] == "board" else [ref]) if ref else []
            w.writerow(
                [r["rank"], r["id"], r["taxonomy"]["order"], r["taxonomy"]["family"], r["scientificName"],
                 r["names"].get("en"), r["ids"]["inaturalist"], r["ids"].get("wikidata"), r["ids"].get("gbif"),
                 r["inaturalist"]["researchGradeObservations"], r["traits"]["massG"], r["conservation"]["iucn"],
                 (r["fieldMarks"] or {}).get("pose"), r["sticker"]["file"], r["sticker"]["status"],
                 ref["type"] if ref else "", "|".join(i["page"] for i in items),
                 "|".join(i["author"] for i in items), "|".join(i["license"] for i in items)]
            )

    locales = sorted({loc for r in records for loc in r["names"]}, key=lambda x: (x != "en", x))
    with open(DATA / "names.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "scientific_name", *locales])
        for r in records:
            w.writerow([r["id"], r["scientificName"], *[r["names"].get(loc, "") for loc in locales]])

    print(f"\n{len(records)} species, {len(locales)} name locales")
    print("no field-mark card:", missing_cards or "none")
    print("no EltonTraits mass:", missing_mass or "none")
    print("no reusable reference photo:", [r["scientificName"] for r in records if not r["sticker"]["reference"]] or "none")


if __name__ == "__main__":
    main()
