# AGENTS.md

公開面の文章: README・docs・CHANGELOG・Release 本文・パッケージの説明・コミットメッセージ・コードのコメント・テストの説明文は、利用者と開発者に向けた事実の短い文で書く。作業の経緯・内部の呼び名・日付つきの決定・開発環境の情報・絶対パス・テストの番号（README・docs・CHANGELOG）を書かない。CHANGELOG の版の節は、3〜5 項目の短文にする。`tools/check_public_text.py` が通ること。

## Build and test

- Python >= 3.10（Crowd と同じ下限）。
- 実行時の依存は `sieve-lens>=0.26.0,<1`、`sieve-redact>=0.14.0,<1`、
  `sieve-crowd>=0.11.0,<1`、`sieve-tray>=2.37.0,<3` の 4 つ（extras なし）。
  テストだけが pytest（`pip install ".[test]"` で入る）。
- Test suite: `python -m pytest -v`。
- Package build: `python -m build`。
- Public-text watch: `python tools/check_public_text.py`
  (runs in CI; one file: `--text FILE`)。

## Working rules

1. **test-first**: 修正の前に、そのふるまいを固定するテストを書き、
   実装の前の赤と実装後の緑を確認する。既存のテストは、その版の変更で
   意味が変わらない限り修正しない。
2. **シナリオの規律**: 段の種別（`say`・`run`・`show`・`check`）と
   エンジンの名前（`lens`・`redact`・`crowd`・`seal`）は閉じた集合。
   エンジンの語（モード・組込・状態の語）をシナリオに書かず、
   `{engine.group.word}` の語参照でエンジンの定数から読む。
   形式の説明は `docs/scenarios.md` と一致させる。
3. **応答の作法**: 各段の表示は題名・短い説明・呼び出しの形・結果の
   要点だけ。時刻・絶対パス・エンジン自身の標準出力を表示に載せない。
   サンプルの中身は架空なので、`show` 段で前後をそのまま表示してよい。
4. **版の作法**: 版は `sieve_guide/__init__.py` の `__version__` が
   唯一の静的な源。pyproject は dynamic attr で参照し、README ×2 の
   題字と CHANGELOG の最新の節はそれと一致させる。版を固定する
   テストは `__version__` との比較の形にする。
5. **CI**: 3 OS（ubuntu / windows / macos × 3.12、ubuntu 3.10 の下限）。
   環境に依存する失敗はテスト側を直し、製品の不具合は次の版で直す。
   期待するパスは OS に依存しない形（`as_posix()`）で組み、
   出力の木の比較は相対パスと sha256 で行う。
6. **公開の順序**: PR の merge → `release.yml` の手動試走（build と wheel
   の self-check・成果物の名前と版の一致の確認・CHANGELOG の本文の抽出と
   点検・`SHA256SUMS.txt` の作成を成果物として残し、Release は作らない）→
   PyPI への公開（手動）→ tag → GitHub Release（tag のときだけ来歴証明と
   本文・`SHA256SUMS.txt` の添付を行う）。同一版のタグ・資産の差し替えは
   しない。
7. **機械の見張り**: 公開面の点検は手作業に頼らず
   `tools/check_public_text.py` と baseline で守る。触った行の
   コメント/docstring は規則に合わせ、baseline は下げる方向で更新する。
