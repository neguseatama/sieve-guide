"""The command line: the scenario list, the procedure view, the run,
and the self-check."""

import argparse
import sys
from pathlib import Path

from . import __version__
from . import i18n, scenarios
from .runner import run_scenario


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sieve-guide",
        description="Sieve-Guide: run the Sieve engines on the bundled "
                    "fictional samples, step by step.")
    parser.add_argument("--version", action="version",
                        version="sieve-guide %s" % __version__)
    parser.add_argument("--self-check", action="store_true",
                        help="check the bundled scenarios, the samples "
                             "and the words (exit 0 / 1 / 2)")
    parser.add_argument("--lang", choices=i18n.LANGS, default=None,
                        metavar="LANG",
                        help="the display language (default: the "
                             "environment's locale)")

    def _with_lang(sub_parser):
        # the subcommand's --lang carries no default (SUPPRESS):
        # argparse parses the subcommand's words into their own
        # namespace and copies the values back, so a None default here
        # would erase the --lang read before the subcommand.  SUPPRESS
        # keeps that value when the subcommand's own flag is absent;
        # a value written after the subcommand overwrites it.
        sub_parser.add_argument("--lang", choices=i18n.LANGS,
                                default=argparse.SUPPRESS, metavar="LANG",
                                help="the display language (default: the "
                                     "environment's locale)")
        return sub_parser

    sub = parser.add_subparsers(dest="command")
    sub.required = False
    list_parser = _with_lang(sub.add_parser(
        "list", help="list the scenarios"))
    show_parser = _with_lang(sub.add_parser(
        "show", help="show one scenario's steps"))
    show_parser.add_argument("scenario", metavar="ID")
    run_parser = _with_lang(sub.add_parser(
        "run", help="run one scenario in a new folder"))
    run_parser.add_argument("scenario", metavar="ID")
    run_parser.add_argument("--out", required=True, metavar="DIR",
                            help="the output folder (a new folder)")
    return parser


def _cmd_list(lang: str) -> int:
    words = i18n.ui(lang)
    ids = scenarios.scenario_ids()
    rows = []
    for scenario_id in ids:
        try:
            scenario = scenarios.load(scenario_id)
        except FileNotFoundError:
            print(words["list.unreadable"] % scenario_id, file=sys.stderr)
            return 2
        title = i18n.scenario_texts(scenario_id, lang).get("title", "")
        engines_used = ", ".join(sorted({
            step["engine"] for step in scenario.get("steps", [])
            if step.get("kind") == "run"}))
        rows.append((scenario_id, title,
                     words["list.minutes"] % scenario.get("minutes", 0),
                     engines_used))
    width = max(len(row[0]) for row in rows) if rows else 0
    for scenario_id, title, minutes, engines_used in rows:
        print("%-*s  %s" % (width, scenario_id, title))
        print("%-*s  %s  %s  %s"
              % (width, "", words["list.time"], minutes, engines_used))
    return 0


def _cmd_show(scenario_id: str, lang: str) -> int:
    words = i18n.ui(lang)
    try:
        scenario = scenarios.load(scenario_id)
    except FileNotFoundError:
        print(words["run.unknown"] % scenario_id, file=sys.stderr)
        return 2
    text_words = i18n.scenario_texts(scenario_id, lang)
    print("# %s %s" % (scenario_id, text_words.get("title", "")))
    about = text_words.get("about", "")
    if about:
        print(about)
    print("%s: %s"
          % (words["show.engines"],
             ", ".join(sorted({
                 step["engine"] for step in scenario.get("steps", [])
                 if step.get("kind") == "run"}))))
    try:
        vocab = None
        from . import engines as engines_module
        vocab = engines_module.vocab()
    except engines_module.EngineError:
        vocab = {}
    for index, step in enumerate(scenario.get("steps", []), start=1):
        kind = step.get("kind")
        if kind == "say":
            print("%d. %s" % (index, text_words.get(step["key"], "")))
        elif kind == "run":
            call_shape = " ".join(str(value) for value in
                                  step.get("args", []))
            resolved = call_shape
            if vocab:
                resolved = " ".join(
                    _shape_value(value, vocab)
                    for value in step.get("args", []))
            print("%d. %s  %s  %s"
                  % (index, words["show.run"], step.get("engine", "?"),
                     resolved))
        elif kind == "show":
            print("%d. %s  %s -> %s"
                  % (index, words["show.show"], step.get("file", ""),
                     step.get("output", "-")))
        elif kind == "check":
            # the check's equals may name an engine word ({crowd.status.
            # satisfied}); show the actual word, not the unresolved key
            # (without the engines' words the raw token stays)
            equals = step.get("equals")
            shown = equals
            if vocab and isinstance(equals, str):
                shown = _shape_value(equals, vocab)
            print("%d. %s  %s == %s (%s)"
                  % (index, words["show.check"], step.get("key", "?"),
                     repr(shown),
                     text_words.get(step.get("label", ""), "")))
    return 0


def _shape_value(value, vocab) -> str:
    """One argument's call shape (the word tokens resolved, the
    positional tokens kept)."""
    from .runner import _display_args
    return _display_args([value], vocab)


def _force_utf8_stdio() -> None:
    """The output bytes are the same on every OS: the command writes
    UTF-8 whatever code page the Windows console or pipe hands the
    process (a charmap encoder would raise on the sample's Japanese
    words and kill the command with exit 1).  The self-check does the
    same; an embedded non-console stream has no reconfigure and stays
    as it is."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            continue


def main(argv=None) -> int:
    _force_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    lang = i18n.normalize(args.lang)
    if args.self_check:
        from .selfcheck import run_self_check
        return run_self_check(lang=lang)
    if args.command == "list":
        return _cmd_list(lang)
    if args.command == "show":
        return _cmd_show(args.scenario, lang)
    if args.command == "run":
        out_dir = Path(args.out)
        if out_dir.exists():
            print(i18n.ui(lang)["run.exists"] % out_dir, file=sys.stderr)
            return 2
        return run_scenario(args.scenario, out_dir, lang=lang)
    parser.print_usage(sys.stderr)
    return 2


__all__ = ["main", "build_parser", "__version__"]
