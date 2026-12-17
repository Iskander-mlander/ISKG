"""Editor de estilos (herramienta interna, Fase 6).

Permite:
- Ver/el seleccionar estilos (built-in + guardados por el usuario).
- Aplicar un estilo en caliente (``app.set_style``).
- Guardar el estilo actual con un nombre nuevo (JSON en ``user_config_dir()/styles``).
- Cargar/borrar estilos guardados.

Uso::

    python examples/style_editor.py            # interactivo
    python examples/style_editor.py --auto     # demo/CI: aplica, guarda, borra, cierra

En --auto no requiere un humano: ejecuta una secuencia y loguea por stdout.
"""

from __future__ import annotations

import contextlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _demo_auto import parse_auto_argv

from iskg import Application, Button, Frame, Label, ListBox
from iskg import styles_store as store
from iskg.styles import available_styles, resolve_style


def build_app() -> Application:
    app = Application(title="Style editor", width=720, height=640)
    # Registra los estilos guardados por el usuario (si los hay).
    store.register_user_styles(app)

    styles = available_styles()
    try:
        initial = styles.index("ifaz")
    except ValueError:
        initial = 0

    root = Frame(parent=None)
    root.grid_columnconfigure(0, weight=1)

    header = Label(parent=root, text="Editor de estilos")
    header.grid(row=0, column=0, pady=(0, 4))

    status = Label(
        parent=root,
        text=f"Estilo actual: {app.current_style()}  |  guardados: {len(store.list_user_styles())}",
    )
    status.grid(row=1, column=0, pady=(0, 6))

    listbox = ListBox(parent=root, values=styles, height=8)
    listbox.grid(row=2, column=0, sticky="we", padx=12, pady=(0, 6))
    with contextlib.suppress(Exception):
        listbox.selected_index = initial

    def refresh_status() -> None:
        status.text = (
            f"Estilo actual: {app.current_style()}  |  guardados: {len(store.list_user_styles())}"
        )

    def apply_selected() -> None:
        try:
            name = styles[listbox.selected_index]
        except (IndexError, TypeError):
            return
        app.set_style(name)
        refresh_status()
        print(f"[style_editor] aplicado: {app.current_style()}", flush=True)

    btn_apply = Button(parent=root, text="Aplicar seleccionado", command=apply_selected)
    btn_apply.grid(row=3, column=0, pady=(0, 4))

    # Guardar como...
    name_entry_frame = Frame(parent=root, text="Guardar como")
    name_entry_frame.grid(row=4, column=0, sticky="we", padx=12, pady=(0, 4))
    from iskg import Entry  # local para no alterar el orden de imports de arriba

    name_entry = Entry(parent=name_entry_frame, text="", placeholder="nuevo nombre")
    name_entry.grid(row=0, column=0, sticky="we", padx=(0, 6))
    btn_save = Button(
        parent=name_entry_frame,
        text="Guardar",
        command=lambda: _save_current(app, name_entry, refresh_status),
    )
    btn_save.grid(row=0, column=1)

    # Cargar / borrar (estilos del usuario)
    btns = Frame(parent=root, text="Estilos guardados")
    btns.grid(row=5, column=0, sticky="we", padx=12, pady=(6, 4))
    btn_load = Button(parent=btns, text="Cargar último guardado", command=_load_last)
    btn_load.grid(row=0, column=0, padx=(0, 4))
    btn_del = Button(parent=btns, text="Borrar último guardado", command=_delete_last)
    btn_del.grid(row=0, column=1)

    # Aplica el actual (ifaz) para empezar coherente.
    apply_selected()

    app.add(root)
    app._style_editor_log: list[str] = []  # type: ignore[attr-defined]
    return app


def _save_current(app: Application, name_entry, refresh) -> None:
    name = (name_entry.text or "").strip()
    if not name:
        print("[style_editor] guardado: falta nombre", flush=True)
        return
    # Captura el estilo activo: si es built-in, partimos de sus vars; si es
    # custom ya guardado, partimos de las suyas. Aquí guardamos el estilo
    # actual tal cual (resolve_style devuelve su dict).

    vars_ = dict(resolve_style(app.current_style()))
    try:
        path = store.save_style(name, vars_)
        print(f"[style_editor] guardado '{name}' en {path}", flush=True)
    except Exception as e:  # pragma: no cover
        print(f"[style_editor] error guardando: {e}", flush=True)
    refresh()


def _load_last() -> None:
    names = store.list_user_styles()
    if not names:
        print("[style_editor] no hay guardados", flush=True)
        return
    name = names[-1]
    loaded = store.load_style(name)
    if loaded is None:
        return
    # Registra y aplica.
    # (El app no está aquí en esta firma; se resuelve vía global para el demo.)
    _ACTIVE_APP.register_style(name, loaded)  # type: ignore[attr-defined]
    _ACTIVE_APP.set_style(name)  # type: ignore[attr-defined]
    print(f"[style_editor] cargado: {name}", flush=True)


def _delete_last() -> None:
    names = store.list_user_styles()
    if not names:
        print("[style_editor] no hay guardados", flush=True)
        return
    name = names[-1]
    ok = store.delete_style(name)
    print(f"[style_editor] borrar '{name}': {ok}", flush=True)


_ACTIVE_APP: Application | None = None


if __name__ == "__main__":
    args = parse_auto_argv()
    app = build_app()
    _ACTIVE_APP = app  # type: ignore[assignment]
    if args.auto:
        # Secuencia CI: aplicar varios, guardar uno, cargarlo, borrarlo, cerrar.
        log = app._style_editor_log  # type: ignore[attr-defined]

        def step1() -> None:
            app.set_style("compacto")
            print(f"[style_editor] auto: compacto -> {app.current_style()}", flush=True)

        def step2() -> None:
            # Guardar el estilo actual como "auto-guardado".
            from iskg.styles import resolve_style

            store.save_style("auto-guardado", dict(resolve_style(app.current_style())))
            print("[style_editor] auto: guardado auto-guardado", flush=True)

        def step3() -> None:
            app.set_style("compacto+flat")
            print(f"[style_editor] auto: compacto+flat -> {app.current_style()}", flush=True)

        def step4() -> None:
            _load_last()
            print(f"[style_editor] auto tras cargar: {app.current_style()}", flush=True)

        def step5() -> None:
            _delete_last()
            print("[style_editor] auto tras borrar", flush=True)
            app.quit()

        for i, fn in enumerate([step1, step2, step3, step4, step5]):
            app.after(150 + i * 150, fn)
        app.run()
    else:
        app.run()
