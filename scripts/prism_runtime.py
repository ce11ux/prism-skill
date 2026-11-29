"""Own, close and verify native Prism workers without touching pre-existing instances."""
import ctypes
from ctypes import wintypes
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import tempfile
import time


def same_identity(expected, actual):
    return (int(expected['pid']) == int(actual['pid']) and
            str(expected['start_filetime']) == str(actual['start_filetime']) and
            os.path.normcase(expected['path']) == os.path.normcase(actual['path']))


def owned_record(state, expected_path):
    record = state.get('owned')
    if not record:
        return None
    if (int(record['pid']) in {int(p['pid']) for p in state.get('baseline', [])} or
            os.path.normcase(record['path']) != os.path.normcase(str(expected_path))):
        raise RuntimeError('Unsafe ownership record; refusing to close a pre-existing or different application')
    return record


class ProcessHandle:
    """Hold a specific kernel object so a recycled PID can never be terminated."""
    def __init__(self, record):
        self.record = record
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                        wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        self.kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)]*4
        self.kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = self.kernel.OpenProcess(0x100000 | 0x1000 | 0x0001, False, int(record['pid']))
        if not self.handle:
            if ctypes.get_last_error() == 87:  # Already exited.
                return
            raise ctypes.WinError(ctypes.get_last_error())
        if self.exited():
            return
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            length = wintypes.DWORD(len(buffer))
            if not self.kernel.QueryFullProcessImageNameW(self.handle, 0, buffer, ctypes.byref(length)):
                raise ctypes.WinError(ctypes.get_last_error())
            stamps = [wintypes.FILETIME() for _ in range(4)]
            if not self.kernel.GetProcessTimes(self.handle, *(ctypes.byref(t) for t in stamps)):
                raise ctypes.WinError(ctypes.get_last_error())
            start = (stamps[0].dwHighDateTime << 32) | stamps[0].dwLowDateTime
            actual = {'pid': record['pid'], 'path': buffer.value, 'start_filetime': str(start)}
            if not same_identity(record, actual):
                raise RuntimeError('Process identity changed; refusing to close this PID')
        except BaseException:
            self.close()
            raise

    def exited(self, seconds=0):
        return not self.handle or self.kernel.WaitForSingleObject(self.handle, int(seconds*1000)) == 0

    def terminate(self):
        if self.handle and not self.exited():
            if not self.kernel.TerminateProcess(self.handle, 1):
                raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


class NativeSession:
    def __init__(self, prism, script, backend, startup):
        self.prism, self.script, self.backend, self.startup = prism, script, backend, startup
        self.owner_path = script.with_suffix('.owner.json')
        self.report_path = script.with_suffix('.runtime.json')
        self.process = None
        self.lock = None
        self.journal_created = False
        self.launcher_log = None
        self.journal = Path(tempfile.gettempdir())/'codex-prism-native.active.json'

    def start(self):
        self.lock = open(Path(tempfile.gettempdir())/'codex-prism-native.lock', 'a+b')
        self.lock.seek(0); self.lock.write(b'1'); self.lock.flush(); self.lock.seek(0)
        try:
            msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            self.lock.close(); self.lock = None
            raise RuntimeError('Another Prism automation run is active; finish its cleanup before starting another')
        try:
            if self.journal.exists():
                raise RuntimeError('Previous Prism run has unfinished cleanup; inspect '+str(self.journal)+
                                   '. No new instance was started')
            if self.owner_path.exists() or self.report_path.exists():
                raise ValueError('Runtime record exists; use a fresh run directory')
            self.journal.write_text(json.dumps({'script': str(self.script), 'owner_record': str(self.owner_path),
                                               'backend': self.backend, 'supervisor_pid': os.getpid()}), encoding='utf-8')
            self.journal_created = True
            self.launcher_log = self.script.with_suffix('.launcher.log').open('w', encoding='utf-8')
            if self.backend == 'ole':
                helper = Path(__file__).with_name('prism_ole.ps1').read_text(encoding='utf-8')
                def literal(value):
                    return "'" + str(value).replace("'", "''") + "'"
                command = ('& {\n'+helper+'\n} -ScriptPath '+literal(self.script)+
                           ' -OwnerPath '+literal(self.owner_path)+' -ExpectedPrismPath '+literal(self.prism))
                self.process = subprocess.Popen(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
                                                startupinfo=self.startup, stdout=self.launcher_log, stderr=subprocess.STDOUT)
            else:
                self.process = subprocess.Popen([str(self.prism), '@'+str(self.script)], startupinfo=self.startup,
                                                stdout=self.launcher_log, stderr=subprocess.STDOUT)
                # This exact PID is the executable we just launched. No inferred descendants.
                # The helper below queries process identity, never window state.
                record = json.loads(subprocess.check_output([
                    'powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
                    '$taskProcess = Get-Process -Id '+str(self.process.pid)+' -ErrorAction SilentlyContinue; '
                    'if ($taskProcess) { @{pid=$taskProcess.Id;path=$taskProcess.Path;'
                    'start_filetime=[string]$taskProcess.StartTime.ToUniversalTime().ToFileTimeUtc()} | ConvertTo-Json -Compress }'
                ], startupinfo=self.startup, text=True, encoding='utf-8').strip() or 'null')
                self.owner_path.write_text(json.dumps({'baseline': [], 'owned': record,
                                                       'phase': 'cli', 'launcher_pid': self.process.pid}), encoding='utf-8')
            return self.process
        except BaseException:
            if self.process is None and self.journal_created and self.journal.exists():
                # No launcher was created; no native worker can belong to this run.
                try:
                    state = json.loads(self.journal.read_text(encoding='utf-8'))
                    if state.get('owner_record') == str(self.owner_path): self.journal.unlink()
                except (OSError, ValueError):
                    pass
            if self.process is None and self.launcher_log:
                self.launcher_log.close(); self.launcher_log = None
            self.unlock()
            raise

    def read_state(self):
        # The OLE helper can be publishing its final JSON while the supervisor
        # observes process exit. Retry short partial writes, not the native job.
        for attempt in range(3):
            try:
                return json.loads(self.owner_path.read_text(encoding='utf-8-sig'))
            except (OSError, ValueError):
                if attempt < 2: time.sleep(0.05)
        return {}

    def finish(self, success):
        report = {'backend': self.backend, 'status': 'cleanup_pending', 'forced': False,
                  'owner_record': str(self.owner_path), 'run_succeeded': success}
        native = None
        try:
            # Activation can finish just after a short timeout; obtain its ownership
            # record before stopping the launcher, otherwise the server could be orphaned.
            deadline = time.monotonic()+8
            state = self.read_state()
            while not state.get('owned') and self.process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.1); state = self.read_state()
            record = owned_record(state, self.prism)
            if record:
                native = ProcessHandle(record)
                report['owned'] = record
                # Successful OLE runs call Quit and release the COM object in finally.
                if not native.exited(5 if success else 0.5):
                    native.terminate()
                    report['forced'] = True
                if not native.exited(3):
                    raise RuntimeError('Owned native Prism instance did not exit')
                report['native_exited'] = True
            elif self.backend == 'ole':
                raise RuntimeError('Native ownership unconfirmed; no Prism instance was force-closed. Inspect owner record')
            else:
                # A CLI launcher may exit after forwarding to an existing instance.
                # Never close that receiving instance or infer ownership from its name.
                report['native_exited'] = self.process.poll() is not None
                report['forwarding'] = 'No native PID retained; existing receivers were preserved'
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.terminate()  # Our launcher only, never all Prism processes.
                self.process.wait(timeout=3)
            report['status'] = 'clean'
            report['launcher_exit_code'] = self.process.returncode
            if self.backend == 'cli' and not record:
                report['native_exited'] = self.process.poll() is not None
            if success and report['launcher_exit_code'] != 0 and not report['forced']:
                raise RuntimeError('Native launcher failed after the completion marker')
            self.journal.unlink()
        except BaseException as error:
            report.update(status='cleanup_failed', error=str(error))
            raise
        finally:
            if native: native.close()
            if self.process.poll() is None:
                # Even when native ownership is uncertain, our own launcher is known.
                try:
                    self.process.terminate(); self.process.wait(timeout=3)
                except (OSError, subprocess.TimeoutExpired) as error:
                    report['launcher_cleanup_error'] = str(error)
            if self.launcher_log:
                self.launcher_log.close(); self.launcher_log = None
            self.report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
            self.unlock()
        return report

    def unlock(self):
        if self.lock:
            try:
                self.lock.seek(0); msvcrt.locking(self.lock.fileno(), msvcrt.LK_UNLCK, 1)
            finally:
                self.lock.close(); self.lock = None
