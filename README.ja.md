[English](README.md) | **日本語**

# Sieve-Guide v0.1.0 (sieve-guide)

**同梱の架空のサンプルで、Sieve のエンジンを手順どおりに動かして体験するチュートリアル**

Sieve-Guide は Sieve シリーズの小さなコマンドラインのチュートリアルです。約 3 分で、観測・マスキング・最終確認を、同梱の架空のサンプルで順に動かします。各段は題名・短い説明・呼び出しの形・結果の要点を表示し、各確認はエンジン自身の数値を、シナリオが固定した値と比べます。サンプルの中身は架空なので、前後をそのまま表示します。原本は変わりません。同じサンプルに同じ規則なら、同じバイトが出ます。

```
pip install sieve-guide
```

実行時の依存は `sieve-lens>=0.26.0,<1`、`sieve-redact>=0.13.0,<1`、`sieve-crowd>=0.10.0,<1`、`sieve-tray>=2.33.0,<3`（自動で入ります。extras なし）。Python は 3.10 以降。

## 3 行の例

```
sieve-guide list
sieve-guide show first-3-minutes
sieve-guide run first-3-minutes --out run-1 --lang ja
```

`list` はシナリオの一覧（所要の目安と使うエンジン）、`show` はシナリオの手順を実行せずに（各段の呼び出しの形つきで）表示、`run` は同梱サンプルを新しいフォルダに複製して手順を順に実行します。出力先は新しいフォルダで、既存なら終了コード 2 で何も書きません。同梱のシナリオ・サンプル・日英の文言をまとめて確かめる自己点検は:

```
sieve-guide --self-check
```

## シナリオ一覧

| シナリオ | 題名 | 所要 | エンジン |
| --- | --- | --- | --- |
| `first-3-minutes` | はじめの 3 分 | 3 分 | lens, redact |
| `pre-publication-check` | 公開前チェック | 10 分 | lens, redact, crowd, seal |

`first-3-minutes` は、同梱のメモを観測し（見える本文の下に行内コメントが 1 つ隠れています）、notes フォルダを 2 つの規則でマスキングし（氏名と電話番号は同じ値に同じ記号）、1 つのファイルの前後を表示します。`pre-publication-check` は、そのあと匿名化の回まで動かします: 同梱の架空の 600 行の表を k=5・l=2 で匿名化し（573 行が出力）、匿名化した表は `satisfied`、元の表は `not_satisfied`（識別子の列が残ります）と検証し、出力フォルダ全体のファイル一覧を、全体チェックサムつきの 1 つの処理記録に書き出します。

## シナリオのファイル

`docs/scenarios.md` に、シナリオのファイルの形式を作者向けに短く書いてあります: 閉じた段の種別（`say`・`run`・`show`・`check`）、位置の置換、エンジン自身の語彙に解決される語の参照。

## 開発

- 試験: `python -m pytest -v`（`pip install ".[test]"`）。
- 公開面の点検: `python tools/check_public_text.py`。
- 文書: `docs/scenarios.md`（シナリオの形式）。

---

## 📄 ライセンス

MIT License。詳細は [LICENSE](LICENSE)。

---

## 👤 作者

* **Kai IWASAKI**

Copyright (c) 2026 Kai IWASAKI
