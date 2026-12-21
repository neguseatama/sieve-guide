**English** | [日本語](README.ja.md)

# Sieve-Guide v0.2.0 (sieve-guide)

**The tutorial that runs the Sieve engines on the bundled fictional samples, step by step**

Sieve-Guide is a small command-line tutorial for the Sieve series: in
about three minutes it walks you through the observation, the masking
and the final check with the bundled fictional samples. Every step
prints its title, a short description, the shape of the call, and the
result's summary; every check compares the engine's own numbers with
the values the scenario fixes. The samples are fictional, so the run
can show their bodies before and after. The originals never change,
and the same sample with the same rules reads the same bytes.

```
pip install sieve-guide
```

The runtime dependencies are `sieve-lens>=0.26.0,<1`,
`sieve-redact>=0.14.0,<1`, `sieve-crowd>=0.11.0,<1` and
`sieve-tray>=2.37.0,<3` (installed automatically, no extra needed).
Requires Python >= 3.10.

## The three lines

```
sieve-guide list
sieve-guide show first-3-minutes
sieve-guide run first-3-minutes --out run-1 --lang ja
```

`list` shows the scenarios with their time estimates and engines,
`show` prints one scenario's steps with the shape of every call
without running anything, and `run` copies the bundled sample into a
new folder and walks the steps. The output folder must be a new
folder; an existing one ends the command with exit code 2 and
nothing written. The self-check verifies the bundled scenarios, the
samples and both languages' words:

```
sieve-guide --self-check
```

## The scenarios

| Scenario | Title | Time | Engines |
| --- | --- | --- | --- |
| `first-3-minutes` | First 3 minutes | 3 min | lens, redact |
| `office-hidden-content` | Hidden content in an Office document | 3 min | lens, redact |
| `pre-publication-check` | Pre-publication check | 10 min | lens, redact, crowd, seal |
| `external-table-link` | Matching against an external table | 3 min | crowd |

`first-3-minutes` observes the bundled memo (one inline comment
hides under the visible body), masks the notes folder with two rules
(one symbol per name value, one symbol per phone value), and prints
one file before and after. `office-hidden-content` turns to a Word
document: the observation reads the comment and the author properties
out of the diagnostics, and the masking replaces the name and the
phone in the body and the footnote, removes the comment and empties
the properties. `pre-publication-check` adds the anonymization round:
the run anonymizes the bundled fictional 600-row table at k=5 and l=2
(573 rows out), verifies the anonymized table (`satisfied`) and the
original one (`not_satisfied` - the identifier columns survive), and
seals the whole output folder into one receipt with the whole-folder
checksum. `external-table-link` joins a published table with the
table someone outside holds: the share of external rows that hit
exactly one published row (per mille) and the counts without one
column show how the join re-identifies.

## The scenario files

`docs/scenarios.md` describes the scenario file's shape for authors:
the closed step kinds (`say`, `run`, `show`, `check`), the positional
tokens, and the word references that resolve against the engines' own
vocabulary.

## Development

- Test suite: `python -m pytest -v` (`pip install ".[test]"`).
- Public-text watch: `python tools/check_public_text.py`.
- The docs: `docs/scenarios.md` (the scenario file's shape).

---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.

---

## 👤 Author

* **Kai IWASAKI**

Copyright (c) 2026 Kai IWASAKI
