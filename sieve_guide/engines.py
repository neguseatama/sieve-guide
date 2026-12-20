"""The engine calls of the scenario steps.

Every step of the ``run`` kind calls one engine in this process (the
engines are the series' wheels; this package does not reimplement any
engine work).  The engines speak through their own public entries:

- ``lens``:  ``sieve_lens.SieveLensEngine().observe(path)``
- ``redact``: ``sieve_redact.main(argv)`` with a receipt file
- ``crowd``: ``sieve_crowd.cli.main(argv)`` with a report or findings file
- ``seal``:  ``sieve_tray.run_manifest(input, output)`` - the same
  function the Tray's seal screen calls

The words of the engines (the modes, the builtins, the status words,
the receipt kinds) are read from the engines themselves, never written
into the scenario files: the scenarios name a word with a ``{word}``
token (for example ``{redact.mode.same-value}``) and this module
resolves the token against the engine's own constants or against a
small measured run of the engine.  ``vocab()`` builds that table.
"""

import contextlib
import importlib
import io
import json
import shutil
import tempfile
from pathlib import Path

ENGINES = ("lens", "redact", "crowd", "seal")

# the token prefixes of the step arguments: {sample} resolves to the
# run's copy of the bundled sample, {out} to the run folder itself,
# {report} and {findings} are the crowd's temp-file slots.  Every
# other {name} token is a word reference and resolves against
# vocab().
TOKEN_SAMPLE = "sample"
TOKEN_OUT = "out"
# the reserved slots of the crowd steps: the runner swaps a temp file
# in for each one, so the JSON payloads ride back without touching
# the run folder
SLOT_REPORT = "report"
SLOT_FINDINGS = "findings"
SLOTS = (TOKEN_SAMPLE, TOKEN_OUT, SLOT_REPORT, SLOT_FINDINGS)


class EngineError(Exception):
    """The engine could not run (missing wheel, unreadable input)."""


def _import(name):
    try:
        return importlib.import_module(name)
    except ImportError as exc:  # pragma: no cover - the wheels ride pyproject
        raise EngineError("the engine wheel is missing: %s" % exc) from exc


def _quiet_progress(_message: str) -> None:
    pass


def _observation_json(observation) -> dict:
    """The lens observation as a plain JSON dict (the observation's own
    attributes; no lens serialization call, so the shape stays stable
    across the lens releases)."""
    return {
        "source": observation.source,
        "mask": observation.mask,
        "v0_mask": observation.v0_mask,
        "h_states": dict(observation.h_states),
        "evidence": {key: list(value)
                     for key, value in observation.evidence.items()},
        "diagnostics": dict(observation.diagnostics),
    }


def call(engine: str, args, sample_root: Path, out_root: Path):
    """Run one engine call with the resolved arguments.

    ``args`` is the step's argument list with the {sample} and {out}
    tokens already resolved to the run's folders.  Returns ``(rc,
    data)``: the engine's exit code and its JSON payload (the lens
    observation, the redact receipt, the crowd report or findings, the
    seal receipt) or ``None``.  The engine's own stdout and stderr are
    captured and dropped - the runner prints the step's own summary.
    """
    argv = [str(a) for a in args]
    if engine == "seal":
        return _call_seal(argv)
    with tempfile.TemporaryDirectory(prefix="sieve-guide-") as tmp:
        tmp = Path(tmp)
        if engine == "lens":
            return _call_lens(argv)
        if engine == "redact":
            return _call_redact(argv, tmp)
        if engine == "crowd":
            return _call_crowd(argv, tmp)
    raise EngineError("unknown engine: %s" % engine)


def _call_lens(argv):
    sieve_lens = _import("sieve_lens")
    paths = [a for a in argv if not a.startswith("-")]
    if len(paths) != 1:
        raise EngineError("lens: one sample path is required")
    engine = sieve_lens.SieveLensEngine()
    path = Path(paths[0])
    if path.is_dir():
        # the folder observation: every file under the folder, one
        # observation each (a file the lens has no extractor for
        # reads as the engine's own null observation).  The hidden
        # entries (any name starting with a dot) stay out, the order
        # is the sorted POSIX relative path.
        files = []
        for child in sorted(_walk_visible(path)):
            observation = engine.observe(child)
            payload = _observation_json(observation)
            payload["path"] = child.relative_to(path).as_posix()
            files.append(payload)
        totals = {
            "files": len(files),
            "states": sum(1 for item in files
                          if any(item["h_states"].values())),
        }
        return 0, {"kind": "folder", "files": files, "totals": totals}
    observation = engine.observe(path)
    data = _observation_json(observation)
    data["kind"] = "file"
    return 0, data


def _walk_visible(root: Path):
    """The files under ``root`` whose relative parts carry no hidden
    name (a name starting with a dot), in the sorted order."""
    for child in sorted(root.rglob("*")):
        if not child.is_file():
            continue
        rel = child.relative_to(root)
        if any(part.startswith(".") for part in rel.parts):
            continue
        yield child


def _call_redact(argv, tmp):
    sieve_redact = _import("sieve_redact")
    receipt = tmp / "receipt.json"
    argv = list(argv) + ["--receipt", str(receipt)]
    out = io.StringIO()
    err = io.StringIO()
    code = 0
    data = None
    try:
        with contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = sieve_redact.main(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 0
    if receipt.exists():
        data = json.loads(receipt.read_text(encoding="utf-8"))
    return code, data


def _call_crowd(argv, tmp):
    crowd_cli = _import("sieve_crowd.cli")
    # the report and the findings files: the step names them with the
    # token {report} / {findings} - the runner swaps in a temp path so
    # the JSON payloads ride back without touching the run folder
    argv = list(argv)
    for index, value in enumerate(argv):
        if value == "--report-json" and index + 1 < len(argv) \
                and argv[index + 1] == "{report}":
            argv[index + 1] = str(tmp / "report.json")
        if value == "--findings-json" and index + 1 < len(argv) \
                and argv[index + 1] == "{findings}":
            argv[index + 1] = str(tmp / "findings.json")
    out = io.StringIO()
    err = io.StringIO()
    code = 0
    data = None
    try:
        with contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = crowd_cli.main(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 0
    for name in ("report.json", "findings.json"):
        path = tmp / name
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
    return code, data


def _call_seal(argv):
    sieve_tray = _import("sieve_tray")
    paths = []
    output = None
    index = 0
    while index < len(argv):
        value = argv[index]
        if value in ("-o", "--output") and index + 1 < len(argv):
            output = argv[index + 1]
            index += 2
            continue
        paths.append(value)
        index += 1
    if len(paths) != 1 or output is None:
        raise EngineError("seal: one input folder and one -o output are "
                          "required")
    try:
        receipt = sieve_tray.run_manifest(
            Path(paths[0]), Path(output), progress=_quiet_progress)
    except ValueError as exc:
        print("seal: %s" % exc)
        return 2, None
    return 0, receipt


# --- the engine words -------------------------------------------------


def _crowd_status_words():
    """The two status words of the crowd verification, measured: the
    words ride the engine's own judgment, so a tiny two-row table is
    verified once with a k it satisfies and once with a k it does not.
    The table and the config are fictional and live in a temp folder."""
    crowd_cli = _import("sieve_crowd.cli")
    satisfied_words = {}
    with tempfile.TemporaryDirectory(prefix="sieve-guide-") as tmp:
        tmp = Path(tmp)
        table = tmp / "tiny.csv"
        table.write_text("city,flag\nA,x\nA,x\n", encoding="utf-8")
        findings_path = tmp / "findings.json"
        for name, k_value in (("satisfied", 2), ("not-satisfied", 3)):
            config = tmp / ("k%d.json" % k_value)
            config.write_text(json.dumps({
                "k": k_value, "l": 1, "max_suppression": 0.0,
                "columns": {"city": {"role": "qi", "type": "exact"},
                            "flag": {"role": "qi", "type": "exact"}}}),
                encoding="utf-8")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(err):
                crowd_cli.main(["verify", str(table), "-c",
                                      str(config), "--findings-json",
                                      str(findings_path)])
            if findings_path.exists():
                findings = json.loads(
                    findings_path.read_text(encoding="utf-8"))
                if "status" in findings:
                    satisfied_words[name] = findings["status"]
    return satisfied_words


def _crowd_run_status_word():
    """The status word of a crowd run, measured on the tiny table (the
    word rides the run report's own ``status`` field)."""
    crowd_cli = _import("sieve_crowd.cli")
    words = {}
    with tempfile.TemporaryDirectory(prefix="sieve-guide-") as tmp:
        tmp = Path(tmp)
        table = tmp / "tiny.csv"
        table.write_text("city,flag\nA,x\nA,x\n", encoding="utf-8")
        config = tmp / "cfg.json"
        config.write_text(json.dumps({
            "k": 2, "l": 1, "max_suppression": 0.0,
            "columns": {"city": {"role": "qi", "type": "exact"},
                        "flag": {"role": "qi", "type": "exact"}}}),
            encoding="utf-8")
        report_path = tmp / "report.json"
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            crowd_cli.main(["run", str(table), "-c", str(config),
                                  "-o", str(tmp / "out.csv"),
                                  "--report-json", str(report_path),
                                  "--quiet"])
        if report_path.exists():
            payload = json.loads(report_path.read_text(encoding="utf-8"))
            if "status" in payload:
                words["anonymized"] = payload["status"]
    return words


def _seal_kind_word():
    """The receipt kind of the seal, measured on an empty folder."""
    sieve_tray = _import("sieve_tray")
    words = {}
    with tempfile.TemporaryDirectory(prefix="sieve-guide-") as tmp:
        tmp = Path(tmp)
        folder = tmp / "empty"
        folder.mkdir()
        receipt = sieve_tray.run_manifest(
            folder, tmp, progress=_quiet_progress)
        words["manifest"] = receipt["kind"]
    return words


def _lens_words():
    """The lens JSON keys, measured on one empty observation."""
    sieve_lens = _import("sieve_lens")
    words = {}
    observation = sieve_lens.SieveLensEngine().observe_text("")
    payload = _observation_json(observation)
    words["state"] = {key: key for key in payload["h_states"]}
    return words


def _redact_words():
    """The redact mode and builtin words, read from the module's own
    constants."""
    sieve_redact = _import("sieve_redact")
    modes = {word: word for word in sieve_redact.MODES}
    builtins = {word: word
                for word in getattr(sieve_redact, "_NORMALIZED_BUILTINS",
                                    ())}
    return {"mode": modes, "builtin": builtins}


def vocab() -> dict:
    """The engine words, keyed ``engine.group.word``.  The table is
    built from the engines' own constants and from tiny measured runs,
    so the scenario files never carry an engine word."""
    table = {"redact": _redact_words()}
    table["crowd"] = {"status": _crowd_status_words(),
                      "run-status": _crowd_run_status_word()}
    table["seal"] = {"kind": _seal_kind_word()}
    table["lens"] = _lens_words()
    return table


def resolve_tokens(values, sample_root: Path, out_root: Path,
                   words: dict):
    """Resolve the {sample}/{out} tokens and the {engine.group.word}
    word references of one step's arguments.  The reserved slots
    {report} / {findings} pass through untouched (the engine call
    swaps the temp files in).  Unknown tokens raise ValueError (the
    scenario does not pass --self-check)."""
    resolved = []
    for value in values:
        if not isinstance(value, str):
            resolved.append(value)
            continue
        if value == "{%s}" % TOKEN_SAMPLE:
            resolved.append(str(sample_root))
            continue
        if value == "{%s}" % TOKEN_OUT:
            resolved.append(str(out_root))
            continue
        if value in ("{%s}" % SLOT_REPORT, "{%s}" % SLOT_FINDINGS):
            resolved.append(value)
            continue
        text = value
        out_marker = "{%s}" % TOKEN_OUT
        sample_marker = "{%s}" % TOKEN_SAMPLE
        pieces = []
        rest = text
        while rest:
            starts = [marker for marker in (out_marker, sample_marker)
                      if rest.startswith(marker)]
            if starts:
                marker = max(starts, key=len)
                pieces.append(("token", marker))
                rest = rest[len(marker):]
            else:
                close = rest.find("}")
                open_mark = rest.find("{")
                if open_mark == -1:
                    pieces.append(("text", rest))
                    rest = ""
                elif close == -1 or close < open_mark:
                    pieces.append(("text", rest[:close + 1]))
                    rest = rest[close + 1:]
                else:
                    if open_mark > 0:
                        pieces.append(("text", rest[:open_mark]))
                    token = rest[open_mark:close + 1]
                    if token in ("{%s}" % SLOT_REPORT,
                                 "{%s}" % SLOT_FINDINGS):
                        pieces.append(("text", token))
                    else:
                        pieces.append(("word", token))
                    rest = rest[close + 1:]
        rendered = ""
        for kind, piece in pieces:
            if kind == "text":
                rendered += piece
            elif kind == "token":
                if piece == out_marker:
                    rendered += str(out_root)
                else:
                    rendered += str(sample_root)
            else:
                name = piece[1:-1]
                group = words
                for part in name.split("."):
                    if isinstance(group, dict) and part in group:
                        group = group[part]
                    else:
                        raise ValueError(
                            "unknown word token {%s}" % name)
                if not isinstance(group, str):
                    raise ValueError(
                        "the word token {%s} does not name one word"
                        % name)
                rendered += group
        resolved.append(rendered)
    return resolved


def tidy_temp(root: Path) -> None:
    """Remove a temp tree (unused by the default flow; kept for the
    callers that build their own temp folders)."""
    if root and Path(root).exists():
        shutil.rmtree(root, ignore_errors=True)
