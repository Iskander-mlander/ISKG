"""E2E en vivo del puente JS→Python con una ventana WebKitGTK real.

Cubre la regresión de 2026-12: los botones, el combobox y el checkbox dejaban
de responder porque ``BRIDGE_JS`` (que define ``iskg_register_themes`` y las
funciones ``iskg_*``) se movió al final del ``<body>``, de modo que
``theme_init`` lanzaba un ``ReferenceError`` que abortaba el bloque de
inicialización de widgets y ningún ``onclick`` llegaba a registrarse.

Se salta si no hay display o no hay ``gi``/GTK3+WebKit2GTK disponibles (CI
tiene ``xvfb`` pero el Python de ``setup-python`` no ve ``gi`` del sistema).

    python -m pytest tests/test_e2e_bridge_live.py -v
"""

from __future__ import annotations

import os
import time

import pytest

from iskg import Application, Button, CheckBox, ComboBox, Entry, Frame, Label, Text


def _gtk_backend_available() -> bool:
    """True si ``gi`` + GTK3/WebKit2GTK se pueden importar en este proceso."""
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gtk, WebKit2  # noqa: F401
    except Exception:
        return False
    return True


_HAS_DISPLAY = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
_HAS_GTK = _gtk_backend_available()

pytestmark = pytest.mark.skipif(
    not (_HAS_DISPLAY and _HAS_GTK),
    reason="requiere display y GTK3+WebKit2GTK para abrir una ventana WebKitGTK",
)


def test_live_bridge_button_checkbox_combobox_entry_text():
    results: list[tuple[str, object]] = []

    app = Application("ISKG e2e bridge", 640, 520, debug=True)
    # El trace es un buffer global compartido: tests anteriores con mocks
    # (p. ej. evaluate_js con side_effect) dejan entradas "js-error" stale.
    app.trace_clear()
    root = Frame(parent=None)
    Label("e2e", parent=root)

    def rec(name):
        def _h(data=None):
            results.append((name, data))

        return _h

    btn = Button("PULSAR", parent=root, command=rec("button"))
    btn.pack(pady=4)
    cb = CheckBox("CHK", parent=root, command=rec("checkbox"))
    cb.pack(pady=4)
    combo = ComboBox(parent=root, values=["A", "B", "C"], command=rec("combo"))
    combo.pack(pady=4)
    entry = Entry(parent=root, command=rec("entry"))
    entry.pack(pady=4)
    text = Text(parent=root, height=60, command=rec("text"))
    text.pack(pady=4)
    app.add(root)

    # Ninguna de estas llamadas reinyecta BRIDGE_JS a mano: se usa
    # exactamente el HTML que build_html() entrega al usuario final.
    def step1():  # botón + checkbox
        app.execute_js(f'document.getElementById("{btn._id}").click();')
        app.execute_js(f'document.getElementById("{cb._id}").click();')

    def step2():  # abrir el desplegable y elegir la 2ª opción
        app.execute_js(
            f'(function(){{var d=document.getElementById("{combo._id}-disp");'
            f"if(d){{d.click();}}}})();"
        )

    def step3():
        app.execute_js(
            f"""(function(){{var i=document.querySelector("#{combo._id} """
            + """.iskg-cb-drop .iskg-cb-item[data-idx='1']");"""
            + """if(i){i.click();}})();"""
        )

    def step4():  # entry + text
        app.execute_js(
            f'(function(){{var e=document.getElementById("{entry._id}");'
            f'if(!e){{return;}}e.value="hola";'
            f'e.dispatchEvent(new Event("input",{{bubbles:true}}));'
            f'e.dispatchEvent(new Event("change",{{bubbles:true}}));}})();'
        )
        app.execute_js(
            f'(function(){{var t=document.getElementById("{text._id}");'
            f'if(!t){{return;}}t.value="texto";'
            f't.dispatchEvent(new Event("input",{{bubbles:true}}));'
            f't.dispatchEvent(new Event("change",{{bubbles:true}}));}})();'
        )

    app.after(1200, step1)
    app.after(1700, step2)
    app.after(2200, step3)
    app.after(2700, step4)
    app.after(3800, app.quit)

    t0 = time.time()
    app.run()
    assert time.time() - t0 < 30, "la ventana no se cerró a tiempo"

    got = {name for name, _ in results}
    trace_kinds = {e.get("kind") for e in app.trace()}

    # Errores JS en la página => el bloque de inicialización volvió a romperse
    js_errors = [e for e in app.trace() if e.get("kind") == "js-error"]
    assert not js_errors, f"errores JS: {js_errors}"

    assert "event-in" in trace_kinds, "ningún evento llegó de JS a Python"

    missing = {"button", "checkbox", "combo", "entry", "text"} - got
    assert not missing, (
        f"widgets sin responder: {sorted(missing)}; recibido={sorted(got)}; trace={app.trace()}"
    )

    # valores concretos
    by_name = dict(results)
    assert str(by_name.get("combo")) == "1", f"combo no eligió la opción esperada: {by_name}"
    assert by_name.get("entry") == "hola", f"entry: {by_name}"
    assert by_name.get("text") == "texto", f"text: {by_name}"


def test_live_no_js_errors_on_load():
    """El HTML generado no debe lanzar ningún ReferenceError al cargar."""
    app = Application("ISKG e2e load", 420, 320, debug=True)
    app.trace_clear()  # descarta entradas stale de tests anteriores
    root = Frame(parent=None)
    Button("B", parent=root, command=lambda: None)
    CheckBox("C", parent=root, command=lambda: None)
    ComboBox(parent=root, values=["x"], command=lambda: None)
    Entry(parent=root, command=lambda: None)
    Text(parent=root, command=lambda: None)
    app.add(root)

    app.after(2500, app.quit)
    app.run()

    js_errors = [e for e in app.trace() if e.get("kind") == "js-error"]
    assert not js_errors, f"errores JS al cargar: {js_errors}"
