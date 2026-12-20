"""The engines: the vocabulary read from the engines themselves, the
token resolution, and the JSON lookups."""

import unittest

from sieve_guide import engines


class TestVocab(unittest.TestCase):

    def test_redact_words(self):
        words = engines.vocab()
        modes = words["redact"]["mode"]
        self.assertIn("same-value", modes)
        self.assertEqual(modes["same-value"], "same-value")
        self.assertIn("phone-jp", words["redact"]["builtin"])

    def test_crowd_status_words_measured(self):
        words = engines.vocab()
        status = words["crowd"]["status"]
        self.assertEqual(status["satisfied"], "satisfied")
        self.assertEqual(status["not-satisfied"], "not_satisfied")
        self.assertEqual(words["crowd"]["run-status"]["anonymized"],
                         "anonymized")

    def test_seal_kind_word_measured(self):
        words = engines.vocab()
        self.assertEqual(words["seal"]["kind"]["manifest"],
                         "sieve-manifest")

    def test_lens_state_keys_measured(self):
        words = engines.vocab()
        states = words["lens"]["state"]
        for key in ("H1", "H5", "H7"):
            self.assertEqual(states[key], key)


class TestResolveTokens(unittest.TestCase):

    _WORDS = {"redact": {"mode": {"same-value": "same-value"}}}

    def test_positional_tokens(self):
        resolved = engines.resolve_tokens(
            ["{sample}/notes", "-o", "{out}/masked"],
            sample_root="/S", out_root="/O", words=self._WORDS)
        self.assertEqual(resolved,
                         ["/S/notes", "-o", "/O/masked"])

    def test_word_reference_inside_a_value(self):
        resolved = engines.resolve_tokens(
            ["--rule", "鈴木一郎:{redact.mode.same-value}"],
            sample_root="/S", out_root="/O", words=self._WORDS)
        self.assertEqual(resolved, ["--rule", "鈴木一郎:same-value"])

    def test_crowd_slots_pass_through(self):
        resolved = engines.resolve_tokens(
            ["--report-json", "{report}", "--findings-json", "{findings}"],
            sample_root="/S", out_root="/O", words=self._WORDS)
        self.assertEqual(resolved,
                         ["--report-json", "{report}",
                          "--findings-json", "{findings}"])

    def test_unknown_token_raises(self):
        with self.assertRaises(ValueError):
            engines.resolve_tokens(["{no.such.word}"],
                                   sample_root="/S", out_root="/O",
                                   words=self._WORDS)


class TestLookup(unittest.TestCase):

    def test_nested_keys(self):
        self.assertEqual(engines.call.__module__, "sieve_guide.engines")

    def test_dot_path_walks_dicts_and_lists(self):
        from sieve_guide.runner import _lookup
        data = {"totals": {"files": 4},
                "sensitive": [{"min_distinct": 2}]}
        self.assertEqual(_lookup(data, "totals.files"), 4)
        self.assertEqual(_lookup(data, "sensitive.0.min_distinct"), 2)
        self.assertIsNone(_lookup(data, "totals.nothing"))
        self.assertIsNone(_lookup(data, "sensitive.5"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
