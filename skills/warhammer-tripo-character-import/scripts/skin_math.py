"""Column-vector LBS utilities; no game/AE dependency. NumPy required."""
import numpy as np


def _influences(joints, weights, bone_count):
    j, w = np.asarray(joints), np.asarray(weights, dtype=np.float64)
    if j.ndim != 2 or j.shape != w.shape or j.shape[1] == 0:
        raise ValueError('joints/weights must be matching nonempty NxK arrays')
    if not np.issubdtype(j.dtype, np.integer) or bone_count <= 0:
        raise ValueError('integer joints and positive bone_count required')
    if not np.isfinite(w).all() or (w < 0).any():
        raise ValueError('non-finite or negative weights')
    active = w > 0
    if ((j[active] < 0) | (j[active] >= bone_count)).any():
        raise ValueError('active joint index out of range')
    if (w.sum(axis=1) <= 0).any():
        raise ValueError('zero-sum vertex weights')
    return np.where(active, j, 0).astype(np.int64), w


def top4(joints, weights, bone_count, epsilon=0.0):
    """Merge duplicate influences, prune, keep four, normalize; reject zero sums."""
    if not np.isfinite(epsilon) or epsilon < 0:
        raise ValueError('epsilon must be finite and nonnegative')
    j, w = _influences(joints, weights, bone_count)
    jo = np.zeros((len(j), 4), dtype=np.int32)
    wo = np.zeros((len(j), 4), dtype=np.float64)
    for n in range(len(j)):
        merged = {}
        for bone, weight in zip(j[n], w[n]):
            merged[int(bone)] = merged.get(int(bone), 0.0) + float(weight)
        pairs = sorted(((b, v) for b, v in merged.items() if v > epsilon),
                       key=lambda pair: (-pair[1], pair[0]))[:4]
        if not pairs:
            raise ValueError(f'vertex {n}: all influences pruned')
        for k, (bone, weight) in enumerate(pairs):
            jo[n, k], wo[n, k] = bone, weight
    wo /= wo.sum(axis=1, keepdims=True)
    return jo, wo


def quantize255(weights):
    """Largest-remainder quantization with exact per-vertex sum 255."""
    w = np.asarray(weights, dtype=np.float64)
    if w.ndim != 2 or not np.isfinite(w).all() or (w < 0).any() or (w.sum(1) <= 0).any():
        raise ValueError('finite nonnegative nonzero NxK weights required')
    scaled = w / w.sum(1, keepdims=True) * 255
    result = np.floor(scaled).astype(np.int64)
    order = np.argsort(-(scaled - result), axis=1, kind='stable')
    for n, extra in enumerate(255 - result.sum(1)):
        result[n, order[n, :int(extra)]] += 1
    return result.astype(np.uint8)


def _mixed(joints, weights, transforms):
    t = np.asarray(transforms, dtype=np.float64)
    if t.ndim != 3 or t.shape[1:] != (4, 4) or not np.isfinite(t).all():
        raise ValueError('finite Bx4x4 column-vector transforms required')
    j, w = _influences(joints, weights, len(t))
    if not np.allclose(w.sum(1), 1, atol=1e-7, rtol=0):
        raise ValueError('weights must sum to one')
    if not np.allclose(t[:, 3, :], [0, 0, 0, 1], atol=1e-8, rtol=0):
        raise ValueError('transforms must be affine column-vector matrices')
    return np.einsum('nk,nkij->nij', w, t[j])


def _points(vertices, count):
    v = np.asarray(vertices, dtype=np.float64)
    if v.shape != (count, 3) or not np.isfinite(v).all():
        raise ValueError('finite Nx3 vertices required')
    return np.column_stack((v, np.ones(count)))


def skin(vertices, joints, weights, transforms):
    m = _mixed(joints, weights, transforms)
    return np.einsum('nij,nj->ni', m, _points(vertices, len(m)))[:, :3]


def unskin(vertices, joints, weights, bind_to_model, condition_limit=1e10):
    """Solve inverse(sum(w*T))*p, not sum(w*inverse(T))*p. Return vertices,residual."""
    m = _mixed(joints, weights, bind_to_model)
    p = _points(vertices, len(m))
    condition = np.linalg.cond(m[:, :3, :3])
    bad = np.flatnonzero(~np.isfinite(condition) | (condition > condition_limit))
    if len(bad):
        raise ValueError(f'ill-conditioned blended transforms at vertices {bad[:20].tolist()}')
    result = np.linalg.solve(m, p[..., None])[..., 0]
    reprojection = np.einsum('nij,nj->ni', m, result)
    error = float(np.linalg.norm(reprojection - p, axis=1).max(initial=0))
    return result[:, :3], error


def audit(vertices, triangles, joints, weights, bone_count):
    j, w = _influences(joints, weights, bone_count)
    v = _points(vertices, len(j))[:, :3]
    tri = np.asarray(triangles)
    if not len(v) or tri.ndim != 2 or tri.shape[1] != 3 or not len(tri):
        raise ValueError('nonempty vertices and Tx3 triangles required')
    if not np.issubdtype(tri.dtype, np.integer) or (tri < 0).any() or (tri >= len(v)).any():
        raise ValueError('triangle index out of range')
    if ((w > 0).sum(1) > 4).any() or not np.allclose(w.sum(1), 1, atol=1e-5, rtol=0):
        raise ValueError('maximum four normalized influences required')
    return dict(vertices=len(v), triangles=len(tri), bones_used=np.unique(j[w > 0]).tolist(),
                bounds=[v.min(0).tolist(), v.max(0).tolist()],
                max_weight_error=float(np.abs(w.sum(1) - 1).max()))


def edge_strain(bind_vertices, posed_vertices, triangles, min_length=1e-6):
    """Unique-edge stretch ratios; report excluded short bind edges separately."""
    v, p, tri = np.asarray(bind_vertices), np.asarray(posed_vertices), np.asarray(triangles)
    if v.shape != p.shape or not np.isfinite(v).all() or not np.isfinite(p).all():
        raise ValueError('matching finite bind/posed vertices required')
    edges = np.concatenate((tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]))
    edges = np.unique(np.sort(edges, axis=1), axis=0)
    before = np.linalg.norm(v[edges[:, 0]] - v[edges[:, 1]], axis=1)
    after = np.linalg.norm(p[edges[:, 0]] - p[edges[:, 1]], axis=1)
    valid = before > min_length
    if not valid.any():
        raise ValueError('no measurable edges')
    ratio = after[valid] / before[valid]
    worst = np.flatnonzero(valid)[int(np.argmax(ratio))]
    return dict(edges=len(edges), excluded_short=int((~valid).sum()),
                percentiles=dict(zip(('p50', 'p95', 'p99', 'max'),
                                     np.percentile(ratio, [50, 95, 99, 100]).tolist())),
                worst_edge=edges[worst].tolist())
