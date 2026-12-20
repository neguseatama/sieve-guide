# CHANGELOG

## [0.1.0] - 2026-12-20

- Added: the tutorial command runs the two bundled scenarios on the fictional samples: `list` shows the scenarios, `show` prints the steps with the call shapes, `run` copies the sample into a new folder and walks the steps.
- Added: the scenario format with the closed step kinds (`say`, `run`, `show`, `check`) and the word references that resolve against the engines' own vocabulary.
- Added: the self-check (`--self-check`) verifies the bundled scenarios, the samples and both languages' words in one pass (exit 0 / 1 / 2).
- Added: the display language `--lang ja|en` (the default reads the environment's locale), with every step's title, description and summary in both languages.
