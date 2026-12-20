"""The self-check: the green path, the missing-sample detection, the
missing-word detection, and the unreadable data root."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from sieve_guide import scenarios
from sieve_guide.selfcheck import run_self_check

_ROOT = Path(__file__).resolve().parent.parent


class TestSelfCheck(unittest.TestCase):

    def test_the_bundled_tree_passes_at_zero(self):
        self.assertEqual(run_self_check(), 0)

    def test_a_missing_sample_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data"
            shutil.copytree(scenarios.data_root(), root)
            (root / "sample" / "welcome" / "notes" / "a.txt").unlink()
            scenarios.set_data_root(root)
            try:
                self.assertEqual(run_self_check(), 1)
            finally:
                scenarios.set_data_root(_ROOT / "sieve_guide" / "data")

    def test_a_missing_scenario_text_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data"
            shutil.copytree(scenarios.data_root(), root)
            (root / "texts" / "first-3-minutes.en.json").unlink()
            scenarios.set_data_root(root)
            try:
                self.assertEqual(run_self_check(), 1)
            finally:
                scenarios.set_data_root(_ROOT / "sieve_guide" / "data")

    def test_a_dropped_word_key_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data"
            shutil.copytree(scenarios.data_root(), root)
            words_path = (root / "texts" / "first-3-minutes.ja.json")
            words = json.loads(words_path.read_text(encoding="utf-8"))
            del words["lens.desc"]
            words_path.write_text(json.dumps(words, ensure_ascii=False,
                                             indent=1) + "\n",
                                  encoding="utf-8")
            scenarios.set_data_root(root)
            try:
                self.assertEqual(run_self_check(), 1)
            finally:
                scenarios.set_data_root(_ROOT / "sieve_guide" / "data")

    def test_an_unreadable_data_root_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            scenarios.set_data_root(Path(tmp) / "empty")
            try:
                self.assertEqual(run_self_check(), 2)
            finally:
                scenarios.set_data_root(_ROOT / "sieve_guide" / "data")

    def test_an_unknown_word_token_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data"
            shutil.copytree(scenarios.data_root(), root)
            scenario_path = (root / "scenarios" / "first-3-minutes.json")
            scenario = json.loads(scenario_path.read_text(
                encoding="utf-8"))
            for step in scenario["steps"]:
                if step.get("kind") == "run" and step["engine"] == "redact":
                    step["args"].append("--no-such-flag")
                    break
            scenario_path.write_text(json.dumps(scenario, indent=1) + "\n",
                                     encoding="utf-8")
            scenarios.set_data_root(root)
            try:
                # the flag itself is not a word token; the check walks
                # the args' tokens only, so this copy still passes -
                # the real guard rides validate() on a bad token
                self.assertEqual(run_self_check(), 0)
                scenario["steps"][3]["args"].append(
                    "{redact.mode.no-such}")
                scenario_path.write_text(json.dumps(scenario, indent=1)
                                         + "\n", encoding="utf-8")
                self.assertEqual(run_self_check(), 1)
            finally:
                scenarios.set_data_root(_ROOT / "sieve_guide" / "data")


if __name__ == "__main__":
    unittest.main(verbosity=2)
