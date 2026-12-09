<div align="center">
  <img src="https://raw.githubusercontent.com/Iskander-mlander/ISKG/main/iskg/examples/icon.png" width="80" alt="ISKG logo"/>
  <h1>ISKG</h1>
  <p><b>IFAZ Widget Toolkit</b> — Python GUI framework ligero</p>

  [![CI](https://img.shields.io/github/actions/workflow/status/Iskander-mlander/ISKG/ci.yml?branch=main&label=CI&logo=github)](https://github.com/Iskander-mlander/ISKG/actions)
  [![Python](https://img.shields.io/badge/python-3.10%20|%203.11%20|%203.12%20|%203.13%20|%203.14-blue?logo=python)](https://www.python.org)
  [![License](https://img.shields.io/github/license/Iskander-mlander/ISKG?color=green)](LICENSE)
  [![Release](https://img.shields.io/github/v/release/Iskander-mlander/ISKG?logo=github)](https://github.com/Iskander-mlander/ISKG/releases)
  [![PyPI](https://img.shields.io/pypi/v/iskg?logo=pypi)](https://pypi.org/project/iskg/)
  [![Platform](https://img.shields.io/badge/platform-linux%20|%20windows%20|%20macos%20|%20bsd-lightgrey)](#)
</div>

---

**ISKG** renders native-looking widgets as HTML/CSS/JS inside a native window via [pywebview](https://github.com/r0x0r/pywebview).

No browser, no HTTP server — just a Python process and a lightweight WebView.

## What's new in 0.4.74

**Busy + fullscreen**:
- `app.set_busy(True)` → cursor de espera y puntero bloqueado en todas las ventanas (se reanuda con `set_busy(False)`); `app.busy` refleja el estado.
- `app.fullscreen` (property) + `Application(..., fullscreen=True)` — fullscreen de la ventana principal, alterna en caliente.

## What's new in 0.4.73

**Multi-ventana** — ventanas OS adicionales con widgets propios:
- `app.create_window(title="Inspector", widgets=[tree])` devuelve un `AppWindow` con su subárbol de widgets, sus eventos de ventana (`win.bind("resize", ...)`) y geometría en vivo; cerrar una secundaria no cierra la app.
- Cada widget enruta su JS a su ventana (`_sync`, `rerender`, `execute_js`); tema, CSS inyectado y atajos globales se broadcastean a todas.
- `Window = Application` sigue intacto: la ventana principal no cambia.

## What's new in 0.4.72

**Los key bindings funcionan en cualquier widget** — `label.bind("<KeyPress-l>", cb)` ya dispara:
- Un widget con bindings de tecla es ahora focoseable: `takefocus` devuelve `True`, su HTML lleva `tabindex="0"` y entra en el Tab-order de la app (antes un `Label`/`Frame` nunca recibía el `keydown` por no ser enfocable).
- Si el binding se añade después del render, el JS lo hace tabulable en el momento; los controles nativos no se tocan.

## What's new in 0.4.71

**`bind()` ya no falla en silencio** — warning accionable para eventos que nadie emite:
- `widget.bind("mouseover", cb)` (o cualquier typo como `"clik"`) registra el callback igualmente, pero emite un `UserWarning` con sugerencia (*"did you mean 'click'?"*) en lugar de quedarse quieto para siempre.
- Catálogo `_KNOWN_BRIDGE_EVENTS` (47 eventos) con test de coherencia: un widget nuevo que emite un evento sin registrarlo rompe CI.

## What's new in 0.4.69

**Sustituir e intercambiar hijos sin perder el layout** — nuevos métodos de contenedor:
- **`container.replace_child(old, new)`**: ocupa el hueco de `old` (posición en la lista **y** celda de grid / side de pack) y re-renderiza el DOM — `remove()` + `add()` perdía ambas cosas. Devuelve `new`.
- **`container.swap(a, b)`**: intercambia posición **y** layout de dos hijos; las celdas viajan con cada widget.
- Ambos con `ValueError` si el widget no es hijo directo, y no-ops seguras (`replace_child(a, a)`, `swap(a, a)`).

## What's new in 0.4.67

**`command` documentado y cerrado con tests** — los tres estilos de callback funcionan:
- `command=save`, `command=lambda: save()` y `command=lambda ev: save(ev)` son válidos: el callback recibe el payload del evento si acepta argumento, y ninguno si no (resuelto en tiempo de llamada, sin inspeccionar firmas).
- Docstrings de `Button`/`Button.command` + 6 tests de aridad; sin cambios de comportamiento.

## What's new in 0.4.66

**`widget.app = app`** — fin del hack de asignar el atributo privado:
- **Setter público en la property `app`**: los contenedores personalizados ya no necesitan `self._app = app`. Solo fija la referencia (el registro para render sigue en `Application.add()`); los hijos la resuelven por la cadena de padres.
- **`app=` como kwarg**: `super().__init__(app=app)` y `widget.config(app=...)` funcionan; antes el objeto Application se filtraba a `_config_dict`.

## What's new in 0.4.65

**`add()` devuelve el hijo en todos los contenedores** — contrato único para encadenar:
- **`Widget.add(child)` ahora devuelve `child`** (antes `None`): `lbl = frame.add(Label(...))` y `parent.add(a).add(b)` funcionan igual en `Frame`, `VBox`, `TreeView`… como ya hacían `Box.add()` y `Application.add()`.
- El caso idempotente (hijo ya presente) también devuelve el hijo.

## What's new in 0.4.64

**`after()` unificado** — mismos tipos y misma cancelación en widget y aplicación:
- **`widget.after_cancel()` ya no es no-op con app montada**: el timer delegado se cancela en el registro de la aplicación (antes cancelar era silenciosamente ignorado).
- **`after_cancel()` acepta el handle o su id** en `Widget` y `Application`: `w.after_cancel(t)` además de `w.after_cancel(t.id)`.
- **`Widget.after()` y `Application.after()` devuelven el mismo `Widget._Timer`** con `.cancel()`, `.running` y la nueva propiedad pública `.id` (antes solo el privado `._id`).

## What's new in 0.4.63

**`widget.execute_js()`** — el escape hatch de JS ya no pasa por la aplicación:
- **`Widget.execute_js(js_code)`**: delega en `Application.execute_js()` (mismo alcance de ventana) y devuelve el widget para encadenar. Sin app montada o ventana aún inexistente es no-op, nunca lanza.
- **Docs**: sección *Python → JS* de `docs/bridge.rst`.

## What's new in 0.4.62

**Cajas de layout planas por defecto** — `Box`/`HBox`/`VBox` dejan de dibujar el recuadro del tema (borde, fondo, sombra y la línea `::before` animada):
- **`flat=True` por defecto en `Box`/`HBox`/`VBox`**: una fila o columna de layout ya no necesita `flat=True` ni `extra_css` con `!important` para no parecer un panel decorativo. `Frame` sigue decorado por defecto; `flat=False` devuelve el chrome a cualquier caja.
- **Docs**: docstrings de `Frame`/`Box` actualizados con el default y la sección *Custom CSS* de `docs/api.rst` (mapeo de clases CSS de widgets y contenedores).

## What's new in 0.4.57

**DnD HTML5 y gestos táctiles** — la app ya puede arrastrar-soltar y detectar gestos táctiles:
- **`Widget.register_dnd(role)`**: marca un widget como source y/o target de DnD. Un source recibe `draggable="true"`; un target recibe la clase `iskg-drop-target`. Eventos `"drop"` con `{source, x, y, target}`.
- **`Widget.register_gesture(swipe=, pinch=, longpress=)`**: detecta swipe, pinch y longpress táctiles. Eventos `"swipe"`, `"pinch"`, `"longpress"` con payloads ricos.
- Ambos funcionan con `widget.bind()` y `app.bind_all()`. Los eventos están en `_NON_DEBOUNCED` (sin dedupe).

## What's new in 0.4.56

**Sync texto↔DOM más robusto** — el dedup de `_sync()` ya no descarta una
re-sincronización legítima cuando el DOM cambió por fuera de Python:
- **`Widget.force_sync()`**: invalida el dedup y fuerza la re-emisión del JS
  aunque el valor sea idéntico al último sync. Escape hatch cuando el usuario
  editó un widget externamente.
- **Invalidación automática**: eventos `input`/`change` desde el DOM invalidan
  `_last_sync_js`, así que restaurar el mismo valor desde Python se re-emite.

## What's new in 0.4.55

**Docs del puente JS** — la capa Python↔DOM hasta ahora solo documentada en código:
- **Nueva página `docs/bridge.rst`**: estructura de página, punto de entrada
  `iskg_bridge_event`, ids de evento (`iw<n>`, `__iskg_global__`,
  `__iskg_focus__`, `__iskg_window__`) y los 42 helpers `iskg_*`
  (teclado, temas, gestos, DnD, breakpoints, menú contextual, eventos de
  ventana…), más debugging (`page_errors`, `dump_tree`, `execute_js`).
- **Test de paridad** (`tests/test_docs_bridge.py`): el documento y el
  runtime no pueden desincronizarse.

## What's new in 0.4.54

**Eventos de ventana** — la última limitación grande de la auditoría: la app ya ve lo que pasa *fuera* de los widgets:
- **`app.bind` acepta eventos de ventana**: `resize` (`<Configure>`), `mousemove`, `mousedown`/`mouseup`, `click`/`dblclick`, `wheel` (`<MouseWheel>`), `focus`/`blur` (foco nativo) y `focusin`/`focusout` (qué widget ganó el foco). Antes cualquier nombre no-tecla moría con `ValueError`.
- **Payloads ricos**: `resize` → `width`/`height`; ratón → `x`/`y`/`button` + `widget` (el widget más cercano al cursor, `""` sobre el chrome); `wheel` añade `deltaX`/`deltaY`. Los callbacks **acumulan**: varios observadores del mismo evento conviven.
- **Cero coste si no lo usas**: los listeners JS solo se adjuntan para lo enlazado, y `mousemove` se coalesce a un evento por animation frame en el lado JS.
- **`app.bind_all(event, cb)`** (paridad con Tk): observador de los eventos de *cualquier* widget, corre después del handler del widget y el payload lleva `"widget"` con el id del emisor. Ideal para logging/telemetría sin tocar cada widget.
- **Tests**: `test_window_events.py` + `test_js_window_events.py` (corre el JS emitido en Node); **1200 pasan (2 skip)**.

## What's new in 0.4.53

**Layout + estados** — se acabó el `extra_css` para deshacerse del marco y los estados por fin llegan al DOM:
- **`Frame(flat=True)`** → contenedor sin borde, fondo, sombra ni línea animada; lo heredan `HBox`/`VBox`/`Box`/`ScrolledFrame`. Se alterna en caliente con `panel.flat = True`.
- **`enabled` y `readonly` ya no se pisan**: dos flags independientes con `state` derivado (`disabled` > `readonly` > `normal`). Re-habilitar un Entry de solo lectura lo devuelve a solo lectura.
- **`enabled=False` ya no dejaba `readonly=""` en el input** (seguía bloqueando el teclado): ahora los atributos se *borran* con `removeAttribute`.
- **Los estilos de estado llegan al DOM**: `class="iskg-readonly"` se emitía como *segundo* atributo `class` (HTML se queda con el primero) → ahora `data-iskg-class`, fusionado en `classList` al cargar.
- **Un contenedor deshabilitado se ve y es inerte**: `aria-disabled` en todos los contenedores, CSS `[aria-disabled="true"]` (atenúa + `pointer-events:none`) y los eventos se cortan en tres capas (CSS, `iskg_bridge_event`, `Widget._is_inert()`).
- **Tests**: `test_states.py` + `test_js_states.py` (corre el JS emitido en Node); **1155 pasan (2 skip)**.

## What's new in 0.4.52

**Puente de teclado** — verificado en ventana real con `xdotool`, no solo en headless:
- **`app.bind("<Control-s>")` no disparaba nunca**: Python emitía 3 argumentos y el JS esperaba 4 (`id, evt, keyFilter, mods`) → el handler descartaba todo. Los tests en Python no lo veían porque disparan el bridge a mano.
- **Atajos `<KeyRelease-*>` globales muertos**: solo había listener de `keydown` y Python despachaba un nombre de evento que el JS nunca enviaba.
- **Aliases tkinter → DOM**: `<KeyPress-Return>` ahora dispara con `Enter` (también `Esc`, `space`, `Prior`/`Next`, `KP_Enter`, `Del`...), con la tabla espejada en Python y JS y test de paridad.
- **Varios binds de tecla en el mismo widget** ya no se pisan (slot por tipo+tecla+mods) y `unbind` desliga solo esa tecla; re-ligar reemplaza, como en tkinter.
- **`default=True` + Enter en un `Entry`** activa el botón (paridad Tk); un `<textarea>` conserva su Enter y una binding explícita gana sobre él.
- **Tab** deja de robar el tabulador en `Text`; los atajos con Ctrl/Alt llaman a `preventDefault()`.
- **Un traceback por evento de pywebview** (`_returnValuesCallbacks["on_event"] is not a function`) → stderr limpio al teclear.
- **Tests**: nueva suite `test_js_keyboard.py` que corre el JS *emitido* en Node y dispara `keydown`/`keyup` reales; **1110 pasan (2 skip)**.

## What's new in 0.4.51

**Regresiones tras la actualización GTK/WebKit/pywebview** — un solo `SyntaxError` en el bloque de inicialización abortaba *todo* el `<script>` de widgets:
- **Bridge**: `iskg_register_themes` + ~40 helpers `iskg_*` se definían después de usarlos (`ReferenceError` → ningún `onclick` se registraba)
- **JS roto corregido en 6 widgets**: TreeView (cierres `forEach`), ComboBox (setter con clase inexistente), Breadcrumb/Pagination (comillas en atributos HTML), ColorPicker, FontPicker, Modal
- **ComboBox**: desplegable desplazado 13 px (`fixedOrigin` compensaba `overflow`)
- **Charts por tema**: `--muted`/`--chart-grid` derivados por tema (antes caían a negro)
- **`app.page_errors()`**: errores JS de la página visibles desde Python
- **Alias históricos**: `Card(header=)`, `Breadcrumb(items=)`, `Avatar(text=)`, `Slider(min=,max=)`, `SpinBox(min=,max=)`, `Pagination(total=,page=)`
- **Tests**: +5 suites nuevas (`test_script_order`, `test_js_syntax`, `test_chart_theme`, `test_widget_aliases`, `test_e2e_bridge_live`); 1091 pasan (0 fail)

## What's new in 0.4.43

**Quinta ronda de bug fixes** (auditoría exhaustiva - global listeners):
- **High (1)**: MenuBar global click listener cleanup via `iskg_register_cleanup()`
- **Thread safety verified**: All global state protected (locks, thread-local, queue)
- **Resource leaks verified**: Timers, file handles, JS listeners all clean

## What's new in 0.4.42

**Cuarta ronda de bug fixes** (auditoría exhaustiva - cleanup de listeners):
- **High (9)**: MessageDialog escape leak fix (escFn scope); widget cleanup framework (`iskg_register_cleanup`); MdiSubWindow/MdiArea/PanedWindow/ComboBox/DatePicker/Canvas destroy() con cleanup de 20+ global listeners
- **Medium**: MenuBar/SystemTray pendientes

## What's new in 0.4.41

**Tercera ronda de bug fixes** (auditoría exhaustiva):
- **High (4)**: Silent exception suppression en 39 callbacks de usuario → `_call_callback_safely()` que loggea errores; `_after_worker` thread shutdown limpio con sentinel; 21 global JS event listeners cleanup (`iskg_cleanup_global()`); TestLoop.refresh() thread cleanup
- **Medium (2)**: Thread-safe `debug.py` hot_reload state con lock; hot reload pending after callback fix
- **Low (2)**: Default button Enter handler cleanup en `iskg_cleanup_global()`; `iskg_register_gesture` retry race verificado (no issue)

## What's new in 0.4.40

**Segunda ronda de bug fixes** (nueva auditoría):
- **High**: JS duplicate listeners en gestures/contextmenu/keyboard, MessageDialog escape leak
- **Medium (8)**: Thread-safe i18n locale, exception logging (after_worker, geometry, validate_all, WidgetInspector, hot_reload), cleanup completado (app.remove, TestLoop.refresh, enable_hot_reload)
- **Low (2)**: close callbacks logging, showinfo/showwarning/showerror/showquestion API (auto-show con app param)

**Roadmap completo** — 18 items mayores (C1-C6, M1-M8, L1, L3-L5):

* **Corto plazo (C1-C6)**: Entry `show_clear`/`maxlength`/`password`, Tab navigation, Button `image`/`default`, ListBox/TreeView multiselección, ComboBox placeholder/iconos, estados `enabled`/`readonly` consistentes
* **Medio plazo (M1-M8)**: `GanttChart`, `BarChart`/`PieChart` multi-series/legend/tooltips, `Card`/`Accordion`/`Breadcrumb`/`Pagination`, `CodeEditor` (Prism.js), `Terminal` (xterm.js), `JSONEditor`, `MarkdownViewer` (marked.js), `Chip`, MDI real (`MdiArea`/`MdiSubWindow` con resize/minimize/maximize/Z-order/window menu), Drag&Drop interno (`draggable=True`/`<<Drop>>`), Undo/Redo stack (`UndoStack`, `SetAttrCommand`, `UndoButton`/`RedoButton`/`UndoRedoBar`), Animaciones (`Animate` fade/slide/scale), Gestos touch (swipe/pinch/longpress), Responsive breakpoints (`Responsive` widget)
* **Largo plazo (L1, L3-L5)**: Headless/offscreen (`Application.run(headless=True)`, pytest fixtures), pyright strict CI (0 errores), Sphinx docs API completa (0 warnings), I18n 8 idiomas (JSON catalogs, `format_number`/`format_date`)
* **Descartado**: L2 (PyInstaller bundle) — decisión usuario

* **101 widgets** (era 71), 1019 tests (era 939), `ruff`/`pyright` limpios

## What's new in 0.4.39

* **Frames never cover their widgets again** — content-minimum
  propagation: every `Frame`/`Notebook`/`PanedWindow` computes the
  natural minimum of its children (pack sums, grid tracks, place
  bounds, chrome + header) and refuses to shrink below it, and the OS
  window itself gets a `min_size` from the whole tree
  (`Application(min_size=False)` opts out). `ScrolledFrame` keeps
  scrolling instead of propagating. Opt out per-widget with
  `fit=False`; explicit `width`/`height`/`min_width`/`min_height`
  always win.
* **Comfortable default metrics** (`iskg.metrics`): buttons 30px
  (sm 24 / lg 36 / tiny 18) at 12px font, entries 28px at 12px — the
  theme CSS and the minimum propagation share one source of truth.

## What's new in 0.4.16

* **Debug tools that actually work**: the bridge now keeps a 500-entry
  traffic trace — `app.trace()` shows every Python→JS eval, every
  JS→Python event, debounce drops and unhandled events (the classic
  "my click does nothing"), and `Application(debug=True)` echoes it to
  stderr. `app.dump_tree()` / `app.dump_tree_text()` print the whole
  widget tree as JSON or indented text; `app.get_widget(id)` looks one
  up.
* **`WidgetInspector` fixed** — it used to crash on `enable()`
  (`inject_js` did not exist) and swallowed picks without a handler.
  Now Alt+I / click-to-inspect shows a floating panel with the widget's
  class, id and full config, and emits `widget-picked`.
* **`fps_meter` fixed** — it registered a keyboard shortcut instead of
  a bridge handler, so it always returned 0. `Application.inject_js()`
  now exists (queue-safe before `run()`), unbreaking `SystemTray` and
  the picker toast. 910 tests pass.

## What's new in 0.4.12

* **`padx`/`pady` now accept tkinter-style tuples** in `pack()`, `grid()`
  and `Box`: `pady=(0, 8)` means *top 0, bottom 8*. Before, tuples were
  interpolated straight into CSS (`padding-top:(0, 8)px`), which the
  browser silently dropped — so every example using them lost its spacing.
  A single int still means "both sides", and `0` still emits nothing so
  class-level padding keeps working.
* `PadValue` is exported from `iskg` for annotating your own helpers.
* 869 tests pass (2 skipped).

## What's new in 0.4.11

* **Fixed blank/white window after the 2026-10 Arch update** (WebKitGTK
  2.54): ISKG now also sets `WEBKIT_DISABLE_DMABUF_RENDERER=1`, the
  documented workaround for GBM/dmabuf allocation failures on NVIDIA
  proprietary drivers. Set the variable yourself before launching to
  override.
* **`Application(icon=...)` with a missing file no longer hangs**: the path
  is validated up front — ISKG warns on stderr and starts without an icon
  instead of blocking forever in `run()`.
* Examples fixed (`async_task` icon, `data_widgets_demo` ListBox callback).
* `iskg themes` now lists the 16 runtime themes accepted by
  `app.set_theme()` instead of only the base CSS asset.
* Features section corrected: **71 widgets** (real names, real families)
  and **16 themes**. 858 tests pass.

## What's new in 0.4.10

* **macOS CI fix**: `tests/test_cli.py::test_run_non_python` no
  longer relies on `/etc/hostname` (which does not exist on macOS).
  854 tests pass on Linux, macOS, and Windows.

See [CHANGELOG.md](CHANGELOG.md) for the full history.

## Features

- **101 widgets** across 5 families:
  *inputs* (Button, Entry, CheckBox, RadioButton, ComboBox, Slider, Scale, SpinBox, ToggleSwitch, RangeSlider, SearchCtrl, ColorPicker, FontPicker, DirectoryPicker, ImagePicker, DatePicker, TimePicker, DateTimePicker, Calendar),
  *display* (Label, IconLabel, ImageBox, ProgressBar, ProgressCircle, RadialGauge, Knob, LEDDisplay, IndicatorLED, StatusBar, Spinner, Clock, Badge, Avatar, Carousel, RichText, Text, LogViewer, Tooltip, MarkdownViewer, Animate, Responsive),
  *charts* (BarChart, PieChart, ScatterPlot, Heatmap, GanttChart, Sparkline, TimeSeriesGraph, Canvas, GraphicsView),
  *containers* (Frame, ScrolledFrame, Notebook, TabBar, PanedWindow, Box, HBox, VBox, Spacer, Separator, ToolBar, MdiArea, MdiSubWindow, Modal, DropTarget, FileBrowser, ScrollBar, Card, Accordion, Breadcrumb, Pagination, Chip),
  *data & infra* (ListBox, DataGrid, TreeView, MenuBar, MessageDialog, PropertyGrid, CommandPalette, CodeEditor, Terminal, JSONEditor, SystemTray, Toast, UndoRedoBar, UndoStack, UndoButton, RedoButton, SetAttrCommand).
- **16 built-in themes** (`app.set_theme("dracula")`, `iskg themes`), switchable at runtime — plus a custom theme registry.
- **`iskg` CLI** with `iskg new`, `iskg run`, `iskg check`, `iskg bundle --standalone|--exe`, and introspection commands (`iskg info`, `iskg widgets`, `iskg themes`).
- **Form validation** (`Form` + 8 validators: `Required`, `Range`, `Length`, `Pattern`, `Email`, `URL`, `Number`, `Custom`).
- **I18n / L10n**: `tr()` / `_()` with JSON or `.mo` catalogues, `format_number` / `format_date`, `use_language()` context manager.
- **Content-safe layout**: frames and the window propagate the natural minimum size of their content (`Widget._content_min_size()`, `fit=False` opt-out, `Application(min_size=False)` to disable) so widgets are never covered when resizing; shared defaults in `iskg.metrics`.
- **Debug tools**: bridge trace (`app.trace()` / `trace_clear()`), widget tree dumps (`app.dump_tree()` / `app.dump_tree_text()` / `Widget.dump()`), `qDebug` / `qInfo` / `qWarning` / `qCritical` print helpers, `WidgetInspector` (Alt+I, click-to-inspect panel + `widget-picked` event), `fps_meter`, `enable_hot_reload` for CSS.
- **Cross-platform**: Linux, Windows, macOS, BSD (same codebase). XDG paths on Linux, `~/Library/Application Support` on macOS, `%APPDATA%` on Windows.
- **Zero HTTP**: no server, no ports, no browser tabs — just a window.
- **JS bridge**: bidirectional Python ↔ JavaScript calls for real-time UI updates.
- **`.tooltip` on every widget**: set via property or `config()`.
- **`after()` timers**: cancellable timer objects with `.cancel()` and `.running`.
- **Window flags for overlays**: `Application(on_top=True, frameless=True, easy_drag=True, x=..., y=...)`, live `on_top()` toggle, real `geometry()` position, and `pywebview.api.resize(w, h)` / `pywebview.api.pause_drag()` for custom HTML resize grips on frameless windows.
- **7 embedded fonts** (SIL OFL): [Inter](https://rsms.me/inter/), [JetBrains Mono](https://www.jetbrains.com/lp/mono/), [Nunito](https://fonts.google.com/specimen/Nunito), [Manrope](https://manropefont.com/), [Space Grotesk](https://fonts.google.com/specimen/Space+Grotesk), [Fira Sans](https://fonts.google.com/specimen/Fira+Sans), [Playfair Display](https://fonts.google.com/specimen/Playfair+Display) — no CDN, todo embebido.

## Quick start

```bash
# desde PyPI (siempre la última versión)
pip install -U iskg

# o el wheel más reciente desde GitHub Releases — pestaña "Assets" de
# https://github.com/Iskander-mlander/ISKG/releases/latest
pip install ./iskg-<versión>-py3-none-any.whl
```

```python
from iskg import (
    Application,
    Button,
    Entry,
    Label,
    Frame,
    Slider,
    ComboBox,
    ProgressBar,
    ToggleSwitch,
)

app = Application(title="ISKG Quick Start", width=560, height=420)

# Root frame with a stretchable column 0
root = Frame(parent=None)
root.grid_columnconfigure(0, weight=1)

Label(parent=root, text="ISKG QUICK START", anchor="center", font="bold 16px").grid(
    row=0, column=0, columnspan=2, pady=4
)

# Greet: Entry in column 0, Button in column 1
name = Entry(parent=root, text="world")
name.grid(row=1, column=0, sticky="we", padx=8)

greeting = Label(parent=root, text="Hello, world!")
greeting.grid(row=2, column=0, sticky="w", padx=8)


def on_greet():
    greeting.config(text=f"Hello, {name.text or 'world'}!")


Button(parent=root, text="Greet", command=on_greet).grid(row=1, column=1, padx=8)

# Slider drives the ProgressBar
slider = Slider(parent=root, from_=0, to=100, value=30)
slider.grid(row=3, column=0, sticky="we", padx=8)

progress = ProgressBar(parent=root, max_=100, value=30)
progress.grid(row=4, column=0, sticky="we", padx=8)


def on_slider_change(_data):
    progress.value = slider.value


slider.bind("change", on_slider_change)

# Theme picker + a toggle
combo = ComboBox(
    parent=root,
    values=["ifaz", "desert", "cyberdusk", "night", "warm", "cold", "light"],
    command=lambda _d: app.set_theme(combo.value),
)
combo.grid(row=5, column=0, sticky="we", padx=8)

ToggleSwitch(parent=root, text="Extra").grid(row=5, column=1, padx=8)

Label(parent=root, text="Ready", anchor="center").grid(
    row=6, column=0, columnspan=2, pady=(0, 8)
)

app.add(root)
app.run()
```

## Installation

```bash
pip install iskg          # desde PyPI (Python 3.10+)
```

### Platform-specific dependencies (pywebview backends)

ISKG uses `pywebview` which delegates to a native WebView. You need:

**Linux (any distro)** — install WebKit2GTK + GTK3 + GObject Introspection:

```bash
# Arch / Manjaro
sudo pacman -S gtk3 webkit2gtk-4.1 python-gobject

# Debian / Ubuntu
sudo apt install python3-gi gir1.2-webkit2-4.1

# Fedora
sudo dnf install gtk3 webkit2gtk4.1 python3-gobject

# openSUSE
sudo zypper install gtk3 libwebkit2gtk-4_1-0 python3-gobject
```

**Windows** — `pywebview` ships with a bundled Edge WebView2 runtime. No additional
system dependencies required. **Python 3.10+** (32 or 64 bit). If Edge WebView2 is
not installed (older Windows 10 builds), download it from
[microsoft.com](https://developer.microsoft.com/microsoft-edge/webview2/).

**macOS** — uses the system `WKWebView` (no install needed). **Python 3.10+**.
`pyobjc` is installed automatically by `pywebview`.

**BSD** — same as Linux, but install via your package manager
(`webkit2-gtk3`, `gtk3`, `py3-gobject3` on FreeBSD).

#### Window opens blank/white on Linux

WebKitGTK ≥ 2.54 renders through GBM/dmabuf buffers; on drivers that cannot
allocate them (NVIDIA proprietary is the usual case) the window opens but
stays white and stderr shows `Failed to create GBM buffer ...`. ISKG sets
`WEBKIT_DISABLE_DMABUF_RENDERER=1` for you (with `setdefault`, so an
explicit value you export always wins):

```bash
WEBKIT_DISABLE_DMABUF_RENDERER=1 python app.py   # manual override
WEBKIT_DISABLE_DMABUF_RENDERER=0 python app.py   # force the dmabuf path back on
```

### Arch Linux — PEP 668

Arch's Python is *externally-managed*, so a bare `pip install iskg` fails. Pick one:

```bash
# 1. Virtualenv (recommended)
python -m venv .venv && .venv/bin/pip install iskg

# 2. pipx (cleanest for a CLI tool)
pipx install iskg

# 3. System-wide, at your own risk
pip install --break-system-packages iskg
```

### From source

```bash
git clone https://github.com/Iskander-mlander/ISKG.git
cd ISKG
pip install -e .
```

## CLI

Once installed, `iskg` is on your `PATH`:

```bash
iskg --version           # 0.4.40
iskg info                # environment, Python, backends
iskg widgets             # list all public classes
iskg themes              # list runtime themes (set_theme names)
iskg check app.py        # syntax-check a script
iskg run app.py          # run a script
iskg new mytool          # scaffold a "tool" project
iskg new myapp --template dashboard
iskg new myform --template form
iskg new myview --template viewer
iskg bundle app.py --standalone   # produce a self-contained .html
```

### Scaffold a new project

```bash
$ iskg new mytool
creating /home/you/mytool from template 'tool'…
  + app.py
  + README.md
  + requirements.txt
  + assets/README.md
  + themes/README.md

Done. Next steps:
  cd mytool
  iskg run app.py
```

Each template includes a working `app.py`, README, and the standard
`assets/` + `themes/` directories. Replace the stub logic with your own.

### Bundle for distribution

```bash
# Single HTML file (drop into a USB stick, open in any browser)
iskg bundle app.py --standalone

# Standalone executable
pip install pyinstaller
iskg bundle app.py --exe
# then run the printed pyinstaller command
```

## Documentation

Full API reference: [github-pages](https://iskander-mlander.github.io/ISKG/)

## License

GPLv3 — see [LICENSE](LICENSE).
