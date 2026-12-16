"""Demo de DnD HTML5 y gestos táctiles (ISKG 0.4.57).

Muestra dos widgets: uno arrastratable (source) y uno que recibe drops
(target). Cuando se suelta el source sobre el target, se muestra qué se
soltó y dónde. También registra un gesto de swipe sobre el source.

Uso::

    python examples/dnd_gestures_demo.py          # interactivo
    python examples/dnd_gestures_demo.py --auto    # cierra solo tras --timeout-ms

En modo --auto (útil para CI/IA) no requiere que un usuario arrastre: se
puede validar la lógica con eventos sintéticos desde un test (ver
tests/test_e2e_dnd_live.py).
"""

import os
import sys

from iskg import Application, Frame, Label

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demo_auto import parse_auto_argv, run_auto


def build_app() -> Application:
    app = Application("DnD y gestos — ISKG 0.4.57")

    # ── Widget fuente (se puede arrastrar) ──────────────────────────────
    src = Label(text="arrástrame", width=140, height=40)
    src.register_dnd("source")
    src.register_gesture(swipe=True)

    # ── Widget destino (recibe drops) ───────────────────────────────────
    tgt = Label(text="suelta aquí", width=140, height=40)
    tgt.register_dnd("target")

    log: list[str] = []

    def on_drop(data: dict) -> None:
        src_id = data.get("source", "?")
        tgt_id = data.get("target", "?")
        x, y = data.get("x", 0), data.get("y", 0)
        tgt.config(text=f"soltó {src_id} → {tgt_id}\nen ({x},{y})")
        log.append(f"drop {src_id}->{tgt_id}@{x},{y}")

    def on_swipe(data: dict) -> None:
        src.config(text=f"swipe {data['direction']}")

    src.bind("drop", on_drop)  # el source también puede ser target si se desea
    tgt.bind("drop", on_drop)  # el target recibe el drop
    src.bind("swipe", on_swipe)

    panel = Frame(text="DnD + gestos")
    panel.add(src)
    panel.add(tgt)
    app.add(panel)
    app._demo_log = log  # type: ignore[attr-defined]
    return app


def main() -> None:
    args = parse_auto_argv()
    app = build_app()
    if args.auto:
        # Cierre solo; para validar el DnD sin ratón usar tests/test_e2e_dnd_live.py
        run_auto(app, timeout_ms=args.timeout_ms)
    else:
        app.run()


if __name__ == "__main__":
    main()
