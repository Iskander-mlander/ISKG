#!/usr/bin/env python3
"""
Demo interactiva ISKG — muestra TODOS los widgets funcionando con callbacks reales.

Ejecutar: python demo_interactive.py

Requiere: pywebview + GTK/WebKit (Linux), o pywebview + WebView2 (Windows), o pywebview + Cocoa (macOS)
En Linux headless (CI): xvfb-run python demo_interactive.py
"""

import os
import random
import sys

os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")
os.environ.setdefault("GDK_BACKEND", "x11")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from iskg import (
    Accordion,
    Animate,
    Application,
    Avatar,
    Badge,
    BarChart,
    Breadcrumb,
    Button,
    Calendar,
    Card,
    Carousel,
    CheckBox,
    Chip,
    Clock,
    CodeEditor,
    ColorPicker,
    ComboBox,
    CommandPalette,
    DataGrid,
    DatePicker,
    DateTimePicker,
    DirectoryPicker,
    DropTarget,
    Entry,
    FileBrowser,
    FileDialog,
    FontPicker,
    Frame,
    GanttChart,
    HBox,
    Heatmap,
    ImageBox,
    ImagePicker,
    IndicatorLED,
    JSONEditor,
    Knob,
    Label,
    LEDDisplay,
    ListBox,
    LogViewer,
    MarkdownViewer,
    MdiArea,
    MdiSubWindow,
    MenuBar,
    Modal,
    Notebook,
    Pagination,
    PanedWindow,
    PieChart,
    ProgressBar,
    ProgressCircle,
    PropertyGrid,
    RadioButton,
    RangeSlider,
    Responsive,
    RichText,
    ScatterPlot,
    SearchCtrl,
    Separator,
    SetAttrCommand,
    Slider,
    SpinBox,
    StatusBar,
    TabBar,
    Terminal,
    Text,
    Toast,
    ToggleSwitch,
    ToolBar,
    Tooltip,
    TreeView,
    UndoRedoBar,
    VBox,
    available_languages,
    get_language,
    set_language,
    tr,
)
from iskg.widgets._dialogs import showinfo
from iskg.widgets._toolbar import SystemTray

# ─── Configuración ──────────────────────────────────────────────────────
app = Application("ISKG Interactive Demo", width=1400, height=900, min_size=True)
undo_stack = app.undo_stack

# Estado global para callbacks
demo_state = {
    "click_count": 0,
    "drag_count": 0,
    "gesture_log": [],
    "breakpoint_log": [],
    "terminal_history": [],
}


# ─── Utilidades ────────────────────────────────────────────────────────
def log_event(widget, event_type, data):
    entry = f"[{event_type}] {widget._id if hasattr(widget, '_id') else 'widget'}: {data}"
    demo_state["gesture_log"].insert(0, entry)
    if len(demo_state["gesture_log"]) > 20:
        demo_state["gesture_log"].pop()
    if gesture_log:
        gesture_log.text = "\n".join(demo_state["gesture_log"])


def add_toast(message, variant="default"):
    Toast.show(app, message, variant=variant, duration_ms=3000)


def on_click_increment():
    demo_state["click_count"] += 1
    click_label.text = f"Clicks: {demo_state['click_count']}"
    add_toast(f"Click #{demo_state['click_count']}", "success")


def on_swipe(e):
    log_event(swipe_area, "swipe", f"direction={e.get('direction')}, dist={e.get('distance')}px")
    add_toast(f"Swipe: {e.get('direction')}", "default")


def on_pinch(e):
    log_event(pinch_area, "pinch", f"scale={e.get('scale')}")
    add_toast(f"Pinch scale: {e.get('scale')}", "default")


def on_longpress(e):
    log_event(longpress_area, "longpress", f"x={e.get('x')}, y={e.get('y')}")
    add_toast("Long press!", "warn")


def on_breakpoint(e):
    bp = e.get("breakpoint")
    demo_state["breakpoint_log"].insert(0, f"Breakpoint: {bp}")
    if len(demo_state["breakpoint_log"]) > 10:
        demo_state["breakpoint_log"].pop()
    if bp_log:
        bp_log.text = "\n".join(demo_state["breakpoint_log"])
    add_toast(f"Breakpoint: {bp}", "default")


def on_drag_drop(e):
    demo_state["drag_count"] += 1
    # e can be string (DropTarget) or dict (global DnD)
    if isinstance(e, str):
        msg = f"Drop #{demo_state['drag_count']}: files={e}"
    elif isinstance(e, dict):
        src = e.get("source", "?")
        x = e.get("x", 0)
        y = e.get("y", 0)
        msg = f"Drop #{demo_state['drag_count']}: {src} @ ({x}, {y})"
    else:
        msg = f"Drop #{demo_state['drag_count']}: {e}"
    add_toast(msg, "success")
    if gesture_log:
        gesture_log.text = "\n".join(demo_state["gesture_log"])


def on_code_change():
    add_toast("Code changed", "default")


def on_terminal_write(cmd):
    terminal.write(f"\n$ {cmd}\n> Output for: {cmd}\n")
    demo_state["terminal_history"].append(cmd)


def on_json_change():
    add_toast("JSON modified", "default")


def on_md_render():
    md_content = md_editor.text
    md_viewer.markdown = md_content
    add_toast("Markdown rendered", "success")


def on_chip_remove():
    add_toast("Chip removed", "warn")


def on_tree_select(path):
    add_toast(f"Tree selected: {path}", "default")


def on_list_select(indices):
    add_toast(f"List indices: {indices}", "default")


def on_tab_change(idx):
    add_toast(f"Tab changed to: {idx}", "default")


def on_color_change(color):
    color_preview._config_dict["style"] = (
        f"background:{color};width:50px;height:50px;border:1px solid #333;"
    )
    color_preview._sync()
    add_toast(f"Color: {color}", "default")


def on_calendar_select(date):
    add_toast(f"Date: {date}", "default")


def on_file_select(files):
    add_toast(f"Files: {files}", "default")


def on_datagrid_edit(row, col, val):
    add_toast(f"Grid edit [{row},{col}]={val}", "default")


def on_propgrid_change(prop, val):
    add_toast(f"Property {prop}={val}", "default")


def on_command_palette(cmd):
    add_toast(f"Command: {cmd}", "success")


# ─── Widgets interactivos ──────────────────────────────────────────────

# I18n selector
lang_box = HBox(gap=10)
lang_label = Label("Idioma:")
lang_combo = ComboBox(values=available_languages(), placeholder="Seleccionar idioma")
lang_combo.value = get_language()


def on_lang_change(e):
    lang = lang_combo.value
    set_language(lang)
    lang_label.text = tr("Language:")
    add_toast(f"Idioma: {lang}", "success")


lang_combo.bind("change", on_lang_change)
lang_box.add(lang_label)
lang_box.add(lang_combo)

# Undo/Redo
undo_bar = UndoRedoBar(stack=undo_stack)
entry_undo = Entry(text="Escribe y prueba Ctrl+Z / Ctrl+Y", placeholder="Texto con undo")
# Track previous text for proper undo
_prev_text = {"value": entry_undo.text}
entry_undo.bind(
    "input",
    lambda e: _prev_text.update({"value": e}) if e != entry_undo.text else None,
)
entry_undo.bind(
    "change",
    lambda e: (
        undo_stack.push_command(SetAttrCommand(entry_undo, "text", _prev_text["value"]))
        if e != _prev_text["value"]
        else None
    ),
)

# Drag & Drop
drag_source = Button(text="📦 Arrástrame", draggable=True)
drag_target = DropTarget(text="Suelta aquí →", width=250, height=120)
drag_target.bind("drop", on_drag_drop)

# Gestures
swipe_area = Frame(width=200, height=100)
swipe_area._config_dict["style"] = "background:#1a2a3a;border:2px dashed #2d3d4d;"
swipe_area._sync()
swipe_label = Label("👆 Swipe aquí")
swipe_area.add(swipe_label)
swipe_area.bind("swipe", on_swipe)

pinch_area = Frame(width=200, height=100)
pinch_area._config_dict["style"] = "background:#1a3a2a;border:2px dashed #2d4d2d;"
pinch_area._sync()
pinch_label = Label("🤏 Pinch aquí")
pinch_area.add(pinch_label)
pinch_area.bind("pinch", on_pinch)

longpress_area = Frame(width=200, height=100)
longpress_area._config_dict["style"] = "background:#3a1a2a;border:2px dashed #4d2d2d;"
longpress_area._sync()
longpress_label = Label("👆 Long press")
longpress_area.add(longpress_label)
longpress_area.bind("longpress", on_longpress)

gesture_box = HBox(gap=10)
gesture_box.add(swipe_area)
gesture_box.add(pinch_area)
gesture_box.add(longpress_area)

# Responsive breakpoints
bp_log = Label("Breakpoint log:\n—")
bp_log._config_dict["style"] = "font-family:monospace;font-size:10px;"
bp_log._sync()

# Animate widget
animate_btn = Button(text="▶ Animar caja")
animate_box = Animate(
    child=Frame(width=100, height=100, style="background:linear-gradient(45deg,#00d4ff,#7c3aed);"),
    enter="scale_in",
    exit="scale_out",
    duration=0.4,
)


def on_animate_click():
    animate_box.set_visible(not animate_box.is_visible())
    animate_btn.text = "▶ Mostrar" if not animate_box.is_visible() else "⏸ Ocultar"


animate_btn.bind("click", on_animate_click)

# Responsive widget - solo visible en md+
responsive_demo = Responsive(
    child=Card(text="📱 Solo visible en tablet+ (md, lg, xl, 2xl)"),
    show_at=["md", "lg", "xl", "2xl"],
)

# Charts - BarChart data format: list of values or (label, value) tuples
bar_chart = BarChart(
    data=[("Ene", 40), ("Feb", 65), ("Mar", 45), ("Abr", 80)],
    width=400,
    height=200,
    show_values=True,
    multi_series=True,
)
pie_chart = PieChart(data=[30, 25, 20, 15, 10], size=180, donut=True, show_percent=True)
heatmap = Heatmap(data=[[1, 2, 3], [4, 5, 6], [7, 8, 9]], width=300, height=150)
scatter = ScatterPlot(
    data=[{"x": i, "y": i * 2 + random.randint(-5, 5)} for i in range(20)], width=300, height=150
)
gantt = GanttChart(
    tasks=[
        {"id": 1, "name": "Diseño", "start": 0, "end": 14, "progress": 100},
        {
            "id": 2,
            "name": "Desarrollo",
            "start": 9,
            "end": 45,
            "progress": 60,
        },
        {"id": 3, "name": "Testing", "start": 31, "end": 58, "progress": 20},
    ],
    width=500,
    height=150,
)

# Editors
code_editor = CodeEditor(
    language="python",
    theme="github-dark",
    line_numbers=True,
    text="# ISKG CodeEditor demo\n\ndef fibonacci(n):\n    a, b = 0, 1\n    for _ in range(n):\n        yield a\n        a, b = b, a + b\n\nprint(list(fibonacci(10)))",
    width=500,
    height=300,
)
code_editor.bind("change", on_code_change)

terminal = Terminal(width=500, height=300)
terminal.write("🖥 ISKG Terminal demo\n$ Prueba comandos:\n")

term_entry = Entry(placeholder="Escribe comando y Enter...", width=400)


def on_term_enter(e):
    cmd = term_entry.text.strip()
    if cmd:
        on_terminal_write(cmd)
        term_entry.text = ""


term_entry.bind("change", on_term_enter)

json_editor = JSONEditor(
    value={
        "name": "ISKG",
        "version": "0.5.0",
        "widgets": ["Button", "Chart", "Editor"],
        "config": {"theme": "dark", "lang": "es"},
    },
    width=500,
    height=300,
)
json_editor.bind("change", on_json_change)

md_editor = Text(
    value="# Markdown Viewer\n\n**ISKG** soporta *Markdown* con:\n\n- Listas\n- `Código inline`\n- **Negrita**\n- [Enlaces](https://github.com)\n\n```python\nprint('Hello ISKG')\n```",
    width=500,
    height=200,
)
md_viewer = MarkdownViewer(markdown=md_editor.text, width=500, height=250)

md_btn = Button(text="🔄 Render Markdown")
md_btn.bind("click", on_md_render)

# Forms & Inputs
form_box = VBox(gap=8)

entry_demo = Entry(placeholder="Entry normal", show_clear=True, maxlength=50)
password_demo = Entry(placeholder="Password", password=True, show_clear=True)
search_demo = SearchCtrl(placeholder="Buscar...")

combo_demo = ComboBox(
    values=[
        {"text": "Opción 1", "icon": "1️⃣"},
        {"text": "Opción 2", "icon": "2️⃣"},
        {"text": "Opción 3", "icon": "3️⃣"},
    ],
    placeholder="Seleccionar...",
)

spin_demo = SpinBox(min=0, max=100, step=5, value=50)
slider_demo = Slider(min=0, max=100, value=30)
range_slider = RangeSlider(min=0, max=100, value=(25, 75))
progress_demo = ProgressBar(value=45, show_text=True)
progress_circle = ProgressCircle(value=75, size=60)
knob_demo = Knob(min=0, max=100, value=50, size=80)

check_demo = CheckBox(text="CheckBox con tristate", tristate=True)
radio_group = VBox(gap=4)
for i in range(3):
    r = RadioButton(text=f"Radio {i + 1}", group="demo", selected=(i == 0))
    radio_group.add(r)

toggle_demo = ToggleSwitch(text="ToggleSwitch", value=True)
indicator = IndicatorLED(color="green", size=20, active=True, label="Online")
led = LEDDisplay(value="12:34:56", digit_count=8)

form_box.add(Label("📝 Formularios e Inputs"))
form_box.add(entry_demo)
form_box.add(password_demo)
form_box.add(search_demo)
form_box.add(combo_demo)

spin_row = HBox(gap=10)
spin_row.add(Label("Spin:"))
spin_row.add(spin_demo)
form_box.add(spin_row)

slider_row = HBox(gap=10)
slider_row.add(Label("Slider:"))
slider_row.add(slider_demo)
form_box.add(slider_row)

range_row = HBox(gap=10)
range_row.add(Label("Range:"))
range_row.add(range_slider)
form_box.add(range_row)

prog_row = HBox(gap=10)
prog_row.add(Label("Prog:"))
prog_row.add(progress_demo)
prog_row.add(progress_circle)
prog_row.add(knob_demo)
form_box.add(prog_row)

form_box.add(check_demo)
form_box.add(radio_group)

toggle_row = HBox(gap=10)
toggle_row.add(toggle_demo)
toggle_row.add(indicator)
toggle_row.add(led)
form_box.add(toggle_row)

# Lists & Trees
listbox = ListBox(
    values=["Item 1", "Item 2", "Item 3", "Item 4", "Item 5"],
    selectmode="multiple",
    height=150,
)
listbox.bind("select", lambda e: on_list_select(listbox.selected_indices))

tree = TreeView(
    data={
        "Raíz": {
            "Carpeta A": {"Archivo 1": None, "Archivo 2": None},
            "Carpeta B": {"Subcarpeta": {"Archivo 3": None}},
            "Archivo suelto": None,
        }
    },
    height=200,
)
tree.bind("select", lambda e: on_tree_select(tree.selected_path))

# DataGrid
datagrid = DataGrid(
    columns=["Nombre", "Edad", "Ciudad", "Activo"],
    data=[
        ["Ana", 28, "Madrid", True],
        ["Carlos", 35, "Barcelona", False],
        ["Lucía", 22, "Valencia", True],
        ["Pedro", 41, "Sevilla", True],
    ],
    editable=True,
    height=200,
)
datagrid.bind("cell_change", on_datagrid_edit)

# PropertyGrid
propgrid = PropertyGrid(
    object={
        "nombre": "Demo",
        "version": 1.0,
        "activo": True,
        "color": "#00d4ff",
    },
    height=200,
)
propgrid.bind("change", on_propgrid_change)

# Pickers
color_picker = ColorPicker(color="#00d4ff")
color_preview = Label("     ")
color_preview._config_dict["style"] = (
    "background:#00d4ff;width:50px;height:30px;border:1px solid #333;"
)
color_preview._sync()
color_picker.bind("change", lambda e: on_color_change(color_picker.color))

font_picker = FontPicker()
date_picker = DatePicker()
datetime_picker = DateTimePicker()
dir_picker = DirectoryPicker()
file_browser = FileBrowser(height=200)
file_dialog = FileDialog()
image_picker = ImagePicker()

cal = Calendar()
cal.bind("select", on_calendar_select)

clock = Clock(format_24h=True, show_seconds=True)

# Containers M2
card_demo = Card(title="Card con título", subtitle="Subtítulo opcional", elevated=True)
card_demo.add(Label("Contenido de la tarjeta con estilo elevated"))

acc = Accordion(multiple=True)
acc.add_panel("Panel 1", Label("Contenido del panel 1 expandido"))
acc.add_panel("Panel 2", Label("Contenido del panel 2"))
acc.add_panel("Panel 3", Label("Contenido del panel 3"))

bc = Breadcrumb(items=["Home", "Dashboard", "Widgets", "Demo"])
pg = Pagination(total_pages=10, current_page=3)

chip_demo = Chip(text="Chip removable", removable=True, variant="primary")
chip_demo.bind("remove", on_chip_remove)

badge_demo = Badge(text="9+", variant="danger")
avatar = Avatar(text="AB", size=48, variant="primary")

# Notebook / TabBar
notebook = Notebook()
notebook.add_tab("Tab 1", Label("Contenido de la pestaña 1"))

tab2_content = VBox(gap=5)
tab2_content.add(Label("Pestaña 2"))
tab2_content.add(Button(text="Botón en tab 2"))
notebook.add_tab("Tab 2", tab2_content)

notebook.add_tab("Tab 3", Label("Pestaña 3 con más contenido"))
notebook.bind("change", on_tab_change)

tabbar = TabBar(items=["Tab A", "Tab B", "Tab C"])
tabbar.bind("select", lambda e: add_toast(f"TabBar: {e}", "default"))

# MDI
mdi_area = MdiArea(width=600, height=350)
for i in range(3):
    w = MdiSubWindow(title=f"Ventana {i + 1}", width=250, height=180)
    w.add(Label(f"Contenido de subventana {i + 1}\nArrastra, redimensiona, minimiza"))
    mdi_area.add_subwindow(w)

# PanedWindow - store frame refs
paned = PanedWindow(orientation="vertical")
pane_top = Frame(height=100)
pane_top._config_dict["style"] = "background:#0f3460;"
pane_top._sync()
pane_top.add(Label("Panel superior"))
pane_bottom = Frame(height=100)
pane_bottom._config_dict["style"] = "background:#533483;"
pane_bottom._sync()
pane_bottom.add(Label("Panel inferior"))
paned.add(pane_top)
paned.add(pane_bottom)

# Menus & Toolbar
menubar = MenuBar()
file_menu = menubar.add_menu("Archivo")
file_menu.add_item("Nuevo", command=lambda: add_toast("Nuevo archivo", "default"))
file_menu.add_item("Abrir", command=lambda: add_toast("Abrir archivo", "default"))
file_menu.add_item("Guardar", command=lambda: add_toast("Guardar", "success"))
file_menu.add_separator()
file_menu.add_item("Salir", command=lambda: app.quit())

edit_menu = menubar.add_menu("Editar")
edit_menu.add_item("Deshacer", command=lambda: undo_stack.undo())
edit_menu.add_item("Rehacer", command=lambda: undo_stack.redo())

toolbar = ToolBar()
toolbar.add_action("new", "➕", tooltip="Nuevo")
toolbar.add_action("open", "📁", tooltip="Abrir")
toolbar.add_action("save", "💾", tooltip="Guardar")
toolbar.add_separator()
toolbar.add_action("undo", "↩", tooltip="Deshacer")
toolbar.add_action("redo", "↪", tooltip="Rehacer")

# Modal / Dialogs
modal_btn = Button(text="Abrir Modal")
modal = Modal(title="Modal Demo", width=400, height=250)

modal_content = VBox(gap=10)
modal_content.add(Label("Esto es un modal"))

btn_row = HBox(gap=10)
btn_row.add(Button(text="OK", command=lambda: (modal.hide(), add_toast("Modal OK", "success"))))
btn_row.add(
    Button(text="Cancelar", command=lambda: (modal.hide(), add_toast("Cancelado", "warn")))
)
modal_content.add(btn_row)

modal.add(modal_content)
modal_btn.bind("click", lambda e: modal.show())

msg_btn = Button(text="MessageDialog")
msg_btn.bind("click", lambda e: showinfo("Info", "Mensaje informativo").show(app))

# StatusBar
statusbar = StatusBar(
    sections=[
        {"text": "listo", "color": "green"},
        {"text": "Ln 1, Col 1", "color": "cyan"},
        {"text": "UTF-8", "color": "amber"},
        {"text": "Python", "color": "blue"},
    ]
)

# SystemTray
tray = SystemTray(app, "ISKG Demo", "●")
tray.add_menu_item("Mostrar", lambda: add_toast("Mostrar ventana", "default"))
tray.add_menu_item("Ocultar", lambda: add_toast("Ocultar ventana", "warn"))
tray.add_menu_item("Salir", lambda: app.quit())

# Toast container (usado por Toast.show internamente)
toast_container = VBox(gap=5)
toast_container._config_dict["style"] = (
    "position:fixed;bottom:20px;right:20px;z-index:9999;pointer-events:none;"
)
toast_container._sync()

# Log viewer
log_viewer = LogViewer(height=150)
log_viewer.append("Sistema iniciado", "INFO")
log_viewer.append("Demo interactiva cargada", "INFO")
log_viewer.append("Prueba los widgets", "INFO")

# Command Palette
cmd_palette = CommandPalette(
    commands=[
        ("new", "Nuevo archivo", "Ctrl+N", lambda: add_toast("Nuevo", "default")),
        ("open", "Abrir archivo", "Ctrl+O", lambda: add_toast("Abrir", "default")),
        ("save", "Guardar", "Ctrl+S", lambda: add_toast("Guardar", "success")),
        ("settings", "Configuración", "Ctrl+,", lambda: add_toast("Settings", "default")),
        ("about", "Acerca de", "F1", lambda: add_toast("About", "default")),
    ],
    placeholder="Type a command...",
)

# Carousel
carousel = Carousel(
    items=[Label(f"Slide {i + 1}") for i in range(4)],
    loop=True,
    autoplay_ms=3000,
)

# ImageBox / RichText
img_box = ImageBox(
    src="https://via.placeholder.com/200x150/00d4ff/ffffff?text=ISKG", width=200, height=150
)
rich = RichText(
    html="<b>RichText</b> con <i>HTML</i> y <span style='color:#00d4ff'>colores</span>"
)

# DropTarget
drop_target = DropTarget(text="Drop files here", accept="*")
drop_target.bind("drop", lambda e: add_toast(f"Files dropped: {e}", "info"))

# Tooltip demo
tooltip = Tooltip(text="¡Este es un tooltip!", delay=300)
btn_with_tooltip = Button(text="Pasa ratón →")

# Click counter label
click_label = Label("Clicks: 0")

# Gesture log display
gesture_log = Label("Gestures log:\n—")
gesture_log._config_dict["style"] = "font-family:monospace;font-size:10px;"
gesture_log._sync()

# ─── Layout principal ──────────────────────────────────────────────────

# Sidebar izquierda
sidebar = VBox(gap=10, width=350, padding=10)
sidebar_title = Label("🎮 ISKG Interactive Demo")
sidebar_title._config_dict["style"] = "font-size:16px;font-weight:bold;color:#00d4ff;"
sidebar_title._sync()
sidebar.add(sidebar_title)
sidebar.add(Separator())
sidebar.add(lang_box)
sidebar.add(Separator())
sidebar.add(Label("↩️ Undo/Redo"))
sidebar.add(undo_bar)
sidebar.add(entry_undo)
sidebar.add(Separator())
sidebar.add(Label("📦 Drag & Drop"))
sidebar.add(drag_source)
sidebar.add(drag_target)
sidebar.add(Separator())
sidebar.add(Label("👆 Gestos Touch"))
sidebar.add(gesture_box)
sidebar.add(Separator())
sidebar.add(Label("📱 Responsive / Animate"))
sidebar.add(animate_btn)
sidebar.add(animate_box)
sidebar.add(responsive_demo)
sidebar.add(Label("Breakpoint actual:"))
sidebar.add(bp_log)
sidebar.add(Label("Gestos:"))
sidebar.add(gesture_log)
sidebar.add(Separator())
sidebar.add(Label("🔔 Toasts"))

toast_btns = HBox(gap=5)
toast_btns.add(Button(text="Success", command=lambda: add_toast("Success!", "success")))
toast_btns.add(Button(text="Warning", command=lambda: add_toast("Warning!", "warn")))
toast_btns.add(Button(text="Error", command=lambda: add_toast("Error!", "error")))
sidebar.add(toast_btns)

sidebar.add(Separator())
sidebar.add(Label("📋 Formularios"))
sidebar.add(form_box)

# Área central - pestañas
center = VBox(gap=10, padding=10)

tabs_center = Notebook()

# Tab: Charts
charts_tab = VBox(gap=10)
charts_title = Label("📊 Gráficos")
charts_title._config_dict["style"] = "font-size:14px;font-weight:bold;"
charts_title._sync()
charts_tab.add(charts_title)
charts_row1 = HBox(gap=10)
charts_row1.add(bar_chart)
charts_row1.add(pie_chart)
charts_tab.add(charts_row1)

charts_row2 = HBox(gap=10)
charts_row2.add(heatmap)
charts_row2.add(scatter)
charts_tab.add(charts_row2)

charts_tab.add(gantt)
tabs_center.add_tab("📊 Charts", charts_tab)

# Tab: Editors
editors_tab = VBox(gap=10)
editors_title = Label("💻 Editores")
editors_title._config_dict["style"] = "font-size:14px;font-weight:bold;"
editors_title._sync()
editors_tab.add(editors_title)

code_vbox = VBox(gap=5)
code_vbox.add(Label("CodeEditor"))
code_vbox.add(code_editor)

term_vbox = VBox(gap=5)
term_vbox.add(Label("Terminal"))
term_vbox.add(terminal)
term_vbox.add(term_entry)

editors_row1 = HBox(gap=10)
editors_row1.add(code_vbox)
editors_row1.add(term_vbox)
editors_tab.add(editors_row1)

json_vbox = VBox(gap=5)
json_vbox.add(Label("JSONEditor"))
json_vbox.add(json_editor)

md_vbox = VBox(gap=5)
md_vbox.add(Label("Markdown"))
md_vbox.add(md_editor)
md_vbox.add(md_btn)
md_vbox.add(md_viewer)

editors_row2 = HBox(gap=10)
editors_row2.add(json_vbox)
editors_row2.add(md_vbox)
editors_tab.add(editors_row2)

tabs_center.add_tab("💻 Editors", editors_tab)

# Tab: Lists/Trees/Grids
data_tab = VBox(gap=10)
data_title = Label("📋 Datos")
data_title._config_dict["style"] = "font-size:14px;font-weight:bold;"
data_title._sync()
data_tab.add(data_title)

list_vbox = VBox(gap=5)
list_vbox.add(Label("ListBox"))
list_vbox.add(listbox)

tree_vbox = VBox(gap=5)
tree_vbox.add(Label("TreeView"))
tree_vbox.add(tree)

data_row1 = HBox(gap=10)
data_row1.add(list_vbox)
data_row1.add(tree_vbox)
data_tab.add(data_row1)

grid_vbox = VBox(gap=5)
grid_vbox.add(Label("DataGrid"))
grid_vbox.add(datagrid)

prop_vbox = VBox(gap=5)
prop_vbox.add(Label("PropertyGrid"))
prop_vbox.add(propgrid)

data_row2 = HBox(gap=10)
data_row2.add(grid_vbox)
data_row2.add(prop_vbox)
data_tab.add(data_row2)

tabs_center.add_tab("📋 Data", data_tab)

# Tab: Containers/MDI
containers_tab = VBox(gap=10)
containers_title = Label("📦 Contenedores")
containers_title._config_dict["style"] = "font-size:14px;font-weight:bold;"
containers_title._sync()
containers_tab.add(containers_title)

card_row = HBox(gap=10)
card_row.add(card_demo)
card_row.add(acc)
containers_tab.add(card_row)

bc_row = HBox(gap=10)
bc_row.add(bc)
bc_row.add(pg)
containers_tab.add(bc_row)

chip_row = HBox(gap=10)
chip_row.add(chip_demo)
chip_row.add(badge_demo)
chip_row.add(avatar)
containers_tab.add(chip_row)

containers_tab.add(Label("MDI Area"))
containers_tab.add(mdi_area)
containers_tab.add(Label("PanedWindow"))
containers_tab.add(paned)
tabs_center.add_tab("📦 Containers", containers_tab)

# Tab: Pickers/Widgets
pickers_tab = VBox(gap=10)
pickers_title = Label("🎨 Pickers & Widgets")
pickers_title._config_dict["style"] = "font-size:14px;font-weight:bold;"
pickers_title._sync()
pickers_tab.add(pickers_title)

color_vbox = VBox(gap=5)
color_vbox.add(Label("ColorPicker"))
color_vbox.add(color_picker)
color_vbox.add(color_preview)

font_vbox = VBox(gap=5)
font_vbox.add(Label("FontPicker"))
font_vbox.add(font_picker)

datetime_vbox = VBox(gap=5)
datetime_vbox.add(Label("Date/Time"))
datetime_vbox.add(date_picker)
datetime_vbox.add(datetime_picker)

pickers_row1 = HBox(gap=10)
pickers_row1.add(color_vbox)
pickers_row1.add(font_vbox)
pickers_row1.add(datetime_vbox)
pickers_tab.add(pickers_row1)

dir_vbox = VBox(gap=5)
dir_vbox.add(Label("Directory"))
dir_vbox.add(dir_picker)

file_vbox = VBox(gap=5)
file_vbox.add(Label("FileBrowser"))
file_vbox.add(file_browser)

image_vbox = VBox(gap=5)
image_vbox.add(Label("ImagePicker"))
image_vbox.add(image_picker)

pickers_row2 = HBox(gap=10)
pickers_row2.add(dir_vbox)
pickers_row2.add(file_vbox)
pickers_row2.add(image_vbox)
pickers_tab.add(pickers_row2)

cal_vbox = VBox(gap=5)
cal_vbox.add(Label("Calendar"))
cal_vbox.add(cal)

clock_vbox = VBox(gap=5)
clock_vbox.add(Label("Clock"))
clock_vbox.add(clock)

pickers_row3 = HBox(gap=10)
pickers_row3.add(cal_vbox)
pickers_row3.add(clock_vbox)
pickers_tab.add(pickers_row3)

carousel_vbox = VBox(gap=5)
carousel_vbox.add(Label("Carousel"))
carousel_vbox.add(carousel)

img_vbox = VBox(gap=5)
img_vbox.add(Label("ImageBox"))
img_vbox.add(img_box)

rich_vbox = VBox(gap=5)
rich_vbox.add(Label("RichText"))
rich_vbox.add(rich)

pickers_row4 = HBox(gap=10)
pickers_row4.add(carousel_vbox)
pickers_row4.add(img_vbox)
pickers_row4.add(rich_vbox)
pickers_tab.add(pickers_row4)

drop_vbox = VBox(gap=5)
drop_vbox.add(Label("DropTarget"))
drop_vbox.add(drop_target)

tooltip_vbox = VBox(gap=5)
tooltip_vbox.add(Label("Tooltip"))
tooltip_vbox.add(btn_with_tooltip)

pickers_row5 = HBox(gap=10)
pickers_row5.add(drop_vbox)
pickers_row5.add(tooltip_vbox)
pickers_tab.add(pickers_row5)

tabs_center.add_tab("🎨 Pickers", pickers_tab)

# Tab: Menus/Dialogs/Status
ui_tab = VBox(gap=10)
ui_title = Label("🖥 UI Components")
ui_title._config_dict["style"] = "font-size:14px;font-weight:bold;"
ui_title._sync()
ui_tab.add(ui_title)
ui_tab.add(menubar)
ui_tab.add(toolbar)

btn_row = HBox(gap=10)
btn_row.add(modal_btn)
btn_row.add(msg_btn)
ui_tab.add(btn_row)

ui_tab.add(statusbar)
ui_tab.add(Label("SystemTray: ISKG Demo"))
ui_tab.add(cmd_palette)
ui_tab.add(log_viewer)
tabs_center.add_tab("🖥 UI", ui_tab)

center.add(tabs_center)

# ─── Ensamblar ─────────────────────────────────────────────────────────
main = HBox(gap=0)
main.add(sidebar)
main.add(center)

app.add(main)


# ─── Inicialización ────────────────────────────────────────────────────
def on_ready():
    # Adjuntar tooltip después de que el botón exista en DOM
    tooltip_js = tooltip.attach(btn_with_tooltip._id)
    if tooltip_js:
        app.inject_js(tooltip_js)
    add_toast("🎉 Demo interactiva lista - ¡prueba todo!", "success")
    log_viewer.append("Demo ready - interactúa con los widgets", "INFO")
    # Mostrar system tray
    tray.show()


# Usar after para ejecutar después de que la ventana esté lista
app.after(100, on_ready)

# ─── Ejecutar ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Iniciando ISKG Interactive Demo...")
    print("Si estás en Linux headless: xvfb-run python demo_interactive.py")
    app.run()
