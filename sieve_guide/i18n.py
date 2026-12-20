"""The display language: the default from the environment's locale,
the words from the bundled text files."""

import os

LANGS = ("ja", "en")

_FALLBACK = "en"


def default_lang() -> str:
    """The environment's locale, reduced to ``ja`` or ``en`` (the
    LC_ALL, LC_MESSAGES and LANG variables, in that order; anything
    that does not start with ``ja`` reads as ``en``)."""
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(name)
        if value:
            if value.lower().startswith("ja"):
                return "ja"
            return "en"
    return _FALLBACK


def normalize(lang) -> str:
    """``ja`` or ``en`` (the only languages the command speaks)."""
    if lang in LANGS:
        return lang
    return default_lang()


def ui(lang: str) -> dict:
    """The command's own words."""
    from . import scenarios
    return scenarios.ui_words(lang)


def scenario_texts(scenario_id: str, lang: str) -> dict:
    """One scenario's words."""
    from . import scenarios
    return scenarios.texts(scenario_id, lang)
