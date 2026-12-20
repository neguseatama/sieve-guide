"""The scenario loader: the closed step kinds, the text keys, and the
word references."""

import json
import unittest
from pathlib import Path

from sieve_guide import scenarios

_ROOT = Path(__file__).resolve().parent.parent


class TestScenarioIds(unittest.TestCase):

    def test_the_bundled_ids(self):
        self.assertEqual(
            scenarios.scenario_ids(),
            ["external-table-link", "first-3-minutes",
             "office-hidden-content", "pre-publication-check"])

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

    def test_sample_folder_names_the_sample(self):
        # the header's sample value names the folder under data/sample/
        # (0.2.0); the scenarios without one read welcome
        self.assertEqual(
            scenarios.sample_folder(scenarios.load("first-3-minutes")),
            "welcome")
        self.assertEqual(
            scenarios.sample_folder(scenarios.load("pre-publication-check")),
            "welcome")
        self.assertEqual(
            scenarios.sample_folder(scenarios.load("office-hidden-content")),
            "office")
        self.assertEqual(
            scenarios.sample_folder(scenarios.load("external-table-link")),
            "linkage")

    def test_sample_paths_of_the_bundled_scenarios(self):
        root = scenarios.data_root() / "sample"
        for scenario_id in scenarios.scenario_ids():
            scenario = scenarios.load(scenario_id)
            self.assertEqual(
                scenarios.sample_paths_complete(
                    scenario, root / scenarios.sample_folder(scenario)),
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


class TestJapaneseWords(unittest.TestCase):
    """The bundled Japanese words carry no simplified-Chinese character
    and no Chinese-style word (0.1.1).  Two layers: a character that
    Japanese text does not use fails cp932, and the closed lists below
    name the simplified characters that cp932 still encodes and the
    Chinese-style words already found.  A new find joins its list."""

    # simplified-Chinese-only characters that cp932 still encodes, with
    # the Japanese form they stand in for
    _FORBIDDEN_CHARS = {"收": "収", "无": "無", "并": "並",
                        "后": "後", "个": "個"}

    # Chinese-style words (their characters are Japanese): the word and
    # what the guide's Japanese says instead
    _FORBIDDEN_WORDS = {"収据": "処理記録"}

    def _ja_strings(self):
        root = scenarios.data_root()
        rows = []
        for path in sorted((root / "texts").glob("*.ja.json")):
            for key, value in json.loads(
                    path.read_text(encoding="utf-8")).items():
                rows.append(("%s:%s" % (path.name, key), value))
        for path in sorted((root / "scenarios").glob("*.json")):
            title = json.loads(path.read_text(encoding="utf-8")) \
                .get("title", {}).get("ja")
            if title:
                rows.append(("%s:title.ja" % path.name, title))
        return rows

    def test_no_simplified_character(self):
        findings = []
        for where, text in self._ja_strings():
            for ch in text:
                if ch in self._FORBIDDEN_CHARS:
                    findings.append("%s: %s (the Japanese form is %s)"
                                    % (where, ch,
                                       self._FORBIDDEN_CHARS[ch]))
                    continue
                try:
                    ch.encode("cp932")
                except UnicodeEncodeError:
                    findings.append("%s: %s (U+%04X, not a character "
                                    "Japanese text uses)"
                                    % (where, ch, ord(ch)))
        self.assertEqual(findings, [])

    def test_no_chinese_style_word(self):
        findings = []
        for where, text in self._ja_strings():
            for word, instead in self._FORBIDDEN_WORDS.items():
                if word in text:
                    findings.append("%s: %s (say %s instead)"
                                    % (where, word, instead))
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
