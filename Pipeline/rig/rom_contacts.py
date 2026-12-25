"""Range-of-motion contact rule (pure numpy, shared by quadruped_rom_blender.py and its tests).

A crossing found in a pose only repeats a rest contact when the two triangles were under `tol` apart at rest AND the two
pieces moved together: the second triangle, carried by the first triangle's bone matrix, lands within `tol` of where it
is in the pose. Pieces that touched at rest and then move against each other cross like any other pair."""
import numpy as np


def repeats_rest_contact(rest_gap, rest_b, posed_b, bone_a, tol=0.002):
    """rest_gap: rest distance of the two triangles (m); rest_b, posed_b: (3, 3) vertices of the second triangle at rest and
    in the pose; bone_a: 4x4 pose matrix of the first triangle's bone (rest to pose)."""
    if rest_gap >= tol:
        return False
    carried = (np.c_[np.asarray(rest_b, float), np.ones(len(rest_b))] @ np.asarray(bone_a, float).T)[:, :3]
    return float(np.max(np.linalg.norm(carried - np.asarray(posed_b, float), axis=1))) < tol
