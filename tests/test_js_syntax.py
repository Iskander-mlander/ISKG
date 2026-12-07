"""El JavaScript generado por los widgets debe parsear.

Un ``SyntaxError`` en el bloque de inicialización aborta el ``<script>``
entero: todos los widgets definidos después dejan de funcionar **sin que
Python se entere de nada**. Es exactamente lo que pasó en 2026-12:

* ``TreeView`` cerraba su ``forEach`` con ``};`` en vez de ``});``
  → el demo *basic* dejó de responder por completo.
* ``ColorPicker``/``Modal`` dejaban ``{id}`` literal en el JS y
  ``FontPicker`` tenía quoting de shell (``'"'"'``) → cualquier app que
  los usara rompía el resto de widgets.
* ``Breadcrumb``/``Pagination`` metían ``json.dumps("iw7")`` (comillas
  dobles) dentro de un atributo HTML delimitado por comillas dobles → el
  atributo se cortaba y el ``onclick`` resultante era JS inválido.

Se salta si no hay ``node`` en el ``PATH``.

    python -m pytest tests/test_js_syntax.py -v
"""

from __future__ import annotations

import importlib
import inspect
import os
import pkgutil
import shutil
import subprocess
import tempfile

import pytest

from iskg import (
    Accordion,
    Avatar,
    Breadcrumb,
    Button,
    Card,
    CheckBox,
    Chip,
    ColorPicker,
    ComboBox,
    Entry,
    FontPicker,
    Frame,
    ListBox,
    Modal,
    Pagination,
    RadioButton,
    Slider,
    SpinBox,
    Text,
    TreeView,
    VBox,
)
from iskg.base import Widget
from iskg.template import BRIDGE_JS, build_html
from iskg.theme import IFAZ_CSS

NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node no disponible para --check")


def _syntax_error(js: str) -> str | None:
    """Devuelve el error de sintaxis de *js*, o ``None`` si parsea."""
    assert NODE is not None
    # El directorio temporal del sistema: /tmp no existe en Windows, donde
    # este test fallaba con FileNotFoundError en los 10 jobs de test-win.
    path = os.path.join(tempfile.gettempdir(), f"iskg_js_check_{os.getpid()}.js")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(js)
    try:
        proc = subprocess.run([NODE, "--check", path], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    if proc.returncode == 0:
        return None
    return " | ".join((proc.stderr or "").strip().splitlines()[:5])


def _all_widget_classes() -> dict[str, type[Widget]]:
    """Todas las clases Widget exportadas por ``iskg.widgets.*``."""
    import iskg.widgets

    found: dict[str, type[Widget]] = {}
    for mod in pkgutil.iter_modules(iskg.widgets.__path__):
        if not mod.name.startswith("_"):
            continue
        module = importlib.import_module(f"iskg.widgets.{mod.name}")
        for name, obj in vars(module).items():
            if inspect.isclass(obj) and issubclass(obj, Widget) and obj is not Widget:
                found.setdefault(obj.__name__, obj)
    return found


def _demo_widgets() -> list[Widget]:
    """Una app de ejemplo con los widgets con historial de JS roto."""
    root = VBox(gap=4, padding=4)
    Button("b", parent=root)
    Entry(parent=root)
    CheckBox("c", parent=root)
    RadioButton("r", parent=root)
    ComboBox(parent=root, values=["a", "b"])
    Slider(parent=root)
    SpinBox(parent=root)
    ListBox(parent=root, items=["x"])
    TreeView(parent=root, items=["a", "b"])
    TreeView(parent=root, items=["a"], selectmode="multiple")
    Accordion(parent=root)
    Breadcrumb(parent=root, items=[("Home", "/"), ("File", "/f")])
    Pagination(parent=root, total_pages=10)
    Card(parent=root, text="t")
    Chip(parent=root, text="c", removable=True)
    Avatar(parent=root, initials="AB")
    ColorPicker(parent=root)
    FontPicker(parent=root)
    Modal(parent=root, title="m")
    Text(parent=root)
    Frame(parent=root)
    return [root]


class TestWidgetRenderJs:
    def test_every_widget_render_js_parses(self):
        """Ningún widget puede emitir JS con errores de sintaxis."""
        broken: list[str] = []
        for name, cls in sorted(_all_widget_classes().items()):
            try:
                instance = cls()
                js = instance._render_js()
            except Exception as exc:  # noqa: BLE001
                broken.append(f"{name}: {type(exc).__name__}: {exc}")
                continue
            err = _syntax_error(js)
            if err:
                broken.append(f"{name}: {err}")
        assert not broken, "widgets con _render_js inválido:\n" + "\n".join(broken)

    def test_regression_treeview_closes_foreach(self):
        """La regresión concreta de 2026-12 (``};`` en vez de ``});``)."""
        for mode in ("single", "multiple"):
            js = TreeView(selectmode=mode, items=["a"])._render_js()
            assert _syntax_error(js) is None, f"TreeView[{mode}]"

    def test_regression_modal_is_not_a_plain_string(self):
        """Modal usaba una cadena sin f-string: ``{self._id}`` quedaba literal."""
        modal = Modal()
        js = modal._render_js()
        assert "{self._id}" not in js
        assert "__WID__" not in js, "Modal no sustituyó el id del widget"
        assert modal._id in js

    def test_regression_colorpicker_has_no_literal_braces(self):
        js = ColorPicker()._render_js()
        assert "_iskg_colorpicker_{" not in js
        assert "_iskg_colorpicker_" in js

    def test_regression_fontpicker_has_no_shell_quoting(self):
        js = FontPicker()._render_js()
        assert "'\"'\"'" not in js, "quoting de shell filtrado al JS"
        assert 'fontFamily="\'"+f+"\',sans-serif"' in js


class TestFullDocumentScripts:
    def test_every_script_block_of_a_full_app_parses(self):
        """El HTML completo (bloque puente + bloque de widgets) parsea."""
        html = build_html(_demo_widgets(), IFAZ_CSS)
        blocks: list[str] = []
        cursor = 0
        while True:
            start = html.find("<script>", cursor)
            if start == -1:
                break
            start += len("<script>")
            end = html.find("</script>", start)
            if end == -1:
                break
            blocks.append(html[start:end])
            cursor = end + 1
        assert len(blocks) >= 2, "faltan bloques <script> en el HTML"
        broken = []
        for i, block in enumerate(blocks):
            err = _syntax_error(block)
            if err:
                broken.append(f"bloque #{i}: {err}")
        assert not broken, "bloques <script> inválidos:\n" + "\n".join(broken)

    def test_widget_init_block_comes_after_the_bridge(self):
        """El bloque de widgets debe ir DESPUÉS de BRIDGE_JS (lo define)."""
        html = build_html(_demo_widgets(), IFAZ_CSS)
        define_at = html.find("window.iskg_bridge_event = function")
        init_at = html.find("// Widget initialization")
        assert define_at != -1, "BRIDGE_JS no está embebido en el HTML"
        assert init_at != -1, "falta el bloque de inicialización de widgets"
        assert define_at < init_at


class TestPageErrorHook:
    def test_bridge_installs_window_onerror(self):
        """Sin este hook un SyntaxError de página es invisible en Python."""
        assert "window.onerror" in BRIDGE_JS
        assert "__iskg_page_errors" in BRIDGE_JS

    def test_onerror_is_installed_before_any_widget_script(self):
        html = build_html(_demo_widgets(), IFAZ_CSS)
        hook = html.find("window.onerror = function")
        assert hook != -1, "el hook de errores no está en el HTML"
        init_at = html.find("// Widget initialization")
        assert init_at != -1
        assert hook < init_at
