"""Linux native-tool boundary: private namespaces and a bounded process group."""
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import tomllib
from pipeline import cancellation


def run(cmd, cwd, timeout):
    cwd = Path(cwd).resolve()
    sandbox = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session',
               '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
               '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
               '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp']
    for path in ('/etc/fonts', '/etc/paperspecs', '/etc/texmf', '/etc/texlive', '/var/lib/texmf', '/var/cache/fontconfig'):
        if Path(path).exists():
            sandbox += ['--ro-bind', path, path]
    sandbox += ['--bind', str(cwd), str(cwd), '--chdir', str(cwd), '--']
    env = {'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'LANG': 'C.UTF-8',
           'openin_any': 'p', 'openout_any': 'p', 'shell_escape': 'f',
           'TEXMFVAR': '/tmp/texmf-var', 'TEXMFCONFIG': '/tmp/texmf-config'}
    limits = tomllib.loads((Path(__file__).resolve().parents[1] / "config.toml").read_text())["render"]
    command = ["prlimit", f"--fsize={limits['child_file_bytes']}",
               f"--as={limits['child_memory_bytes']}", f"--cpu={limits['child_cpu_seconds']}", "--"] + sandbox + cmd
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        proc = subprocess.Popen(command, cwd=cwd, stdout=stdout, stderr=stderr,
                                env=env, start_new_session=True)
        try:
            deadline = time.monotonic() + timeout
            while proc.poll() is None:
                cancellation.check()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(cmd, timeout)
                try:
                    proc.wait(timeout=min(0.2, remaining))
                except subprocess.TimeoutExpired:
                    pass
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        stdout.seek(0)
        stderr.seek(0)
        return subprocess.CompletedProcess(cmd, proc.returncode,
                stdout.read(limits["child_log_bytes"]).decode('utf-8', errors='replace'),
                stderr.read(limits["child_log_bytes"]).decode('utf-8', errors='replace'))
