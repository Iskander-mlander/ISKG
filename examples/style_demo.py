"""Demo rápida de estilos geométricos (Fase 3+).

Permite elegir/cambiar estilo en caliente entre los registrados
(``ifaz``, ``compacto``, ``amplio``, ``redondeado``, ``plano``,
``compacto+flat``) y ver una vista previa con widgets que responden a las
vars `--s-*` (botones, entradas, frames, progress, checkbox, scrollbar).

Uso::

    python examples/style_demo.py            # interactivo
    python examples/style_demo.py --auto     # cicla estilos y cierra solo
                                           # (para CI/IA; verifica por stdout)

En --auto no requiere un humano: aplica cada estilo en turnos, imprime el
estilo actual y cierra la ventana tras --timeout-ms.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _demo_auto import parse_auto_argv

from iskg import (
    Application,
    Button,
    CheckBox,
    ComboBox,
    Entry,
    Frame,
    Label,
    ProgressBar,
    ScrollBar,
)
from iskg.styles import available_styles, resolve_style


def build_app() -> Application:
    app = Application(title="Style demo", width=760, height=620)
    app.set_style("ifaz")

    styles = available_styles()
    # índice inicial: ifaz
    try:
        initial = styles.index("ifaz")
    except ValueError:
        initial = 0

    root = Frame(parent=None)
    root.grid_columnconfigure(0, weight=1)

    header = Label(parent=root, text="Selector de estilo (geometría)")
    header.grid(row=0, column=0, pady=(0, 4))

    status = Label(
        parent=root,
        text=f"Estilo actual: {app.current_style()} "
        f"(btn h={resolve_style('ifaz')['--s-btn-height']})",
    )
    status.grid(row=1, column=0, pady=(0, 6))

    combo = ComboBox(parent=root, values=styles, current=initial)
    combo.grid(row=2, column=0, sticky="we", padx=12, pady=(0, 6))

    preview = Frame(parent=root, text="Vista previa")
    preview.grid(row=3, column=0, sticky="we", padx=12, pady=(0, 6))

    # Widgets que responden a las vars --s-* (heights/padding/radios/progress).
    Button(parent=preview, text="Botón normal").grid(row=0, column=0, padx=4, pady=4, sticky="w")
    Button(parent=preview, text="Peligro", style="danger").grid(
        row=0, column=1, padx=4, pady=4, sticky="w"
    )
    Entry(parent=preview, text="texto de ejemplo").grid(
        row=1, column=0, columnspan=2, sticky="we", padx=4, pady=4
    )
    frame = Frame(parent=preview, text="Frame (radius/padding)")
    frame.grid(row=2, column=0, columnspan=2, sticky="we", padx=4, pady=4)
    Label(parent=frame, text="Dentro del frame").grid(row=0, column=0, padx=4, pady=2)
    bar = ProgressBar(parent=preview, value=65, show_text=True)
    bar.grid(row=3, column=0, columnspan=2, sticky="we", padx=4, pady=4)
    cb = CheckBox(parent=preview, text="Checkbox (gap/radius)")
    cb.grid(row=4, column=0, columnspan=2, sticky="w", padx=4, pady=4)
    sb = ScrollBar(parent=preview, orient="vertical", value=30, height=70)
    sb.grid(row=5, column=0, sticky="w", padx=4, pady=4)

    log: list[str] = []

    def apply_style(name: str) -> None:
        app.set_style(name)
        v = resolve_style(name)
        status.text = (
            f"Estilo actual: {app.current_style()} "
            f"(btn h={v['--s-btn-height']}, pad-x={v['--s-btn-pad-x']}, "
            f"radius-btn={v['--s-radius-button']}, shadow={v['--s-shadow-strength']})"
        )
        log.append(f"{app.current_style()}")

    def apply_selected() -> None:
        apply_style(styles[combo.current])

    def cycle() -> None:
        idx = (styles.index(app.current_style()) + 1) % len(styles)
        combo.current = idx
        apply_style(styles[idx])

    btn_apply = Button(parent=root, text="Aplicar estilo", command=apply_selected)
    btn_apply.grid(row=4, column=0, pady=(0, 4))
    btn_cycle = Button(parent=root, text="Siguiente estilo", command=cycle)
    btn_cycle.grid(row=5, column=0, pady=(0, 6))

    # Sincroniza la vista previa con el estilo activo por defecto (ifaz).
    apply_style("ifaz")

    app.add(root)
    # Exponemos el log/estado para que --auto lo verifique por stdout.
    app._style_demo_log = log  # type: ignore[attr-defined]
    app._style_demo_combo = combo  # type: ignore[attr-defined]
    return app


def _auto_cycle(app: Application) -> None:
    """En --auto: cicla todos los estilos, loguea y cierra al final."""
    from iskg.styles import available_styles

    styles = available_styles()
    idx = {"n": -1}
    total = len(styles)

    def step() -> None:
        idx["n"] = (idx["n"] + 1) % total
        name = styles[idx["n"]]
        app.set_style(name)
        print(f"[style_demo] aplicado: {app.current_style()}", flush=True)
        if idx["n"] + 1 >= total:
            app.quit()

    for i in range(total):
        app.after(120 + i * 100, step)


if __name__ == "__main__":
    args = parse_auto_argv()
    app = build_app()
    if args.auto:
        _auto_cycle(app)
        app.run()  # los pasos (after) cierran con app.quit
    else:
        app.run()
