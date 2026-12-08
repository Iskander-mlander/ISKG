"""Comportamiento real de los eventos de ventana: se ejecuta el JS emitido.

Los tests de Python comprueban que el JavaScript de eventos de ventana *se
emite*; aquí se cogen los bloques ``<script>`` que genera una
:class:`iskg.Application` real con ``app.bind("<Configure>")`` y
``app.bind("wheel")`` y se corren en Node contra un DOM mínimo
(``tests/js/harness.js``), llamando a ``iskg_bind_window_event`` de verdad:

* la página habilita **solo** los eventos enlazados (sin binding no hay
  tráfico al bridge);
* ``resize``/``wheel``/``mousemove``/``click``/``focusin`` llegan a
  ``iskg_bridge_event`` con el id pseudo ``__iskg_window__`` y el payload
  parseado;
* los payloads de ratón/foco resuelven el widget más cercano vía
  ``iskg_owner_widget``.

Se salta si no hay ``node`` en el ``PATH``.

    python -m pytest tests/test_js_window_events.py -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from iskg import Application, Button
from iskg.template import BRIDGE_JS

JS_DIR = Path(__file__).parent / "js"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node not in PATH")


def _page() -> tuple[list[str], dict[str, str]]:
    """Build a real page with window bindings and return its scripts + ids."""
    app = Application("t")
    btn = Button(parent=None, text="go", command=lambda: None)
    app.add(btn)
    app.bind("<Configure>", lambda d: None)
    app.bind("wheel", lambda d: None)
    loop = app.test_loop()
    html = loop.html
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    loop.stop()
    assert len(scripts) >= 2, "the page must carry runtime + init script blocks"
    return scripts, {"BTN": btn._id}


def test_page_carries_the_window_event_runtime() -> None:
    """El runtime define los helpers de eventos de ventana."""
    scripts, _ids = _page()
    runtime = scripts[0]
    for marker in (
        "window.iskg_bind_window_event =",
        "window._iskg_win_evt_defs",
        "window.iskg_owner_widget =",
        "window.iskg_emit_window_event =",
        "__iskg_window__",
    ):
        assert marker in runtime, f"{marker} missing from BRIDGE_JS"
    # El regex de widgets escapado: un \d suelto rompería el parseo Python.
    assert r"/^iw\d+/" in runtime


def test_page_enables_only_bound_events() -> None:
    """El init habilita resize y wheel (los enlazados) y nada más."""
    scripts, _ids = _page()
    init = scripts[1]
    assert 'iskg_bind_window_event("resize",1);' in init
    assert 'iskg_bind_window_event("wheel",1);' in init
    assert 'iskg_bind_window_event("click"' not in init
    assert 'iskg_bind_window_event("mousemove"' not in init


def test_window_events_bridge_behaviour(tmp_path: Path) -> None:
    """Run the emitted page JS under Node and poke the window-event API."""
    scripts, ids = _page()
    (tmp_path / "page_runtime.js").write_text(scripts[0], encoding="utf8")
    (tmp_path / "page_init.js").write_text(scripts[1], encoding="utf8")
    (tmp_path / "ids.js").write_text(
        "".join(f"global.__{k}_ID = {json.dumps(v)};\n" for k, v in ids.items()),
        encoding="utf8",
    )

    runner = (
        "const fs=require('fs'),vm=require('vm');\n"
        "function load(f,required){try{"
        "vm.runInThisContext(fs.readFileSync(f,'utf8'),{filename:f});"
        "}catch(e){if(required){console.error('LOAD ERROR '+f+': '+(e&&e.stack||e));"
        "process.exit(2);}console.log('INIT_ERROR '+(e&&e.message));"
        "global.__initError=String(e&&e.message);}}\n"
        f"load({json.dumps(str(JS_DIR / 'harness.js'))},true);\n"
        f"load({json.dumps(str(tmp_path / 'page_runtime.js'))},true);\n"
        f"load({json.dumps(str(tmp_path / 'page_init.js'))},false);\n"
        f"load({json.dumps(str(tmp_path / 'ids.js'))},true);\n"
        f"load({json.dumps(str(JS_DIR / 'scenario_window_events.js'))},true);\n"
    )
    (tmp_path / "run.js").write_text(runner, encoding="utf8")

    proc = subprocess.run(
        [NODE, str(tmp_path / "run.js")],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=tmp_path,
    )
    out = proc.stdout + proc.stderr
    assert "INIT_ERROR" not in out, out
    assert proc.returncode == 0, out
    assert "ALL_OK" in out, out
    assert "FAIL " not in out, out


def test_bridge_js_is_parsable() -> None:
    """Smoke: el JS de eventos de ventana no rompe el runtime completo."""
    assert "iskg_bind_window_event" in BRIDGE_JS
    assert "iskg_owner_widget" in BRIDGE_JS
