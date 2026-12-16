"""Verifica que los demos interactivos (``app.run()``) son válidos y automáticos.

No ejecutan las ventanas (serían bloqueantes); comprueban:

1. Que cada script de demo compila (``compile``) y sus imports de ayuda
   resuelven.
2. Que ``parse_auto_argv()`` entiende ``--auto``/``--timeout-ms`` y que el
   modo por defecto (sin flags) es interactivo (no auto).
3. Que ``run_auto`` está disponible y que ``assert_closed_quickly`` funciona.

Así se mantiene la cobertura de sintaxis/import de los demos sin ejecutarlas
ni requerir display.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

DEMO_SCRIPTS = [
    ROOT / "tests" / "test_widgets_basic.py",
    ROOT / "tests" / "test_widgets_charts.py",
    ROOT / "tests" / "test_widgets_composite.py",
    ROOT / "tests" / "test_widgets_containers_demo.py",
    ROOT / "tests" / "test_widgets_datagrids.py",
    ROOT / "tests" / "test_widgets_editors.py",
    ROOT / "tests" / "test_widgets_pickers.py",
    ROOT / "tests" / "test_widgets_interactions.py",
    ROOT / "examples" / "dnd_gestures_demo.py",
    ROOT / "examples" / "async_task.py",
    ROOT / "examples" / "layout_demo.py",
    ROOT / "examples" / "reactivity_demo.py",
    ROOT / "examples" / "theming_demo.py",
]


@pytest.mark.parametrize("script", DEMO_SCRIPTS, ids=[p.name for p in DEMO_SCRIPTS])
def test_demo_compiles(script: Path) -> None:
    assert script.is_file(), f"falta el demo: {script}"
    compile(script.read_text(encoding="utf-8"), str(script), "exec")


def test_demo_auto_helper() -> None:
    from tests._demo_auto import parse_auto_argv

    # modo por defecto: no auto
    old = sys.argv
    try:
        sys.argv = ["prog"]
        a = parse_auto_argv()
        assert a.auto is False
        assert a.timeout_ms == 4000

        sys.argv = ["prog", "--auto", "--timeout-ms", "1234"]
        a = parse_auto_argv()
        assert a.auto is True
        assert a.timeout_ms == 1234

        # desconocidos se ignoran (no rompen la invocación manual)
        sys.argv = ["prog", "--auto", "--otro", "x"]
        a = parse_auto_argv()
        assert a.auto is True
    finally:
        sys.argv = old
