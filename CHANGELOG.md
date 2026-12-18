# Changelog

## [Unreleased]

### Changed

- **README — `iskg --version` sin versión hardcodeada** — el comentario
  decía `# 0.4.75` y había que tocarlo en cada release (en 0.4.77 seguía
  diciendo 0.4.75). Ahora describe el comando (`# print the installed
  version`), igual que el resto del bloque CLI, y no vuelve a caducar.

## [0.4.77] — 2026-12-18

### Changed

- **README — sección *Features* aligerada**: cada bullet queda como
  *etiqueta + una línea*, sin enumerar los widgets ni el resto de APIs
  (comandos del CLI, validadores, fuentes, flags de ventana…). De paso la
  cifra se corregía de «101» a **85**: es el número real de clases
  `Widget` (`iskg widgets` lista las 118 clases públicas).
- **README — Quick start**: se añade el guard
  `if __name__ == "__main__":`, igual que los 5 scaffolds de `iskg new`,
  para que importar el snippet no arranque la ventana. Verificado
  ejecutándolo: 0 warnings de config desconocida, los 10 widgets en el
  HTML y todos los callbacks en verde (`on_greet`,
  `slider.bind("change")` → `ProgressBar`, cambio de tema desde el
  `ComboBox`).
- **Los 10 demos de `examples/` quedan cubiertos por el smoke test de
  render** — `tests/test_examples_render.py` parametriza sobre todos los
  `*.py` de `examples/` y hacía `skip` en los 3 que no exponían
  `build_app()`. Ahora `async_task` y `widget_demo` lo exponen (y
  `widget_demo` deja de crear la `Application` al importar: toda la
  construcción pasa a `build_app()`, que además monta el JS extra de
  tooltips + animación de gauges que antes se calculaba en `__main__`), y
  los helpers internos `_*.py` (`_demo_auto`) se excluyen de la
  parametrización en vez de contar como skip. **1432 tests, 0 skip**
  (antes 1430 + 3). De paso se limpiaron dos asignaciones sin uso que
  ahora ruff detecta al pasar a ser variables locales (`cb2`, `sv`).

### Removed

- **`docs/PLAN_MEJORAS.md`** — roadmap de trabajo interno, ya agotado (los
  5 puntos de su estado general van marcados como hechos) y sin sitio en
  la documentación pública. La única referencia viva (`docs/api.rst`)
  apunta ahora a `docs/bridge.rst`, que documenta el contrato de
  `_sync`/`rerender` y sus escape hatches.

## [0.4.76] — 2026-12-18

### Changed

- **`examples/style_editor.py` reescrito como editor de estilos real** —
  árbol de widgets a la izquierda (8 grupos / 21 hojas: Botones, Entradas,
  Selección, Superficies, Texto, Progreso, Datos, Menús y barras) y, en el
  panel derecho, las propiedades del estilo arriba con un control acorde a
  cada tipo (SpinBox para píxeles, cuatro SpinBoxes para el shorthand de un
  frame, combo estrecho para radios y estilo de borde, slider para la
  transición y cuatro checkboxes en dos pares exclusivos para la
  alineación) y la vista previa en vivo abajo. Los cambios se aplican en
  caliente (`app.register_style` + `app.set_style`) sobre un estilo de
  trabajo `<base>-edit` (los built-in de `iskg.styles.STYLES` quedan
  intactos) y solo se exponen las 34 variables **vivas** que consume
  `iskg/themes/ifaz.css`; las hojas sin variables propias (Badge, ComboBox,
  Card, Separator…) dejan el panel de propiedades **vacío** con un aviso,
  en vez de fingir que los controles del grupo afectan a ese widget. La
  alineación es una
  propiedad de la vista previa (`justify-content` + `align-self`), no toca
  el CSS de la librería. Conserva `build_app()` (tests de render), guardar/
  cargar/borrar vía `iskg.styles_store`, selector de estilo base, reset y
  el modo `--auto` (secuencia CI determinista que loguea por stdout y
  cierra; verificado bajo `xvfb-run`, exit 0).

- **Selección unitaria y paneles redimensionables en `examples/style_editor.py`** —
  al elegir un widget del árbol solo se editan *sus* propiedades y solo se
  previsualiza *ese* widget (21 previsualizaciones, una por hoja; un grupo
  enseña a la vez las de sus hojas). Los tres paneles van separados por
  splitters arrastrables (`PanedWindow` de la propia librería: árbol ⟷
  derecha, y props ⟷ vista previa), y tanto la posición de los dos
  divisores como la geometría de la ventana (posición y tamaño) se
  recuerdan entre sesiones en `user_config_dir()/style_editor_layout.json`,
  grabados al cerrar y cada vez que se arrastra un divisor. En `--auto`
  ese fichero se redirige a uno temporal para no pisar la geometría real.
  De paso se evita que las filas de propiedades se compriman cuando no
  caben (`flex:0 0 auto` en filas y muestras): el panel hace scroll en
  lugar de recortarlas.

- **Selección instantánea en `examples/style_editor.py`** — cambiar de
  nodo en el árbol pasó de **2,3–4,8 s** de bloqueo (56 `evaluate_js`
  síncronos, uno por fila y por muestra) a **13–55 ms** (1–2 evaluaciones):
  la visibilidad de las 34 filas y de las 21 muestras se manda en un solo
  lote (`iskg_set_visible` de todas de una vez) en lugar de recorrer el
  setter síncrono de `Widget.visible` widget por widget, y el resto de la
  selección va dentro de `Application.sync_batch()`.

- **El árbol de widgets llena su panel** — `TreeView` acepta
  `width=None` / `height=None` (tipos ampliados a `int | None`) para no
  fijar tamaño y que sea el contenedor quien lo estire
  (`pack(fill=...)` / `flex`); sin esto se emitía `width:Nonepx` en el
  HTML. El editor deja el árbol sin tamaño fijo, de modo que ocupa todo el
  frame «Widgets» y crece al arrastrar el splitter (antes estaba clavado
  en 236×560 y dejaba un hueco).

### Fixed

- **Un `Frame` oculto salía visible en el HTML inicial** —
  `Frame._render()` añadía el `display:flex` del contenedor *después* del
  `display:none` que antepone `_render_style()`, y al ser la última
  declaración ganaba: con `hidden=True` el elemento se renderizaba visible
  y el DOM no concordaba con el estado de Python hasta que un
  `iskg_set_visible` posterior lo corregía (en `examples/style_editor.py`
  eso dejaba las 34 filas y las 21 muestras visibles al arrancar, porque
  la selección inicial se procesa antes de que exista el DOM y la
  visibilidad ahora se manda por diferencias). `display:none` va al final
  cuando el frame está oculto; test
  `test_widgets_containers.py::test_hidden_frame_wins_over_container_display`.

- **El borrador del editor ya no puede pisar el estilo original** —
  `examples/style_editor.py` mantiene el estilo de trabajo en
  `<base>-edit` **siempre distinto del base** (si coincidiera,
  `register_style` sobrescribiría el original en el propio proceso de
  edición) y **guardar exige un nombre nuevo**: ni el estilo que se está
  editando ni ninguno ya conocido se reescriben (solo los creados en la
  misma sesión, que sí se pueden volver a guardar). `--auto` comprueba que
  guardar sobre el base queda rechazado.

- **Fuga del registro de estilos en los tests** —
  `tests/test_styles.py::test_register_style` y
  `::test_set_style_returns_self` dejaban `"mio"` y `"x"` en el dict global
  `iskg.styles.STYLES` (compartido entre los workers de xdist), de modo que
  `test_all_styles_have_core_fields` fallaba de forma intermitente. Ambos
  tests limpian su registro en un `finally`.

## [0.4.75] — 2026-12-09

### Added — automatización de demos interactivos (sin intervención manual)

- **`--auto [--timeout-ms N]`** en los demos con `app.run()` (`examples/{async_task,dnd_gestures_demo,layout_demo,reactivity_demo,theming_demo,widget_demo,data_widgets_demo}.py` y `tests/test_widgets_{basic,charts,composite,containers_demo,datagrids,editors,pickers,interactions}.py`): cierran la ventana solos tras el timeout; sin `--auto` el comportamiento es el original (interactivo). Helper privado `iskg/_demo_auto.py` + shims.
- **`tests/test_e2e_dnd_live.py`**: E2E de drag&drop en ventana real que simula `dragstart→dragover→drop` (DataTransfer) y verifica el callback de Python, cerrando solo con `app.quit`. Pasa bajo `xvfb-run` sin ratón.
- **`tests/test_demos_auto.py`**: comprueba compilación y parseo de `--auto` de todos los demos.

### Changed

- **Logo de ISKG en el README** — nueva imagen `docs/_static/iskg.jpg`
  (937×928) bajo los badges de estado (CI/Python/License/Release/PyPI/
  Platform), mostrada a 140 px de ancho.

### Changed

- **README más limpio** — fuera los bloques "What's new" por versión (el
  historial vive en `CHANGELOG.md`), enlace único en la intro.
- **CI sin pruebas de mac** — job `test-mac` fuera del matrix (5
  ejecuciones menos por push); badges de plataforma ahora
  `linux | windows | bsd`.

### Fixed

- **pyright** — `_materialize_window()` descarta `None`
  (`webview.create_window` anota `Window | None`); typecheck verde en CI.

## [0.4.74] — 2026-12-09

### Added — `app.set_busy()` y `app.fullscreen` (limitación conocida #4)

- **`app.set_busy(busy=True)`** + property `app.busy` — estado global de
  ocupado: cursor `wait` y `pointer-events: none` en toda la página vía
  `iskg_set_busy(on)` (CSS creado bajo demanda). Es app-wide: se
  broadcastea a todas las ventanas abiertas y las que se materializan
  después arrancan en el mismo estado. Los atajos de tecla siguen
  activos (no es un loop modal). Idempotente y encadenable
  (`app.set_busy(True) ... app.set_busy(False)`).
- **`app.fullscreen` (property get/set)** + parámetro de constructor
  `Application(..., fullscreen=True)` — estado de la ventana principal:
  antes de `run()` es solo el spec (se pasa a `webview.create_window`);
  en caliente alterna con `toggle_fullscreen()` de pywebview. El valor
  rastrea el último estado pedido desde Python (pywebview solo expone
  toggle — un toggle nativo externo no se refleja, documentado).
- **Tests**: `tests/test_busy_fullscreen.py` +21 (broadcast, estado
  inicial al materializar, idempotencia, spec pre-run, toggle en vivo);
  **1406 pasan (3 skip)**.
- **Docs**: `iskg_set_busy` en la tabla de helpers de `docs/bridge.rst`.

## [0.4.73] — 2026-12-09

### Added — Multi-ventana: `app.create_window()` (limitación conocida #3)

- **`Application.create_window()` → `AppWindow`** — ventanas OS
  adicionales con su propio subárbol de widgets, sus propios eventos de
  ventana (`win.bind("resize", ...)`) y su propia geometría
  (`title`/`x`/`y`/`width`/`height`/`on_top`/`fullscreen`, leídas en vivo
  tras materializar). La ventana principal sigue siendo el propio
  `Application` — el contrato `Window is Application` queda intacto
  (test incluido).
- **Enrutado por widget** (`Widget._win`): `_sync`, `rerender`, remount,
  `execute_js` e `iskg_cleanup` van a la ventana que posee el widget; el
  sync diferido agrupa por ventana antes de cada `evaluate_js`. Los
  eventos del bridge vuelven por id de widget vía el `js_api` compartido
  — `widget.bind`/`app.bind_all` funcionan igual en todas las ventanas.
- **JS de ventana con scope**: `iskg_bind_window_event(name, on, winId)`
  emite con id `__iskg_window__:<winId>` (handler por ventana);
  la ventana principal sigue emitiendo al handler histórico
  `__iskg_window__` — su salida queda **byte-idéntica** a 0.4.72.
- **Broadcast app-wide**: tema (`set_theme`/`register_theme`), CSS
  inyectado (`inject_css`) y atajos de tecla globales se envían a todas
  las ventanas abiertas.
- **Ciclo de vida**: `win.close()`/`win.closed` (JS posterior descartado,
  cierre idempotente), `app.quit()` cierra todas. `create_window` antes
  de `run()` se materializa junto a la principal; mientras corre se crea
  al momento (pywebview crea ventanas dinámicas desde hilo no-main —
  donde corren los callbacks de ISKG: `command`, `bind`, `after`).
- **Docs**: sección *Multi-window* en `docs/api.rst`; firmas
  `iskg_bind_window_event`/`iskg_emit_window_event` y tabla de ids pseudo
  actualizadas en `docs/bridge.rst`.
- **Tests**: `tests/test_multiwindow.py` +42 (spec vs materialización,
  enrutado JS, eventos scopeados, broadcast, ciclo de vida, paridad
  single-window); **1385 pasan (3 skip)**.

## [0.4.72] — 2026-12-09

### Fixed — `label.bind("<KeyPress-l>")` ya dispara (limitación conocida #2)

- **Los widgets con key bindings son ahora focoseables**: un `keydown`
  solo llega al elemento mientras tiene foco, y un `Label`/`Frame` no era
  enfocable — el binding se instalaba pero nunca se disparaba. Ahora:
  - **`Widget.takefocus`** devuelve `True` cuando hay key bindings (los
    bindings mandan sobre un `takefocus=False` explícito: sin foco el
    callback sería inalcanzable; sin bindings la config se respeta igual).
  - El HTML lleva `tabindex="0"` (los attrs comunes usan la property) y
    el widget entra en el **Tab-order** de la app (`_collect_focusable`),
    además de enfocarse al hacer click (camino `takefocus` ya existente).
  - **`iskg_bind_key`** (JS) añade `tabindex` al elemento si el binding
    llega **después** del render (`el.tabIndex < 0` →
    `setAttribute('tabindex','0')`); los controles nativos (input/button)
    ya tienen `tabIndex >= 0` y no se tocan.
- **Docs**: docstring de `Widget.takefocus` con la regla de key bindings.
- **Tests** (+6 en `tests/test_base.py::TestFocus`): binding fuerza
  `takefocus`, precedencia sobre `takefocus=False`, config sin bindings
  intacta, `tabindex` en el HTML, widget en `_collect_focusable()` y el
  guard de JS en `BRIDGE_JS`; **1343 pasan (3 skip)**.

## [0.4.71] — 2026-12-09

### Added — `bind()` avisa de eventos que nadie emite (limitación conocida #1)

- **`Widget.bind("mouseover", cb)` ya no falla en silencio**: si el nombre
  no corresponde a ningún evento que el JS emite, se registra igualmente
  pero emite un `UserWarning` accionable — con sugerencia cuando se parece
  a uno real (`"clik"` → *"did you mean 'click'?"*) o apuntando al docstring
  de `bind()` para las familias soportadas (bridge, keys, virtuales,
  gestos). Sin cambios de comportamiento: el callback queda registrado.
- **Catálogo `_KNOWN_BRIDGE_EVENTS`** (47 nombres) derivado de los
  `iskg_bridge_event(...)` reales del código, incluidos los valores de los
  sites dinámicos que sí llegan a widgets: `keypress`/`keyrelease` (wrapper
  de keys), `minimize`/`maximize` (titlebar `MdiSubWindow`), `prev_year`/
  `next_year` (Calendar). Los eventos que solo llegan a `Application`
  (`js-error`, `tabnext`/`tabprev`, `global`/`key`, window events) quedan
  fuera a propósito.
- **Test de coherencia** (`test_known_bridge_events_match_js_emissions`):
  falla CI si un widget emite un evento nuevo sin registrarlo en el
  catálogo, o si queda un nombre huérfano.
- **Tests**: `tests/test_base.py::TestBindUnknownEvent` +13 (warning con
  sugerencia, callback aún registrado, sin warning en formas soportadas,
  coherencia del catálogo); **1337 pasan (3 skip)**.

## [0.4.70] — 2026-12-09

### Fixed — `typecheck` (pyright) rojo en CI tras el release de 0.4.69

- **`iskg/widgets/_data.py`**: el override `TreeView.add()` — que acepta
  tanto un `Widget` (legacy, devuelve el hijo como la base) como una spec
  de nodo (`dict`/`str`, devuelve `None` via `add_node`) — ya no era
  compatible con el `-> Widget` que `Widget.add()` pasó a devolver
  (iskg-fix.md #10): pyright lo marcaba como
  `reportIncompatibleMethodOverride` y el job `typecheck` falló en el
  push de `v0.4.69`. Ignor específico en la línea del `def` con comentario
  que explica la dualidad; **sin cambio de comportamiento**.
- Verificación: `pyright iskg/widgets/_data.py` → 0 errores (los 15 restantes
  de `iskg/app.py` son preexistentes locales por los stubs de PyGObject y
  no aparecen en CI — el typecheck pasó en 0.4.57 con el mismo código);
  ruff limpio; **1324 pasan (3 skip)**.

## [0.4.69] — 2026-12-09

### Added — `replace_child()` y `swap()` (iskg-fix.md #14)

- **`Widget.replace_child(old, new)`**: sustituye un hijo *en su hueco* —
  posición en la lista **y** layout (modo/parámetros de `pack`/`grid`/
  `place`, así cae en la misma celda de grid o el mismo side de pack).
  `remove()` + `add()` no bastaba: eso añadía al final y perdía el layout.
  Devuelve `new` (contrato de encadenado de `add()`), desengancha `new`
  de su contenedor anterior si lo tenía y re-renderiza el DOM. `ValueError`
  si `old` no es hijo directo o `new` ya lo es.
- **`Widget.swap(first, second)`**: intercambia dos hijos — posición en
  la lista **y** layout (las celdas/sides viajan con cada widget; la
  visibilidad `hidden` se queda con cada uno). Re-renderiza el DOM.
  `ValueError` si alguno no es hijo directo; `swap(a, a)` es no-op.
- **Docs**: docstrings (autodoc) y párrafo estructural de
  `docs/api.rst` (*Reactivity*).
- **Tests**: `tests/test_replace_swap.py` (18 — hueco, transferencia de
  grid/pack, copia sin alias, no-ops, reparenting, errores, remount y
  re-enganche de handlers en vivo con `DomWindow`); **1324 pasan (3
  skip)**.

## [0.4.68] — 2026-12-09

### Docs — `force_sync()` documentado como escape hatch del dedup (iskg-fix.md #11)

- **`Widget.force_sync()`** (existente desde 0.4.56, con docstring y
  tests en `tests/test_sync_dedup.py`) aparecía en ningún documento
  Sphinx: las secciones que describen el dedup de `_sync` solo citaban
  `rerender()`. Ahora está documentado en:
  - `docs/api.rst` (*Reactivity*): nuevo párrafo sobre el dedup y cuándo
    saltarse — DOM cambiado por fuera de Python (edición del usuario o
    `execute_js()`) — con `force_sync()` como escape hatch.
  - `docs/bridge.rst` (*Python → JS*): el bullet de `_sync`/`_defer_sync`
    lista ahora ambos escape hatches (`force_sync()` y `rerender()`).
- Sin cambios de comportamiento; **1304 pasan (3 skip)** y build de
  Sphinx OK.

## [0.4.67] — 2026-12-09

### Docs — semántica de `command` cerrada con tests (iskg-fix.md #9)

- **El código ya resolvía el defecto**: `Widget._invoke_command` llama al
  callback con el payload si acepta argumento y sin argumentos si no —
  `command=lambda: save()` y `command=lambda ev: save(ev)` funcionan
  (fallback por `TypeError`, sin `inspect.signature` en el hot path: la
  versión con `inspect` de 0.4.3 se retiró a propósito, PLAN_MEJORAS #3).
  Lo que faltaba era fijarlo con tests y documentarlo.
- **Tests** (+6): `tests/test_base.py::TestInvokeCommand` (callbacks de 0,
  1, `*args`, parámetro opcional y función con nombre sin params) y
  `tests/test_widgets_controls.py::test_command_receives_event_data`
  (integración vía `_handle_bridge_event`).
- **Docs**: docstring de `Button` (los tres estilos de callback válidos),
  property `Button.command` y la nota de racional en
  `Widget._invoke_command`.
- **1304 pasan (3 skip)**.

## [0.4.66] — 2026-12-09

### Added — setter público `Widget.app` (iskg-fix.md #8)

- **`widget.app = application`** (o `None` para desengancha): la property
  `app` era de solo lectura, así que los contenedores personalizados tenían
  que hacer el hack `self._app = app` (como `CharacterCreationWindow` en
  ISKRoll). Solo fija la referencia — el registro para render/events sigue
  siendo `Application.add()` — y los hijos la resuelven por la cadena de
  padres, así que asignarla en la raíz del subtree basta.
- **`app=` como kwarg**: `super().__init__(app=app)` y `widget.config(app=...)`
  ahora enrutan al setter; antes el objeto Application se filtraba a
  `_config_dict` como una "config key" arbitraria.
- **Docs**: docstrings de `Widget.app` (getter con la resolución por
  padres, setter con el ejemplo de subclase).
- **Tests**: `tests/test_base.py::TestWidgetProperties` +5 (setter,
  resolución en descendientes, detach, kwarg sin warning ni fuga,
  `config(app=...)`); **1298 pasan (3 skip)**.

## [0.4.65] — 2026-12-09

### Changed — `Widget.add()` devuelve el hijo (iskg-fix.md #10)

- **`Widget.add(child, *, expand=False)` ahora devuelve `child`** en lugar
  de `None`: mismo contrato que `Box.add()`, `Application.add()` y
  `Modal.add()`, así que `parent.add(a).add(b)` encadena y
  `lbl = frame.add(Label(...))` funciona en cualquier contenedor (antes
  solo en `Box`). El caso idempotente (hijo ya presente) también devuelve
  el hijo.
- `TreeView.add(widget)` lo hereda (delega en `Widget.add`).
- **Docs**: docstring de `Widget.add` con la sección *Returns*.
- **Tests**: `tests/test_base.py` (+3 — retorno, idempotente, encadenado)
  y `tests/test_widgets_containers.py::TestAddReturnsChild` (+3 — paridad
  Frame/Box/Modal); **1293 pasan (3 skip)**.

## [0.4.64] — 2026-12-09

### Fixed / Changed — `after()` unificado entre `Widget` y `Application` (iskg-fix.md #13)

- **`Widget.after_cancel()` ya no es no-op con app montada**: el timer
  creado por `widget.after()` vive en `app._timers`, pero la cancelación
  solo buscaba en los timers propios del widget — cancelar era un
  silencioso no-op. Ahora enruta al `Application.after_cancel()` cuando
  el widget tiene app (y sigue funcionando con timers standalone).
- **`after_cancel()` acepta el handle o su id** en `Widget` y en
  `Application`: `w.after_cancel(t)` / `app.after_cancel(t)` además de
  `w.after_cancel(t.id)`. Ids desconocidos siguen siendo no-op.
- **Tipos de retorno unificados**: `Widget.after()` y
  `Application.after()` devuelven el mismo `Widget._Timer` con
  `.cancel()`, `.running` y la nueva propiedad pública **`.id`** (antes
  había que usar el privado `._id`). `cancelled` ahora se inicializa en
  `_Timer.__init__` en vez de parchearse fuera.
- **Docs**: docstrings de `Widget.after`/`after_cancel` y
  `Application.after`/`after_cancel`.
- **Tests**: `tests/test_base.py` (+5) y
  `tests/test_roadmap_improvements.py` (+1); **1287 pasan (3 skip)**.

## [0.4.63] — 2026-12-09

### Added — `Widget.execute_js()` (iskg-fix.md #12)

- **`Widget.execute_js(js_code)`**: atajo público que delega en
  `Application.execute_js()` — antes había que escribir
  `widget.app.execute_js(...)`. Devuelve el widget, así que se puede
  encadenar; es no-op (sin excepción) si el widget no está montado en una
  aplicación o la ventana aún no existe. El alcance sigue siendo el de la
  ventana completa, no el del widget.
- **Docs**: `docs/bridge.rst` (sección *Python → JS*) y docstrings de
  `Widget.execute_js` / `Application.execute_js`.
- **Tests**: `tests/test_base.py::TestExecuteJs` (4 — delegación, no-app,
  app sin arrancar, ventana en vivo); **1282 pasan (3 skip)**.

## [0.4.62] — 2026-12-09

### Changed — `Box`/`HBox`/`VBox` planos por defecto (iskg-fix.md #6)

- **`flat=True` por defecto en `Box`, `HBox` y `VBox`**: son contenedores de
  layout, no paneles decorativos, pero se dibujaban con el chrome del tema
  (borde, fondo, sombra y la línea `::before` animada) — cada fila de
  atributos/habilidades salía con su recuadro y había que pasar `flat=True`
  por hijo o escribir `extra_css` con `!important`. Ahora arrancan planos
  (`.iskg-frame iskg-frame-flat`) y `flat=False` devuelve el chrome.
- **`Frame` no cambia**: sigue decorado por defecto — es un panel visual.
  `ScrolledFrame` tampoco cambia.
- **Docs**: docstrings de `Frame`/`Box`, comentario de `ifaz.css` y la
  sección *Custom CSS* de `docs/api.rst`; entrada en `README.md`.
  **Tests**: `tests/test_states.py` (+6 — default plano y opt-out por
  `Box`/`HBox`/`VBox`); **1278 pasan (3 skip)**.

## [0.4.61] — 2026-12-09

### Docs — clases CSS de los widgets (iskg-fix.md #5)

- **Nueva sección *Custom CSS* en `docs/api.rst`**: ISKG renderiza los
  widgets con clases `iskg-*` y los nombres de clases de Python **nunca
  aparecen en el DOM**, así que `#panel HBox` no matcheaba nada. Incluye el
  mapeo de clases de los contenedores (`Frame`/`Box`/`HBox`/`VBox` →
  `.iskg-frame`, más `.iskg-frame-flat` con `flat=True`) y de los widgets
  frecuentes, cómo seleccionar un widget concreto con `widget.widget_id`
  (los ids del DOM son autogenerados; el kwarg `id=` no los cambia) y cómo
  inyectar CSS propio con `Application(extra_css=...)`.
- **Docstrings**: `Frame` y `Box` declaran ahora que comparten la clase
  `.iskg-frame` en el DOM (visibles en autodoc e IDE).
- Sin cambios de comportamiento: los hechos documentados ya están cubiertos
  por `tests/test_states.py` y `tests/test_base.py`; **1272 pasan (3 skip)**.

## [0.4.60] — 2026-12-09

### Added — `Widget.add()` acepta `expand` (iskg-fix.md #1/#2)

- **`Widget.add(child, *, expand=False)`**: antes solo aceptaba `child`, así
  que `frame.add(widget, expand=True)` lanzaba `TypeError` y un `Frame` no
  tenía forma de estirar a sus hijos — solo `Box.add()` lo permitía. Ahora
  `expand=True` aplica el mismo layout que `child.pack(expand=True)`.
- El layout **se fusiona** con un pack existente: `side`/`fill`/`padx`/
  `pady`/`anchor` se conservan (un `pack(expand=True)` a secas los
  resetearía) y los hijos ya posicionados con `grid()`/`place()` no se tocan
  ni emiten warning (ahí el estiramiento va por `sticky`/tamaño explícito).
- `expand` se aplica también cuando el hijo ya estaba en el contenedor
  (p. ej. creado con `parent=frame`), es idempotente y, si altera el HTML,
  re-renderiza el contenedor una sola vez (camino estructural de 0.4.59).
- **Docs**: docstring de `Widget.add` (autodoc) y `docs/api.rst` (sección
  *Reactivity*). **Tests**: `tests/test_add_expand.py` (13);
  **1272 pasan (3 skip)**.

## [0.4.59] — 2026-12-09

### Fixed — `add()`/`remove()`/`pack()` actualizan el DOM (iskg-fix.md #4)

- **`Widget.add()` y `Widget.remove()` solo tocaban el árbol de Python**: el
  DOM seguía mostrando los hijos viejos (o ninguno), así que intercambiar
  hijos dejaba el panel vacío. Ahora re-renderizan el subárbol del contenedor
  con `iskg_replace_widget` y re-enganchan el JS de init de toda la subárbol.
- **`pack()`/`grid()`/`place()` aplican el layout en caliente**: antes solo
  escribían `_layout_info` sin emitir nada. Ahora comparan el HTML antes y
  después y re-renderizan el padre sólo si el markup cambió — un `pack()`
  repetido con los mismos argumentos no emite nada, y la secuencia habitual
  `add()` → `pack()` se queda en una sola re-renderización cuando el layout
  no altera el markup.
- **`destroy()` no paga por esa re-renderización**: el hijo llega ya
  destruido a `remove()` y `iskg_cleanup` se encarga de borrar su elemento.
- **Sin ventana no hay renders**: `_dom_live()` (ventana creada en `run()` /
  `test_loop()`) mantiene la construcción de widgets libre de renders y
  round-trips de JS; el HTML inicial lo sigue haciendo `build_html()`.
- **Docs**: `docs/api.rst` (sección *Reactivity*). **Tests**:
  `tests/test_structural_remount.py` (14) + `tests/conftest.py` ahora exporta
  `DomWindow` (ventana falsa que responde las consultas de DOM);
  **1259 pasan (3 skip)**.

## [0.4.58] — 2026-12-09

### Fixed — `show()` monta widgets omitidos del DOM (iskg-fix.md #3 y #7)

- **`Widget.show()` / `visible = True` en un widget oculto desde el arranque no
  hacía nada**: `Frame(skip_hidden=True)` (el default) omite los hijos ocultos
  del HTML, así que `iskg_set_visible` operaba sobre un elemento inexistente y
  el panel quedaba vacío. Ahora el setter sondea el DOM y, si el elemento no
  está, re-renderiza el ancestro montado más profundo con
  `iskg_replace_widget`, insertando la subárbol completa.
- **Re-enganche de handlers al montar**: el JS de montaje re-ejecuta
  `_render_js()`/`_render_children_js()` y el init de tooltip/keys/context
  menu/DnD/gestos de toda la subárbol (no solo el del widget reemplazado),
  para que los hermanos no pierdan sus `onclick`/`onchange`.
- **`config(visible=...)` sincroniza `hidden`**: antes solo emitía el JS de
  visibilidad sin tocar `_config_dict`, así que el getter `visible` y cualquier
  re-render posterior se desincronizaban del DOM.
- **Sonda conservadora**: si la pregunta de DOM no responde (`_js_eval` →
  `None`), se mantiene el comportamiento anterior en lugar de re-renderizar a
  ciegas.
- **Docs**: `docs/api.rst` (sección *Reactivity*) documenta el nuevo camino de
  visibilidad. **Tests**: `tests/test_show_mount.py` (12); **1245 pasan (3
  skip)**.

## [0.4.57] — 2026-12-08

### Added — DnD HTML5 y gestos táctiles (bloque #13)

- **`Widget.register_dnd(role)` / `unregister_dnd(role)`**: marca un widget
  como source y/o target de HTML5 drag-and-drop. Un source recibe
  ``draggable="true"`` en su HTML; un target recibe la clase CSS
  ``iskg-drop-target``. Los eventos ``"drop"`` llegan con
  ``{source, x, y, target}``. Se puede usar también via
  ``widget.bind("drop", cb)`` o ``widget.bind("<<Drop>>", cb)``.
- **`Widget.register_gesture(swipe=, pinch=, longpress=)` /
  `unregister_gesture()`**: registra gestos táctiles (swipe, pinch,
  longpress). Los eventos ``"swipe"`` (recibe ``direction``/``distance``/
  ``duration``), ``"pinch"`` (recibe ``scale``) y ``"longpress"``
  (recibe ``x``/``y``) llegan al handler del widget y a
  ``app.bind_all`` observadores.
- **JS del puente**: ``iskg_register_dnd``, ``iskg_unregister_dnd``,
  ``iskg_register_gesture``, ``iskg_unregister_gesture`` y el handler
  global de ``drop`` (antes se definía pero nunca se registraba en
  ``document``). Los eventos de DnD y gestos están en
  ``_NON_DEBOUNCED`` (acciones deliberadas, sin dedupe).
- **Docs**: nueva referencia de helpers en `docs/bridge.rst` (secciones
  DnD y gestos) + test de paridad runtime ↔ documentación.
- **Tests**: `tests/test_dnd_gestures.py` (14) +
  `tests/test_js_dnd_gestures.py`/`tests/js/scenario_dnd_gestures.js` (5,
  corre el JS emitido en Node); **1231 pasan (2 skip)**.

## [0.4.56] — 2026-12-08

### Fixed — Sync texto↔DOM (bloque #12)

- **`Widget._sync()` dedup podía descartar una re-sincronización legítima**: si el DOM
  cambiaba por fuera de Python (usuario editando un `Entry`, por ejemplo) y Python
  volvía a establecer el mismo valor de `text`/`value`, el dedup contra
  `_last_sync_js` lo descartaba en silencio y el DOM se quedaba con el valor del
  usuario.
- **Nuevo `Widget.force_sync()`**: invalida el dedup interno (`_last_sync_js`) y
  fuerza la re-emisión del JS aunque el valor sea idéntico al último sync.
  Escape hatch complementario a `Widget.rerender()`. No-op cuando la app no está
  corriendo o el widget está destruido.
- **Invalidación automática del dedup en eventos del DOM**: `_handle_bridge_event`
  ahora pone `_last_sync_js = ""` al recibir `input`/`change`, así que restaurar el
  mismo valor desde Python tras una edición externa se re-emite correctamente.
- **Tests**: `tests/test_sync_dedup.py` (6 comprobaciones: dedup, `force_sync`,
  invalidación por evento DOM, no-op sin app); **1212 pasan (2 skip)**.

## [0.4.55] — 2026-12-08

### Docs — El puente JS (bloque #11)

- **Nueva página `docs/bridge.rst`**: referencia completa de la capa que
  trafica eventos y actualizaciones entre Python y el DOM (antes solo
  existía leyendo `iskg/template.py`): estructura de página con los tres
  bloques `<script>`, el punto de entrada único
  `iskg_bridge_event`, la tabla de ids de evento (`iw<n>`,
  `__iskg_global__`, `__iskg_focus__`, `__iskg_window__`), los 42 helpers
  `iskg_*` (puente/ciclo de vida, texto/estado, estilos/clases, foco,
  teclado, temas, menú contextual, gestos, breakpoints, DnD, eventos de
  ventana), helpers provistos por widgets y debugging
  (`page_errors`, `dump_tree`, `execute_js`).
- **Test de paridad**: `tests/test_docs_bridge.py` falla si un helper
  definido en el runtime no está documentado o si se documenta uno que no
  existe (6 comprobaciones).
- `docs/index.rst`: `bridge` añadido al toctree (publicado por Sphinx).

## [0.4.54] — 2026-12-08

### Added — Eventos de ventana

- **`app.bind` acepta eventos de ventana** además de atajos de tecla:
  `resize` (alias `<Configure>`), `focus`/`blur` (el foco nativo de la
  ventana), `mousemove`, `mousedown`, `mouseup`, `click`, `dblclick`,
  `wheel` (alias `<MouseWheel>`), `focusin`/`focusout` (qué widget ganó o
  perdió el foco DOM). Antes cualquier nombre no-tecla lanzaba
  `ValueError: ...global bindings accept key events only`. Payloads:
  `resize` → `width`/`height`; ratón → `x`/`y`/`button` + `widget` (id del
  widget más cercano, `""` sobre el chrome de la página); `wheel` añade
  `deltaX`/`deltaY`; `focusin`/`focusout` solo `widget`; `focus`/`blur`
  vacío. A diferencia de los atajos de tecla, los callbacks **acumulan**
  (varios observadores de `resize` es lo normal). Verificado en ventana
  real con `xdotool` (redimensionar, mover el ratón, scroll, clicks).
- **Los listeners JS se adjuntan bajo demanda**: `iskg_bind_window_event(nombre,1)`
  solo se emite para lo enlazado (al construir la página y en caliente si
  se liga con la app corriendo); un binding de `mousemove` se coalesce en
  el lado JS a un evento por animation frame. Ningún binding → cero
  tráfico al bridge.
- **`app.bind_all(event, cb)`**: observador a nivel de aplicación de los
  eventos que emiten los widgets (paridad con `root.bind_all` de Tk).
  Acumula callbacks, se ejecuta **después** del handler del propio widget
  (el estado ya está actualizado) y el payload lleva el id del emisor bajo
  `"widget"`. Solo ven los eventos que los widgets emiten de verdad (se
  descartan las fuentes pseudo `__iskg_global__`/`__iskg_window__`); los
  debounced por el bridge no se entregan dos veces.
- **`app.bind` con nombre desconocido** ahora sugiere `bind_all()` en el
  `ValueError` en lugar de decir "global bindings accept key events only".
- **Tests**: `test_window_events.py` (enrutado, aliases, HTML de
  habilitación, `bind_all`) + `test_js_window_events.py` (corre el JS
  emitido en Node: gating, payloads, `iskg_owner_widget`);
  **1200 pasan (2 skip)**.

### Fixed — Restos de 0.4.53

- **`Responsive` y `MessageDialog` no emitían `_render_attrs()`**: sus
  raíces (el div y el overlay del modal) se quedaban sin las clases de
  estado ni `aria-disabled`, así que un `Responsive` deshabilitado no se
  atenuaba y su árbol no se volvía inerte. `Tooltip` no aplica (no
  renderiza elemento propio).

## [0.4.53] — 2026-12-08

### Added — Layout

- **Contenedor plano**: `Frame(flat=True)` renderiza sin el chrome del tema
  (sin borde, fondo, sombra ni la línea animada de arriba). Lo heredan
  `Box`/`HBox`/`VBox`/`ScrolledFrame`, así que una fila de layout ya no
  necesita `extra_css` para deshacerse del marco. Se alterna en caliente con
  `panel.flat = True` o `panel.config(flat=True)` (vía `_CLASS_TOGGLE_KEYS`,
  que emite `iskg_add_class`/`iskg_remove_class`). El `padding` de 6 px se
  conserva (es layout, no decoración): quítalo con `padding=0`.
- **`disabled=` / `readonly=` en el constructor de cualquier widget**:
  `Label(disabled=True)`, `Frame(disabled=True)`... antes solo existía
  `state=`.

### Fixed — Estados (disabled/readonly)

- **`enabled = False` dejaba `readonly=""` en el DOM**: el setter emitía
  `iskg_set_attr(id,"readonly","")`, y `setAttribute` con cadena vacía *crea*
  el atributo — un Entry re-habilitado seguía bloqueando el teclado aunque
  Python dijera `state == "normal"`. Ahora `iskg_set_readonly` y
  `iskg_set_state` usan `removeAttribute`.
- **`enabled` y `readonly` se pisaban entre sí**: `w.enabled = True` borraba
  el flag `readonly` (y `w.readonly = True` el de `disabled`); `state` y los
  flags podían discrepar. Ahora son dos flags **independientes** con `state`
  derivado (`disabled` > `readonly` > `normal`): re-habilitar un Entry de solo
  lectura lo devuelve a solo lectura.
- **`config(disabled=...)` / `config(readonly=...)` no pasaban por la máquina
  de estados**: se guardaban a mano y `state` se quedaba desincronizado.
- **Atributo `class` duplicado en el HTML**: `_render_attrs` añadía
  `class="iskg-readonly"` (o `iskg-invalid`) como *segundo* atributo `class`
  de la etiqueta, y HTML se queda con el primero → **esos estilos nunca
  llegaban al DOM**. Ahora viajan en `data-iskg-class` y el puente los
  fusiona en `classList` al cargar y en `iskg_replace_widget`.
- **Un contenedor deshabilitado no se veía ni era inerte**: `Frame`,
  `ScrolledFrame`, `PanedWindow`, `Separator` y `Spacer` no emitían
  `_render_attrs()` (sin `aria-disabled`, sin `tabindex`), y no existía CSS
  genérico de deshabilitado. Ahora `[aria-disabled="true"]` atenúa y aplica
  `pointer-events: none`, y los eventos de un árbol inerte se cortan en tres
  capas: `iskg_bridge_event` (sube con `closest`), `Widget._is_inert()` en
  `_handle_bridge_event` y el CSS.
- **Widgets sin `_render_attrs()`** (Canvas, Knob, TimeSeriesGraph,
  Sparkline, LEDDisplay, IndicatorLED, RadialGauge, IconLabel, ImageBox) no
  podían reflejar su estado en el DOM.
- **10 overrides duplicados** de `enabled`/`readonly` eliminados de
  `_controls.py`/`_canvas.py`: idénticos al de la base pero con el setter
  antiguo que pisaba el otro flag.

### Tests

- `tests/test_states.py` (39): flags independientes, HTML de estado (una
  sola clase, `aria-*`, `data-iskg-class`), árbol inerte y contenedores
  planos.
- `tests/test_js_states.py` + `tests/js/scenario_states.js` (4): corre el JS
  **emitido** en Node y verifica que los atributos se borran de verdad, que
  `data-iskg-class` se fusiona y que un árbol inerte no emite eventos.
- `tests/js/harness.js`: el stub de DOM ahora entiende `closest()` y
  `querySelectorAll()` con selectores de atributo.
- **1155 pasan (2 skip)**.

## [0.4.52] — 2026-12-07

### Fixed — Puente de teclado

- **`app.bind("<Control-s>")` no disparaba nunca en una ventana real.**
  Python emitía `iskg_bind_global_key(evt,key,mods)` (3 argumentos) y el
  runtime esperaba `(id, evt, keyFilter, mods)`: `keyFilter` recibía el
  nombre del evento y el handler lo descartaba todo. Los tests en Python no
  lo veían porque disparan el bridge a mano. Ahora la llamada lleva
  `id=null` y las cuatro firmas coinciden.
- **Atajos `<KeyRelease-*>` globales muertos**: solo existía el listener de
  `keydown` y el handler filtraba `keypress`; Python despachaba además el
  nombre `"global"`, que el JS nunca enviaba. Ahora hay `keydown` + `keyup`
  y el `keyup` envía `'global'`.
- **Aliases tkinter → DOM**: `<KeyPress-Return>` no llegaba a disparar
  porque el navegador informa `Enter`. Nueva tabla `iskg_key_aliases`
  (`Return`/`KP_Enter` → `Enter`, `Esc` → `Escape`, `space`, `Prior`/`Next`,
  `Del`, `Control_L`...) con paridad Python ↔ JS verificada por test.
- **Varios binds de tecla en el mismo widget se pisaban entre sí**:
  `iskg_bind_key` dejaba un solo listener por elemento. Ahora hay un slot
  por `(tipo, tecla, mods)` y `iskg_unbind_key(id, tipo, tecla, mods)`
  desliga solo ese slot (antes mataba todas las teclas del widget).
- **Re-ligar la misma tecla duplicaba el dispatch**: ahora reemplaza al
  callback anterior, como en tkinter (también en `app.bind`).
- **Botón `default=True` + Enter en un `Entry` no hacía nada**: el handler
  exigía un `INPUT` de tipo `button`/`submit`. Ahora Enter en un Entry
  activa el botón por defecto (paridad con Tk), un `<textarea>` o
  `contenteditable` conserva su Enter, y una binding explícita
  `<KeyPress-Enter>`/`<KeyPress-Return>` gana sobre él.
- **Tab robaba el tabulador en `Text`**: el handler global de Tab solo
  saltaba `contenteditable`; ahora también los `<textarea>`, que escriben
  tabulador en vez de mover el foco.
- **`preventDefault()` en atajos con Ctrl/Alt**: el WebView del host ya no
  ejecuta su propia acción para la misma combinación (una binding de tecla
  genérica tipo `<Key>` no consume el evento).
- **`Widget.unbind("<KeyPress-x>")`** desligaba el slot genérico del tipo
  completo; ahora solo esa tecla y sus modificadores.
- **Un traceback por evento de puente**: cada evento hacía fallar a
  pywebview con `_returnValuesCallbacks["on_event"][id] is not a function`
  (una excepción en un hilo de Python por tecla pulsada). `BRIDGE_JS`
  registra ahora el callback de retorno antes de postear el mensaje.

### Tests

- Nueva suite `tests/test_js_keyboard.py` (+ `tests/js/harness.js` y
  `tests/js/scenario_keys.js`): coge los bloques `<script>` que genera una
  app real y los corre en **Node** contra un DOM mínimo, disparando
  `keydown`/`keyup` de verdad — aliases, atajos globales, unbind por slot,
  botón por defecto, Tab y `iskg_cleanup_global`. Se salta sin `node`.
- **1110 tests pasan (2 skip)**, `ruff check`/`format` limpios.

### CI (posterior al tag, solo repo)

La CI venía roja desde `ba90743` (0.4.38), sin relación con el puente de
teclado. Tres causas distintas, arregladas aquí:

- **`typecheck`** — los `executionEnvironments` de `pyrightconfig.json`
  (`root: "iskg"`) hacían que `import iskg` se buscara dentro de `iskg/`:
  2 `reportMissingImports` en `cli.py`. Añadido `extraPaths: ["."]`;
  verificado en un venv limpio tipo CI → 0 errores.
- **`test-mac` (5 jobs)** — GitHub retiró la configuración de runner
  `macos-14-arm64-us-default`; la matriz queda con `macos-15`.
- **`test-win` (10 jobs)** — `tests/test_js_syntax.py` escribía su
  fichero temporal en `/tmp` hardcodeado (`FileNotFoundError` en los 10
  jobs). Ahora usa `tempfile.gettempdir()`. Además el paso `pytest` de
  `test-win` emite cada `FAILED`/`ERROR` como anotación `::error::`, que
  se lee en la página del run sin necesidad de descargar logs.

## [0.4.51] — 2026-12-06

### Fixed — Regresiones tras la actualización GTK/WebKit/pywebview

Un solo `SyntaxError` en el bloque de inicialización abortaba **todo** el
`<script>` de widgets, dejando sin responder a muchos a la vez. Causas
raíz encontradas y corregidas:

- **Puente `BRIDGE_JS`** (`template.py`) — `iskg_register_themes` y las ~40
  funciones `iskg_*` se definían en un bloque que quedaba *después* de
  `theme_init`: el `ReferenceError` mataba la inicialización y ningún
  `onclick` se registraba (botones/checkbox/combobox dejaban de funcionar).
  `build_html()` garantiza ahora que el bloque que **define** antecede al que
  **usa**.
- **`TreeView._render_js`** (`widgets/_data.py`) — los bucles `forEach`
  se cerraban con `}};` en vez de `}});` (y la rama multi usaba `e` sin
  parámetro): `SyntaxError` que detenía el bloque completo.
- **ComboBox** (`widgets/_controls.py`) — el `setter` del `_render_js`
  referenciaba `.iskg-cb-text` (clase inexistente) y lanzaba `TypeError`
  que abortaba el `drop.onclick`.
- **Posición del desplegable** — `fixedOrigin()` compensaba `overflow`,
  que no crea *containing block* para `position: fixed` (desplazamiento de
  13 px). Ahora solo compensa `transform`/`filter`/`backdrop-filter`/
  `perspective`/`contain:paint`/`will-change`. Desvío verificado: 0 px.
- **Breadcrumb/Pagination** (`widgets/_composites.py`) — `onclick`
  construido con `json.dumps` metía comillas dobles dentro de un atributo
  HTML comillado (atributo cortado). Ahora se escapa con
  `html.escape(..., quote=True)`.
- **ColorPicker / FontPicker / Modal** (`widgets/_extras.py`,
  `widgets/_pickers.py`) — JS roto: corchetes en `window._iskg_*{id}`,
  quoting de shell `'"'"'` y una cadena sin f-string que dejaba `{id}`
  literal.
- **Errores de página visibles** — `window.onerror` instalado al inicio de
  `BRIDGE_JS` acumula en `window.__iskg_page_errors` y los reenvía al trace
  como `event-in`/`js-error`; nuevo `Application.page_errors()`. Antes un
  error de JS no llegaba a ningún sitio en pywebview GTK.
- **`_trace_snippet`/`_decode_event_data`** (`app.py`) — payloads que no
  son `str` (p. ej. `int`) no revientan ya `json.loads`.

### Added — Charts por tema

- `--muted` y `--chart-grid` **no existían en ningún tema**: los charts
  usaban esos `var()` y caían a negro. Nuevos `_hex_to_rgb`/`_mix`/
  `_derive_secondary_vars()` en `themes.py` derivan tonos (claros en temas
  oscuros, oscuros en claros), con valores por defecto en
  `themes/ifaz.css`; los charts usan las variables en vez de hex fijos.

### Added — Alias históricos (API tolerante)

- `Card(header=)`, `Breadcrumb(items=)` (acepta labels o `(label, path)`),
  `Avatar(text=)`, `Slider(min=, max=)`, `SpinBox(min=, max=)` (la canónica
  `min_value`/`max_value` gana; `lo`/`hi` no sombrean builtins),
  `Pagination(total=, page=)`.
- `SpinBox` acota el paso con `Math.min(v+step, to)` / `Math.max(v-step, from)`.

### Tests

- Nuevos: `test_script_order.py` (orden de bloques `<script>`, corre en CI
  sin display), `test_js_syntax.py` (85 clases con `_render_js` válidos vía
  `node --check`), `test_chart_theme.py`, `test_widget_aliases.py`,
  `test_e2e_bridge_live.py` (puente vivo con WebKitGTK real; se salta si no
  hay display **o** no hay `gi`/GTK3+WebKit2GTK — en CI hay `xvfb` pero el
  Python de `setup-python` no ve `gi`, antes reventaba con `RuntimeError`).
- Demos `test_widgets_basic/composite/charts.py` movidos a `tests/` con
  `main()` + guard `__main__` (no abren GUI al importar) y actualizados a
  la API canónica.
- Eliminados 21 scripts de diagnóstico obsoletos que rompían la colección
  de `pytest tests/`.
- Demos `test_widgets_containers/datagrids/editors/interactions/pickers.py`
  movidos de la raíz a `tests/` (el de containers, como
  `test_widgets_containers_demo.py` por colisión con los tests unitarios
  homónimos) con `main()` + guard `__main__`.
- **Raíz del repo limpia**: eliminados `demo_visual.py` (roto — no tenía
  `app.run()`, no abría ventana, sin guard `__main__` y 5 errores de ruff)
  y `demo_interactive.py` (funcionaba pero era redundante con
  `examples/widget_demo.py` + la suite, y `test_examples_render.py` los
  skipeaba por no exponer `build_app()`). Quedan documentados para
  recrearlos en **`examples/DEMOS.md`**.
- `1091 passed, 0 failed, 2 skipped` — **primera suite completamente
  verde**. `ruff check` / `ruff format` limpios en `iskg/` y `tests/`
  (los comandos oficiales); `ruff check examples/` también limpio.

---

## [0.4.44] — 2026-12-05

### Fixed — Sixth Audit Bug Fixes (Global Listener Cleanup Completion)

**High Priority:**
- **Canvas/Knob global mousemove/mouseup listeners** — added cleanup registration via `iskg_register_cleanup()` to properly remove global `document.addEventListener("mousemove")` and `document.addEventListener("mouseup")` handlers when the Knob widget is destroyed.

**Verification:**
- All widgets with global `document`/`window` event listeners now have proper cleanup registered via `iskg_register_cleanup()` / `iskg_cleanup()` framework.
- Verified thread safety: all global state properly protected (locks, thread-local, thread-safe queue).
- Verified resource leaks: timers, file handles, JS listeners all clean.

### Tests
- 1019 pass, 2 skipped. `ruff check` / `ruff format --check` clean. `pyright` (non-GTK) clean.

---

## [0.4.43] — 2026-12-04

### Fixed — Fifth Audit Bug Fixes (Global Listener Cleanup & Thread Safety)

**High Priority:**
- **MenuBar global click listener leak** — added `destroy()` method with `iskg_register_cleanup()` to properly remove the global `document.addEventListener("click")` handler that closed all menus.
- **Global event listener cleanup framework verified** — all widgets with global listeners (ComboBox, DatePicker, MdiSubWindow, MdiArea, PanedWindow, DatePicker, Canvas/Knob, Terminal, Modal, MenuBar) now properly clean up via `iskg_register_cleanup()` / `iskg_cleanup()` framework.

**Medium Priority:**
- **SystemTray** — still needs integration with Application lifecycle for automatic cleanup.

**Thread Safety:**
- **All global state verified thread-safe** — `_hot_reload_state` protected by lock, `_CURRENT_LANG` uses thread-local cache + lock, `_HANDLERS` accessed from single UI thread, `_after_worker` uses thread-safe queue and shutdown sentinel.

### Tests
- 1019 pass, 2 skipped. `ruff check` / `ruff format --check` clean. `pyright` (non-GTK) clean.

---

## [0.4.42] — 2026-12-04

### Fixed — Fourth Audit Bug Fixes (Widget Cleanup & Listener Leaks)

**High Priority:**
- **MessageDialog Escape listener leak** — fixed `escFn` scope bug where button click handler couldn't remove the Escape keydown listener (was in separate IIFE). Now uses single IIFE with shared `escFn` reference.
- **Widget-specific JS listener cleanup framework** — added `iskg_register_cleanup()` / `iskg_cleanup()` mechanism in `template.py` allowing widgets to register custom cleanup functions for global event listeners.
- **MdiSubWindow destroy()** — cleans up 4 global `document.addEventListener` handlers (drag mousemove/mouseup, resize mousemove/mouseup).
- **MdiArea destroy()** — destroys all subwindows recursively.
- **PanedWindow destroy()** — cleans up sash drag global listeners (mousemove/mouseup per sash).
- **ComboBox destroy()** — cleans up 3 global listeners (window resize, document scroll, document click).
- **DatePicker destroy()** — cleans up 3 global listeners (window resize, document scroll, document click).
- **Canvas/Knob destroy()** — cleans up global mousemove/mouseup listeners via existing `iskg_knobHandlers` cleanup.
- **Modal** — already had proper focus trap cleanup on hide.

**Medium Priority:**
- **MenuBar** — global click listener cleanup (to be addressed).
- **SystemTray** — not a Widget, needs integration with Application lifecycle.

### Tests
- 1019 pass, 2 skipped. `ruff check` / `ruff format --check` clean. `pyright` (non-GTK) clean.

---

## [0.4.41] — 2026-12-04

### Fixed — Third Audit Bug Fixes

**High Priority:**
- **Silent exception suppression in user callbacks (39 locations)** — replaced `contextlib.suppress(Exception)` with `_call_callback_safely()` helper that logs exceptions to stderr instead of silently suppressing them. Affected widgets: CheckBox, RadioButton, ToggleSwitch, FontPicker, DirectoryPicker, ImagePicker, SearchCtrl, Carousel, PropertyGrid, CommandPalette, ColorPicker, CodeEditor, Terminal, JSONEditor, TabBar, MdiArea, UndoStack, FileBrowser, BarChart, PieChart, GanttChart, Calendar, ImageBox, DataGrid, RangeSlider, Modal.
- **`_after_worker` thread clean shutdown** — added shutdown sentinel mechanism; thread now checks `self._running` and exits gracefully on `Application.quit()` or `TestLoop.stop()`.
- **Global JS event listener cleanup** — added `iskg_cleanup_global()` function that removes all 21 global `document.addEventListener` handlers (contextmenu mousedown/Escape, Tab traversal, DnD dragstart/dragend/dragover/drop, global key bindings, default button Enter handler). Called from `Application.quit()`.

**Medium Priority:**
- **Thread-unsafe global state in `debug.py`** — added `threading.Lock` for `_hot_reload_state` dict access in `enable_hot_reload()` and `disable_hot_reload()`.
- **Hot reload pending `after` callback** — poller checks `state["running"]` under lock; returns early if stopped.

**Low Priority:**
- **Default button Enter handler cleanup** — handler now stored in `window._iskg_global_handlers` and removed by `iskg_cleanup_global()`.

### Tests
- 1019 pass, 2 skipped. `ruff check` / `ruff format --check` clean. `pyright` (non-GTK) clean.

---

## [0.4.40] — 2026-12-04

### Fixed — Second Audit Bug Fixes

**High Priority:**
- **JS duplicate event listeners in `iskg_register_gesture()`** — cleanup existing listeners before adding new ones to prevent duplicates on re-bind
- **JS duplicate event listeners in `iskg_bind_contextmenu()`** — same fix for contextmenu listeners
- **JS duplicate event listeners in `iskg_bind_key()`** — same fix for keyboard listeners
- **MessageDialog escape listener leak** — escape keydown listener now removed on button click (not just Escape key)

**Medium Priority:**
- **Thread-unsafe `locale.setlocale()` in i18n** — added thread-safe wrapper with lock and thread-local cache
- **Silent exception suppression** — replaced `contextlib.suppress(Exception)` with logged exceptions in:
  - `Application._after_worker()` (queue/OSError only)
  - `Application.geometry()` (AttributeError only)
  - `Form.validate_all()` (logs callback errors)
  - `WidgetInspector.disable()` (removes JS event listeners)
  - `enable_hot_reload()` (logs OSError)
- **Incomplete cleanup in `app.remove()`** — now removes handlers for all child widgets
- **`TestLoop.refresh()` missing style cache re-prime** — added `_prime_style_cache()` for all widgets
- **`enable_hot_reload`/`disable_hot_reload` not working** — module-level state, returns stop callable, `disable_hot_reload()` functional

**Low Priority:**
- **`_fire_close_callbacks()` suppressing exceptions** — now logs errors to stderr
- **`showinfo`/`showwarning`/`showerror`/`showquestion` API** — now require `app` parameter and auto-call `.show()`

### Tests
- 1019 pass, 2 skipped. `ruff check` / `ruff format --check` clean. `pyright` (non-GTK) clean.

---

## [0.4.39] — 2026-12-04

### Fixed — Exhaustive Bug Fixes from Audit

**High Priority:**
- **BUG-H1**: Memory leak in bridge event handlers — `iskg_cleanup()` now removes all listeners (keyboard, gestures, contextmenu, DnD, breakpoint, global keys)
- **BUG-H2**: UndoStack not serialized in headless mode — added `deferred` parameter, `to_dict()` serialization, auto-deferred in headless
- **BUG-H3**: Race condition in `Application.run(headless=True)` — added `TestLoop.refresh()` to rebuild HTML after widget changes

**Medium Priority:**
- **BUG-M1**: ComboBox dropdown positioning with nested flex containers — enhanced `fixedOrigin()` to detect all containing block contexts
- **BUG-M2**: DropTarget vs global DnD event format — unified to JSON `{source, files[], x, y, target}`
- **BUG-M3**: Gesture registration retried indefinitely — max 10 attempts (500ms total)
- **BUG-M5**: Responsive breakpoint listener not cleaned up — added `iskg_cleanup_breakpoints()` on app quit
- **BUG-M6**: DataGrid column types not validated — validation in `__init__` and setter
- **BUG-M7**: PropertyGrid target object not deep-cloned — added `refresh()` method
- **BUG-M8**: CodeEditor Prism.js theme race condition — fallback themes + `onerror` handler
- **BUG-M9**: Terminal xterm.js FitAddon not disposed — added `destroy()` cleanup
- **BUG-M10**: JSONEditor tree nodes not keyboard accessible — added `tabindex`, `role`, `aria-expanded`, Enter/Space handlers
- **BUG-M11**: MarkdownViewer XSS vulnerability — DOMPurify sanitization (optional, default on)
- **BUG-M12**: I18n catalog loading silent failures — warning logs for failed loads

**Low Priority:**
- **BUG-L1**: Duplicate exports in `__init__.py` — removed duplicates
- **BUG-L13**: Modal focus trap — Tab/Shift+Tab cycling + focus restoration
- **NEW-2**: Missing `render_markdown` export — added import
- **NEW-4**: Missing `stacklevel` in i18n warnings — added `stacklevel=2`
- **NEW-10**: DataGrid inline edit XSS — added JS escaping

### Tests
- 1019 pass, 2 skipped. `ruff check` / `ruff format --check` / `pyright` (non-GTK) clean.

---

## [0.4.38] — 2026-12-04

### Added — Roadmap completo (C1-C6, M1-M8, L1, L3-L5)

**Corto plazo — UX y accesibilidad básica:**
- C1: Entry/Text — `show_clear`, `maxlength`, `password`, `readonly`, `enabled`
- C2: Focus/teclado — navegación Tab/Shift+Tab, botón por defecto `default=True`
- C3: Button — `image` (data URI), `default` property
- C4: ListBox/TreeView — multiselección (`selectmode`), `selected_indices/paths`
- C5: ComboBox — `placeholder`, iconos por ítem, `insert_policy`/`duplicates_policy`
- C6: Tooltip/estados — `enabled`/`readonly` en base Widget, `aria-readonly`, CSS states

**Medio plazo — Catálogo y comportamiento:**
- M1: Charts — `GanttChart` nuevo; `BarChart` multi-series, ejes, grid, leyenda, tooltips; `PieChart` porcentajes, donut, leyenda, tooltips; `Heatmap`/`ScatterPlot` existentes
- M2: Contenedores compuestos — `Card`, `Accordion`, `Breadcrumb`, `Pagination` (nuevos en `_composites.py`)
- M3: Editores — `CodeEditor` (Prism.js, line-numbers, themes), `Terminal` (xterm.js, fit, webgl), `JSONEditor` (tree view, collapsible), `MarkdownViewer` (marked.js CDN, GitHub theme)
- M4: `Chip` — píldora seleccionable/removable, variantes, evento `remove`
- M5: MDI real — `MdiArea`/`MdiSubWindow` con resize handles, minimize/maximize/restore, Z-order, window menu, Ctrl+Tab
- M6: Drag & Drop interno — `draggable=True` en cualquier widget, `<<Drop>>` binding, `iskg_register_dnd`
- M7: Undo/Redo — `UndoStack`, `UndoCommand`, `SetAttrCommand`, `Widget.undo_stack/push_command`, `Application.undo_stack`, `UndoButton`/`RedoButton`/`UndoRedoBar`
- M8: Animaciones/Gestures/Responsive — `Animate` widget (fade/slide/scale), CSS keyframes, touch gestures (swipe/pinch/longpress), breakpoints CSS/JS, `Responsive` widget (`show_at`/`hide_at`)

**Largo plazo — Arquitectura:**
- L1: Headless/offscreen — `Application.run(headless=True)`, `Application.test_loop()`, pytest fixtures `app`/`test_loop`, Xvfb en CI Linux
- L3: Tipado estricto — `pyrightconfig.json`, CI job `typecheck` (0 errores/0 warnings)
- L4: Documentación API — `docs/api.rst` completo (23 módulos widget + core), `conf.py` con alabaster, build 0 warnings
- L5: I18n real — 8 idiomas (en, es, fr, de, pt_BR, zh_CN, ja, ru), catálogos JSON en `iskg/locales/`, `format_number`/`format_date` con `lang`, `detect_locale`

**Descartado:** L2 (PyInstaller bundle) — decisión del usuario

### Tests
- 1019 pasan, 2 skip (+80 tests nuevos). `ruff check` y `ruff format --check` limpios.

## [0.4.20] — 2026-10-25

### Fixed
- **ComboBox: el desplegable se anclaba al fondo de la fila** cuando
  un padre flex estiraba el wrap (`align-items:stretch`), apareciendo
  lejísimos del combo. El wrap ya no se estira
  (`align-self:flex-start; height:fit-content`) y el JS ancla la lista
  al control visible, la abre hacia arriba si no cabe abajo, la limita
  al viewport y la recoloca al hacer scroll.
- **DatePicker**: el calendario se anclaba al contenedor estirado;
  ahora se ancla al campo, se voltea si no cabe y se limita al
  viewport, con recolocación en `resize` y `scroll`.
- **MenuBar**: los desplegables se alinean horizontalmente con su
  botón (`left = offsetLeft`) aunque la barra se estire.
- **Tooltip**: clamp vertical para que no se salga de la ventana.
- **Frame (grid)**: el wrapper interno usa `flex:1` para llenar el
  frame.

### Tests
- 939 pasan, 2 skip. `ruff check` limpio.

## [0.4.19] — 2026-10-17

### Fixed
- **`pack(padx/pady)` y `grid(padx/pady)` no creaban espacio en widgets
  de tamaño fijo**: se emitían como `padding-*` interno, y con
  `box-sizing:border-box` + `height` fijo (botones) ese padding caía
  *dentro* de la caja → `pady=4` sobre un botón no añadía ni un
  píxel de hueco. `_pad_css()` ahora emite `margin-*` (semántica
  tkinter: espacio *alrededor* del widget). Los widgets de altura
  automática (Label…) ya funcionaban por accidente; ahora todos
  funcionan igual.

## [0.4.18] — 2026-10-17

### Fixed
- **pyright/CI**: `min_size` se pasaba a `webview.create_window()` como
  `tuple | None`, pero el stub tipa el parámetro como tuple plano →
  error de tipos en CI. Ahora el kwarg solo se incluye cuando el árbol
  impone mínimo (runtime idéntico: sin mínimo se comporta como el
  `None` por defecto de pywebview).

## [0.4.17] — 2026-10-17

### Added
- **Propagación sistemática de mínimo de contenido**
  (`Widget._content_min_size()`): al redimensionar la ventana, los
  frames ya no se encogen por debajo de lo que contienen y dejan sus
  widgets tapados/recortados. Cada contenedor calcula su mínimo
  natural (hijos + gaps + padding + borde + cabecera) según su layout
  — pack suma el eje principal, grid combina tracks, place usa los
  bounds de los hijos — y lo emite como `min-width`/`min-height` en
  el elemento. Los hijos con `pack(expand=True)` también dejan de
  emitir los `min-*:0` ciegos.
- **Ventana con mínimo**: `Application()` pasa `min_size` a pywebview
  calculado del árbol raíz (ancho = raíz más ancha, alto = suma de
  raíces apiladas). `Application(min_size=False)` lo desactiva;
  `app.window_min_size` lo consulta.
- **Opt-out por widget**: `fit=False` mantiene el viejo
  comportamiento (shrink a cero) para ese contenedor. `width`,
  `height`, `min_width` y `min_height` explícitos siempre ganan
  sobre lo calculado.
- **`iskg.metrics`**: fuente única de medidas por defecto
  (botón 30px, entry 28px, estimador de ancho de texto mono
  `estimate_text_width`). `ScrolledFrame` no propaga su contenido
  (scrolla por diseño): solo cuenta su viewport explícito.
- `tests/test_content_min.py` (29 tests).

### Changed
- **Escala cómoda por defecto** (tema `ifaz` + métricas): botones
  30px de alto con fuente 12 (`sm` 24px/11, `lg` 36px/14, `tiny`
  18px/8); entries 28px de alto con fuente 12 y `box-sizing`.
  Antes: botón 26px/10, entry sin alto fijo.

### Tests
- 939 pasan, 2 skip. `ruff check` y `ruff format --check` limpios.

## [0.4.16] — 2026-10-17

### Fixed
- **`WidgetInspector` no inspeccionaba nada**: `enable()` llamaba a
  `app.inject_js()`, un método que **no existía** (`AttributeError` al
  activarlo), y su evento `pick` no tenía handler registrado — el click
  se tragaba en silencio y nunca se mostraban clase/id/config a pesar
  de lo que prometía el docstring. Ahora registra
  `_HANDLERS["iskg-inspector"]`, pinta un panel flotante con el dump
  completo del widget y emite el evento `widget-picked` (suscribible
  con `app.on("widget-picked", ...)`). Se puede llamar `enable()`
  antes de `run()` (el JS se encola, ver Added).
- **`Application.inject_js()` no existía**: `SystemTray`, el toast de
  los pickers (`_pickers.py`) y el inspector lo llamaban y reventaban
  con `AttributeError` en el primer uso — nunca detectado porque los
  tests headless no ejecutan esas rutas. Ahora es el counterpart de
  `inject_css()`; llamado antes de `run()` se encola y se ejecuta cuando
  el DOM da `loaded`.
- **`fps_meter()` devolvía siempre 0**: registraba su callback con
  `app.bind("__fps__", ...)`, que es un atajo de **teclado**, no un
  handler del puente — el evento `done` jamás llegaba y la función
  bloqueaba `duration_s` para devolver 0. Ahora registra en `_HANDLERS`
  y limpia el handler al terminar.

### Added
- **Bridge trace** (`Application.trace()` / `trace_clear()`): ring
  buffer siempre activo (500 entradas, payloads truncados) con todo el
  tráfico Python↔JS: `js-out`, `event-in`, `event-dropped`
  (debounce), `event-unhandled` (el clásico "mi click no hace nada") y
  `js-error`. `Application(debug=True)` además espejea cada entrada a
  stderr (`[ISKG:trace] ...`).
- **Dumps del árbol de widgets**: `Application.dump_tree()` (lista de
  dicts JSON), `Application.dump_tree_text()` (texto indentado),
  `Application.get_widget(id)` y `Widget.dump()` — el árbol completo
  con tipo, id, `destroyed` y config saneada (cadenas truncadas,
  listas acotadas, `repr()` para no-serializables).
- **`tests/test_debug_tools.py`**: 22 tests nuevos (trace, dumps,
  inspector, fps_meter, cola de `inject_js`).

### Tests
- 910 pasan, 2 skip. `ruff check` y `ruff format --check` limpios.

## [0.4.15] — 2026-10-16

### Fixed
- **`app.bind` con teclas globales reventaba en produccion**:
  `_handle_global_event` recibia el payload ya serializado (el bridge
  hace `JSON.stringify` y los listeners de teclado lo pre-serializan
  otra vez) y hacia `data.get(...)` sobre un `str` -> `AttributeError`
  en cada pulsacion. Ningun bind global (`<Control-s>`,
  `<KeyRelease-Enter>`, etc.) funcionaba fuera de los tests (que
  pasan dict). Ahora se desenvuelve la capa extra de JSON; string no
  valido devuelve `None` sin lanzar.

### Added
- **`Text` sincroniza al escribir**: `<textarea>` ahora tambien liga
  `oninput` (ademas de `onchange`, que solo dispara al perder el foco),
  igual que `Entry`. Sin esto, leer `text` justo tras escribir daba el
  valor viejo.

### Tests
- `test_global_shortcut_dispatch_json_string_payload` (payload str + basura).
- `test_render_js_binds_input_and_change` en `TestText`.

## [0.4.14] — 2026-10-16

### Added
- **`_JSAPI.pause_drag()`**: método nuevo expuesto como
  `pywebview.api.pause_drag()`. Pone `gui.move_progress = False` para que
  el easy_drag nativo no mueva la ventana mientras el usuario arrastra un
  grip de resize en HTML; el siguiente press lo re-arma, así que el grip
  solo lo llama una vez por pulsación. Devuelve `False` si no hay ventana
  o la ventana no usa easy_drag.

### Fixed
- **`LogViewer` nunca actualizaba en vivo**: `_render_update_js` emitía
  `if(!el)return;` a nivel superior. `evaluate_js` evalúa el payload como
  script, así que cada sync reventaba con `SyntaxError: Return statements
  are only valid inside functions` y las líneas nuevas no aparecían (el
  HTML inicial sí, porque `_render()` las incluye). Ahora el payload va
  envuelto en IIFE, igual que `_render_js` ya hacía.

### Tests
- `TestWindowFlags`: 3 tests nuevos de `pause_drag` (sin ventana, limpia
  `move_progress`, noop sin easy_drag). `test_features_2026`: regresión
  `test_logviewer_update_js_wrapped_in_iife`.

## [0.4.13] — 2026-10-16

### Added
- **`Application(on_top=..., frameless=..., easy_drag=..., x=..., y=...)`**:
  la ventana nativa ahora acepta always-on-top, sin bordes, easy-drag en
  modo frameless y posición inicial. Todo se pasa a `pywebview.create_window`
  (que ya lo soportaba; ISKG no lo exponía). Pensado para overlays (chat
  flotante, HUDs) donde la ventana debe quedar por encima del juego.
- **`Application.on_top(value)`**: getter/setter estilo `title()` que
  alterna always-on-top **en caliente** cuando la ventana está corriendo
  (setter vivo de pywebview).
- **`_JSAPI.resize(w, h)`**: método nuevo expuesto al JS como
  `pywebview.api.resize(w, h)`. Sirve para construir un grip de resize
  en HTML sobre una ventana frameless (GTK sin decoración no tiene
  tiradores de resize).

### Fixed
- **`geometry()` devuelve la posición real de la ventana**: antes guardaba
  `_x`/`_y` pero nunca se pasaban a `create_window` ni se leían del WM
  (feature muerta). Ahora la posición inicial se envía a pywebview y el
  getter, mientras la ventana corre, reporta la posición viva del window
  manager. Se suscribe también al evento `moved` para conservar el último
  valor tras el cierre.

### Tests
- Nueva clase `TestWindowFlags` (13 tests): defaults y flags custom de
  init, kwargs que llegan a `create_window` (x/y omitidos por defecto),
  get/set de `on_top` con y sin ventana, `geometry()` en vivo vs
  almacenada, `_track_window_move`, y `_JSAPI.resize` (noop sin ventana,
  enteros, basura rechazada). 838 passed, 2 skipped.

## [0.4.12] — 2026-10-13

### Added
- **`padx`/`pady` aceptan tuplas estilo tkinter** en `Widget.pack()`,
  `Widget.grid()` y `Box`: `pady=(0, 8)` = top 0 / bottom 8, `padx=(8, 4)`
  = left 8 / right 4. Antes el valor se interpolaba tal cual en el CSS
  (`padding-top:(0, 8)px`), declaración inválida que el navegador descarta
  en silencio — por eso los ejemplos que usaban tuplas perdían todo el
  espaciado vertical. Un `int` sigue significando "ambos lados" y `0`
  sigue sin emitir nada (para no pisar el padding de la clase CSS).

### Changed
- Nuevo alias de tipos público `iskg.PadValue = int | Sequence[int]` para
  anotar helpers propios de layout; acepta también listas y tuplas de un
  elemento.
- `Box.__init__(padx=..., pady=...)` y `Box.add(..., padx=..., pady=...)`
  usan el mismo tipo y heredan el comportamiento de tuplas.
- README: quick start vuelve a demostrar `pady=(0, 8)` (ahora válido),
  wheel enlazada a `v0.4.12`.

### Tests
- 869 tests pass (2 skipped): cobertura nueva de padding en tupla para
  `pack` y `grid` (simétrico, asimétrico con `0`, lista, tupla vacía),
  de `PadValue` en `Box`, y de la normalización de `_pad_pair`
  (incluye entradas malformadas).

## [0.4.11] — 2026-10-13

### Fixed
- **Ventana en blanco tras la actualización de Arch (2026-10-12)** —
  WebKitGTK 2.52 → 2.54 allocates textures through GBM/dmabuf; on drivers
  without working GBM buffers (NVIDIA proprietary) every allocation fails
  with `Failed to create GBM buffer ... Invalid argument` and the window
  opens completely blank. `iskg/app.py` now also forces
  `WEBKIT_DISABLE_DMABUF_RENDERER=1` (via `setdefault`, so an explicit
  user override still wins), next to the existing
  `WEBKIT_DISABLE_COMPOSITING_MODE=1`.
- **`Application(icon=...)` con una ruta inexistente bloqueaba la app** —
  pywebview's GTK backend calls `Gtk.Window.set_icon_from_file()` during
  window creation, so a bad path raised `GLib.GError` inside the GTK
  `activate` callback, the window was never created and `run()` hung
  forever. New `Application._resolve_icon()` validates the path before
  `webview.start()` and falls back to "no icon" with a warning on stderr.
- `examples/data_widgets_demo.py`: the `ListBox` `change` payload is
  `"index:text"`, so `int(idx)` raised `ValueError` on every selection; the
  callback now reads `listbox.selected_index`.
- `examples/async_task.py`: pointed at a non-existent `icon.ico` (which
  triggered the hang above); it now uses the image shipped next to the
  example and only passes it when it exists.

### Changed
- **`iskg themes` ahora lista los 16 temas reales** (los que acepta
  `app.set_theme(name)`, de `iskg.themes.THEMES`) más los assets CSS base;
  antes solo mostraba `ifaz.css` y escondía el resto.
- **README**: contador de widgets corregido (72 → **71**, con las 5
  familias reales y sin nombres inexistentes como `Toast`/`SystemTray`),
  bullet nuevo de los 16 temas, quick start sin tuplas `pady` (el padding
  en tupla todavía no está soportado y se emitía como CSS inválido),
  enlace de wheel a `v0.4.11` y nota de troubleshooting para la ventana
  en blanco.

### Tests
- 858 tests pass (2 skipped): new coverage for icon validation, the
  WebKit render-path environment variables, and a stronger
  `iskg themes` assertion (every registered theme must be listed).

## [0.4.10] — 2026-08-28

### Test portability
- `tests/test_cli.py::test_run_non_python` no longer relies on
  `/etc/hostname` (which does not exist on macOS). It now creates
  a temporary `.txt` file and asserts the CLI rejects the non-Python
  extension. 854 tests pass on Linux, macOS, and Windows.

## [0.4.9] — 2026-08-28

### Type-safety fixes
- **Pyright clean** across the entire package: 0 errors, 0 warnings.
- `iskg/app.py`: capture `then` in worker closure to avoid the
  ``"Object of type None cannot be called"`` warning; mark `gi`
  imports with `type: ignore[import-not-found]`.
- `iskg/cli.py`: `type: ignore[import-not-found]` on the optional
  `objc` / `Foundation` / `win32gui` imports used only to detect
  backends.
- `iskg/i18n.py`: access `GNUTranslations._catalog` via `getattr`
  with a typed fallback (the attribute is private but stable).
- `iskg/widgets/_calendar.py`: harden `date` / `time` / `datetime`
  property getters against `None`; fix the misplaced
  ``from ._datetime import TimePicker`` (TimePicker lives in
  this module).
- `iskg/widgets/_charts2.py`: reorder the `isinstance` check so
  tuple items are not fed to `float()` in the else branch.
- `iskg/widgets/_data.py`: rename `TreeView.remove(path)` to
  `remove_node(path)` to avoid overriding `Widget.remove(child)`;
  update the test; tighten `add_node`'s children coercion.
- `iskg/widgets/_extras.py`: add a `visible.setter` on `Modal` so
  the override matches the base class shape.

### Statistics
- 854 tests passing, 0 ruff errors, 0 pyright errors.

## [0.4.8] — 2026-08-28

### CLI and project packaging
- **New `iskg` console script** (PEP 621 `[project.scripts]`):
  `iskg --version`, `iskg info`, `iskg widgets`, `iskg themes`,
  `iskg run <script>`, `iskg check <script>`,
  `iskg new <name> [--template tool|dashboard|form|viewer]`,
  `iskg bundle <script> --standalone|--exe`.
- **Scaffolds** (`iskg/scaffolds/<name>/*.tmpl`):
  * `tool` — input form + log + action button (PBRMatGen-style).
  * `dashboard` — metric cards + progress + sparkline + time-series.
  * `form` — validated form with `Form` and 4 validators.
  * `viewer` — `FileBrowser` + `MarkdownViewer` two-pane viewer.
- **`iskg._platform`** — cross-platform helpers: `IS_WINDOWS` /
  `IS_MACOS` / `IS_LINUX` / `IS_BSD` / `IS_POSIX` constants, `OS_NAME`,
  `user_config_dir()` / `user_data_dir()` / `user_cache_dir()` (XDG on
  Linux, `~/Library/Application Support` on macOS, `%APPDATA%` on
  Windows), `native_line_ending()` for cross-platform text files.
- **`pyproject.toml`**: full PEP 621 metadata, PEP 639-compliant
  license expression, OS classifiers (Windows / macOS / Linux / BSD),
  `optional-dependencies = { dev, docs, bundle }`.
- **29 new tests** (`tests/test_cli.py`) for every CLI subcommand and
  the `_platform` module.

### Statistics
- **854 tests** passing (was 825, +29 new).
- **`pip install iskg` works** on any platform that has Python 3.10+.
- **`iskg` is a real console script** on `PATH` after install.

## [0.4.7] — 2026-08-27 (Phases E-I from comparative audit)

### Phase E (Polish)
- **Form validation** (`iskg.validation`): QValidator-style
  ``RequiredValidator``/``RangeValidator``/``LengthValidator``/
  ``PatternValidator``/``EmailValidator``/``URLValidator``/
  ``NumberValidator``/``CustomValidator`` + aggregator ``Form`` with
  per-field error rendering.
- **DataGrid cell types**: ``column_types`` list (``text``/``number``/
  ``bool``/``check``/``choice``/``date``), inline cell editing, focused
  cell outline, ``set_cell``/``get_cell``/``selected_col``/``editable``
  properties, ``command(row, col, value)`` callback.
- **I18n / L10n** (``iskg.i18n``): ``tr()``/``_()``, ``set_language()``,
  ``get_language()``, ``available_languages()``, ``use_language()`` ctx
  manager, ``Translator`` (loads JSON or ``.mo`` catalogues),
  ``format_number``/``format_date`` locale-aware helpers.
- **Theming**: 4 new themes (``high-contrast``, ``solarized``, ``sepia``).
  ``app.inject_css(css)`` for runtime CSS injection.
- **Pickers**: ``FontPicker`` (family + preview), ``DirectoryPicker``
  (path + Browse), ``ImagePicker`` (preview + Browse).
- **Display widgets**: ``Avatar``, ``Badge``, ``Spinner`` (animated),
  ``ProgressCircle``.
- **Charts**: ``BarChart``, ``PieChart``, ``ScatterPlot`` (with trend
  line), ``Heatmap`` (4 colormaps).
- **Utilities**: ``Carousel`` (autoplay + dots), ``SearchCtrl`` (composite
  with clear), ``Toast`` (non-modal notifications).

### Phase F (Advanced)
- **Calendar** widget (full month grid, navigation, day-of-week option).
- **TimePicker / DateTimePicker** (spinbox-style HH:MM:SS).
- **ToolBar** with ``add_action``/``add_separator``/``set_active``.
- **MdiArea / MdiSubWindow** (movable draggable subwindows,
  ``tile()``/``cascade()`` layouts).
- **SystemTray** (notification-area icon with menu and notify()).
- **UndoStack / UndoCommand / SetAttrCommand** (Qt-style undo/redo).
- **PropertyGrid** (object-attribute editor with type-driven editors).
- **CommandPalette** (VSCode-style Ctrl+Shift+P).

### Phase G (Tools / Debug)
- **Debug** (``iskg.debug``): ``qDebug``/``qInfo``/``qWarning``/
  ``qCritical`` print helpers and a ``Logger`` with level filtering and
  rolling history.
- **WidgetInspector** (click-to-inspect overlay, Alt+I toggle).
- **fps_meter** (frame-rate measurement).
- **enable_hot_reload** (CSS file watcher).

### Phase H (Graphics)
- **GraphicsView** (SVG canvas with hit-test items, ``add_item``
  rect/ellipse/text, click selection).

### Phase I (Long tail)
- **MarkdownViewer** + ``render_markdown()`` (headings, bold/italic,
  code, lists, links, blockquotes, hr).

### Statistics
- **72 widgets** (was 49 in 0.4.6).
- **825 tests** passing (was 770, +55 new).

## [0.4.7] — 2026-08-27

### Widgets
- **ColorPicker** — selector de color HSV/RGB/HEX con swatch, sliders y
  entrada de texto. Acepta `#rrggbb` y `rrggbb`. Property `color`.
- **FileBrowser** — árbol de directorios read-only con selección y
  comando. Métodos `refresh()`, property `root`, `selected_path`.
- **Modal** — diálogo overlay con backdrop, título, botón cerrar y eventos
  `on_close`. Métodos `show()`, `hide()` y property `visible`.
- **TabBar** — barra de tabs sin páginas (vs. Notebook). Métodos
  `add_tab()`, `remove_tab()`, property `current_tab`, `tab_count`.
- **RangeSlider** — slider de dos handles (low/high) con clamping
  automático. Property `range` como tupla.

### API consistency
- **`enabled` property** añadida a todos los widgets interactivos
  (Button, CheckBox, RadioButton, ToggleSwitch, Entry, ComboBox,
  Slider, SpinBox, ProgressBar, ListBox, DataGrid, TreeView, Knob).
- **`readonly` property** añadida a Entry y Text.
- **Reactive `from_`/`to`/`step`/`orient`/`show_value`** en Slider, SpinBox,
  Scale, Knob.
- **Reactive `min_value`/`max_value`** alias en SpinBox.
- **Reactive `selected_index`** en ListBox, **`selected_row`** en
  DataGrid, **`selected_path`** en TreeView.
- **`ComboBox.value` writable** — ahora `cb.value = "foo"` selecciona
  el item por string.
- **`ListBox`, `DataGrid`, `TreeView`** con API runtime completa:
  `add`/`append`/`insert`/`delete`/`clear`/`remove`/`append_row`/
  `remove_row`/`add_node`. Para TreeView, `add(string_or_dict, parent_path=...)`
  soporta el formato `node/child/grandchild`.
- **Notebook runtime**: `remove_tab()`, `set_active()`,
  `current_tab` property, `tab_count`.
- **PanedWindow.sash_pos como property** (antes era método).
- **Frame.text como property** reactivo.
- **ImageBox.fit validado** contra
  `{"contain", "cover", "fill", "none", "scale-down"}`.
- **DatePicker.date_format** como property pública limpia
  (almacenada como `date_format`, alias interno `format` para
  retrocompatibilidad).
- **IconLabel.icon/icon_size, ProgressBar.max_/show_text, Knob.from_/to/color**,
  **Clock.seconds/military** ahora son properties reactivas.
- **IndicatorLED, LEDDisplay, RadialGauge, StatusBar** con properties
  para `color`, `label`, `size`, `digits`, `units`, `sections`.

### Bug fixes
- **LogViewer** (from 0.4.6) — re-render por timestamp.
- **`_handle_bridge_event` en Button ya no duplica el command** (la
  base class lo invoca automáticamente).
- **ListBox preserva selección** al refrescar items
  (`_render_update_js` ahora emite el `selected` class).
- **ListBox.command** ahora pasa `idx:text` (no solo idx) para que el
  callback reciba el texto seleccionado.
- **Scale._render_update_js** ahora actualiza también las labels
  min/max cuando cambia el rango.
- **Clock.stop()/start()** — el interval se puede cancelar y reiniciar;
  `destroy()` lo limpia automáticamente.
- **Knob.destroy()** — limpia `window._iskg_knobHandlers[id]` y
  `window.iskg_knob_{id}` para evitar memory leaks.
- **StatusBar.text setter** no muta in-place la lista de sections
  (sin side-effects para callers que retienen referencias).
- **ComboBox editable** ahora implementa filtrado en tiempo real
  (autocomplete) y selección por Enter.
- **TreeView.add** ahora detecta si el argumento es un nodo (dict/str)
  o un Widget, llamando a `add_node` o al `Widget.add` original
  respectivamente.
- **API posicional `("text")`** ahora soportado en CheckBox,
  RadioButton, ToggleSwitch, Text, RichText, IconLabel, Frame (todos
  con `_FIRST_POSITIONAL_AS_TEXT = True`).

### Statistics
- **51 widgets** exportados (era 47).
- **770 tests passing**, 2 skipped, 0 failing.

## [0.4.6] — 2026-08-27

### Fixed
- **LogViewer re-renders every append when `show_timestamp=True`**: a
  `datetime.now()` call inside `_line_html()` produced a fresh ISO string
  on every render, defeating the per-widget `_last_sync_js` dedup and
  flooding the webview with hundreds of `innerHTML` updates per second
  (visible as audio feedback in some webkit2gtk setups). The timestamp
  is now frozen at `append()` time and stored alongside each line, so
  the rendered HTML is stable across no-op syncs.
- **`_render_style_update_js` re-emitted the same CSS on every sync**:
  the style cache started as an empty string, so the first sync always
  emitted `iskg_set_style` bytes that were already in the initial HTML,
  which broke the `_last_sync_js` dedup on the second sync. The cache
  is now primed once in `Application.add()` (`_prime_style_cache`),
  mirroring how the widget's initial render is already in the DOM.
- **`_JSAPI` debounce silently dropped user actions** (clicks, keypresses,
  changes, submits, etc.) when the same event fired twice within 50 ms,
  which is exactly what happens during a double-click. Events are now
  classified; UI events bypass the debounce and only high-frequency
  events (mousemove, scroll, resize) are debounced by payload.
- **`_flush_sync` joined every queued JS statement with `;` and emitted
  one giant `evaluate_js`**: a busy `LogViewer` could push several MB
  into a single call and stall the JS thread. Statements are now
  chunked at 64 KB.
- **`_eval_js` swallowed all `evaluate_js` exceptions** unless
  `debug=True`. The exception is now always printed to stderr; debug
  mode adds a full traceback.
- **`_run_gtk_modal` silently ran dialogs on the worker thread** when
  GLib wasn't importable, deadlocking WebKit. The fallback path now
  raises a `RuntimeError` with a clear remediation message.

### Changed
- **`HBox` / `VBox` are now proper subclasses of `Box`** instead of
  factory functions, so `isinstance(w, HBox)` works and
  `widget.__class__.__name__ == "HBox"` is reliable.
- **First-positional-string constructors**: `Label("text")`,
  `Button("text")`, and `Entry("text")` now work the way every other
  toolkit does (tkinter, Qt, wx). Subclasses opt in via the class flag
  `_FIRST_POSITIONAL_AS_TEXT = True` and call the
  `_swap_first_positional_str()` helper from their `__init__`.
- **`Application.after` uses a single daemon worker thread + priority
  queue** instead of one `threading.Timer` per callback, so concurrent
  timer callbacks can no longer race on `_deferred_sync` or widget
  state. `Widget.after` now delegates to `Application.after` when the
  widget is attached to an app, and falls back to a one-shot timer
  otherwise.
- **`_Timer.cancel()` is safe to call on a handle whose backing timer
  was already None** (e.g. timers created by the new app-level worker).


### Changed
- **`docs/conf.py` deriva `release` de `iskg._version.VERSION`** (antes se
  mantenía a mano y se desincronizaba; ver 0.4.2/0.4.3/0.4.4).
- **API `command`**: el callback recibe el payload del evento cuando acepta 1
  argumento (`command=lambda idx: ...`, `command=lambda files: ...`) y se llama
  sin args si no lo acepta (`command=lambda: ...`). El despacho ya no usa
  `inspect.signature`; hace fallback try/except (mismo comportamiento, más
  simple y sin inspección).
- **`theme.py`**: el CSS base deja de ser un string de ~1000 líneas y pasa a
  `iskg/themes/ifaz.css` (cargado con `importlib.resources`). Mismo render; el
  CSS ahora es editable como tal.

### Added
- **Aviso de typos en kwargs de widgets**: `__init__`/`config()` emiten
  `UserWarning` cuando una clave desconocida es muy parecida a una propiedad
  conocida (p. ej. `textt` → `text`, `widht` → `width`). No avisa para CSS
  arbitrario ni para custom properties (`--x`).
- **CI (`ci.yml`)**: job `examples` importa los módulos de `examples/`.
- **Tests (`tests/test_examples_render.py`)**: renderizan `build_app()` de cada
  ejemplo y verifican que el HTML contiene los ids de todos los widgets.

## [0.4.4] — 2026-08-12

### Fixed
- **Backend GTK en Linux**: `_import_gi_backend` fijaba la versión de GTK
  explícitamente (`Gtk 3.0` + `WebKit2 4.1`/4.0) antes de importar. Antes la
  importación sin versión resolvía a la GTK más alta instalada (4.0 cuando
  GTK3 y GTK4 coexisten), chocando con WebKit2GTK (solo GTK3) y rompiendo apps
  que usan iskg en ese entorno (p. ej. `ACE-Step/gui_app.py`: *"Requiring
  namespace 'Gtk' version '3.0', but '4.0' is already loaded"*).

## [0.4.3] — 2026-08-12

### Fixed
- **`command` recibe el payload del evento cuando el callback lo acepta**: antes
  `command` solo se invocaba sin argumentos en `click`/`change`, así que callbacks
  tipo `command=lambda idx: ...` (p. ej. el índice de un `ListBox`) fallaban. Ahora
  los callbacks de 1 argumento reciben el dato del evento; los de 0 argumentos
  (`lambda: ...`) siguen sin recibir nada (compatibilidad hacia atrás).
- **`DropTarget` enruta el evento `drop` a `command`**: `command=lambda files: ...`
  ahora funciona (antes el parámetro se ignoraba en silencio).
- **`docs/conf.py`**: `release` refleja la versión real del paquete.

### Added
- **CI (`ci.yml`)**: job `examples` que importa los módulos de `examples/` en cada
  push/PR, detectando drift de API en los demos sin abrirlos manualmente.

## [0.4.2] — 2026-08-12

### Added
- **`examples/theming_demo.py`**: demo ejecutable del cambio de tema en caliente
  (`Application.set_theme`) con selector de los 13 temas registrados y botón
  cíclico.
- **`examples/data_widgets_demo.py`**: demo de `ListBox`, `DataGrid` (ordenable),
  `TreeView` (jerárquico) y `DropTarget`, con selección reactiva vía
  `bind("change", …)` / `bind("<<Drop>>", …)`.
- **CI (`ci.yml`)**: nuevo job `docs` que instala Sphinx + extensiones y corre
  `sphinx-build -b html docs docs/_build/html`, dejando el build de documentación
  como check de CI en push/PR (además del deploy a Pages en `docs.yml`).

## [0.4.1] — 2026-08-12

### Changed
- **CI de release (`release.yml`)**: ahora corre la suite (`pytest`) y valida que
  la versión del paquete coincida con el tag (`vX.Y.Z` == `iskg._version.VERSION`)
  **antes** de publicar en PyPI, para no soltar releases rotos.
- **README**: línea de instalación actualizada a la versión actual; imágenes con
  URLs absolutas de raw GitHub (se ven igual en GitHub y PyPI); sección
  "Installation" con deps del backend por distro y nota de Arch (PEP 668:
  venv / pipx / `--break-system-packages`).

## [0.4.0] — 2026-08-12

### Added
- **`Application.after(ms, cb)` / `after_cancel(id)`**: scheduler con timers daemon
  para polling/animaciones sin hilos manuales; devuelve un handle cancelable.
- **`Widget.rerender()`**: escape hatch que reemplaza el DOM y re-engancha el JS de
  inicialización para props sin camino incremental (helper JS `iskg_replace_widget`).
- **`ComboBox.values` actualizable en caliente**: el dropdown se reconstruye al cambiar
  la lista en runtime (p. ej. tras consultar `/v1/models`).
- **`IndicatorLED.color`/`active`/`size`/`label` reactivos en caliente** vía
  `_render_update_js` (antes solo la clase on/off).
- **Layout**: `Frame(flex=False, width=...)` para sidebars de ancho fijo, y
  `PanedWindow` respeta `sash_pos` inicial (p. ej. `sash_pos=0.75`).
- **`Application(icon=...)`**: guarda el icono y lo inyecta en `webview.start`,
  ocultando el acoplamiento a pywebview.
- **`Application.run_async(coro, then=...)`**: corre corutinas en un loop propio fuera
  del hilo UI; `then(result)` recibe el valor o la excepción.
- **Docs**: type hints + docstrings en los widgets tocados; semántica de reactividad
  documentada en `docs/PLAN_MEJORAS.md` (qué props son reactivas vs requieren
  `rerender()`).
- **`examples/async_task.py`**: ejemplo ejecutable de tarea larga que refresca la UI
  sin bloquear.
- **`tests/test_roadmap_improvements.py`**: 23 tests cubren los puntos anteriores.

## [0.3.81] — 2026-08-08

### Fixed
- Re-release de 0.3.80 con el job de typecheck de CI en verde: `pyright` señalaba
  7 errores — `date` (el parámetro) sombreaba el tipo importado en `DatePicker`,
  `TimeSeriesGraph.update(value)` rompía la firma de `Widget.update()` y el acceso
  a `self._context_menu.items` quedaba sin narrowing. Solo cambios de tipos; sin
  cambios de comportamiento en runtime.

## [0.3.80] — 2026-08-08

### Added
- **Menú contextual** (clic derecho) por widget: `widget.set_menu(menu)` / `widget.popup_menu(menu, x, y)` y `bind("contextmenu", cb)` (el callback recibe `{x, y}`). Reutiliza `Menu`/`MenuItem`; submenús, separadores y atajos soportados. `MenuItem` ahora se exporta a nivel de paquete (`iskg.MenuItem`).
- **Event bus** global: `app.on(event, cb)` / `app.emit(event, *args)` / `app.off(event, cb)` (soporta decorador). Eventos integrados `theme-changed` (al cambiar tema), `closing` y `widget-created`.
- **`TimeSeriesGraph` / `Sparkline`**: gráficos SVG en tiempo real con múltiples series, curvas Bézier suavizadas (`smooth=True`), límite de puntos (`max_pts`), bounds fijos (`y_min`/`y_max`) y `append/replace/update/clear`. `Sparkline` hereda la API.
- **`LogViewer`**: área de log auto-scroll con colores por severidad (DEBUG/INFO/WARN/ERROR/CRITICAL), timestamps opcionales (`show_timestamp`), recorte (`max_lines`) y `append/clear`.
- **`Clock`**: reloj digital en vivo (24h/12h, con/sin segundos) que se actualiza solo en el navegador y puede invocar `command` por tick.
- **`DatePicker`**: campo con popup de calendario (navegación mes/mes), evento `change` con fecha ISO, `command` y propiedades `value`/`iso`. El popup usa `position:fixed` para superponerse a contenedores bajos.
- **Atajos globales**: `app.bind("<Control-s>")` (sintaxis tkinter) dispara sin importar el foco; soporta decorador. Callback recibe `{key, code, ctrl, alt, shift}`.
- **Drag & drop entre widgets**: `draggable=True` en la fuente y `widget.bind("<<Drop>>", cb)` como destino; el callback recibe `{source, x, y, target}`.
- `examples/widget_demo.py`: filas nuevas con los widgets del batch 2026 (charts, sparklines, LogViewer, Clock, DatePicker, telemetry por event bus, atajos globales y drag&drop a una bahía).

### Changed
- **Bump 0.3.72 → 0.3.80**; README con captura nueva (`examples/Cap.png`), 40 widgets y features del batch documentadas. `docs/api.rst` añade los módulos `_charts`, `_logview`, `_datetime`.

### Fixed
- CI (`e2e-linux`): el smoke de ventana real fallaba en GitHub con `ModuleNotFoundError: No module named 'gi'` porque `actions/setup-python` crea un venv aislado que no ve los bindings del sistema. **El test de ventana real y el job `e2e-linux` se eliminaron definitivamente** (nunca se estabilizó en CI); los tests headless siguen corriendo en todos los runners.
- `DatePicker`: el popup quedaba oculto si el card padre tenía `overflow:hidden`/poca altura — ahora se reposiciona con `position:fixed`.
- `Application.bind` exigía callback obligatorio; ahora soporta `@app.bind(...)` como decorador.
- Lint: corregidos f-string sin placeholder y `if` anidado (`ruff SIM102`) del menú contextual.
- Charts: polylines → paths Bézier suavizados por defecto (opción `smooth=False` para líneas rectas).

## [0.3.72] — 2026-08-08

### Changed
- README: ejemplo de quick start rehecho con widgets comunes (Entry, Slider, ProgressBar, ComboBox, ToggleSwitch) y temas actualizados (incluye night/warm/cold); verificado con `test_loop`.

### Fixed
- `docs/`: badge PyPI dinámico; docstring de `Frame` y `Slider` corregidos para Sphinx; `step` horizontal del `Slider` aplicaba antes solo en orientación vertical.
- CI: fix de los fallos en todos los jobs de test — el test GTK hacía `import gi` sin guard (fallaba sin `gi`), y `TestLoop` era detectado como clase de test; `result` reutilizado con tipos distintos rompía pyright.
- E2E: el smoke de ventana real programaba el cierre antes de que GTK inicializara; ahora se agenda desde `func` de `webview.start` (4s) y es fiable bajo xvfb en CI.

## [0.3.71] — 2026-08-08

### Added
- Fonts opcionales: `font_css(ids=None)`, `build_html(..., font_ids=...)` y `Application(..., font_ids=...)` permiten embeber solo un subset de las 7 familias para reducir payload.
- `Application.sync_batch()`: context manager opt-in que agrupa `_sync` de varios widgets en una sola transacción JS (`_defer_sync`/`_flush_sync`); fuera del batch el flush sigue siendo inmediato.
- `Application.test_loop()`: backend headless para testing — devuelve `TestLoop` con ventana fake `_TestWindow` (captura `evaluate_js`), expone `loop.html`, `loop.js_calls`, `loop.fire(widget_id, event, event_data)` (puente al bridge) y `loop.stop()`. `TestLoop` y `_TestWindow` exportados desde `iskg.app`.
- `Slider(step=...)`: atributo HTML `step` en el input `range` para valores discretos.
- `Application.sync_batch()`: context manager opt-in que agrupa `_sync` de varios widgets en una sola transacción JS (`_defer_sync`/`_flush_sync`); fuera del batch el flush sigue siendo inmediato.
- `Application.test_loop()`: backend headless para testing — devuelve `TestLoop` con ventana fake `_TestWindow` (captura `evaluate_js`), expone `loop.html`, `loop.js_calls`, `loop.fire(widget_id, event, event_data)` (puente al bridge) y `loop.stop()`. `TestLoop` y `_TestWindow` exportados desde `iskg.app`.
- `Slider(step=...)`: atributo HTML `step` en el input `range` para valores discretos.
- `Frame`: los hijos `.place()` se envuelven en un contenedor `position:relative; flex:1` para que sus coordenadas absolutas queden contenidas.
- `tests/test_e2e_smoke.py`: smoke E2E (árbol headless, roundtrip de sync, fire de comandos vía bridge, ventana real pywebview bajo `xvfb`, entrypoint subprocess).
- CI: job `e2e-linux` con `xvfb` en `.github/workflows/ci.yml`.

### Changed
- `Widget._sync` usa `_defer_sync` de la aplicación (dedup por cola + flush por batch); el archivo `iskg/layout.py` (sin uso) eliminado.

### Fixed
- `Application.run()`: stderr del proceso se restauraba solo en fallo de `webview.start`; ahora se restaura en un `finally` (incluye `SystemExit`/interrupciones). Nuevo parámetro `stderr_log` apunta el redirect a un archivo de log (por defecto `/dev/null`).
- `_JSAPI.on_event`: el debounce de 50 ms descartaba eventos legítimos con distinto payload; ahora dedupa por `(widget_id, event_name, event_data)`.
- `Application.quit()`: no disparaba `on_close`; ahora lo hace mediante `_fire_close_callbacks()` idempotente, también usado por `run()`.
- `iskg_bind_key` (template): el retry para elemento no montado podía quedar en bucle infinito al destruir el widget; ahora reintenta una sola vez.
- `Widget.destroy()`: no limpiaba los listeners/tooltips; nuevo `window.iskg_cleanup(id)` elimina el elemento y sus tooltips del DOM.

## [0.3.70] — 2026-08-07

### Fixed
- Diálogo nativo de carpeta/archivo (GTK) congelaba la app y crasheaba WebKit:
  pywebview despacha las llamadas del bridge JS en un hilo worker, pero ISKG
  ejecutaba `dialog.run()` en ese hilo. Nuevo `Application._run_gtk_modal()`, que
  ejecuta el diálogo en el hilo principal vía `GLib.idle_add` + `Event` (mismo
  patrón que el `create_file_dialog` interno de pywebview). Aplicado a
  `file_dialog`, `color_dialog` y `font_dialog`.
- Pulsar Cancelar en el diálogo GTK abría un segundo diálogo (el fallback de
  pywebview) porque `None` se confundía con "GTK no disponible": `_gtk_file_dialog`
  devuelve ahora el sentinel `_GTK_UNAVAILABLE` cuando no importa GTK, y
  `file_dialog` sólo cae al diálogo de pywebview en ese caso.
- Botones con altura inconsistente: `Button(size="sm"|"lg")` generaba clases CSS
  sin reglas. Ahora `.iskg-btn` usa `height` fija por tamaño (26/22/30/18px) con
  el texto centrado y `padding` horizontal variable, de modo que todos los botones
  de un mismo tamaño comparten altura exacta y el ancho sólo sigue al texto.
- Dropdown de `ComboBox` recortado sin overlay: ahora en apertura se renderiza con
  `position:fixed` (+ `width`/`left`/`top` calculados con `getBoundingClientRect`),
  escapando el `overflow:hidden` y contextos de apilamiento de cualquier ancestro.

## [0.3.69] — 2026-08-07

### Fixed
- 7 tests preexistentes que fallaban desde v0.3.62 (la suite pasa ahora 604/604):
  - `Widget`: validación de tipos en `config()`/`__init__` (`visible`→bool, `text`→str,
    `disabled`/`hidden`→bool): se lanza `TypeError` ante tipos inválidos. `None` se
    permite siempre; `width`/`height` no se validan estrictamente por aceptar CSS
    ("95%", "10px").
  - `_render_style_update_js()`: cache del último CSS → segunda llamada con el mismo
    estilo devuelve "", sólo reenvía al cambiar.
  - `FileDialog.open_file/save_file/open_folder`: ahora reenvían `title` a
    `Application.file_dialog(..., title=...)`, que a su vez lo usa en el diálogo GTK.
  - `Application.get_clipboard/set_clipboard`: importan `pyperclip` vía
    `importlib.import_module` para soportar mocking y fallar a `""` ante ImportError.

## [0.3.68] — 2026-08-07

### Fixed
- Ventana completamente blanca (sin contenido) en Linux/webkit2gtk por un fallo del
  camino de compositing acelerado. `Application.run()` ahora fuerza
  `WEBKIT_DISABLE_COMPOSITING_MODE=1` (con `setdefault`, respetando override
  del usuario) antes de arrancar el loop GTK, de modo que la UI es siempre visible.
- Fallback de color de fondo en `template.py` (`body`/`#iskg-root`): si una
  variable CSS de tema queda sin definir, se usa un fondo oscuro en vez de blanco.

## [0.3.67] — 2026-07-24

### Added
- Canvas: `create_polygon(*points, **kwargs)` — polígonos rellenos con contorno
- Canvas: `create_image(x, y, data, **kwargs)` — blit de tiles PNG desde bytes
- Canvas: `<<Resize>>` event via `ResizeObserver` + bridge — notifica `{width, height}`
- Documentación de API regenerada para nuevos métodos de Canvas

## [0.3.62] — 2026-07-23

### Added
- ARIA attributes (`role`, `aria-*`) en todos los widgets — accesibilidad para screen-readers (#M4)
- Docstrings en ~140 métodos públicos de la API (#M5)
- Test de integración ScrolledFrame + PanedWindow + grid mixto (#F4)

### Fixed
- SyntaxError en `ProgressBar` por `"""` huérfano en `_display.py`
- `aria-disabled="true"` perdido en CheckBox, RadioButton, Slider, SpinBox, ToggleSwitch
- `_render_attrs()` no se emitía en ProgressBar, StatusBar, ScrollBar, ListBox, DataGrid, TreeView, DropTarget, MenuBar, ComboBox, Slider, SpinBox, Scale, Notebook, RichText
- Separator, Entry, Text, RichText sin `_ARIA_ROLE`

### Changed
- Widgets reordenados en demo (gauges, botones 2-col)

## [0.3.11] — 2026-07-22

### Added
- ImageBox: soporte para `command` callback y click (cursor:pointer, `iskg_bridge_event`)
- ImageBox: `width` y `height` aceptan `str` (ej. `"100%"`) además de `int`

### Changed
- ImageBox: ancho/alto renderizado con unidad `px` solo si es `int`

## [0.3.10] — 2026-07-22

### Added
- 8 nuevos temas: infinity (neón), cyberdusk (azul), dracula, nord, gruvbox, monokai, catppuccin, light
- 7 fuentes SIL OFL embebidas (Inter, JetBrains Mono, Nunito, Manrope, Space Grotesk, Fira Sans, Playfair Display) — sin CDN
- `AGENTS.md` con workflow checklist para sesiones futuras
- Nuevas variables CSS: `--font-sans`, `--font-rounded`, `--font-geometric`, `--font-display-alt`, `--font-humanist`, `--font-serif`

### Changed
- Reemplazados 5 temas antiguos (cold, warm, night, ocean) por 8 nuevos
- Descripción del proyecto: eliminada mención "táctico-militar"
- Fuentes CDN (Share Tech Mono, Orbitron) reemplazadas por fuentes embebidas
- Documentación de API actualizada con módulo fonts y lista de temas

## [0.3.9] — 2026-07-22

## [0.2.0] — 2026-07-21

### Added
- 36 widgets: Label, Button, Entry, CheckBox, RadioButton, ComboBox, Slider,
  ProgressBar, Frame, ListBox, ScrollBar, Text, SpinBox, Separator, Notebook,
  Canvas, Scale, MessageDialog, Knob, LEDDisplay, DataGrid, IndicatorLED,
  RadialGauge, ToggleSwitch, StatusBar, Tooltip, Spacer, ImageBox, IconLabel,
  RichText, TreeView, DropTarget, MenuBar, FileDialog, Menu, MenuItem
- Pack, grid, and place layout engines
- IFAZ Tactical Theme (dark, terminal-inspired CSS)
- JS bridge with deduplication for pywebview double-event delivery
- Menu system with nested submenus and keyboard shortcuts
- FileDialog (open, save, folder via native OS dialogs)
- MessageDialog (modal overlay via `insertAdjacentHTML`)
- Canvas with rectangle, line, oval, text, arc drawing primitives
- RadialGauge and Knob with mouse drag/wheel interaction
- LEDDisplay, IndicatorLED, ProgressBar for data visualization
- DataGrid with column sorting and row selection
- RichText editor with formatting toolbar
- TreeView with collapsible nodes
- Tooltip system
- DropTarget for drag-and-drop
- GTK stderr warning suppression during `run()`
- MIT license

### Changed
- Widgets refactored from monolithic `widgets.py` into subpackage `widgets/`
  with one file per category (`_controls.py`, `_display.py`, etc.)
- Legacy standalone files (`index.html`, `js/`, `css/`, `img/`) removed

### Infrastructure
- Sphinx documentation skeleton (`docs/conf.py`, `docs/index.rst`, `docs/api.rst`)
- `pyproject.toml` with setuptools build configuration
- `.gitignore` for Python/bytecode/cache/OS artifacts
