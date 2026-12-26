# Printer compatibility / プリンター対応状況

Windows GDI · Single-page PDF · Alpha

| Model / 機種 | Evidence / 確認済み | Limits / 未確認 |
| --- | --- | --- |
| Star SM-S210i | 0.1.0a1 · Windows · 203 DPI · 384 × 1600 px · 2026-12-25. Driver accepted one synthetic job. Queue emptied. Replay after reopening the ledger was blocked before worker launch. 架空票1件の受付、キュー消化、台帳再開後の再送阻止を確認。 | No physical-output guarantee. Driver version, disconnects and power loss unverified. 排紙保証なし。ドライバー版、切断、電源断は未確認。 |
| Epson TM series | No reports / 未検証 | Specific model and driver needed / 型番別の報告を募集中 |
| Star mC-Print series | No reports / 未検証 | Specific model and driver needed / 型番別の報告を募集中 |
| Brother QL series | No reports / 未検証 | Label sizing and orientation unverified / ラベル寸法・向きも未確認 |

The first row is a maintainer check on one configuration. Simulation exercises the ledger without contacting a device. A report applies only to the tested configuration. No family is certified.

最初の行は開発者による1構成の記録です。デモの成功は実機の動作確認には含めません。報告はバージョンと機種ごとに区別し、シリーズ全体への対応を意味しません。

[Report an existing test / 機種別の結果を報告](https://github.com/munekikitagawa-create/printguard-spool/issues/new?template=printer.yml) · [Simulation / デモ報告](https://github.com/munekikitagawa-create/printguard-spool/issues/new?template=demo.yml)

Only share authorized tests with synthetic data. No live test is needed. Omit files, screenshots, serial numbers, queue names, locations and identifiers.

新しい印刷は不要です。許可を得た架空データでの検証だけを報告し、ファイル・画像・製造番号・キュー名・設置場所などは除いてください。
