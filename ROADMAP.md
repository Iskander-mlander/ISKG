# Roadmap ISKG — Mejoras proyectadas

Estado base (v0.4.20): 939 tests pasan (2 skip, 0 fail), `ruff check` y `ruff format --check` limpios. Los 10 ítems del diagnóstico (`DIAGNOSTICO_ISKG.md`) ya están corregidos (LogViewer, debounce, `_eval_js`, `Label("texto")`, `HBox`/`VBox` como clases, timers serializados, `_run_gtk_modal`, etc.).

El roadmap se divide en 3 horizontes. Los ítems de **corto plazo** son de alto impacto y bajo riesgo; los de **medio** y **largo** requieren más análisis y tests E2E.

---

## Corto plazo — UX y accesibilidad básica (huecos vs tkinter/Qt)

| # | Área | Mejoras | Complejidad | Estado |
|---|------|---------|-------------|--------|
| C1 | Entry / Text | placeholder, `show="•"` (password), botón clear (X), `maxlength`, input mask (`###-##-####`), validadores integrados | Media | ✅ hecho (placeholder ya existía; clear button `show_clear` + `maxlength`/`password`/`readonly`/`enabled`) |
| C2 | Focus / teclado | navegación `Tab`/`Shift+Tab` entre widgets, foco secuencial, `underline=` atajos, `Enter` activa botón por defecto | Media | ✅ hecho (Tab/Shift+Tab + botón por defecto `default=True`) |
| C3 | Button | iconos bitmap/SVG (data URI), botón por defecto (`default=`), splitbutton / menú desplegable, hipervínculo, flat/link style | Media | ✅ hecho (`image` + `default`) |
| C4 | ListBox / TreeView | multiselección (`selectmode` múltiple), `selected_indices`/`selected_paths`, Ctrl+click toggle, Shift+click rango (ListBox) | Media | ✅ hecho (ListBox y TreeView con `selectmode`, `selected_*`, compat `selected_index`/`selected_path`) |
| C5 | ComboBox | `placeholder` cuando no hay selección, iconos por ítem (dicts `{"text","icon"}`), `insert_policy` / `duplicates_policy` | Baja | ✅ hecho (`placeholder`, `_normalize_values`, ítems con ícono, políticas como properties) |
| C6 | Tooltip / estado | `enabled`, `readonly` consistentes en todos los widgets (definidos en `Widget` base); estados visuales hover/active/disabled ya en CSS del tema | Baja | ✅ hecho (`enabled`/`readonly` en `Widget` base, `readonly` en `_render_attrs` + `_render_attr_update_js`, `aria-readonly`, clases CSS) |

---

## Medio plazo — Catálogo y comportamiento (Fase D del backlog)

| # | Área | Mejoras | Complejidad | Estado |
|---|------|---------|-------------|--------|
| M1 | Charts | `BarChart`, `PieChart`, `Heatmap`, `Gantt` (actualmente solo básicos) | Alta | ✅ hecho (GanttChart nuevo; BarChart: ejes, grid, leyenda, tooltips, multi-series; PieChart: porcentajes, leyenda, donut, tooltips; Heatmap/ScatterPlot existentes; 1006 tests pasan) |
| M2 | Contenedores compuestos | `Card` (header, variante, elevated), `Accordion` (paneles colapsables, multiple/single), `Breadcrumb` (trail navegable), `Pagination` (prev/next/números, pagechange event) | Media | ✅ hecho (4 widgets en `_composites.py`, CSS en `ifaz.css`, exportados en ambos `__init__.py`, 15 pruebas nuevas) |
| M3 | Editores | `CodeEditor`, `Terminal/Console`, `JSONEditor`, `MarkdownViewer` mejorado | Alta | ✅ hecho (CodeEditor: Prism.js, line-numbers, themes; Terminal: xterm.js, fit, webgl; JSONEditor: tree view, collapsible; MarkdownViewer: marked.js CDN, GitHub theme, fallback parser; 1013 tests pasan) |
| M4 | Notificaciones | `Toast` (ya existía), `Badge` (ya existía), `Chip` nuevo (píldora seleccionable/removable, variantes, evento `remove`) | Media | ✅ hecho (`Chip` implementado en `_pickers.py`, CSS en `ifaz.css`, exportado en ambos `__init__.py`, 8 pruebas nuevas) |
| M5 | MDI / subventanas | `MdiArea` / `MdiSubWindow` funcionales como MDI real | Alta | ✅ hecho (resize handles, minimize/maximize/restore, Z-order, containment, scrollbars, window menu, Ctrl+Tab navigation; 4 tests nuevos; 1017 tests pasan) |
| M6 | Drag & Drop interno | drag & drop entre widgets (no solo archivos externos) | Media | ✅ hecho (`draggable=True` en cualquier widget, `<<Drop>>` binding, `iskg_register_dnd`, test `test_drag_drop_between_widgets`) |
| M7 | Undo/Redo | cableado real a los widgets (QUndoStack-like) | Media | ✅ hecho (UndoStack, UndoCommand, SetAttrCommand, Widget.undo_stack/push_command, Application.undo_stack, UndoButton/RedoButton/UndoRedoBar) |
| M8 | Animaciones / gestos | animaciones CSS/JS, gestos touch, responsive (breakpoints/reflow) | Alta | ✅ hecho (Animate widget, animaciones CSS, gestos swipe/pinch/longpress, breakpoints CSS/JS, Responsive widget; 1019 tests pasan) |

---

## Largo plazo — Arquitectura y despliegue

| # | Área | Mejoras | Complejidad | Estado |
|---|------|---------|-------------|--------|
| L1 | pywebview / rendimiento | modo headless/offscreen para tests y CI sin display real | Alta | ✅ hecho (`Application.run(headless=True)`, `Application.test_loop()`, pytest fixtures `app`/`test_loop`, Xvfb en CI Linux; 1019 tests pasan) |
| L2 | Bundle real | `iskg bundle --exe` genere ejecutable con PyInstaller (ahora solo imprime comando) | Media | ❌ descartado (decisión del usuario: instalación manual o vía PyPI) |
| L3 | Tipado estricto | pyright en CI como gate (dep existe, ahora con `pyrightconfig.json` y job `typecheck` existente) | Baja | ✅ hecho (`pyrightconfig.json` mínimo, `pyright iskg/` → 0 errores/0 warnings; job CI `typecheck` ya lo ejecuta en cada push/PR) |
| L4 | Documentación API | docstrings y Sphinx sincronizados con cada cambio de API pública | Media | ✅ hecho (api.rst completo con todos los módulos widgets, conf.py con alabaster, 0 warnings; build OK en CI) |
| L5 | I18n real | catálogos `.mo` y `.json` completos, `format_number`/`format_date` por locale | Media | ✅ hecho (8 idiomas: en, es, fr, de, pt_BR, zh_CN, ja, ru; catálogos JSON en `iskg/locales/`; `format_number`/`format_date` con `lang`; `detect_locale` mapea a disponible) |

---

## Reglas de trabajo (AGENTS.md)

Antes de commitear cada ítem:
1. `python -m pytest tests/ -v` — 626+ tests deben pasar (actualmente 939).
2. `python -m ruff check iskg/ tests/` — lint limpio.
3. `python -m ruff format iskg/ tests/` — formatear.

Pre-push: versión consistente en `pyproject.toml`, `iskg/_version.py`, `docs/conf.py`, `CHANGELOG.md`; `CHANGELOG.md` y `README.md` actualizados si cambian features/widgets; `ACTUAL.md` si se corrigieron bugs.

---

## Próximo ítem en curso

**Todos los ítems del roadmap completados** ✅
- Corto plazo (C1-C6): ✅
- Medio plazo (M1-M8): ✅
- Largo plazo (L1, L3, L4, L5): ✅
- L2: descartado por decisión del usuario

Roadmap completo.
