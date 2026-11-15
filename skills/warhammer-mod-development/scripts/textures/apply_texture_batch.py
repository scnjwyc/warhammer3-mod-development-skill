"""Validate converted BC6H DDS files and copy them into the MOD."""

from __future__ import annotations

import argparse
import csv
import shutil
from pathlib import Path

from dds_utils import is_within, read_dds_info, sha256


def read_manifest(batch_root: Path) -> list[dict[str, str]]:
    path = batch_root / "manifest.csv"
    if not path.is_file():
        raise SystemExit(f"找不到批次清单：{path}")
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def find_output(output_root: Path, relative: str) -> Path | None:
    expected = output_root / Path(relative)
    if expected.is_file():
        return expected
    matches = [path for path in output_root.rglob(Path(relative).name) if path.is_file()]
    return matches[0] if len(matches) == 1 else None


def main() -> int:
    parser = argparse.ArgumentParser(description="将已转换为 BC6H 的 output 贴图安全复制到 MOD")
    parser.add_argument("batch_dir", type=Path)
    parser.add_argument("--mod-root", type=Path, help="目标 MOD 根目录，必须显式传入")
    parser.add_argument("--allow-mip-mismatch", action="store_true", help="允许 output 的 mip 数量少于 input")
    args = parser.parse_args()

    batch_root = args.batch_dir.resolve()
    input_root = batch_root / "input"
    output_root = batch_root / "output"
    rows = read_manifest(batch_root)
    if not rows:
        raise SystemExit("批次清单为空。")
    workspace = next((p for p in (Path.cwd(), *Path.cwd().parents) if (p / "mod").is_dir()), Path.cwd())
    mod_root = args.mod_root.resolve() if args.mod_root else None
    if mod_root is None or not mod_root.is_dir():
        raise SystemExit(f"MOD 根目录不存在：{mod_root}")

    checks: list[dict[str, object]] = []
    errors: list[str] = []
    for row in rows:
        relative = row["source_relative"]
        input_path = input_root / Path(row["input_relative"])
        output_path = find_output(output_root, row["output_relative"])
        target_path = mod_root / Path(relative)
        if not input_path.is_file():
            errors.append(f"缺少 input：{row['input_relative']}")
            continue
        if output_path is None:
            errors.append(f"缺少 output：{row['output_relative']}")
            continue
        if not is_within(target_path, mod_root):
            errors.append(f"目标路径越界：{relative}")
            continue
        if sha256(input_path) != row["source_sha256"]:
            errors.append(f"input 已被修改，拒绝使用：{row['input_relative']}")
            continue
        try:
            source_info = read_dds_info(input_path)
            output_info = read_dds_info(output_path)
        except ValueError as exc:
            errors.append(f"DDS 无法读取 {relative}：{exc}")
            continue
        if not output_info.is_bc6:
            errors.append(f"output 不是 BC6H（当前为 {output_info.format_name}）：{relative}")
        if (source_info.width, source_info.height) != (output_info.width, output_info.height):
            errors.append(f"尺寸变化：{relative}，input={source_info.width}x{source_info.height}，output={output_info.width}x{output_info.height}")
        warning = ""
        if output_info.mip_count < source_info.mip_count:
            warning = f"mip 数量减少 {source_info.mip_count}->{output_info.mip_count}"
            if not args.allow_mip_mismatch:
                errors.append(f"{warning}，如确认要继续请加 --allow-mip-mismatch：{relative}")
        checks.append({"row": row, "input": input_path, "output": output_path, "target": target_path, "warning": warning})

    if errors:
        print("未执行任何覆盖操作，发现以下问题：")
        for error in errors:
            print(f"- {error}")
        return 2

    report_rows: list[dict[str, object]] = []
    for check in checks:
        output_path = check["output"]
        target_path = check["target"]
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(output_path, target_path)
        output_hash = sha256(output_path)
        target_hash = sha256(target_path)
        if output_hash != target_hash:
            raise SystemExit(f"复制后哈希不一致：{target_path}")
        row = check["row"]
        report_rows.append({
            "source_relative": row["source_relative"],
            "output_used": str(Path(output_path).relative_to(output_root)),
            "target": row["source_relative"],
            "output_sha256": output_hash,
            "target_sha256": target_hash,
            "warning": check["warning"],
        })

    report_path = batch_root / "apply_report.csv"
    with report_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(report_rows[0]))
        writer.writeheader()
        writer.writerows(report_rows)
    print(f"已将 {len(report_rows)} 张 BC6H 贴图复制到 MOD。")
    print(f"报告：{report_path}")
    print("未执行 pack 打包。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
