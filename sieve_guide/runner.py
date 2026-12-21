"""The scenario runner: copies the bundled sample into a new output
folder and walks the scenario's steps, printing each step's title, a
short description, the shape of the call, and the result's summary.

Every printed line is deterministic: no timestamps, no absolute paths
(the call shape keeps the ``{sample}`` and ``{out}`` tokens), no
engine chatter (the engines' own stdout is captured and dropped).
"""

import json
import shutil
import sys
from pathlib import Path

from . import engines, i18n, scenarios


def _display_args(args, words) -> str:
    """The call shape for the printed line: the word tokens resolved
    against the engines' words, the positional tokens kept."""
    pieces = []
    for value in args:
        text = str(value)
        if text in ("{report}", "{findings}"):
            pieces.append(text)
            continue
        name = None
        if "{" in text:
            # resolve every {engine.group.word} reference, keep
            # {sample} / {out}
            out_text = ""
            rest = text
            while rest:
                open_mark = rest.find("{")
                if open_mark == -1:
                    out_text += rest
                    break
                close = rest.find("}", open_mark)
                if close == -1:
                    out_text += rest
                    break
                out_text += rest[:open_mark]
                token = rest[open_mark + 1:close]
                if token in ("sample", "out"):
                    out_text += "{%s}" % token
                else:
                    resolved = words
                    for part in token.split("."):
                        resolved = resolved.get(part) \
                            if isinstance(resolved, dict) else None
                    if not isinstance(resolved, str):
                        resolved = token
                    out_text += resolved
                rest = rest[close + 1:]
            name = out_text
        else:
            name = text
        pieces.append(name)
    return " ".join(pieces)


def _lookup(data, key: str):
    """One value of the engine's JSON by a dot path (the segments name
    dict keys; integer segments index lists)."""
    value = data
    for part in key.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list):
            try:
                value = value[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return value


def _summary(engine: str, data) -> str:
    """One line: the engine call's result summary (closed words and
    counts only, never a body text)."""
    if not isinstance(data, dict):
        return ""
    if engine == "lens":
        if data.get("kind") == "folder":
            totals = data.get("totals", {})
            return "files=%(files)s states=%(states)s" % totals
        states = data.get("h_states", {})
        active = [key for key in sorted(states) if states[key]]
        mask = data.get("mask", "")
        return "mask=%s states=%s" % (mask, ",".join(active) or "none")
    if engine == "redact":
        if "docx" in data:
            # the single-document receipt: the Word fields replace the
            # folder totals
            docx = data.get("docx", {})
            return ("total_redactions=%(total_redactions)s "
                    "removed_comments=%(removed_comments)s "
                    "emptied_properties=%(emptied_properties)s"
                    % {"total_redactions": data.get("total_redactions"),
                       "removed_comments": docx.get("removed_comments"),
                       "emptied_properties":
                           docx.get("emptied_properties")})
        totals = data.get("totals", {})
        return ("files=%(files)s redactions=%(redactions)s "
                "skipped_files=%(skipped_files)s "
                "skipped_hidden_dirs=%(skipped_hidden_dirs)s "
                "name_matches=%(name_matches)s" % totals)
    if engine == "crowd":
        if "one_match_permille" in data:
            # the link findings: the join's own counts
            return ("public_records=%(public_records)s "
                    "external_records=%(external_records)s "
                    "one_match_permille=%(one_match_permille)s"
                    % {"public_records": data.get("public_records"),
                       "external_records": data.get("external_records"),
                       "one_match_permille":
                           data.get("one_match_permille")})
        if "status" in data and "records" in data:
            return ("status=%(status)s records=%(records)s "
                    "classes=%(classes)s smallest_class=%(smallest_class)s "
                    "unique_rows=%(unique_rows)s"
                    % {"status": data.get("status"),
                       "records": data.get("records"),
                       "classes": data.get("classes"),
                       "smallest_class": data.get("smallest_class"),
                       "unique_rows": data.get("unique_rows")})
        result = data.get("result", {})
        return ("status=%(status)s records_out=%(records_out)s "
                "suppressed=%(suppressed)s"
                % {"status": data.get("status"),
                   "records_out": result.get("records_out"),
                   "suppressed": result.get("suppressed")})
    if engine == "seal":
        summary = data.get("summary", {})
        return ("kind=%(kind)s items=%(items)s skipped=%(skipped)s "
                "overall_sha256=%(overall)s"
                % {"kind": data.get("kind"),
                   "items": summary.get("items"),
                   "skipped": summary.get("skipped"),
                   "overall": str(summary.get("overall_sha256", ""))[:12]})
    return ""


def _print_step_header(out, index, total, step, words):
    line = "[%d/%d] %s" % (index, total,
                           words.get(step.get("title", ""), ""))
    out.write(line + "\n")
    desc = words.get(step.get("desc", ""), "")
    if desc:
        out.write("    %s\n" % desc)


def _show_file(out, path: Path, label: str, lang: str) -> bool:
    """Print one file's body (the bundled sample is fictional, so the
    bodies may ride the output).  Text files only; anything that does
    not decode as UTF-8 prints one line with its size instead."""
    words = i18n.ui(lang)
    try:
        body = path.read_bytes().decode("utf-8")
    except (UnicodeDecodeError, OSError):
        out.write("    %s: %s (%d bytes)\n"
                  % (label, words["show.binary"],
                     path.stat().st_size if path.exists() else 0))
        return False
    lines = body.rstrip("\n").split("\n")
    out.write("    %s:\n" % label)
    for line in lines:
        out.write("      %s\n" % line)
    return True


def run_scenario(scenario_id: str, out_dir, lang=None,
                 data_root=None) -> int:
    """Run one scenario end to end.  Returns the exit code: 0 when
    every step matched, 1 when a step stopped the run, 2 when the
    folder or the data could not be used.  ``data_root`` points the
    loader at another data folder for this one call (the tests use it
    for a broken sample); the loader's root is restored afterwards."""
    previous_root = None
    if data_root is not None:
        previous_root = scenarios.data_root()
        scenarios.set_data_root(data_root)
    try:
        return _run_scenario(scenario_id, out_dir, lang)
    finally:
        if previous_root is not None:
            scenarios.set_data_root(previous_root)


def _run_scenario(scenario_id: str, out_dir, lang=None) -> int:
    lang = i18n.normalize(lang)
    words = i18n.ui(lang)
    out_dir = Path(out_dir)
    if out_dir.exists():
        print(words["run.exists"] % out_dir, file=sys.stderr)
        return 2
    try:
        scenario = scenarios.load(scenario_id)
    except FileNotFoundError:
        print(words["run.unknown"] % scenario_id, file=sys.stderr)
        return 2
    text_words = i18n.scenario_texts(scenario_id, lang)
    try:
        vocab = engines.vocab()
    except engines.EngineError as exc:
        print(words["engine.missing"] % exc, file=sys.stderr)
        return 2
    findings = scenarios.validate(scenario, vocab)
    if findings:
        for finding in findings:
            print(words["run.invalid"] % (scenario_id, finding),
                  file=sys.stderr)
        return 2
    sample_source = scenarios.data_root() / "sample" \
        / scenarios.sample_folder(scenario)
    shutil.copytree(sample_source, out_dir)
    steps = scenario["steps"]
    out = sys.stdout
    out.write("# %s %s\n" % (scenario_id, text_words.get("title", "")))
    about = text_words.get("about", "")
    if about:
        out.write("%s\n" % about)
    last_data = None
    last_engine = None
    for index, step in enumerate(steps, start=1):
        kind = step.get("kind")
        if kind == "say":
            out.write("[%d/%d] %s\n"
                      % (index, len(steps),
                         text_words.get(step["key"], "")))
            continue
        if kind == "run":
            _print_step_header(out, index, len(steps), step, text_words)
            out.write("    %s %s\n"
                      % (words["run.call"],
                         _display_args(step["args"], vocab)))
            try:
                args = engines.resolve_tokens(step["args"],
                                              sample_root=out_dir,
                                              out_root=out_dir,
                                              words=vocab)
            except ValueError as exc:
                out.write("    %s: %s\n" % (words["run.error"], exc))
                return 1
            try:
                code, data = engines.call(step["engine"], args,
                                          sample_root=out_dir,
                                          out_root=out_dir)
            except engines.EngineError as exc:
                out.write("    %s: %s\n" % (words["run.error"], exc))
                return 1
            expected = step.get("expect_rc", 0)
            out.write("    %s: %s\n"
                      % (words["run.point"], _summary(step["engine"],
                                                      data)))
            if code != expected:
                out.write("    %s: %s (expect_rc=%s, rc=%d)\n"
                          % (words["check.mismatch"],
                             words["run.rc"], expected, code))
                return 1
            last_data = data
            last_engine = step["engine"]
            continue
        if kind == "show":
            _print_step_header(out, index, len(steps), step, text_words)
            before = scenarios.data_root() / "sample" \
                / scenarios.sample_folder(scenario) / step["file"]
            if step.get("output"):
                after = Path(engines.resolve_tokens(
                    [step["output"]], sample_root=out_dir,
                    out_root=out_dir, words=vocab)[0])
            else:
                after = out_dir / step["file"]
            _show_file(out, before, words["show.before"], lang)
            _show_file(out, after, words["show.after"], lang)
            continue
        if kind == "check":
            label = text_words.get(step.get("label", ""), "")
            expected = step.get("equals")
            if isinstance(expected, str):
                try:
                    expected = engines.resolve_tokens(
                        [expected], sample_root=out_dir, out_root=out_dir,
                        words=vocab)[0]
                except ValueError as exc:
                    out.write("    %s: %s\n" % (words["run.error"], exc))
                    return 1
            actual = _lookup(last_data, step["key"]) \
                if last_data is not None else None
            if actual == expected and (last_engine is not None
                                       or expected is None):
                out.write("[%d/%d] %s: %s (%s == %s)\n"
                          % (index, len(steps), label, words["check.ok"],
                             step["key"], json.dumps(expected,
                                                     ensure_ascii=False)))
                continue
            out.write("[%d/%d] %s: %s %s\n"
                      % (index, len(steps), label, words["check.mismatch"],
                         words["check.line"] % (
                             json.dumps(expected, ensure_ascii=False),
                             json.dumps(actual, ensure_ascii=False))))
            return 1
    out.write(words["run.done"] % scenario_id)
    out.write("\n")
    return 0
