"""Internationalisation and localisation helpers.

Inspired by Qt's ``tr()`` + ``QTranslator``. Provides:

- :func:`tr` — translate a string in the active language.
- :func:`set_language` / :func:`get_language` — switch between languages.
- :class:`Translator` — loads ``.po`` / ``.json`` catalogues.
- :func:`format_number` / :func:`format_date` — locale-aware
  formatters that fall back to Python's :mod:`locale` if Babel is
  not installed.
- :func:`available_languages` — list of supported languages.

Translation catalogues are plain Python dicts. A builtin ``en`` catalogue
ships with the most common UI strings so ``tr()`` never returns the
key.
"""

from __future__ import annotations

import contextlib
import datetime as _dt
import gettext as _gettext
import json as _json
import locale as _locale
import os
import pathlib as _pathlib
import threading
from collections.abc import Callable

_BUILTIN_EN: dict[str, str] = {
    "OK": "OK",
    "Cancel": "Cancel",
    "Apply": "Apply",
    "Save": "Save",
    "Open": "Open",
    "Close": "Close",
    "Yes": "Yes",
    "No": "No",
    "Help": "Help",
    "About": "About",
    "File": "File",
    "Edit": "Edit",
    "View": "View",
    "Tools": "Tools",
    "Window": "Window",
    "Settings": "Settings",
    "Search": "Search",
    "Cut": "Cut",
    "Copy": "Copy",
    "Paste": "Paste",
    "Undo": "Undo",
    "Redo": "Redo",
    "Loading": "Loading…",
    "Error": "Error",
    "Warning": "Warning",
    "Information": "Information",
    "Confirm": "Confirm",
    "Submit": "Submit",
    "Reset": "Reset",
    "Add": "Add",
    "Remove": "Remove",
    "Delete": "Delete",
    "Cancel_Confirm": "Are you sure?",
    "Success": "Success",
    "Failed": "Failed",
}


_TRANSLATORS: dict[str, dict[str, str]] = {"en": dict(_BUILTIN_EN)}
_CURRENT_LANG: str = "en"
_NULL: Callable[[str], str] = _gettext.NullTranslations().gettext

# Thread-safe locale handling: locale.setlocale() is process-global and not thread-safe.
# Use a lock to serialize access and thread-local storage to cache per-thread locale.
_locale_lock = threading.Lock()
_locale_cache: dict[str, str] = {}  # lang -> locale_name
_thread_locale = threading.local()


def available_languages() -> list[str]:
    """Return the list of loaded language codes."""
    return sorted(_TRANSLATORS.keys())


def get_language() -> str:
    return _CURRENT_LANG


def set_language(lang: str) -> None:
    """Switch to ``lang``. Falls back to English if unknown."""
    global _CURRENT_LANG
    _CURRENT_LANG = lang if lang in _TRANSLATORS else "en"


def tr(message: str, /, *, lang: str | None = None) -> str:
    """Translate ``message`` in the active (or given) language.

    Args:
        message: the source string (English by convention).
        lang: optional explicit language; if ``None``, the current
            language is used.

    Returns:
        The translated string, or the original if no translation exists.
    """
    lang = lang or _CURRENT_LANG
    if lang == "en":
        return message
    catalog = _TRANSLATORS.get(lang, {})
    return catalog.get(message, message)


def _(message: str) -> str:
    """Shorthand alias for :func:`tr` — matches gettext convention."""
    return tr(message)


class Translator:
    """Loads a translation catalogue and merges it into the active set.

    Supports two simple formats:

    - **JSON**::

        {
          "Cancel": "Cancelar",
          "Save": "Guardar",
          ...
        }

    - **gettext-style ``.mo``** is supported by the standard library if
      available. The ``.mo`` file is read from disk and wrapped via
      :func:`_gettext.GNUTranslations`.
    """

    def __init__(self, lang: str) -> None:
        self.lang = lang

    def load_json(self, path: str) -> int:
        """Load a JSON translation file. Returns number of strings loaded."""
        import json

        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return self.load_dict(data)

    def load_mo(self, path: str) -> int:
        """Load a ``.mo`` translation file. Returns number of strings loaded."""
        with open(path, "rb") as f:
            trans = _gettext.GNUTranslations(f)
        count = 0
        catalog = _TRANSLATORS.setdefault(self.lang, {})
        # GNUTranslations stores entries in a private ``_catalog`` dict; we
        # iterate it to extract only str->str pairs. The attribute is private
        # but stable across all cpython versions.
        mo_catalog: dict[object, object] = getattr(trans, "_catalog", {})
        for key, val in mo_catalog.items():
            if isinstance(key, str) and isinstance(val, str):
                catalog[key] = val
                count += 1
        return count

    def load_dict(self, mapping: dict[str, str]) -> int:
        """Merge ``mapping`` into the active catalogue for this lang."""
        catalog = _TRANSLATORS.setdefault(self.lang, {})
        catalog.update(mapping)
        return len(mapping)

    def unload(self) -> None:
        """Forget all loaded translations for this language."""
        _TRANSLATORS.pop(self.lang, None)


@contextlib.contextmanager
def use_language(lang: str):
    """Context manager that temporarily switches language for the block."""
    global _CURRENT_LANG
    prev = _CURRENT_LANG
    set_language(lang)
    try:
        yield
    finally:
        set_language(prev)


# ── Auto-load builtin catalogues ───────────────────────────────────────

_LOCALES_DIR = _pathlib.Path(__file__).parent / "locales"
_LANG_TO_LOCALE: dict[str, str] = {
    "en": "en_US.UTF-8",
    "es": "es_ES.UTF-8",
    "fr": "fr_FR.UTF-8",
    "de": "de_DE.UTF-8",
    "pt_BR": "pt_BR.UTF-8",
    "zh_CN": "zh_CN.UTF-8",
    "ja": "ja_JP.UTF-8",
    "ru": "ru_RU.UTF-8",
}

for _p in sorted(_LOCALES_DIR.glob("*.json")):
    _lang = _p.stem
    try:
        with open(_p, encoding="utf-8") as _f:
            _data = _json.load(_f)
        _TRANSLATORS.setdefault(_lang, {}).update(_data)
    except Exception as e:
        import warnings

        warnings.warn(f"Failed to load i18n catalog '{_p}': {e}", RuntimeWarning, stacklevel=2)


def _set_locale(category: int, lang: str) -> bool:
    """Thread-safe locale setter. Returns True if locale was set successfully."""
    locale_name = _LANG_TO_LOCALE.get(lang, "en_US.UTF-8")
    # Check thread-local cache first
    cached = getattr(_thread_locale, "locale", {})
    if cached.get(category) == locale_name:
        return True
    with _locale_lock:
        try:
            _locale.setlocale(category, locale_name)
            # Update thread-local cache
            cached[category] = locale_name
            _thread_locale.locale = cached
            return True
        except (_locale.Error, ValueError):
            return False


def format_number(
    value: float,
    *,
    decimals: int = 2,
    thousands_sep: bool = True,
    lang: str | None = None,
) -> str:
    """Format a number using the current (or given) language locale."""
    lang = lang or _CURRENT_LANG
    if thousands_sep and _set_locale(_locale.LC_NUMERIC, lang):
        return _locale.format_string(f"%.{decimals}f", value, grouping=True)
    return f"{value:,.{decimals}f}" if thousands_sep else f"{value:.{decimals}f}"


def format_date(
    dt: _dt.date | _dt.datetime,
    fmt: str = "%x",
    *,
    lang: str | None = None,
) -> str:
    """Format a date in the current (or given) language locale."""
    lang = lang or _CURRENT_LANG
    if _set_locale(_locale.LC_TIME, lang):
        try:
            return dt.strftime(fmt)
        except (ValueError, TypeError):
            pass
    return str(dt)


def detect_locale() -> str:
    """Try to detect the system locale and map to an available language."""
    raw = os.environ.get("LANG", "en_US.UTF-8")
    code = raw.split(".")[0]
    # Try exact match (e.g. pt_BR)
    if code in _TRANSLATORS:
        return code
    # Try language part only
    lang = code.split("_")[0]
    for avail in _TRANSLATORS:
        if avail.split("_")[0] == lang:
            return avail
    return "en"
