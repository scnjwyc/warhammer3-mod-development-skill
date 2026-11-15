"""Prepare an input/output batch for selected WARHAMMER III characters."""

from __future__ import annotations

import argparse
import csv
import re
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from dds_utils import BC7_FORMATS, is_within, read_dds_info, safe_relative, sha256


DDS_QUOTED = re.compile(r"[\"']([^\"']+?\.dds)[\"']", re.IGNORECASE)
DDS_UNQUOTED = re.compile(r"(?i)(?<![\w])([A-Za-z0-9_./\\ -]+\.dds)")
BACKUP_MARKERS = ("副本", "copy", "backup", "_bk", "_orig")
DXT_FORMATS = {"DXT1", "DXT5"}


def workspace_root() -> Path:
    for candidate in (Path.cwd(), *Path.cwd().parents):
        if (candidate / "mod").is_dir():
            return candidate
    raise SystemExit("找不到工作区根目录：请在包含 mod 文件夹的工作区执行。")


def split_characters(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        for item in re.split(r"[,;，；]", value):
            item = item.strip()
            if item and item.casefold() not in {x.casefold() for x in result}:
                result.append(item)
    return result


def resolve_character_dirs(mod_root: Path, queries: list[str]) -> dict[str, Path]:
    heroes_root = mod_root / "variantmeshes" / "_variantmodels" / "character" / "human" / "female" / "mh" / "heroes"
    if not heroes_root.is_dir():
        raise SystemExit(f"找不到角色模型目录：{heroes_root}")
    dirs = [item for item in heroes_root.iterdir() if item.is_dir()]
    resolved: dict[str, Path] = {}
    for query in queries:
        exact = [item for item in dirs if item.name.casefold() == query.casefold()]
        candidates = exact or [item for item in dirs if query.casefold() in item.name.casefold()]
        if len(candidates) != 1:
            names = ", ".join(item.name for item in candidates) or "无匹配"
            raise SystemExit(f"角色 '{query}' 无法唯一定位（候选：{names}）。请使用角色目录名。")
        resolved[candidates[0].name] = candidates[0]
    return resolved


def is_base_colour(path: Path) -> bool:
    name = path.name.casefold()
    return ("base_colour" in name or "base_color" in name) and not any(
        marker.casefold() in name for marker in BACKUP_MARKERS
    )


def is_convertible(info, include_dxt: bool) -> bool:
    return info.format_id in BC7_FORMATS or (include_dxt and info.fourcc in DXT_FORMATS)


def extract_refs(text: str) -> set[str]:
    refs = set(DDS_QUOTED.findall(text))
    refs.update(DDS_UNQUOTED.findall(text))
    return {ref.strip().strip("= ").strip("\"'") for ref in refs if ref.lower().endswith(".dds")}


def build_dds_index(mod_root: Path) -> tuple[dict[str, Path], dict[str, list[Path]]]:
    by_relative: dict[str, Path] = {}
    by_basename: dict[str, list[Path]] = defaultdict(list)
    for path in mod_root.rglob("*.dds"):
        rel = safe_relative(path, mod_root)
        by_relative[rel.casefold()] = path
        by_basename[path.name.casefold()].append(path)
    return by_relative, by_basename


def resolve_ref(ref: str, mod_root: Path, by_relative: dict[str, Path], by_basename: dict[str, list[Path]]) -> Path | None:
    normalized = ref.replace("/", "\\").strip("\\")
    marker = "variantmeshes\\"
    marker_index = normalized.casefold().find(marker)
    if marker_index >= 0:
        normalized = normalized[marker_index:]
    direct = by_relative.get(normalized.casefold())
    if direct:
        return direct
    suffix_matches = [path for key, path in by_relative.items() if key.endswith("\\" + normalized.casefold())]
    if len(suffix_matches) == 1:
        return suffix_matches[0]
    basename = Path(normalized).name.casefold()
    matches = by_basename.get(basename, [])
    return matches[0] if len(matches) == 1 else None


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="扫描角色使用的 base_colour 贴图并创建 input/output 批次")
    parser.add_argument("characters", nargs="+", help="角色目录名，可用逗号分隔，例如 2b,a2")
    parser.add_argument("--mod-root", type=Path, help="目标 MOD 根目录，必须显式传入")
    parser.add_argument("--output-root", type=Path, help="批次父目录，默认使用工作区根目录")
    parser.add_argument("--include-dxt", action="store_true", help="将 base_colour 的 DXT1/DXT5 纳入待转换清单")
    args = parser.parse_args()

    root = workspace_root()
    mod_root = args.mod_root.resolve() if args.mod_root else None
    if mod_root is None or not mod_root.is_dir():
        raise SystemExit(f"MOD 根目录不存在：{mod_root}")
    queries = split_characters(args.characters)
    characters = resolve_character_dirs(mod_root, queries)

    slug = "_".join(re.sub(r"[^\w-]+", "_", name) for name in characters)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    parent = (args.output_root or root).resolve()
    batch_label = "BC7_DXT贴图处理" if args.include_dxt else "BC7贴图处理"
    batch_root = parent / f"{batch_label}_{slug}_{timestamp}"
    input_root = batch_root / "input"
    output_root = batch_root / "output"
    input_root.mkdir(parents=True, exist_ok=False)
    output_root.mkdir(parents=True, exist_ok=False)

    by_relative, by_basename = build_dds_index(mod_root)
    candidates: dict[Path, set[str]] = defaultdict(set)
    skipped: dict[Path, set[str]] = defaultdict(set)
    unresolved: list[dict[str, str]] = []

    for character, character_dir in characters.items():
        token = character.casefold()
        # A character's own texture folder is authoritative, even if a material file is generic.
        for path in character_dir.rglob("*.dds"):
            if is_base_colour(path):
                candidates[path].add(character)

        for material in mod_root.rglob("*.material"):
            material_rel = safe_relative(material, mod_root)
            if token not in material_rel.casefold():
                continue
            text = material.read_text(encoding="utf-8", errors="replace")
            for ref in extract_refs(text):
                path = resolve_ref(ref, mod_root, by_relative, by_basename)
                if path is None:
                    unresolved.append({"character": character, "material": material_rel, "reference": ref})
                    continue
                try:
                    info = read_dds_info(path)
                except ValueError:
                    continue
                if is_convertible(info, args.include_dxt):
                    if is_base_colour(path):
                        candidates[path].add(character)
                    elif info.format_id in BC7_FORMATS:
                        skipped[path].add(character)

    manifest_rows: list[dict[str, object]] = []
    for source in sorted(candidates, key=lambda item: safe_relative(item, mod_root).casefold()):
        info = read_dds_info(source)
        if not is_convertible(info, args.include_dxt):
            continue
        relative = safe_relative(source, mod_root)
        destination = input_root / Path(relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        manifest_rows.append(
            {
                "characters": ",".join(sorted(candidates[source])),
                "source_relative": relative,
                "input_relative": relative,
                "output_relative": relative,
                "source_sha256": sha256(source),
                "width": info.width,
                "height": info.height,
                "mip_count": info.mip_count,
                "source_format": info.format_name,
            }
        )

    skipped_rows = []
    for source in sorted(skipped, key=lambda item: safe_relative(item, mod_root).casefold()):
        info = read_dds_info(source)
        skipped_rows.append(
            {
                "characters": ",".join(sorted(skipped[source])),
                "source_relative": safe_relative(source, mod_root),
                "format": info.format_name,
                "reason": "BC7 但不是 base_colour；禁止按 BC6H 转换",
            }
        )

    fields = ["characters", "source_relative", "input_relative", "output_relative", "source_sha256", "width", "height", "mip_count", "source_format"]
    write_csv(batch_root / "manifest.csv", fields, manifest_rows)
    write_csv(batch_root / "skipped_bc7.csv", ["characters", "source_relative", "format", "reason"], skipped_rows)
    write_csv(batch_root / "unresolved_references.csv", ["character", "material", "reference"], unresolved)

    if not manifest_rows:
        raise SystemExit(f"没有找到可按 BC6H 处理的 BC7 base_colour 贴图。批次已创建：{batch_root}")
    print(f"批次已创建：{batch_root}")
    print(f"可转换贴图：{len(manifest_rows)} 张；跳过的 BC7 非 base_colour：{len(skipped_rows)} 张")
    print("用户完成 Photoshop 转换后，将文件放入 output，再运行 apply_texture_batch.py。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
