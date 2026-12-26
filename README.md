# PrintGuard Spool

[![CI](https://github.com/munekikitagawa-create/printguard-spool/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/munekikitagawa-create/printguard-spool/actions/workflows/ci.yml)
[日本語](README.ja.md) · [Downloads](https://github.com/munekikitagawa-create/printguard-spool/releases) · [Roadmap](ROADMAP.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Changes](CHANGELOG.md)

**Python 3.11+ · Windows GDI · MIT · Alpha**

A printer can keep printing after its caller has timed out. PrintGuard Spool helps an application decide when it can retry a single-page PDF and when a human needs to check the queue. It runs the driver in a separate process and records permission to send on local disk.

**Safety contract** — At most one grant per stable job ID and intact ledger in each mode. A grant may produce zero pages. Drivers, spoolers, devices and operators can still produce extra copies. A successful acknowledgement only means that the driver accepted the job. Verify physical output separately.

## What happens if the worker stops?

| Last known event | What PrintGuard does | What the operator should do |
| --- | --- | --- |
| The worker stalled before it was ready | Retries preparation within the configured limit | Keep the original ID while investigating the failure. |
| The controller reserved the ID, then lost contact | Leaves the durable state as `unknown` and blocks another grant | Check the device, queue and physical output before authorizing a replacement. |
| The driver accepted the page and the controller stored the acknowledgement | Returns `queued`. Replaying the same request returns `duplicate` with `previous=queued`. | Check for a physical copy separately if needed. |

## Hardware check

On 2026-12-25 a Windows test used one Star SM-S210i and a synthetic single-page PDF at 203 DPI (384 × 1600 pixels). The driver acknowledged one submission. The queue later emptied. After reopening the same SQLite ledger, a replay returned `duplicate` with zero attempts. A test guard blocked any second worker launch and recorded zero launch requests. This check covers one configuration. It does not establish how the device behaves during a power loss or disconnection.

## Try it without a printer

With Python 3.11+ and uv, run this from the source directory containing `pyproject.toml`. The first run downloads dependencies. The simulation uses a generated PDF and a temporary ledger. It never opens a printer.

```sh
uvx --from . printguard-demo
```

After installation in an active virtual environment, run `printguard-demo` directly (0.1.0a2 onward). For 0.1.0a1, run `python -I -B examples/demo.py` after installation.

Without uv, use PowerShell from the source directory. On Linux use `python3` and `.venv/bin/` instead.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\printguard-demo
```

[Report a demo result](https://github.com/munekikitagawa-create/printguard-spool/issues/new?template=demo.yml) · [Printer compatibility](PRINTERS.md) · [Bugs and ideas](https://github.com/munekikitagawa-create/printguard-spool/issues/new?template=feedback.yml)

Reports are public. Omit identifying data, real documents, logs and device identifiers. Expected output follows.

```text
Simulation only. No printer access.
Initial submission queued attempts 1
Same ID after reopening duplicate previous queued
```

The second request reopens the same ledger. It stops before a second worker can start. Each new invocation starts with an empty ledger. To run the offline [lost acknowledgement tests](tests/test_guard.py), use `python -I -B -m unittest discover -s tests -k test_no_retry_after_grant` in the activated environment from the source root.

## Why the order matters

```mermaid
sequenceDiagram
    participant C as Controller
    participant L as Local SQLite
    participant W as Worker
    C->>W: Prepare one PDF page
    W-->>C: Ready
    C->>L: Reserve the job ID
    alt ID already reserved
        L-->>C: Duplicate or conflict
        C-->>W: Close without printing
    else Reservation committed as unknown
        L-->>C: Grant permitted
        C->>W: Send one page
        alt Acknowledgement recorded
            W-->>C: Driver accepted the job
            C->>L: Record queued
        else Contact lost
            Note over C,L: Keep unknown and block retries
        end
    end
```

Before the grant, a stalled or crashed worker can be replaced. The child waits for a separate byte before calling the output function. Only the controller can issue that byte. Once the reservation is committed, every failure leaves the job blocked, even if the parent died before it sent the byte. This favors a missed job over an automatic duplicate.

## Use the library

Choose a private, durable, local directory. Initialize a ledger **once** with `PrintGuard(path, create=True)`. This operation refuses to overwrite a file. Reopen with `PrintGuard(path)` on subsequent starts. A missing ledger causes an error. Do not automatically create a replacement.

```python
from pathlib import Path
from printguard_spool import Paper, PrintGuard

# Use a fresh path only for this standalone simulation.
guard = PrintGuard(Path("example-sim.db"), create=True)
paper = Paper(width=600, height=900, dpi=300, left=12, top=12, right=12, bottom=12)
pdf = Path("two-by-three-inches.pdf").read_bytes()
result = guard.simulate("example-001", pdf, paper=paper)
print(result.outcome, result.previous, result.reason)
```

`preflight(pdf, paper)` returns a Raster of the printable rectangle (top-down BGR with four-byte row alignment) in the current process. `simulate` uses the child process and its own ID namespace. It runs PDF checks, with no hardware inspection. A successful simulation does not block a subsequent live submission.

### Live output requires deliberate setup

**Experimental. The next call can print a physical page.** Install the Windows extra with `python -m pip install ".[windows]"`. Use a trusted local printer, a dedicated test queue and a disposable document before considering deployment. Initialize a private ledger separately. Configure the printer for one portrait copy at 100% scale. Never use untrusted queue names.

```python
def send_approved_job(ledger_path, stable_id, pdf_bytes, approved_printer):
    from printguard_spool import PrintGuard

    guard = PrintGuard(ledger_path)
    return guard.submit(stable_id, pdf_bytes, printer=approved_printer)
```

Persist a random, opaque ID once per intended physical copy. Keep the same PDF bytes, target and ID across attempts, including restarts. Timestamp changes in regenerated PDFs can produce a conflict. Different IDs can both print. Call `guard.status(stable_id)` to inspect a live grant, or pass `simulated=True` for simulations. It returns `queued`, `unknown` or `None` when no grant is recorded.

| Result outcome | Action |
| --- | --- |
| `queued` | Driver accepted the job, or simulation completed. Do not resubmit. |
| `unknown` | Stop. Check the queue, device and output before any human-authorized reprint. |
| `duplicate` | Existing grant for the same request. Check `previous`, especially if it is `unknown`. |
| `conflict` | ID already granted for other bytes or another target. Investigate the ID mapping. |
| `rejected` | No grant from this attempt. Check `reason`, settings and document. |
| `unavailable` | Preparation exhausted its attempts without a grant. Check the environment and retain the ID. |

Input errors can raise `ValueError` or `PreflightError`. Filesystem and database errors may propagate. Stop on exceptions and inspect the **same** ledger before proceeding. Another controller may have submitted concurrently. No automatic expiry or forced retry is provided.

## Limits and operating assumptions

- Default `prepare_timeout=15` seconds per attempt, `send_timeout=30` seconds after the grant, `max_attempts=2` (range 1–3). Timeouts exclude waiting in the local FIFO, startup, database operations and teardown. Only preparation failures such as a timeout, launch failure or unexpected EOF are retried.
- Calls on one instance wait in FIFO order. Multiple instances sharing one ledger arbitrate identical IDs through SQLite. Different IDs can run concurrently across instances. Applications must bound their own queue and avoid blocking a UI thread.
- Use trusted, flattened, standard-unit PDFs with one visible page, up to 16 MiB. Avoid forms, annotations, hidden layers and nonstandard user units. Size tolerance is one device pixel per axis. Empty pages, visible ink in margins and page-count mismatches are rejected. There is no automatic fit-to-page.
- Paper and margins use pixels. Square pixels, 72–1200 DPI, up to 20 million pixels and 32,767 pixels per side. The driver supplies physical paper and printable bounds for live output. A raster can consume considerably more memory than the input file.
- Native PDF rendering and driver calls run with the caller's permissions. Process isolation is for fault containment. See [SECURITY.md](SECURITY.md) for trust boundaries and recovery.
- Live hardware compatibility requires separate testing. The included suite uses synthetic PDFs, controlled process failures and simulated GDI functions.

## License

MIT. Dependencies are installed separately under their own licenses. See [LICENSE](LICENSE).
