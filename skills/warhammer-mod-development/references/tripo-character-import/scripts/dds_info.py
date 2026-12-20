"""Read-only DDS dimensions/BC format/mip-payload audit; Python stdlib only."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

DXGI = {71: ('BC1_UNORM', 8), 72: ('BC1_UNORM_SRGB', 8),
        74: ('BC2_UNORM', 16), 75: ('BC2_UNORM_SRGB', 16),
        77: ('BC3_UNORM', 16), 78: ('BC3_UNORM_SRGB', 16),
        80: ('BC4_UNORM', 8), 81: ('BC4_SNORM', 8),
        83: ('BC5_UNORM', 16), 84: ('BC5_SNORM', 16),
        95: ('BC6H_UF16', 16), 96: ('BC6H_SF16', 16),
        98: ('BC7_UNORM', 16), 99: ('BC7_UNORM_SRGB', 16)}
FOURCC = {b'DXT1': ('BC1', 8), b'DXT3': ('BC2', 16), b'DXT5': ('BC3', 16),
          b'ATI1': ('BC4', 8), b'BC4U': ('BC4_UNORM', 8), b'BC4S': ('BC4_SNORM', 8),
          b'ATI2': ('BC5', 16), b'BC5U': ('BC5_UNORM', 16), b'BC5S': ('BC5_SNORM', 16)}


def inspect(path):
    path = Path(path)
    data = path.read_bytes()
    u32 = lambda offset: struct.unpack_from('<I', data, offset)[0]
    if len(data) < 128 or data[:4] != b'DDS ' or u32(4) != 124 or u32(76) != 32:
        raise ValueError('invalid DDS header')
    height, width, depth, mip_count = u32(12), u32(16), u32(24), u32(28) or 1
    if not width or not height or mip_count > math.floor(math.log2(max(width, height))) + 1:
        raise ValueError('invalid dimensions/mip count')
    fourcc = data[84:88]
    offset, surfaces, dxgi = 128, 1, None
    supported = depth in (0, 1)
    if fourcc == b'DX10':
        if len(data) < 148:
            raise ValueError('truncated DX10 header')
        dxgi, dimension, misc, array_size, alpha_mode = struct.unpack_from('<5I', data, 128)
        if not array_size:
            raise ValueError('zero DX10 array size')
        offset, surfaces = 148, array_size * (6 if misc & 4 else 1)
        supported = supported and dimension == 3
        fmt, block = DXGI.get(dxgi, (f'DXGI_{dxgi}', None))
    else:
        fmt, block = FOURCC.get(fourcc, (fourcc.decode('ascii', errors='replace'), None))
        caps2 = u32(112)
        if caps2 & 0x200:
            surfaces = sum(bool(caps2 & flag) for flag in (0x400, 0x800, 0x1000, 0x2000, 0x4000, 0x8000))
            supported = supported and surfaces > 0
        supported = supported and not bool(caps2 & 0x200000)
    sizes = []
    if block and supported:
        sizes = [max(1, (max(1, width >> i) + 3) // 4) *
                 max(1, (max(1, height >> i) + 3) // 4) * block for i in range(mip_count)]
        required = sum(sizes) * surfaces
        if len(data) - offset < required:
            raise ValueError(f'truncated BC payload: {len(data)-offset} < {required}')
    else:
        required = None
    return dict(path=str(path.resolve()), sha256=hashlib.sha256(data).hexdigest(),
                width=width, height=height, depth=depth, format=fmt, dxgi=dxgi,
                mips=mip_count, full_mip_chain=mip_count == math.floor(math.log2(max(width, height))) + 1,
                surfaces=surfaces, payload_bytes=len(data)-offset, mip_bytes=sizes,
                minimum_payload_bytes=required,
                payload_check='passed' if required is not None else 'unsupported format/dimension')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('dds')
    args = p.parse_args()
    print(json.dumps(inspect(args.dds), ensure_ascii=False, indent=2))
