"""Bound the driver's preparation and delivery phases separately."""

import queue
import subprocess
import sys
import threading
from contextlib import suppress


def _launch():
    return subprocess.Popen(
        [sys.executable, "-I", "-B", "-m", "printguard_spool._worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


class Session:
    """The I/O thread may block on a pipe. The controller can still stop the child."""

    def __init__(self, packet, pdf):
        self.messages = queue.Queue()
        self.command = queue.Queue()
        self.proc = _launch()
        self.thread = threading.Thread(target=self._exchange, args=(packet, pdf), daemon=True)
        try:
            self.thread.start()
        except BaseException:
            self.close()
            raise

    def _exchange(self, packet, pdf):
        try:
            with self.proc.stdin as writer, self.proc.stdout as reader:
                writer.write(packet)
                writer.write(pdf)
                writer.flush()
                first = reader.readline(64)
                self.messages.put(first)
                if first == b"READY\n" and self.command.get():
                    writer.write(b"G")
                    writer.flush()
                    self.messages.put(reader.readline(64))
        except (OSError, ValueError):
            pass
        finally:
            self.messages.put(b"")

    def read(self, seconds):
        try:
            return self.messages.get(timeout=seconds)
        except queue.Empty:
            return b""

    def grant(self):
        self.command.put(True)

    def close(self):
        self.command.put(False)
        # Let the worker release the DC after EndDoc. A stuck driver may never exit.
        if self.thread.ident is not None:
            self.thread.join(timeout=0.05)
            if not self.thread.is_alive():
                with suppress(subprocess.TimeoutExpired, OSError):
                    self.proc.wait(timeout=0.5)
        if self.proc.poll() is None:
            with suppress(OSError):
                self.proc.kill()
        with suppress(subprocess.TimeoutExpired, OSError):
            self.proc.wait(timeout=1)
        if self.thread.ident is not None:
            self.thread.join(timeout=0.5)
        else:
            self.proc.stdin.close()
            self.proc.stdout.close()
