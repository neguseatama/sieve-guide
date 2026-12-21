"""The ``--self-check`` auxiliary command: the bundled scenarios, the
bundled samples and the bundled words all resolve, every step's kind
and arguments fit the engines' vocabulary, and the words carry both
languages.  The exit contract is 0 (all matched) / 1 (a difference) /
2 (the check could not run)."""

import json
import sys

from . import engines, i18n, scenarios


def _check_texts(scenario: dict, findings: list) -> None:
    """Both languages carry every key the scenario names."""
    for lang in i18n.LANGS:
        findings.extend(scenarios.validate_texts(scenario, lang))


def run_self_check(lang=None) -> int:
    del lang  # the check reports in both languages' terms, not a UI
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass  # an embedded non-console stream has no reconfigure
    print("sieve-guide self-check")
    findings = []
    root = scenarios.data_root()
    if not (root / "scenarios").is_dir() or not (root / "texts").is_dir():
        print("  the bundled data folder is incomplete: %s" % root)
        return 2
    try:
        vocab = engines.vocab()
    except engines.EngineError as exc:
        print("  the engines could not run: %s" % exc)
        return 2
    ids = scenarios.scenario_ids()
    if not ids:
        print("  no scenario rides in the bundled data folder")
        return 1
    for scenario_id in ids:
        try:
            scenario = scenarios.load(scenario_id)
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            findings.append("%s: unreadable (%s)" % (scenario_id, exc))
            continue
        if "id" not in scenario:
            findings.append("%s: id missing" % scenario_id)
        for lang in i18n.LANGS:
            words = None
            try:
                words = scenarios.texts(scenario_id, lang)
            except FileNotFoundError:
                findings.append("%s: texts/%s.%s.json missing"
                                % (scenario_id, scenario_id, lang))
            if words is not None and "title" not in words:
                findings.append("%s: title missing (%s)"
                                % (scenario_id, lang))
        findings.extend("%s: %s" % (scenario_id, finding)
                        for finding in scenarios.validate(scenario, vocab))
        _check_texts(scenario, findings)
        sample_root = root / "sample" / scenarios.sample_folder(scenario)
        if not sample_root.is_dir():
            findings.append("%s: the bundled sample folder is missing"
                            % scenario_id)
        else:
            findings.extend(
                "%s: the sample file is missing: %s"
                % (scenario_id, rel)
                for rel in scenarios.sample_paths_complete(
                    scenario, sample_root))
    if findings:
        for finding in findings:
            print("  %s" % finding)
        return 1
    print("  %d scenarios, the samples and both languages' words "
          "resolve" % len(ids))
    return 0
