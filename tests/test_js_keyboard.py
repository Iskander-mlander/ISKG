"""Comportamiento real del puente de teclado: se ejecuta el JS emitido.

Los tests habituales comprueban que el JavaScript de teclas *se emite*;
no que funcione. Aquí se cogen los bloques ``<script>`` que genera una
:class:`iskg.Application` real y se corren en Node contra un DOM mínimo
(``tests/js/harness.js``), disparando ``keydown``/``keyup`` de verdad:

* aliases tkinter → DOM (``<KeyPress-Return>`` dispara con ``Enter``,
  ``Esc``/``space``/``Prior``/``KP_Enter``...);
* atajos globales ``app.bind("<Control-s>")`` y ``<KeyRelease-x>``;
* unbind por slot (desligar una tecla no mata las demás);
* botón ``default=True`` + Enter en un Entry, y que una binding
  explícita gana sobre él;
* Tab: foco en widgets, tabulador dentro de ``<textarea>``;
* ``iskg_cleanup_global`` no deja listeners huérfanos.

Se salta si no hay ``node`` en el ``PATH``.

    python -m pytest tests/test_js_keyboard.py -v
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from iskg import Application, Button, Entry
from iskg.base import _KEY_ALIASES, _key_matches, _norm_key
from iskg.template import BRIDGE_JS

JS_DIR = Path(__file__).parent / "js"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node not in PATH")


# ── Paridad de aliases Python ↔ JS ───────────────────────────────────────────


def test_js_alias_table_matches_python() -> None:
    """La tabla ``window.iskg_key_aliases`` no puede divergir de Python."""
    m = re.search(r"window\.iskg_key_aliases = \{(.*?)\n\s*\};", BRIDGE_JS, re.S)
    assert m, "BRIDGE_JS no define window.iskg_key_aliases"
    js_aliases: dict[str, str] = ast.literal_eval("{" + m.group(1) + "}")
    assert js_aliases == _KEY_ALIASES


@pytest.mark.parametrize(
    ("filter_", "key", "expected"),
    [
        ("Return", "Enter", True),
        ("Enter", "Enter", True),
        ("Esc", "Escape", True),
        ("space", " ", True),
        ("Prior", "PageUp", True),
        ("Next", "PageDown", True),
        ("KP_Enter", "Enter", True),
        ("Del", "Delete", True),
        ("s", "S", True),
        ("a", "q", False),
        (None, "q", True),
    ],
)
def test_key_matches(filter_: str | None, key: str, expected: bool) -> None:
    payload = {"key": key, "code": key, "ctrl": False, "alt": False, "shift": False}
    assert _key_matches(filter_, payload) is expected


def test_norm_key_is_case_insensitive() -> None:
    assert _norm_key("RETURN") == "enter"
    assert _norm_key("Control_L") == "control"
    assert _norm_key(None) == ""


# ── Dispatch en Python con payloads DOM ──────────────────────────────────────


def test_python_dispatch_accepts_dom_key_names() -> None:
    """Una binding escrita con ``<KeyPress-Return>`` recibe el ``Enter`` DOM."""
    app = Application("t")
    entry = Entry(parent=None, text="")
    app.add(entry)
    got: list[str] = []
    entry.bind("<KeyPress-Return>", lambda d: got.append(f"ret:{d.get('key')}"))
    entry.bind("<KeyRelease-Escape>", lambda d: got.append(f"esc:{d.get('key')}"))
    loop = app.test_loop()

    loop.fire(entry._id, "keypress", {"key": "Enter", "code": "Enter"})
    loop.fire(entry._id, "keypress", {"key": "a", "code": "KeyA"})
    loop.fire(entry._id, "keyrelease", {"key": "Escape", "code": "Escape"})
    assert got == ["ret:Enter", "esc:Escape"]

    # la misma tecla ligada dos veces reemplaza al callback anterior
    entry.bind("<KeyPress-Return>", lambda d: got.append("second"))
    loop.fire(entry._id, "keypress", {"key": "Enter", "code": "Enter"})
    assert got[-1] == "second"
    assert got.count("ret:Enter") == 1
    loop.stop()


def test_unbind_generic_key_keeps_concrete_keys() -> None:
    """``unbind("<Key>")`` must not take ``<KeyPress-a>`` down with it."""
    app = Application("t")
    entry = Entry(parent=None, text="")
    app.add(entry)
    got: list[str] = []
    entry.bind("<Key>", lambda d: got.append("any"))
    entry.bind("<KeyPress-a>", lambda d: got.append("a"))
    loop = app.test_loop()

    loop.fire(entry._id, "keypress", {"key": "a", "code": "KeyA"})
    assert got == ["any", "a"]

    entry.unbind("<Key>")
    loop.fire(entry._id, "keypress", {"key": "a", "code": "KeyA"})
    assert got == ["any", "a", "a"]
    assert len(entry._key_bindings) == 1
    loop.stop()


def test_python_dispatch_requires_declared_modifiers() -> None:
    app = Application("t")
    entry = Entry(parent=None, text="")
    app.add(entry)
    got: list[str] = []
    entry.bind("<Control-s>", lambda d: got.append("ctrl-s"))
    loop = app.test_loop()

    loop.fire(entry._id, "keypress", {"key": "s", "code": "KeyS", "ctrl": True})
    loop.fire(entry._id, "keypress", {"key": "s", "code": "KeyS", "ctrl": False})
    loop.fire(entry._id, "keypress", {"key": "q", "code": "KeyQ", "ctrl": True})
    assert got == ["ctrl-s"]
    loop.stop()


# ── El JS emitido, corriendo de verdad ──────────────────────────────────────


def _page_scripts() -> tuple[str, str, str, str]:
    """Build a real page and split its ``<script>`` blocks (runtime, init).

    Also returns the entry id (the one bound to ``<KeyPress-Return>``) and
    the default button id: they differ per session because widget ids come
    from a global counter.
    """
    app = Application("t")
    entry = Entry(parent=None, text="")
    entry.bind("<KeyPress-Return>", lambda d: None)
    btn = Button(parent=None, text="ok", default=True, command=lambda: None)
    app.add(entry)
    app.add(btn)
    app.bind("<Control-s>", lambda d: None)
    app.bind("<KeyRelease-x>", lambda d: None)
    loop = app.test_loop()
    scripts = re.findall(r"<script>(.*?)</script>", loop.html, re.S)
    assert len(scripts) >= 2, "the page must carry runtime + init script blocks"
    assert 'iskg_bind_global_key(null,"keypress","s",' in loop.html
    m_entry = re.search(r'iskg_bind_key\("([^"]+)","keypress","Return",null\);', loop.html)
    m_btn = re.search(r'iskg_default_button = "([^"]+)"', loop.html)
    assert m_entry and m_btn, "entry key binding or default button missing"
    loop.stop()
    return scripts[0], scripts[1], m_entry.group(1), m_btn.group(1)


def test_keyboard_bridge_behaviour(tmp_path: Path) -> None:
    """Run the emitted page JS under Node and fire real key events at it."""
    runtime, init, entry_id, btn_id = _page_scripts()
    (tmp_path / "page_runtime.js").write_text(runtime, encoding="utf8")
    (tmp_path / "page_init.js").write_text(init, encoding="utf8")
    (tmp_path / "ids.js").write_text(
        f"global.__ENTRY_ID = {json.dumps(entry_id)};\nglobal.__BTN_ID = {json.dumps(btn_id)};\n",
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
        f"load({json.dumps(str(JS_DIR / 'scenario_keys.js'))},true);\n"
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
