"""Measure annotated armor and seam edges, one mesh and animation at a time."""
import numpy as np


def measure(bind, triangles, regions, frames, *, mm_per_unit, min_edge_mm=0.0):
    """frames yields (frame_number, deformed_xyz). Regions are boolean vertex masks.

    Use the same vertex order for bind, masks and posed vertices. Each mask yields
    internal edges and edges crossing its boundary. No automatic pass threshold.
    """
    p = np.asarray(bind, dtype=float)
    f = np.asarray(triangles)
    if p.ndim != 2 or p.shape[1] != 3 or not np.isfinite(p).all():
        raise ValueError("expected finite bind positions [N,3]")
    if (f.ndim != 2 or f.shape[1] != 3 or not f.size or f.dtype.kind not in 'iu'
            or f.min() < 0 or f.max() >= len(p)):
        raise ValueError("invalid triangle indices")
    if not (np.isfinite(mm_per_unit) and mm_per_unit > 0 and
            np.isfinite(min_edge_mm) and min_edge_mm >= 0 and regions):
        raise ValueError("check scale, minimum length and region masks")
    edges = np.unique(np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1), axis=0)
    a, b = edges.T
    length = np.linalg.norm(p[a] - p[b], axis=1) * mm_per_unit
    report = {"frames": 0, "regions": {}}
    groups = []
    for name, raw in regions.items():
        mask = np.asarray(raw)
        if mask.shape != (len(p),) or mask.dtype.kind != 'b':
            raise ValueError(f"{name}: expected boolean mask [N]")
        r = report["regions"][name] = {"vertices": int(mask.sum())}
        for kind, flag in (("inside", mask[a] & mask[b]), ("crossing", mask[a] ^ mask[b])):
            use = np.flatnonzero(flag & (length > min_edge_mm))
            state = r[kind] = {"edges": len(use), "excluded": int(flag.sum()) - len(use),
                               "peak_p90_mm": None, "max_mm": None}
            if len(use):
                groups.append((use, state))
    for frame, xyz in frames:
        q = np.asarray(xyz, dtype=float)
        if q.shape != p.shape or not np.isfinite(q).all():
            raise ValueError(f"frame {frame}: invalid posed vertices")
        report["frames"] += 1
        for use, state in groups:
            current = np.linalg.norm(q[a[use]] - q[b[use]], axis=1) * mm_per_unit
            delta = abs(current - length[use])
            p90 = float(np.quantile(delta, .9))
            if state["peak_p90_mm"] is None or p90 > state["peak_p90_mm"]:
                state.update(peak_p90_mm=p90, p90_frame=int(frame))
            j = int(delta.argmax())
            if state["max_mm"] is None or delta[j] > state["max_mm"]:
                state.update(max_mm=float(delta[j]), max_frame=int(frame),
                             edge=edges[use[j]].tolist(), bind_mm=float(length[use[j]]),
                             posed_mm=float(current[j]))
    if not report["frames"]:
        raise ValueError("empty animation")
    return report
