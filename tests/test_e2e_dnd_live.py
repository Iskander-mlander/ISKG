"""E2E de drag&drop en ventana real (pywebview/GTK), sin intervención manual.

Simula el ciclo HTML5 ``dragstart`` -> ``dragover`` -> ``drop`` sobre un
target registrado y verifica que el callback de Python recibe el evento con
el ``source``/``target``/coordenadas correctos. La ventana se cierra sola
(``app.quit`` programado); no requiere que un usuario mueva el ratón.

Se salta si no hay display o no hay GTK3+WebKit2GTK (igual que
``test_e2e_bridge_live.py``).

    python -m pytest tests/test_e2e_dnd_live.py -v
    xvfb-run -a python -m pytest tests/test_e2e_dnd_live.py -v
"""

from __future__ import annotations

import json
import os
import time

import pytest

from iskg import Application, DropTarget, Frame, Label


def _gtk_backend_available() -> bool:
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


def _make_dnd_js(src_id: str, tgt_id: str) -> str:
    """JS que dispara dragstart->dragover->drop sobre src->tgt.

    El bridge de ISKG escucha en ``document``: ``dragstart`` busca
    ``[draggable="true"]`` y guarda el source; ``dragover``/``drop`` buscan
    ``.iskg-drop-target``. Construimos un ``DataTransfer`` real y despachamos
    los eventos en orden. Devuelve ``true`` si los elementos existieron.
    """
    return f"""
    (function() {{
      var src = document.getElementById({json.dumps(src_id)});
      var tgt = document.getElementById({json.dumps(tgt_id)});
      if (!src || !tgt) return false;
      if (!tgt.classList.contains('iskg-drop-target')) return false;
      var dt = new DataTransfer();
      src.dispatchEvent(new DragEvent('dragstart', {{bubbles: true, cancelable: true, dataTransfer: dt}}));
      tgt.dispatchEvent(new DragEvent('dragover', {{bubbles: true, cancelable: true, dataTransfer: dt}}));
      var dd = new DragEvent('drop', {{bubbles: true, cancelable: true, dataTransfer: dt}});
      dd.clientX = 5; dd.clientY = 7;
      tgt.dispatchEvent(dd);
      return true;
    }})()
    """


def test_live_dnd_drop_reaches_python_without_mouse():
    results: list[dict] = []

    app = Application("ISKG e2e dnd", 480, 360, debug=True)
    app.trace_clear()
    root = Frame(parent=None)
    src = Label(text="drag me", parent=root, width=120, height=40)
    src.register_dnd("source")
    tgt = DropTarget(text="drop here", parent=root, width=200, height=120)

    def on_drop(data: dict) -> None:
        results.append(dict(data))

    tgt.bind("drop", on_drop)
    src.bind("drop", on_drop)
    app.add(root)

    def step_drop():
        app.execute_js(_make_dnd_js(src._id, tgt._id))

    def step_quit():
        app.quit()

    app.after(1200, step_drop)
    # Dar tiempo al bridge para procesar el drop y llegar a on_drop.
    app.after(2000, step_quit)

    t0 = time.time()
    app.run()
    elapsed = time.time() - t0
    assert elapsed < 20, "la ventana no se cerró a tiempo"

    assert results, f"no llegó ningún drop al callback; trace={app.trace()}"
    last = results[-1]
    assert last.get("target") == tgt._id, f"target inesperado: {last}"
    assert last.get("source") == src._id, f"source inesperado: {last}"
    assert "x" in last and "y" in last, f"sin coordenadas: {last}"
