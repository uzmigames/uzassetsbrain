"""Meshy JSON-lines session, with an in-memory credential and resumable journal.

Use one session per journal. No task is submitted until an explicit ``submit``.
Legacy ``image`` uses image-to-3d/4K; ``images`` (1-4 workspace paths, primary
view first) uses multi-image-to-3d/2K. Optional ``settings`` override the
endpoint's defaults. Multi-image geometry supports standard or 2K, never 4K.
Every attempt has its own --output-dir; --journal defaults to its manifest.json.
The credential is prompted without echo, or read from MESHY_API_KEY only when
--key-env is explicitly passed: first from the process environment, then from
the git-ignored .env at the project root. Never put credentials in commands,
settings, journals or tracked files.
"""
import argparse
import base64
import getpass
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import warnings
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
SINGLE = 'image-to-3d'
MULTI = 'multi-image-to-3d'
DEFAULT_SETTINGS = {
    'model_type': 'standard', 'ai_model': 'meshy-7.1',
    'geometry_resolution': '4k', 'should_remesh': False,
    'should_texture': False, 'image_enhancement': False,
    'target_formats': ['glb', 'obj'], 'multi_view_thumbnails': True, 'auto_size': False,
}
MULTI_SETTINGS = {k: v for k, v in DEFAULT_SETTINGS.items() if k != 'model_type'}
MULTI_SETTINGS['geometry_resolution'] = '2k'


def emit(value):
    print(json.dumps(value, ensure_ascii=True), flush=True)


def workspace_path(value, root=ROOT):
    if not isinstance(value, (str, Path)) or not str(value):
        raise ValueError('Expected a workspace path')
    path = (root / value).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        raise ValueError('Path must stay inside the workspace') from None
    return path


def valid_name(name):
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', name):
        raise ValueError('Invalid asset name')
    return name


def checked_settings(settings, endpoint):
    """Small, explicit geometry workflow allowlist; no arbitrary API inputs."""
    allowed = DEFAULT_SETTINGS if endpoint == SINGLE else MULTI_SETTINGS
    if not isinstance(settings, dict) or set(settings) - set(allowed):
        raise ValueError('Unsupported settings; only documented session options are allowed')
    for key in ('should_remesh', 'should_texture', 'image_enhancement', 'multi_view_thumbnails', 'auto_size'):
        if key in settings and type(settings[key]) is not bool:
            raise ValueError('Boolean setting must be true or false')
    if settings.get('model_type', 'standard') != 'standard':
        raise ValueError('This session supports standard mesh generation only')
    model = settings.get('ai_model', 'meshy-7.1')
    if model not in ('meshy-6-lite', 'meshy-6', 'meshy-7.1', 'latest'):
        raise ValueError('Unsupported ai_model')
    resolution = settings.get('geometry_resolution', 'standard')
    choices = ('standard', '2k', '4k') if endpoint == SINGLE else ('standard', '2k')
    if resolution not in choices:
        raise ValueError('Multi-image geometry supports standard or 2k, not 4k'
                         if endpoint == MULTI else 'Unsupported geometry_resolution')
    if resolution in ('2k', '4k') and model not in ('meshy-7.1', 'latest'):
        raise ValueError('Ultra geometry requires meshy-7.1 or latest')
    formats = settings.get('target_formats', ['glb', 'obj'])
    if (not isinstance(formats, list) or not formats
            or any(ext not in ('glb', 'obj') for ext in formats)
            or len(formats) != len(set(formats))):
        raise ValueError('target_formats must be a nonempty list of glb and/or obj')
    return settings


class MeshySession:
    def __init__(self, key, output_dir, journal=None, *, root=ROOT):
        self.root = Path(root).resolve()
        self.out = workspace_path(output_dir, self.root)
        self.journal = workspace_path(journal or self.out / 'manifest.json', self.root)
        if self.journal == self.out or self.journal.suffix.lower() != '.json':
            raise ValueError('Journal must be a JSON file distinct from the output directory')
        self.key = key
        self.state = json.loads(self.journal.read_text('utf-8')) if self.journal.exists() else {
            'tasks': {}, 'settings': dict(DEFAULT_SETTINGS),
            'multi_image_settings': dict(MULTI_SETTINGS), 'estimated_credits_per_task': 25,
        }
        if not isinstance(self.state.get('tasks'), dict):
            raise ValueError('Invalid task journal')

    def save(self):
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.journal.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.state, indent=2, ensure_ascii=False), 'utf-8')
        for left in range(20, -1, -1):  # Windows refuses while another program (a scan, a reader) holds the journal
            try:
                return tmp.replace(self.journal)
            except PermissionError:
                if not left:
                    raise
                time.sleep(.25)

    def api(self, path, payload=None):
        # A POST is attempted exactly once. Never retry generation automatically.
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(
            'https://api.meshy.ai/openapi/v1/' + path, data=data,
            headers={'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=120) as res:
            return json.load(res), res.headers.get('Retry-After')

    def submit(self, cmd):
        if set(cmd) - {'op', 'name', 'image', 'images', 'settings'}:
            raise ValueError('Unsupported submit option')
        name = valid_name(cmd['name'])
        if name in self.state['tasks']:
            record = self.state['tasks'][name]
            emit({'skipped_existing': name, 'status': record['status'], 'id': record.get('id')})
            return
        if ('image' in cmd) == ('images' in cmd):
            raise ValueError('Provide exactly one of image or images')
        endpoint = MULTI if 'images' in cmd else SINGLE
        images = cmd['images'] if endpoint == MULTI else [cmd['image']]
        if not isinstance(images, list) or not 1 <= len(images) <= 4:
            raise ValueError('images must contain 1 to 4 workspace image paths')
        overrides = cmd.get('settings', {})
        checked_settings(overrides, endpoint)
        defaults = self.state.get('multi_image_settings', MULTI_SETTINGS) if endpoint == MULTI else self.state.get('settings', DEFAULT_SETTINGS)
        settings = checked_settings({**defaults, **overrides}, endpoint)
        references, data_urls = [], []
        for image in images:
            path = workspace_path(image, self.root)
            mime = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}.get(path.suffix.lower())
            if not mime:
                raise ValueError('Reference must be a PNG or JPEG file')
            raw = path.read_bytes()
            if not (raw.startswith(b'\x89PNG\r\n\x1a\n') if mime == 'image/png' else raw.startswith(b'\xff\xd8\xff')):
                raise ValueError('Reference content does not match its image extension')
            references.append({'path': str(path.relative_to(self.root)), 'sha256': hashlib.sha256(raw).hexdigest()})
            data_urls.append('data:' + mime + ';base64,' + base64.b64encode(raw).decode())
        payload = dict(settings)
        payload['image_urls' if endpoint == MULTI else 'image_url'] = data_urls if endpoint == MULTI else data_urls[0]
        record = {'endpoint': endpoint, 'references': references, 'settings': settings,
                  'status': 'SUBMITTING', 'submitted_at': time.time()}
        if endpoint == SINGLE:  # Keep the original manifest fields for existing readers.
            record.update({'reference': references[0]['path'], 'sha256': references[0]['sha256']})
        self.state['tasks'][name] = record
        self.save()  # Persist before POST: a crash must not silently submit twice.
        try:
            result, _ = self.api(endpoint, payload)
            task_id = result.get('result')
            if not isinstance(task_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', task_id):
                raise ValueError('Unexpected task identifier; inspect submission before retrying')
            record.update({'id': task_id, 'status': 'PENDING'})
            self.save()
            emit({'submitted': name, 'id': task_id, 'endpoint': endpoint})
        except urllib.error.HTTPError as exc:
            # 5xx/timeouts can happen after acceptance. Even rejected names are not
            # retried: another attempt needs a deliberate new name/journal.
            status = 'SUBMIT_REJECTED' if 400 <= exc.code < 500 and exc.code != 408 else 'SUBMISSION_UNKNOWN_DO_NOT_RETRY'
            record.update({'status': status, 'http_code': exc.code})
            self.save()
            raise
        except Exception:
            record['status'] = 'SUBMISSION_UNKNOWN_DO_NOT_RETRY'
            self.save()
            raise

    @staticmethod
    def task_path(record):
        endpoint = record.get('endpoint', SINGLE)  # Existing batch journals had no endpoint.
        if endpoint not in (SINGLE, MULTI):
            raise ValueError('Unsupported endpoint in journal')
        task_id = record['id']
        if not isinstance(task_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', task_id):
            raise ValueError('Invalid task identifier in journal')
        return endpoint + '/' + task_id

    def poll(self):
        for name, record in self.state['tasks'].items():
            if 'id' not in record or record['status'] in ('SUCCEEDED', 'FAILED', 'CANCELED'):
                emit({'name': name, 'status': record['status']})
                continue
            if time.time() < record.get('next_poll_at', 0):
                emit({'name': name, 'status': record['status'], 'deferred': True})
                continue
            data, retry = self.api(self.task_path(record))
            record.update({k: data[k] for k in ('status', 'progress', 'consumed_credits', 'task_error') if k in data})
            record['next_poll_at'] = time.time() + max(15, int(retry or 15))
            if data['status'] == 'SUCCEEDED':
                record['artifacts_available'] = list(data.get('model_urls', {}))
            self.save()
            emit({'name': name, **{k: record[k] for k in ('status', 'progress', 'consumed_credits', 'task_error') if k in record}})
            time.sleep(.15)

    def download(self, cmd):
        name = valid_name(cmd['name'])
        record = self.state['tasks'][name]
        data, _ = self.api(self.task_path(record))
        if data['status'] != 'SUCCEEDED':
            emit({'name': name, 'not_ready': data['status']})
            return
        folder = workspace_path(self.out / name, self.root)
        folder.mkdir(parents=True, exist_ok=True)
        urls = {('model.' + ext): url for ext, url in data.get('model_urls', {}).items() if url and ext in ('glb', 'obj')}
        if data.get('thumbnail_url'):
            urls['preview.png'] = data['thumbnail_url']
        for side, url in data.get('thumbnail_urls', {}).items():
            if side in ('front', 'back', 'left', 'right') and url:
                urls['preview-' + side + '.png'] = url
        files, errors = [], []
        for filename, url in urls.items():
            dest = workspace_path(folder / filename, self.root)
            if not dest.exists():
                # Downloads are GETs without API credentials; their retries are safe.
                parsed = urllib.parse.urlparse(url)
                if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
                    raise ValueError('Invalid artifact URL')
                part = dest.with_suffix(dest.suffix + '.part')
                args = ['curl.exe', '--http1.1', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https',
                        '--silent', '--show-error', '--retry', '3', '--retry-all-errors', '--connect-timeout', '20',
                        '--max-time', '180', '--output', str(part), url]
                result = subprocess.run(args, capture_output=True, text=True)
                if result.returncode:
                    errors.append({'file': filename, 'host': parsed.hostname, 'curl_code': result.returncode,
                                   'detail': result.stderr.replace(url, '[asset-url]')[:400]})
                    continue
                part.replace(dest)
            files.append({'path': str(dest.relative_to(self.root)), 'bytes': dest.stat().st_size})
        record.update({'status': 'SUCCEEDED', 'files': files, 'download_errors': errors,
                       'consumed_credits': data.get('consumed_credits')})
        self.save()
        emit({'downloaded': name, 'file_count': len(files), 'errors': errors})


def read_dotenv_key(name):
    """Value of NAME from ROOT/.env (KEY=VALUE lines, optional quotes); empty if absent."""
    env_file = ROOT / '.env'
    if not env_file.is_file():
        return ''
    for line in env_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        if key.strip().removeprefix('export ').strip() == name:
            return value.strip().strip('"').strip("'")
    return ''


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, help='workspace output directory, one per attempt')
    parser.add_argument('--journal', help='Workspace JSON journal; defaults to output-dir/manifest.json')
    parser.add_argument('--download-only', action='store_true')
    parser.add_argument('--key-env', action='store_true', help='Read MESHY_API_KEY from the environment or the project .env instead of prompting')
    args = parser.parse_args(argv)
    # Validate paths before requesting a credential.
    output = workspace_path(args.output_dir)
    journal = workspace_path(args.journal) if args.journal else output / 'manifest.json'
    emit({'ready': 'credential_env' if args.key_env else 'credential_stdin'})
    if args.key_env:
        # Keep it only in this Python process; curl downloads need no credential.
        key = os.environ.pop('MESHY_API_KEY', '').strip() or read_dotenv_key('MESHY_API_KEY')
    else:
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            try:
                key = getpass.getpass('Meshy credential (hidden): ').strip()
            except getpass.GetPassWarning:
                raise SystemExit('No hidden credential input available; use an interactive terminal or --key-env') from None
    if not key:
        raise SystemExit('No credential provided')
    session = MeshySession(key, output, journal)
    emit({'ready': 'commands'})
    for line in sys.stdin:
        try:
            cmd = json.loads(line)
            if not isinstance(cmd, dict):
                raise ValueError('Expected a JSON command object')
            op = cmd['op']
            allowed = {'submit': {'op', 'name', 'image', 'images', 'settings'},
                       'download': {'op', 'name'}, 'balance': {'op'}, 'poll': {'op'}, 'quit': {'op'}}
            if op not in allowed or set(cmd) - allowed[op]:
                raise ValueError('Unknown operation or unsupported command option')
            if op == 'balance':
                result, _ = session.api('balance')
                session.state['last_balance'] = result
                session.save()
                emit(result)
            elif op == 'submit':
                if args.download_only:
                    raise ValueError('This session permits downloads only; generation is disabled')
                session.submit(cmd)
            elif op == 'poll':
                session.poll()
            elif op == 'download':
                session.download(cmd)
            elif op == 'quit':
                break
        except urllib.error.HTTPError as exc:
            msg = exc.read().decode('utf-8', errors='replace').replace(key, '[REDACTED]')
            emit({'error': 'HTTP', 'code': exc.code, 'detail': msg[:1200]})
        except Exception as exc:
            emit({'error': type(exc).__name__, 'detail': str(exc).replace(key, '[REDACTED]')[:500]})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
