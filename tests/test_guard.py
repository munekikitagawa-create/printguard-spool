import io
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pypdfium2 as pdfium
import pypdfium2.raw as raw

from printguard_spool import Outcome, Paper, PreflightError, PrintGuard, preflight
from printguard_spool._ledger import Ledger
from printguard_spool._worker import run

SHEET = Paper(200, 200, 200, 10, 10, 10, 10)
FAKE = Path(__file__).with_name("fault_child.py")


def document(pages=1, blank=False, edge=False):
    out = io.BytesIO()
    with pdfium.PdfDocument.new() as doc:
        for _ in range(pages):
            page = doc.new_page(72, 72)
            if not blank:
                box = raw.FPDFPageObj_CreateNewRect(0 if edge else 10, 10, 40, 40)
                raw.FPDFPageObj_SetFillColor(box, 255, 0, 0, 255)
                raw.FPDFPath_SetDrawMode(box, raw.FPDF_FILLMODE_WINDING, 0)
                raw.FPDFPage_InsertObject(page, box)
                page.gen_content()
            page.close()
        doc.save(out)
    return out.getvalue()


def peer(mode):
    return subprocess.Popen(
        [sys.executable, "-I", "-B", str(FAKE), mode],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )


class PaperTests(unittest.TestCase):
    def test_render(self):
        image = preflight(document(), SHEET)
        self.assertEqual((image.width, image.height), (180, 180))
        offset = 80 * image.stride + 80 * 3
        self.assertEqual(image.data[offset : offset + 3], bytes([0, 0, 255]))

    def test_padding_and_edges(self):
        from types import SimpleNamespace

        from printguard_spool._paper import _crop

        paper = Paper(7, 7, 100, 1, 1, 1, 1)
        for x, y in [(1, 1), (5, 5), (0, 1), (6, 5), (2, 0), (2, 6)]:
            buf = bytearray((b"\xff" * 21 + b"\x00" * 3) * 7)
            buf[24 * y + x * 3] = 0
            bitmap = SimpleNamespace(width=7, height=7, stride=24, buffer=buf)
            with self.subTest(x=x, y=y):
                if 1 <= x <= 5 and 1 <= y <= 5:
                    cropped = _crop(bitmap, paper)
                    self.assertEqual((cropped.stride, len(cropped.data)), (16, 80))
                    self.assertEqual(cropped.data[(y - 1) * 16 + (x - 1) * 3], 0)
                else:
                    with self.assertRaisesRegex(PreflightError, "overflow"):
                        _crop(bitmap, paper)

    def test_rejected(self):
        for sample, code in [
            (document(2), "pages"),
            (document(blank=True), "blank"),
            (document(edge=True), "overflow"),
            (b"bad", "input"),
            (b"%PDF-bad", "decode"),
        ]:
            with self.subTest(code=code), self.assertRaisesRegex(PreflightError, code):
                preflight(sample, SHEET)

    def test_bad_geometry(self):
        for args in [
            (0, 200, 100),
            (200, 200, 10),
            (200, 200, 200, 100, 0, 100),
            (5000, 5000, 300),
            (200, 200, 200, -1),
            (200, 200, 300.0),
        ]:
            with self.subTest(args=args), self.assertRaises(PreflightError):
                Paper(*args)
        with self.assertRaisesRegex(PreflightError, "size"):
            preflight(document(), Paper(204, 200, 200))

    def test_oversize_input(self):
        with self.assertRaisesRegex(PreflightError, "input"):
            preflight(b"%PDF-" + bytes(16 * 1024 * 1024), SHEET)

    def test_child_requires_grant(self):
        from contextlib import nullcontext
        from unittest.mock import Mock

        pdf = document()
        data = f'{{"length":{len(pdf)}}}\n'.encode() + pdf
        for command in (b"", b"N", b"G"):
            send = Mock()
            sink = io.BytesIO()
            with patch(
                "printguard_spool._worker._target", return_value=nullcontext((SHEET, send))
            ):
                run(io.BytesIO(data + command), sink)
            self.assertEqual(send.call_count, int(command == b"G"))
            self.assertEqual(
                sink.getvalue(), b"READY\n" + (b"ACCEPTED\n" if command == b"G" else b"")
            )


class GuardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "sample #1.db"
        self.guard = PrintGuard(self.path, create=True)
        self.pdf = document()

    def fake(self, *modes):
        it = iter(modes)
        return patch("printguard_spool._session._launch", side_effect=lambda: peer(next(it)))

    def test_simulation_restart(self):
        a = self.guard.simulate("sample", self.pdf, paper=SHEET)
        self.assertEqual(a.outcome, Outcome.QUEUED)
        again = PrintGuard(self.path)
        self.assertIsNone(again.status("sample"))
        b = again.simulate("sample", self.pdf, paper=SHEET)
        self.assertEqual(
            (b.outcome, b.previous, b.attempts), (Outcome.DUPLICATE, Outcome.QUEUED, 0)
        )
        self.assertEqual(
            again.simulate("sample", self.pdf + b" ", paper=SHEET).outcome, Outcome.CONFLICT
        )
        self.assertEqual(
            again.simulate("sample", self.pdf, paper=Paper(200, 200, 200)).outcome,
            Outcome.CONFLICT,
        )

    def test_rejection_leaves_id_available(self):
        r = self.guard.simulate("empty", document(blank=True), paper=SHEET)
        self.assertEqual((r.outcome, r.reason, r.attempts), (Outcome.REJECTED, "blank", 1))
        self.assertIsNone(self.guard.status("empty", simulated=True))

    def test_pre_grant_restart(self):
        with self.fake("exit", "ok") as launches:
            r = self.guard.simulate("job", self.pdf, paper=SHEET)
        self.assertEqual((r.outcome, r.attempts, launches.call_count), (Outcome.QUEUED, 2, 2))

    def test_launch_unavailable(self):
        with patch("printguard_spool._session._launch", side_effect=OSError):
            r = self.guard.simulate("job", self.pdf, paper=SHEET)
        self.assertEqual((r.outcome, r.attempts), (Outcome.UNAVAILABLE, 2))
        self.assertIsNone(self.guard.status("job", simulated=True))

    def test_blocked_pipe(self):
        short = PrintGuard(self.path, prepare_timeout=0.4, max_attempts=1)
        with self.fake("blocked"):
            r = short.simulate("job", b"%PDF-" + bytes(2_000_000), paper=SHEET)
        self.assertEqual(r.outcome, Outcome.UNAVAILABLE)
        self.assertIsNone(short.status("job", simulated=True))

    def test_misordered_messages(self):
        with self.fake("protocol"):
            r = self.guard.simulate("job", self.pdf, paper=SHEET)
        self.assertEqual((r.outcome, r.reason), (Outcome.REJECTED, "protocol"))

    def test_no_retry_after_grant(self):
        for mode in ("lost", "stall"):
            with self.subTest(mode=mode), self.fake(mode) as launches:
                guard = PrintGuard(self.path, send_timeout=0.3)
                r = guard.simulate(mode, self.pdf, paper=SHEET)
                self.assertEqual((r.outcome, launches.call_count), (Outcome.UNKNOWN, 1))
                replay = PrintGuard(self.path).simulate(mode, self.pdf, paper=SHEET)
                self.assertEqual(
                    (replay.outcome, replay.previous), (Outcome.DUPLICATE, Outcome.UNKNOWN)
                )
                self.assertEqual(launches.call_count, 1)

    def test_ack_write_failure(self):
        with (
            self.fake("ok"),
            patch.object(Ledger, "acknowledge", side_effect=sqlite3.OperationalError),
        ):
            result = self.guard.simulate("job", self.pdf, paper=SHEET)
        self.assertEqual(result.outcome, Outcome.UNKNOWN)
        self.assertEqual(PrintGuard(self.path).status("job", simulated=True), Outcome.UNKNOWN)

    def test_commit_before_grant(self):
        class Interrupted(Exception):
            pass

        with (
            self.fake("ok"),
            patch("printguard_spool._session.Session.grant", side_effect=Interrupted),
            self.assertRaises(Interrupted),
        ):
            self.guard.simulate("job", self.pdf, paper=SHEET)
        self.assertEqual(PrintGuard(self.path).status("job", simulated=True), Outcome.UNKNOWN)

    def test_error_before_commit(self):
        with (
            self.fake("ok"),
            patch.object(Ledger, "reserve", side_effect=sqlite3.OperationalError),
            patch("printguard_spool._session.Session.grant") as send,
            self.assertRaises(sqlite3.Error),
        ):
            self.guard.simulate("job", self.pdf, paper=SHEET)
        send.assert_not_called()

    def test_concurrent_ledger(self):
        # Force all four callers to pass the initial check before any can reserve.
        barrier = threading.Barrier(4, timeout=20)
        reserve = Ledger.reserve

        def together(db, key, digest):
            barrier.wait()
            return reserve(db, key, digest)

        def submit(_):
            return PrintGuard(self.path).simulate("job", self.pdf, paper=SHEET).outcome

        with (
            self.fake("ok", "ok", "ok", "ok"),
            patch.object(Ledger, "reserve", together),
            ThreadPoolExecutor(4) as pool,
        ):
            states = list(pool.map(submit, range(4)))
        self.assertCountEqual(states, [Outcome.QUEUED] + [Outcome.DUPLICATE] * 3)

    def test_no_cleartext(self):
        with self.fake("ok"):
            self.guard.simulate("unique-demo-job", self.pdf, paper=SHEET)
        for needle in (b"unique-demo-job", b"%PDF-", b"/MediaBox"):
            self.assertNotIn(needle, self.path.read_bytes())

    def test_abrupt_controller_exit(self):
        # A fresh interpreter commits a simulated grant, then exits without unwinding.
        controller = """
import os, sys
from unittest.mock import patch
from printguard_spool import PrintGuard, Paper
from printguard_spool._session import Session
with patch.object(Session, 'grant', side_effect=lambda: os._exit(37)):
    PrintGuard(sys.argv[1]).simulate('abrupt',sys.stdin.buffer.read(),paper=Paper(200,200,200))
"""
        proc = subprocess.run(
            [sys.executable, "-I", "-B", "-c", controller, str(self.path)],
            input=self.pdf,
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 37)
        result = PrintGuard(self.path).simulate("abrupt", self.pdf, paper=Paper(200, 200, 200))
        self.assertEqual(
            (result.outcome, result.previous, result.attempts),
            (Outcome.DUPLICATE, Outcome.UNKNOWN, 0),
        )

    def test_parallel_processes(self):
        code = """
import sys
from printguard_spool import PrintGuard, Paper
g = PrintGuard(sys.argv[1])
print(g.simulate('race',sys.stdin.buffer.read(),paper=Paper(200,200,200)).outcome)
"""

        def run_one(_):
            return subprocess.check_output(
                [sys.executable, "-I", "-B", "-c", code, str(self.path)],
                input=self.pdf,
                timeout=30,
            ).strip()

        with ThreadPoolExecutor(3) as pool:
            self.assertCountEqual(
                pool.map(run_one, range(3)), [b"queued", b"duplicate", b"duplicate"]
            )

    def test_live_protocol_with_standin(self):
        with self.fake("ok") as launches:
            a = self.guard.submit("id", self.pdf, printer="Example A")
            b = self.guard.submit("id", self.pdf, printer="Example B")
        self.assertEqual(
            (a.outcome, b.outcome, launches.call_count), (Outcome.QUEUED, Outcome.CONFLICT, 1)
        )
        self.assertIsNone(self.guard.status("id", simulated=True))
        self.assertNotIn(b"Example A", self.path.read_bytes())

    def test_explicit_creation(self):
        with self.assertRaises(FileExistsError):
            PrintGuard(self.path, create=True)
        with self.assertRaises(sqlite3.Error):
            PrintGuard(self.path.with_name("missing.db"))
        with self.assertRaises(ValueError):
            PrintGuard(":memory:", create=True)

    def test_arguments(self):
        for kwargs in (
            {"prepare_timeout": 0},
            {"send_timeout": float("nan")},
            {"max_attempts": 4},
        ):
            with self.assertRaises(ValueError):
                PrintGuard(self.path, **kwargs)
        with self.assertRaises(ValueError):
            self.guard.simulate("", self.pdf, paper=SHEET)
        with self.assertRaises(ValueError):
            self.guard.submit("sample", self.pdf, printer="")
