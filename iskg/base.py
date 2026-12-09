"""Base Widget class with layout engines (pack/grid/place), event bindings,
style rendering, and widget tree management."""

from __future__ import annotations

import contextlib
import difflib
import json
import warnings
from collections.abc import Callable, Sequence
from typing import Any

_counter: list[int] = [0]

# Stack of active layout containers (Box/HBox/VBox entered via ``with``). When a
# widget is created without an explicit ``parent``, it is automatically parented
# to the top of this stack. This enables a declarative, indentation-based layout
# style without passing ``parent=`` everywhere.
_LAYOUT_STACK: list = []


def current_layout() -> Any | None:
    return _LAYOUT_STACK[-1] if _LAYOUT_STACK else None


def _new_id() -> str:
    _counter[0] += 1
    return f"iw{_counter[0]}"


def _dump_value(value: Any) -> Any:
    """Sanitise a config value for :meth:`Widget.dump`.

    Keeps JSON-friendly primitives as-is (truncating long strings),
    caps lists/tuples, and falls back to ``repr()`` for callables or any
    other non-serialisable object so ``json.dumps(widget.dump())`` never
    raises.
    """
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value if len(value) <= 160 else f"{value[:160]}…"
    if isinstance(value, (list, tuple)):
        items = [_dump_value(v) for v in list(value)[:12]]
        if len(value) > 12:
            items.append(f"…({len(value) - 12} more)")
        return items
    return repr(value)


def _call_callback_safely(callback: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
    """Call a user callback, logging any exception instead of suppressing it.

    This replaces ``contextlib.suppress(Exception)`` patterns to ensure
    user code errors are visible for debugging while not crashing the app.

    Args:
        callback: The callable to invoke.
        *args: Positional arguments to pass to the callback.
        **kwargs: Keyword arguments to pass to the callback.
    """
    try:
        callback(*args, **kwargs)
    except Exception as exc:
        import sys

        print(
            f"[ISKG:callback] {callback.__qualname__ if hasattr(callback, '__qualname__') else repr(callback)} raised: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )


#: Padding accepted by :meth:`Widget.pack` / :meth:`Widget.grid`: either one
#: value applied to both sides, or a tkinter-style ``(before, after)`` sequence.
PadValue = int | Sequence[int]


def _pad_pair(value: Any) -> tuple[int, int]:
    """Normalise padding to ``(left/top, right/bottom)`` pixels.

    ``5`` → ``(5, 5)`` (the historical behaviour), ``(8, 4)`` → ``(8, 4)``,
    ``0`` / ``None`` / malformed → ``(0, 0)``. Accepts lists as well as
    tuples so values coming from JSON-ish config round-trip.
    """
    if isinstance(value, (tuple, list)):
        if not value:
            return (0, 0)
        first = int(value[0])
        second = int(value[1]) if len(value) > 1 else first
        return (first, second)
    if value is None:
        return (0, 0)
    try:
        number = int(value)
    except (TypeError, ValueError):
        return (0, 0)
    return (number, number)


def _pad_css(axis: str, value: Any) -> str:
    """Render ``margin-*`` declarations for a ``padx``/``pady`` value.

    ``axis`` is ``"x"`` (left/right) or ``"y"`` (top/bottom). Returns ``""``
    for zero padding so widgets without explicit padding keep inheriting any
    class-level padding (an inline ``padding:0`` would otherwise clobber it).

    Emitted as ``margin`` — tkinter semantics: space *around* the widget.
    Emitted as ``padding`` it would land *inside* the border-box of
    fixed-size widgets (buttons have a fixed height) and create no visual
    spacing at all.
    """
    first, second = _pad_pair(value)
    if not first and not second:
        return ""
    if axis == "x":
        return f"margin-left:{first}px;margin-right:{second}px;"
    return f"margin-top:{first}px;margin-bottom:{second}px;"


#: tkinter keysym → DOM ``KeyboardEvent.key``/``code`` aliases. Mirrors
#: ``window.iskg_key_aliases`` in :data:`iskg.template.BRIDGE_JS`; the
#: ``tests/test_js_keyboard.py`` suite fails if the two drift apart.
_KEY_ALIASES: dict[str, str] = {
    "return": "enter",
    "kp_enter": "enter",
    "enter": "enter",
    "esc": "escape",
    "escape": "escape",
    "space": " ",
    "spacebar": " ",
    "prior": "pageup",
    "page_up": "pageup",
    "next": "pagedown",
    "page_down": "pagedown",
    "del": "delete",
    "back_space": "backspace",
    "control_l": "control",
    "control_r": "control",
    "shift_l": "shift",
    "shift_r": "shift",
    "alt_l": "alt",
    "alt_r": "alt",
    "meta_l": "meta",
    "meta_r": "meta",
    "minus": "-",
    "equal": "=",
    "comma": ",",
    "period": ".",
    "slash": "/",
    "semicolon": ";",
    "quote": "'",
    "bracketleft": "[",
    "bracketright": "]",
    "backslash": "\\",
    "grave": "`",
}


def _norm_key(key: Any) -> str:
    """Normalise a tkinter keysym or a DOM key/code for comparison."""
    if key is None:
        return ""
    s = str(key).lower()
    return _KEY_ALIASES.get(s, s)


def _key_matches(key_filter: Any, payload: Any) -> bool:
    """Does a bridge key payload satisfy a tkinter-style key filter?"""
    if not key_filter:
        return True
    if not isinstance(payload, dict):
        return False
    wanted = _norm_key(key_filter)
    return _norm_key(payload.get("key")) == wanted or _norm_key(payload.get("code")) == wanted


_CONFIG_TO_CSS: list[tuple[str, str, bool]] = [
    ("padding", "padding", True),
    ("bg", "background", False),
    ("background", "background", False),
    ("fg", "color", False),
    ("foreground", "color", False),
    ("font-size", "font-size", True),
    ("font-family", "font-family", False),
    ("font-weight", "font-weight", False),
    ("border-color", "border-color", False),
    ("border-width", "border-width", True),
    ("border-radius", "border-radius", True),
    ("opacity", "opacity", False),
    ("text-align", "text-align", False),
    ("margin", "margin", True),
    ("cursor", "cursor", False),
    ("width", "width", True),
    ("height", "height", True),
    ("min-width", "min-width", True),
    ("min-height", "min-height", True),
    ("max-width", "max-width", True),
    ("max-height", "max-height", True),
    ("flex", "flex", False),
    ("overflow", "overflow", False),
    ("overflow-x", "overflow-x", False),
    ("overflow-y", "overflow-y", False),
    ("gap", "gap", True),
    ("order", "order", False),
    ("align-self", "align-self", False),
    ("justify-self", "justify-self", False),
    ("align-items", "align-items", False),
    ("justify-content", "justify-content", False),
    ("inset", "inset", True),
    ("top", "top", True),
    ("right", "right", True),
    ("bottom", "bottom", True),
    ("left", "left", True),
    ("object-fit", "object-fit", False),
    ("aspect-ratio", "aspect-ratio", False),
    ("z-index", "z-index", False),
    ("transform", "transform", False),
    ("transition", "transition", False),
    ("white-space", "white-space", False),
    ("text-overflow", "text-overflow", False),
    ("line-height", "line-height", False),
]

_PX_KEYS: set[str] = {k for k, _, px in _CONFIG_TO_CSS if px}


# Expected Python types for well-known config keys. Keys not listed here are
# accepted as-is. `None` is always allowed (means "unset"/inherit).
# Note: width/height are intentionally NOT type-checked strictly because they
# accept CSS strings too ("95%", "10px"), which the widgets rely on.
_CONFIG_TYPE_SPECS: dict[str, type | tuple[type, ...]] = {
    "visible": bool,
    "text": str,
    "disabled": bool,
    "hidden": bool,
}


def _validate_config_type(key: str, val: Any) -> None:
    """Raise ``TypeError`` if ``val`` has an unexpected type for ``key``."""
    spec = _CONFIG_TYPE_SPECS.get(key)
    if spec is None or val is None:
        return
    if not isinstance(val, spec):
        expected = spec if isinstance(spec, tuple) else (spec,)
        names = " or ".join(t.__name__ for t in expected)
        raise TypeError(f"{key!r} expects {names}, got {type(val).__name__}")


def _validate_css_value(key: str, val: Any) -> None:
    if key in _PX_KEYS and val is not None and val != "" and isinstance(val, str):
        cleaned = val.strip()
        if cleaned and not any(c.isdigit() for c in cleaned):
            warnings.warn(
                f"Numeric CSS key '{key}' received non-numeric string {val!r}. "
                f"Expected a number (e.g. 10) or mixed string (e.g. '10px 5px').",
                stacklevel=3,
            )


# Canonical config keys used across widgets, for typo detection in
# ``__init__`` / ``config()`` (see ``_warn_unknown_config_key``).
_WIDGET_CONFIG_KEYS = frozenset(
    {
        "active",
        "anchor",
        "autoscroll",
        "checked",
        "class",
        "color",
        "columns",
        "command",
        "current",
        "cursor",
        "date",
        "delay",
        "digits",
        "disabled",
        "editable",
        "expand",
        "fit",
        "flat",
        "flex",
        "font",
        "font-family",
        "font-size",
        "font-weight",
        "format",
        "foreground",
        "from",
        "gridlines",
        "group",
        "height",
        "hidden",
        "icon",
        "icon_size",
        "id",
        "items",
        "justify",
        "label",
        "max",
        "maxlength",
        "max_lines",
        "max_pts",
        "menu",
        "military",
        "min",
        "name",
        "orient",
        "padding",
        "placeholder",
        "propagate",
        "readonly",
        "rows",
        "seconds",
        "sections",
        "selected",
        "show_timestamp",
        "show_toolbar",
        "show_value",
        "size",
        "smooth",
        "src",
        "state",
        "step",
        "style",
        "takefocus",
        "text",
        "textvariable",
        "to",
        "tooltip",
        "units",
        "value",
        "values",
        "variable",
        "visible",
        "width",
        "wrap",
        "wraplength",
        "y_max",
        "y_min",
    }
)

_KNOWN_CONFIG_KEYS = frozenset({css_k for css_k, _, _ in _CONFIG_TO_CSS} | _WIDGET_CONFIG_KEYS)

# Bridge event names the JS side emits through ``iskg_bridge_event(...)`` —
# the literals found in ``iskg/`` plus the values delivered through the
# documented dynamic sites (the key-binding wrapper's ``keypress``/
# ``keyrelease``, MdiSubWindow titlebar ``minimize``/``maximize``, Calendar
# ``prev_year``/``next_year``). ``tests/test_base.py::TestBindUnknownEvent``
# keeps this in sync with the sources. ``Widget.bind`` warns when asked for
# a name nothing ever emits, instead of registering a callback that can
# never fire (ACTUAL.md, limitación conocida #1). Names that only reach
# ``Application`` (``js-error``, ``tabnext``/``tabprev``, ``global``/``key``,
# window events) are intentionally absent.
_KNOWN_BRIDGE_EVENTS = frozenset(
    {
        "action",
        "animation_end",
        "breakpoint",
        "browse",
        "celledit",
        "change",
        "clear",
        "click",
        "close",
        "command",
        "contextcmd",
        "contextmenu",
        "done",
        "down",
        "drop",
        "enter",
        "focus",
        "goto",
        "input",
        "keypress",
        "keyrelease",
        "longpress",
        "maximize",
        "minimize",
        "move",
        "nav",
        "navigate",
        "next",
        "next_window",
        "next_year",
        "open",
        "pagechange",
        "pick",
        "pinch",
        "prev",
        "prev_year",
        "query",
        "remove",
        "resize",
        "result",
        "run",
        "select",
        "set",
        "submit",
        "swipe",
        "tick",
        "up",
    }
)


def _warn_unknown_config_key(k: str, key: str) -> None:
    """Warn when a config key looks like a typo of a known widget property.

    ISKG intentionally accepts any key (for flexible inline CSS), so we only
    warn for *unknown* keys that are very close to a known property (e.g.
    ``textt`` -> ``text``, ``widht`` -> ``width``), never for arbitrary CSS.
    """
    if key.startswith("--"):
        return
    candidate = key[:-1] if key.endswith("-") else key
    if candidate in _KNOWN_CONFIG_KEYS:
        return
    if "-" in key:
        return
    matches = difflib.get_close_matches(candidate, _KNOWN_CONFIG_KEYS, n=1, cutoff=0.8)
    if matches:
        warnings.warn(
            f"Unknown widget config key {k!r}; did you mean {matches[0]!r}?",
            stacklevel=3,
        )


def _css_size(value) -> str:
    """Convert a width/height value to a CSS size string.

    Accepts int (pixels), str ("50%", "auto", "100px", etc.), or None.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        v = value.strip()
        if v == "":
            return ""
        if v.endswith("px") or v.endswith("%") or v in ("auto", "inherit", "initial"):
            return v
        # Bare number string -> pixels
        try:
            return f"{int(v)}px"
        except ValueError:
            return v
    return f"{int(value)}px"


class Widget:
    """Base class for all ISKG widgets.

    Manages widget identity, parent-child tree, layout configuration,
    style rendering, event bindings, and bridge communication with the
    JavaScript frontend.

    Every concrete widget (Button, Label, Frame, etc.) inherits from this class.

    Configuration kwargs and ``.config()`` accept any key. Underscores in keys
    are converted to hyphens. Common CSS keys (``fg``, ``bg``, ``font_size``,
    ``padding``, ``margin``, ``flex``, ``overflow``, etc.) from
    ``_CONFIG_TO_CSS`` are automatically mapped to inline styles. Keys starting
    with ``--`` are treated as CSS custom properties.

    Subclasses that take a ``text`` (or comparable) parameter as the
    second positional argument may set the class attribute
    ``_FIRST_POSITIONAL_AS_TEXT = True`` to opt into the
    ``Label("text")``-style call: any first positional string is moved
    into ``text="..."`` automatically. Subclasses that genuinely need a
    different first-positional contract (e.g. ``Container`` widgets with
    ``text`` as a frame title) should leave it as ``False``.
    """

    _FIRST_POSITIONAL_AS_TEXT = False

    #: Config keys whose value is a CSS class toggled on the widget's own
    #: element, e.g. ``{"flat": "iskg-frame-flat"}`` on :class:`Frame`.
    #: Lets ``widget.config(flat=True)`` restyle without re-rendering.
    _CLASS_TOGGLE_KEYS: dict[str, str] = {}

    def __init__(self, parent: Widget | None = None, **kwargs: Any) -> None:
        # Inherit / set up state before normal param processing so
        # ``__init_subclass__`` hooks (if any) can override behaviour.
        self._id: str = _new_id()
        self._parent: Widget | None = None
        self._children: list[Widget] = []
        self._config_dict: dict[str, Any] = {}
        self._layout_mode: str | None = None
        self._layout_info: dict[str, Any] = {}
        self._bindings: dict[str, Callable] = {}
        self._key_bindings: list[dict[str, Any]] = []
        self._destroyed: bool = False
        self._app: Any = None
        # AppWindow that owns this subtree (None = the main window). Set by
        # Application.create_window()/AppWindow.add() so _eval_js routes JS
        # to the right native window (multi-window, 0.4.73).
        self._win: Any = None
        self._textvariable: Any = None
        self._variable: Any = None
        self._last_sync_js: str = ""
        self._last_style_css: str | None = None
        self._context_menu: Any = None
        self._context_show: bool = False
        self._dnd_target: bool = False
        self._dnd_role: str = ""
        self._undo_stack: Any = None
        self._gestures: dict[str, Any] = {}

        for k, v in kwargs.items():
            key = k.replace("_", "-")
            if key == "state":
                self._set_state(v)
            elif key == "disabled":
                self._set_flag("disabled", bool(v))
            elif key == "readonly":
                self._set_flag("readonly", bool(v))
            elif key == "app":
                # Public attachment (iskg-fix.md #8): without this branch
                # the application object leaked into _config_dict as an
                # arbitrary "config key".
                self.app = v
            elif key == "font":
                self._set_font(v)
            elif key in ("textvariable", "text-variable"):
                self._textvariable = v
                self._config_dict["textvariable"] = v
                if v is not None:
                    v._widgets.append(self)
            elif key in ("variable",):
                self._variable = v
                self._config_dict["variable"] = v
                if v is not None:
                    v._widgets.append(self)
            elif key == "tooltip":
                self._config_dict["tooltip"] = str(v) if v else ""
            else:
                _warn_unknown_config_key(k, key)
                _validate_config_type(k, v)
                self._config_dict[key] = v

        if parent is None and _LAYOUT_STACK:
            parent = _LAYOUT_STACK[-1]
        if parent is not None:
            parent.add(self)

    @classmethod
    def _swap_first_positional_str(
        cls, args: tuple[Any, ...], kwargs: dict[str, Any]
    ) -> tuple[tuple[Any, ...], dict[str, Any]]:
        """Detect the common tkinter/Qt ``Label("text")`` / ``Button("text")``
        call style and reorder the first positional string into
        ``text="..."``.

        Subclasses with a different first-positional contract should
        override ``__init__`` and avoid invoking this helper.
        """
        if args and isinstance(args[0], str) and "text" not in kwargs:
            kwargs = {**kwargs, "text": args[0]}
            args = args[1:]
        return args, kwargs

    @property
    def widget_id(self) -> str:
        """Unique identifier for this widget instance."""
        return self._id

    @property
    def parent(self) -> Widget | None:
        """Parent widget, or None if this is a root widget."""
        return self._parent

    @property
    def app(self) -> Any:
        """The Application instance this widget belongs to, or None.

        Resolves through the parent chain: only root widgets usually hold
        the reference directly, descendants inherit it from their parent.
        """
        if self._app:
            return self._app
        if self._parent:
            return self._parent.app
        return None

    @app.setter
    def app(self, app: Any) -> None:
        """Attach this widget to *application* (pass ``None`` to detach).

        The public way to hand the application to a widget — the clean
        replacement for assigning the private ``widget._app`` directly,
        which custom containers had to do because the getter was
        read-only (iskg-fix.md, defecto #8)::

            class MyWindow(Frame):
                def __init__(self, app):
                    super().__init__(app=app)   # or: self.app = app

        Only the reference is set: registering the widget for rendering
        and bridge events stays ``Application.add(widget)``'s job.
        Children resolve the app through the parent chain, so assigning
        it on the root of a subtree is enough.
        """
        self._app = app

    def add(self, child: Widget, *, expand: bool = False) -> Widget:
        """Add a child widget to this widget's children list and return it.

        If the child is already present, this is a no-op — except that
        ``expand`` is still applied, so ``container.add(child, expand=True)``
        works both for a fresh child and for one created with
        ``parent=container``.

        Args:
            child: widget to append to this container's children.
            expand: lay the child out to fill the container's extra space,
                equivalent to ``child.pack(expand=True)`` — an existing pack
                layout keeps its ``side``/``fill``/padding, and children
                already laid out with :meth:`grid` or :meth:`place` are left
                alone. Without it a plain :class:`~iskg.widgets.Frame`
                stacks its children at their natural size and there is no
                way to ask for more (iskg-fix.md, defectos #1 y #2).

        Returns:
            The *child*, so calls can be chained — the same contract as
            ``Box.add()`` and ``Application.add()`` (iskg-fix.md, defecto
            #10).

        With a live window the container's subtree is re-rendered so the new
        child actually shows up in the DOM (iskg-fix.md, defecto #4).
        """
        if expand:
            self._apply_expand(child)
        if child in self._children:
            return child
        child._parent = self
        self._children.append(child)
        app = self.app
        if app is not None:
            from .app import _HANDLERS

            child._app = app
            for _, w in child._collect_widgets():
                w._app = app
                if isinstance(w, Widget):
                    _HANDLERS[w._id] = w._handle_bridge_event
        if not child._destroyed:
            self._remount_subtree()
        return child

    def _apply_expand(self, child: Widget) -> None:
        """Lay *child* out to fill this container's extra space.

        Merges into an existing pack layout instead of resetting it — a bare
        ``child.pack(expand=True)`` would restore the default ``side``,
        ``fill`` and padding — and leaves ``grid()``/``place()`` children
        untouched (those layouts stretch via ``sticky``/explicit size, and
        clobbering them would silently drop the user's positioning).
        """
        if child._layout_mode == "pack":
            li = child._layout_info
            if li.get("expand"):
                return
            child.pack(
                side=li.get("side", "top"),
                fill=li.get("fill", "none"),
                expand=True,
                padx=li.get("padx", 0),
                pady=li.get("pady", 0),
                anchor=li.get("anchor", "nw"),
            )
        elif child._layout_mode is None:
            child.pack(expand=True)

    def remove(self, child: Widget) -> None:
        """Remove a child widget from this widget's children list.

        Re-renders the container so the child leaves the DOM too, unless the
        child was already destroyed — ``destroy()`` removes its element itself
        via ``iskg_cleanup`` and would otherwise pay for a full re-render.
        """
        if child in self._children:
            self._children.remove(child)
            child._parent = None
            if not child._destroyed:
                self._remount_subtree()

    def replace_child(self, old: Widget, new: Widget) -> Widget:
        """Replace *old* with *new* in place, keeping the child's slot.

        The new widget takes over *old*'s position in the children list
        **and** its layout — ``pack``/``grid``/``place`` mode and
        parameters, so it lands in the same grid cell or pack side — which
        is what ``remove()`` + ``add()`` cannot do: that sequence appends
        at the end and drops the layout (iskg-fix.md, defecto #14).

        Args:
            old: direct child to replace.
            new: widget taking its place. If it currently belongs to
                another container it is detached from it first; its own
                visibility (``hidden``) state is kept as configured.

        Returns:
            *new*, same chaining contract as :meth:`add`.

        Raises:
            ValueError: *old* is not a direct child of this widget, or
                *new* already is one (the splice would list it twice).

        Re-renders the container's subtree in the DOM, like :meth:`add`.
        """
        if old not in self._children:
            raise ValueError(f"replace_child: {old._id} is not a child of {self._id}")
        if old is new:
            return new
        if new in self._children:
            raise ValueError(f"replace_child: {new._id} is already a child of {self._id}")
        if new._parent is not None and new._parent is not self:
            new._parent.remove(new)
        idx = self._children.index(old)
        # The slot travels with the layout: copy (not alias) so later
        # grid()/pack() calls on either widget don't cross-contaminate.
        new._layout_mode = old._layout_mode
        new._layout_info = dict(old._layout_info)
        self._children[idx] = new
        new._parent = self
        old._parent = None
        app = self.app
        if app is not None:
            from .app import _HANDLERS

            new._app = app
            for _, w in new._collect_widgets():
                w._app = app
                if isinstance(w, Widget):
                    _HANDLERS[w._id] = w._handle_bridge_event
        if not new._destroyed:
            self._remount_subtree()
        return new

    def swap(self, first: Widget, second: Widget) -> None:
        """Exchange two direct children of this widget.

        Both the position in the children list **and** the layout slot
        (``pack``/``grid``/``place`` mode and parameters) travel with each
        widget: after ``swap(a, b)`` widget *a* renders where *b* was —
        grid cells and pack sides are exchanged, not just the DOM order
        (iskg-fix.md, defecto #14). Visibility (``hidden``) stays with
        each widget.

        Args:
            first: a direct child of this widget.
            second: another direct child of this widget.

        Raises:
            ValueError: either widget is not a direct child of this
                widget. Swapping a widget with itself is a no-op.

        Re-renders the container's subtree in the DOM, like :meth:`add`.
        """
        if first not in self._children:
            raise ValueError(f"swap: {first._id} is not a child of {self._id}")
        if second not in self._children:
            raise ValueError(f"swap: {second._id} is not a child of {self._id}")
        if first is second:
            return
        i = self._children.index(first)
        j = self._children.index(second)
        self._children[i], self._children[j] = second, first
        first._layout_mode, second._layout_mode = (
            second._layout_mode,
            first._layout_mode,
        )
        first._layout_info, second._layout_info = (
            second._layout_info,
            first._layout_info,
        )
        self._remount_subtree()

    def pack(
        self,
        side: str = "top",
        fill: str = "none",
        expand: bool = False,
        padx: PadValue = 0,
        pady: PadValue = 0,
        anchor: str = "nw",
        in_: Widget | None = None,
    ) -> Widget:
        """Arrange this widget using pack layout.

        Args:
            side: ``"top"``, ``"left"``, ``"bottom"``, or ``"right"``.
            fill: ``"none"``, ``"x"``, ``"y"``, or ``"both"``.
            expand: whether to take extra space.
            padx: horizontal padding in pixels — one value for both sides, or
                a tkinter-style ``(left, right)`` tuple.
            pady: vertical padding in pixels — one value for both sides, or
                a tkinter-style ``(top, bottom)`` tuple.
            anchor: ``"nw"``, ``"n"``, ``"ne"``, ``"w"``, ``"e"``, ``"sw"``, ``"s"``, ``"se"``.
            in_: parent widget to pack into. If different from current parent,
                the widget is reparented automatically.
        """
        before = self._render_layout_probe()
        if in_ is not None and in_ is not self._parent:
            if self._parent is not None:
                self._parent.remove(self)
            in_.add(self)
        if self._layout_mode and self._layout_mode != "pack":
            warnings.warn(
                f"Widget {self._id}: pack() called after {self._layout_mode}(). "
                f"Previous layout will be overwritten.",
                stacklevel=2,
            )
        self._layout_mode = "pack"
        self._config_dict.pop("hidden", None)
        self._layout_info = {
            "side": side,
            "fill": fill,
            "expand": expand,
            "padx": padx,
            "pady": pady,
            "anchor": anchor,
        }
        self._relayout_remount(before)
        return self

    def grid(
        self,
        row: int = 0,
        column: int = 0,
        rowspan: int = 1,
        columnspan: int = 1,
        sticky: str = "",
        padx: PadValue = 0,
        pady: PadValue = 0,
    ) -> Widget:
        """Arrange this widget using grid layout.

        Args:
            row: row index (0-based).
            column: column index (0-based).
            rowspan: number of rows to span.
            columnspan: number of columns to span.
            sticky: combination of ``"n"``, ``"s"``, ``"e"``, ``"w"``,
                or ``"c"`` for center.
            padx: horizontal padding — one value for both sides, or a
                tkinter-style ``(left, right)`` tuple.
            pady: vertical padding — one value for both sides, or a
                tkinter-style ``(top, bottom)`` tuple.

        To control row/column weights and minimum sizes, use
        :meth:`~iskg.widgets._containers.Frame.grid_columnconfigure`
        and :meth:`~iskg.widgets._containers.Frame.grid_rowconfigure`
        on the parent *Frame*.
        """
        before = self._render_layout_probe()
        if self._layout_mode and self._layout_mode != "grid":
            warnings.warn(
                f"Widget {self._id}: grid() called after {self._layout_mode}(). "
                f"Previous layout will be overwritten.",
                stacklevel=2,
            )
        self._layout_mode = "grid"
        self._config_dict.pop("hidden", None)
        self._config_dict.pop("_grid_saved", None)
        self._layout_info = {
            "row": row,
            "column": column,
            "rowspan": rowspan,
            "columnspan": columnspan,
            "sticky": sticky,
            "padx": padx,
            "pady": pady,
        }
        self._relayout_remount(before)
        return self

    def place(
        self,
        x: int = 0,
        y: int = 0,
        width: int | None = None,
        height: int | None = None,
        anchor: str = "nw",
    ) -> Widget:
        """Position this widget at absolute coordinates.

        Args:
            x: left offset in pixels.
            y: top offset in pixels.
            width: explicit width in pixels, or None for auto.
            height: explicit height in pixels, or None for auto.
            anchor: ``"nw"``, ``"n"``, ``"ne"``, ``"w"``, ``"e"``, ``"sw"``, ``"s"``, ``"se"``.
        """
        before = self._render_layout_probe()
        if self._layout_mode and self._layout_mode != "place":
            warnings.warn(
                f"Widget {self._id}: place() called after {self._layout_mode}(). "
                f"Previous layout will be overwritten.",
                stacklevel=2,
            )
        self._layout_mode = "place"
        self._config_dict.pop("hidden", None)
        self._layout_info = {
            "x": x,
            "y": y,
            "width": width,
            "height": height,
            "anchor": anchor,
        }
        self._relayout_remount(before)
        return self

    def grid_remove(self) -> None:
        """Remove from grid layout, remembering position.
        Call :meth:`grid` with the same parameters to restore.
        """
        self._config_dict["_grid_saved"] = dict(self._layout_info)
        self._config_dict["hidden"] = True
        self._sync()

    def grid_forget(self) -> None:
        """Remove from grid layout (position lost).
        Call :meth:`grid` with new parameters to re-display.
        """
        self._config_dict["hidden"] = True
        self._sync()

    pack_forget = grid_forget

    @property
    def tooltip(self) -> str:
        """Get/set the hover tooltip text for this widget."""
        return self._config_dict.get("tooltip", "")

    @tooltip.setter
    def tooltip(self, value: str) -> None:
        self._config_dict["tooltip"] = str(value)
        self._sync()

    def _render_tooltip_js(self) -> str:
        text = self._config_dict.get("tooltip", "")
        if not text:
            return ""
        escaped = text.replace("\\", "\\\\").replace("'", "\\'").replace('"', "&quot;")
        return f'''(function(){{
var el=document.getElementById("{self._id}");
if(!el)return;
var tip=document.createElement("div");
tip.className="iskg-tooltip";
tip.setAttribute("data-tipfor","{self._id}");
tip.innerHTML="{escaped}";
tip.style.display="none";
document.body.appendChild(tip);
var timer=null;
el.onmouseenter=function(e){{
  timer=setTimeout(function(){{
    var r=el.getBoundingClientRect();
    tip.style.display="block";
    tip.style.left=Math.min(e.clientX,document.documentElement.clientWidth-tip.offsetWidth)+"px";
    tip.style.top=(r.bottom+4)+"px";
  }},400);
}};
el.onmouseleave=function(){{clearTimeout(timer);tip.style.display="none";}};
}})();'''

    def config(self, **kwargs: Any) -> Widget:
        """Configure widget properties.

        Accepts any keyword argument; underscores in keys are converted to
        hyphens for CSS. Common keys: ``fg``, ``bg``, ``font_size``,
        ``padding``, ``border_color``, ``opacity``, etc.

        Also accepts ``state`` (``"normal"``, ``"disabled"``, ``"readonly"``),
        ``visible`` (bool), ``textvariable``, and ``variable`` which are
        handled specially.
        """
        for k, v in kwargs.items():
            key = k.replace("_", "-")
            if key == "state":
                self._set_state(v)
            elif key == "disabled":
                self._set_flag("disabled", bool(v))
            elif key == "readonly":
                self._set_flag("readonly", bool(v))
            elif key == "app":
                # Public attachment (iskg-fix.md #8) — same as __init__.
                self.app = v
            elif key in self._CLASS_TOGGLE_KEYS:
                self._set_class_toggle(key, bool(v))
            elif key == "visible":
                _validate_config_type("visible", v)
                # Go through the property so ``hidden`` stays in sync with the
                # DOM (and so an omitted widget gets mounted, defecto #3).
                self.visible = v
            elif key == "font":
                self._set_font(v)
            elif key in ("textvariable", "text-variable"):
                if v is not None:
                    v._widgets.append(self)
                self._textvariable = v
                self._config_dict["textvariable"] = v
            elif key in ("variable",):
                if v is not None:
                    v._widgets.append(self)
                self._variable = v
                self._config_dict["variable"] = v
            elif key == "flex":
                self._config_dict["flex"] = bool(v)
            elif key == "tooltip":
                self._config_dict["tooltip"] = str(v) if v else ""
                self._eval_js(self._render_tooltip_js())
            else:
                _warn_unknown_config_key(k, key)
                if "-" in key and not key.startswith("--"):
                    known = {css_k for css_k, _, _ in _CONFIG_TO_CSS}
                    if key not in known:
                        warnings.warn(
                            f"Unknown config key '{key}' on {type(self).__name__} "
                            f"(set via config({k}=...)). If this is a custom CSS property, "
                            f"prefix it with '--'.",
                            stacklevel=2,
                        )
                    else:
                        _validate_css_value(key, v)
                _validate_config_type(k, v)
                self._config_dict[key] = v
        self._sync()
        return self

    def _get_cfg(self, key: str, default: Any = None) -> Any:
        """Read config key, trying hyphen first, then underscore."""
        if key in self._config_dict:
            return self._config_dict[key]
        alt = key.replace("-", "_")
        return self._config_dict.get(alt, default)

    def _own_min_size(self) -> tuple[int, int]:
        """Class-specific natural minimum ``(width, height)`` in pixels.

        Leaf widgets override this using :mod:`iskg.metrics`; the base
        implementation returns ``(0, 0)`` (no opinion).
        """
        return (0, 0)

    def _children_min_size(self) -> tuple[int, int]:
        """Minimum imposed by this widget's children, per its layout mode.

        Containers (Frame and friends) override this; leaves return ``(0, 0)``.
        """
        return (0, 0)

    @staticmethod
    def _cfg_px(value: Any) -> int:
        """Coerce a config pixel value (``int``/digit-string) to ``int``."""
        if isinstance(value, bool):
            return 0
        if isinstance(value, int):
            return max(0, value)
        if isinstance(value, str) and value.isdigit():
            return int(value)
        return 0

    def _content_min_size(self) -> tuple[int, int]:
        """Natural minimum ``(width, height)`` so this widget is never squeezed
        below its content (frames covering their widgets).

        Systemic by default: explicit ``width``/``height``/``min_width``/
        ``min_height`` always count, then the class default
        (:meth:`_own_min_size`), then the children's contribution
        (:meth:`_children_min_size`). Pass ``fit=False`` to opt out and keep
        the old shrink-to-zero behaviour (``ImageBox`` reuses the name
        ``fit`` for its image scaling mode — only the boolean ``False`` is
        treated as opt-out).
        """
        if self._get_cfg("fit", True) is False:
            return (0, 0)
        if self._config_dict.get("hidden"):
            return (0, 0)
        own_w, own_h = self._own_min_size()
        kids_w, kids_h = self._children_min_size()
        w = max(
            self._cfg_px(self._config_dict.get("width")),
            self._cfg_px(self._config_dict.get("min_width")),
            own_w,
            kids_w,
        )
        h = max(
            self._cfg_px(self._config_dict.get("height")),
            self._cfg_px(self._config_dict.get("min_height")),
            own_h,
            kids_h,
        )
        return (w, h)

    def _var_updated(self, var: Any) -> None:
        """Called when a bound variable changes value.
        Override in subclasses to update the widget display.
        """
        pass

    def cget(self, key: str) -> Any:
        """Get a widget configuration value by key."""
        return self._config_dict.get(key.replace("_", "-"))

    def _eval_js(self, js: str) -> None:
        app = self.app
        if app and app._running:
            app._eval_js(js, win=getattr(self, "_win", None))

    def _set_font(self, v: Any) -> None:
        if isinstance(v, str):
            self._config_dict["font"] = v
            return
        if isinstance(v, (list, tuple)):
            if len(v) > 0:
                self._config_dict["font-family"] = v[0]
            if len(v) > 1:
                self._config_dict["font-size"] = v[1]
            if len(v) > 2:
                self._config_dict["font-weight"] = v[2]

    def _derive_state(self) -> str:
        """Effective state string derived from the two independent flags.

        ``disabled`` wins over ``readonly``: a disabled widget cannot be
        edited either way.
        """
        if self._config_dict.get("disabled"):
            return "disabled"
        if self._config_dict.get("readonly"):
            return "readonly"
        return "normal"

    def _set_flag(self, key: str, value: bool) -> None:
        """Set a single state flag (``disabled`` / ``readonly``).

        The other flag is left untouched, so ``enabled = True`` on a
        read-only widget keeps it read-only (and vice versa). Keeps the
        canonical ``state`` string and the DOM in sync.
        """
        if key not in ("disabled", "readonly"):
            raise ValueError(f"unknown state flag {key!r}")
        value = bool(value)
        self._config_dict[key] = value
        self._config_dict["state"] = self._derive_state()
        if key == "disabled":
            # ``iskg_set_enabled`` toggles the flag only: the readonly state
            # survives re-enabling (and the other way around).
            self._eval_js(f'iskg_set_enabled("{self._id}",{str(not value).lower()});')
        else:
            self._eval_js(f'iskg_set_readonly("{self._id}",{str(value).lower()});')

    def _set_state(self, state: str) -> None:
        """Apply a widget state: ``"normal"``, ``"readonly"`` or ``"disabled"``.

        ``disabled`` and ``readonly`` are stored as two *independent* flags
        (``_config_dict['disabled']`` / ``_config_dict['readonly']``); the
        canonical ``_config_dict['state']`` string is re-derived from them so
        the two never disagree:

        * ``"normal"``   → enabled and editable (both flags cleared);
        * ``"readonly"`` → enabled but not editable (clears ``disabled``);
        * ``"disabled"`` → not editable (the ``readonly`` flag is *kept*, so
          re-enabling restores it).

        The DOM is updated through :func:`iskg_set_state`, which removes the
        ``disabled``/``readonly`` attributes instead of writing an empty value
        (an empty ``setAttribute`` leaves the attribute present, which keeps
        inputs read-only in the browser).
        """
        normalized = str(state if state is not None else "normal").strip().lower()
        if not normalized:
            normalized = "normal"
        if normalized not in ("normal", "disabled", "readonly"):
            warnings.warn(
                f"Unknown state {state!r} on {type(self).__name__}; "
                "expected 'normal', 'disabled' or 'readonly'.",
                stacklevel=2,
            )
            return
        if normalized == "disabled":
            self._config_dict["disabled"] = True
        elif normalized == "readonly":
            self._config_dict["disabled"] = False
            self._config_dict["readonly"] = True
        else:
            self._config_dict["disabled"] = False
            self._config_dict["readonly"] = False
        self._config_dict["state"] = self._derive_state()
        self._eval_js(f'iskg_set_state("{self._id}","{normalized}");')

    def _set_class_toggle(self, key: str, value: bool) -> None:
        """Toggle the CSS class registered for a config key (see
        :attr:`_CLASS_TOGGLE_KEYS`) on the widget's own element."""
        cls = self._CLASS_TOGGLE_KEYS[key]
        value = bool(value)
        self._config_dict[key] = value
        helper = "iskg_add_class" if value else "iskg_remove_class"
        self._eval_js(f'{helper}("{self._id}","{cls}");')

    @property
    def state(self) -> str:
        """Widget state: ``"normal"``, ``"readonly"`` or ``"disabled"``.

        Derived from the :attr:`enabled` / :attr:`readonly` flags, so it stays
        coherent no matter which of them was set last.
        """
        return self._derive_state()

    @state.setter
    def state(self, value: str) -> None:
        self._set_state(value)

    @property
    def visible(self) -> bool:
        """Whether the widget is visible."""
        return not self._config_dict.get("hidden", False)

    @visible.setter
    def visible(self, value: bool) -> None:
        value = bool(value)
        was_hidden = bool(self._config_dict.get("hidden", False))
        self._config_dict["hidden"] = not value
        # ``Frame(skip_hidden=True)`` (the default) omits hidden children from
        # the HTML entirely, so there is no element for iskg_set_visible to
        # toggle: mounting is required before the widget can be shown.
        if value and was_hidden and not self._is_in_dom():
            self._mount_in_dom()
        self._eval_js(f'iskg_set_visible("{self._id}",{str(value).lower()});')

    @property
    def width(self) -> int | str | None:
        return self._config_dict.get("width")

    @width.setter
    def width(self, value: int | str | None) -> None:
        if value is None:
            self._config_dict.pop("width", None)
        elif isinstance(value, str):
            self._config_dict["width"] = value
        else:
            self._config_dict["width"] = int(value)
        self._sync()

    @property
    def height(self) -> int | str | None:
        return self._config_dict.get("height")

    @height.setter
    def height(self, value: int | str | None) -> None:
        if value is None:
            self._config_dict.pop("height", None)
        elif isinstance(value, str):
            self._config_dict["height"] = value
        else:
            self._config_dict["height"] = int(value)
        self._sync()

    @property
    def autosize(self) -> bool:
        return bool(self._config_dict.get("autosize", False))

    @autosize.setter
    def autosize(self, value: bool) -> None:
        self._config_dict["autosize"] = bool(value)
        if value:
            self._config_dict.pop("width", None)
            self._config_dict.pop("height", None)
        self._sync()

    @property
    def cursor(self) -> str:
        return self._config_dict.get("cursor", "default")

    @cursor.setter
    def cursor(self, value: str) -> None:
        self._config_dict["cursor"] = value
        self._sync()

    def focus(self) -> None:
        """Move keyboard focus to this widget."""
        app = self._app
        if app is not None:
            app._focused_widget = self
        self._eval_js(f'iskg_focus("{self._id}");')

    focus_set = focus

    @property
    def takefocus(self) -> bool:
        """Whether this widget can receive keyboard focus. Default ``True`` for
        interactive widgets (Button, Entry, etc.), ``False`` for containers.

        Widgets with key bindings (``bind("<KeyPress-…>")``) are always
        focusable: a ``keydown`` listener only fires while the element has
        focus, so a Label/Frame bound to a key must be reachable by Tab
        (ACTUAL.md, limitación conocida #2). An explicit ``takefocus``
        config is honoured when there are no key bindings.
        """
        if self._key_bindings:
            return True
        return self._config_dict.get("takefocus", self._default_takefocus())

    @takefocus.setter
    def takefocus(self, value: bool) -> None:
        self._config_dict["takefocus"] = bool(value)

    @property
    def enabled(self) -> bool:
        """Whether the widget is enabled (not disabled).

        Independent of :attr:`readonly`: a widget can be disabled *and*
        read-only, and clearing one keeps the other.
        """
        return not self._config_dict.get("disabled", False)

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._set_flag("disabled", not bool(value))

    @property
    def readonly(self) -> bool:
        """Whether the widget is read-only (enabled but not editable)."""
        return bool(self._config_dict.get("readonly", False))

    @readonly.setter
    def readonly(self, value: bool) -> None:
        self._set_flag("readonly", bool(value))

    @property
    def undo_stack(self) -> Any:
        """Optional :class:`UndoStack` bound to this widget.

        When set, :meth:`push_command` will push commands onto it. Widgets
        do not create a stack by default; assign one explicitly or share the
        application's stack via ``app.undo_stack``.
        """
        return self._undo_stack

    @undo_stack.setter
    def undo_stack(self, stack: Any) -> None:
        self._undo_stack = stack

    def push_command(self, command: Any) -> None:
        """Push an :class:`UndoCommand` onto this widget's undo stack."""
        stack = self._undo_stack
        if stack is not None:
            stack.push(command)

    def _default_takefocus(self) -> bool:
        return False

    @staticmethod
    def _tabindex_attr(takefocus: bool) -> str:
        return ' tabindex="0"' if takefocus else ""

    def _collect_focusable(self) -> list[Widget]:
        result: list[Widget] = []
        self._collect_focusable_into(result)
        return result

    def _collect_focusable_into(self, result: list[Widget]) -> None:
        if self._destroyed:
            return
        if self.takefocus:
            result.append(self)
        for child in self._children:
            if not child._destroyed:
                child._collect_focusable_into(result)

    def focus_next(self) -> None:
        """Move focus to the next widget in tab order."""
        chain = self._collect_focusable()
        if not chain:
            return
        try:
            idx = chain.index(self)
            nxt = chain[(idx + 1) % len(chain)]
        except ValueError:
            nxt = chain[0]
        nxt.focus()

    def focus_prev(self) -> None:
        """Move focus to the previous widget in tab order."""
        chain = self._collect_focusable()
        if not chain:
            return
        try:
            idx = chain.index(self)
            nxt = chain[(idx - 1) % len(chain)]
        except ValueError:
            nxt = chain[-1]
        nxt.focus()

    def hide(self) -> None:
        """Hide this widget."""
        self.visible = False

    def show(self) -> None:
        """Show this widget."""
        self.visible = True

    class _Timer:
        """A cancelable timer returned by :meth:`after`.

        ``Widget.after`` and ``Application.after`` return this same handle,
        so cancellation works the same wherever the timer was created:
        call :meth:`cancel` on the handle, or pass the handle (or its
        :attr:`id`) to ``after_cancel``.

        Attributes:
            running: ``True`` while the timer is pending.
            cancelled: ``True`` once :meth:`cancel` ran.
        """

        def __init__(self, timer_id: str, timer: Any) -> None:
            self._id = timer_id
            self._timer = timer
            self.running = True
            self.cancelled = False

        @property
        def id(self) -> str:
            """Timer id string — what ``after_cancel`` accepts."""
            return self._id

        def cancel(self) -> None:
            """Cancel this timer. No-op if already fired or cancelled."""
            if self.running:
                self.running = False
                if self._timer is not None:
                    self._timer.cancel()
            self.cancelled = True

    def after(self, ms: int, callback: Callable) -> _Timer:
        """Schedule a function to run after *ms* milliseconds.

        Delegates to :meth:`Application.after` so callbacks are serialized
        on the same worker thread. If the widget isn't attached to an
        app yet, falls back to a one-shot :class:`threading.Timer`.

        Args:
            ms: delay in milliseconds.
            callback: function to call (no arguments).

        Returns:
            A :class:`_Timer` with ``.cancel()``, ``.running`` and
            ``.id`` — the same handle :meth:`Application.after` returns.
        """
        import threading

        timer_id = f"wt{id(callback)}_{id(self)}"
        app = self.app
        if app is not None:
            return app.after(ms, callback)
        # Standalone widget (no app yet): use a one-shot timer.
        handle = self._Timer(timer_id, None)

        def _fire() -> None:
            if getattr(handle, "cancelled", False):
                return
            try:
                callback()
            except Exception:
                if app and app._debug:
                    import traceback

                    traceback.print_exc()

        t = threading.Timer(ms / 1000, _fire)
        t.daemon = True
        handle._timer = t  # type: ignore[attr-defined]
        self._config_dict.setdefault("_timers", {})[timer_id] = handle
        t.start()
        return handle

    def after_cancel(self, timer: str | _Timer) -> None:
        """Cancel a timer created by :meth:`after`.

        Accepts either the :class:`_Timer` handle returned by ``after()``
        or its id string (``timer.id``). Works regardless of where the
        timer lives: standalone widgets keep their timers locally, while a
        widget attached to an app delegates to
        :meth:`Application.after_cancel` — cancelling used to silently do
        nothing in the latter case.

        Unknown ids are a no-op (no exception).
        """
        timer_id = timer._id if isinstance(timer, Widget._Timer) else timer
        timers = self._config_dict.get("_timers", {})
        t = timers.pop(timer_id, None)
        if t is not None:
            t.cancel()
            return
        app = self.app
        if app is not None:
            # Delegated timers (widget.after() with an attached app) live
            # in the application's registry, not the widget's.
            app.after_cancel(timer_id)
        elif isinstance(timer, Widget._Timer):
            # Handle whose id isn't in any registry (already fired): still
            # flip its user-visible state.
            timer.cancel()

    def update(self) -> None:
        """Force a sync update of this widget's rendering."""
        self._sync()

    def _build_rerender_js(self) -> str:
        import json as _json

        html = self._render()
        js = f'iskg_replace_widget("{self._id}", {_json.dumps(html)});'
        init_js = self._render_js()
        if init_js:
            js += init_js
        return js

    def rerender(self) -> None:
        """Replace the widget's rendered DOM with a fresh :meth:`_render`.

        Useful for properties that have no incremental update path
        (e.g. a dropdown's option list). After swapping the element, the
        widget's init JS is re-run so event bindings are restored.

        No-op when the app is not running or the widget is destroyed.
        """
        if self._destroyed or not (self._app and self._app._running):
            return
        js = self._build_rerender_js()
        self._last_sync_js = js
        self._app._defer_sync(js, win=getattr(self, "_win", None))

    def execute_js(self, js_code: str) -> Widget:
        """Run arbitrary JavaScript in the widget's window.

        Shortcut for ``widget.app.execute_js(js_code)`` — the escape hatch
        for DOM manipulations ISKG has no API for (the same window-wide
        scope as the application-level call, not widget-scoped).

        No-op when the widget isn't attached to an app or the window isn't
        up yet; queue code that must run before :meth:`Application.run`
        with ``Application.inject_js()`` instead.

        Returns this widget, so calls can be chained.
        """
        app = self.app
        if app is not None:
            app.execute_js(js_code)
        return self

    # ── Mounting widgets that were omitted from the HTML ──────────────
    # ``Frame(skip_hidden=True)`` (the default) leaves hidden children out of
    # the rendered HTML, so ``show()`` on such a widget has nothing to toggle.
    # The helpers below put the widget back into the DOM by re-rendering the
    # deepest ancestor that *is* mounted (see iskg-fix.md, defectos #3 y #7).

    def _dom_live(self) -> bool:
        """True when there is a window to push DOM updates to.

        ``Application`` sets ``_running = True`` at construction but only
        creates the window on ``run()``/``test_loop()``, so this is what keeps
        widget construction free of renders and JS round-trips. Anything that
        isn't an ``Application`` (tests assign sentinels to ``_app``) counts
        as not live.
        """
        app = self.app
        if app is None or not getattr(app, "_running", False):
            return False
        return getattr(app, "_window", None) is not None

    def _is_in_dom(self) -> bool:
        """True when this widget's element exists in the DOM.

        Conservatively ``True`` when there is no live window (the widget
        hasn't been rendered yet, so the upcoming first render will include
        it) and when the query can't be answered — a failed probe must not
        turn a plain ``show()`` into a full subtree re-render.
        """
        if not self._dom_live():
            return True
        result = self.app._js_eval(f'!!document.getElementById("{self._id}")')
        if isinstance(result, bool):
            return result
        if isinstance(result, str):
            return result.strip().lower() in ("true", "1")
        return True

    def _find_mounted_ancestor(self) -> Widget | None:
        """Deepest ancestor whose element exists in the DOM, or ``None``.

        A single JS round-trip answers the whole Python-side ancestor chain:
        an element can only be mounted if all of its ancestors are, so the
        first existing id walking up is the smallest subtree that has to be
        re-rendered.
        """
        app = self.app
        if app is None:
            return None
        chain: list[Widget] = []
        w = self._parent
        while w is not None:
            chain.append(w)
            w = w._parent
        if not chain:
            return None
        js = (
            "(function(ids){for(var i=0;i<ids.length;i++){"
            "if(document.getElementById(ids[i]))return ids[i];"
            '}return "";})(' + json.dumps([a._id for a in chain]) + ")"
        )
        found = app._js_eval(js)
        if not isinstance(found, str) or not found:
            return None
        for ancestor in chain:
            if ancestor._id == found:
                return ancestor
        return None

    def _build_replace_subtree_js(self) -> str:
        """JS that swaps this subtree's HTML and re-binds every handler in it.

        Same job as :func:`iskg.template.build_html` does at startup for a
        root widget, but scoped to an existing subtree: ``_build_rerender_js``
        only re-runs the replaced widget's own init JS, which would silently
        unbind the descendants' click/key handlers.
        """
        parts: list[str] = [f'iskg_replace_widget("{self._id}", {json.dumps(self._render())});']
        init: list[str] = [self._render_js(), self._render_children_js()]
        for _, w in self._collect_widgets():
            init += [
                w._render_tooltip_js(),
                w._render_key_bindings_js(),
                w._render_contextmenu_js(),
                w._render_dnd_js(),
                w._render_gesture_js(),
            ]
        init_js = "\n".join(p for p in init if p)
        if init_js:
            parts.append(init_js)
        return ";".join(p for p in parts if p)

    def _emit_remount(self, target: Widget) -> None:
        """Swap *target*'s subtree HTML and re-bind every handler inside it."""
        app = self.app
        if app is None:
            return
        js = target._build_replace_subtree_js()
        target._last_sync_js = js
        app._defer_sync(js, win=getattr(target, "_win", None))

    def _mount_in_dom(self) -> None:
        """Insert this widget into the DOM by re-rendering its mounted ancestor.

        No-op when there is no live window or when no ancestor is mounted yet
        (in that case the pending first render already picks the widget up,
        since ``hidden`` is now ``False``).
        """
        if self._destroyed or not self._dom_live():
            return
        target = self._find_mounted_ancestor()
        if target is not None:
            self._emit_remount(target)

    def _remount_subtree(self) -> None:
        """Re-render this widget's subtree in the DOM.

        ``add()``/``remove()``/``pack()`` only mutate Python-side state, so
        without this the rendered DOM keeps showing the old children
        (iskg-fix.md, defecto #4). Replaces this widget's own element when it
        is mounted and the nearest mounted ancestor otherwise, then re-runs
        the init JS of every widget inside it.

        No-op when there is no live window — widget construction must not pay
        for renders that the initial ``build_html()`` will do anyway.
        """
        if self._destroyed or not self._dom_live():
            return
        target = self if self._is_in_dom() else self._find_mounted_ancestor()
        if target is not None:
            self._emit_remount(target)

    def _render_layout_probe(self) -> str | None:
        """HTML snapshot taken before a layout change, or ``None``.

        ``None`` when there is no live window (or the widget is destroyed):
        widget construction must not pay for renders that the initial
        ``build_html()`` will do anyway.
        """
        if self._destroyed or not self._dom_live():
            return None
        return self._render()

    def _relayout_remount(self, before: str | None) -> None:
        """Re-render the parent after ``pack()``/``grid()``/``place()``.

        *before* is this widget's HTML as rendered before the layout change
        (``None`` when there is no live window). Comparing first keeps the
        usual ``add()`` → ``pack()`` sequence down to a single subtree
        re-render when the layout doesn't alter the markup, and skips the
        re-render entirely for a repeated ``pack()`` with the same arguments.
        """
        if before is None or self._parent is None:
            return
        if self._render() != before:
            self._parent._remount_subtree()

    @staticmethod
    def _parse_key_event(spec: str) -> dict[str, Any] | None:
        """Parse a tkinter-style key event spec like ``"<KeyPress-a>"``.

        Returns a dict with keys: ``event_type`` (``"keypress"``/``"keyrelease"``),
        ``key`` (str or None), ``ctrl``, ``alt``, ``shift`` (bool).
        Returns ``None`` if the spec is not a key event.
        """
        s = spec.strip()
        if not (s.startswith("<") and s.endswith(">")):
            return None
        if s.startswith("<<"):
            return None  # virtual event like <<Custom>>, not a key event
        s = s[1:-1]
        parts = s.split("-")
        result: dict[str, Any] = {
            "event_type": "keypress",
            "key": None,
            "ctrl": False,
            "alt": False,
            "shift": False,
        }
        for p in parts:
            pl = p.lower()
            if pl in ("keypress", "key"):
                result["event_type"] = "keypress"
            elif pl == "keyrelease":
                result["event_type"] = "keyrelease"
            elif pl in ("control", "ctrl"):
                result["ctrl"] = True
            elif pl == "alt":
                result["alt"] = True
            elif pl == "shift":
                result["shift"] = True
            else:
                result["key"] = p
        return result

    def _install_key_binding(self, parsed: dict[str, Any], callback: Callable) -> None:
        entry = dict(parsed)
        entry["cb"] = callback
        # tkinter semantics: binding the same key twice *replaces* the
        # previous callback instead of stacking a second dispatch.
        self._key_bindings[:] = [
            e
            for e in self._key_bindings
            if not (
                e["event_type"] == parsed["event_type"]
                and e["key"] == parsed["key"]
                and e["ctrl"] == parsed["ctrl"]
                and e["alt"] == parsed["alt"]
                and e["shift"] == parsed["shift"]
            )
        ]
        self._key_bindings.append(entry)
        self._bindings[parsed["event_type"]] = callback
        if self._app and self._app._running:
            self._eval_js(self._render_key_binding_js(parsed))

    def _render_key_binding_js(self, parsed: dict[str, Any]) -> str:
        mods = {}
        if parsed["ctrl"]:
            mods["ctrl"] = True
        if parsed["alt"]:
            mods["alt"] = True
        if parsed["shift"]:
            mods["shift"] = True
        mods_json = json.dumps(mods) if mods else "null"
        key_json = json.dumps(parsed["key"]) if parsed["key"] else "null"
        evt = json.dumps(parsed["event_type"])
        return f'iskg_bind_key("{self._id}",{evt},{key_json},{mods_json});'

    def _render_key_bindings_js(self) -> str:
        parts = [self._render_key_binding_js(e) for e in self._key_bindings]
        return "".join(parts)

    def _render_contextmenu_js(self) -> str:
        """Return JS installing the right-click listener, if needed."""
        if "contextmenu" in self._bindings or self._config_dict.get("menu") is not None:
            return f'iskg_bind_contextmenu("{self._id}");'
        return ""

    def _render_dnd_js(self) -> str:
        """Return JS registering this widget as a drag/drop source/target."""
        role = self._dnd_role or ("target" if self._drop_enabled() else "")
        if not role:
            return ""
        cls = ""
        if role in ("target", "both"):
            cls = (
                f'(function(){{var el=document.getElementById("{self._id}");'
                f'if(el)el.classList.add("iskg-drop-target");}})();'
            )
        return f'iskg_register_dnd("{self._id}","{role}");{cls}'

    def _render_gesture_js(self) -> str:
        """Return JS registering touch gestures for this widget, if bound."""
        if not self._gestures:
            return ""
        import json as _json

        return f'iskg_register_gesture("{self._id}", {_json.dumps(self._gestures)});'

    def _drop_enabled(self) -> bool:
        return bool(
            self._dnd_target
            or self._bindings.get("<<Drop>>")
            or self._config_dict.get("drop")
            or "drop" in self._bindings
        )

    def _warn_unknown_event(self, event: str) -> None:
        """Warn when *event* is a bridge name nothing ever emits.

        The callback still registers (a future widget or a custom JS emit
        could still reach it) — this only turns a silent never-fires
        binding into an actionable ``UserWarning`` (ACTUAL.md, limitación
        conocida #1). Key specs (``<KeyPress-...>``) never get here: they
        are handled by :meth:`_parse_key_event` before this runs, and
        virtual events (``<<Custom>>``) are emitted on demand from user
        JS, so both are exempt.
        """
        if event.startswith("<<") and event.endswith(">>"):
            return
        if event in _KNOWN_BRIDGE_EVENTS:
            return
        close = difflib.get_close_matches(event, sorted(_KNOWN_BRIDGE_EVENTS), n=1, cutoff=0.7)
        hint = (
            f"; did you mean {close[0]!r}?"
            if close
            else " — see Widget.bind for the supported event families"
        )
        warnings.warn(
            f"{type(self).__name__}.bind({event!r}): no widget emits this "
            f"event; the callback will never fire{hint}",
            stacklevel=3,
        )

    def bind(self, event: str, callback: Callable) -> None:
        """Bind a callback to an event.

        Supports standard bridge events (``"click"``, ``"change"``, etc.),
        tkinter-style key events (``"<KeyPress-a>"``, ``"<KeyRelease-Return>"``,
        ``"<Control-c>"``, ``"<Key>"``), and virtual events
        (``"<<CustomEvent>>"``).
        events. Right-click is available as ``"contextmenu"``; its callback
        receives a dict with ``x`` and ``y``.

        Key event callbacks receive a dict with ``key``, ``code``, ``ctrl``,
        ``alt``, ``shift``. Key names are tkinter keysyms and are matched
        against what the browser reports, so ``"<KeyPress-Return>"`` fires on
        DOM ``Enter`` (also ``Esc``/``space``/``Prior``/``Next``/``KP_Enter``/
        ``Del``...). Binding the same key twice replaces the previous
        callback, and a specific binding wins over the app's ``default``
        button when Enter is pressed.

        Only events the widget actually emits reach the callback; binding a
        name nothing ever emits (e.g. ``"mouseover"``) still registers the
        callback but emits a ``UserWarning`` with a suggestion, instead of
        failing silently.

        Touch gestures: ``"swipe"`` (receives ``direction``, ``distance``, ``duration``),
        ``"pinch"`` (receives ``scale``), ``"longpress"`` (receives ``x``, ``y``).
        Responsive: ``"breakpoint"`` (receives ``breakpoint``: xs/sm/md/lg/xl/2xl).
        """
        parsed = self._parse_key_event(event)
        if parsed is not None:
            self._install_key_binding(parsed, callback)
        else:
            self._warn_unknown_event(event)
            self._bindings[event] = callback
            if event == "contextmenu" and self._app and self._app._running:
                self._eval_js(f'iskg_bind_contextmenu("{self._id}");')
            if event == "<<Drop>>":
                self._dnd_target = True
                self._dnd_role = "target"
                self._eval_js(f'iskg_register_dnd("{self._id}","target");')
            if event == "drop":
                self._dnd_target = True
                self._dnd_role = self._dnd_role or "target"
                self._eval_js(f'iskg_register_dnd("{self._id}","target");')
            if event in ("swipe", "pinch", "longpress"):
                self._gestures[event] = True
                if self._app and self._app._running:
                    self._eval_js(self._render_gesture_js())
            if event == "breakpoint" and self._app and self._app._running:
                self._eval_js(f'iskg_register_breakpoint_listener("{self._id}");')

    def unbind(self, event: str) -> None:
        """Remove a previously bound event callback.

        For tkinter-style key events only that ``(type, key, modifiers)``
        binding is removed: the widget's other key bindings keep working.
        """
        parsed = self._parse_key_event(event)
        if parsed is not None:
            et = parsed["event_type"]
            self._key_bindings[:] = [
                e
                for e in self._key_bindings
                if not (
                    e["event_type"] == et
                    and e["key"] == parsed["key"]
                    and e["ctrl"] == parsed["ctrl"]
                    and e["alt"] == parsed["alt"]
                    and e["shift"] == parsed["shift"]
                )
            ]
            # The generic slot must keep pointing at a binding that still
            # exists: a widget may hold several key bindings of the same type.
            still = [e for e in self._key_bindings if e["event_type"] == et]
            if still:
                self._bindings[et] = still[-1]["cb"]
            else:
                self._bindings.pop(et, None)
            if self._app and self._app._running:
                mods = {}
                if parsed["ctrl"]:
                    mods["ctrl"] = True
                if parsed["alt"]:
                    mods["alt"] = True
                if parsed["shift"]:
                    mods["shift"] = True
                key_json = json.dumps(parsed["key"]) if parsed["key"] else "null"
                mods_json = json.dumps(mods) if mods else "null"
                # Slot-specific: only this (type, key, mods) listener is
                # removed in the DOM, the widget's other keys keep working.
                self._eval_js(
                    f'iskg_unbind_key("{self._id}",{json.dumps(et)},{key_json},{mods_json});'
                )
        else:
            self._bindings.pop(event, None)
            if self._app and self._app._running:
                if event in ("swipe", "pinch", "longpress"):
                    self._gestures.pop(event, None)
                    self._eval_js(self._render_gesture_js())
                elif event == "breakpoint":
                    self._eval_js(f'iskg_unregister_breakpoint_listener("{self._id}");')
                elif event == "<<Drop>>" or event == "drop":
                    self._dnd_target = False
                    self._dnd_role = ""
                    self._eval_js(f'iskg_unregister_dnd("{self._id}","target");')
                elif event == "contextmenu":
                    self._eval_js(f'iskg_unbind_contextmenu("{self._id}");')

    def register_dnd(self, role: str = "both") -> Widget:
        """Register this widget as an HTML5 drag-and-drop source and/or target.

        Args:
            role: ``"source"`` (can be dragged), ``"target"`` (can receive
                drops), or ``"both"``. When a widget is a source its element
                gets ``draggable="true"``.

        The widget emits ``"drop"`` events (receives ``{source, x, y,
        target}``) when something is dropped on it.

        :return: ``self``, for chaining.
        """
        if role not in ("source", "target", "both"):
            raise ValueError(f"role must be 'source', 'target' or 'both', got {role!r}")
        self._dnd_role = role
        if role in ("source", "both"):
            self._config_dict["draggable"] = True
        if role in ("target", "both"):
            self._dnd_target = True
        if self._app and self._app._running:
            self._eval_js(f'iskg_register_dnd("{self._id}","{role}");')
            self._sync()
        return self

    def unregister_dnd(self, role: str = "both") -> Widget:
        """Unregister this widget as a drag-and-drop source and/or target.

        Args:
            role: ``"source"``, ``"target"``, or ``"both"``.

        :return: ``self``, for chaining.
        """
        if role not in ("source", "target", "both"):
            raise ValueError(f"role must be 'source', 'target' or 'both', got {role!r}")
        if self._dnd_role == role or role == "both":
            self._dnd_role = ""
        if role in ("source", "both"):
            self._config_dict.pop("draggable", None)
        if role in ("target", "both"):
            self._dnd_target = False
        if self._app and self._app._running:
            self._eval_js(f'iskg_unregister_dnd("{self._id}","{role}");')
            self._sync()
        return self

    def register_gesture(
        self, swipe: bool = False, pinch: bool = False, longpress: int | None = None
    ) -> Widget:
        """Register touch gestures for this widget.

        Args:
            swipe: detect left/right/up/down swipes. The callback receives
                ``{direction, distance, duration}``.
            pinch: detect two-finger pinch. The callback receives ``{scale}``.
            longpress: detect long press (ms). If ``None``, long-press is
                disabled. The callback receives ``{x, y}``.

        The widget emits ``"swipe"``, ``"pinch"`` and ``"longpress"`` events
        accordingly.

        :return: ``self``, for chaining.
        """
        if swipe:
            self._gestures["swipe"] = True
        else:
            self._gestures.pop("swipe", None)
        if pinch:
            self._gestures["pinch"] = True
        else:
            self._gestures.pop("pinch", None)
        if longpress is not None:
            self._gestures["longpress"] = longpress
        else:
            self._gestures.pop("longpress", None)
        if self._app and self._app._running:
            self._eval_js(self._render_gesture_js())
        return self

    def unregister_gesture(self) -> Widget:
        """Unregister all touch gestures for this widget.

        :return: ``self``, for chaining.
        """
        self._gestures.clear()
        if self._app and self._app._running:
            self._eval_js(f'iskg_unregister_gesture("{self._id}");')
        return self

    def set_menu(self, menu: Any = None, *, show: bool = True) -> None:
        """Attach a context (right-click) menu to this widget.

        Args:
            menu: a :class:`Menu`, a list of ``MenuItem``/``None``
                (``None`` renders a separator), or ``None`` to remove
                the menu (keep the ``"contextmenu"`` event notification).
            show: when ``True`` (default on attach), the menu is shown at
                the right-click position and its item command fires on
                selection. When ``False``, the menu is only announced via
                the ``"contextmenu"`` binding and no popup is shown.
        """
        if menu is None:
            self._config_dict.pop("menu", None)
            self._context_menu = None
            self._context_show = False
            self._bindings.pop("contextcmd", None)
            if self._app and self._app._running:
                self._eval_js("iskg_close_contextmenu();")
            return
        self._context_menu = menu
        self._context_show = show
        self._config_dict["menu"] = menu
        if self._app and self._app._running:
            self._eval_js(f'iskg_bind_contextmenu("{self._id}");')

    def popup_menu(self, menu: Any, x: int | None = None, y: int | None = None) -> None:
        """Show a context menu at the given position or the last right-click.

        Args:
            menu: a :class:`Menu` or a list of ``MenuItem`` (or ``None``
                for a separator).
            x: absolute X coordinate; defaults to the last right-click.
            y: absolute Y coordinate; defaults to the last right-click.
        """
        if self._app is None or not self._app._running:
            return
        from .widgets._menus import render_context_items

        items = menu.items if hasattr(menu, "items") else menu
        html = render_context_items(items)
        script = f'iskg_open_contextmenu("{self._id}", {json.dumps(html)});'
        if x is not None and y is not None:
            script = f"window.__iskg_ctx_pos={{x:{x},y:{y},clamped:true}};" + script
        self._eval_js(script)
        if hasattr(menu, "items"):
            self._context_menu = menu
            self._context_show = False

    def event_generate(self, event: str, data: Any = None) -> bool:
        """Generate a virtual event that bubbles up the parent chain.

        Args:
            event: event name (e.g. ``"<<Custom>>"``, ``"click"``, ``"change"``).
            data: optional data passed to the callback.

        Returns:
            ``True`` if propagation should stop (callback returned ``"break"``).
        """
        if self._handle_bridge_event(event, data) == "break":
            return True
        if self._parent and not self._parent._destroyed:
            return self._parent.event_generate(event, data)
        return False

    def _handle_bridge_event(self, event_name: str, event_data: Any) -> str | None:
        # Un widget deshabilitado (o cualquier widget bajo un contenedor
        # deshabilitado) no procesa eventos: contraparte en Python de la
        # guarda de ``iskg_bridge_event`` y de ``pointer-events: none``.
        if self._is_inert():
            return None
        if event_name == "click" and self.takefocus:
            app = self._app
            if app is not None:
                app._focused_widget = self
        if event_name == "drop" and "<<Drop>>" in self._bindings:
            cb = self._bindings["<<Drop>>"]
            result = cb(event_data)
            if result == "break":
                return "break"
            return None
        if event_name == "contextcmd" and self._context_menu is not None:
            from .widgets._menus import resolve_context_command

            cmd = resolve_context_command(self._context_menu, str(event_data or ""))
            if cmd:
                cmd()
            return None
        if event_name == "contextmenu" and self._context_menu is not None and self._context_show:
            from .widgets._menus import render_context_items

            html = render_context_items(self._context_menu.items)
            if self._app and self._app._running:
                self._eval_js(f'iskg_open_contextmenu("{self._id}", {json.dumps(html)});')
        if event_name in ("change", "input"):
            if self._textvariable is not None and not getattr(self, "_variable_handled", False):
                self._textvariable.set(str(event_data), _from_widget=self)
            if self._variable is not None and not getattr(self, "_variable_handled", False):
                self._variable.set(event_data, _from_widget=self)
            # El usuario modificó el widget desde el DOM: invalidar el
            # dedup de _sync() para que el próximo sync se re-emita aunque
            # el valor sea idéntico al último enviado por Python (de lo
            # contrario, restaurar el mismo texto tras una edición externa
            # sería silenciosamente descartado).
            self._last_sync_js = ""
        if event_name in ("keypress", "keyrelease"):
            # One bridge event name per key *type*, so the payload is what
            # tells which of the widget's key bindings actually matched.
            payload = event_data if isinstance(event_data, dict) else {}
            for entry in list(self._key_bindings):
                if entry["event_type"] != event_name:
                    continue
                if not _key_matches(entry.get("key"), payload):
                    continue
                if entry.get("ctrl") and not payload.get("ctrl"):
                    continue
                if entry.get("alt") and not payload.get("alt"):
                    continue
                if entry.get("shift") and not payload.get("shift"):
                    continue
                if entry["cb"](payload) == "break":
                    return "break"
            return None
        cb = self._bindings.get(event_name)
        if cb:
            result = cb(event_data)
            if result == "break":
                return "break"
        cmd = self._config_dict.get("command")
        if cmd and event_name in ("click", "change", "drop"):
            self._invoke_command(cmd, event_data)
        return None

    def _invoke_command(self, cmd: Callable, event_data: Any) -> None:
        """Invoke a user ``command`` callback.

        Callbacks that take no arguments (e.g. ``lambda: ...``) are called with
        no args for backward compatibility. Callbacks that accept one argument
        receive the event payload (e.g. the selected index for a ``ListBox``
        ``change`` or the file list for a ``DropTarget`` ``drop``).

        The arity is resolved by trying the data-carrying call first and falling
        back to a no-arg call, instead of inspecting the signature: a
        ``inspect.signature``-based version shipped in 0.4.3 and was removed
        because the behaviour must not depend on the callback's signature
        being introspectable (iskg-fix.md, defecto #9; PLAN_MEJORAS #3).
        """
        try:
            cmd(event_data)
        except TypeError:
            try:
                cmd()
            except TypeError:
                raise

    def destroy(self) -> None:
        """Destroy this widget and all its children."""
        self._destroyed = True
        app = self._app
        for child in list(self._children):
            child.destroy()
        if self._parent:
            self._parent.remove(self)
        if app and app._running:
            with contextlib.suppress(Exception):
                app._eval_js(
                    f'iskg_cleanup("{self._id}");',
                    win=getattr(self, "_win", None),
                )
        if app:
            app._widget_destroyed(self._id)

    def _sync(self) -> None:
        if self._destroyed or not (self._app and self._app._running):
            return
        # Each helper tracks its own dedup; an empty string means "no JS
        # to send for this slot". The combined JS is the concatenation of
        # the *non-empty* parts, and the dedup compares against the
        # concatenation emitted last time. Because individual helpers
        # skip when their slice hasn't changed, a no-op _sync() produces
        # exactly the same combined JS and is short-circuited.
        update_js = self._render_update_js()
        style_js = self._render_style_update_js()
        attr_js = self._render_attr_update_js()
        combined = ";".join(p for p in (update_js, style_js, attr_js) if p)
        if combined and combined != self._last_sync_js:
            self._last_sync_js = combined
            self._app._defer_sync(combined, win=getattr(self, "_win", None))

    def force_sync(self) -> Widget:
        """Forzar una re-sincronización del widget con el DOM.

        Invalida el dedup interno de :meth:`_sync` (``_last_sync_js``) para
        que el próximo envío JS se produzca aunque el valor sea idéntico al
        del último sync. Útil cuando el DOM pudo haber cambiado por fuera de
        Python (p. ej. el usuario escribió en un ``Entry`` y luego Python
        quiere restaurar el mismo valor de ``text``): sin esto, el dedup
        descartaría la emisión y el DOM seguiría con el valor del usuario.

        No-op cuando la app no está corriendo o el widget está destruido.

        :return: ``self``, para encadenar.
        """
        if self._destroyed or not (self._app and self._app._running):
            return self
        self._last_sync_js = ""
        self._sync()
        return self

    def _render(self) -> str:
        """Return the HTML string for this widget. Override in subclasses."""
        if self._layout_mode == "grid" or self._layout_mode == "pack":
            return f'<div id="{self._id}" style="{self._render_style()}"></div>'
        return ""

    def _render_js(self) -> str:
        """Return JavaScript to initialise this widget. Override in subclasses."""
        return self._render_key_bindings_js() + self._render_tooltip_js()

    def _render_update_js(self) -> str:
        """Return JavaScript to update this widget's DOM. Override in subclasses."""
        return ""

    @staticmethod
    def _css_value(val: Any, is_px: bool) -> str:
        if isinstance(val, (int, float)):
            return f"{val}px" if is_px else str(val)
        s = str(val).strip()
        if is_px and s:
            from re import split as _re_split

            parts = _re_split(r"\s+", s)
            parts = [f"{p}px" if p and p[-1].isdigit() else p for p in parts]
            return " ".join(parts)
        return s

    def _render_style_css(self) -> str:
        css = ""
        for cfg_key, css_prop, is_px in _CONFIG_TO_CSS:
            val = self._config_dict.get(cfg_key)
            if val is not None and val != "":
                css += f"{css_prop}:{self._css_value(val, is_px)};"
        for k, v in self._config_dict.items():
            if k.startswith("--"):
                css += f"{k}:{v};"
        return css

    def _render_style_update_js(self) -> str:
        css = self._render_style_css()
        # _last_style_css is primed by Application.add() (called once when
        # the widget is mounted). If a widget is mutated before being added
        # to an app, the first sync after mount will emit the style as a
        # one-shot reconciliation.
        if css and css != self._last_style_css:
            self._last_style_css = css
            return f'iskg_set_style("{self._id}",{json.dumps(css)});'
        return ""

    def _prime_style_cache(self) -> None:
        """Snapshot the initial CSS so the first post-mount _sync() does
        not re-emit bytes that are already in the initial HTML."""
        if self._last_style_css is None:
            self._last_style_css = self._render_style_css()

    _ARIA_ROLE: str = ""

    def _render_aria_attrs(self) -> str:
        parts = []
        role = self._ARIA_ROLE
        if role:
            parts.append(f'role="{role}"')
        if self._config_dict.get("disabled"):
            parts.append('aria-disabled="true"')
        if parts:
            return " " + " ".join(parts)
        return ""

    def _render_attr_update_js(self) -> str:
        """JavaScript that pushes the state flags to the DOM.

        Emitted on every sync. The helpers *remove* the attributes when the
        flag clears: ``setAttribute(attr, "")`` would leave the attribute
        present, which keeps inputs read-only in the browser even though
        Python already says ``state == "normal"``.
        """
        parts = []
        disabled = self._config_dict.get("disabled")
        if disabled is not None:
            parts.append(f'iskg_set_enabled("{self._id}",{str(not disabled).lower()});')
        readonly = self._config_dict.get("readonly")
        if readonly is not None:
            parts.append(f'iskg_set_readonly("{self._id}",{str(bool(readonly)).lower()});')
        return "".join(parts) if parts else ""

    def _render_attrs(self) -> str:
        """Return common HTML attributes (tabindex, disabled, ARIA, state classes).

        The state/validation classes (``iskg-readonly``, ``iskg-invalid``) go
        into ``data-iskg-class`` instead of a second ``class="..."``: HTML keeps
        the *first* ``class`` attribute of a tag, so appending another one here
        was silently dropped for every widget that declares its own class
        (i.e. almost all of them) — which is why read-only/invalid styling
        never showed up. The bridge merges them into the real class list on
        load.
        """
        attrs = ""
        classes: list[str] = []
        if self._config_dict.get("disabled"):
            attrs += " disabled"
        if self.readonly:
            attrs += ' aria-readonly="true"'
            classes.append("iskg-readonly")
        if self._config_dict.get("draggable"):
            attrs += ' draggable="true"'
        if self.takefocus:
            attrs += ' tabindex="0"'
        # Validation state → CSS class so invalid/intermediate styling applies.
        vstate = self._config_dict.get("validation_state")
        if vstate == "invalid":
            classes.append("iskg-invalid")
            attrs += ' aria-invalid="true"'
        elif vstate == "intermediate":
            attrs += ' aria-invalid="false"'
        if classes:
            attrs += f' data-iskg-class="{" ".join(classes)}"'
        attrs += self._render_aria_attrs()
        return attrs

    def _is_inert(self) -> bool:
        """True when this widget or any ancestor is disabled.

        Events coming from an inert subtree are dropped: disabling a container
        must stop its children from reacting to clicks and keys too. The DOM
        side backs this up with ``pointer-events: none`` and a guard in
        ``iskg_bridge_event``.
        """
        w: Widget | None = self
        while w is not None:
            if w._config_dict.get("disabled"):
                return True
            w = w._parent
        return False

    def _render_style(self) -> str:
        li = self._layout_info
        style = ""
        if self._config_dict.get("hidden"):
            style += "display:none;"
        if self._layout_mode == "pack":
            side = li.get("side", "top")
            expand = li.get("expand", False)
            fill = li.get("fill", "none")
            if side in ("left", "right"):
                # row: main-axis = horizontal, cross-axis = vertical
                if expand:
                    emw, emh = self._content_min_size()
                    style += f"flex:1;min-width:{emw}px;min-height:{emh}px;"
                else:
                    style += "flex-shrink:0;"
                if fill in ("y", "both"):
                    style += "align-self:stretch;"
                if fill in ("x", "both") and expand:
                    style += "width:100%;"
                if side == "right" and not expand:
                    style += "margin-left:auto;"
            else:
                # column: main-axis = vertical, cross-axis = horizontal
                if expand:
                    emw, emh = self._content_min_size()
                    style += f"flex:1;min-width:{emw}px;min-height:{emh}px;"
                if fill in ("x", "both"):
                    style += "align-self:stretch;"
                if fill in ("y", "both") and not expand:
                    style += "height:100%;"
                if side == "bottom":
                    style += "margin-top:auto;"
            style += _pad_css("x", li.get("padx"))
            style += _pad_css("y", li.get("pady"))
        elif self._layout_mode == "grid":
            g = li
            s = f"grid-row:{g.get('row', 0) + 1}/span {max(1, g.get('rowspan', 1))};"
            s += f"grid-column:{g.get('column', 0) + 1}/span {max(1, g.get('columnspan', 1))};"
            s += _pad_css("x", g.get("padx"))
            s += _pad_css("y", g.get("pady"))
            sticky = g.get("sticky", "")
            sticky_set = set(sticky)
            if "we" in sticky or "ew" in sticky:
                s += "justify-self:stretch;"
            elif "w" in sticky_set:
                s += "justify-self:start;"
            elif "e" in sticky_set:
                s += "justify-self:end;"
            elif "c" in sticky_set:
                s += "justify-self:center;"
            if "ns" in sticky:
                s += "align-self:stretch;"
            elif "n" in sticky_set:
                s += "align-self:start;"
            elif "s" in sticky_set:
                s += "align-self:end;"
            elif "c" in sticky_set:
                s += "align-self:center;"
            style += s
        elif self._layout_mode == "place":
            p = li
            style += f"position:absolute;left:{p.get('x', 0)}px;top:{p.get('y', 0)}px;"
            if p.get("width") is not None:
                style += f"width:{p['width']}px;"
            if p.get("height") is not None:
                style += f"height:{p['height']}px;"
        style += self._render_style_css()
        return style

    def _render_children(self) -> str:
        parts: list[str] = []
        for child in self._children:
            if child._destroyed:
                continue
            parts.append(child._render())
        return "".join(parts)

    def _render_children_js(self) -> str:
        parts: list[str] = []
        for child in self._children:
            if child._destroyed:
                continue
            js = child._render_js()
            if js:
                parts.append(js)
            base_js = child._render_key_bindings_js() + child._render_tooltip_js()
            if base_js:
                parts.append(base_js)
            parts.append(child._render_children_js())
        return "".join(parts)

    def _collect_widgets(self, depth: int = 0) -> list[tuple[int, Widget]]:
        result: list[tuple[int, Widget]] = [(depth, self)]
        for child in self._children:
            if child._destroyed:
                continue
            result.extend(child._collect_widgets(depth + 1))
        return result

    def dump(self) -> dict[str, Any]:
        """JSON-friendly snapshot of this widget and its subtree.

        Returns a nested dict::

            {"type": "Button", "id": "iw3", "destroyed": False,
             "config": {...}, "children": [...]}

        ``config`` mirrors ``_config_dict`` with every value sanitised by
        :func:`_dump_value`, so the result can always be serialised with
        ``json.dumps``. Useful from a REPL or a debug panel::

            print(json.dumps(app.dump_tree(), indent=2))
        """
        node: dict[str, Any] = {
            "type": type(self).__name__,
            "id": self._id,
            "destroyed": self._destroyed,
            "config": {k: _dump_value(v) for k, v in self._config_dict.items()},
        }
        if self._children:
            node["children"] = [child.dump() for child in self._children]
        return node
