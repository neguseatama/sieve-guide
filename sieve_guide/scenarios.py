"""The scenario files: loading, validation, and the closed step kinds.

A scenario rides as ``data/scenarios/<id>.json`` next to its words as
``data/texts/<id>.<lang>.json``.  The step kinds are a closed set:

- ``say``:   one sentence (a text key)
- ``run``:   one engine call (``engine``, ``args``, ``expect_rc``)
- ``show``:  one sample file, before and after (``file``, ``output``)
- ``check``: one value of the engine's JSON (``key``, ``equals``)

The arguments of a ``run`` step carry two positional tokens,
``{sample}`` (the run's copy of the bundled sample) and ``{out}`` (the
run folder), and word references of the form ``{engine.group.word}``
that ``sieve_guide.engines`` resolves against the engines' own words.
No other token passes validation.
"""

import json
from pathlib import Path

_DATA = Path(__file__).resolve().parent / "data"

STEP_KINDS = ("say", "run", "show", "check")
RUN_ENGINES = ("lens", "redact", "crowd", "seal")

_RUN_FIELDS = ("kind", "engine", "args")
_SAY_FIELDS = ("kind", "key")
_CHECK_FIELDS = ("kind", "key", "equals")


def data_root() -> Path:
    """The bundled data folder (scenarios, texts, sample)."""
    return _DATA


def set_data_root(root) -> None:
    """Point the loader at another data folder.  The self-check and
    the tests use this to measure a tree with a missing scenario key
    or a missing sample file."""
    global _DATA
    _DATA = Path(root)


def sample_folder(scenario: dict) -> str:
    """The sample folder the scenario reads, under ``data/sample/``:
    the header's ``sample`` value; the scenarios without one read the
    ``welcome`` folder."""
    return scenario.get("sample", "welcome")


def scenario_ids() -> list:
    """The scenario ids, sorted (the closed bundled set)."""
    root = data_root() / "scenarios"
    return sorted(path.stem for path in root.glob("*.json"))


def load(scenario_id: str) -> dict:
    """One scenario's parsed JSON (raises FileNotFoundError when the
    id is not one of the bundled ids)."""
    path = data_root() / "scenarios" / ("%s.json" % scenario_id)
    return json.loads(path.read_text(encoding="utf-8"))


def texts(scenario_id: str, lang: str) -> dict:
    """One scenario's words for one language."""
    path = data_root() / "texts" / ("%s.%s.json" % (scenario_id, lang))
    return json.loads(path.read_text(encoding="utf-8"))


def ui_words(lang: str) -> dict:
    """The command's own words for one language."""
    path = data_root() / "texts" / ("ui.%s.json" % lang)
    return json.loads(path.read_text(encoding="utf-8"))


def text_keys(scenario: dict) -> list:
    """The text keys the scenario names, in step order (``say`` keys,
    the ``run`` and ``show`` title/description keys, the ``check``
    labels) plus the scenario's own title key words."""
    keys = ["title"]
    for step in scenario.get("steps", []):
        kind = step.get("kind")
        if kind == "say":
            keys.append(step["key"])
        elif kind == "run":
            keys.extend([step["title"], step["desc"]])
        elif kind == "show":
            keys.extend([step["title"], step["desc"]])
        elif kind == "check":
            keys.append(step["label"])
    return keys


def _word_tokens(value) -> list:
    """The {name} tokens of one argument string that are neither
    positional slots nor word references: ``{sample}`` and ``{out}``
    name the run's folders, ``{report}`` and ``{findings}`` name the
    temp files that carry the crowd's report and findings JSON back
    to the runner.  Everything else is a word reference."""
    slots = ("sample", "out", "report", "findings")
    tokens = []
    if not isinstance(value, str):
        return tokens
    rest = value
    while rest:
        open_mark = rest.find("{")
        if open_mark == -1:
            break
        close = rest.find("}", open_mark)
        if close == -1:
            break
        name = rest[open_mark + 1:close]
        if name not in slots:
            tokens.append(name)
        rest = rest[close + 1:]
    return tokens


def scenario_paths(scenario: dict) -> list:
    """The sample-relative paths the scenario reads or shows (the
    arguments of the run steps and the files of the show steps, with
    the {sample} prefix and the word tokens stripped)."""
    paths = []
    for step in scenario.get("steps", []):
        if step.get("kind") == "run":
            for value in step.get("args", []):
                if not isinstance(value, str) or not value.startswith(
                        "{sample}"):
                    continue
                cleaned = value[len("{sample}"):]
                if cleaned.startswith("/"):
                    cleaned = cleaned[1:]
                if "{" in cleaned:
                    continue
                if not _is_leaf_path(cleaned):
                    continue
                paths.append(cleaned)
        elif step.get("kind") == "show":
            paths.append(step["file"])
    return paths


def _is_leaf_path(value: str) -> bool:
    """True when the value ends the argument (the path is the whole
    argument, not a flag value glued to more text)."""
    return "{" not in value


def validate(scenario: dict, words: dict) -> list:
    """The structural findings of one scenario (empty means the
    scenario passes).  ``words`` is ``engines.vocab()``."""
    findings = []
    steps = scenario.get("steps")
    if not isinstance(steps, list) or not steps:
        findings.append("steps: missing")
        return findings
    seen_run = False
    for index, step in enumerate(steps, start=1):
        kind = step.get("kind")
        where = "step %d" % index
        if kind not in STEP_KINDS:
            findings.append("%s: kind %r is outside the closed set"
                            % (where, kind))
            continue
        if kind == "run":
            seen_run = True
            for field in _RUN_FIELDS:
                if field not in step:
                    findings.append("%s: %s missing" % (where, field))
            engine = step.get("engine")
            if engine not in RUN_ENGINES:
                findings.append("%s: engine %r is outside the closed set"
                                % (where, engine))
            elif engine in words:
                for value in step.get("args", []):
                    for name in _word_tokens(value):
                        resolved = words
                        for part in name.split("."):
                            if isinstance(resolved, dict) \
                                    and part in resolved:
                                resolved = resolved[part]
                            else:
                                resolved = None
                                break
                        if not isinstance(resolved, str):
                            findings.append(
                                "%s: word {%s} does not resolve"
                                % (where, name))
            if "expect_rc" in step \
                    and not isinstance(step["expect_rc"], int):
                findings.append("%s: expect_rc is not an integer" % where)
            if "title" not in step or "desc" not in step:
                findings.append("%s: title/desc missing" % where)
        elif kind == "say":
            for field in _SAY_FIELDS:
                if field not in step:
                    findings.append("%s: %s missing" % (where, field))
        elif kind == "check":
            for field in _CHECK_FIELDS:
                if field not in step:
                    findings.append("%s: %s missing" % (where, field))
            if not seen_run:
                findings.append("%s: check with no run before it" % where)
            if "label" not in step:
                findings.append("%s: label missing" % where)
        elif kind == "show":
            if "file" not in step:
                findings.append("%s: file missing" % where)
            if "title" not in step or "desc" not in step:
                findings.append("%s: title/desc missing" % where)
    return findings


def validate_texts(scenario: dict, lang: str) -> list:
    """The missing text keys of one scenario in one language."""
    scenario_id = scenario["id"]
    keys = text_keys(scenario)
    try:
        words = texts(scenario_id, lang)
    except FileNotFoundError:
        return ["texts/%s.%s.json: missing" % (scenario_id, lang)]
    return ["%s: key missing (%s)" % (key, lang)
            for key in keys if key not in words]


def sample_paths_complete(scenario: dict, sample_root: Path) -> list:
    """The sample-relative paths that do not exist under the sample
    root (empty means every path the scenario names is present)."""
    missing = []
    for rel in scenario_paths(scenario):
        if not (Path(sample_root) / rel).exists():
            missing.append(rel)
    return missing
