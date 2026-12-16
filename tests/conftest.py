"""Pytest fixtures for ISKG tests."""

from __future__ import annotations

import json
import re
from collections.abc import Generator, Iterable

import pytest

from iskg import Application
from iskg.app import TestLoop

# Estos archivos son DEMOS interactivos (``main()`` + ``app.run()``), no tests
# de pytest: se ejecutan con ``python <script> --auto`` (cierran solos) o a
# mano. Se excluyen de la recolección para que pytest no los importe como
# módulos y los confunda con tests (antes se recogían solo como RuffFile).
collect_ignore_glob = [
    "test_widgets_basic.py",
    "test_widgets_charts.py",
    "test_widgets_composite.py",
    "test_widgets_containers_demo.py",
    "test_widgets_datagrids.py",
    "test_widgets_editors.py",
    "test_widgets_pickers.py",
    "test_widgets_interactions.py",
]


class DomWindow:
    """Fake pywebview window that answers DOM queries like a browser.

    Unlike ``_TestWindow`` (which returns ``None`` to everything) it answers
    ``!!document.getElementById(...)`` with a boolean and the ancestor probe
    with the first mounted id, so DOM-dependent paths — mounting a widget
    that ``skip_hidden`` left out of the HTML, re-rendering a subtree after
    ``add()``/``remove()`` — can be exercised headlessly.
    """

    def __init__(self, mounted: Iterable[str]) -> None:
        self.mounted = set(mounted)
        self.js_calls: list[str] = []

    def evaluate_js(self, js: str) -> bool | str | None:
        self.js_calls.append(js)
        if js.startswith("!!document.getElementById("):
            return js.split('"')[1] in self.mounted
        if js.startswith("(function(ids)"):
            # La sonda termina en el array JSON de ids: (fn)(["iw1","iw2"])
            match = re.search(r"(\[[^\]]*\])\)$", js)
            if match is None:
                return None
            for widget_id in json.loads(match.group(1)):
                if widget_id in self.mounted:
                    return widget_id
            return ""
        return None

    def destroy(self) -> None:
        pass


@pytest.fixture
def app() -> Generator[Application, None, None]:
    """Create a fresh Application for each test."""
    app = Application("test")
    yield app
    app._running = False
    app._window = None


@pytest.fixture
def test_loop(app: Application) -> Generator[TestLoop, None, None]:
    """Create a headless TestLoop for the given application."""
    loop = app.test_loop()
    yield loop
    loop.stop()
