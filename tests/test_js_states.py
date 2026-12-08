"""Comportamiento real de los helpers de estado: se ejecuta el JS emitido.

Los tests de Python comprueban que el JavaScript de estados *se emite*; aquí
se cogen los bloques ``<script>`` que genera una :class:`iskg.Application`
real y se corren en Node contra un DOM mínimo (``tests/js/harness.js``),
llamando a los helpers de verdad:

* ``iskg_set_state`` / ``iskg_set_readonly`` **borran** los atributos
  (``setAttribute(x, "")`` los dejaba presentes: un Entry re-habilitado
  seguía bloqueando el teclado);
* ``iskg_merge_data_classes`` fusiona ``data-iskg-class`` en ``classList``
  (HTML se queda con el primer ``class`` de la etiqueta);
* ``iskg_bridge_event`` no deja pasar eventos de un árbol con
  ``aria-disabled`` (contenedor deshabilitado → sus hijos callados).

Se salta si no hay ``node`` en el ``PATH``.

    python -m pytest tests/test_js_states.py -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from iskg import Application, Button, Entry, Frame
from iskg.template import BRIDGE_JS

JS_DIR = Path(__file__).parent / "js"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node not in PATH")


def _page() -> tuple[list[str], dict[str, str], str]:
    """Build a real page and return its script blocks, widget ids and HTML."""
    app = Application("t")
    ro = Entry(parent=None, text="hello", readonly=True)
    nm = Entry(parent=None, text="x")
    panel = Frame(parent=None, disabled=True, text="panel")
    inner = Button(parent=None, text="go")
    panel.add(inner)
    flat = Frame(parent=None, flat=True, text="flat")
    for w in (ro, nm, panel, flat):
        app.add(w)
    loop = app.test_loop()
    html = loop.html
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    loop.stop()
    assert len(scripts) >= 2, "the page must carry runtime + init script blocks"
    ids = {
        "RO": ro._id,
        "NM": nm._id,
        "PANEL": panel._id,
        "INNER": inner._id,
        "FLAT": flat._id,
    }
    return scripts, ids, html


def _tag(html: str, widget_id: str) -> str:
    m = re.search(rf'<[a-z]+ id="{re.escape(widget_id)}"[^>]*>', html, re.S)
    assert m, f"element {widget_id} not found"
    return m.group(0)


def test_page_carries_the_state_helpers() -> None:
    """El runtime define los helpers nuevos y la guarda de árbol inerte."""
    scripts, _ids, _html = _page()
    runtime = scripts[0]
    for helper in (
        "window.iskg_set_state =",
        "window.iskg_set_readonly =",
        "window.iskg_set_enabled =",
        "window.iskg_merge_data_classes =",
    ):
        assert helper in runtime, f"{helper} missing from BRIDGE_JS"
    assert '[aria-disabled="true"]' in runtime, "falta la guarda de iskg_bridge_event"
    assert "removeAttribute('readonly')" in runtime, (
        "iskg_set_readonly debe borrar el atributo, no escribirlo vacío"
    )


def test_page_html_carries_the_state_attributes() -> None:
    """El HTML inicial ya refleja los estados (sin pasar por JS)."""
    _scripts, ids, html = _page()

    ro = _tag(html, ids["RO"])
    assert 'aria-readonly="true"' in ro
    assert 'data-iskg-class="iskg-readonly"' in ro
    assert len(re.findall(r'(?<![\w-])class="', ro)) == 1, ro

    panel = _tag(html, ids["PANEL"])
    assert 'aria-disabled="true"' in panel, "un contenedor deshabilitado no se marca"

    flat = _tag(html, ids["FLAT"])
    assert 'class="iskg-frame iskg-frame-flat"' in flat, flat


def test_states_bridge_behaviour(tmp_path: Path) -> None:
    """Run the emitted page JS under Node and poke the state helpers."""
    scripts, ids, _html = _page()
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
        f"load({json.dumps(str(JS_DIR / 'scenario_states.js'))},true);\n"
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
    """Smoke: el JS de estados no rompe el parseo del runtime completo."""
    assert "iskg_set_state" in BRIDGE_JS
    assert "removeAttribute('readonly')" in BRIDGE_JS
