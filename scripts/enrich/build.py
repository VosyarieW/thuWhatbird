"""P0: build species.json from records.json (+ optional enrichment files)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "birdid" / "knowledge" / "data"
RECORDS = DATA / "records.json"
FEATURES = DATA / "features.json"
RESIDENCY = DATA / "residency.json"
COMMONNESS = DATA / "commonness.json"
SPECIES_OUT = DATA / "species.json"


def make_id(sci: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", sci).strip("_").upper()


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def build():
    records = load_json(RECORDS)
    features = load_json(FEATURES)
    residency = load_json(RESIDENCY)
    commonness = load_json(COMMONNESS)

    if not records:
        sys.exit("records.json not found; run parse.py first")

    species = []
    seen_ids = {}
    for r in records:
        sci = r["name_sci"]
        sp_id = make_id(sci)
        if sp_id in seen_ids:
            print(f"WARNING: id collision {sp_id} ({seen_ids[sp_id]} vs {r['name_cn']})")
            sp_id = f"{sp_id}_{len(seen_ids)}"
        seen_ids[sp_id] = r["name_cn"]

        feat = features.get(sci, {})
        species.append({
            "id": sp_id,
            "name_cn": r["name_cn"],
            "name_en": r["name_en"],
            "name_sci": sci,
            "aliases": r["aliases"],
            "group": r["group"],
            "nfga": r["nfga"],
            "iucn": r["iucn"],
            "residency": residency.get(sci, ""),
            "commonness": commonness.get(sci, ""),
            "record_count": r["record_count"],
            "observed_seasons": r["observed_seasons"],
            "observed_years": r["observed_years"],
            "features": feat.get("features", {}),
            "similar_species": feat.get("similar_species", []),
            "confidence": feat.get("confidence", {}),
        })

    DATA.mkdir(parents=True, exist_ok=True)
    SPECIES_OUT.write_text(
        json.dumps(species, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    enriched = sum(1 for s in species if s["features"].get("colors"))
    with_res = sum(1 for s in species if s["residency"])
    with_common = sum(1 for s in species if s["commonness"])
    print(f"wrote {len(species)} species")
    print(f"  with features: {enriched}")
    print(f"  with residency: {with_res}")
    print(f"  with commonness: {with_common}")
    print(f"  -> {SPECIES_OUT}")


if __name__ == "__main__":
    build()
