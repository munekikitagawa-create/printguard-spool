# Roadmap

[English guide](README.md) · [日本語ガイド](README.ja.md) · [Open issues](https://github.com/munekikitagawa-create/printguard-spool/issues)

PrintGuard Spool protects a single logical print request when the application loses contact with the driver. A timeout after a grant must never trigger a second automatic submission. Every change below must preserve that rule.

## Available in 0.1.0a1

- Render a single PDF page, check paper dimensions and reject visible marks outside the printable area.
- Reopen a local SQLite ledger after a restart and detect duplicate and conflicting submissions.
- Reproduce a lost acknowledgement or a worker crash in tests without printer access.
- Use the experimental Windows GDI adapter with a caller-selected printer.

## Next work

| Priority | Deliverable | How to verify |
| --- | --- | --- |
| 1 | [Recovery walkthrough for an unknown outcome](https://github.com/munekikitagawa-create/printguard-spool/issues/3) | Reopen the original ledger, show the previous state and confirm zero new worker launches. |
| 2 | [Printable-area preview](https://github.com/munekikitagawa-create/printguard-spool/issues/1) | Use a synthetic asymmetric page and check orientation, padding, color and clipping without a printer. |
| 3 | [Read-only queue diagnostics](https://github.com/munekikitagawa-create/printguard-spool/issues/2) | Explain rejected settings with fake device data and prove that no job is opened or reserved. |

These are proposals. Their scope and order may change as users report integration problems.

## Before considering a stable release

- Record repeatable tests on more than one device and driver combination. Distinguish driver acknowledgement from an operator's observation of the paper.
- Test interruption and recovery in a dedicated environment. Preserve evidence of how many submissions the driver saw.
- Review the implications of changes to job identity, storage format and recovery for existing ledgers. Document a migration plan before changing them.

## How to help

Try the [offline demo](examples/demo.py) first. When reporting a result, include the package version, operating system, Python version, expected behavior and observed outcome. For a device test, describe the model and driver version only if it is safe to share. Omit job IDs, addresses, queue names, ledgers and real documents. See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md).

## 日本語での概要

現行のアルファ版では、1ページのPDFを検査し、同じ台帳とIDに対する送信許可を最大1回に制限します。今後は、結果不明時の復旧手順、印刷範囲のプレビュー、印刷せずに設定を診断する機能の順に取り組む予定です。各項目の検証条件は上のIssueにまとめています。

安定版に移行する前に、複数機種での動作、障害時の復旧、既存の台帳を保持したまま更新できることを確認します。まずは実機を使わないデモでお試しください。報告には架空のデータを使い、伝票、台帳、端末名、接続先、個人情報は含めないでください。
