"""Comportamiento real de DnD y gestos: se ejecuta el JS emitido en Node.

Construye una app real con widgets registrados como DnD source/target y con
gestos, coge los bloques ``<script>`` que genera y los corre en Node contra
el DOM mínimo (``tests/js/harness.js``) ejecutando
``tests/js/scenario_dnd_gestures.js`` de verdad:

* ``iskg_register_dnd(id, "source"|"target"|"both")`` marca el elemento con
  ``draggable="true"`` y/o la clase ``iskg-drop-target``;
* ``iskg_register_gesture(id, {...})`` registra swipe/pinch/longpress;
* Al simular eventos touch, los eventos ``swipe``/``pinch`` llegan al bridge.

Se salta si no hay ``node`` en el ``PATH``.

    python -m pytest tests/test_js_dnd_gestures.py -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from iskg import Application, Label

JS_DIR = Path(__file__).parent / "js"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node not in PATH")


def _page() -> dict[str, str]:
    """Build a real page with DnD and gesture widgets and return its scripts + ids."""
    app = Application("t")

    src = Label(text="arrástrame", parent=None)
    src.register_dnd("source")
    app.add(src)

    tgt = Label(text="suelta aquí", parent=None)
    tgt.register_dnd("target")
    app.add(tgt)

    sw = Label(text="golpeame", parent=None)
    sw.register_gesture(swipe=True)
    app.add(sw)

    pi = Label(text="pellízcame", parent=None)
    pi.register_gesture(pinch=True)
    app.add(pi)

    lp = Label(text="mantenme", parent=None)
    lp.register_gesture(longpress=200)
    app.add(lp)

    loop = app.test_loop()
    html = loop.html
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    loop.stop()
    assert len(scripts) >= 2, "la página debe llevar runtime + init"
    return {
        "scripts": scripts,
        "SRC": src._id,
        "TGT": tgt._id,
        "SWIPE": sw._id,
        "PINCH": pi._id,
        "LONGPRESS": lp._id,
    }


def test_page_emits_dnd_and_gesture_js() -> None:
    """El JS de la página registra DnD y gestos para los widgets."""
    data = _page()
    html = "\n".join(data["scripts"])
    assert "iskg_register_dnd" in html
    assert "iskg_register_gesture" in html
    assert 'draggable="true"' in html  # source
    assert "iskg-drop-target" in html  # target


def test_dnd_gesture_bridge_behaviour(tmp_path: Path) -> None:
    """Run the emitted page JS under Node and poke the DnD/gesture API."""
    data = _page()
    (tmp_path / "page_runtime.js").write_text(data["scripts"][0], encoding="utf8")
    (tmp_path / "page_init.js").write_text(data["scripts"][1], encoding="utf8")
    (tmp_path / "ids.js").write_text(
        "".join(
            f"global.__{k}_ID = {json.dumps(v)};\n" for k, v in data.items() if k != "scripts"
        ),
        encoding="utf8",
    )

    runner = (
        "const fs=require('fs'),vm=require('vm');\n"
        "function load(f,required){try{\n"
        "vm.runInThisContext(fs.readFileSync(f,'utf8'),{filename:f});\n"
        "}catch(e){if(required){console.error('LOAD ERROR '+f+': '+(e&&e.stack||e));"
        "process.exit(2);}console.log('INIT_ERROR '+(e&&e.message));"
        "global.__initError=String(e&&e.message);}}\n"
        f"load({json.dumps(str(JS_DIR / 'harness.js'))},true);\n"
        f"load({json.dumps(str(tmp_path / 'page_runtime.js'))},true);\n"
        f"load({json.dumps(str(tmp_path / 'page_init.js'))},false);\n"
        f"load({json.dumps(str(tmp_path / 'ids.js'))},true);\n"
        f"load({json.dumps(str(JS_DIR / 'scenario_dnd_gestures.js'))},true);\n"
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


def test_bridge_js_has_dnd_and_gesture_helpers() -> None:
    """Smoke: BRIDGE_JS define los helpers de DnD y gestos."""
    from iskg.template import BRIDGE_JS

    assert "iskg_register_dnd" in BRIDGE_JS
    assert "iskg_unregister_dnd" in BRIDGE_JS
    assert "iskg_register_gesture" in BRIDGE_JS
    assert "_iskg_dnd" in BRIDGE_JS
    assert "_iskg_gestures" in BRIDGE_JS
