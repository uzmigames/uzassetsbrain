"""Command lifetime ownership barrier shared with the native production writer."""
from contextlib import contextmanager
import contextvars
import ctypes
import functools
import os
from pathlib import Path
import subprocess
import sys


class OwnershipBlocked(RuntimeError):
    pass


_held = contextvars.ContextVar('production_ownership', default={})


def mutator(fn):
    """Guard external public APIs even when callers captured their imports early."""
    @functools.wraps(fn)
    def guarded(production, *args, **kwargs):
        api = sys.modules[type(production).__module__]
        return api.ownership()(fn)(production, *args, **kwargs)
    return guarded


def canonical(creature, root):
    root = Path(root).resolve()
    path = Path(creature)
    path = path if path.is_absolute() else root / path
    resolved = path.resolve()
    if not resolved.is_relative_to(root) or resolved == root:
        raise OwnershipBlocked('creature ownership path must be inside repository')
    for part in (path, *path.parents):
        if part == root:
            break
        if part.is_symlink() or (hasattr(part, 'is_junction') and part.is_junction()):
            raise OwnershipBlocked('ownership path cannot traverse a link or junction')
    lease = resolved / '.production-ownership.lock'
    if lease.is_symlink() or (lease.exists() and lease.stat().st_nlink != 1):
        raise OwnershipBlocked('ownership lease cannot be an alias')
    return resolved, lease


def require_legacy(creature):
    project = Path(creature) / 'Project'
    if project.is_symlink() or (hasattr(project, 'is_junction') and project.is_junction()):
        raise OwnershipBlocked('Project cannot be a link or junction')
    marker = project / 'production.writer.json'
    # Any marker, including malformed or interrupted records, reserves native ownership.
    try:
        marker.lstat()
    except FileNotFoundError:
        return
    except OSError as exc:
        raise OwnershipBlocked(f'cannot inspect ownership marker: {marker}') from exc
    else:
        raise OwnershipBlocked(f'native ownership marker exists: {marker}; legacy writes refused')


def _kernel():
    from ctypes import wintypes as w
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    for name, args, result in (
        ('CreateFileW', [w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE], w.HANDLE),
        ('CloseHandle', [w.HANDLE], w.BOOL),
        ('GetFileInformationByHandle', [w.HANDLE,w.LPVOID], w.BOOL),
        ('GetFinalPathNameByHandleW', [w.HANDLE,w.LPWSTR,w.DWORD,w.DWORD], w.DWORD),
        ('CreateJobObjectW', [w.LPVOID,w.LPCWSTR], w.HANDLE),
        ('SetInformationJobObject', [w.HANDLE,ctypes.c_int,w.LPVOID,w.DWORD], w.BOOL),
        ('AssignProcessToJobObject', [w.HANDLE,w.HANDLE], w.BOOL)):
        fn = getattr(k, name); fn.argtypes = args; fn.restype = result
    return k


@contextmanager
def lease(creature, root, exclusive=False, legacy=True):
    creature, path = canonical(creature, root)
    key = os.path.normcase(str(path))
    held = _held.get()
    if key in held:
        if exclusive and not held[key][0]:
            raise OwnershipBlocked('shared ownership lease cannot upgrade to exclusive')
        if legacy:
            require_legacy(creature)
        yield
        return
    if os.name == 'nt':
        k = _kernel()
        handle = k.CreateFileW(str(path), 0x80000000 | (0x40000000 if exclusive else 0),
                               0 if exclusive else 1, None, 4, 0x80 | 0x00200000, None)
        if handle == ctypes.c_void_p(-1).value:
            raise OwnershipBlocked(f'cannot acquire ownership lease: {ctypes.WinError(ctypes.get_last_error())}')
        close = lambda: k.CloseHandle(handle)
        try:
            from ctypes import wintypes as w
            class FileInfo(ctypes.Structure):
                _fields_ = [('attributes',w.DWORD),('created',w.FILETIME),('accessed',w.FILETIME),
                            ('written',w.FILETIME),('volume',w.DWORD),('size_hi',w.DWORD),
                            ('size_lo',w.DWORD),('links',w.DWORD),('index_hi',w.DWORD),('index_lo',w.DWORD)]
            info = FileInfo()
            name = ctypes.create_unicode_buffer(32768)
            length = k.GetFinalPathNameByHandleW(handle, name, len(name), 0)
            if not k.GetFileInformationByHandle(handle, ctypes.byref(info)) or not 0 < length < len(name):
                raise OwnershipBlocked('cannot verify opened ownership lease identity')
            final_name = name.value
            if final_name.startswith('\\\\?\\UNC\\'):
                final_name = '\\\\' + final_name[8:]
            elif final_name.startswith('\\\\?\\'):
                final_name = final_name[4:]
            if info.attributes & 0x400 or info.links != 1 or os.path.normcase(final_name) != key:
                raise OwnershipBlocked('opened ownership lease is an alias or reparse point')
        except BaseException:
            close()
            raise
    else:
        import fcntl
        handle = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(handle, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except OSError:
            os.close(handle)
            raise OwnershipBlocked('ownership lease busy') from None
        close = lambda: os.close(handle)
    token = _held.set({**held, key: (exclusive, handle)})
    try:
        if legacy:
            require_legacy(creature)
        yield
    finally:
        _held.reset(token)
        close()


class ProtectedPopen(subprocess.Popen):
    """Windows children enter a kill-on-close job before executing any user code."""
    def __init__(self, *args, **kwargs):
        self._ownership_job = None
        if os.name != 'nt':
            # A surviving child retains the ownership barrier on POSIX.
            kwargs['pass_fds'] = tuple(set(kwargs.get('pass_fds', ())) | {v[1] for v in _held.get().values()})
            super().__init__(*args, **kwargs)
            return
        from ctypes import wintypes as w
        class Basic(ctypes.Structure):
            _fields_ = [('per_process',ctypes.c_int64),('per_job',ctypes.c_int64),('flags',w.DWORD),
                        ('min_ws',ctypes.c_size_t),('max_ws',ctypes.c_size_t),('active',w.DWORD),
                        ('affinity',ctypes.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
        class Extended(ctypes.Structure):
            _fields_ = [('basic',Basic),('io',ctypes.c_uint64*6),('process_memory',ctypes.c_size_t),
                        ('job_memory',ctypes.c_size_t),('peak_process',ctypes.c_size_t),('peak_job',ctypes.c_size_t)]
        k = _kernel()
        job = k.CreateJobObjectW(None, None)
        if not job:
            raise ctypes.WinError(ctypes.get_last_error())
        info = Extended(); info.basic.flags = 0x2000
        try:
            if not k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
                raise ctypes.WinError(ctypes.get_last_error())
            kwargs['creationflags'] = kwargs.get('creationflags', 0) | 4
            super().__init__(*args, **kwargs)
            if not k.AssignProcessToJobObject(job, int(self._handle)):
                raise ctypes.WinError(ctypes.get_last_error())
            resume = ctypes.WinDLL('ntdll').NtResumeProcess
            resume.argtypes = [w.HANDLE]; resume.restype = ctypes.c_long
            if resume(int(self._handle)) < 0:
                raise OSError('cannot resume protected child')
            self._ownership_job = (k, job)
        except BaseException:
            if getattr(self, '_child_created', False):
                self.kill(); self.wait()
            k.CloseHandle(job)
            raise

    def close_job(self):
        if self._ownership_job:
            k, job = self._ownership_job
            self._ownership_job = None
            k.CloseHandle(job)

    def __exit__(self, *args):
        try:
            if args and args[0] is not None:
                self.close_job()
            return super().__exit__(*args)
        finally:
            self.close_job()


def run(*args, capture_output=False, timeout=None, check=False, input=None, **kwargs):
    if capture_output:
        if 'stdout' in kwargs or 'stderr' in kwargs:
            raise ValueError('capture_output conflicts with stdout/stderr')
        kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if input is not None:
        kwargs['stdin'] = subprocess.PIPE
    with ProtectedPopen(*args, **kwargs) as proc:
        try:
            stdout, stderr = proc.communicate(input, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            proc.kill()
            proc.close_job()
            exc.stdout, exc.stderr = proc.communicate()
            raise
        if check and proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, proc.args, stdout, stderr)
        return subprocess.CompletedProcess(proc.args, proc.returncode, stdout, stderr)
