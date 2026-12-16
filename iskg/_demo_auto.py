"""Helpers para ejecutar demos de ventana real sin intervención manual.

Los demos (``python tests/test_widgets_*.py``, ``examples/*.py``) abren una
ventana nativa y esperan a que el usuario interactúe/cierre. En CI o para la
IA necesitamos que se ejecuten y se cierren solos.

Uso::

    from iskg._demo_auto import parse_auto_argv, run_auto

    auto = parse_auto_argv()          # True si se pasó --auto
    ...
    if auto:
        run_auto(app, timeout_ms=4000)  # cierra solo tras timeout_ms
    else:
        app.run()                      # interactivo (comportamiento previo)

``run_auto`` programa ``app.quit`` tras ``timeout_ms`` y lanza ``app.run()``;
``run()`` retorna cuando la ventana se cierra (por el auto-quit o por el
usuario). No requiere ``DISPLAY`` para programar el after, pero ``app.run()``
sí necesita backend GTK/WebKit; en CI sin display, ejecutar con ``xvfb-run``
o saltar (el modo headless usa ``test_loop``).

Este módulo es privado (prefijo ``_``) y no forma parte de la API pública.
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Any


def parse_auto_argv(argv: list[str] | None = None) -> argparse.Namespace:
    """Parsea ``--auto`` (y `--timeout-ms`) sin romper argumentos futuros.

    Cualquier argumento desconocido se ignora para no romper la invocación
    manual; los demos no tienen otras flags hoy.
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "--auto", action="store_true", help="cerrar la ventana sola tras --timeout-ms"
    )
    parser.add_argument(
        "--timeout-ms", type=int, default=4000, help="ms antes del auto-quit (default 4000)"
    )
    # parse_known_args: ignora extras para no romper llamadas manuales.
    args, _unknown = parser.parse_known_args(argv if argv is not None else sys.argv[1:])
    return args


def run_auto(app: Any, timeout_ms: int = 4000) -> float:
    """Ejecutar ``app`` con auto-cierre.

    Programa ``app.quit`` tras ``timeout_ms`` y lanza ``app.run()``. Devuelve
    los segundos que tardó en cerrar (útil para assert en tests). Si la app
    no arranca (falta backend/display), ``app.run()`` lanzará; el llamador
    debe hacer skip cuando no haya display/GTK.

    Nota: ``app.after`` requiere la app con su worker de timers (se inicia en
    ``__init__``), así que programar antes de ``run()`` funciona (patrón usado
    en ``tests/test_e2e_bridge_live.py``).
    """
    start = time.monotonic()
    app.after(max(0, timeout_ms), app.quit)
    app.run()
    return time.monotonic() - start


def assert_closed_quickly(elapsed: float, limit_s: float = 15.0) -> None:
    """Fallar si el auto-quit no cerró a tiempo (evita colgados en CI)."""
    assert elapsed < limit_s, f"la ventana no se cerró en {limit_s}s (elapsed={elapsed:.1f}s)"
