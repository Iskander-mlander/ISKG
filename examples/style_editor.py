"""Editor de estilos (herramienta interna, Fase 6) — formulario real.

Permite **editar** los campos geométricos de un estilo (no solo aplicarlo),
aplicar en caliente (``app.set_style``/``register_style``) y **guardar** el
estilo editado como JSON en ``user_config_dir()/styles/`` (y cargar/borrar).

Campos exponidos (los del modelo `Style`, agrupados):
  Principal:  botón h/pad/fs, entrada h/pad/fs, radios (btn/entry/frame/card/
              pill), border width/style, shadow, glow, transition, gap.
  Avanzado:   frame padding, label font, progress h/radius, control gap/font/
              padding, scrollbar size, menubar h/font + item pad-x,
              menu item pad-y, menu radius/sep margin/sc/ico font,
              list item pad-y/x, grid font/cell pad-y, tree font.

Uso::

    python examples/style_editor.py            # interactivo
    python examples/style_editor.py --auto     # demo/CI: edita, guarda, carga,
                                              # borra y cierra (loguea por stdout)

En --auto no requiere un humano: ejecuta una secuencia y cierra.
"""

from __future__ import annotations

import contextlib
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
    ListBox,
)
from iskg import styles_store as store
from iskg.styles import available_styles, resolve_style

# (var CSS, etiqueta amigable, tipo, opc)
# tipo: "int" (px), "float" (0-1), "style" (sólido/dashed/none), "bool"
_FIELD_SPECS: list[tuple[str, str, str]] = [
    ("--s-btn-height", "Botón altura (px)", "int"),
    ("--s-btn-pad-x", "Botón padding-x (px)", "int"),
    ("--s-btn-font-size", "Botón font-size (px)", "int"),
    ("--s-entry-height", "Entrada altura (px)", "int"),
    ("--s-entry-pad-x", "Entrada padding-x (px)", "int"),
    ("--s-entry-font-size", "Entrada font-size (px)", "int"),
    ("--s-radius-button", "Radio botón", "rad"),
    ("--s-radius-entry", "Radio entrada", "rad"),
    ("--s-radius-frame", "Radio frame", "rad"),
    ("--s-radius-card", "Radio card", "rad"),
    ("--s-border-width", "Borde grosor (px)", "int"),
    ("--s-border-style", "Borde estilo", "style"),
    ("--s-shadow-strength", "Sombra (0-1)", "float"),
    ("--s-transition-speed", "Transición (s)", "float"),
    ("--s-gap-default", "Gap (px)", "int"),
    # avanzado
    ("--s-frame-padding", "Frame padding (px)", "int"),
    ("--s-label-font-size", "Label font-size (px)", "int"),
    ("--s-progress-height", "Progress altura (px)", "int"),
    ("--s-progress-radius", "Radio progress", "rad"),
    ("--s-control-gap", "Control gap (px)", "int"),
    ("--s-control-font-size", "Control font-size (px)", "int"),
    ("--s-scrollbar-size", "Scrollbar tamaño (px)", "int"),
    ("--s-menubar-height", "Menubar altura (px)", "int"),
    ("--s-menubar-font-size", "Menubar font-size (px)", "int"),
    ("--s-menu-item-padding-y", "Menu item padding-y (px)", "int"),
    ("--s-menu-radius", "Radio menú", "rad"),
    ("--s-list-item-padding-y", "List item padding-y (px)", "int"),
    ("--s-list-item-padding-x", "List item padding-x (px)", "int"),
    ("--s-grid-font-size", "Grid font-size (px)", "int"),
    ("--s-grid-cell-padding-y", "Grid cell padding-y (px)", "int"),
    ("--s-tree-font-size", "Tree font-size (px)", "int"),
    ("--s-menubar-item-padding-x", "Menubar item padding-x (px)", "int"),
]
_RADII = ["0", "2", "3", "4", "6", "8", "10", "50%"]

# Estado del formulario: var -> (widget, tipo)
_form: dict[str, tuple[object, str]] = {}
_glow_check: CheckBox | None = None
_app: Application | None = None
_listbox: ListBox | None = None
_name_entry: Entry | None = None
_status: Label | None = None


def _num(v: str, default: float) -> float:
    try:
        return float(str(v).strip())
    except ValueError:
        return default


def _read_vars() -> dict[str, str]:
    """Lee el formulario y devuelve el dict de vars CSS."""
    out: dict[str, str] = {}
    for var, _label, kind in _FIELD_SPECS:
        widget, _k = _form.get(var, (None, kind))
        if widget is None:
            continue
        # Combo (rad/style) tiene .value; Entry (int/float) tiene .text.
        is_combo = hasattr(widget, "current") and hasattr(widget, "value")
        raw = widget.value if is_combo else widget.text
        if kind == "int":
            out[var] = f"{int(round(_num(raw, 0)))}px"
        elif kind == "float":
            out[var] = f"{_num(raw, 0.0)}"
        elif kind == "style":
            out[var] = (raw or "solid").strip() or "solid"
        elif kind == "rad":
            out[var] = (raw or "2px").strip() or "2px"
    # glow: CheckBox
    if _glow_check is not None:
        out["--s-glow"] = "1" if _glow_check.checked else "0"
    return out


def _populate_form(vars_: dict[str, str]) -> None:
    """Rellena los campos del formulario con las vars del estilo dado."""
    for var, _label, kind in _FIELD_SPECS:
        widget, _k = _form.get(var, (None, kind))
        if widget is None:
            continue
        val = vars_.get(var, "")
        if kind == "style":
            widget.value = val or "solid"
        elif kind == "rad":
            # el Combo espera uno de _RADII ("2"/"50%"...); si el valor trae
            # "px", lo normaliza a la forma de la lista.
            normalized = val
            if normalized.endswith("px"):
                normalized = normalized[:-2]
            widget.value = normalized or "2"
        else:
            widget.text = str(val)


def _build_form(parent: Frame) -> None:
    global _glow_check
    row = 0

    def section(title: str) -> None:
        nonlocal row
        Label(parent=parent, text=title, color="cyan").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(8, 2)
        )
        row += 1

    def field(var: str, label: str, kind: str, width: int = 10) -> None:
        nonlocal row
        Label(parent=parent, text=label, width=26).grid(
            row=row, column=0, sticky="e", padx=(0, 6), pady=1
        )
        if kind == "rad":
            combo = ComboBox(parent=parent, values=_RADII, width=width)
            # inicializa con el default (2px/50%)
            combo.value = "2px"
            _form[var] = (combo, kind)
            combo.grid(row=row, column=1, sticky="w", pady=1)
        elif kind == "style":
            combo = ComboBox(parent=parent, values=["solid", "dashed", "none"], width=width)
            combo.value = "solid"
            _form[var] = (combo, kind)
            combo.grid(row=row, column=1, sticky="w", pady=1)
        elif kind == "float":
            ent = Entry(parent=parent, text="0", width=width)
            _form[var] = (ent, kind)
            ent.grid(row=row, column=1, sticky="w", pady=1)
        else:  # int
            ent = Entry(parent=parent, text="0", width=width)
            _form[var] = (ent, kind)
            ent.grid(row=row, column=1, sticky="w", pady=1)
        row += 1

    section("Principal (botón/entrada/radios/borde/sombra/glow/transición/gap)")
    for var, label, kind in _FIELD_SPECS[:15]:
        field(var, label, kind)

    # glow checkbox aparte
    global _glow_check
    _glow_check = CheckBox(parent=parent, text="Glow activo (--s-glow)")
    _glow_check.grid(row=row, column=0, columnspan=2, sticky="w", pady=(4, 2))
    row += 1

    section("Avanzado (frame/label/progress/controles/menú/list/grid/tree)")
    for var, label, kind in _FIELD_SPECS[15:]:
        field(var, label, kind)


def _refresh_status(app: Application) -> None:
    if _status is not None:
        _status.text = (
            f"Estilo actual: {app.current_style()}  |  guardados: {len(store.list_user_styles())}"
        )


def _apply_from_form() -> None:
    assert _app is not None
    vars_ = _read_vars()
    name = app_current_name()
    # Si el estilo actual es built-in, sobrescribimos ese nombre con las ediciones;
    # si es uno guardado, reemplazamos; si no, usamos su nombre.
    if name in available_styles() or name in store.list_user_styles():
        _app.register_style(name, vars_)
        _app.set_style(name)
    else:
        _app.register_style(name, vars_)
        _app.set_style(name)
    _refresh_status(_app)
    print(f"[style_editor] aplicado/editar: {name}", flush=True)


def app_current_name() -> str:
    assert _app is not None
    return _app.current_style()


def _save_as() -> None:
    assert _app is not None and _name_entry is not None
    name = (_name_entry.text or "").strip()
    if not name:
        print("[style_editor] guardar: falta nombre", flush=True)
        return
    vars_ = _read_vars()
    # Si el nombre es un built-in, guardamos copia con sufijo para no borrar el built-in
    if name in available_styles():
        name = f"{name}-custom"
    path = store.save_style(name, vars_)
    print(f"[style_editor] guardado '{name}' en {path}", flush=True)
    _refresh_status(_app)


def _load_last() -> None:
    assert _app is not None
    names = store.list_user_styles()
    if not names:
        print("[style_editor] no hay guardados", flush=True)
        return
    name = names[-1]
    loaded = store.load_style(name)
    if loaded is None:
        return
    _app.register_style(name, loaded)
    _app.set_style(name)
    _populate_form(loaded)
    _refresh_status(_app)
    print(f"[style_editor] cargado: {name}", flush=True)


def _delete_last() -> None:
    assert _app is not None
    names = store.list_user_styles()
    if not names:
        print("[style_editor] no hay guardados", flush=True)
        return
    name = names[-1]
    ok = store.delete_style(name)
    print(f"[style_editor] borrar '{name}': {ok}", flush=True)
    _refresh_status(_app)


def _select_changed() -> None:
    assert _app is not None and _listbox is not None
    try:
        name = available_styles()[_listbox.selected_index]
    except (IndexError, TypeError):
        return
    _app.set_style(name)
    _populate_form(resolve_style(name))
    _refresh_status(_app)


def build_app() -> Application:
    global _app, _listbox, _name_entry, _status, _glow_check
    app = Application(title="Style editor", width=820, height=720)
    _app = app
    store.register_user_styles(app)

    styles = available_styles()
    root = Frame(parent=None)
    root.grid_columnconfigure(0, weight=1)

    Label(parent=root, text="Editor de estilos (geometría)").grid(row=0, column=0, pady=(8, 2))
    _status = Label(parent=root, text="")
    _status.grid(row=1, column=0, pady=(0, 6))

    list_row = Frame(parent=root)
    list_row.grid(row=2, column=0, sticky="we", padx=12, pady=(0, 6))
    _listbox = ListBox(parent=list_row, values=styles, height=7)
    _listbox.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    with contextlib.suppress(Exception):
        _listbox.selected_index = styles.index("ifaz")
    _listbox.bind("change", lambda _e: _select_changed())
    btn_apply_list = Button(parent=list_row, text="Aplicar lista", command=_apply_from_form)
    btn_apply_list.grid(row=0, column=1, sticky="n")

    # Formulario en un scrollable/frames
    form_host = Frame(parent=root, text="Campos del estilo")
    form_host.grid(row=3, column=0, sticky="nsew", padx=12, pady=(0, 6))
    form_host.grid_columnconfigure(0, weight=1)
    _build_form(form_host)

    # Nombre + guardar
    save_row = Frame(parent=root, text="Guardar como")
    save_row.grid(row=4, column=0, sticky="we", padx=12, pady=(0, 6))
    _name_entry = Entry(parent=save_row, text="", placeholder="nuevo nombre")
    _name_entry.grid(row=0, column=0, sticky="we", padx=(0, 6))
    btn_save = Button(parent=save_row, text="Guardar como", command=_save_as)
    btn_save.grid(row=0, column=1)

    # Acciones
    act_row = Frame(parent=root)
    act_row.grid(row=5, column=0, sticky="we", padx=12, pady=(0, 6))
    btn_apply = Button(parent=act_row, text="Aplicar formulario", command=_apply_from_form)
    btn_apply.grid(row=0, column=0, padx=(0, 4))
    btn_reset = Button(parent=act_row, text="Reset ifaz", command=lambda: _reset(app))
    btn_reset.grid(row=0, column=1, padx=(0, 4))
    btn_load = Button(parent=act_row, text="Cargar último", command=_load_last)
    btn_load.grid(row=0, column=2, padx=(0, 4))
    btn_del = Button(parent=act_row, text="Borrar último", command=_delete_last)
    btn_del.grid(row=0, column=3)

    # Rellena el formulario con el estilo actual (ifaz)
    _populate_form(resolve_style(app.current_style()))
    _refresh_status(app)

    app.add(root)
    return app


def _reset(app: Application) -> None:
    app.set_style("ifaz")
    _populate_form(resolve_style("ifaz"))
    _refresh_status(app)
    print("[style_editor] reset a ifaz", flush=True)


def _auto_session(app: Application) -> None:
    """Secuencia CI: editar, aplicar, guardar, cargar, borrar, cerrar."""

    def log(msg: str) -> None:
        print(f"[style_editor] auto: {msg}", flush=True)

    def step1() -> None:
        # Editar altura del botón a 26 y aplicar
        ent, _kind = _form["--s-btn-height"]
        ent.text = "26"
        _apply_from_form()
        log(f"editado btn-height=26 -> {app.current_style()}")

    def step2() -> None:
        _name_entry.text = "auto-editado"
        _save_as()

    def step3() -> None:
        # Cargar el guardado por nombre (determinista, no "último")
        loaded = store.load_style("auto-editado")
        if loaded is not None:
            _app.register_style("auto-editado", loaded)
            _app.set_style("auto-editado")
            _populate_form(loaded)
            _refresh_status(_app)
            print(
                f"[style_editor] auto: cargado auto-editado -> {app.current_style()}", flush=True
            )
        else:
            print("[style_editor] auto: no encontré auto-editado", flush=True)

    def step4() -> None:
        ok = store.delete_style("auto-editado")
        print(f"[style_editor] auto: borrar auto-editado -> {ok}", flush=True)
        app.quit()

    for i, fn in enumerate([step1, step2, step3, step4]):
        app.after(150 + i * 200, fn)


if __name__ == "__main__":
    args = parse_auto_argv()
    app = build_app()
    if args.auto:
        _auto_session(app)
        app.run()
    else:
        app.run()
