"""Neutral black atlas for a SEPARATE OPAQUE hair material. Requires Pillow, SciPy."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt


def make_atlas(source, mask_path, output, low=8, high=55):
    source, mask_path, output = map(Path, (source, mask_path, output))
    if output.suffix.lower() != '.png':
        raise ValueError('output must be a PNG; encode DDS separately with a verified converter')
    report_path = output.with_suffix(output.suffix + '.json')
    if output.resolve() in (source.resolve(), mask_path.resolve()) or output.exists() or report_path.exists():
        raise ValueError('output and report must be new files, separate from inputs')
    if not 0 <= low < high <= 255:
        raise ValueError('require 0 <= low < high <= 255')
    with Image.open(source) as image:
        rgba = np.array(image.convert('RGBA'))
    if np.any(rgba[:, :, 3] != 255):
        raise ValueError('transparent source: preserve alpha in a separate workflow')
    with Image.open(mask_path) as image:
        mask = np.array(image.convert('L')) > 127
    if mask.shape != rgba.shape[:2] or not mask.any():
        raise ValueError('nonempty hair sample mask of matching dimensions required')
    luma = rgba[:, :, :3].astype(float) @ np.array([0.2126, 0.7152, 0.0722])
    lo, hi = np.percentile(luma[mask], [2, 98])
    if hi - lo < 1e-8:
        gray = np.full(mask.shape, (low + high) / 2)
    else:
        gray = low + np.clip((luma - lo) / (hi - lo), 0, 1) * (high - low)
    nearest = distance_transform_edt(~mask, return_distances=False, return_indices=True)
    filled = np.rint(gray[tuple(nearest)]).astype(np.uint8)
    rgb = np.repeat(filled[:, :, None], 3, axis=2)
    output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb).save(output)
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    report = dict(source_sha256=sha(source), mask_sha256=sha(mask_path), output_sha256=sha(output),
                  size=[rgb.shape[1], rgb.shape[0]], sample_pixels=int(mask.sum()),
                  source_luma_percentiles=[float(lo), float(hi)], output_range=[int(rgb.min()), int(rgb.max())],
                  opaque_only=True, separate_material_required=True)
    report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True)
    p.add_argument('--mask', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--low', type=int, default=8)
    p.add_argument('--high', type=int, default=55)
    a = p.parse_args()
    print(json.dumps(make_atlas(a.input, a.mask, a.output, a.low, a.high), indent=2))
