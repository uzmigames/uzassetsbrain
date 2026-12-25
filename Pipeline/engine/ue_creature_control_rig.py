"""Inside the Unreal 5.9 editor (Python): the Modular Control Rig of a creature, from Epic's own modules, as it was built for
the chain quadruped.

  exec this file, then  build('hexapod', HEXAPOD)  -> report {'modules', 'failed', 'controls', 'never_moved', ...}

plan: [(module, class path, {connector: bone})], or a function that makes it from the skeleton, {bone: parent}; primary connector first: the bone the module starts at; the connector itself
goes to a socket made on that bone's parent. 'Parent Control' names the control that carries the module. The asset is /Game/<Name>/Rigs/CR_<Name>; a run rebuilds the modules of its plan.
A connector that does not resolve is in `failed`: the rig is then not finished. `never_moved` are bones without a control."""
import unreal

ROOT, KIT = '/ControlRig/Modules/Root', '/ControlRigModules/Modules/'


def _leg(where, side):
    return (f'Leg_{where}_{side}', KIT + 'HindLeg',
            {'HindLeg Primary': f'coxa_{where}_{side}', 'Thigh': f'coxa_{where}_{side}', 'Upper Knee': f'femur_{where}_{side}',
             'Lower Knee': f'tibia_{where}_{side}', 'Foot Bone': f'claw_{where}_{side}'})


def _single(module, bone, parent=None):
    return module, KIT + 'AddControl', {'Add Control Primary': bone, **({'Parent Control': parent} if parent else {})}


HEXAPOD = [('Root', ROOT, {'Root': 'root'}),
           ('Spine', KIT + 'AnimalSpine', {'AnimalSpine Primary': 'pelvis', 'Pelvis Bone': 'pelvis', 'Spine Start Bone': 'pelvis', 'Spine End Bone': 'chest'}),
           ('Neck', KIT + 'AnimalNeck', {'Animal Neck Primary': 'neck', 'Start Bone': 'neck', 'End Bone': 'head'}),
           _single('Jaw_l', 'jaw_l'), _single('Jaw_r', 'jaw_r'), _single('Sac', 'sac'),
           *(_single(f'Sac_{k}', f'sac_{k}') for k in ('front', 'back', 'left', 'right', 'top', 'low')),
           *(_leg(w, s) for w in ('front', 'middle', 'rear') for s in 'lr')]


def _chain(module, kit, title, start, end, parent=None):
    return module, KIT + kit, {f'{title} Primary': start, 'Start Bone': start, 'End Bone': end, **({'Parent Control': parent} if parent else {})}


# Pipeline/rig/winged_biped_skeleton.py. AnimalSpine takes a level back: it laid this one, 45 deg steep, flat, and Shoulder
# moved no bone. Finger follows the bone it hangs from by itself; the other modules need a Parent Control.
WINGED_BIPED = [('Root', ROOT, {'Root': 'root'}),
                _single('Hips', 'pelvis', 'Root/body_offset_ctrl'), _chain('Spine', 'Chain', 'Chain', 'spine_01', 'chest', 'Hips/pelvis_ctrl'),
                _chain('Neck', 'AnimalNeck', 'Animal Neck', 'neck_01', 'head', 'Spine/chest_ctrl'), _single('Jaw', 'jaw'),
                _chain('Tail', 'Tail', 'Tail', 'tail_01', 'barb', 'Hips/pelvis_ctrl'),
                *(_single(f'Shoulder_{s}', f'clavicle_{s}', 'Spine/chest_ctrl') for s in 'lr'),
                *((f'Wing_{s}', KIT + 'Arm', {'Arm Primary': f'upperarm_{s}', 'Shoulder Bone': f'upperarm_{s}', 'Elbow Bone': f'forearm_{s}',
                                              'Hand Bone': f'hand_{s}', 'Parent Control': f'Shoulder_{s}/clavicle_{s}_ctrl'}) for s in 'lr'),
                *(_chain(f'Strut{k}_{s}', 'Finger', 'Finger', f'strut{k}_01_{s}', f'strut{k}_0{n}_{s}')
                  for s in 'lr' for k, n in ((1, 3), (2, 3), (3, 2), (4, 2))),
                *((f'Leg_{s}', KIT + 'HindLeg', {'HindLeg Primary': f'thigh_{s}', 'Thigh': f'thigh_{s}', 'Upper Knee': f'shin_{s}',
                                                 'Lower Knee': f'hock_{s}', 'Foot Bone': f'foot_{s}', 'Parent Control': 'Hips/pelvis_ctrl'}) for s in 'lr'),
                *(_chain(f'Toe{k}_{s}', 'Finger', 'Finger', f'toe{k}_01_{s}', f'toe{k}_02_{s}') for s in 'lr' for k in range(1, 8))]


# Pipeline/rig/tailed_biped_skeleton.py: a big jaw on two legs. The jaw muscles have a control each side of the joint: the upper
# one rides on the skull, the lower one on the jaw.
TAILED_BIPED = [('Root', ROOT, {'Root': 'root'}),
                _single('Hips', 'pelvis', 'Root/body_offset_ctrl'), _chain('Spine', 'Chain', 'Chain', 'spine', 'chest', 'Hips/pelvis_ctrl'),
                _chain('Neck', 'AnimalNeck', 'Animal Neck', 'neck', 'head', 'Spine/chest_ctrl'), _single('Jaw', 'jaw'),
                *(_single(f'Masseter{k}_{s}', f'masseter_0{k}_{s}', *(['Jaw/jaw_ctrl'] if k == 2 else [])) for s in 'lr' for k in (1, 2)),
                _chain('Tail', 'Tail', 'Tail', 'tail_01', 'tail_08', 'Hips/pelvis_ctrl'),
                *(next(m for m in WINGED_BIPED if m[0] == f'Leg_{s}') for s in 'lr'),
                *(_chain(f'Toe{k}_{s}', 'Finger', 'Finger', f'toe{k}_01_{s}', f'toe{k}_02_{s}') for s in 'lr' for k in range(1, 5))]


# Pipeline/rig/serpent_skeleton.py: the two halves of the body hang from the ring that hangs from the root (body_05 of the
# small serpent); the front half ends in the head.
def serpent(rings=16, hub=5, hooks=('top', 'left', 'low', 'right')):
    ring = 'body_{:02d}'.format
    return [('Root', ROOT, {'Root': 'root'}), _single('Hub', ring(hub), 'Root/body_offset_ctrl'),
            _chain('Front', 'Chain', 'Chain', ring(hub - 1), ring(1), f'Hub/{ring(hub)}_ctrl'),
            _single('Head', 'head', f'Front/{ring(1)}_ctrl'), _single('Jaw', 'jaw', 'Head/head_ctrl'),
            _chain('Rear', 'Tail', 'Tail', ring(hub + 1), 'tail', f'Hub/{ring(hub)}_ctrl'),
            *(_single(f'Hooks_{k}', f'hooks_{k}', f'Rear/tail_{rings - hub + 1:02d}_rig_fk_ctrl') for k in hooks)]      # a chain numbers its controls


SERPENT = serpent()


def HOOKED_SERPENT(parent):
    """Pipeline/rig/hooked_serpent_skeleton.py: the body of a serpent, two mandibles of two bones, the throat flap and the rows of rib
    hooks. How many body bones there are, the hub and the bone of each hook are read from the skeleton. No module of the kit turns
    a row with one control: a hook has a control of its own on the control of its body bone, and Hook_l_* / Hook_r_* is the
    row to select."""
    rings = sorted(b for b in parent if b.startswith('body_'))
    hub = rings.index(next(b for b in rings if parent[b] == 'root')) + 1
    control = {b: f'Front/{b}_ctrl' if k < hub else f'Rear/tail_{k - hub:02d}_rig_fk_ctrl' if k > hub else f'Hub/{b}_ctrl' for k, b in enumerate(rings, 1)}
    return [*(m for m in serpent(len(rings), hub, ()) if m[0] != 'Jaw'),
            *(m for s in 'lr' for m in (_single(f'Mandible_{s}', f'mandible_01_{s}', 'Head/head_ctrl'),
                                        _single(f'MandibleTip_{s}', f'mandible_02_{s}', f'Mandible_{s}/mandible_01_{s}_ctrl'))),
            _single('Flap', 'flap_01', 'Head/head_ctrl'), _single('FlapTip', 'flap_02', 'Flap/flap_01_ctrl'),
            *(_single(f'Hook_{b[-1]}_{b[5:-2]}', b, control[parent[b]]) for b in sorted(parent, key=lambda b: (b[-1], b)) if b.startswith('hook_'))]


def DOME_QUADRUPED(parent):
    """Pipeline/rig/dome_quadruped_skeleton.py: four short legs of three bones (the kit's Arm serves both pairs), a dome of two bones and
    the belly on the spine. The pits and the toes are read from the skeleton: each has a control of its own on the bone that carries it."""
    leg = lambda module, first, bones, s: (f'{module}_{s}', KIT + 'Arm', {'Arm Primary': f'{bones[0]}_{s}', 'Shoulder Bone': f'{bones[0]}_{s}', 'Elbow Bone': f'{bones[1]}_{s}',
                                                                      'Hand Bone': f'{bones[2]}_{s}', 'Parent Control': first})
    carries = {'dome_01': 'Dome/dome_01_ctrl', 'dome_02': 'DomeTop/dome_02_ctrl', 'pelvis': 'Hips/pelvis_ctrl'}
    return [('Root', ROOT, {'Root': 'root'}),
            _single('Hips', 'pelvis', 'Root/body_offset_ctrl'), _chain('Spine', 'Chain', 'Chain', 'spine_01', 'chest', 'Hips/pelvis_ctrl'),
            _chain('Neck', 'AnimalNeck', 'Animal Neck', 'neck', 'head', 'Spine/chest_ctrl'),
            _single('Dome', 'dome_01', 'Spine/spine_01_ctrl'), _single('DomeTop', 'dome_02', 'Dome/dome_01_ctrl'), _single('Belly', 'belly', 'Spine/spine_01_ctrl'),
            *(leg(*m, s) for s in 'lr' for m in (('Foreleg', 'Spine/chest_ctrl', ('upperarm', 'forearm', 'hand')), ('Hindleg', 'Hips/pelvis_ctrl', ('thigh', 'shin', 'foot')))),
            *(_single(title, b) for b in sorted(parent) for title in ['_'.join(w.capitalize() for w in b.split('_'))] if b.startswith('toe_')),
            *(_single(title, b, carries[parent[b]]) for b in sorted(parent) for title in ['_'.join(w.capitalize() for w in b.split('_'))] if b.startswith('pit_'))]


def KNUCKLE_WALKER(parent):
    """The rig of a giant quadruped that walks on its fists: arms on closed fists and hind legs, all four the kit's Arm.
    Every other bone has a control of its own on the control of the bone it hangs from: head, maw lips, bowl and ribs, belly, clavicles, plate
    rows, toes, twists and the links of the tendons. What hangs from a limb takes no Parent Control: it follows the bone itself, in FK and IK.
    The clavicles stand before the arms: a module is connected only to controls of modules that come before it."""
    limbs = {'Arm': ('upperarm', 'forearm', 'hand'), 'Leg': ('thigh', 'shin', 'foot')}
    title = lambda b: '_'.join(w.capitalize() for w in b.split('_'))
    carries = {'pelvis': 'Hips/pelvis_ctrl', 'spine_01': 'Spine/spine_01_ctrl', 'chest': 'Spine/chest_ctrl', **{f'{b}_{s}': None for bones in limbs.values() for b in bones for s in 'lr'}}
    single = lambda b: _single(title(b), b, carries.get(parent[b], f'{title(parent[b])}/{parent[b]}_ctrl'))
    first = ['clavicle_l', 'clavicle_r']
    return [('Root', ROOT, {'Root': 'root'}),
            _single('Hips', 'pelvis', 'Root/body_offset_ctrl'), _chain('Spine', 'Chain', 'Chain', 'spine_01', 'chest', 'Hips/pelvis_ctrl'), *map(single, first),
            *((f'{m}_{s}', KIT + 'Arm', {'Arm Primary': f'{a}_{s}', 'Shoulder Bone': f'{a}_{s}', 'Elbow Bone': f'{b}_{s}', 'Hand Bone': f'{c}_{s}',
                                         'Parent Control': f'Clavicle_{s.upper()}/clavicle_{s}_ctrl' if m == 'Arm' else 'Hips/pelvis_ctrl'}) for s in 'lr' for m, (a, b, c) in limbs.items()),
            *(single(b) for b in sorted(parent) if b != 'root' and b not in carries and b not in first)]


def build(name, plan):
    path = f'/Game/{name}/Rigs/CR_{name}'
    mesh = unreal.load_asset(f'/Game/{name}/Meshes/SKM_{name}')
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        rig = unreal.load_asset(path)
    else:
        rig = unreal.ControlRigBlueprintFactory.create_new_control_rig_asset(path, True)
        rig.set_preview_mesh(mesh)
        rig.get_hierarchy_controller().import_bones(mesh.get_editor_property('skeleton'))
    modular, tree, made = rig.get_modular_rig_controller(), rig.get_hierarchy(), rig.get_hierarchy_controller()
    kinds = unreal.RigElementType
    key = lambda n, kind: unreal.RigElementKey(name=n, type=kind)
    if callable(plan):
        plan = plan({str(k.name): str(tree.get_first_parent(k).name) for k in tree.get_all_keys() if k.type == kinds.BONE and '/' not in str(k.name)})
    done, failed = {}, {}
    for module, source, _ in plan:
        if module in [str(n) for n in modular.get_all_modules()]:
            modular.delete_module(module)
        modular.add_module(module, unreal.load_asset(source).generated_class(), 'None', False)
    links = [(module, source, i, connector, bone) for module, source, connections in plan for i, (connector, bone) in enumerate(connections.items())]
    for late in (False, True):                                     # the controls that carry others exist once their own module is connected
        for module, source, i, connector, bone in links:
            if late != (connector == 'Parent Control'):
                continue
            target = key(bone, kinds.CONTROL if late else kinds.BONE)
            if i == 0 and module != 'Root':                        # a primary connector takes a socket, on the bone the module hangs from
                parent, socket = tree.get_first_parent(target), key(f'{module}Socket', kinds.SOCKET)
                holder = target if str(parent.name) == 'root' or source.endswith('AddControl') else parent
                if not tree.contains(socket):
                    made.add_socket(str(socket.name), holder, tree.get_global_transform(target, True), True)
                target = socket
            try:
                ok = modular.connect_connector_to_element(key(f'{module}/{connector}', kinds.CONNECTOR), target, False, i == 0, True)
            except Exception as exc:                               # the editor raises its own types: report, never stop half way
                ok = str(exc)[:120]
            done[f'{module}/{connector}'] = str(target.name)
            if ok is not True:
                failed[f'{module}/{connector}'] = ok
    rig.recompile_modular_rig()
    rig.recompile_vm()
    unreal.EditorAssetLibrary.save_loaded_asset(rig)
    return {'modules': [str(n) for n in modular.get_all_modules()], 'connected': len(done) - len(failed), 'failed': failed, **moved(rig)}


def moved(rig):
    """What the controls do: every one is moved on its own and the bones that follow are listed. A control that moves no bone is
    in `idle` (settings, pole vectors, the IK of a limb that stands in FK). `rest_error_cm`: the rig with nothing moved has to
    leave the rest pose alone; `never_moved`: bones no control reaches."""
    live, kinds = rig.create_control_rig(), unreal.RigElementType
    solve = next(e for e in map(str, live.get_supported_events()) if e.startswith('Forward'))
    for e in ('Construction', 'PrepareForExecution'):
        live.execute(e)
    tree = live.get_hierarchy()
    bones = [k for k in tree.get_all_keys() if k.type == kinds.BONE and '/' not in str(k.name)]       # not a module's own bones
    controls = [k for k in tree.get_all_keys() if k.type == kinds.CONTROL]

    def pose(change=None):
        """The bones after a solve from the rest pose, with change(control, local transform) applied to some controls."""
        was = {}
        for c in controls:
            t = tree.get_local_transform(c, False)
            new = change(c, t) if change else None
            if new:
                was[c] = t
                tree.set_local_transform(c, new, False, True, False)
        for _ in range(2):                                         # twice: a module may only show on the second solve what it does
            tree.reset_pose_to_initial(kinds.BONE)                 # a solve starts from the pose it finds
            live.execute(solve)
        out = {str(b.name): tree.get_global_transform(b, False) for b in bones}
        for c, t in was.items():
            tree.set_local_transform(c, t, False, True, False)
        return out

    def turned(t, *angles):
        return unreal.Transform(t.translation + unreal.Vector(3, 0, 0), unreal.MathLibrary.compose_rotators(t.rotation.rotator(), unreal.Rotator(*angles)), t.scale3d)
    gone = lambda a, b: (a.translation - b.translation).length() > 0.05 or not a.rotation.equals(b.rotation, 0.001)
    rest = pose()
    follow = {}
    for c in controls:
        now = pose(lambda k, t: turned(t, 20, 0, 0) if k == c else None)
        follow[str(c.name)] = sorted(b for b in rest if gone(now[b], rest[b]))
    every = set().union(*follow.values())
    first = {str(b.name): tree.get_global_transform(b, True) for b in bones}
    return {'controls': len(controls), 'rest_error_cm': round(max((rest[b].translation - first[b].translation).length() for b in rest), 3),
            'bones_moved': {c: f'{len(n)}: ' + ' '.join(n[:6]) for c, n in follow.items() if n}, 'idle': [c for c, n in follow.items() if not n],
            'never_moved': sorted(set(rest) - every)}
