"""Rigid regional placement. Source coordinates: +Z long axis, -Y front."""
import numpy as np


def yaw_points(points, degrees):
    angle = np.deg2rad(degrees)
    c, s = np.cos(angle), np.sin(angle)
    return np.asarray(points) @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]).T


def projected_bounds(points, centre, right, up):
    relative = np.asarray(points) - np.asarray(centre)
    projected = np.column_stack((relative @ np.asarray(right), relative @ np.asarray(up)))
    lo, hi = projected.min(0), projected.max(0)
    return (lo + hi) / 2, hi - lo


def hand_frame(joints, tails, side='l'):
    origin = np.asarray(joints['hand_' + side], float)
    z = np.asarray(tails['middle_03_' + side], float) - origin
    z /= np.linalg.norm(z)
    # Local negative X points toward the thumb on a left palm facing -Y.
    x = np.asarray(joints['pinky_01_' + side]) - np.asarray(joints['index_01_' + side])
    x = x - z * np.dot(x, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    frame = np.column_stack((x, y, z))
    if not np.isfinite(frame).all() or not np.allclose(frame.T @ frame, np.eye(3), atol=1e-6):
        raise ValueError('degenerate hand landmarks')
    return origin, frame


def placement(source, target, origin, frame):
    source, target = np.asarray(source, float), np.asarray(target, float)
    local = (target - origin) @ frame
    lo, hi = source.min(0), source.max(0)
    tlo, thi = local.min(0), local.max(0)
    if not np.isfinite(source).all() or hi[2] - lo[2] <= 1e-8:
        raise ValueError('empty or degenerate source longitudinal extent')
    scale = (thi[2] - tlo[2]) / (hi[2] - lo[2])
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError('invalid regional scale')
    centre, tc = (lo + hi) / 2, (tlo + thi) / 2
    result = ((source - centre) * scale + tc) @ frame.T + origin
    return result, {'uniform_scale': float(scale), 'source_centre': centre.tolist(),
                    'target_local_centre': tc.tolist(), 'frame': frame.tolist(),
                    'origin_m': np.asarray(origin).tolist(), 'target_extent_m': (thi-tlo).tolist(),
                    'source_extent': (hi-lo).tolist(), 'alignment': 'regional_extent_initial_candidate'}
