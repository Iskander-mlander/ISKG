The JS bridge
=============

ISKG no tiene servidor HTTP ni framework JS: cada widget se renderiza como
HTML/CSS/JS dentro de la ventana nativa (pywebview/WebKit) y **el puente** es
la capa que trafica eventos y actualizaciones entre Python y ese DOM. Esta
página documenta el contrato completo de esa capa, que hasta 0.4.55 solo
existía leyendo ``iskg/template.py``.

Hay dos direcciones:

* **Python → JS**: ``Application._eval_js`` / ``_sync`` evalúan JS en la
  página (texto, atributos, estilos, reemplazos de widget...).
* **JS → Python**: ``iskg_bridge_event`` postea al proceso Python
  (``pywebview.api.on_event``), donde el evento se despacha contra los
  handlers de widget y las observaciones de ``app.bind_all``.

El test ``tests/test_docs_bridge.py`` verifica que **esta referencia y el
código real no se desincronicen**: todo helper definido en ``BRIDGE_JS``
está documentado aquí, y todo lo documentado existe en el runtime.


Page structure
--------------

``Application._build_html`` genera una página con, típicamente, tres bloques
``<script>``:

1. **Runtime** (``iskg.template.BRIDGE_JS``): helpers ``iskg_*``, cola de
   eventos pendientes, puente listo, teclado, temas, gestos, DnD, menús,
   breakpoints, eventos de ventana... Se inyecta **primero** para que el
   bloque de inicialización pueda usar los helpers.
2. **Init de widgets**: el ``_render_js`` de cada widget del árbol
   (``iskg_bind_key``, ``iskg_bind_contextmenu``, listeners de click...).
3. **Extra** (``extra_js``): los atajos globales
   (``_render_global_keys_js``), los eventos de ventana habilitados
   (``_render_window_events_js``) y cualquier JS que pase el usuario a
   ``app.run(extra_js=...)``.

Si un bloque posterior falla con ``SyntaxError``, el error se captura al
principio de ``BRIDGE_JS`` en ``page_errors()``: un solo bloque roto no
deja la página muda.


JS → Python
-----------

El único punto de entrada es ``iskg_bridge_event(widgetId, eventName,
eventData)``:

.. code-block:: javascript

   // eventData viaja como string (JSON serializado por el emisor)
   iskg_bridge_event("iw3", "click", JSON.stringify({x: 10, y: 20}));

Antes de postear hace tres comprobaciones:

1. **Puente listo**: si ``window.webkit.messageHandlers.jsBridge`` aún no
   existe, el evento se encola en ``_iskg_pending`` y se envía cuando la
   página termina de cargar (``_iskg_bridge_ready``).
2. **Inercia**: si el emisor (o un ancestro) está bajo
   ``[aria-disabled="true"]``, el evento se descarta en el lado DOM — la
   contraparte de ``Widget._is_inert()`` en Python.
3. **Callback de retorno**: la llamada registra su callback antes de
   postear, así pywebview no levanta ``JavascriptException`` en un hilo de
   Python por cada evento.

En Python, ``_JSAPI.on_event(widget_id, event_name, payload)``:

* **Debounce de 50 ms** por ``(widget_id, event_name, payload)``: un evento
  idéntico repetido más rápido se descarta. Los eventos de acción
  deliberada están en ``_NON_DEBOUNCED`` (``click``, ``change``,
  ``keypress``, ``mousedown``, ``focusin``...) y nunca se deduplican.
* El payload (string JSON) se desenvuelve con ``_decode_event_data``.
* Se busca el handler en el registro ``_HANDLERS`` y, si la app tiene
  ``bind_all`` para ese nombre, se ejecuta **después** el observador.

Ids de evento (``widget_id``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

===============================  ====================================
Id                               Handler
===============================  ====================================
``iw<n>``                        ``_handle_bridge_event`` del widget
                                 correspondiente (registro de
                                 ``Widget._id``)
``__iskg_global__``              ``_handle_global_event`` — atajos de
                                 tecla globales (``app.bind``); eventos
                                 ``global``/``key``
``__iskg_focus__``               ``_handle_focus_event`` — recorrido de
                                 foco Tab/Shift+Tab
``__iskg_window__``              ``_handle_window_event`` — eventos de
                                 ventana (``app.bind("resize")``...);
                                 0.4.54. Las ventanas secundarias
                                 (0.4.73) usan ``__iskg_window__:<winId>``
                                 con su propio handler por ventana
===============================  ====================================

Los ids pseudo **nunca** llegan a ``app.bind_all``: ese observador solo
ve eventos de widgets reales.


Python → JS
-----------

* ``app.execute_js(js)`` / ``app.inject_js(js)``: evaluar JS a demanda
  (``inject_js`` espera a que la página cargue). Todo widget expone el
  mismo escape hatch como atajo: ``widget.execute_js(js)`` delega en la
  aplicación (mismo alcance de ventana, no del widget) y devuelve el
  widget para encadenar.
* ``_sync``/``_defer_sync``: las propiedades reactivas generan JS que se
  **aplaza y agrupa** (``sync_batch``) para no evaluar por prop; el
  resultado se deduplica contra el último JS emitido (limitación conocida:
  si el DOM cambió por fuera de Python — ``execute_js()`` o el usuario —
  un update puede saltarse). Escape hatches: ``Widget.force_sync()``
  invalida el dedup y fuerza la re-emisión del próximo sync;
  ``Widget.rerender()`` sustituye el elemento entero y re-engancha su JS.
* ``iskg_replace_widget(id, html)``: reemplaza el elemento exterior de un
  widget (``rerender()``, ``replace()``) y re-engancha su JS de
  inicialización.

Los helpers más usados desde Python (emiten el JS por ti) son
``iskg_set_text``, ``iskg_set_value``, ``iskg_set_attr``,
``iskg_set_style``, ``iskg_add_class`` y compañía — todos se listan abajo.


Helper reference
----------------

Todos los helpers viven en ``window`` y están definidos en
``iskg/template.py`` (``BRIDGE_JS``). Los marcados *(interno)* los usan
otros helpers o widgets; llamarlos a mano suele ser un error. Firmas en
notación JS.

Puente y ciclo de vida
~~~~~~~~~~~~~~~~~~~~~~

- ``iskg_bridge_event(widgetId, eventName, eventData)`` — emite un evento
  al proceso Python (ver arriba: cola, inercia, callback de retorno).
- ``iskg_replace_widget(id, html)`` — sustituye el elemento del widget por
  HTML nuevo y re-ejecuta su init.
- ``iskg_register_cleanup(id, fn)`` — registra una función de limpieza
  propia del widget; la llama ``iskg_cleanup``.
- ``iskg_cleanup(id)`` — destruye un widget del DOM: quita listeners de
  tecla, gestos, menú contextual, DnD, breakpoints, bindings globales de
  ese widget, tooltips, sus ``cleanup`` registrados y el elemento.
- ``iskg_cleanup_global()`` — desmonta todos los listeners globales
  (teclas, menú, breakpoints, DnD, eventos de ventana) al cerrar la app.
- ``iskg_set_busy(on)`` — estado global de ocupado (``app.set_busy()``):
  alterna la clase ``iskg-busy`` en ``<body>`` → cursor ``wait`` +
  ``pointer-events:none`` en toda la página (el CSS se crea bajo
  demanda; los atajos de tecla siguen activos).

Texto, valor y estado
~~~~~~~~~~~~~~~~~~~~~

- ``iskg_set_text(id, text)`` — ``textContent`` de un widget de texto
  (Label, Button, tab...).
- ``iskg_set_html(id, html)`` — ``innerHTML`` (RichText...).
- ``iskg_set_value(id, value)`` — valor de input, slider, progress...
- ``iskg_set_attr(id, attr, value)`` — atributo HTML genérico.
- ``iskg_set_enabled(id, enabled)`` — ``aria-disabled`` en el árbol del
  widget (corta eventos + CSS); la forma canónica de deshabilitar.
- ``iskg_set_readonly(id, ro)`` — ``readonly`` con **``removeAttribute``**
  al limpiar (``setAttribute(x,"")`` crearía el atributo y el input
  seguiría bloqueado).
- ``iskg_set_state(id, st)`` — estado canónico ``"normal"`` /
  ``"disabled"`` / ``"readonly"``; también usa ``removeAttribute``.
- ``iskg_set_visible(id, visible)`` — muestra/oculta (``display:none``).
- ``iskg_merge_data_classes(root)`` *(interno)* — fusiona las clases que
  viajan en ``data-iskg-class`` (el segundo ``class=`` del HTML se pierde)
  en el ``classList`` real; corre al cargar y en ``iskg_replace_widget``.

Estilos y clases
~~~~~~~~~~~~~~~~

- ``iskg_set_style(id, cssText)`` — aplica props de estilo en caliente
  (``_CONFIG_TO_CSS``: color, fuente, tamaño, margin...).
- ``iskg_add_class(id, cls)`` / ``iskg_remove_class(id, cls)`` /
  ``iskg_toggle_class(id, cls)`` — ``classList``; lo usa
  ``config(flat=...)`` y las clases de estado.

Foco
~~~~

- ``iskg_focus(id)`` — ``el.focus()``; lo llama el recorrido Tab
  (``focus_next_widget``) y ``Widget.focus()``.

Teclado
~~~~~~~

- ``iskg_bind_key(id, eventType, keyFilter, mods)`` — adjunta un listener
  ``keydown``/``keyup`` en un slot ``(tipo, tecla, mods)``: varios binds en
  el mismo widget conviven. Reintenta una vez si el widget aún no está
  montado.
- ``iskg_unbind_key(id, eventType, keyFilter, mods)`` — desliga **ese**
  slot (los demás siguen).
- ``iskg_bind_global_key(id, evt, keyFilter, mods)`` — atajo a nivel de
  ventana (``app.bind("<Control-s>")``); ``id`` puede ser ``null``. Un
  mismo shortcut re-ligado reemplaza al anterior.
- ``iskg_key_aliases`` — tabla espejo de ``_KEY_ALIASES``: keysym tkinter
  → ``KeyboardEvent.key``/``code`` (``Return`` → ``Enter``, ``Esc``,
  ``space``, ``Prior``...). Hay test de paridad Python ↔ JS.
- ``iskg_norm_key(k)`` *(interno)* — normaliza un nombre de tecla para
  comparar (minúsculas, alias).
- ``iskg_key_matches(e, keyFilter)`` *(interno)* — ¿cumple el evento el
  filtro estilo tkinter?
- ``iskg_key_claim(e, keyFilter, mods)`` *(interno)* — marca el evento como
  consumido por ISKG (``__iskg_consumed``) y llama ``preventDefault()`` en
  atajos Ctrl/Alt para que el webview del host no ejecute su propia
  acción.

Temas
~~~~~

- ``iskg_register_themes(themes)`` — inyecta los temas (CSS vars) que
  ``Application`` genera desde ``iskg/themes/*.css``.
- ``iskg_apply_theme(vars)`` — aplica un set de variables CSS al ``:root``.
- ``iskg_set_theme(name)`` — cambia de tema en caliente (lo llama
  ``app.set_theme()``).

Menú contextual
~~~~~~~~~~~~~~~

- ``iskg_bind_contextmenu(id)`` — adjunta ``contextmenu`` al widget
  (renderiza el menú de ``Menu``).
- ``iskg_open_contextmenu(ownerId, itemsHtml)`` — abre el menú flotante
  junto al widget propietario.
- ``iskg_close_contextmenu()`` — cierra el menú abierto.
- ``iskg_unbind_contextmenu(id)`` — quita el listener del widget.

Gestos (touch)
~~~~~~~~~~~~~~

- ``iskg_register_gesture(id, gestures)`` — ``swipe``/``pinch``/
  ``long-press`` con listeners ``touchstart/end/move/cancel``; reintenta
  hasta 500 ms si el widget aún no está montado.
- ``iskg_unregister_gesture(id)`` — elimina los listeners de gestos de un
  widget.

Breakpoints (Responsive)
~~~~~~~~~~~~~~~~~~~~~~~~

- ``iskg_register_breakpoint_listener(id)`` — avisa a Python cuando cruza
  un ``matchMedia`` (con el valor inicial).
- ``iskg_unregister_breakpoint_listener(id)`` — quita el listener.
- ``iskg_cleanup_breakpoints()`` — los quita todos (cierre de app).

Drag & drop (HTML5)
~~~~~~~~~~~~~~~~~~~

- ``iskg_register_dnd(id, role)`` — registra el widget como fuente o
  destino de DnD y emite ``drop``/``drag`` al puente.
- ``iskg_unregister_dnd(id, role)`` — desregistra una de las dos
  funciones.

Eventos de ventana (0.4.54)
~~~~~~~~~~~~~~~~~~~~~~~~~~~

- ``iskg_bind_window_event(name, on[, winId])`` — habilita/deshabilita un
  evento de ventana (``resize``, ``wheel``, ``mousemove``...); adjunta el
  listener la primera vez que se habilita. Python lo emite para cada
  ``app.bind`` de evento de ventana (al construir la página y en
  caliente). Con ``winId`` (ventanas secundarias, 0.4.73) las emisiones
  salen con el id ``__iskg_window__:<winId>`` para que Python despache a
  la ventana correcta.
- ``iskg_emit_window_event(name, data[, winId])`` *(interno)* — emite al
  puente con el id pseudo ``__iskg_window__`` (o ``__iskg_window__:<winId>``)
  solo si el nombre está habilitado.
- ``iskg_win_evt_payload(name, e)`` *(interno)* — payload por tipo
  (``resize`` → tamaño, ratón → ``x``/``y``/``button``, ``wheel`` → deltas).
- ``iskg_owner_widget(el)`` *(interno)* — sube por ``parentElement``
  hasta el ancestro cuyo id case ``/^iw\d+/``; devuelve ``""`` si el
  cursor está sobre el chrome de la página.

Widget-provided helpers
-----------------------

Algunos widgets inyectan sus propios helpers desde su ``_render_js``
(viven en ``iskg/widgets/*.py``, no en ``BRIDGE_JS``):

- ``iskg_terminal_write(id, data)`` — escribe en un ``Terminal``
  (``iskg/widgets/_advanced.py``).
- ``iskg_json_get(id)`` — devuelve el JSON parseado de un visor JSON.

Para el resto de widgets, el JS que necesitan va en su ``_render_js`` y
sus listeners se registran en el bloque *init* (ver arriba).


Debugging
---------

- ``Application(debug=True)`` — loguea a stderr cada eval Python→JS y
  cada evento JS→Python, espejado en ``app.trace()``.
- ``app.page_errors()`` — errores ``console.error``/excepciones de la
  página (el capturador de ``BRIDGE_JS`` los acumula).
- ``app.dump_tree()`` / ``dump_tree_text()`` — árbol de widgets con
  props y estado.
- ``app.execute_js("document.body.outerHTML")`` — inspección directa.

La suite ``tests/test_js_*.py`` corre el JS **emitido** en Node contra un
DOM mínimo (``tests/js/harness.js``): es la forma de probar el puente sin
abrir ventana.


Extending the bridge
--------------------

Para añadir un helper al puente:

1. Definirlo en ``iskg/template.py`` dentro de ``BRIDGE_JS`` (en ``window``,
   con comentario de qué hace y su firma).
2. Si tiene listeners o estado, registrar su limpieza en
   ``iskg_cleanup``/``iskg_cleanup_global``.
3. Documentarlo en esta página (la sección que corresponda) —
   ``tests/test_docs_bridge.py`` fallará si falta en uno de los dos
   lados.
4. Si se emite desde Python, añadir el método/prop que lo llama y un test
   (de preferencia ``tests/test_js_*.py`` que verifique el JS emitido).
