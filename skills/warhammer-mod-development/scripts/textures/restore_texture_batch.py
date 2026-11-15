"""Restore one or more MOD textures from an untouched batch input folder."""

from __future__ import annotations

import argparse
import csv
import shutil
from pathlib import Path

from dds_utils import is_within, sha256


def read_manifest(batch_root: Path) -> list[dict[str, str]]:
    path = batch_root / "manifest.csv"
    if not path.is_file():
        raise SystemExit(f"找不到批次清单：{path}")
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def choose_rows(rows: list[dict[str, str]], names: list[str], restore_all: bool) -> list[dict[str, str]]:
    if restore_all:
        return rows
    if not names:
        raise SystemExit("请提供 --file 文件名/相对路径，或使用 --all。")
    selected: dict[str, dict[str, str]] = {}
    for name in names:
        query = name.replace("/", "\\").casefold()
        matches = [row for row in rows if row["source_relative"].casefold() == query or Path(row["source_relative"]).name.casefold() == query]
        if not matches:
            matches = [row for row in rows if query in row["source_relative"].casefold()]
        if len(matches) != 1:
            options = ", ".join(row["source_relative"] for row in matches) or "无匹配"
            raise SystemExit(f"无法唯一定位 '{name}'（候选：{options}）。")
        selected[matches[0]["source_relative"]] = matches[0]
    return list(selected.values())


def main() -> int:
    parser = argparse.ArgumentParser(description="从批次 input 原图恢复角色贴图")
    parser.add_argument("batch_dir", type=Path)
    parser.add_argument("--file", action="append", default=[], help="要恢复的文件名或相对路径，可重复")
    parser.add_argument("--all", action="store_true", help="恢复该批次全部贴图")
    parser.add_argument("--mod-root", type=Path, help="目标 MOD 根目录，必须显式传入")
    args = parser.parse_args()

    batch_root = args.batch_dir.resolve()
    input_root = batch_root / "input"
    rows = choose_rows(read_manifest(batch_root), args.file, args.all)
    workspace = next((p for p in (Path.cwd(), *Path.cwd().parents) if (p / "mod").is_dir()), Path.cwd())
    mod_root = args.mod_root.resolve() if args.mod_root else None
    if mod_root is None or not mod_root.is_dir():
        raise SystemExit(f"MOD 根目录不存在：{mod_root}")

    checks: list[tuple[dict[str, str], Path, Path]] = []
    errors: list[str] = []
    for row in rows:
        source = input_root / Path(row["input_relative"])
        target = mod_root / Path(row["source_relative"])
        if not source.is_file():
            errors.append(f"input 不存在：{row['input_relative']}")
            continue
        if not is_within(target, mod_root):
            errors.append(f"目标路径越界：{row['source_relative']}")
            continue
        if sha256(source) != row["source_sha256"]:
            errors.append(f"input 已被修改，拒绝恢复：{row['input_relative']}")
            continue
        checks.append((row, source, target))
    if errors:
        print("未执行任何恢复操作，发现以下问题：")
        for error in errors:
            print(f"- {error}")
        return 2

    report_rows: list[dict[str, str]] = []
    for row, source, target in checks:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        source_hash = sha256(source)
        target_hash = sha256(target)
        if source_hash != target_hash:
            raise SystemExit(f"恢复后哈希不一致：{target}")
        report_rows.append({
            "source_relative": row["source_relative"],
            "input_sha256": source_hash,
            "target_sha256": target_hash,
        })

    report_path = batch_root / "restore_report.csv"
    with report_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["source_relative", "input_sha256", "target_sha256"])
        writer.writeheader()
        writer.writerows(report_rows)
    print(f"已从 input 恢复 {len(report_rows)} 张贴图。")
    print(f"报告：{report_path}")
    print("未执行 pack 打包。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
