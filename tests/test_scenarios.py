"""The scenario loader: the closed step kinds, the text keys, and the
word references."""

import json
import unittest
from pathlib import Path

from sieve_guide import scenarios

_ROOT = Path(__file__).resolve().parent.parent


class TestScenarioIds(unittest.TestCase):

    def test_the_two_bundled_ids(self):
        self.assertEqual(scenarios.scenario_ids(),
                         ["first-3-minutes", "pre-publication-check"])

    def test_load_returns_steps(self):
        scenario = scenarios.load("first-3-minutes")
        self.assertEqual(scenario["id"], "first-3-minutes")
        self.assertTrue(scenario["steps"])
        for step in scenario["steps"]:
            self.assertIn(step["kind"], scenarios.STEP_KINDS)

    def test_load_unknown_id_raises(self):
        with self.assertRaises(FileNotFoundError):
            scenarios.load("no-such-scenario")


class TestValidate(unittest.TestCase):

    def test_both_bundled_scenarios_pass(self):
        words = {"lens": {}, "redact": {"mode": {"same-value":
                                                 "same-value"}},
                 "crowd": {}, "seal": {}}
        for scenario_id in scenarios.scenario_ids():
            self.assertEqual(
                scenarios.validate(scenarios.load(scenario_id), words),
                [], scenario_id)

    def test_unknown_kind_is_reported(self):
        scenario = {"id": "x", "steps": [{"kind": "pause"}]}
        findings = scenarios.validate(scenario, {})
        self.assertEqual(len(findings), 1)
        self.assertIn("outside the closed set", findings[0])

    def test_check_needs_a_run_before_it(self):
        scenario = {"id": "x", "steps": [{"kind": "check", "key": "k",
                                          "equals": 1, "label": "l"}]}
        findings = scenarios.validate(scenario, {})
        self.assertTrue(any("no run before it" in finding
                            for finding in findings))

    def test_unknown_engine_and_word_are_reported(self):
        words = {"redact": {"mode": {}}}
        scenario = {"id": "x", "steps": [
            {"kind": "run", "engine": "probe", "args": []}]}
        self.assertTrue(any("engine" in finding for finding in
                            scenarios.validate(scenario, words)))
        scenario = {"id": "x", "steps": [
            {"kind": "run", "engine": "redact",
             "args": ["--rule", "p:{redact.mode.no-such}"],
             "title": "t", "desc": "d"}]}
        findings = scenarios.validate(scenario, words)
        self.assertTrue(any("does not resolve" in finding
                            for finding in findings))

    def test_sample_paths_of_the_bundled_scenarios(self):
        sample_root = scenarios.data_root() / "sample" / "welcome"
        for scenario_id in scenarios.scenario_ids():
            self.assertEqual(
                scenarios.sample_paths_complete(
                    scenarios.load(scenario_id), sample_root),
                [], scenario_id)


class TestTexts(unittest.TestCase):

    def test_both_languages_carry_every_key(self):
        for scenario_id in scenarios.scenario_ids():
            scenario = scenarios.load(scenario_id)
            keys = scenarios.text_keys(scenario)
            for lang in ("ja", "en"):
                words = scenarios.texts(scenario_id, lang)
                missing = [key for key in keys if key not in words]
                self.assertEqual(missing, [], "%s %s" % (scenario_id,
                                                         lang))

    def test_validate_texts_reports_the_missing_key(self):
        scenario = scenarios.load("first-3-minutes")
        self.assertEqual(scenarios.validate_texts(scenario, "ja"), [])
        # a temp data root with one word dropped
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(scenarios.data_root(), root / "data")
            words_path = (root / "data" / "texts"
                          / "first-3-minutes.ja.json")
            words = json.loads(words_path.read_text(encoding="utf-8"))
            del words["intro"]
            words_path.write_text(json.dumps(words, ensure_ascii=False,
                                             indent=1) + "\n",
                                  encoding="utf-8")
            scenarios.set_data_root(root / "data")
            try:
                findings = scenarios.validate_texts(scenario, "ja")
            finally:
                scenarios.set_data_root(
                    _ROOT / "sieve_guide" / "data")
            self.assertEqual(findings, ["intro: key missing (ja)"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
