# Changelog

## [0.1.0a2](https://github.com/munekikitagawa-create/printguard-spool/releases/tag/v0.1.0a2) — 2026-12-26

- Run the installed simulation with `printguard-demo`. Verify that replay takes zero attempts.
- Add a hardware evidence table, three feedback forms and a package index guide.

## [0.1.0a1](https://github.com/munekikitagawa-create/printguard-spool/releases/tag/v0.1.0a1) — 2026-12-25

- Single-page PDF checks for physical size, visible content and device margins.
- Per-job worker process, preparation retries and conservative recovery after a grant.
- Local SQLite grant ledger shared across restarts and controllers.
- Simulation with generated documents, fault injection tests and an experimental Windows GDI adapter.
- English and Japanese usage guides. No hardware certification.
- One Windows receipt-printer submission and a blocked replay after reopening the ledger.
- Automated checks for the installed wheel on Windows and Linux. See the [roadmap](ROADMAP.md) for planned work.
