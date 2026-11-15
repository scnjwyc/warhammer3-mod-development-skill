"""Small, dependency-free DDS inspection helpers for the texture skill."""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path


DXGI_NAMES = {
    94: "BC6H_SF16",
    95: "BC6H_UF16",
    98: "BC7_UNORM",
    99: "BC7_SRGB",
}
BC6_FORMATS = {94, 95}
BC7_FORMATS = {98, 99}


@dataclass(frozen=True)
class DDSInfo:
    path: Path
    width: int
    height: int
    mip_count: int
    format_id: int | None
    format_name: str
    fourcc: str

    @property
    def is_bc6(self) -> bool:
        return self.format_id in BC6_FORMATS

    @property
    def is_bc7(self) -> bool:
        return self.format_id in BC7_FORMATS


def read_dds_info(path: Path) -> DDSInfo:
    data = path.read_bytes()[:148]
    if len(data) < 128 or data[:4] != b"DDS ":
        raise ValueError("不是有效的 DDS 文件")

    height = struct.unpack_from("<I", data, 12)[0]
    width = struct.unpack_from("<I", data, 16)[0]
    mip_count = struct.unpack_from("<I", data, 28)[0]
    fourcc_bytes = data[84:88]
    fourcc = fourcc_bytes.rstrip(b"\0").decode("ascii", errors="replace")
    format_id = None
    format_name = fourcc or "UNKNOWN"
    if fourcc == "DX10":
        if len(data) < 132:
            raise ValueError("DDS 缺少 DX10 格式扩展头")
        format_id = struct.unpack_from("<I", data, 128)[0]
        format_name = DXGI_NAMES.get(format_id, f"DXGI_{format_id}")

    return DDSInfo(
        path=path,
        width=width,
        height=height,
        mip_count=max(1, mip_count),
        format_id=format_id,
        format_name=format_name,
        fourcc=fourcc,
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def safe_relative(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()
