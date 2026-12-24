"""Actual AE preview on an inactive Windows desktop; file IPC, no user input.
prepare uses a NEW run directory. launch records exact child identity. All commands
verify PID, executable path and creation FILETIME before touching the run's hook.
Windows/Python stdlib only. Does not open games, modify AE install or save Packs.
"""
import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import math
import msvcrt
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def relative_file(root, rel):
    relpath = Path(rel)
    target = (root / relpath).resolve()
    if relpath.is_absolute() or ':' in str(rel) or not target.is_relative_to(root) or target == root:
        raise ValueError('asset/capture must stay under its root: ' + str(rel))
    return target


def prepare(config_path, run):
    config_path = Path(config_path).resolve()
    config = json.loads(config_path.read_text(encoding='utf-8'))
    for key in ('ae_exe', 'hook', 'asset_root'):
        config[key] = str((config_path.parent / config[key]).resolve())
    if not Path(config['ae_exe']).is_file() or not Path(config['hook']).is_file():
        raise ValueError('AE executable and compiled hook must exist')
    if not config.get('fragment') or not config.get('slots'):
        raise ValueError('explicit fragment and slots required')
    source = Path(config['asset_root'])
    model = relative_file(source, config['model'])
    if not config['model'].replace('\\', '/').startswith('variantmeshes/') or not model.is_file():
        raise ValueError('model must be an existing project-relative variantmeshes file')
    files = {}
    for rel in config['assets']:
        item = relative_file(source, rel)
        candidates = sorted(item.rglob('*')) if item.is_dir() else [item]
        for path in candidates:
            if path.is_file():
                resolved = path.resolve()
                if not resolved.is_relative_to(source):
                    raise ValueError('linked asset escapes asset_root: ' + str(path))
                files[path.relative_to(source).as_posix()] = path
    if config['model'].replace('\\', '/') not in files:
        raise ValueError('assets must explicitly include the configured model')
    if run.exists():
        raise ValueError('run already exists; use a new task-owned directory')
    run.mkdir(parents=True)
    project = run / 'project'
    project.mkdir()
    manifest = []
    for rel, source_file in sorted(files.items()):
        target = relative_file(project, rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_file, target)
        digest = sha(source_file)
        if digest != sha(target):
            raise ValueError('asset copy mismatch: ' + rel)
        manifest.append(dict(path=rel, sha256=digest, bytes=target.stat().st_size))
    project_config = dict(Name='Tripo port isolated preview', SourcePackPath=None, OutputPackPath=None,
        GameVersion='Warhammer3', EnablePackFileCorruptionDetection=False, PackFileVersion='PFH5',
        PackFileType='MOD', DependantFiles=[], IgnoredPaths=[], EmptyDirectories=[])
    write_json(project / 'aeproject.cn.json', project_config)
    subprocess.run(['git', 'init', '-q', str(project)], check=True)
    write_json(run / 'config.json', config)
    write_json(run / 'project_manifest.json', dict(project=str(project), source_pack=None, output_pack=None,
        model=config['model'], config_sha256=sha(config_path), hook_sha256=sha(config['hook']), files=manifest))
    print('Prepared', len(manifest), 'files in', project)


class STARTUPINFO(C.Structure):
    _fields_ = [('cb', W.DWORD), ('lpReserved', W.LPWSTR), ('lpDesktop', W.LPWSTR), ('lpTitle', W.LPWSTR),
        ('dwX', W.DWORD), ('dwY', W.DWORD), ('dwXSize', W.DWORD), ('dwYSize', W.DWORD),
        ('dwXCountChars', W.DWORD), ('dwYCountChars', W.DWORD), ('dwFillAttribute', W.DWORD),
        ('dwFlags', W.DWORD), ('wShowWindow', W.WORD), ('cbReserved2', W.WORD), ('lpReserved2', C.c_void_p),
        ('hStdInput', W.HANDLE), ('hStdOutput', W.HANDLE), ('hStdError', W.HANDLE)]


class PROCESS_INFORMATION(C.Structure):
    _fields_ = [('hProcess', W.HANDLE), ('hThread', W.HANDLE), ('dwProcessId', W.DWORD), ('dwThreadId', W.DWORD)]


def kernel_api():
    kernel = C.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes, kernel.OpenProcess.restype = [W.DWORD, W.BOOL, W.DWORD], W.HANDLE
    kernel.CloseHandle.argtypes = [W.HANDLE]
    kernel.GetProcessTimes.argtypes = [W.HANDLE] + [C.POINTER(W.FILETIME)] * 4
    kernel.GetExitCodeProcess.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
    kernel.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)]
    kernel.TerminateProcess.argtypes = [W.HANDLE, W.UINT]
    return kernel


def process_identity(kernel, handle):
    created, exited, cpu, user = W.FILETIME(), W.FILETIME(), W.FILETIME(), W.FILETIME()
    if not kernel.GetProcessTimes(handle, C.byref(created), C.byref(exited), C.byref(cpu), C.byref(user)):
        raise C.WinError(C.get_last_error())
    size, buffer = W.DWORD(32768), C.create_unicode_buffer(32768)
    if not kernel.QueryFullProcessImageNameW(handle, 0, buffer, C.byref(size)):
        raise C.WinError(C.get_last_error())
    code = W.DWORD()
    if not kernel.GetExitCodeProcess(handle, C.byref(code)):
        raise C.WinError(C.get_last_error())
    return dict(executable=str(Path(buffer.value).resolve()),
                created_filetime=(created.dwHighDateTime << 32) | created.dwLowDateTime, exit_code=code.value)


def owned_process(run, terminate=False):
    launch_info = json.loads((run / 'background_launch.json').read_text(encoding='utf-8'))
    kernel = kernel_api()
    handle = kernel.OpenProcess(0x1000 | (1 if terminate else 0), False, launch_info['pid'])
    if not handle:
        raise RuntimeError('Recorded AE child is no longer available; no other process was touched')
    try:
        identity = process_identity(kernel, handle)
        expected = launch_info['identity']
        if (identity['created_filetime'] != expected['created_filetime'] or
            os.path.normcase(identity['executable']) != os.path.normcase(expected['executable']) or
            identity['exit_code'] != 0x103):
            raise RuntimeError('Recorded AE process identity differs or has exited; no other process was touched')
        return kernel, handle
    except BaseException:
        kernel.CloseHandle(handle)
        raise


def load_config(run):
    return json.loads((run / 'config.json').read_text(encoding='utf-8'))


def launch(run, timeout=240):
    config = load_config(run)
    if (run / 'background_launch.json').exists():
        raise ValueError('this run was already launched; inspect/close it, prepare a new run to retry')
    project = run / 'project'
    project_config = json.loads((project / 'aeproject.cn.json').read_text(encoding='utf-8'))
    if project_config['SourcePackPath'] is not None or project_config['OutputPackPath'] is not None:
        raise ValueError('preview folder project must have null source/output Packs')
    manifest = json.loads((run / 'project_manifest.json').read_text(encoding='utf-8'))
    if sha(config['hook']) != manifest['hook_sha256']:
        raise ValueError('hook changed after prepare; use a new run')
    for item in manifest['files']:
        if sha(relative_file(project, item['path'])) != item['sha256']:
            raise ValueError('copied project asset changed: ' + item['path'])
    user, kernel = C.WinDLL('user32', use_last_error=True), kernel_api()
    user.CreateDesktopW.argtypes = [W.LPCWSTR, W.LPCWSTR, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p]
    user.CreateDesktopW.restype = W.HANDLE
    user.CloseDesktop.argtypes = [W.HANDLE]
    kernel.CreateProcessW.argtypes = [W.LPCWSTR, W.LPWSTR, C.c_void_p, C.c_void_p, W.BOOL, W.DWORD,
                                    C.c_void_p, W.LPCWSTR, C.POINTER(STARTUPINFO), C.POINTER(PROCESS_INFORMATION)]
    desktop_name = 'TripoAe_' + uuid.uuid4().hex
    desktop = user.CreateDesktopW(desktop_name, None, None, 0, 0x01ff, None)
    if not desktop:
        raise C.WinError(C.get_last_error())
    pi = PROCESS_INFORMATION()
    try:
        env = dict(os.environ)
        env.update(DOTNET_STARTUP_HOOKS=config['hook'], PORT_AE_PREVIEW_ROOT=str(run),
                   PORT_AE_PREVIEW_PROJECT=str(project),
                   PORT_AE_ALLOW_KNOWN_NOTICE='1' if config.get('allow_known_notice', False) else '0')
        block = C.create_unicode_buffer('\0'.join(f'{key}={value}' for key, value in sorted(env.items(), key=lambda item: item[0].upper())) + '\0\0')
        with (run / 'background_startup.log').open('wb') as log:
            output = msvcrt.get_osfhandle(log.fileno())
            os.set_handle_inheritable(output, True)
            si = STARTUPINFO()
            si.cb, si.lpDesktop, si.dwFlags, si.wShowWindow = C.sizeof(si), 'WinSta0\\' + desktop_name, 0x101, 1
            si.hStdOutput = si.hStdError = output
            command = C.create_unicode_buffer('"' + config['ae_exe'] + '"')
            if not kernel.CreateProcessW(config['ae_exe'], command, None, None, True, 0x400, block,
                                         str(Path(config['ae_exe']).parent), C.byref(si), C.byref(pi)):
                raise C.WinError(C.get_last_error())
        info = dict(pid=pi.dwProcessId, desktop=si.lpDesktop, identity=process_identity(kernel, pi.hProcess),
            hook=config['hook'], hook_sha256=sha(config['hook']), project=str(project),
            switch_desktop_called=False, input_sent=False)
        write_json(run / 'background_launch.json', info)
        print(json.dumps(info, ensure_ascii=False), flush=True)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                ready = json.loads((run / 'background_ready.json').read_text(encoding='utf-8'))
                if ready['pid'] == pi.dwProcessId:
                    print('Ready', flush=True)
                    return info
            except (FileNotFoundError, json.JSONDecodeError, PermissionError):
                pass
            if process_identity(kernel, pi.hProcess)['exit_code'] != 0x103:
                raise RuntimeError('AE child exited early; see background_startup.log')
            time.sleep(0.5)
        raise TimeoutError('AE did not report ready; inspect log, then close/stop this owned run before retrying')
    finally:
        if pi.hThread:
            kernel.CloseHandle(pi.hThread)
        if pi.hProcess:
            kernel.CloseHandle(pi.hProcess)
        user.CloseDesktop(desktop)


def send(run, action, timeout=100, **args):
    kernel, handle = owned_process(run)
    kernel.CloseHandle(handle)
    config = load_config(run)
    if action == 'scene':
        args = {
            **dict(model=config['model'], fragment=config['fragment'], slot=config['slots'][0]), **args}
    command = dict(args, action=action, id=str(uuid.uuid4()))
    with (run / 'command.lock').open('a+b') as lock:
        if lock.tell() == 0:
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            pending = run / ('command.' + command['id'] + '.json')
            write_json(pending, command)
            pending.replace(run / 'command.json')
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                try:
                    response = json.loads((run / 'response.json').read_text(encoding='utf-8'))
                except (FileNotFoundError, json.JSONDecodeError, PermissionError):
                    response = {}
                if response.get('id') == command['id']:
                    with (run / 'receipts.jsonl').open('a', encoding='utf-8') as log:
                        log.write(json.dumps(dict(command=command, response=response), ensure_ascii=False) + '\n')
                    if not response['ok']:
                        raise RuntimeError(json.dumps(response, ensure_ascii=False))
                    return response['result']
                time.sleep(0.1)
            raise TimeoutError('AE command timed out: ' + action + '; inspect this run log/windows')
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def wait_frames(run, start, frames=2, timeout=30):
    deadline, target = time.monotonic() + timeout, int(start) + frames
    while time.monotonic() < deadline:
        status = send(run, 'status')
        presented = status['presentedSequence']
        if int(status['renderSequence']) >= target and (presented is None or int(presented) >= target):
            return status
        time.sleep(0.05)
    raise TimeoutError('AE did not render/present a fresh frame')


def seek(run, seconds, follow=False):
    config = load_config(run)
    status = wait_frames(run, send(run, 'time', seconds=seconds)['renderSequence'])
    if follow:
        send(run, 'follow', bone=config['follow_bone'], height=config.get('camera_height', 1.0))
        status = wait_frames(run, status['renderSequence'])
    return status


def record(run, name, fps=10, slots=None, angles=(20,), follow=False):
    if not name or Path(name).name != name or name in ('.', '..') or ':' in name:
        raise ValueError('simple recording name required')
    if not math.isfinite(fps) or not 0 < fps <= 120:
        raise ValueError('fps must be in (0,120]')
    config = load_config(run)
    slots = slots or config['slots']
    folder = 'captures/' + name
    output = relative_file(run, folder)
    output.mkdir(parents=True, exist_ok=False)
    log = []
    try:
        for index, slot in enumerate(slots):
            status = send(run, 'scene' if index == 0 else 'slot', slot=slot)
            duration = float(status['maxTime'])
            if not math.isfinite(duration) or duration < 0:
                raise ValueError('invalid animation duration')
            count = max(2, int(math.ceil(duration * fps)) + 1)
            for yaw in angles:
                send(run, 'camera', yaw=yaw, pitch=-8, zoom=config.get('camera_zoom', 4.0),
                     lookAt=[0, config.get('camera_height', 1.0), 0])
                for frame in range(count):
                    position = min(duration, frame / fps)
                    current = seek(run, position, follow)
                    filename = f'{slot}_y{yaw:03d}_{frame:04d}.png'
                    capture = send(run, 'capture', name=filename, dir=folder)
                    log.append(dict(slot=slot, slot_index=current['slotIndex'], yaw=yaw, frame=frame,
                        requested=position, reported=current['time'], file=folder + '/' + filename,
                        sha256=sha(output / filename), render_sequence=current['renderSequence'],
                        presented_sequence=current['presentedSequence'], followed=follow,
                        animation=current['animationFile'], meta=current['metaData'],
                        size=[capture['PixelWidth'], capture['PixelHeight']], max_time=duration))
            print(slot, f'{duration:.2f}s', count, 'frames', status['animationFile'], flush=True)
    finally:
        write_json(run / (name + '_frames.json'), log)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config')
    p.add_argument('--run', required=True)
    p.add_argument('step', choices=['prepare', 'launch', 'cmd', 'record', 'stop'])
    p.add_argument('action', nargs='?')
    inputs = p.add_mutually_exclusive_group()
    inputs.add_argument('--args', default='{}')
    inputs.add_argument('--args-file')
    p.add_argument('--name')
    p.add_argument('--fps', type=float, default=10)
    p.add_argument('--slots')
    p.add_argument('--angles', default='20')
    p.add_argument('--follow', action='store_true')
    a = p.parse_args()
    run = Path(a.run).resolve()
    if a.step == 'prepare':
        if not a.config:
            p.error('prepare requires --config')
        prepare(a.config, run)
    elif a.step == 'launch':
        launch(run)
    elif a.step == 'cmd':
        if not a.action:
            p.error('cmd requires an action')
        args = json.loads(Path(a.args_file).read_text(encoding='utf-8') if a.args_file else a.args)
        print(json.dumps(send(run, a.action, **args), ensure_ascii=False, indent=2))
    elif a.step == 'stop':
        kernel, handle = owned_process(run, terminate=True)
        try:
            if not kernel.TerminateProcess(handle, 1):
                raise C.WinError(C.get_last_error())
            write_json(run / 'forced_stop.json', dict(owned_child_only=True, utc=time.time()))
        finally:
            kernel.CloseHandle(handle)
    else:
        record(run, a.name, a.fps, a.slots.split(',') if a.slots else None,
               tuple(int(x) for x in a.angles.split(',')), a.follow)


if __name__ == '__main__':
    sys.exit(main())
