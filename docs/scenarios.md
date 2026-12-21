# The scenario file's shape

A scenario rides as `sieve_guide/data/scenarios/<id>.json` next to
its words as `sieve_guide/data/texts/<id>.ja.json` and
`sieve_guide/data/texts/<id>.en.json`.  The sample every scenario
reads lives under `sieve_guide/data/sample/welcome/`.

## The scenario header

```json
{
  "id": "first-3-minutes",
  "title": {"ja": "はじめの 3 分", "en": "First 3 minutes"},
  "minutes": 3,
  "steps": [ ... ]
}
```

The `id` names the file; `minutes` is the time estimate `list`
prints.  The optional `sample` names the folder under
`sieve_guide/data/sample/` that the scenario reads (`"sample":
"office"` reads `data/sample/office/`); the scenarios without one
read the `welcome` folder.

## The step kinds (a closed set)

| kind | fields | what the run does |
| --- | --- | --- |
| `say` | `key` | prints one sentence from the text files |
| `run` | `engine`, `args`, `title`, `desc`, `expect_rc` | calls one engine in this process; `expect_rc` defaults to 0 |
| `show` | `file`, `output`, `title`, `desc` | prints one sample file, before and after |
| `check` | `key`, `equals`, `label` | compares one value of the engine's JSON with the expected one; a mismatch stops the run with exit code 1 |

The `engine` of a `run` step is one of `lens`, `redact`, `crowd`,
`seal`.  A `check` step reads the JSON payload of the closest `run`
step before it; the `key` walks the payload by a dot path (an integer
segment indexes a list).

## The tokens of the arguments

- `{sample}` resolves to the run's copy of the bundled sample.
- `{out}` resolves to the run folder itself.
- `{report}` and `{findings}` are the temp-file slots that carry the
  crowd's report and findings JSON back to the runner.
- Any other `{engine.group.word}` is a word reference: the runner
  resolves it against the engines' own vocabulary, so the scenario
  file never carries an engine word.  For example
  `{redact.mode.same-value}` rides the redact mode from the engine's
  own constants, and `{crowd.status.satisfied}` rides the status word
  from a measured verification.

## The text files

Every key a step names (`say` keys, the `title`/`desc` of the `run`
and `show` steps, the `label` of the `check` steps, and the
scenario's own `title`) must exist in both the `.ja.json` and the
`.en.json` text file.  `--self-check` verifies the scenarios, the
samples and both languages' words in one pass.
