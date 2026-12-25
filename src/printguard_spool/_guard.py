"""One durable decision per application-supplied logical job ID."""

import collections
import hashlib
import json
import math
import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from ._ledger import Ledger
from ._paper import Paper, validate_pdf
from ._session import Session


class Outcome(StrEnum):
    QUEUED = "queued"
    UNKNOWN = "unknown"
    DUPLICATE = "duplicate"
    CONFLICT = "conflict"
    REJECTED = "rejected"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class Result:
    outcome: Outcome
    attempts: int
    reason: str = ""
    previous: Outcome | None = None


def _key(job_id, simulated):
    if not isinstance(job_id, str) or not job_id.strip() or len(job_id) > 256:
        raise ValueError("expected a stable nonblank job ID of at most 256 characters")
    prefix = b"preview:" if simulated else b"live:"
    return hashlib.sha256(prefix + job_id.encode()).hexdigest()


class PrintGuard:
    """Queue requests in arrival order on this instance and persist grant decisions."""

    def __init__(
        self,
        ledger: str | Path,
        *,
        create: bool = False,
        prepare_timeout: float = 15,
        send_timeout: float = 30,
        max_attempts: int = 2,
    ):
        for seconds in (prepare_timeout, send_timeout):
            if not math.isfinite(seconds) or not 0 < seconds <= 600:
                raise ValueError("timeouts must be positive and at most 600 seconds")
        if type(max_attempts) is not int or not 1 <= max_attempts <= 3:
            raise ValueError("max_attempts must be 1, 2 or 3")
        self._db = Ledger(Path(ledger), create)
        self._prepare = prepare_timeout
        self._send = send_timeout
        self._attempts = max_attempts
        self._wait = threading.Condition()
        self._tickets = collections.deque()

    @contextmanager
    def _turn(self):
        ticket = object()
        with self._wait:
            self._tickets.append(ticket)
        try:
            with self._wait:
                self._wait.wait_for(lambda: self._tickets[0] is ticket)
            yield
        finally:
            with self._wait:
                self._tickets.remove(ticket)
                self._wait.notify_all()

    def status(self, job_id: str, *, simulated: bool = False) -> Outcome | None:
        """Return the stored grant state. None means no committed grant was found."""
        row = self._db.get(_key(job_id, simulated))
        return Outcome(row[1]) if row else None

    def simulate(self, job_id: str, pdf: bytes, *, paper: Paper) -> Result:
        """Use the real PDF checks and a no-op output in a separate ID namespace."""
        if not isinstance(paper, Paper):
            raise TypeError("paper is required")
        return self._run(job_id, pdf, {"paper": vars(paper)})

    def submit(self, job_id: str, pdf: bytes, *, printer: str) -> Result:
        """LIVE: submit to an explicit, trusted Windows printer."""
        if (
            not isinstance(printer, str)
            or not printer.strip()
            or len(printer) > 256
            or any(ord(c) < 32 for c in printer)
        ):
            raise ValueError("explicit printer name required")
        return self._run(job_id, pdf, {"printer": printer})

    def _existing(self, key, digest, attempt):
        row = self._db.get(key)
        if row is None:
            return None
        kind = Outcome.DUPLICATE if row[0] == digest else Outcome.CONFLICT
        return Result(kind, attempt, previous=Outcome(row[1]))

    def _run(self, job_id, pdf, device):
        key = _key(job_id, "paper" in device)
        validate_pdf(pdf)
        header = json.dumps({**device, "length": len(pdf)}, sort_keys=True).encode() + b"\n"
        fingerprint = hashlib.sha256(header)
        fingerprint.update(pdf)
        digest = fingerprint.hexdigest()
        with self._turn():
            prior = self._existing(key, digest, 0)
            if prior:
                return prior
            for attempt in range(1, self._attempts + 1):
                try:
                    worker = Session(header, pdf)
                except OSError:
                    continue
                try:
                    response = worker.read(self._prepare)
                    if not response:
                        continue
                    if response.startswith(b"REJECT "):
                        reason = response[7:].strip().decode("ascii", "replace")
                        return Result(Outcome.REJECTED, attempt, reason)
                    if response != b"READY\n":
                        return Result(Outcome.REJECTED, attempt, "protocol")
                    if not self._db.reserve(key, digest):
                        previous = self._existing(key, digest, attempt)
                        if previous is None:
                            raise sqlite3.DatabaseError("ledger changed during submission")
                        return previous
                    # From here, even losing the parent or a failed pipe write must
                    # leave a durable UNKNOWN. No code below can go back to retry.
                    worker.grant()
                    if worker.read(self._send) != b"ACCEPTED\n":
                        return Result(Outcome.UNKNOWN, attempt, "no_ack")
                    try:
                        self._db.acknowledge(key)
                    except sqlite3.Error:
                        return Result(Outcome.UNKNOWN, attempt, "ledger")
                    return Result(Outcome.QUEUED, attempt)
                finally:
                    worker.close()
            return Result(Outcome.UNAVAILABLE, self._attempts, "preparation")
