#!/usr/bin/env python3
"""P0 Step 1: Parse raw CSV species lists into structured records.

Reads bird1.csv (wild birds) and bird2.csv (domestic / non-natural
distribution), normalizes headers, splits parenthetical aliases, and parses
the Chinese notes field into structured occurrence records.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIRD1 = ROOT / "bird1.csv"
BIRD2 = ROOT / "bird2.csv"
OUT = ROOT / "birdid" / "knowledge" / "data" / "records.json"

SEASONS = "春夏秋冬"


def normalize_header(h: str) -> str:
    return h.replace("\n", "").replace("\r", "").strip()


def split_alias(name: str):
    """Split parenthetical alternate names from the Chinese name."""
    m = re.match(r"^(.*?)[（(](.+?)[）)]$", name.strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return name.strip(), None


def parse_notes(note: str):
    """Parse a Chinese notes field into occurrence records.

    Each ';'-separated part may be:
      - observer(s), year + season  -> full record
      - observer(s) only            -> record, unknown date
      - '原“xxx”'                    -> taxonomic rename note (not a record)
    """
    note = (note or "").strip()
    if not note:
        return [], None

    records = []
    rename_note = None

    for part in note.split(";"):
        part = part.strip()
        if not part:
            continue
        if "原" in part and ("“" in part or "\"" in part or "「" in part):
            rename_note = part.strip()
            continue

        year = None
        season = None
        m = re.search(r"(\d{4})", part)
        if m:
            year = int(m.group(1))
        for s in SEASONS:
            if s in part:
                season = s
                break

        observers = []
        obs_part = part
        obs_part = re.sub(r"\d{4}\s*[春夏秋冬]?", "", obs_part)
        obs_part = obs_part.replace("，", ",").replace("、", ",")
        for tok in obs_part.split(","):
            tok = tok.strip().rstrip("等").strip()
            if tok and tok not in ("清华鸟调组", "北大鸟调组"):
                observers.append(tok)
            elif tok in ("清华鸟调组", "北大鸟调组"):
                observers.append(tok)

        records.append({
            "year": year,
            "season": season,
            "observers": observers,
        })

    return records, rename_note


_KEY_MAP = {
    "序号": "no",
    "中文名": "name_cn",
    "英文名": "name_en",
    "学名": "name_sci",
    "国家保护等级": "nfga",
    "IUCN": "iucn",
    "中文备注": "note_cn",
    "英文备注": "note_en",
}


def _key_for(header: str) -> str:
    h = normalize_header(header)
    for prefix, key in _KEY_MAP.items():
        if h.startswith(prefix):
            return key
    return h


def read_csv(path: Path, group: str):
    rows = list(csv.reader(open(path, encoding="utf-8-sig", newline="")))
    header = [_key_for(h) for h in rows[0]]
    data = []
    for r in rows[1:]:
        if not r or not (r[0] or "").strip():
            continue
        row = dict(zip(header, r))
        name_cn, alias = split_alias(row.get("name_cn", ""))
        records, rename_note = parse_notes(row.get("note_cn", ""))
        data.append({
            "no": int(row.get("no", 0) or 0),
            "name_cn": name_cn,
            "name_en": row.get("name_en", "").strip(),
            "name_sci": row.get("name_sci", "").strip(),
            "group": group,
            "nfga": row.get("nfga", "").strip() if "nfga" in row else "",
            "iucn": row.get("iucn", "").strip() if "iucn" in row else "",
            "aliases": [alias] if alias else [],
            "rename_note": rename_note,
            "records": records,
            "record_count": len(records),
            "observed_seasons": sorted({r["season"] for r in records if r["season"]}),
            "observed_years": sorted({r["year"] for r in records if r["year"]}),
            "raw_note": row.get("note_cn", "").strip(),
        })
    return data


def main():
    wild = read_csv(BIRD1, "wild")
    domestic = read_csv(BIRD2, "domestic_or_introduced")
    all_species = wild + domestic

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(all_species, f, ensure_ascii=False, indent=2)

    print(f"parsed {len(wild)} wild + {len(domestic)} domestic = {len(all_species)} species")
    print(f"with records: {sum(1 for s in all_species if s['record_count'] > 0)}")
    print(f"rename notes: {sum(1 for s in all_species if s['rename_note'])}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
