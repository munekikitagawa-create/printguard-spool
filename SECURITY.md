# Security and recovery

## Trust boundary

Run under an unprivileged account. Use a protected directory on a reliable local filesystem for the SQLite ledger. Keep all controllers for a logical stream on the same ledger. Do not use a network share, a synchronized folder, or a location another user can replace. Protect the database and its journals as application state.

Supply only trusted, flattened PDFs and a printer chosen from a local allowlist managed by the application. The live adapter opens the specified queue, which may initiate a network connection. Do not expose printer selection, document submission or the internal worker protocol to untrusted callers. There is no HTTP server, telemetry or remote administration interface.

The worker is a subprocess with the caller's privileges. Python isolated mode reduces accidental imports. It provides no OS sandbox. Native renderers, spoolers and printer drivers remain in the trust boundary. Size checks cannot bound every resource a PDF decoder consumes. Keep dependencies, Windows and drivers patched. Avoid simultaneous PDFium calls from other libraries when calling in-process preflight.

## Data handling

The controller passes document bytes and target settings through pipes. The ledger stores SHA-256 digests of opaque job IDs and requests plus the grant state. Hashes allow correlation and guessing of predictable values. Use random IDs and restrict access. The library has no automatic ledger cleanup. OS spool files, print history, memory dumps, device logs and backups are outside its control.

## Uncertain outcomes

1. Pause submissions for the affected logical copy. Keep the original ID and ledger.
2. Inspect the stored state, queue, device history and physical output. An empty queue alone cannot prove failure.
3. Check for any other active controller or surviving worker. If the ledger is missing, corrupt or restored from an old backup, pause the stream and reconcile all affected jobs.
4. Only an authorized operator should approve a new ID for a deliberate replacement copy. Record the reason in the calling application. Never clear an unknown row just to unblock a retry.

## Reporting

Send a minimal synthetic reproduction privately to the maintainer through an available private channel. If no private channel is available, request one without publishing sensitive details. Exclude documents, ledgers, printer identifiers, environment dumps and personal data from public reports. The current alpha is the development line.
