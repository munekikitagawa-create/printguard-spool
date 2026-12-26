# PrintGuard Spool

[![CI](https://github.com/munekikitagawa-create/printguard-spool/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/munekikitagawa-create/printguard-spool/actions/workflows/ci.yml)
[English](README.md) · [ダウンロード](https://github.com/munekikitagawa-create/printguard-spool/releases) · [開発計画](ROADMAP.md) · [安全上の注意](SECURITY.md) · [開発手順](CONTRIBUTING.md) · [更新履歴](CHANGELOG.md)

**Python 3.11以上 · Windows GDI · MIT · アルファ版**

印刷要求がタイムアウトしたとき、プリンターはすでにデータを受け取っていることがあります。PrintGuard Spool は1ページのPDFに対して、送信前の障害だけを自動再試行し、送信された可能性がある場合は人の確認を待ちます。

同じ台帳とジョブIDを使い続ける場合に、送信許可を各モードで最大1回に制限します。印刷枚数や排紙の完了は保証できません。

## 実機での確認

2026年12月25日、Windowsで Star SM-S210i を1台使用し、架空の1ページPDF（203 DPI、384 × 1600画素）を送信しました。ドライバーが1件を受け付け、その後、印刷待ちは0件になりました。同じ台帳を開き直して同一IDで再度要求すると、`duplicate` となり試行回数は0でした。再送時は子プロセスの起動を禁止し、起動要求も0件だったことを確認しました。実機での電源断や切断時の動作は未検証です。

## プリンターなしで試す

Python 3.11以上と uv がある場合、今回のソースの `pyproject.toml` がある場所で次の1行を実行します。初回は依存パッケージを取得します。架空のPDFと一時台帳を使い、プリンターには接続しません。

```powershell
uvx --from . printguard-demo
```

仮想環境にインストール済みなら `printguard-demo` だけで実行できます。コマンドは 0.1.0a2 から利用できます。0.1.0a1 ではインストール後に `python -I -B examples/demo.py` を使ってください。

uv を使わない場合は PowerShell で以下を実行します。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\printguard-demo
```

[デモの結果を報告](https://github.com/munekikitagawa-create/printguard-spool/issues/new?template=demo.yml) · [機種別の確認状況](PRINTERS.md) · [不具合・要望](https://github.com/munekikitagawa-create/printguard-spool/issues/new?template=feedback.yml)

報告は公開されます。個人情報・実際の帳票・ログ・機器識別情報は含めないでください。デモを起動するたびに一時台帳を新規作成します。1回の実行内で最初に `queued`、同じ台帳を開き直した後に `duplicate` と表示されれば成功です。

```text
Simulation only. No printer access.
Initial submission queued attempts 1
Same ID after reopening duplicate previous queued
```

## 送信許可の仕組み

```mermaid
flowchart TD
    A[PDFと用紙を検査] --> B{台帳に同じIDがあるか}
    B -->|ある| C[重複または内容の競合として停止]
    B -->|ない| D[台帳に結果不明として記録を確定]
    D --> E[子プロセスに送信を許可]
    E --> F{受付の応答を記録できたか}
    F -->|はい| G[台帳を受付済みに更新]
    F -->|いいえ| H[結果不明のまま自動再送を止める]
```

1. 子プロセスが用紙とPDFを検査し、画像を作成します。
2. 親プロセスがSQLite台帳にジョブIDと要求内容のハッシュを保存し、状態を `unknown` として確定します。同じIDを先に記録した処理があれば送信を止めます。
3. 記録を終えた親だけが送信を許可します。許可前に子が停止した場合は条件に応じて再試行できます。
4. 子が出力処理の完了を通知したら、台帳を `queued` に更新します。許可直前に親が停止した場合でも、記録済みのIDは自動では再送されません。未印刷のまま確認が必要になる場合があります。

## アプリに組み込むとき

台帳はアクセスを制限したローカルディスクに置きます。新規作成は初回だけ `PrintGuard(path, create=True)` を使います。既存ファイルは上書きできません。通常起動は `PrintGuard(path)` を使い、台帳が見つからなければ運用を止めてください。

- `guard.simulate(job_id, pdf_bytes, paper=paper)` で実際にPDFを描画し、送信だけを模擬します。実機用のIDとは別に管理します。
- `preflight(pdf_bytes, paper)` は呼び出し元で印刷可能領域のRaster（上から下に並ぶBGR画素、行は4バイト境界）を返します。用紙例は `Paper(600, 900, 300, 12, 12, 12, 12)` です。順に幅、高さ、DPI、左・上・右・下の余白を指定します。DPI以外はピクセル単位です。
- `guard.status(job_id)` で実機用の記録を確認します。模擬記録は `simulated=True` を追加します。記録がなければ `None` を返します。
- **実機に送る操作**はWindowsで `python -m pip install ".[windows]"` を行ったうえで、`guard.submit(job_id, pdf_bytes, printer=approved_printer)` を明示的に呼びます。管理者が認めたプリンターと架空のテスト文書で事前に確認してください。縦向き、1部、倍率100%を前提とします。

印刷したい1部ごとにランダムなIDを一度だけ発行し、再起動後も同じID、同じPDFのバイト列、同じ宛先を使います。再試行のたびにIDを作り直すと、重複を防げません。

| `result.outcome` | 判断と対応 |
| --- | --- |
| `queued` | ドライバーが受け付けたか、模擬処理が完了しました。再送しません。 |
| `unknown` | 出力された可能性があります。印刷待ち、実機、紙を照合し、人が再印刷の要否を判断します。 |
| `duplicate` | 同一の要求が記録済みです。`result.previous` が `unknown` なら確認が必要です。 |
| `conflict` | 同じIDで文書や宛先が変わっています。IDの対応関係を確認します。 |
| `rejected` | 今回は送信を許可していません。`result.reason` と入力条件を確認します。 |
| `unavailable` | 許可前に準備の試行回数を使い切りました。環境を確認し、IDを維持します。 |

入力不備、台帳の障害などは例外になる場合があります。例外時は自動再送を止め、元の台帳を確認します。台帳の削除、古い控えへの巻き戻し、別の台帳への切り替えで重複防止の履歴が失われます。

## 制約

- 既定は準備15秒、許可後30秒、準備は初回を含めて最大2回です。待ち行列、起動、台帳操作、終了処理の時間は別です。1インスタンス内は順番に処理します。別インスタンスの異なるIDは同時実行できます。
- 信頼できる作成元の1ページPDFを使います。標準の座標単位でフォームや注釈を画像・本文に統合してください。上限は16 MiB、2,000万画素、各辺32,767画素、縦横同じ72～1,200 DPIです。
- 寸法差は各軸1ピクセルまでです。白紙、印刷範囲外へのはみ出し、複数ページを拒否します。自動縮小はしません。
- 子プロセスは呼び出し元と同じ権限で動きます。信頼できないPDF、第三者が指定したプリンター、共有フォルダー上の台帳は使わないでください。台帳に保持期限はありません。
- 依存ライブラリは個別のライセンスで配布されています。本プロジェクトは[MITライセンス](LICENSE)です。
