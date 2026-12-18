"""Example: long-running async task + fixed sidebar + window icon.

Run with::

    python examples/async_task.py           # interactivo
    python examples/async_task.py --auto    # cierra solo tras --timeout-ms

Shows the three roadmap improvements working together:
- ``app.run_async`` runs a coroutine off the UI thread.
- ``Frame(flex=False, width=...)`` builds a fixed-width sidebar.
- ``Application(icon=...)`` sets the native window icon.
"""

import os
import sys
import time
from pathlib import Path

from iskg import Application, Button, Frame, Label, TreeView

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demo_auto import parse_auto_argv, run_auto


def fake_long_task(seconds: float = 2.0) -> str:
    """Pretend network/CPU work (blocking)."""
    time.sleep(seconds)
    return "tarea terminada"


def build_app() -> Application:
    """Construye la ventana del demo y devuelve la app, sin arrancarla.

    Expuesto para el smoke test de render (`tests/test_examples_render.py`),
    que comprueba que todos los widgets acaban en el HTML.
    """
    # Icono nativo de la ventana: cualquier imagen que exista junto al ejemplo
    # (GTK acepta png/ico/svg). Si la ruta no existe, ISKG avisa y arranca
    # sin icono en vez de bloquearse al crear la ventana.
    icon_path = Path(__file__).with_name("Cap.png")
    app = Application(
        title="Roadmap Demo",
        width=720,
        height=480,
        icon=str(icon_path) if icon_path.is_file() else None,
    )

    main_col = Frame(app, direction="column", gap=8)
    side = Frame(app, direction="column", gap=6, text="Canciones", flex=False, width=240)

    status = Label(main_col, text="Pulsa 'Generar'...")
    Button(
        main_col,
        text="Generar",
        command=lambda: app.run_async(
            # Envolvemos la función bloqueante en una corutina.
            __import__("asyncio").to_thread(fake_long_task, 2.0),
            then=lambda result: status.config(text=f"Resultado: {result}"),
        ),
    )

    TreeView(side, items=[{"text": "demo1.mp3"}, {"text": "demo2.mp3"}], width=220, height=360)

    app.add(main_col)
    return app


def main() -> None:
    args = parse_auto_argv()
    app = build_app()
    if args.auto:
        run_auto(app, timeout_ms=args.timeout_ms)
    else:
        app.run()


if __name__ == "__main__":
    main()
