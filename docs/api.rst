API Reference
=============

Application
-----------

.. automodule:: iskg.app
   :members:
   :undoc-members:
   :show-inheritance:

Base Widget
-----------

.. automodule:: iskg.base
   :members:
   :undoc-members:
   :show-inheritance:

Widget Controls
---------------

.. automodule:: iskg.widgets._controls
   :members:
   :undoc-members:
   :show-inheritance:

Widget Display
--------------

.. automodule:: iskg.widgets._display
   :members:
   :undoc-members:
   :show-inheritance:

Widget Containers
-----------------

.. automodule:: iskg.widgets._containers
   :members:
   :undoc-members:
   :show-inheritance:

Widget Layout
-------------

.. automodule:: iskg.widgets._layout
   :members:
   :undoc-members:
   :show-inheritance:

Widget Text
-----------

.. automodule:: iskg.widgets._text
   :members:
   :undoc-members:
   :show-inheritance:

Widget Data
-----------

.. automodule:: iskg.widgets._data
   :members:
   :undoc-members:
   :show-inheritance:

Widget Canvas
-------------

.. automodule:: iskg.widgets._canvas
   :members:
   :undoc-members:
   :show-inheritance:

Widget Menus
------------

.. automodule:: iskg.widgets._menus
   :members:
   :undoc-members:
   :show-inheritance:

Widget Charts
-------------

.. automodule:: iskg.widgets._charts
   :members:
   :undoc-members:
   :show-inheritance:

.. automodule:: iskg.widgets._charts2
   :members:
   :undoc-members:
   :show-inheritance:

Widget Log
----------

.. automodule:: iskg.widgets._logview
   :members:
   :undoc-members:
   :show-inheritance:

Widget Datetime
---------------

.. automodule:: iskg.widgets._datetime
   :members:
   :undoc-members:
   :show-inheritance:

Widget Dialogs
--------------

.. automodule:: iskg.widgets._dialogs
   :members:
   :undoc-members:
   :show-inheritance:

Widget Misc
-----------

.. automodule:: iskg.widgets._misc
   :members:
   :undoc-members:
   :show-inheritance:

Widget Advanced Editors
-----------------------

.. automodule:: iskg.widgets._advanced
   :members:
   :undoc-members:
   :show-inheritance:

Widget Pickers
--------------

.. automodule:: iskg.widgets._pickers
   :members:
   :undoc-members:
   :show-inheritance:

Widget Composites
-----------------

.. automodule:: iskg.widgets._composites
   :members:
   :undoc-members:
   :show-inheritance:

Widget Toolbar
--------------

.. automodule:: iskg.widgets._toolbar
   :members:
   :undoc-members:
   :show-inheritance:

Widget Extras
-------------

.. automodule:: iskg.widgets._extras
   :members:
   :undoc-members:
   :show-inheritance:

Widget Files
------------

.. automodule:: iskg.widgets._files
   :members:
   :undoc-members:
   :show-inheritance:

Template & Bridge
-----------------

.. automodule:: iskg.template
   :members:
   :undoc-members:
   :show-inheritance:

Theme
-----

.. automodule:: iskg.theme
   :members:
   :undoc-members:
   :show-inheritance:

Themes
------

.. automodule:: iskg.themes
   :members:
   :undoc-members:
   :show-inheritance:

Styles
------

.. automodule:: iskg.styles
   :members:
   :undoc-members:
   :show-inheritance:

User styles (JSON store)
------------------------

.. automodule:: iskg.styles_store
   :members:
   :undoc-members:
   :show-inheritance:

Fonts
-----

.. automodule:: iskg.fonts
   :members:
   :undoc-members:
   :show-inheritance:

Custom CSS
==========

ISKG renderiza cada widget como un elemento HTML con clases ``iskg-*``.
**Los nombres de clases de Python nunca aparecen en el DOM**: no existen las
etiquetas ``<HBox>`` ni ``<Label>``, así que un selector como
``#panel HBox`` no matchea nada — hay que usar las clases CSS o el id del
elemento.

**Contenedores.** ``Frame``, ``Box``, ``HBox`` y ``VBox`` comparten la
clase ``iskg-frame``. ``Frame`` se renderiza decorado::

    <div id="iw1" class="iskg-frame">...</div>

``Box``/``HBox``/``VBox`` — contenedores de layout, no paneles decorativos —
son **planos por defecto** (``flat=True``), así que se renderizan como::

    <div id="iw2" class="iskg-frame iskg-frame-flat">...</div>

(sin borde, fondo, sombra ni línea ``::before``; pasa ``flat=False`` para
devolver el chrome a una caja). Los demás contenedores tienen clase propia:

- ``ScrolledFrame`` → ``.iskg-scrollframe``
- ``Notebook`` → ``.iskg-notebook``
- ``PanedWindow`` → ``.iskg-panedwindow``
- ``Modal`` → ``.iskg-modal``
- ``Card`` → ``.iskg-card``
- ``ToolBar`` → ``.iskg-toolbar``
- ``Separator`` → ``.iskg-hsep``
- ``Spacer`` → ``.iskg-spacer``

**Widgets frecuentes:**

- ``Label`` → ``.iskg-label``, ``Button`` → ``.iskg-btn``,
  ``Entry`` → ``.iskg-entry``, ``Text`` → ``.iskg-text``
- ``CheckBox`` → ``.iskg-check-wrap``,
  ``RadioButton`` → ``.iskg-radio-wrap``,
  ``ToggleSwitch`` → ``.iskg-toggle-wrap``,
  ``ComboBox`` → ``.iskg-cb-wrap``
- ``Slider`` → ``.iskg-slider``, ``ProgressBar`` → ``.iskg-progress-wrap``
- ``TreeView`` → ``.iskg-tree``, ``DataGrid`` → ``.iskg-datagrid``,
  ``ListBox`` → ``.iskg-listbox``

**Ids.** Los ids del DOM son autogenerados (``iw1``, ``iw2``, ...); el kwarg
``id=`` no los cambia. Para seleccionar un widget concreto usa su propiedad
:attr:`~iskg.base.Widget.widget_id`:

.. code-block:: python

    panel = Frame(text="Panel derecho")
    css = f"#{panel.widget_id} .iskg-frame {{ box-shadow: none; }}"

**Inyección.** El CSS propio va en ``Application(extra_css=...)``, que lo
inserta como bloque ``<style>`` en el documento:

.. code-block:: python

    app = Application(
        "MiApp",
        extra_css="""
            .iskg-frame { border: none; box-shadow: none; }
            .iskg-frame::before { display: none; }
        """,
    )

Reactivity (hot updates)
========================

ISKG refleja los cambios de propiedades en el DOM **sin recrear el widget**,
por capas:

1. **Estilos** (capa base ``_render_style_update_js``): cualquier prop en
   ``_CONFIG_TO_CSS`` se aplica en caliente para *todos* los widgets vía
   ``iskg_set_style`` — ``fg``/``color``, ``bg``/``background``,
   ``font_size``/``font_family``/``font_weight``, ``width``, ``height``,
   ``margin``, ``padding``, ``border_*``, ``opacity``, ``text_align``,
   ``flex``, ``gap``, etc.
2. **Atributos** (``_render_attr_update_js``): los flags de estado
   ``disabled``/``readonly`` se reflejan para todos los widgets vía
   ``iskg_set_enabled``/``iskg_set_readonly``. Ambos *borran* el atributo
   cuando el flag se limpia (``setAttribute(attr, "")`` lo dejaría presente,
   y un input con ``readonly=""`` sigue bloqueando el teclado). Las clases de
   estado (``iskg-readonly``, ``iskg-invalid``) viajan en ``data-iskg-class``
   y el puente las fusiona en ``classList`` al cargar: HTML se queda con el
   primer ``class`` de la etiqueta.
3. **Visibilidad**: el setter ``visible`` usa ``iskg_set_visible``. Si el
   widget estaba oculto desde el arranque, ``Frame(skip_hidden=True)``
   (default) lo omite del HTML y no hay elemento que alternar: en ese caso
   ``show()`` sondea el DOM y vuelve a renderizar el ancestro montado más
   profundo (``iskg_replace_widget`` + re-enganche de los handlers de la
   subárbol), insertando el widget. ``config(visible=...)`` sigue el mismo
   camino, así que ``hidden`` queda sincronizado con el DOM.
4. **Por widget** (``_render_update_js``): props semánticas — ``text``
   (Button/Entry/Label/Text/RichText/IconLabel/StatusBar), ``value``
   (Slider/SpinBox/ProgressBar/LEDDisplay/RadialGauge), ``checked``
   (CheckBox/RadioButton/ToggleSwitch), ``values``/``current`` (ComboBox),
   ``color``/``active``/``size``/``label`` (IndicatorLED), ``src`` (ImageBox),
   etc.

Los cambios **estructurales** — ``add()``/``remove()`` de hijos,
``replace_child(old, new)``/``swap(a, b)`` (que conservan e intercambian
la celda de grid o el side de pack del hijo) y
``pack()``/``grid()``/``place()`` cuando alteran el markup — re-renderizan
el subárbol del contenedor con ``iskg_replace_widget`` y re-enganchan el JS
de toda la subárbol (los handlers de los hermanos no se pierden). No hay
re-render cuando no hay ventana (la construcción espera a ``build_html()``)
ni cuando el HTML no cambia (un ``pack()`` repetido con los mismos
argumentos).

``add()`` acepta además ``expand=True`` para estirar el hijo hasta llenar el
espacio sobrante del contenedor (el mismo efecto que
``child.pack(expand=True)``, fusionado con el layout pack existente en vez de
resetearlo): un ``Frame`` ya puede distribuir la altura entre sus hijos sin
cambiarlo a ``VBox``.

Si una prop no tiene camino incremental, el escape hatch es
``Widget.rerender()``, que reemplaza el DOM y re-engancha el JS de
inicialización. El contrato completo de ``_sync``/``rerender`` (aplazado,
agrupado con ``sync_batch`` y deduplicado) está en :doc:`bridge`; los
tests viven en ``tests/test_roadmap_improvements.py``,
``tests/test_sync_dedup.py`` y ``tests/test_show_mount.py``.

El sync tiene además un **dedup**: si el JS generado es idéntico al último
emitido no se vuelve a enviar, para no evaluar el mismo update en cada
tick. Cuando el DOM cambió **por fuera de Python** — el usuario editó un
``Entry`` y Python quiere restaurar el mismo valor, o manipulaste el DOM
con ``execute_js()`` — el dedup descartaría la re-emisión legítima y el
DOM seguiría con el valor ajeno: el escape hatch es
``Widget.force_sync()``, que invalida el dedup y fuerza el próximo envío
aunque el valor no haya cambiado (:class:`iskg.base.Widget`;
``rerender()`` sigue siendo el caso bruto, para cuando hay que sustituir
el elemento entero).


Events
======

Hay tres niveles de eventos, de más concreto a más general:

1. **Por widget** — ``widget.bind(event, cb)`` (ver :class:`iskg.base.Widget`):
   se adjunta a un solo widget, el callback reemplaza al anterior
   (``unbind`` lo desliga). Es el nivel para ``click``, ``change``,
   ``input``, ``keypress``... El payload es el del evento del widget.

2. **De ventana** — ``app.bind(event, cb)`` (ver
   :meth:`iskg.app.Application.bind`): dispara con independencia de qué
   widget tenga foco o de si el cursor está sobre el chrome de la página.
   Acepta atajos de tecla en sintaxis tkinter (``<Control-s>``,
   ``<KeyRelease-Enter>``...; un mismo shortcut se *reemplaza*) y, desde
   0.4.54, eventos de ventana: ``resize`` (alias ``<Configure>``),
   ``focus``/``blur`` (foco nativo de la ventana), ``mousemove``,
   ``mousedown``, ``mouseup``, ``click``, ``dblclick``, ``wheel`` (alias
   ``<MouseWheel>``), ``focusin``/``focusout`` (qué widget ganó/perdió el
   foco DOM). Los de ventana **acumulan** callbacks. Payloads: ``resize`` →
   ``width``/``height``; ratón → ``x``/``y``/``button`` + ``widget`` (id del
   widget más cercano al cursor, ``""`` sobre el chrome); ``wheel`` añade
   ``deltaX``/``deltaY``; ``focusin``/``focusout`` → solo ``widget``;
   ``focus``/``blur`` → vacío. Los listeners del lado JS se adjuntan bajo
   demanda: sin bindings no hay tráfico al bridge, y ``mousemove`` se
   coalesce a un evento por animation frame. Con multi-ventana (0.4.73)
   ``app.bind`` cubre la ventana principal; en una secundaria usa
   ``win.bind`` (ver *Multi-window* abajo).

   .. code-block:: python

       @app.bind("<Configure>")
       def on_resize(data):
           print(data["width"], data["height"])

       @app.bind("wheel")
       def on_wheel(data):
           print(data["deltaY"], data["widget"])

3. **Observador global** — ``app.bind_all(event, cb)`` (ver
   :meth:`iskg.app.Application.bind_all`): paridad con ``root.bind_all``
   de Tk. Observa los eventos de *cualquier* widget (aunque no hayas hecho
   ``widget.bind``), acumula callbacks y se ejecuta **después** del handler
   del propio widget, con el estado ya actualizado. El payload añade
   ``"widget"`` con el id del emisor (``{"widget": "iw3", ...}``). Solo
   pasan los eventos que los widgets emiten de verdad: las fuentes pseudo
   (atajos globales, eventos de ventana) se descartan — para ellas está
   ``app.bind``. Útil para logging/telemetría sin tocar cada widget.

   .. code-block:: python

       @app.bind_all("click")
       def log_click(data):
           print(data["widget"], "clicked at", data.get("x"), data.get("y"))


Multi-window (0.4.73)
----------------------

La ventana principal sigue siendo el propio ``Application`` (``Window``
sigue siendo alias de ``Application``): para abrir *ventanas adicionales*
del sistema operativo está
:meth:`iskg.app.Application.create_window`, que devuelve un
:class:`iskg.app.AppWindow` con su propio subárbol de widgets, sus
propios eventos de ventana y su propia geometría.

.. code-block:: python

    from iskg import Application, Frame, Label

    app = Application("Main")
    app.add(Label("contenido principal"))

    inspector = app.create_window(
        title="Inspector", width=400, height=600,
        widgets=[Frame(parent=None)],  # widgets raíz de ESA ventana
    )
    inspector.add(Label("solo vive en la ventana Inspector"))

    @inspector.bind("resize")
    def on_resize(data):
        print("inspector:", data["width"], data["height"])

    app.run()

Comportamiento:

* **Enrutado por widget**: cada widget conoce su ventana
  (``Widget._win``) y su JS (``_sync``, ``rerender``, ``execute_js``) va
  solo a ella. Los eventos del bridge vuelven por id de widget a través
  del ``js_api`` compartido, así que ``widget.bind``/``app.bind_all``
  funcionan igual en todas las ventanas.
* **Añade los widgets antes de materializar**: pásalos en ``widgets=`` o
  añádelos antes de ``run()``. ``create_window`` *mientras corre* la app
  materializa al momento — pywebview solo crea ventanas dinámicas desde
  un hilo no-main, que es donde corren los callbacks de ISKG
  (``command``, ``bind``, ``after``).
* **Eventos de ventana con scope**: ``app.bind("resize", ...)`` es de la
  ventana principal; en una secundaria usa ``win.bind(...)``. Los atajos
  de tecla globales, el tema y el CSS inyectado se broadcastean a todas
  las ventanas.
* **Ciclo de vida**: cerrar una secundaria no cierra la app;
  ``win.close()`` la cierra desde Python, ``win.closed`` refleja el
  estado y el JS posterior se descarta. ``app.quit()`` cierra todo.
* Las propiedades ``title``/``x``/``y``/``width``/``height``/``on_top``/
  ``fullscreen`` se leen en vivo tras materializar y se aplican
  inmediatamente (``resize``/``move`` nativos).


Debugging
---------

.. automodule:: iskg.debug
   :members:
   :undoc-members:
   :show-inheritance:

Layout & metrics
----------------

.. automodule:: iskg.metrics
   :members:
   :undoc-members:
   :show-inheritance:

I18n
----

.. automodule:: iskg.i18n
   :members:
   :undoc-members:
   :show-inheritance:

Validation
----------

.. automodule:: iskg.validation
   :members:
   :undoc-members:
   :show-inheritance:

Variables
----------

.. automodule:: iskg.vars
   :members:
   :undoc-members:
   :show-inheritance:
