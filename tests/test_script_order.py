"""Guardia de regresión del orden de los bloques <script> del HTML.

Historial (2026-12): mover ``{BRIDGE_JS}`` al final del ``<body>`` (dentro de
un ``pollBridge``) rompió la app entera. ``BRIDGE_JS`` define
``iskg_register_themes`` / ``iskg_set_theme`` y las ~40 funciones ``iskg_*``
que los scripts de widgets llaman, mientras que ``theme_init`` —que va en el
*primer* bloque— las invoca de inmediato. El ``ReferenceError`` abortaba el
bloque completo y ningún widget recibía su handler: botones, combobox y
checkbox dejaban de funcionar en silencio.

Este test barato (sin display, corre en CI) obliga a que el bloque que
*define* las funciones anteceda al bloque que las *usa*.
"""

from __future__ import annotations

from iskg import Application, Button, CheckBox, ComboBox, Frame, Label


def _html() -> str:
    app = Application("script order", 400, 300)
    root = Frame(parent=None)
    Label("t", parent=root)
    Button("B", parent=root, command=lambda: None)
    CheckBox("C", parent=root, command=lambda: None)
    ComboBox(parent=root, values=["a"], command=lambda: None)
    app.add(root)
    return app.test_loop().html


def test_bridge_js_defined_before_theme_init():
    html = _html()

    # Punto de definición de iskg_register_themes (window.iskg_register_themes = ...)
    define_at = html.find("window.iskg_register_themes = function")
    assert define_at != -1, "BRIDGE_JS no está embebido en el HTML"

    # Punto de uso: theme_init lo llama en el primer bloque de scripts
    use_at = html.find("iskg_register_themes({")
    assert use_at != -1, "theme_init no está embebido en el HTML"

    assert define_at < use_at, (
        "iskg_register_themes se usa ANTES de definirse: theme_init ejecuta en "
        f"un bloque <script> anterior a BRIDGE_JS (definición@{define_at}, "
        f"uso@{use_at}). Resultado: ReferenceError y ningún handler de widget "
        "se registra."
    )


def test_iskg_helpers_defined_before_widget_scripts():
    """Toda llamada a iskg_* en los scripts de widgets debe tener su definición previa."""
    html = _html()

    # Definiciones: window.iskg_xxx = function
    defined: set[str] = set()
    import re

    for m in re.finditer(r"window\.(iskg_[a-z0-9_]+)\s*=\s*function", html):
        defined.add(m.group(1))

    assert "iskg_bridge_event" in defined
    assert "iskg_register_themes" in defined
    assert "iskg_set_theme" in defined

    # Usos en el bloque de inicialización de widgets (posterior a theme_init)
    first_use = html.find("iskg_register_themes({")
    tail = html[first_use:]

    used = set(re.findall(r"\b(iskg_[a-z0-9_]+)\s*\(", tail))
    missing = sorted(u for u in used if u not in defined)
    assert not missing, (
        "Funciones iskg_* usadas sin definirse en un bloque anterior: " + ", ".join(missing)
    )


def test_bridge_js_is_in_its_own_script_block():
    """BRIDGE_JS debe ser un bloque <script> propio y completo (IIFE válido)."""
    html = _html()
    i = html.find("window.iskg_bridge_event = function")
    assert i != -1

    # El bloque que lo contiene debe empezar antes que la definición
    start = html.rfind("<script>", 0, i)
    end = html.find("</script>", i)
    assert start != -1 and end != -1

    block = html[start:end]
    # El puente debe estar completo: define el envío de eventos y la cola de
    # espera de jsBridge (sin ella los eventos se perderían al cargar).
    assert "jsBridge" in block
    assert "_iskg_pending" in block
    assert block.count("(function() {") >= 1
    # Y NO debe quedar suelto tras theme_init (bug original)
    theme_at = html.find("iskg_register_themes({")
    assert start < theme_at, "BRIDGE_JS quedó DESPUÉS de theme_init"
