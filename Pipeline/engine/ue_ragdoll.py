"""Inside the Unreal editor (Python, 5.9): rebuild a creature's physics asset as a ragdoll from the bodies JSON of
Pipeline/engine/ragdoll_bodies.py.

  exec this file, then build(bodies_json, physics_path) -> report dict (the mesh is the physics asset's own)

Every body and constraint of the asset is removed; one capsule body per listed bone is made from the rig's rest
segment and radius, the joints get the listed angular limits (Limited on all three axes, hard: the soft limits a new
constraint comes with are switched off), the near pairs listed in
disable_collision stop colliding; by default (self_collision False) no two bodies collide, only the world: on the
quadruped it was tried on, self-collision kept the ragdoll pushing itself along at 2-9 m/s for good, and without it the
body came to rest in seconds. Every body gets the ragdoll damping, the appendage chains more of it plus CCD, and the
asset is saved. The rig's rest space (Blender metres, -Y forward, +Z up) is
mapped to the mesh's component space (cm) by the signed axis permutation that best fits the bone heads; the fit error is
reported and the build refuses a map worse than MAX_FIT_CM.

Testing a ragdoll: set the test mesh's VisibilityBasedAnimTickOption to AlwaysTickPoseAndRefreshBones, or read the
bodies (traces on PhysicsBody) instead of the bones. A skeletal mesh off camera does not refresh its bones: the component
follows the root body while every other bone keeps its old pose, which reads as limbs and chains a metre inside the
floor while the bodies lie on it. Game code ragdolls with
SetSimulatePhysics(true) at run time. Measure the joint angles too (each child's rotation relative to its parent against
the rest pose, versus its limits) and look at the settled pose: heights alone passed a ragdoll whose joints were free."""
import itertools
import json
from pathlib import Path

import unreal

MAX_FIT_CM = 0.5
LINEAR_DAMPING = 0.1          # a ragdoll comes to rest instead of sliding on
ANGULAR_DAMPING = 0.5
CHAIN_ANGULAR_DAMPING = 4.0   # appendage chains: thin, light bodies spin and tunnel without it;
MAX_DEPENETRATION_CM_S = 30.0  # a body pressed into the floor is pushed out at most this fast: at the default (no cap)
SLEEP_THRESHOLD_MULT = 4.0      # the resting ragdoll popped and hopped every few seconds and never slept (owner, same day)
CHAIN_LINEAR_DAMPING = 1.0    # at 2.0 / 0.1 the tentacles kept thrashing on the ground after the fall (owner, same day)


def _axis_map(pairs):
    """Best signed permutation (and scale 100) from rig metres to component cm over (rig, ue) point pairs."""
    best = None
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            err = 0.0
            for rig, ue in pairs:
                p = [signs[i] * rig[perm[i]] * 100 for i in range(3)]
                err = max(err, sum((p[i] - ue[i]) ** 2 for i in range(3)) ** 0.5)
            if best is None or err < best[0]:
                best = (err, perm, signs)
    return best


def _v(v):
    return (v.x, v.y, v.z)


def _friction(sub, pa, physics_path, bodies):
    """Bodies with a friction of their own get a physical material beside the physics asset (one per value)."""
    made, done = {}, 0
    for n, b in bodies.items():
        if 'friction' not in b:
            continue
        f = b['friction']
        if f not in made:
            folder, name = physics_path.split('.')[0].rsplit('/', 1)
            path = f'{folder}/PM_{name.removeprefix("PHYS_")}_{round(f * 100):02d}'
            pm = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else \
                unreal.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit('/', 1)[1], folder, unreal.PhysicalMaterial, unreal.PhysicalMaterialFactoryNew())
            for k, v in (('friction', f), ('static_friction', f), ('restitution', 0.0), ('override_friction_combine_mode', True),
                         ('friction_combine_mode', unreal.FrictionCombineMode.MIN)):
                pm.set_editor_property(k, v)
            unreal.EditorAssetLibrary.save_loaded_asset(pm)
            made[f] = pm
        i = sub.find_body_index(pa, n)
        sub.set_body_physical_material(pa, i, made[f])
        done += sub.get_body_physical_material(pa, i) == made[f]
    wanted = sum('friction' in b for b in bodies.values())
    if done != wanted:
        raise RuntimeError(f'low friction reached {done} of {wanted} bodies')
    return done


def build(bodies_json, physics_path, self_collision=False):
    data = json.loads(Path(bodies_json).read_text(encoding='utf-8'))
    unreal.load_module('PhysicsAssetEditor')                     # the editor loads it with its first physics asset window
    sub = unreal.get_editor_subsystem(unreal.PhysicsAssetEditorSubsystem)
    pa = unreal.load_asset(physics_path)
    if pa is None:
        raise RuntimeError(f'no physics asset at {physics_path}')
    mesh = sub.get_physics_asset_skeletal_mesh(pa)
    if mesh is None:
        raise RuntimeError('the physics asset has no skeletal mesh')
    unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).close_all_editors_for_asset(pa)
    bone_index = {str(sub.get_skeleton_bone_name(mesh, i)): i for i in range(sub.get_skeleton_bone_count(mesh))}
    cs = {n: sub.get_skeleton_bone_component_space_transform(mesh, i) for n, i in bone_index.items()}
    bodies = data['bodies']
    missing = [n for n in bodies if n not in bone_index]
    if missing:
        raise RuntimeError(f'bones missing in the mesh: {missing}')
    pairs = [(b.get('origin', b['head']), [      # the capsule of a sac starts away from its joint
        cs[n].translation.x, cs[n].translation.y, cs[n].translation.z]) for n, b in bodies.items()]
    err, perm, signs = _axis_map(pairs)
    if err > MAX_FIT_CM:
        raise RuntimeError(f'rig rest space does not map onto the mesh: {err:.2f} cm')
    to_ue = lambda p: unreal.Vector(*[signs[i] * p[perm[i]] * 100 for i in range(3)])
    for i in reversed(range(sub.get_constraint_count(pa))):
        sub.delete_constraint(pa, i)
    for i in reversed(range(sub.get_body_count(pa))):
        sub.delete_body(pa, i)
    index = {}
    for n, b in bodies.items():
        T = cs[n]
        i = sub.create_empty_body(pa, n)
        for c in (b, *b.get('more', ())):                         # toes are capsules of the foot's body
            head, tail = to_ue(c['head']), to_ue(c['tail'])
            axis = tail - head
            local_c = unreal.MathLibrary.inverse_transform_location(T, (head + tail) * 0.5)
            rot = unreal.MathLibrary.make_rot_from_z(unreal.MathLibrary.inverse_transform_direction(T, axis))
            sub.add_capsule_to_body(pa, i, local_c, rot, c['radius'] * 100, axis.length())
        index[n] = i
    index = {n: sub.find_body_index(pa, n) for n in bodies}           # indices settle once every body exists
    joints = 0
    probe = {}
    LIM = unreal.AngularConstraintMotion.ACM_LIMITED
    lateral = to_ue([1.0, 0.0, 0.0]); lateral = lateral / lateral.length()
    up = to_ue([0.0, 0.0, 1.0]); up = up / up.length()
    direction = {}
    for n, b in bodies.items():
        d = to_ue(b['tail']) - to_ue(b['head'])
        direction[n] = d / d.length()
    bend_axis = {}
    for n, b in bodies.items():                                   # parents come first in the bodies JSON
        if not b['parent']:
            continue
        c = sub.create_constraint(pa, n, b['parent'])
        if c < 0:
            c = sub.find_constraint_by_bone_names(pa, n, b['parent'])
        # the joint frame, built explicitly at the child's origin: X along the child bone (twist), Z the bend axis of
        # a hinge (swing1 turns about Z), Y = Z x X. A bone's own axes cannot be used: this rig's bones run along Y,
        # so twist (X) fell on the knee's bend axis and its 5 deg locked the legs.
        x = direction[n]
        h = b.get('hinge')
        if h:
            z = direction[b['parent']].cross(x)
            if z.length() < 0.087 and b['parent'] in bend_axis:   # straight joint (under 5 deg): the parent's axis
                z = bend_axis[b['parent']]
            z = z / z.length()
            bend_axis[n] = z
        else:
            ref = lateral if abs(lateral.dot(x)) < 0.9 else up
            z = ref - x * ref.dot(x)
            z = z / z.length()
        rot = unreal.MathLibrary.make_rot_from_xz(x, z)
        joint = unreal.Transform(cs[n].translation, rot, unreal.Vector(1, 1, 1))
        parent_frame = joint
        s1, s2, tw = b['limits']
        if h:
            # the range sits on the flexion side: the parent's frame is the joint turned by the range centre about the
            # bend axis, so the zero of the limits is a half-flexed joint. The constraint's own rotation offset was
            # ignored in the simulation (every hinge stayed centred on the rest pose and the
            # elbows bent 50 deg backwards); a frame is not.
            s1 = (h['extend'] + h['flex']) / 2.0
            centre = (h['flex'] - h['extend']) / 2.0
            turn = unreal.MathLibrary.rotator_from_axis_and_angle(z, centre)
            bent = unreal.MathLibrary.greater_greater_vector_rotator(x, turn)          # turning by +centre must bend
            if direction[b['parent']].dot(bent) > direction[b['parent']].dot(x):
                turn = unreal.MathLibrary.rotator_from_axis_and_angle(z, -centre)
            parent_frame = unreal.Transform(cs[n].translation, unreal.MathLibrary.compose_rotators(rot, turn),
                                            unreal.Vector(1, 1, 1))
        sub.set_constraint_ref_frame(pa, c, unreal.ConstraintFrame.FRAME1,
                                     unreal.MathLibrary.make_relative_transform(joint, cs[n]))
        sub.set_constraint_ref_frame(pa, c, unreal.ConstraintFrame.FRAME2,
                                     unreal.MathLibrary.make_relative_transform(parent_frame, cs[b['parent']]))
        offset = unreal.Rotator()
        if h:
            # for the test probe: the child and parent bone directions and the bend axis in their bones' spaces
            probe[n] = {'child_dir': list(_v(unreal.MathLibrary.inverse_transform_direction(cs[n], x))),
                        'parent_dir': list(_v(unreal.MathLibrary.inverse_transform_direction(cs[b['parent']],
                                                                                     direction[b['parent']]))),
                        'axis_parent': list(_v(unreal.MathLibrary.inverse_transform_direction(cs[b['parent']], z))),
                        'extend': h['extend'], 'flex': h['flex']}
        sub.set_constraint_angular_motion(pa, c, LIM, LIM, LIM)
        sub.set_constraint_angular_limits(pa, c, s1, s2, tw)
        sub.set_constraint_angular_rotation_offset(pa, c, offset)
        sub.set_constraint_collision_disabled(pa, c, True)
        joints += 1
    # hard limits: a new constraint comes with soft swing/twist limits (stiffness 50, damping 5), a spring the bodies
    # overpower, so the joints folded 180 deg and the chain quadruped lay crumpled
    for a in pa.get_constraints(False):
        unreal.ConstraintInstanceBlueprintLibrary.set_angular_soft_swing_limit_params(a, False, 50.0, 5.0, 0.0, 1.0)
        unreal.ConstraintInstanceBlueprintLibrary.set_angular_soft_twist_limit_params(a, False, 50.0, 5.0, 0.0, 1.0)
    for x, y in data['disable_collision']:
        sub.set_collision_between(pa, sub.find_body_index(pa, x), sub.find_body_index(pa, y), False)
    if not self_collision:                                         # bodies collide with the world only
        n = sub.get_body_count(pa)
        for i in range(n):
            for j in range(i + 1, n):
                sub.set_collision_between(pa, i, j, False)
    for n, b in bodies.items():
        i = sub.find_body_index(pa, n)
        chain = b['class'] in ('chain', 'sac', 'barb', 'strut')   # a round sac would roll on for good
        sub.set_body_linear_damping(pa, i, CHAIN_LINEAR_DAMPING if chain else LINEAR_DAMPING)
        sub.set_body_angular_damping(pa, i, CHAIN_ANGULAR_DAMPING if chain else ANGULAR_DAMPING)
        sub.set_body_mass_override(pa, i, b['mass_kg'])            # joint mass ratio capped in ragdoll_bodies
        sub.set_body_max_depenetration_velocity_overridden(pa, i, True)
        sub.set_body_max_depenetration_velocity(pa, i, MAX_DEPENETRATION_CM_S)
        sub.set_body_custom_sleep_threshold_multiplier(pa, i, SLEEP_THRESHOLD_MULT)
        sub.set_body_solver_iteration_counts(pa, i, 16, 4)
        if chain:                                                  # thin and light: no tunnelling
            sub.set_body_ccd_enabled(pa, i, True)
        if 'angular_damping' in b:
            sub.set_body_angular_damping(pa, i, b['angular_damping'])
    slippery = _friction(sub, pa, physics_path, bodies)
    unreal.EditorAssetLibrary.save_loaded_asset(pa)
    return {'bodies': sub.get_body_count(pa), 'constraints': sub.get_constraint_count(pa), 'joints_made': joints,
            'map_fit_cm': round(err, 4), 'map': {'perm': perm, 'signs': signs},
            'disabled_pairs': len(data['disable_collision']), 'low_friction_bodies': slippery, 'hinge_probe': probe}
