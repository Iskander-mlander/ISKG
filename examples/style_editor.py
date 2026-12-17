"""Editor de estilos ISKG (Fase 6): árbol de widgets, props y vista previa.

La pantalla se divide en dos zonas separadas por **splitters** (``PanedWindow``
de la propia librería, arrastrables con el ratón):

* **Izquierda** — árbol jerárquico de widgets agrupados en 8 grupos.
* **Derecha** — dividida a su vez por un splitter vertical: **propiedades**
  arriba y **vista previa** abajo.

Selección unitaria: al elegir un widget del árbol solo se editan *sus*
propiedades y solo se previsualiza *ese* widget (los demás quedan ocultos).
Elegir un grupo muestra todos los widgets del grupo. Un widget sin variables
``--s`` propias (Badge, ComboBox, Card…) no tiene nada que editar: el panel
lo indica y deja las filas vacías, en lugar de fingir que sus controles
afectan a ese widget.

Cada control depende del tipo de propiedad: SpinBox para píxeles (altura,
font-size, paddings), cuatro SpinBoxes para el shorthand de un frame, combo
estrecho para radios y bordes, Slider para la transición y un grupo de cuatro
checkboxes para la alineación de la vista previa.

Cada cambio se aplica en caliente (``app.register_style`` + ``app.set_style``),
así que toda la ventana —vista previa incluida— refleja el valor nuevo al
instante. La alineación **no** es una variable CSS: es una propiedad de la
vista previa (``justify-content`` del contenedor y ``align-self`` de cada
muestra), de modo que el CSS de la librería no se toca.

El estado de la ventana se recuerda entre sesiones en
``user_config_dir()/style_editor_layout.json``: geometría (posición y tamaño)
y posición de los dos splitters, leídos al arrancar y grabados al cerrar (y
cada vez que se arrastra un divisor). En ``--auto`` ese fichero se redirige a
uno temporal, para que una corrida de CI no pisar la geometría real.

El estilo de trabajo nunca es un built-in: se deriva del base como
``<base>-edit``, así ``iskg.styles.STYLES`` queda intacto. Solo se exponen
variables **vivas** (las que consume ``iskg/themes/ifaz.css``).

Uso::

    python examples/style_editor.py            # interactivo
    python examples/style_editor.py --auto     # secuencia CI + cierre

En ``--auto`` no se necesita un humano: edita, alinea, guarda, carga, borra
y cierra, logueando por stdout.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _demo_auto import parse_auto_argv

from iskg import (
    Application,
    Badge,
    Button,
    Card,
    CheckBox,
    ComboBox,
    DataGrid,
    Entry,
    Frame,
    Label,
    ListBox,
    MenuBar,
    PanedWindow,
    ProgressBar,
    RadioButton,
    ScrollBar,
    Separator,
    Slider,
    SpinBox,
    Text,
    ToggleSwitch,
    TreeView,
)
from iskg import styles_store as store
from iskg._platform import user_config_dir
from iskg.styles import available_styles, resolve_style

# ── Opciones de combo (label -> CSS se toma como primer token) ──────────────

_RADII = [
    "0px (rectas)",
    "2px (cuadradas)",
    "3px",
    "4px (suaves)",
    "6px",
    "8px",
    "10px",
    "12px (redondas)",
    "16px",
    "50% (píldora)",
]
_BORDERS = [
    "solid (sólido)",
    "dashed (discontinuo)",
    "dotted (punteado)",
    "double (doble)",
    "none (sin borde)",
]

# ── Propiedades expuestas (solo vars vivas de ifaz.css) ─────────────────────
# tipo: "px" (1 SpinBox), "px2" (V/H), "px4" (T/R/B/L), "rad" y "line"
# (Combo estrecho), "slider" (rango continuo).
_PROPS: list[tuple[str, str, str, object]] = [
    ("--s-radius-button", "Radio de botones/badges", "rad", _RADII),
    ("--s-radius-entry", "Radio de entradas", "rad", _RADII),
    ("--s-radius-frame", "Radio de frames", "rad", _RADII),
    ("--s-btn-height", "Altura del botón (px)", "px", (12, 60, 1)),
    ("--s-btn-pad-x", "Padding X del botón (px)", "px", (0, 40, 1)),
    ("--s-btn-font-size", "Fuente del botón (px)", "px", (6, 30, 1)),
    ("--s-entry-height", "Altura de la entrada (px)", "px", (14, 50, 1)),
    ("--s-entry-pad-x", "Padding X de la entrada (px)", "px", (0, 40, 1)),
    ("--s-entry-font-size", "Fuente de la entrada (px)", "px", (6, 30, 1)),
    ("--s-control-gap", "Separación de controles (px)", "px", (0, 24, 1)),
    ("--s-control-font-size", "Fuente de controles (px)", "px", (6, 24, 1)),
    ("--s-control-padding", "Padding de controles (V/H)", "px2", (0, 30, 1)),
    ("--s-frame-padding", "Padding del frame (T/R/B/L)", "px4", (0, 40, 1)),
    ("--s-label-font-size", "Fuente de etiquetas (px)", "px", (6, 30, 1)),
    ("--s-progress-height", "Altura de la barra (px)", "px", (4, 40, 1)),
    ("--s-progress-radius", "Radio de la barra", "rad", _RADII),
    ("--s-list-item-padding-y", "Lista: padding Y (px)", "px", (0, 24, 1)),
    ("--s-list-item-padding-x", "Lista: padding X (px)", "px", (0, 30, 1)),
    ("--s-tree-font-size", "Árbol: fuente (px)", "px", (6, 24, 1)),
    ("--s-grid-font-size", "Grid: fuente (px)", "px", (6, 24, 1)),
    ("--s-grid-cell-padding-y", "Grid: padding de celda (px)", "px", (0, 24, 1)),
    ("--s-menubar-height", "Altura de la barra de menú (px)", "px", (14, 48, 1)),
    ("--s-menubar-font-size", "Fuente de la barra de menú (px)", "px", (6, 24, 1)),
    ("--s-menubar-item-padding-x", "Menú: padding X del ítem (px)", "px", (0, 30, 1)),
    ("--s-menu-item-padding-y", "Menú: padding Y del ítem (px)", "px", (0, 20, 1)),
    ("--s-menu-radius", "Radio del menú desplegable", "rad", _RADII),
    ("--s-menu-sc-font-size", "Menú: fuente del atajo (px)", "px", (6, 20, 1)),
    ("--s-menu-ico-font-size", "Menú: fuente del icono (px)", "px", (6, 24, 1)),
    ("--s-menu-sep-margin-y", "Menú: margen Y del separador (px)", "px", (0, 20, 1)),
    ("--s-menu-sep-margin-x", "Menú: margen X del separador (px)", "px", (0, 30, 1)),
    ("--s-scrollbar-size", "Tamaño del scroll (px)", "px", (4, 30, 1)),
    ("--s-border-width", "Grosor del borde (px)", "px", (0, 6, 1)),
    ("--s-border-style", "Estilo del borde", "line", _BORDERS),
    ("--s-transition-speed", "Velocidad de transición (s)", "slider", (0.0, 1.0, 0.01)),
]

_FIELDS: dict[str, tuple[str, object]] = {var: (kind, extra) for var, _l, kind, extra in _PROPS}
_LABELS: dict[str, str] = {var: label for var, label, _k, _e in _PROPS}

# ── Previsualizaciones (una por widget del catálogo) ────────────────────────
# Cada hoja del árbol tiene su propio contenedor, así que al elegir un widget
# solo se enseña ese; un grupo enseña a la vez los de sus hojas.


def _pv_boton(parent: Frame) -> None:
    Button(parent=parent, text="Aceptar").pack(side="top", pady=(0, 4))
    Button(parent=parent, text="Peligro", variant="danger").pack(side="top", pady=(0, 4))
    Button(parent=parent, text="Deshabilitado", disabled=True).pack(side="top")


def _pv_badge(parent: Frame) -> None:
    Badge(parent=parent, text="nuevo", variant="success").pack(side="top", pady=(0, 4))
    Badge(parent=parent, text="en curso", variant="warn").pack(side="top", pady=(0, 4))
    Badge(parent=parent, text="falló", variant="error").pack(side="top")


def _pv_entrada(parent: Frame) -> None:
    Entry(parent=parent, text="", placeholder="Escribe aquí...", width=210).pack(side="top")


def _pv_spinbox(parent: Frame) -> None:
    SpinBox(parent=parent, value=7, from_=0, to=99, width=130).pack(side="top", pady=(0, 5))
    Label(parent=parent, text="Valor entre 0 y 99", fg="var(--text-dim)").pack(side="top")


def _pv_combobox(parent: Frame) -> None:
    ComboBox(parent=parent, values=["Opción uno", "Opción dos", "Opción tres"], width=170).pack(
        side="top"
    )


def _pv_checkbox(parent: Frame) -> None:
    CheckBox(parent=parent, text="Casilla marcada", checked=True).pack(side="top", pady=(0, 4))
    CheckBox(parent=parent, text="Casilla libre").pack(side="top")


def _pv_radiobutton(parent: Frame) -> None:
    RadioButton(parent=parent, text="Opción A", group="pv", selected=True).pack(
        side="top", pady=(0, 4)
    )
    RadioButton(parent=parent, text="Opción B", group="pv").pack(side="top")


def _pv_toggleswitch(parent: Frame) -> None:
    ToggleSwitch(parent=parent, text="Interruptor", checked=True).pack(side="top", pady=(0, 4))
    ToggleSwitch(parent=parent, text="Apagado").pack(side="top")


def _pv_frame(parent: Frame) -> None:
    frame = Frame(parent=parent, text="Frame con título")
    Label(parent=frame, text="Contenido dentro del frame").pack(side="top")
    frame.pack(side="top", fill="x")


def _pv_card(parent: Frame) -> None:
    card = Card(parent=parent, text="Card con sombra", padding=8, elevated=True)
    Label(parent=card, text="Contenido de la card").pack(side="top")
    card.pack(side="top", fill="x")


def _pv_separator(parent: Frame) -> None:
    Label(parent=parent, text="Contenido arriba").pack(side="top", pady=(0, 4))
    Separator(parent=parent).pack(side="top", fill="x", pady=4)
    Label(parent=parent, text="Contenido abajo").pack(side="top", pady=(4, 0))


def _pv_label(parent: Frame) -> None:
    Label(parent=parent, text="Una etiqueta (Label) con fuente configurable").pack(
        side="top", pady=(0, 5)
    )
    Label(parent=parent, text="Y otra atenuada", fg="var(--text-dim)").pack(side="top")


def _pv_texto(parent: Frame) -> None:
    Text(parent=parent, text="Área de texto multilínea", width=260, height=70).pack(side="top")


def _pv_progreso(parent: Frame) -> None:
    ProgressBar(parent=parent, value=65, width=230, show_text=True).pack(side="top")
    Label(parent=parent, text="Al 65 %", fg="var(--text-dim)").pack(side="top", pady=(4, 0))


def _pv_slider(parent: Frame) -> None:
    Slider(parent=parent, from_=0, to=100, value=45, width=230).pack(side="top", pady=(0, 6))
    Label(parent=parent, text="Valor 45 de 100", fg="var(--text-dim)").pack(side="top")


def _pv_listbox(parent: Frame) -> None:
    ListBox(parent=parent, items=["Uno", "Dos", "Tres", "Cuatro"], width=200, height=90).pack(
        side="top"
    )


def _pv_treeview(parent: Frame) -> None:
    TreeView(
        parent=parent,
        items=[
            {
                "text": "Proyecto",
                "open": True,
                "children": [{"text": "src"}, {"text": "docs"}],
            }
        ],
        width=200,
        height=90,
    ).pack(side="top")


def _pv_datagrid(parent: Frame) -> None:
    DataGrid(
        parent=parent,
        columns=["Nombre", "Estado"],
        rows=[["Alpha", "ok"], ["Beta", "pendiente"]],
        width=260,
        height=90,
    ).pack(side="top")


def _pv_scrollbar(parent: Frame) -> None:
    ScrollBar(parent=parent, orient="vertical", height=110, value=30).pack(side="top", pady=(0, 8))
    ScrollBar(parent=parent, orient="horizontal", width=170, value=45).pack(side="top")


def _build_sample_menubar(parent: Frame, with_shortcuts: bool) -> MenuBar:
    """Barra de menú de muestra (los ítems no ejecutan nada)."""
    menubar = MenuBar(parent=parent)
    archivo = menubar.add_menu("Archivo")
    archivo.add_item("Nuevo", shortcut="Ctrl+N" if with_shortcuts else "")
    archivo.add_item("Abrir…", shortcut="Ctrl+O" if with_shortcuts else "")
    if with_shortcuts:
        archivo.add_separator()
        archivo.add_item("Guardar", shortcut="Ctrl+S")
    ayuda = menubar.add_menu("Ayuda")
    ayuda.add_item("Acerca de", shortcut="F1" if with_shortcuts else "")
    return menubar


def _pv_menubar(parent: Frame) -> None:
    _build_sample_menubar(parent, with_shortcuts=False).pack(side="top", fill="x")


def _pv_menu(parent: Frame) -> None:
    # El despliegue se abre al pasar el ratón; en la vista previa lo abrimos
    # a demanda (_open_menu_preview) para que se vea el estilo del menú.
    global _menu_preview
    _menu_preview = _build_sample_menubar(parent, with_shortcuts=True)
    _menu_preview.pack(side="top", fill="x")


# ── Catálogo: 8 grupos / 22 widgets ─────────────────────────────────────────
# Cada hoja puede omitir "vars" (usa las del grupo) o traerla vacía (muestra
# las del grupo + aviso de que el widget no tiene variables propias).

_G1 = [
    "--s-btn-height",
    "--s-btn-pad-x",
    "--s-btn-font-size",
    "--s-radius-button",
    "--s-transition-speed",
]
_G2 = ["--s-radius-entry", "--s-entry-height", "--s-entry-pad-x", "--s-entry-font-size"]
_G3 = ["--s-control-gap", "--s-control-font-size", "--s-control-padding"]
_G4 = [
    "--s-radius-frame",
    "--s-frame-padding",
    "--s-border-width",
    "--s-border-style",
    "--s-transition-speed",
]
_G5 = ["--s-label-font-size"]
_G6 = ["--s-progress-height", "--s-progress-radius", "--s-transition-speed"]
_G7 = [
    "--s-radius-button",
    "--s-control-font-size",
    "--s-list-item-padding-y",
    "--s-list-item-padding-x",
    "--s-tree-font-size",
    "--s-grid-font-size",
    "--s-grid-cell-padding-y",
    "--s-border-width",
    "--s-border-style",
]
_G8 = [
    "--s-menubar-height",
    "--s-menubar-font-size",
    "--s-menubar-item-padding-x",
    "--s-control-gap",
    "--s-control-font-size",
    "--s-radius-frame",
    "--s-radius-button",
    "--s-menu-item-padding-y",
    "--s-menu-radius",
    "--s-menu-sc-font-size",
    "--s-menu-ico-font-size",
    "--s-menu-sep-margin-y",
    "--s-menu-sep-margin-x",
    "--s-scrollbar-size",
    "--s-border-width",
    "--s-border-style",
]

_CATALOG: list[dict] = [
    {
        "name": "Botones",
        "vars": _G1,
        "widgets": [
            {"name": "Botón", "build": _pv_boton},
            {"name": "Badge", "vars": [], "build": _pv_badge},
        ],
    },
    {
        "name": "Entradas",
        "vars": _G2,
        "widgets": [
            {"name": "Entrada", "build": _pv_entrada},
            {"name": "SpinBox", "vars": [], "build": _pv_spinbox},
            {"name": "ComboBox", "vars": [], "build": _pv_combobox},
        ],
    },
    {
        "name": "Selección",
        "vars": _G3,
        "widgets": [
            {"name": "CheckBox", "build": _pv_checkbox},
            {"name": "RadioButton", "build": _pv_radiobutton},
            {"name": "ToggleSwitch", "build": _pv_toggleswitch},
        ],
    },
    {
        "name": "Superficies",
        "vars": _G4,
        "widgets": [
            {"name": "Frame", "build": _pv_frame},
            {"name": "Card", "vars": [], "build": _pv_card},
            {"name": "Separator", "vars": [], "build": _pv_separator},
        ],
    },
    {
        "name": "Texto",
        "vars": _G5,
        "widgets": [
            {"name": "Label", "build": _pv_label},
            {"name": "Texto", "vars": [], "build": _pv_texto},
        ],
    },
    {
        "name": "Progreso",
        "vars": _G6,
        "widgets": [
            {"name": "ProgressBar", "build": _pv_progreso},
            {"name": "Slider", "vars": [], "build": _pv_slider},
        ],
    },
    {
        "name": "Datos",
        "vars": _G7,
        "widgets": [
            {
                "name": "ListBox",
                "vars": [
                    "--s-radius-button",
                    "--s-control-font-size",
                    "--s-list-item-padding-y",
                    "--s-list-item-padding-x",
                    "--s-border-width",
                    "--s-border-style",
                ],
                "build": _pv_listbox,
            },
            {
                "name": "TreeView",
                "vars": [
                    "--s-radius-button",
                    "--s-tree-font-size",
                    "--s-border-width",
                    "--s-border-style",
                ],
                "build": _pv_treeview,
            },
            {
                "name": "DataGrid",
                "vars": [
                    "--s-grid-font-size",
                    "--s-grid-cell-padding-y",
                    "--s-border-width",
                    "--s-border-style",
                ],
                "build": _pv_datagrid,
            },
        ],
    },
    {
        "name": "Menús y barras",
        "vars": _G8,
        "widgets": [
            {
                "name": "MenuBar",
                "vars": [
                    "--s-menubar-height",
                    "--s-menubar-font-size",
                    "--s-menubar-item-padding-x",
                    "--s-control-gap",
                    "--s-radius-frame",
                    "--s-border-width",
                    "--s-border-style",
                ],
                "build": _pv_menubar,
            },
            {
                "name": "Menú",
                "vars": [
                    "--s-menu-item-padding-y",
                    "--s-menu-radius",
                    "--s-menu-sc-font-size",
                    "--s-menu-ico-font-size",
                    "--s-menu-sep-margin-y",
                    "--s-menu-sep-margin-x",
                    "--s-control-gap",
                    "--s-control-font-size",
                    "--s-radius-frame",
                    "--s-border-width",
                    "--s-border-style",
                ],
                "build": _pv_menu,
            },
            {
                "name": "Barra de scroll",
                "vars": [
                    "--s-scrollbar-size",
                    "--s-radius-button",
                    "--s-border-width",
                    "--s-border-style",
                ],
                "build": _pv_scrollbar,
            },
        ],
    },
]

# ── Estado ──────────────────────────────────────────────────────────────────

_app: Application | None = None
_status: Label | None = None
_tree: TreeView | None = None
_hint: Label | None = None
_selection_label: Label | None = None
_name_entry: Entry | None = None
_base_combo: ComboBox | None = None
_saved_combo: ComboBox | None = None
_preview_host: Frame | None = None
_rows: dict[str, Frame] = {}
_ctrls: dict[str, list] = {}
# Vista previa: una Frame por hoja del catálogo, clave "Grupo/Widget".
_preview_frames: dict[str, Frame] = {}
_pw_main: PanedWindow | None = None
_pw_side: PanedWindow | None = None
# id de widget -> (clave de sash, PanedWindow): el arrastre vive en el DOM y
# solo vuelve a Python como evento "sash" (ver _install_sash_probe).
_pw_ids: dict[str, tuple[str, PanedWindow]] = {}
_sash: dict[str, float] = {"main": 0.26, "side": 0.52}
_layout: dict[str, Any] = {}
_menu_preview: MenuBar | None = None
_align_h: list[CheckBox] = []
_align_v: list[CheckBox] = []
_units: dict[str, str] = {}
_vars: dict[str, str] = {}
_align: dict[str, str] = {"h": "flex-start", "v": "flex-start"}
_base = "ifaz"
_work = "ifaz-edit"
_loading = False
# Estilos creados en *esta* sesión: son los únicos que se pueden volver a
# guardar (el resto ya existen y no se pisan).
_saved_this_session: set[str] = set()

# ── Persistencia de la ventana (geometría + splitters) ──────────────────────

LAYOUT_FILENAME = "style_editor_layout.json"
# En ``--auto`` el layout se redirige a un fichero temporal: una corrida de
# CI/prueba no debe pisar la geometría real de quien usa el editor.
_layout_override: Path | None = None
# Límites para no restaurar una ventana inservible (monitor desconectado,
# archivo corrupto…). La posición se deja libre: hay setups con varios
# monitores y coordenadas negativas legítimas.
_MIN_W, _MAX_W = 640, 4000
_MIN_H, _MAX_H = 480, 3000


def layout_path() -> Path:
    """JSON donde se recuerda la geometría y la posición de los splitters."""
    if _layout_override is not None:
        return _layout_override
    return user_config_dir() / LAYOUT_FILENAME


def _load_layout() -> dict[str, Any]:
    """Lee el layout guardado; devuelve {} si no existe o es basura."""
    try:
        data = json.loads(layout_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, Any] = {}
    for key in ("x", "y", "width", "height"):
        value = data.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            out[key] = int(value)
    for key in ("sash_main", "sash_side"):
        value = data.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            out[key] = min(0.95, max(0.05, float(value)))
    if "width" in out:
        out["width"] = min(_MAX_W, max(_MIN_W, out["width"]))
    if "height" in out:
        out["height"] = min(_MAX_H, max(_MIN_H, out["height"]))
    for key in ("x", "y"):
        if key in out:
            out[key] = max(-20000, min(20000, out[key]))
    return out


def _save_layout() -> None:
    """Escribe geometría y splitters (best effort: nunca rompe el cierre)."""
    payload: dict[str, Any] = dict(_layout)
    for key, pw in (("sash_main", _pw_main), ("sash_side", _pw_side)):
        if pw is not None:
            payload[key] = round(float(_sash.get(key.replace("sash_", ""), pw.sash_pos)), 4)
    if _app is not None:
        try:
            x, y, width, height = _app.geometry()
            payload.update({"x": int(x), "y": int(y), "width": int(width), "height": int(height)})
        except Exception:  # noqa: BLE001 — la ventana puede estar ya caída
            pass
    try:
        path = layout_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    except OSError as exc:
        _log(f"no pude guardar el layout: {exc}")
        return
    _layout.clear()
    _layout.update(payload)


def _install_sash_probe(app: Application) -> None:
    """Avisa desde JS cuando el usuario arrastra uno de los dos splitters.

    El ``PanedWindow`` muta el ``flex`` de sus paneles desde JS sin contarle
    nada a Python, así que hay que escuchar el ``mouseup`` del sash y medir el
    panel resultante. El evento llega por el puente normal
    (``iskg_bridge_event``) y lo recoge ``app.bind_all("sash", ...)``.
    """
    spec = {pw._id: orient for pw, orient in ((_pw_main, "h"), (_pw_side, "v")) if pw is not None}
    if not spec:
        return
    js = (
        "(function(){var spec=" + json.dumps(spec) + ";Object.keys(spec).forEach(function(id){"
        "var pw=document.getElementById(id);if(!pw)return;"
        "var sash=document.getElementById(id+'-sash-0');if(!sash)return;"
        "var horiz=spec[id]==='h',down=false;"
        "sash.addEventListener('mousedown',function(){down=true;});"
        "document.addEventListener('mouseup',function(){"
        "if(!down)return;down=false;"
        "var c=pw.children;if(c.length<3)return;"
        "var a=c[0].getBoundingClientRect(),b=c[2].getBoundingClientRect();"
        "var wa=horiz?a.width:a.height,wb=horiz?b.width:b.height,tot=wa+wb;"
        "if(!(tot>0))return;"
        "var pos=Math.max(0.05,Math.min(0.95,wa/tot));"
        "window.iskg_bridge_event(id,'sash',"
        "JSON.stringify({pos:Math.round(pos*1000)/1000}));"
        "});});})();"
    )
    app.inject_js(js)


def _on_sash(payload: object) -> None:
    """Guarda la nueva fracción del splitter que se acababa de arrastrar."""
    if not isinstance(payload, dict):
        return
    entry = _pw_ids.get(str(payload.get("widget", "")))
    pos = payload.get("pos")
    if entry is None or isinstance(pos, bool) or not isinstance(pos, (int, float)):
        return
    key, pw = entry
    value = round(min(0.95, max(0.05, float(pos))), 3)
    if abs(_sash.get(key, value) - value) < 1e-4:
        return
    _sash[key] = value
    pw.sash_pos = value  # coherencia si algo vuelve a renderizar el árbol
    _save_layout()
    _log(f"splitter {key} -> {value:.3f}")


def _log(msg: str) -> None:
    print(f"[style_editor] {msg}", flush=True)


# ── Lectura/escritura de valores ────────────────────────────────────────────


def _num(raw: object, default: float = 0.0) -> float:
    match = re.search(r"-?\d+(?:\.\d+)?", str(raw or ""))
    return float(match.group()) if match else float(default)


def _nums(raw: object, count: int) -> list[int]:
    parts = [int(round(_num(p, 0))) for p in str(raw or "").split()[:count]]
    while len(parts) < count:
        parts.append(0)
    return parts


def _option_css(text: str) -> str:
    text = (text or "").strip()
    return text.split()[0] if text else ""


def _parse_time(raw: object) -> tuple[float, str]:
    match = re.search(r"([0-9]*\.?[0-9]+)\s*(ms|s)?", str(raw or ""))
    if not match:
        return 0.12, "s"
    value = float(match.group(1))
    unit = match.group(2) or "s"
    return (value / 1000.0 if unit == "ms" else value), unit


def _fmt_time(seconds: float, unit: str) -> str:
    if unit == "ms":
        return f"{int(round(seconds * 1000))}ms"
    return f"{round(seconds, 3):g}s"


def _set_combo(combo: ComboBox, options: list[str], css: str) -> None:
    """Selecciona la opción cuyo primer token coincide con ``css``.

    Si el estilo trae un valor que no está en la lista, se añade como opción
    para que el combo nunca pierda el valor real.
    """
    css = (css or "").strip()
    tokens = [opt.split()[0] for opt in options]
    if css and css in tokens:
        combo.value = options[tokens.index(css)]
    elif css:
        combo.values = [css] + [opt for opt in options if opt.split()[0] != css]
        combo.value = css
    else:
        combo.value = options[0]


def _read_vars() -> dict[str, str]:
    """Lee todos los controles y devuelve el dict completo de vars CSS."""
    out: dict[str, str] = {}
    for var, (kind, _extra) in _FIELDS.items():
        ctrls = _ctrls.get(var)
        if not ctrls:
            continue
        if kind == "px":
            out[var] = f"{int(ctrls[0].value)}px"
        elif kind == "px2":
            out[var] = " ".join(f"{int(c.value)}px" for c in ctrls[:2])
        elif kind == "px4":
            out[var] = " ".join(f"{int(c.value)}px" for c in ctrls[:4])
        elif kind in ("rad", "line"):
            out[var] = _option_css(str(ctrls[0].value))
        elif kind == "slider":
            out[var] = _fmt_time(float(ctrls[0].value), _units.get(var, "s"))
    return out


def _populate(vars_: dict[str, str]) -> None:
    """Rellena los controles con las vars dadas (sin disparar aplicaciones)."""
    global _loading
    _loading = True
    try:
        for var, (kind, extra) in _FIELDS.items():
            ctrls = _ctrls.get(var)
            if not ctrls:
                continue
            raw = str(vars_.get(var, "") or "")
            if kind == "px":
                ctrls[0].value = int(_num(raw, 0))
            elif kind == "px2":
                for ctrl, value in zip(ctrls[:2], _nums(raw, 2), strict=False):
                    ctrl.value = value
            elif kind == "px4":
                for ctrl, value in zip(ctrls[:4], _nums(raw, 4), strict=False):
                    ctrl.value = value
            elif kind in ("rad", "line"):
                _set_combo(ctrls[0], list(extra), raw)  # type: ignore[arg-type]
            elif kind == "slider":
                seconds, unit = _parse_time(raw)
                _units[var] = unit
                ctrls[0].value = seconds
    finally:
        _loading = False


# ── Aplicación en caliente ──────────────────────────────────────────────────


def _refresh_status() -> None:
    if _status is not None:
        _status.text = (
            f"Estilo de trabajo: {_work}  ·  base: {_base}"
            f"  ·  guardados: {len(store.list_user_styles())}"
        )


def _push() -> None:
    """Publica las vars actuales como estilo de trabajo y la aplica."""
    if _app is None:
        return
    _app.register_style(_work, dict(_vars))
    _app.set_style(_work)
    _refresh_status()


def _on_change(_event: object = None) -> None:
    if _loading:
        return
    _vars.update(_read_vars())
    _push()


def _apply_align() -> None:
    if _preview_host is None:
        return
    h = "center" if len(_align_h) > 1 and _align_h[1].checked else "flex-start"
    v = "flex-end" if len(_align_v) > 1 and _align_v[1].checked else "flex-start"
    _align["h"], _align["v"] = h, v
    # sync_batch: alinear recorre las 21 muestras y todos sus descendientes;
    # sin lote sería una evaluación JS por widget.
    batch = _app.sync_batch() if _app is not None else contextlib.nullcontext()
    with batch:
        # Vertical: justify-content del contenedor de la vista previa.
        _preview_host.config(justify_content=v)
        # Horizontal: align-self de cada muestra (mantiene su ancho natural).
        for frame in _preview_frames.values():
            frame.config(align_self=h)
            _align_children(frame, h)


def _align_children(widget: Frame, value: str) -> None:
    for child in widget._children:
        if child._destroyed:
            continue
        if child._layout_mode == "pack":
            child.config(align_self=value)
        _align_children(child, value)  # type: ignore[arg-type]


def _toggle_align(pair: list[CheckBox], index: int) -> None:
    """Comportamiento de radio: siempre hay una opción activa por eje."""
    if _loading:
        return
    if pair[index].checked:
        pair[1 - index].checked = False
    else:
        pair[index].checked = True
    _apply_align()


def _set_align(horizontal: str, vertical: str) -> None:
    if _align_h:
        _align_h[0].checked = horizontal != "centro"
        _align_h[1].checked = horizontal == "centro"
    if _align_v:
        _align_v[0].checked = vertical != "abajo"
        _align_v[1].checked = vertical == "abajo"
    _apply_align()


# ── Selección del árbol ─────────────────────────────────────────────────────


def _queue_visible(widget: Any, show: bool, pending: list[tuple[str, bool]]) -> None:
    """Anota la visibilidad de *widget* sin emitir JS (se manda en un lote).

    ``Widget.visible`` lanza una llamada JS **síncrona** por widget, y con 34
    filas + 21 muestras eso eran 56 idas y vuelta al WebView: en torno a 2-5
    segundos de bloqueo por cada clic del árbol. Aquí solo se actualiza el
    estado Python y la vista previa JS se envía de una sola vez con
    :func:`_flush_visible`. Los tres contenedores implicados (``props``,
    ``_preview_host``) usan ``skip_hidden=False``, así que todos los elementos
    ya están en el DOM y no hay que montar ninguno.
    """
    if bool(widget._config_dict.get("hidden", False)) == (not show):
        return
    widget._config_dict["hidden"] = not show
    pending.append((widget._id, show))


def _flush_visible(pending: list[tuple[str, bool]]) -> None:
    """Aplica en **una** evaluación JS lo anotado por :func:`_queue_visible`."""
    if not pending or _app is None:
        return
    js = ";".join(f'iskg_set_visible("{wid}",{str(show).lower()})' for wid, show in pending)
    _app.execute_js(js)


def _select(path: str) -> None:
    """Muestra *solo* las propiedades y la vista previa del nodo indicado.

    Elegir una hoja deja visible únicamente su previsualización y sus
    propiedades; elegir un grupo deja ver las de todas sus hojas.

    Todo lo que se pueda agrupar va dentro de ``sync_batch()`` (una sola
    evaluación JS al salir) y la visibilidad se manda aparte en un lote, para
    que cambiar de nodo cueste ~2 evaluaciones en lugar de 56.
    """
    parts = [p for p in path.split("/") if p]
    if not parts:
        return
    group = next((g for g in _CATALOG if g["name"] == parts[0]), None)
    if group is None:
        return
    leaf = None
    if len(parts) > 1:
        leaf = next((w for w in group["widgets"] if w["name"] == parts[1]), None)

    # Propiedades: las propias de la hoja si las trae; si la hoja no tiene
    # clave "vars" hereda las del grupo; y si las trae vacías (widgets sin
    # variables --s: Badge, ComboBox, Card…) no se enseña nada, para no
    # fingir que esos controles afectan a este widget.
    if leaf is None:
        own_vars: list[str] | None = None
        shown: list[str] = group["vars"]
    else:
        own_vars = leaf["vars"] if "vars" in leaf else group["vars"]
        shown = own_vars

    wanted = (
        {f"{group['name']}/{w['name']}" for w in group["widgets"]}
        if leaf is None
        else {f"{group['name']}/{leaf['name']}"}
    )

    pending: list[tuple[str, bool]] = []
    batch = _app.sync_batch() if _app is not None else contextlib.nullcontext()
    with batch:
        for var, row in _rows.items():
            _queue_visible(row, var in shown, pending)

        if _selection_label is not None:
            _selection_label.text = f"Selección: {group['name']}" + (
                f" → {leaf['name']}" if leaf is not None else ""
            )
        if _hint is not None:
            if own_vars == []:
                _hint.text = (
                    f"«{leaf['name']}» no tiene variables --s propias: "
                    f"no hay nada que editar aquí (su estilo vive en el CSS del tema)."
                )
                _queue_visible(_hint, True, pending)
            else:
                _queue_visible(_hint, False, pending)

        for key, frame in _preview_frames.items():
            _queue_visible(frame, key in wanted, pending)

        if _tree is not None and _tree.selected_path != path:
            _tree.selected_path = path
        _apply_align()

    _flush_visible(pending)
    if leaf is not None and leaf["name"] == "Menú":
        _open_menu_preview()


def _open_menu_preview() -> None:
    """Despliega el menú de la vista previa para que se vea su estilo."""
    if _app is None or _menu_preview is None:
        return
    # Solo si está cerrado: el ``onclick`` del ítem alterna, así que volver a
    # entrar en la hoja con el despliegue ya visible lo cerraría.
    js = (
        "(function(){var h=document.querySelector('#"
        + _menu_preview._id
        + " .iskg-menubar-item');if(!h)return;"
        "var dd=document.getElementById(h.getAttribute('data-m'));"
        "if(dd&&dd.style.display==='block')return;h.click();})();"
    )
    with contextlib.suppress(Exception):  # el despliegue es cosmético
        _app.execute_js(js)


def _on_tree(event: object) -> None:
    path = str(event or "")
    if path:
        _select(path)


# ── Guardar / cargar / borrar / reset ───────────────────────────────────────


def _base_values() -> list[str]:
    names = [name for name in available_styles() if not name.endswith("-edit")]
    return names or ["ifaz"]


def _refresh_saved() -> None:
    if _saved_combo is not None:
        names = store.list_user_styles()
        _saved_combo.values = names or ["(sin estilos guardados)"]
    if _base_combo is not None:
        _base_combo.values = _base_values()


def _set_base(name: str, vars_: dict[str, str] | None = None) -> None:
    """Cambia el estilo base; el de trabajo pasa a ser ``<base>-edit``.

    El de trabajo **nunca** puede coincidir con el base: si coincidiera,
    ``register_style`` pisaría el estilo original en el propio proceso de
    edición.
    """
    global _base, _work, _vars
    _base = name
    _work = f"{name}-edit"
    _vars = dict(vars_ if vars_ is not None else resolve_style(name))
    if _base_combo is not None and _base_combo.value != name:
        _base_combo.value = name
    _populate(_vars)
    _push()


def _on_base(_event: object = None) -> None:
    if _loading or _base_combo is None:
        return
    name = _base_combo.value
    if not name or name == _base:
        return
    _set_base(name)
    _log(f"base: {name} -> {_work}")


def _save() -> None:
    """Guarda el borrador exigiendo un **nombre nuevo**.

    Ni el estilo que se está editando ni ningún otro ya conocido se pisan:
    el original queda intacto en memoria y en disco. Solo se permite
    sobrescribir un estilo creado en *esta* sesión (el propio borrador).
    """
    if _app is None or _name_entry is None:
        return
    name = (_name_entry.text or "").strip()
    if not name:
        _log("guardar: falta nombre")
        return
    taken = (set(available_styles()) | set(store.list_user_styles())) - _saved_this_session
    if name in (_base, _work) or name in taken:
        _log(
            f"guardar: '{name}' ya existe; hace falta un nombre nuevo "
            f"(el estilo base '{_base}' y los existentes no se pisan)"
        )
        return
    path = store.save_style(name, dict(_vars))
    _app.register_style(name, dict(_vars))
    _saved_this_session.add(name)
    _log(f"guardado '{name}' en {path} (borrador de '{_base}')")
    _refresh_saved()
    _refresh_status()


def _load() -> None:
    if _app is None or _saved_combo is None:
        return
    name = _saved_combo.value
    if not name or name.startswith("("):
        _log("cargar: no hay estilos guardados")
        return
    loaded = store.load_style(name)
    if loaded is None:
        _log(f"cargar: no encontré '{name}'")
        return
    _app.register_style(name, dict(loaded))
    _set_base(name, loaded)
    _log(f"cargado: {name} -> {_work}")


def _delete() -> None:
    if _saved_combo is None:
        return
    name = _saved_combo.value
    if not name or name.startswith("("):
        _log("borrar: no hay estilos guardados")
        return
    ok = store.delete_style(name)
    _log(f"borrar '{name}': {ok}")
    _refresh_saved()
    _refresh_status()


def _reset() -> None:
    _set_base(_base)
    _log(f"reset a {_base}")


# ── Construcción de la interfaz ─────────────────────────────────────────────


def _build_align_row(parent: Frame) -> None:
    global _align_h, _align_v
    row = Frame(parent=parent, flat=True, height_mode="auto")
    row.pack(side="top", fill="x", pady=(0, 6))
    # La etiqueta arriba y los dos pares de checkboxes debajo: en una sola
    # línea no caben dentro del panel.
    Label(parent=row, text="Alineación de la vista previa").pack(side="top", fill="x", padx=(0, 6))
    boxes = Frame(parent=row, flat=True, height_mode="auto")
    boxes.pack(side="top", fill="x")

    _align_h = []
    for caption in ("Izquierda", "Centro"):
        box = CheckBox(parent=boxes, text=caption, checked=(caption == "Izquierda"))
        box.pack(side="left", padx=(0, 8))
        _align_h.append(box)
    _align_h[0].bind("change", lambda _e: _toggle_align(_align_h, 0))
    _align_h[1].bind("change", lambda _e: _toggle_align(_align_h, 1))

    Label(parent=boxes, text="·", fg="var(--text-dim)").pack(side="left", padx=(4, 4))

    _align_v = []
    for caption in ("Arriba", "Abajo"):
        box = CheckBox(parent=boxes, text=caption, checked=(caption == "Arriba"))
        box.pack(side="left", padx=(0, 8))
        _align_v.append(box)
    _align_v[0].bind("change", lambda _e: _toggle_align(_align_v, 0))
    _align_v[1].bind("change", lambda _e: _toggle_align(_align_v, 1))


def _add_row(parent: Frame, var: str) -> None:
    """Crea la fila de edición de ``var`` (un control acorde a su tipo)."""
    label, kind, extra = _LABELS[var], _FIELDS[var][0], _FIELDS[var][1]
    # height_mode="auto": la fila mide su contenido; con el por defecto
    # ("flex") todas las filas comparten la altura del panel y la de cuatro
    # píxeles quedaría recortada.
    # flex="0 0 auto" (sin shrink): el panel tiene altura fija y, cuando hay
    # más filas que espacio, flex por defecto las comprimiría —de aquí salían
    # las filas de 12px— en vez de hacer scroll.
    row = Frame(parent=parent, flat=True, height_mode="auto", flex="0 0 auto")
    row.pack(side="top", fill="x", pady=1)
    if kind != "px4":
        # En ``px4`` la etiqueta va arriba, en su propia línea.
        Label(parent=row, text=label, min_width=168).pack(side="left", padx=(0, 6))

    controls: list = []
    if kind == "px":
        lo, hi, step = extra  # type: ignore[misc]
        spin = SpinBox(parent=row, value=0, from_=lo, to=hi, step=step, width=64)
        spin.pack(side="left")
        spin.bind("change", _on_change)
        controls = [spin]
    elif kind in ("px2", "px4"):
        lo, hi, step = extra  # type: ignore[misc]
        captions = (
            ("Vertical", "Horizontal")
            if kind == "px2"
            else (
                "Arriba",
                "Derecha",
                "Abajo",
                "Izquierda",
            )
        )
        if kind == "px4":
            # Dos líneas: la etiqueta arriba y, debajo, cuatro columnas con
            # el rótulo sobre su SpinBox, para que no desborde el panel.
            Label(parent=row, text=label).pack(side="top", fill="x", padx=(0, 6))
            controls_row = Frame(parent=row, flat=True, height_mode="auto")
            controls_row.pack(side="top", fill="x")
            for caption in captions:
                col = Frame(parent=controls_row, flat=True, height_mode="auto")
                col.pack(side="left", padx=(0, 8))
                Label(parent=col, text=caption, fg="var(--text-dim)").pack(side="top")
                spin = SpinBox(parent=col, value=0, from_=lo, to=hi, step=step, width=64)
                spin.pack(side="top")
                spin.bind("change", _on_change)
                controls.append(spin)
        else:
            for caption in captions:
                Label(parent=row, text=caption, min_width=58, fg="var(--text-dim)").pack(
                    side="left", padx=(0, 3)
                )
                spin = SpinBox(parent=row, value=0, from_=lo, to=hi, step=step, width=60)
                spin.pack(side="left", padx=(0, 4))
                spin.bind("change", _on_change)
                controls.append(spin)
    elif kind in ("rad", "line"):
        combo = ComboBox(parent=row, values=list(extra), width=150)  # type: ignore[arg-type]
        combo.value = str(list(extra)[0])
        combo.pack(side="left")
        combo.bind("change", _on_change)
        controls = [combo]
    elif kind == "slider":
        lo, hi, step = extra  # type: ignore[misc]
        slider = Slider(parent=row, from_=lo, to=hi, value=lo, step=step, width=170)
        slider.pack(side="left")
        slider.bind("change", _on_change)
        controls = [slider]

    _rows[var] = row
    _ctrls[var] = controls
    row.visible = False


def _tree_items() -> list:
    return [
        {
            "text": group["name"],
            "open": True,
            "children": [{"text": widget["name"]} for widget in group["widgets"]],
        }
        for group in _CATALOG
    ]


def build_app() -> Application:
    """Construye la ventana completa (la usan también los tests de render)."""
    global _app, _base, _work, _vars, _status, _tree, _hint, _selection_label
    global _name_entry, _base_combo, _saved_combo, _preview_host, _loading
    global _pw_main, _pw_side, _layout, _menu_preview

    _rows.clear()
    _ctrls.clear()
    _preview_frames.clear()
    _pw_ids.clear()
    _align_h.clear()
    _align_v.clear()
    _units.clear()
    _loading = False
    _menu_preview = None
    _saved_this_session.clear()

    # Geometría y splitters de la sesión anterior (si los hay).
    _layout = _load_layout()
    _sash["main"] = float(_layout.get("sash_main", _sash["main"]))
    _sash["side"] = float(_layout.get("sash_side", _sash["side"]))
    win: dict[str, Any] = {
        "title": "Editor de estilos ISKG",
        "width": _layout.get("width", 1040),
        "height": _layout.get("height", 800),
    }
    if "x" in _layout and "y" in _layout:
        win["x"] = _layout["x"]
        win["y"] = _layout["y"]
    app = Application(**win)
    _app = app
    store.register_user_styles(app)

    root = Frame(parent=None)
    root.grid_columnconfigure(0, weight=0)
    root.grid_columnconfigure(1, weight=1)
    root.grid_rowconfigure(1, weight=1)

    Label(parent=root, text="Editor de estilos ISKG").grid(
        row=0, column=0, sticky="w", padx=12, pady=(10, 4)
    )
    _status = Label(parent=root, text="")
    _status.grid(row=0, column=1, sticky="e", padx=12, pady=(10, 4))

    # Fila del medio: un splitter horizontal con el árbol a la izquierda y,
    # a la derecha, otro splitter vertical (props arriba / vista previa
    # abajo). fit=False en los tres contenedores para que su contenido no
    # fije un mínimo de tamaño que impida arrastrar los divisores.
    _pw_main = PanedWindow(
        parent=root, orient="horizontal", sash_pos=_sash["main"], fit=False, minsize=180
    )
    _pw_main.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=12, pady=(0, 6))

    # Izquierda: árbol de widgets. Sin ancho ni alto fijos y con flex="1":
    # con width/height fijos el árbol dejaba un hueco grande dentro del
    # frame (y a la derecha al ensanchar el splitter).
    left = Frame(parent=_pw_main, text="Widgets", fit=False, height_mode="flex")
    _tree = TreeView(parent=left, items=_tree_items(), width=None, height=None, flex="1")
    _tree.pack(side="top", fill="x")
    _tree.bind("select", _on_tree)
    Label(
        parent=left,
        text="Elige un grupo para ver todas sus propiedades, o un widget concreto.",
        wraplength=226,
        fg="var(--text-dim)",
    ).pack(side="top", pady=(8, 0))

    _pw_side = PanedWindow(
        parent=_pw_main, orient="vertical", sash_pos=_sash["side"], fit=False, minsize=150
    )

    # Derecha arriba: propiedades. height_mode="flex" + fit=False hacen que
    # el panel llene lo que le dé el divisor; sus filas miden su contenido y
    # el panel hace scroll cuando desbordan (skip_hidden=False para que las
    # filas ocultas sigan en el HTML y no haya que re-renderizar nada).
    props = Frame(
        parent=_pw_side,
        text="Propiedades del estilo",
        fit=False,
        height_mode="flex",
        skip_hidden=False,
    )

    _selection_label = Label(parent=props, text="Selección: Botones", min_width=168)
    _selection_label.pack(side="top", fill="x")
    _hint = Label(parent=props, text="", fg="var(--amber)")
    _hint.pack(side="top", fill="x", pady=(0, 4))
    _hint.visible = False

    _build_align_row(props)
    for var, _label, _kind, _extra in _PROPS:
        _add_row(props, var)

    # Derecha abajo: vista previa. El host necesita ser un flex container
    # (fit=False + flex="1") para llene el panel y que justify-content tenga
    # espacio libre con qué situar las muestras; su interno sigue midiendo su
    # contenido (height_mode="auto") de modo que ese espacio exista de verdad.
    preview = Frame(parent=_pw_side, text="Vista previa", fit=False, height_mode="flex")
    _preview_host = Frame(
        parent=preview,
        flat=True,
        fit=False,
        height_mode="auto",
        flex="1",
        padding=0,
        skip_hidden=False,
        justify_content="flex-start",
    )

    for group in _CATALOG:
        for widget in group["widgets"]:
            # propagate="visible": el despliegue del menú sobresale de la
            # muestra y no debe recortarse; el scroll lo aporta el host.
            # flex="0 0 auto": las muestras nunca se comprimen; si no caben,
            # el host hace scroll en lugar de aplastarlas.
            frame = Frame(
                parent=_preview_host,
                height_mode="auto",
                flex="0 0 auto",
                propagate="visible",
            )
            frame.pack(side="top")
            build = widget.get("build")
            if build is not None:
                build(frame)
            _preview_frames[f"{group['name']}/{widget['name']}"] = frame

    # Barra 1: estilo base + nombre para guardar.
    bar1 = Frame(parent=root, flat=True)
    bar1.grid(row=2, column=0, columnspan=2, sticky="we", padx=12, pady=(0, 4))
    Label(parent=bar1, text="Estilo base").pack(side="left", padx=(0, 6))
    _base_combo = ComboBox(parent=bar1, values=_base_values(), width=180)
    _base_combo.pack(side="left", padx=(0, 16))
    _base_combo.bind("change", _on_base)
    Label(parent=bar1, text="Nombre para guardar").pack(side="left", padx=(0, 6))
    _name_entry = Entry(parent=bar1, text="", placeholder="mi-estilo", width=170)
    _name_entry.pack(side="left", padx=(0, 8))
    Button(parent=bar1, text="Guardar", command=_save).pack(side="left")

    # Barra 2: estilos guardados.
    bar2 = Frame(parent=root, flat=True)
    bar2.grid(row=3, column=0, columnspan=2, sticky="we", padx=12, pady=(0, 10))
    Label(parent=bar2, text="Guardados").pack(side="left", padx=(0, 6))
    _saved_combo = ComboBox(parent=bar2, values=["(sin estilos guardados)"], width=180)
    _saved_combo.pack(side="left", padx=(0, 8))
    Button(parent=bar2, text="Cargar", command=_load).pack(side="left", padx=(0, 6))
    Button(parent=bar2, text="Borrar", command=_delete).pack(side="left", padx=(0, 16))
    Button(parent=bar2, text="Reset al estilo base", command=_reset).pack(side="left")

    # Estado inicial: base "ifaz", trabajo "ifaz-edit", grupo Botones.
    # El de trabajo siempre es distinto del base (ver _set_base).
    _base = app.current_style()
    _work = f"{_base}-edit"
    _vars = dict(resolve_style(_base))
    _populate(_vars)
    _select(_CATALOG[0]["name"])
    _refresh_saved()
    _push()

    app.add(root)

    # Splitters: el arrastre muta el flex desde JS, así que se avisa por el
    # puente y se guarda; la geometría de la ventana se graba al cerrar.
    _pw_ids[_pw_main._id] = ("main", _pw_main)
    _pw_ids[_pw_side._id] = ("side", _pw_side)
    _install_sash_probe(app)
    app.bind_all("sash", _on_sash)
    app.on_close(_save_layout)
    return app


# ── Modo autónomo (CI) ──────────────────────────────────────────────────────


def _auto_session(app: Application) -> None:
    """Secuencia CI: editar, guardar con nombre nuevo, cargar, borrar, cerrar."""

    def log(msg: str) -> None:
        _log(f"auto: {msg}")

    # Restos de una corrida anterior: guardar obliga a nombre nuevo, así que
    # hay que partir de cero.
    if store.delete_style("auto-editado"):
        log("limpié auto-editado de una corrida anterior")

    def step1() -> None:
        _select("Botones/Botón")
        spin = _ctrls["--s-btn-height"][0]
        spin.value = 26
        _on_change()
        _set_align("centro", "abajo")
        log(f"editado btn-height=26 + alineación centro/abajo -> {app.current_style()}")

    def step2() -> None:
        assert _name_entry is not None
        _name_entry.text = "auto-editado"
        _save()
        # El estilo que se está editando no se puede pisar.
        before = list(store.list_user_styles())
        _name_entry.text = _base
        _save()
        after = list(store.list_user_styles())
        log(f"guardar sobre el base '{_base}' rechazado -> {before == after} ({after})")

    def step3() -> None:
        loaded = store.load_style("auto-editado")
        if loaded is None:
            log("no encontré auto-editado")
            return
        assert _app is not None
        _app.register_style("auto-editado", dict(loaded))
        _set_base("auto-editado", loaded)
        log(f"cargado auto-editado -> {app.current_style()}")

    def step4() -> None:
        _select("Botones/Badge")
        sin_vars = sum(1 for row in _rows.values() if row.visible)
        _select("Botones/Botón")
        con_vars = sum(1 for row in _rows.values() if row.visible)
        visibles = sum(1 for frame in _preview_frames.values() if frame.visible)
        _save_layout()
        log(
            f"selección unitaria: Badge={sin_vars} filas, Botón={con_vars} filas, "
            f"{visibles} preview visible, layout en {layout_path()}"
        )

    def step5() -> None:
        ok = store.delete_style("auto-editado")
        log(f"borrar auto-editado -> {ok}")
        app.quit()

    for index, step in enumerate([step1, step2, step3, step4, step5]):
        app.after(300 + index * 300, step)


if __name__ == "__main__":
    args = parse_auto_argv()
    if args.auto:
        # No tocar el layout real del usuario desde una corrida automática.
        _layout_override = Path(tempfile.mkdtemp(prefix="style-editor-")) / LAYOUT_FILENAME
    application = build_app()
    if args.auto:
        _auto_session(application)
    application.run()
