# PrintGuard Spool

**Alpha · Python 3.11+ · MIT**

When a PDF print request times out, a second attempt may print an extra copy. PrintGuard records a grant in a local SQLite ledger before letting a worker submit a page. A lost acknowledgement blocks automatic resubmission for the same ID. An operator may need to recover a missed job.

## Run the simulation

In an activated virtual environment with this package installed, run:

```sh
printguard-demo
```

The demo uses a synthetic one-page PDF and a temporary ledger. No printer or administrator rights are required. Look for `queued` on the first attempt and `duplicate previous queued` after reopening the ledger. Each invocation starts fresh.

## Before integrating

Use trusted single-page PDFs, a stable job ID and a protected, persistent local ledger. Simulation and live jobs use separate namespaces. The experimental Windows GDI adapter requires the `windows` extra. A driver acknowledgement does not guarantee physical output. Check the device and queue before replacing an uncertain job.

[Usage and limitations](https://github.com/munekikitagawa-create/printguard-spool#readme) · [日本語](https://github.com/munekikitagawa-create/printguard-spool/blob/main/README.ja.md) · [Hardware checks](https://github.com/munekikitagawa-create/printguard-spool/blob/main/PRINTERS.md) · [Feedback](https://github.com/munekikitagawa-create/printguard-spool/issues/new/choose) · [Security](https://github.com/munekikitagawa-create/printguard-spool/blob/main/SECURITY.md)
