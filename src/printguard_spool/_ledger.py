"""A grant survives caller termination. Entries never expire automatically."""

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


class Ledger:
    def __init__(self, path: Path, create: bool):
        if str(path) == ":memory:":
            raise ValueError("persistent file required")
        path = path.absolute()
        if create:
            # Only an explicit first-time operation may create a new ledger.
            with path.open("xb"):
                pass
        self.uri = path.as_uri() + "?mode=rw"
        with self._connect() as db:
            if create:
                db.execute("""CREATE TABLE grants(
                    id TEXT PRIMARY KEY, digest TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(state IN ('unknown','queued'))
                ) WITHOUT ROWID""")
            db.execute("SELECT id,digest,state FROM grants LIMIT 0")

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.uri, uri=True, timeout=2)) as db:
            db.execute("PRAGMA synchronous=FULL")
            with db:
                yield db

    def get(self, key):
        with self._connect() as db:
            return db.execute("SELECT digest,state FROM grants WHERE id=?", (key,)).fetchone()

    def reserve(self, key, digest):
        # The unique key arbitrates between processes. Commit BEFORE the grant byte.
        with self._connect() as db:
            inserted = db.execute(
                "INSERT INTO grants VALUES(?,?,'unknown') ON CONFLICT(id) DO NOTHING",
                (key, digest),
            ).rowcount
        return inserted == 1

    def acknowledge(self, key):
        with self._connect() as db:
            changed = db.execute("UPDATE grants SET state='queued' WHERE id=?", (key,)).rowcount
            if changed != 1:
                raise sqlite3.DatabaseError("missing grant")
