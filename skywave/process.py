"""Run external programs (or chains of them) safely on Windows and Linux."""

import collections
import subprocess
import sys
import threading
import time

IS_WINDOWS = sys.platform.startswith("win")
_CREATE_FLAGS = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0


class Pipeline:
    """Starts cmd1 | cmd2 | ... and hands each stdout line of the last program to on_line.

    If raw=True, the last program's stdout is left for the caller to read (audio streaming).
    """

    def __init__(self, commands, on_line=None, on_log=None, on_exit=None, raw=False):
        self.commands = commands
        self.on_line = on_line
        self.on_log = on_log
        self.on_exit = on_exit
        self.raw = raw
        self.procs = []
        self.log = collections.deque(maxlen=200)
        self._stopping = False

    def start(self):
        prev_out = None
        try:
            for i, cmd in enumerate(self.commands):
                p = subprocess.Popen(
                    cmd,
                    stdin=prev_out if prev_out is not None else subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=_CREATE_FLAGS,
                    bufsize=0,
                )
                if prev_out is not None:
                    prev_out.close()  # let the next program own the pipe
                prev_out = p.stdout
                self.procs.append(p)
                threading.Thread(target=self._read_stderr, args=(p, cmd[0]), daemon=True).start()
        except OSError as e:
            self.stop()
            raise RuntimeError(f"Could not start {cmd[0]}: {e}") from e
        if not self.raw:
            threading.Thread(target=self._read_stdout, daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()
        return self

    @property
    def stdout(self):
        return self.procs[-1].stdout if self.procs else None

    def running(self):
        return bool(self.procs) and all(p.poll() is None for p in self.procs)

    def _read_stderr(self, p, name):
        for raw in iter(p.stderr.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            if line:
                entry = f"[{name.split('/')[-1].split(chr(92))[-1]}] {line}"
                self.log.append(entry)
                if self.on_log:
                    self.on_log(entry)

    def _read_stdout(self):
        out = self.procs[-1].stdout
        for raw in iter(out.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line and self.on_line:
                try:
                    self.on_line(line)
                except Exception as e:  # never let a bad line kill the reader
                    self.log.append(f"[parser] {e!r} on line: {line[:200]}")

    def _watch(self):
        while not self._stopping:
            if any(p.poll() is not None for p in self.procs):
                break
            time.sleep(0.5)
        if not self._stopping:
            self.stop()
            if self.on_exit:
                self.on_exit(list(self.log)[-5:])

    def stop(self):
        self._stopping = True
        for p in self.procs:
            if p.poll() is None:
                try:
                    p.terminate()
                except OSError:
                    pass
        deadline = time.time() + 3
        for p in self.procs:
            try:
                p.wait(timeout=max(0.1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                p.kill()
        for p in self.procs:
            for s in (p.stdout, p.stderr):
                try:
                    s and s.close()
                except OSError:
                    pass
