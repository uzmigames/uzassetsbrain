"""ROM measurements that distinguish rigid bone surfaces from blended joints.

For normal orientation, freeze each vertex's skin weights and transport the rest
normal by the inverse transpose of its weighted linear skin map. Average these
three transported normals for the triangle. This reference includes articulated
rotation but not the spatial weight gradient, so an actual fold can still fail.
Singular/reflected skin maps or degenerate geometry never certify orientation.
"""
import numpy as np


def edge_metrics(rest, posed, edges, weights, bone_edge):
    owner = np.argmax(weights, axis=1)
    rigid_vertex = ((weights > 0).sum(1) == 1) & (np.abs(weights.sum(1) - 1.0) <= 1e-6)
    rigid = bone_edge & rigid_vertex[edges[:, 0]] & rigid_vertex[edges[:, 1]]
    rigid &= owner[edges[:, 0]] == owner[edges[:, 1]]
    joint = bone_edge & ~rigid
    length0 = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1)
    length1 = np.linalg.norm(posed[edges[:, 0]] - posed[edges[:, 1]], axis=1)
    error = np.abs(length1 / np.maximum(length0, 1e-9) - 1.0)

    def stats(mask):
        values = error[mask]
        return (round(float((values > 0.25).mean()), 5),
                round(float(np.percentile(values, 99)), 4)) if len(values) else (0.0, 0.0)

    raw_fraction, raw_p99 = stats(bone_edge)
    rigid_fraction, rigid_p99 = stats(rigid)
    joint_fraction, joint_p99 = stats(joint)
    return {'edges_over_25pct': rigid_fraction, 'stretch_p99': rigid_p99,
            'raw_all_bone_edges_over_25pct': raw_fraction, 'raw_all_bone_stretch_p99': raw_p99,
            'joint_strip_edges_over_25pct': joint_fraction, 'joint_strip_stretch_p99': joint_p99,
            'rigid_edge_count': int(rigid.sum()), 'joint_strip_edge_count': int(joint.sum())}


def normal_metrics(rest, posed, triangles, weights, matrices):
    weights = np.asarray(weights, dtype=float)
    if not np.isfinite(weights).all() or (weights < 0).any() or not np.allclose(weights.sum(1), 1, atol=1e-6, rtol=0):
        raise ValueError('skin weights must be finite, nonnegative and normalized')
    linear = np.einsum('vb,bij->vij', weights, np.asarray(matrices)[:, :3, :3])
    finite = np.isfinite(linear).all(axis=(1, 2))
    safe = linear.copy()
    safe[~finite] = np.eye(3)
    determinant = np.linalg.det(safe)
    invalid_vertex = ~finite | (determinant <= 1e-10)
    safe[invalid_vertex] = np.eye(3)
    normal_map = np.linalg.inv(safe).transpose(0, 2, 1)
    t = triangles
    n0 = np.cross(rest[t[:, 1]] - rest[t[:, 0]], rest[t[:, 2]] - rest[t[:, 0]])
    n1 = np.cross(posed[t[:, 1]] - posed[t[:, 0]], posed[t[:, 2]] - posed[t[:, 0]])
    expected = np.einsum('tij,tj->ti', normal_map[t].mean(axis=1), n0)
    area0, area1 = np.linalg.norm(n0, axis=1), np.linalg.norm(n1, axis=1)
    reference_length = np.linalg.norm(expected, axis=1)
    degenerate = (~np.isfinite(area0) | ~np.isfinite(area1) | (area0 <= 1e-16)
                  | (area1 <= np.maximum(area0 * 1e-8, 1e-16)))
    invalid_skin = (invalid_vertex[t].any(axis=1) | ~np.isfinite(reference_length)
                    | (reference_length <= np.maximum(area0 * 1e-8, 1e-16)))
    cosine = np.sum(expected * n1, axis=1) / np.maximum(reference_length * area1, 1e-30)
    flipped = (~degenerate & ~invalid_skin) & (cosine < -0.5)
    return {'flipped': flipped, 'degenerate': degenerate, 'invalid_skin': invalid_skin,
            'failed': flipped | degenerate | invalid_skin, 'cosine': cosine}
