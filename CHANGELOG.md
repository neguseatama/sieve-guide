# CHANGELOG

## [0.2.1] - 2026-12-21

- Fixed: `--lang` written before the subcommand now selects the display language (`sieve-guide --lang ja list` reads Japanese, like `sieve-guide list --lang ja`); `show` and `run` follow the same rule.
- Fixed: when `--lang` stands in both positions, the one after the subcommand wins; with no `--lang` at all, the environment's locale decides as before.
- Added: the distribution test checks the language choice for the three commands in both flag positions and both languages on the installed wheel.

## [0.2.0] - 2026-12-21

- Added: the office-hidden-content scenario observes the bundled Word memo (the comment and the author properties show up in the diagnostics) and masks it (the comment is removed, the properties are emptied, the body and the footnote carry one symbol per value).
- Added: the external-table-link scenario joins the bundled published table with the bundled external table and reads the single-match share (per mille), the match counts and the leave-one-out counts.
- Added: a scenario can name its own sample folder (the header's `sample` value; the scenarios without one read `welcome` as before).
- Changed: the dependency floors rise to sieve-redact 0.14.0 (the Word masking), sieve-crowd 0.11.0 (the link audit) and sieve-tray 2.37.0 (the release whose bundled engine copies carry both).
- Fixed: the pre-publication check's pinned bytes survive a tray update (the receipt's version stamp and the digest that covers it stay out of the byte comparison).

## [0.1.1] - 2026-12-20

- Fixed: the pre-publication check's Japanese words say 処理記録 where they said the Chinese-style 収据, and the seal step's words follow the Tray's own Japanese screen (the page and the button say ファイル一覧を書き出す), so no simplified-Chinese character or Chinese-style word rides the bundled Japanese.
- Added: the word test keeps the bundled Japanese texts free of simplified-Chinese characters and Chinese-style words (a character Japanese text does not use fails cp932; the simplified characters that cp932 still encodes and the words already found ride closed lists).
- Fixed: `show` prints the check steps' word tokens resolved to the actual words (`{crowd.status.satisfied}` shows as `'satisfied'`); without the engines' words the raw token stays.

## [0.1.0] - 2026-12-20

- Added: the tutorial command runs the two bundled scenarios on the fictional samples: `list` shows the scenarios, `show` prints the steps with the call shapes, `run` copies the sample into a new folder and walks the steps.
- Added: the scenario format with the closed step kinds (`say`, `run`, `show`, `check`) and the word references that resolve against the engines' own vocabulary.
- Added: the self-check (`--self-check`) verifies the bundled scenarios, the samples and both languages' words in one pass (exit 0 / 1 / 2).
- Added: the display language `--lang ja|en` (the default reads the environment's locale), with every step's title, description and summary in both languages.
- Fixed: the command writes UTF-8 on every OS (`cli.main` reconfigures its stdio like `--self-check` already did), so the Windows code page no longer ends `show` or `run` with exit 1 when the call shapes carry the sample's Japanese words.
- Fixed: the checkout's line endings are pinned to LF (`.gitattributes`, the series convention), so a Windows clone keeps the sample's bytes and the sha256-pinned outputs match.
- Fixed: the distribution test names the venv's executable per OS (`Scripts\python.exe` on Windows) and decodes the child processes' output as UTF-8.
