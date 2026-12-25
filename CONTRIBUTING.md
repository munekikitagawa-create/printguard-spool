# Contributing

Start with the simulation in the [README](README.md). Use Python 3.11 or newer in a virtual environment.

```sh
python -m pip install -e ".[test]"
python -m ruff check .
python -m ruff format --check .
python -I -B -W error -m unittest discover -s tests -v
python -I -B examples/demo.py
```

Keep all automated tests offline after dependency installation. Use generated pages, temporary directories, fake device APIs and subprocess peers. Never use a default or physical printer in tests. For retry changes, show a failure before the grant, a failure after it, and a replay after reopening the database. Include the expected outcome and grant count.

Review the reservation and acknowledgement separately. Every grant requires a successful durable reservation. An interrupted acknowledgement must block automatic resubmission. Keep simulation and live ID namespaces separate.

## Local release checks

Run the checks above, then build from a clean checkout with `python -m pip install build` and `python -m build`. Inspect both archives for unexpected files, private identifiers, generated PDFs, databases, bytecode and vendored dependencies. Install the wheel in a second clean environment and run the tests outside the source tree. Keep release artifacts outside the repository. Do not include printer settings or real output in reports.

For hardware qualification, a maintainer with explicit device approval should use a dedicated test queue, a synthetic page, and a known page size. Check margins, orientation, copies, queue status, and physical output. Record the driver version and limitations after redacting identifiers. Keep physical tests separate from all automated checks.

Please describe your change and test results. Submit only original work or material you have permission to contribute under the MIT license.
