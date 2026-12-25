"""Single-use child process. All device interaction happens here."""

import json
import sys
from contextlib import contextmanager

from ._paper import MAX_BYTES, Paper, PreflightError, preflight


@contextmanager
def _target(request):
    if set(request) == {"paper", "length"}:
        yield Paper(**request["paper"]), lambda image: None
    elif set(request) == {"printer", "length"} and sys.platform == "win32":
        from ._windows import printer_context

        with printer_context(request["printer"]) as device:
            yield device
    else:
        raise PreflightError("platform")


def run(source, sink):
    def emit(message):
        sink.write(message + b"\n")
        sink.flush()

    ready = False
    try:
        request = json.loads(source.readline(4096))
        length = request["length"]
        if type(length) is not int or not 0 < length <= MAX_BYTES:
            raise PreflightError("input")
        data = source.read(length)
        if len(data) != length:
            raise PreflightError("input")
        with _target(request) as (paper, send):
            image = preflight(data, paper)
            ready = True
            emit(b"READY")
            if source.read(1) != b"G":
                return
            send(image)
            emit(b"ACCEPTED")
    except Exception as exc:
        if not ready:
            code = str(exc) if isinstance(exc, PreflightError) else "device"
            emit(b"REJECT " + code.encode("ascii"))


if __name__ == "__main__":
    run(sys.stdin.buffer, sys.stdout.buffer)
