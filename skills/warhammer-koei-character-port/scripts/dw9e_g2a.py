"""Read little-endian DW9E G2A0040/0050 bone-local curves without Noesis.

Public API: ``clip = G2A.from_file(path); clip.sample(bone_id, frame)``.
``sample_frames(bone_id, output_fps=60)`` includes all source frames and returns
rotation XYZW, translation XYZ and scale XYZ. Missing source channels stay None;
the caller must use that bone's bind local channel, not an identity replacement.

Quantization and timing follow Project-G1M G2A.h / Utils.h, fixed upstream
commit d69a6d053ab9f038f4961e694a3a62a2aa2f689b. Rotation is the exp-map vector
 converted to XYZW in the same column-vector convention as Noesis glTF. The
 plugin's INTERNAL RichQuat.Transpose() is a row-vector convention operation;
 applying that conjugation to the glTF/column quaternion would invert rotation.
Values are bone LOCAL, source axes and source length units (DW9E body is in cm);
there is NO axis conversion, root motion removal, target scale or bind addition.
For conventional column vectors: Mlocal = T @ R(quat_xyzw) @ S. World matrix is
Mparent @ Mlocal. Transpose this matrix if the destination uses row vectors.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
import argparse
import json
import math
from pathlib import Path
import struct

UPSTREAM = "https://github.com/Joschuka/Project-G1M/blob/d69a6d053ab9f038f4961e694a3a62a2aa2f689b/Source/Public/"


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def signed32(value):
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value & 0x80000000 else value


def coefficients(rows):
    """Four vec3 coefficients, polynomial c0 + c1*t + c2*t² + c3*t³."""
    result = []
    for row in rows:
        exponent = ((row >> 37) & 0x07800000) + 0x32000000
        scale = struct.unpack('<f', struct.pack('<I', exponent))[0]
        result.append(tuple(f32(f32(signed32(v)) * scale) for v in (
            (row >> 28) & 0xFFFFF000, (row >> 8) & 0xFFFFF000, row << 12)))
    return result


def polynomial(coeffs, current_time, total_time):
    """Evaluate with C++ float intermediates, in the upstream operation order."""
    t = f32(current_time / total_time)
    t2 = f32(t * t)
    t3 = f32(t2 * t)
    c0, c1, c2, c3 = coeffs
    return [f32(f32(f32(f32(c3[a] * t3) + c0[a]) + f32(c1[a] * t)) +
                f32(c2[a] * t2)) for a in range(3)]


def rotation_quaternion(vector):
    """Exp-map to column-vector XYZW, numerically checked against Noesis glTF."""
    x, y, z = vector
    angle = f32(math.sqrt(f32(f32(f32(x*x) + f32(y*y)) + f32(z*z))))
    s = f32(math.sin(f32(angle * .5)))
    factor = f32(s / angle) if angle > .000011920929 else .5
    return [f32(x * factor), f32(y * factor), f32(z * factor),
            f32(math.cos(f32(angle * .5)))]


@dataclass
class Curve:
    opcode: int
    timings: list[int]
    coeffs: list
    frame_count: int

    def sample(self, frame):
        if len(self.timings) == 1:
            return polynomial(self.coeffs[0], 0, 1)
        # The plugin emits [start, end) for every segment. Sampling the clip's
        # terminal time holds its last emitted frame; no extrapolated extra key.
        frame = min(max(float(frame), 0.0), max(self.frame_count - 1, 0))
        bounds = self.timings
        if bounds[-1] != self.frame_count:
            bounds = bounds + [self.frame_count]
        index = min(max(bisect_right(bounds, frame) - 1, 0), len(bounds)-2)
        duration = bounds[index+1] - bounds[index]
        if duration <= 0:
            raise ValueError('G2A spline has a non-positive timing interval')
        return polynomial(self.coeffs[index], max(frame-bounds[index], 0), duration)


class G2A:
    def __init__(self, data: bytes):
        if data[:8] not in (b'_A2G0400', b'_A2G0500'):
            raise ValueError('Only little-endian G2A0040/0050 are supported')
        if struct.unpack_from('<I', data, 8)[0] != len(data):
            raise ValueError('G2A resource length does not match its header')
        self.version = data[4:8].decode()
        self.fps, packed, timing_size = struct.unpack_from('<fII', data, 12)
        self.frame_count = packed & 0x3FFF
        bone_info_size = (packed >> 18) & 0x3FFC
        self.bones = {}
        last_id = global_offset = 0
        base = 32
        for offset in range(base, base+bone_info_size, 4):
            word = struct.unpack_from('<I', data, offset)[0]
            count = word & 15
            is5 = self.version == '0500'
            bone_id = (word >> 4) & (255 if is5 else 1023)
            timing_offset = word >> (12 if is5 else 14)
            if bone_id < last_id:
                global_offset += 1
            last_id = bone_id
            bone_id += global_offset * (256 if is5 else 1024)
            pos = (base + bone_info_size + timing_offset) // 4 * 4
            curves = {}
            for _ in range(count):
                opcode, key_count, data_index = struct.unpack_from('<HHI', data, pos)
                if not key_count or opcode not in (0, 1, 2):
                    raise ValueError(f'Unexpected G2A opcode/key count: {opcode}/{key_count}')
                timings = list(struct.unpack_from(f'<{key_count}H', data, pos+8))
                pos = (pos+8+key_count*2+3)//4*4
                data_pos = base + bone_info_size + timing_size + data_index*32
                values = [coefficients(struct.unpack_from('<4Q', data, data_pos+i*32))
                          for i in range(key_count)]
                curves[opcode] = Curve(opcode, timings, values, self.frame_count)
            self.bones[bone_id] = curves

    @classmethod
    def from_file(cls, path):
        return cls(Path(path).read_bytes())

    def sample(self, bone_id: int, frame: float):
        """Sample a source frame. Absent bone/channels are None, not bind pose."""
        curves = self.bones.get(bone_id, {})
        result = {'rotation': None, 'translation': None, 'scale': None}
        for opcode, curve in curves.items():
            value = curve.sample(frame)
            if opcode == 0:
                result['rotation'] = rotation_quaternion(value)
            elif opcode == 1:
                result['translation'] = value
            elif opcode == 2:
                result['scale'] = value
        return result

    def sample_frames(self, bone_id: int, output_fps=60):
        count = max(1, math.ceil(self.frame_count * output_fps / self.fps))
        return [{'time': i/output_fps, 'source_frame': i*self.fps/output_fps,
                 **self.sample(bone_id, i*self.fps/output_fps)} for i in range(count)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('g2a', type=Path)
    parser.add_argument('--bones', type=int, nargs='+', required=True)
    parser.add_argument('--fps', type=float, default=60)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    clip = G2A.from_file(args.g2a)
    output = dict(source=str(args.g2a), fps=clip.fps, frames=clip.frame_count,
                  output_fps=args.fps, convention='source local; xyzw; T@R@S; cm; no bind addition',
                  bones={str(b): clip.sample_frames(b, args.fps) for b in args.bones})
    text = json.dumps(output, ensure_ascii=False, indent=2)+'\n'
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding='utf-8')
    else:
        print(text)
