"""Exact rig ROM transport, in column-vector matrices; no Blender/Unreal dependencies."""
import math

POSES = ('rest', 'arms_up', 'arms_forward', 'squat', 'twist', 'head_turn', 'fist')
# A payload, ROM report or receipt without pose_set is the humanoid one. The quadruped poses are those of
# Pipeline/rig/chain_quadruped_rig_stage.py; the engine camera is frontal, so the chains open sideways (chains_spread).
# The hexapod poses are those of Pipeline/rig/hexapod_rig_stage.py, the serpent ones of Pipeline/rig/serpent_rig_stage.py,
# the hooked serpent ones of Pipeline/rig/hooked_serpent_rig_stage.py. knuckle_walker, heavy_biped and hoofed_quadruped (horse, ox, pig, goat) have no poses in Pipeline: their
# turns are solved on the rig itself by the rig stage of the creature and read from rom_turns of the rig-report.json beside the rig.
POSE_SETS = {'humanoid': POSES,
             'quadruped': ('rest', 'chains_spread', 'fore_step', 'hind_step', 'crouch', 'bite', 'turn'),
             'hexapod': ('rest', 'tripod_a', 'tripod_b', 'crouch', 'rear_up', 'swell', 'bite'),
             'winged_biped': ('rest', 'wings_up', 'wings_down', 'wings_folded', 'step', 'crouch', 'bite'),
             'tailed_biped': ('rest', 'step', 'crouch', 'gape', 'bite', 'head_turn', 'tail_swing'),
             'serpent': ('rest', 'gape', 'bite', 'coil_left', 'coil_right', 'arch_up', 'stretch', 'squash'),
             'dome_quadruped': ('rest', 'fore_step', 'hind_step', 'crouch', 'head_dig', 'head_left', 'head_right', 'dome_sway', 'pits_swell', 'toes_grip'),
             'hooked_serpent': ('rest', 'gape', 'bite', 'coil_left', 'coil_right', 'raised', 'arch_up', 'hooks_forward', 'hooks_back'),
             'knuckle_walker': ('rest', 'stride_a', 'pass_b', 'crouch', 'punch_l', 'punch_r', 'run_gather', 'rear_up', 'twist_r', 'roar'),
             'heavy_biped': ('rest', 'raise', 'strike', 'arms_side', 'reach', 'elbows', 'crouch', 'stride_left', 'stride_right', 'head_turn', 'fists'),
             'hoofed_quadruped': ('rest', 'neck_down', 'neck_up', 'neck_side', 'legs_folded', 'legs_far_out', 'legs_wide', 'back_round', 'bent_left', 'mouth_open')}
FPS = 30
HOLD = 30
POSITION_CM = 0.1
ROTATION_RAD = 0.001


def pose_names(record):
    """The exact ordered poses of a payload, ROM report or receipt rom record."""
    name = record.get('pose_set', 'humanoid')
    if name not in POSE_SETS:
        raise ValueError(f'unknown ROM pose set: {name!r}')
    return POSE_SETS[name]


def view_distance(size_cm):
    """Camera distance that keeps a deep body (a quadruped seen head-on) inside the 24x36 mm, 55 mm frame: the frontal
    extents (X, Z) fit at the near face of the bounds, not at their centre."""
    width, depth, height = size_cm
    return max(height * 55 / 36, width * 55 / 24) / 0.88 + depth / 2


# seen head-on a long low body hides behind its own head, and a dome hides its pits and hind legs: from the front left and above
ROM_EYES = {'serpent': (0.44, 0.63, 0.64), 'dome_quadruped': (0.60, 0.74, 0.30), 'hooked_serpent': (0.44, 0.63, 0.64),
            'knuckle_walker': (0.60, 0.74, 0.30), 'hoofed_quadruped': (0.60, 0.74, 0.30)}


def rom_eye(pose_set, size_cm):
    """Where the ROM camera stands from the centre of the bounds, cm: in front (+Y), or for the sets of ROM_EYES in that
    direction, as near as the 24x36 mm, 55 mm frame still holds all eight corners of the bounds."""
    if pose_set not in ROM_EYES:
        return (0.0, view_distance(size_cm), 0.0)
    n = math.sqrt(sum(a * a for a in ROM_EYES[pose_set]))
    back = [a / n for a in ROM_EYES[pose_set]]
    flat = math.hypot(back[0], back[1])
    right = (-back[1] / flat, back[0] / flat, 0.0)
    up = (-back[2] * back[0] / flat, -back[2] * back[1] / flat, flat)
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    corners = [[size_cm[k] / 2 * (1 if i >> k & 1 else -1) for k in range(3)] for i in range(8)]
    distance = max(dot(c, back) + max(abs(dot(c, right)) / 12, abs(dot(c, up)) / 18) * 55 / 0.92 for c in corners)
    return tuple(a * distance for a in back)


def validate_source_link(rom_hash, source_hash, delivered_rest=None):
    if delivered_rest is None:
        if rom_hash != source_hash:
            raise ValueError('ROM rig must be the exact exported source blend')
    elif (delivered_rest.get('source_rig_sha256') != rom_hash
          or delivered_rest.get('source_rig_sha256_after') != rom_hash
          or delivered_rest.get('source_rig_unchanged') is not True
          or delivered_rest.get('fbx_sha256') != source_hash):
        raise ValueError('delivered FBX must carry unchanged source rig hash linkage for ROM')


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def rigid(m):
    if len(m) != 4 or any(len(r) != 4 for r in m) or not all(math.isfinite(x) for r in m for x in r):
        raise ValueError('nonfinite or malformed bone matrix')
    if max(abs(m[3][j] - (j == 3)) for j in range(4)) > 1e-5:
        raise ValueError('nonaffine bone matrix')
    if max(abs(sum(m[k][i]*m[k][j] for k in range(3)) - (i == j)) for i in range(3) for j in range(3)) > 1e-4:
        raise ValueError('bone scale/shear is not rigid')
    det = sum(m[0][i]*(m[1][(i+1)%3]*m[2][(i+2)%3]-m[1][(i+2)%3]*m[2][(i+1)%3]) for i in range(3))
    if abs(det-1) > 1e-4:
        raise ValueError('bone rotation has reflection')
    return m


def inverse(m):
    rigid(m)
    r = [[m[j][i] for j in range(3)] + [-sum(m[k][i]*m[k][3] for k in range(3))] for i in range(3)]
    return r + [[0., 0., 0., 1.]]


def mapped(m):
    """Blender Z-up metres -> UE Z-up centimetres, Y reflection on both bases. The rotation comes out exact: Blender keeps a bone that hangs
    straight down up to 4e-5 off, and the products of targets() carried that over the limit of rigid()."""
    rigid(m)
    s = (1, -1, 1)
    return matrix([100*s[i]*m[i][3] for i in range(3)], quaternion([[s[i]*m[i][j]*s[j] for j in range(3)] + [0.] for i in range(3)] + [[0.,0.,0.,1.]]))


def errors(a, b):
    rigid(a); rigid(b)
    position = math.dist([a[i][3] for i in range(3)], [b[i][3] for i in range(3)])
    qa,qb=quaternion(a),quaternion(b)
    cosine=abs(sum(x*y for x,y in zip(qa,qb)))
    return position, 2*math.acos(min(1.,cosine))


def quaternion(m):
    rigid(m)
    t = sum(m[i][i] for i in range(3))
    if t > 0:
        s = math.sqrt(t+1)*2
        q=[(m[2][1]-m[1][2])/s, (m[0][2]-m[2][0])/s, (m[1][0]-m[0][1])/s, s/4]
    else:
        i = max(range(3), key=lambda j:m[j][j]); j=(i+1)%3; k=(i+2)%3
        s=math.sqrt(1+m[i][i]-m[j][j]-m[k][k])*2
        q=[0.,0.,0.,0.]; q[i]=s/4; q[j]=(m[j][i]+m[i][j])/s; q[k]=(m[k][i]+m[i][k])/s; q[3]=(m[k][j]-m[j][k])/s
    length=math.sqrt(sum(v*v for v in q))
    return [v/length for v in q]


def matrix(translation, q, scale=(1,1,1)):
    if len(translation)!=3 or len(q)!=4 or len(scale)!=3 or not all(math.isfinite(v) for values in (translation,q,scale) for v in values):
        raise ValueError('nonfinite or malformed engine TRS')
    if any(abs(v-1)>1e-4 for v in scale):
        raise ValueError('engine bone scale is not one')
    if abs(sum(v*v for v in q)-1)>1e-4:
        raise ValueError('engine quaternion is not unit')
    length=math.sqrt(sum(v*v for v in q))
    x,y,z,w=[v/length for v in q]
    r=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),translation[0]],
       [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),translation[1]],
       [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y),translation[2]], [0.,0.,0.,1.]]
    return rigid(r)


def targets(payload, imported):
    poses = pose_names(payload)
    if payload.get('schema') != 'engine-rom-v1' or tuple(payload.get('poses', {})) != poses:
        raise ValueError('exact rest plus six named ROM poses required')
    bones=payload['bones']
    if 'root' not in imported or not imported or not set(imported)<=set(bones):
        raise ValueError('imported bone inventory absent from ROM rig')
    roots=[n for n,b in imported.items() if b['parent'] is None]
    if roots != ['root']:
        raise ValueError('imported hierarchy needs exactly root')
    rest={}
    for name,b in imported.items():
        if b['parent'] != bones[name]['parent']:
            raise ValueError('ROM/import hierarchy differs: '+name)
        r=matrix(b['translation_cm'],b['rotation_xyzw'],b['scale'])
        if errors(mapped(bones[name]['rest_world_m']),r)[0]>POSITION_CM:
            raise ValueError('ROM/import rest position differs: '+name)
        rest[name]=r
    result={}
    for pose in poses:
        data=payload['poses'][pose]
        if set(data['world_m']) != set(bones):
            raise ValueError('ROM pose bone inventory differs: '+pose)
        world={n:mul(mul(mapped(data['world_m'][n]),inverse(mapped(bones[n]['rest_world_m']))),r) for n,r in rest.items()}
        if any(v>limit for v,limit in zip(errors(world['root'],rest['root']),(POSITION_CM,ROTATION_RAD))):
            raise ValueError('ROM root motion forbidden: '+pose)
        if pose=='rest' and any(any(v>limit for v,limit in zip(errors(world[n],rest[n]),(POSITION_CM,ROTATION_RAD))) for n in rest):
            raise ValueError('rest pose differs from bind')
        if pose!='rest' and max(max(errors(world[n],rest[n])) for n in rest)<0.001:
            raise ValueError('ROM pose is inert: '+pose)
        local={n:mul(inverse(world[b['parent']]),world[n]) if b['parent'] else world[n] for n,b in imported.items()}
        for m in local.values(): rigid(m)
        result[pose]={'world':world,'local':local,'frame':poses.index(pose)*HOLD+HOLD//2}
    return result
