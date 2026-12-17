"""Helpers para ejecutar demos de ejemplos sin intervención manual.

Autónomos (sin importar el paquete ``iskg``) para que funcionen al ejecutar
``python examples/<script>.py`` (donde ``sys.path[0]`` es ``examples/``).
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Any


def parse_auto_argv(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "--auto", action="store_true", help="cerrar la ventana sola tras --timeout-ms"
    )
    parser.add_argument(
        "--timeout-ms", type=int, default=4000, help="ms antes del auto-quit (default 4000)"
    )
    args, _unknown = parser.parse_known_args(argv if argv is not None else sys.argv[1:])
    return args


def run_auto(app: Any, timeout_ms: int = 4000) -> float:
    start = time.monotonic()
    app.after(max(0, timeout_ms), app.quit)
    app.run()
    return time.monotonic() - start


def assert_closed_quickly(elapsed: float, limit_s: float = 15.0) -> None:
    assert elapsed < limit_s, f"la ventana no se cerró en {limit_s}s (elapsed={elapsed:.1f}s)"
