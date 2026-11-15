"""Read-only vehicle speed reference audit for RPFM TSV exports (Python 3.10+).

Adapted from the supplied Broken Arrow/BMPT skill's four-chain audit.
Vanilla is the baseline and source is an explicit overlay, not a simulation of
Pack load order. Conflicting same-layer keys are never resolved by filename.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import sys


FIELDS = {
    "main_units": ("unit", "land_unit"),
    "land_units": ("key", "man_entity", "engine", "mount", "articulated_record"),
    "battle_entities": ("key", "run_speed", "acceleration"),
    "battlefield_engines": ("key", "battle_entity"),
    "mounts": ("key", "entity"),
    "land_unit_articulated_vehicles": ("key", "articulated_entity"),
}
SPEED_FIELDS = ("walk_speed", "run_speed", "charge_speed", "acceleration",
                "locomotion_constants")


def db_directory(path: Path) -> Path:
    path = Path(path).resolve()
    if not path.is_dir():
        raise ValueError(f"Input directory does not exist: {path}")
    return path / "db" if (path / "db").is_dir() else path


class Tables:
    def __init__(self, source: Path, vanilla: Path):
        self.roots = (("vanilla", db_directory(vanilla)),
                      ("source", db_directory(source)))
        self.cache = {}
        self.missing = []
        self.conflicts = []
        self.resolved = {}

    def table(self, name: str):
        if name in self.cache:
            return self.cache[name]
        merged = {}
        for layer, root in self.roots:
            groups = defaultdict(list)
            for path in sorted((root / (name + "_tables")).glob("*.tsv")):
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.reader(stream, delimiter="\t")
                    header, metadata = next(reader, []), next(reader, [])
                    if (len(set(header)) != len(header)
                            or not set(FIELDS[name]).issubset(header)):
                        raise ValueError(f"Missing or duplicate columns in {path}")
                    if not metadata or not metadata[0].startswith(f"#{name}_tables;"):
                        raise ValueError(f"Invalid RPFM metadata in {path}")
                    for row in reader:
                        if not row or not any(row):
                            continue
                        if len(row) != len(header):
                            raise ValueError(f"Column mismatch: {path}:{reader.line_num}")
                        data = dict(zip(header, row))
                        key = data[FIELDS[name][0]]
                        if not key:
                            raise ValueError(f"Empty key: {path}:{reader.line_num}")
                        groups[key].append({"data": data, "origin": {
                            "layer": layer, "file": str(path), "line": reader.line_num}})
            for key, choices in groups.items():
                previous = merged.get(key)
                merged[key] = {
                    "data": choices[0]["data"], "origin": choices[0]["origin"],
                    "choices": choices,
                    "definitions": (previous["definitions"] if previous else []) + choices,
                    "ambiguous": any(c["data"] != choices[0]["data"] for c in choices[1:]),
                }
        self.cache[name] = merged
        return merged

    def get(self, name: str, key: str, via: str):
        item = self.table(name).get(key)
        if item is None:
            self.missing.append({"table": name, "key": key, "via": via})
            return None
        if item["ambiguous"]:
            conflict = {"table": name, "key": key, "via": via,
                        "definitions": [{**c["origin"], "values": c["data"]}
                                        for c in item["choices"]]}
            if conflict not in self.conflicts:
                self.conflicts.append(conflict)
            return None
        identity = (name, key)
        if identity not in self.resolved:
            definitions = item["definitions"]
            changed = sorted({field for d in definitions for field in d["data"]
                              if d["data"].get(field) != item["data"].get(field)})
            self.resolved[identity] = {
                "table": name, "key": key, "via": [], "selected": item["origin"],
                "definitions": [d["origin"] for d in definitions],
                "overridden_fields": changed,
            }
        self.resolved[identity]["via"].append(via)
        return item["data"]


def audit(source: Path, vanilla: Path, unit: str) -> dict:
    if not unit.strip():
        raise ValueError("An explicit main_units key is required")
    tables = Tables(source, vanilla)
    main = tables.get("main_units", unit, "requested unit")
    land_key = main["land_unit"] if main else None
    land = tables.get("land_units", land_key, "main_units.land_unit") if main else None
    links = []
    if land:
        links.append(("land_units.man_entity", land["man_entity"]))
        for field, table, target in (
            ("engine", "battlefield_engines", "battle_entity"),
            ("mount", "mounts", "entity"),
            ("articulated_record", "land_unit_articulated_vehicles", "articulated_entity"),
        ):
            if land[field]:
                record = tables.get(table, land[field], "land_units." + field)
                if record:
                    links.append((f"land_units.{field} -> {table}.{target}", record[target]))
    rows = []
    for chain, key in links:
        if not key:
            # An empty man_entity is allowed for an engine-only unit. A present
            # intermediate record, however, must resolve to its target entity.
            if chain != "land_units.man_entity":
                tables.missing.append({"table": "battle_entities", "key": key, "via": chain})
            continue
        entity = tables.get("battle_entities", key, chain)
        if entity is None:
            continue
        for field in ("run_speed", "acceleration"):
            try:
                valid = math.isfinite(float(entity[field]))
            except ValueError:
                valid = False
            if not valid:
                raise ValueError(f"Invalid {field} for battle_entities key {key!r}")
        rows.append({"chain": chain, "entity": key,
                     **{field: entity.get(field) for field in SPEED_FIELDS}})
    if land and not rows and not tables.missing and not tables.conflicts:
        tables.missing.append({"table": "battle_entities", "key": "",
                               "via": "land_units has no entity references"})
    return {
        "unit": unit, "land_unit": land_key, "source_only": True,
        "inputs": {layer: str(root) for layer, root in tables.roots},
        "speed_chain": rows, "resolved_records": list(tables.resolved.values()),
        "missing_references": tables.missing, "conflicts": tables.conflicts,
        "mixed_run_speeds": len({float(r["run_speed"]) for r in rows}) > 1,
        "mixed_accelerations": len({float(r["acceleration"]) for r in rows}) > 1,
        "ok": not tables.missing and not tables.conflicts,
        "note": "Source overlay only. Different values are investigation leads, not proof "
                "of a runtime limiter. Node collections, riders and Pack load order are not audited.",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="MOD root or exported db directory")
    parser.add_argument("--vanilla", type=Path, required=True, help="Vanilla root or db directory")
    parser.add_argument("--unit", required=True, help="Exact main_units.unit key")
    args = parser.parse_args(argv)
    try:
        report = audit(args.source, args.vanilla, args.unit)
    except (OSError, ValueError, UnicodeError, csv.Error) as exc:
        print(json.dumps({"error": str(exc), "source_only": True}, ensure_ascii=False),
              file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
