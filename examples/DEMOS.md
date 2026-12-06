# Demos retirados de ISKG

Dos demos que vivían en la raíz del repo se **eliminaron** el 2026-12-06
(versión 0.4.51) para evitar problemas de mantenimiento. Este documento
los describe para poder recrearlos si vuelven a hacer falta.

## Por qué se retiraron

| Demo | Motivo |
|---|---|
| `demo_visual.py` | **Roto**: no tenía `app.run()` — al ejecutarlo construía los widgets y salía **sin abrir ventana**. Tampoco tenía guard `if __name__ == "__main__"` y `ruff examples/` daba 5 errores (E401/E402/I001). |
| `demo_interactive.py` | Funcionaba, pero era **redundante**: su rol (ver que todos los widgets funcionan) ya lo cubren `examples/widget_demo.py` y la suite (`tests/`, 1091 tests). Además ambos demos no exponen `build_app()`, así que `tests/test_examples_render.py` los skipeaba en vez de testearlos. |

`examples/` sigue siendo el hogar de los demos — aquí solo se documentan
los que se borraron.

## Qué mostraba cada uno

### `demo_visual.py` (~75 líneas)

Ventana con una muestra de lo implementado:

- **i18n** — `ComboBox` de idiomas + `tr()`/`set_language()`
- **Undo/Redo** — `UndoRedoBar(stack=app.undo_stack)` + `Entry` (Ctrl+Z)
- **Drag & Drop** — `Button(draggable=True)` → `Frame` con `bind("<<Drop>>")`
- **Containers** — `Card`, `Accordion`, `Breadcrumb`, `Pagination`
- **Chips/Badges** — `Chip(removable=True)`, `Badge(variant="primary")`
- **Charts** — `BarChart(show_values=True)`, `PieChart`
- Layout con `VBox(gap=10, padding=10)`

### `demo_interactive.py` (~1028 líneas)

Demo completa **con callbacks reales** — el más exhaustivo de los dos.
Secciones del fichero:

1. **Configuración** (línea ~101) — `Application(..., min_size=True)`, `undo_stack`
2. **Utilidades** (~115) — `log_event()`, `add_toast()` para traza de eventos
3. **Widgets interactivos** (~240) — callbacks de cada widget
4. **Layout principal** (~719) — ensamblado del árbol
5. **Ensamblar / Inicialización** (~1001) — `app.after(100, on_ready)`
6. **Ejecutar** (~1024) — guard `__main__` + `app.run()`

Widgets que cubría (~40): `Accordion`, `Animate`, `Avatar`, `Badge`,
`BarChart`, `Breadcrumb`, `Button`, `Calendar`, `Card`, `Carousel`,
`CheckBox`, `Chip`, `ColorPicker`, `ComboBox`, `DataGrid`, `DatePicker`,
`Entry`, `FontPicker`, `HBox`/`VBox`, `Knob`, `Label`, `ListBox`,
`LogViewer`, `MenuBar`, `Modal`, `Notebook`, `Pagination`, `PieChart`,
`ProgressBar`, `RadioButton`, `RichText`, `Slider`, `SpinBox`,
`StatusBar`, `Tab`, `Terminal`, `Text`, `Toolbar`, `Tooltip`, `TreeView`.

## Cómo recrearlos

Patrón obligatorio para que `tests/test_examples_render.py` y el job
`examples` del CI no se rompan:

```python
"""Breve descripción.

Ejecutar: python examples/<nombre>.py
"""

from iskg import Application, Button


def build_app() -> Application:
    """Construye la app SIN abrir ventana (el test de render la usa)."""
    app = Application("Demo", width=900, height=700)
    app.add(Button("Hola", parent=None))
    return app


def main() -> None:
    build_app().run()


if __name__ == "__main__":
    main()
```

Puntos clave:

- **`build_app()`** → lo hace testeable por `test_examples_render.py`
  (si no lo expone, ese test hace `skip` y no aporta nada).
- **Guard `if __name__ == "__main__"`** → el CI hace `import` de todos los
  `examples/*.py`; sin el guard se abriría una GUI en el runner.
- **Sin `sys.path.insert`** → el paquete ya está instalado (`pip install -e .`).
- **`os.environ.setdefault("GDK_BACKEND", "x11")`** solo si hace falta
  forzar X11; usar `setdefault` para no pisar el entorno.

Recuperación directa desde git (están en el historial):

```bash
git log --oneline --diff-filter=D -- examples/demo_interactive.py examples/demo_visual.py
git show <commit>^:examples/demo_interactive.py > examples/demo_interactive.py
```
