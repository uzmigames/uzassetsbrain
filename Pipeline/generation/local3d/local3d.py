"""Image to 3D on this computer, without credits, through ComfyUI without a window: Direct3D-V3 1.1 for every high, props included, and TRELLIS.2, the second choice.
Install first: README.md, install.sh. Without --models it is TRELLIS.2; make_props.py asks for the right one.

  Tools/local3d/venv/Scripts/python.exe Pipeline/generation/local3d/local3d.py --out DIR [--models trellis|direct|pixal] [--resolution 1536] [--again N] PICTURE.png ...

One picture is one object on a plain ground. Written: DIR/<picture>-<model>.glb (geometry only, not decimated) and DIR/times.json (seconds, triangles, highest memory of the whole
card). 'direct' refines the mesh of Pixal3D, which stands exactly as the picture sees it, so it needs no alignment. Both also take the other sides of the same object, for one front picture:
--left L.png --back B.png --right R.png, true views of the same posed object, each named by the object's own side (TRELLIS.2 takes one picture only). The graphics card is taken through Pipeline/render/gpu_turn.py, one
object at a time: the renders of the other sessions come in between. The server listens on this computer only and calls no paid service (--disable-api-nodes).

The other programs come first (card_guard.py): an object starts only when there is room beside Unreal and the desktop, 5 GiB of the card stay free, and an object that passes a limit is
interrupted and made again at 1280, then 1024. To stop a run, create the file Tools/local3d/work/stop: it ends the running object cleanly. Do not kill it."""
import argparse
import json
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/render'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(ROOT / 'Pipeline/panel'))
import card_guard  # noqa: E402
import gpu_turn  # noqa: E402
import now  # noqa: E402

BASE, PORT = ROOT / 'Tools/local3d', 8199
KINDS = ('diffusion_models', 'clip_vision', 'vae', 'background_removal', 'geometry_estimation')
MODELS = ('trellis', 'pixal', 'direct')


class Graph(dict):
    def add(self, kind, **inputs):
        key = str(len(self) + 1)
        self[key] = {'class_type': kind, 'inputs': inputs}
        return lambda out=0: [key, out]


SHIFT = 0                                                                  # --again: added to every starting number


def frame(views, folder):
    """The views as the four cameras of Pixal3D see them: one scale for all, the object in the middle, its widest measure 1/1.1 of the frame. {side: file name in `folder`}."""
    from PIL import Image
    sys.path.append(str(ROOT / 'Pipeline/generation'))
    from reference_views_board import silhouette_box
    open_, names = {}, {}
    for side, path in views.items():
        image = Image.open(path).convert('RGB')
        box, ground, _ = silhouette_box(image)
        open_[side] = image, box, tuple(int(c) for c in ground)
    widest = max(max(1., (b[2] - b[0]) / (b[3] - b[1])) for _, b, _ in open_.values())
    tall = 1024 / 1.1 / widest                                            # the height is the same from every side, so it sets the scale
    for side, (image, box, ground) in open_.items():
        k = tall / (box[3] - box[1])
        sheet, small = Image.new('RGB', (1024, 1024), ground), image.resize((round(image.width * k), round(image.height * k)), Image.LANCZOS)
        sheet.paste(small, (round(512 - (box[0] + box[2]) / 2 * k), round(512 - (box[1] + box[3]) / 2 * k)))
        names[side] = f'{views["front"].stem}-{side}.png'
        sheet.save(folder / names[side])
    return names


def cut_out(g, picture, room):
    """The object alone on black, as both models were trained: its box with a margin, 1024 px."""
    image = g.add('LoadImage', image=picture)
    mask = g.add('RemoveBackground', bg_removal_model=g.add('LoadBackgroundRemovalModel', bg_removal_name='birefnet.safetensors')(), image=image(), resolution=1024)
    return image, mask, g.add('ImageCropToMask', images=image(), masks=mask(), width=1024, height=1024, pad_factor=room, grow_mask=0, background='#000000')


def cascade(g, model, eye, picture, resolution, sides=None):
    """TRELLIS.2 and Pixal3D share one cascade: rough structure, shape at 512, shape at the target. Steps and guidance are those of the published workflow.
    `sides`: the framed files of frame(), front included, for the four-view weights of Pixal3D."""
    look = g.add('CLIPVisionLoader', clip_name=eye)
    if sides:
        cutter, black, seen = g.add('LoadBackgroundRemovalModel', bg_removal_name='birefnet.safetensors'), g.add('EmptyImage', width=1024, height=1024, batch_size=1, color=0), {}
        for side, name in sides.items():
            one = g.add('LoadImage', image=name)
            seen[side] = one, g.add('RemoveBackground', bg_removal_model=cutter(), image=one(), resolution=1024)
        image, mask = seen['front']
        cond = g.add('Pixal3DMultiViewConditioning', clip_vision_model=look(), fov=20.,
                     **{side: g.add('ImageCompositeMasked', destination=black(), source=i(), x=0, y=0, resize_source=False, mask=m())() for side, (i, m) in seen.items()})
    elif model == 'pixal':
        image, mask, cut = cut_out(g, picture, 1.1)
        depth = g.add('MoGeInference', moge_model=g.add('LoadMoGeModel', model_name='moge_2_vitl_normal_fp16.safetensors')(), image=cut(), resolution_level=9, fov_x_degrees=0.,
                      batch_size=4, force_projection=True, apply_mask=True, refine_steps=3)
        cond = g.add('Pixal3DConditioning', clip_vision_model=look(), image=cut(), camera_angle_x=g.add('MoGeGeometryToFOV', moge_geometry=depth(), axis='horizontal', unit='degrees')())
    else:
        image, mask, cut = cut_out(g, picture, 1.0)
        cond = g.add('Trellis2Conditioning', clip_vision_model=look(), image=cut())
    net = g.add('UNETLoader', unet_name='pixal3d_multiview_bf16.safetensors' if sides else 'pixal3d_bf16.safetensors' if model == 'pixal' else 'trellis_2_bf16.safetensors', weight_dtype='default')
    vae = g.add('VAELoader', vae_name='trellis_2_shape_vae_bf16.safetensors')

    def sample(net, seed, steps, scheduler, pos, neg, latent):
        return g.add('KSampler', model=net(), seed=seed + SHIFT, steps=steps, cfg=7.5, sampler_name='euler', scheduler=scheduler, positive=pos, negative=neg, latent_image=latent, denoise=1.)
    rough = g.add('CFGOverride', model=net(), cfg=1., start_percent=.667, end_percent=1.)
    rough = g.add('ModelSamplingSD3', model=g.add('RescaleCFG', model=rough(), multiplier=.7)(), shift=5.)
    fine = g.add('RescaleCFG', model=g.add('CFGOverride', model=net(), cfg=1., start_percent=.769, end_percent=1.)(), multiplier=.5)
    first = sample(rough, 56, 12, 'normal', cond(0), cond(1), g.add('EmptyTrellis2LatentStructure', batch_size=1)())
    stage = g.add('Trellis2ShapeStage', positive=cond(0), negative=cond(1), voxel=g.add('VaeDecodeStructureTrellis2', samples=first(), vae=vae(), resolution='32')())
    second = sample(fine, 42, 20, 'normal', stage(0), stage(1), stage(2))
    up = g.add('Trellis2UpsampleStage', positive=stage(0), negative=stage(1), shape_latent=second(), vae=vae(), target_resolution=max(1024, resolution))
    third = sample(fine, 42, 12, 'simple', up(0), up(1), up(2))
    return image, mask, g.add('VaeDecodeShapeTrellis', samples=third(), vae=vae()), {s: v for s, v in seen.items() if s != 'front'} if sides else {}


def refine(g, image, mask, mesh, resolution, others):
    """Direct3D-V3 1.1 on a coarse mesh that stands as the picture sees it: 512, 1024, 1536. `others`: the pictures and masks of the other sides."""
    eye = g.add('CLIPVisionLoader', clip_name='dino_v3_vit_h_bf16.safetensors')
    stage = g.add('Direct3DV3Conditioning', clip_vision=eye(), resolution='512', mesh=mesh(), front_image=image(), front_mask=mask(),
                  **{f'{side}_{kind}': part() for side, pair in others.items() for kind, part in zip(('image', 'mask'), pair)})
    for r in (512, 1024, 1536):
        if r > resolution:
            break
        if r > 512:
            stage = g.add('Direct3DV3UpsampleStage', positive=stage(0), samples=done(), resolution=str(r))
        net = g.add('CFGOverride', model=g.add('UNETLoader', unet_name=f'direct3d_v3_1.1_{r}_bf16.safetensors', weight_dtype='default')(), cfg=4., start_percent=.1, end_percent=.9)
        done = g.add('KSampler', model=net(), seed=2026 + SHIFT, steps=15, cfg=1., sampler_name='lcm', scheduler='simple', positive=stage(0), negative=stage(1), latent_image=stage(2), denoise=1.)
    return g.add('Direct3DV3Decode', samples=done())


def ask(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', body, {'Content-Type': 'application/json'}), timeout=30) as r:
        return json.loads(r.read() or b'null')


def triangles(glb):
    with open(glb, 'rb') as f:
        f.seek(12)
        size = struct.unpack('<I', f.read(4))[0]
        f.seek(20)
        head = json.loads(f.read(size))
    return sum(head['accessors'][p['indices']]['count'] // 3 for m in head['meshes'] for p in m['primitives'])


def quiet(longest=60):
    """Asks the server to stop what it does, and waits until it has."""
    ask('/interrupt', {})
    for _ in range(longest * 2):
        if not ask('/queue')['queue_running']:
            break
        time.sleep(.5)
    ask('/free', {'unload_models': True, 'free_memory': True})


def alone(stop):
    """Waits until no other run has the generator, and holds the claim: a port nobody listens on, which Windows gives back by itself when this program ends, however it ends.
    Two sessions that only looked whether the server answered started theirs in the same second; one died and interrupted the work of the other."""
    said = False
    while True:
        claim = socket.socket()
        claim.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            claim.bind(('127.0.0.1', PORT + 1))
            with socket.socket() as s:
                s.settimeout(1)
                if s.connect_ex(('127.0.0.1', PORT)):                          # nobody answers there: it is ours
                    stop.unlink(missing_ok=True)
                    return claim
        except OSError:
            pass
        claim.close()
        if stop.exists():
            raise SystemExit('stopped as asked, while another run had the generator')
        if not said:
            print('another run has the generator: waiting for it', flush=True)
            said = True
        time.sleep(3)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('pictures', nargs='+', type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--models', default='trellis', help='any of ' + ','.join(MODELS))
    p.add_argument('--resolution', type=int, default=1536)
    p.add_argument('--again', type=int, default=0, help='1, 2, ...: another starting number, when the form came out wrong')
    for side in ('left', 'back', 'right'):
        p.add_argument(f'--{side}', type=Path, help=f'the true {side} view of the one object in the picture, for pixal and direct')
    a = p.parse_args()
    global SHIFT
    SHIFT = a.again
    wanted = [m for m in MODELS if m in a.models.split(',')]
    views = {side: path for side in ('left', 'back', 'right') if (path := getattr(a, side))}
    if views and (len(a.pictures) > 1 or 'trellis' in wanted):
        p.error('--left, --back and --right belong to one front picture, and only pixal and direct take them')
    sizes = sorted({a.resolution} | {s for s in (1280, 1024) if s < a.resolution}, reverse=True)
    a.out.mkdir(parents=True, exist_ok=True)
    work = BASE / 'work'
    for d in ('input', 'output', 'temp', 'user'):
        (work / d).mkdir(parents=True, exist_ok=True)
    paths = work / 'models.yaml'
    paths.write_text('local3d:\n  base_path: ' + (BASE / 'models').as_posix() + '\n' + ''.join(f'  {k}: {k}/\n' for k in KINDS), encoding='utf8')
    record, stop, item = a.out / 'times.json', work / 'stop', now.home(a.out) or ''
    names = {f: [f.stem] if item.startswith('Environments') else [] for f in a.pictures}          # a map names its pieces, a creature is one
    with now.at(item, 'high', 'waits for the generator', pieces=sum(names.values(), []), waiting=True):
        mine = alone(stop)                                                        # noqa: F841  held until this program ends
    card_guard.room(stop.exists)
    times = json.loads(record.read_text(encoding='utf8')) if record.is_file() else {}
    spare = card_guard.RAM_FREE + (15 if 'direct' in wanted else 0)           # its many models one after the other left Windows 10 GiB to promise beside two bakes
    with open(work / 'server.log', 'w', encoding='utf8') as log:
        server = subprocess.Popen([sys.executable, 'main.py', '--listen', '127.0.0.1', '--port', str(PORT), '--disable-auto-launch', '--disable-api-nodes', '--disable-all-custom-nodes',
                                   '--extra-model-paths-config', str(paths), '--input-directory', str(work / 'input'), '--output-directory', str(work / 'output'),
                                   '--temp-directory', str(work / 'temp'), '--user-directory', str(work / 'user'),
                                   '--reserve-vram', str(card_guard.KEEP_FREE), '--vram-headroom', str(card_guard.KEEP_FREE),
                                   '--cache-ram', str(spare), str(spare)],
                                  cwd=BASE / 'ComfyUI', stdout=log, stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        try:
            for _ in range(180):
                try:
                    ask('/system_stats')
                    break
                except (urllib.error.URLError, OSError):
                    if server.poll() is not None:
                        raise SystemExit(f'ComfyUI did not start, see {work / "server.log"}')
                    time.sleep(1)
            for picture in a.pictures:
                shutil.copy(picture, work / 'input' / picture.name)
                sides = frame({'front': picture, **views}, work / 'input') if views else None
                with now.at(item, 'high', 'waits for the graphics card', pieces=names[picture], waiting=True):
                    if not card_guard.turn(stop.exists):
                        print('stopped as asked', flush=True)
                        return
                with now.at(item, 'high', 'the high is generated from its picture', pieces=names[picture], about=850 if 'direct' in wanted else 130):          # shown in the open UzCatalog
                    for model, size in [(m, s) for m in wanted for s in sizes]:
                        name = f'{picture.stem}-{model}'
                        if size < a.resolution and 'GUARD' not in str(times[name].get('failed')):
                            continue                                          # a smaller size only when the guard stopped the larger one
                        if stop.exists() or not card_guard.room(stop.exists, warm=model != wanted[0] or size < a.resolution):
                            print('stopped as asked', flush=True)
                            return
                        g = Graph()
                        image, mask, mesh, others = cascade(g, 'trellis' if model == 'trellis' else 'pixal', 'dino_v3_vit_l.safetensors' if model == 'trellis' else 'dino_v3_L_naf_fp32.safetensors',
                                                    picture.name, size, sides)
                        if model == 'direct':
                            mesh = refine(g, image, mask, mesh, size, others)
                        g.add('SaveGLB', mesh=mesh(), filename_prefix=name)
                        watch, start = card_guard.Watch(), time.time()
                        try:
                            run = ask('/prompt', {'prompt': g})['prompt_id']
                        except urllib.error.HTTPError as e:
                            raise SystemExit(f'{name}: the graph was refused: {e.read().decode()[:3000]}')
                        while not (entry := ask(f'/history/{run}')):
                            if server.poll() is not None:
                                raise SystemExit(f'{name}: ComfyUI died, see {work / "server.log"}')
                            if watch.why or stop.exists():
                                quiet()
                            time.sleep(.5)
                        peak, status = watch.end(), entry[run]['status']
                        made = sorted((work / 'output').glob(f'{name}_*.glb'))
                        a.out.mkdir(parents=True, exist_ok=True)              # empty for a quarter of an hour: a cleanup of scratch had taken it away
                        if status['status_str'] != 'success' or not made:
                            why = [m[1].get('exception_message', '')[:600] for m in status['messages'] if m[0] == 'execution_error']
                            times[name] = {'failed': [f'GUARD: {watch.why}'] if watch.why else why, 'resolution': size, **peak}
                        else:
                            shutil.move(made[-1], a.out / f'{name}.glb')
                            times[name] = {'seconds': round(time.time() - start, 1), 'triangles': triangles(a.out / f'{name}.glb'), 'resolution': size, **peak}
                        print(name, times[name], flush=True)
                        record.write_text(json.dumps(times, indent=1), encoding='utf8')
                ask('/free', {'unload_models': True, 'free_memory': True})
                time.sleep(2)
                gpu_turn.give()
                time.sleep(6)                                             # the others look at the lock every two seconds: without this they never get in
        finally:
            try:
                quiet()
            except (urllib.error.URLError, OSError):
                pass
            server.terminate()
            gpu_turn.give()


if __name__ == '__main__':
    main()
