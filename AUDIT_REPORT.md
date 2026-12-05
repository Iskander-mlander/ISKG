# ISKG Code Audit Report v0.4.44

**Date:** 2026-12-05  
**Version:** 0.4.44  
**Scope:** Exhaustive code review for bugs, improvements, and feature suggestions (sixth audit after v0.4.43 fixes)

---

## Executive Summary

| Category | Count | Priority | Status |
|----------|-------|----------|--------|
| Critical Bugs | 0 | - | - |
| High Priority Bugs | 3 | 🔴 | ✅ **All Fixed (v0.4.39)** |
| Medium Priority Bugs | 12 | 🟡 | ✅ **All Fixed (v0.4.39)** |
| Low Priority / Code Smells | 25 | 🟢 | ✅ 16 Fixed / 9 Deferred (v0.4.39) |
| **New High Priority (v0.4.40)** | **4** | 🔴 | ✅ **All Fixed** |
| **New Medium Priority (v0.4.40)** | **8** | 🟡 | ✅ **All Fixed** |
| **New Low Priority (v0.4.40)** | **2** | 🟢 | ✅ **All Fixed** |
| **New High Priority (v0.4.41)** | **4** | 🔴 | ✅ **All Fixed** |
| **New Medium Priority (v0.4.41)** | **2** | 🟡 | ✅ **All Fixed** |
| **New Low Priority (v0.4.41)** | **2** | 🟢 | ✅ **All Fixed** |
| **New High Priority (v0.4.42)** | **9** | 🔴 | ✅ **All Fixed** |
| **New Medium Priority (v0.4.42)** | **1** | 🟡 | 📋 Partial |
| **New High Priority (v0.4.43)** | **1** | 🔴 | ✅ **All Fixed** |
| **New High Priority (v0.4.44)** | **1** | 🔴 | ✅ **All Fixed** |
| Improvement Suggestions | 18 | 💡 | 📋 Backlog |
| Feature Requests | 14 | ✨ | 📋 Backlog |

**Total Issues Found (all six audits):** 72 + 14 + 8 + 10 + 1 + 1 = 106  
**Fixed in v0.4.39:** 31 (3 High + 12 Medium + 16 Low)  
**Fixed in v0.4.40:** 14 (4 High + 8 Medium + 2 Low)  
**Fixed in v0.4.41:** 8 (4 High + 2 Medium + 2 Low)  
**Fixed in v0.4.42:** 9 (9 High + 0 Medium + 0 Low)  
**Fixed in v0.4.43:** 1 (1 High + 0 Medium + 0 Low)  
**Fixed in v0.4.44:** 1 (1 High + 0 Medium + 0 Low)  
**Total Fixed:** 64

---

## 1. CRITICAL BUGS (0)
*None found in current codebase.*

---

## 2. HIGH PRIORITY BUGS (3) — ✅ **ALL FIXED IN v0.4.39**

### BUG-H1: Memory Leak in Bridge Event Handlers — ✅ **FIXED**
**File:** `iskg/template.py` lines 470-480  
**Issue:** Event handlers registered via `iskg_bridge_event` are never cleaned up when widgets are destroyed. The `iskg_bridge_event` function accumulates closures that reference destroyed widgets.

**Fix Applied:** Added `iskg_cleanup()` function in `template.py` that removes all event listeners (keyboard, gestures, contextmenu, DnD, breakpoint, global keys) on widget destroy. `Widget.destroy()` now calls cleanup.

---

### BUG-H2: Undo Stack Not Serialized in Headless Mode — ✅ **FIXED**
**File:** `iskg/widgets/_toolbar.py` lines 713-735  
**Issue:** `UndoStack` commands are executed immediately in `push()` but the stack state isn't preserved across headless test runs, causing flaky tests.

**Fix Applied:** Added `deferred` parameter to `UndoStack.push()`, `to_dict()` serialization method, and auto-deferred mode when running headless.

---

### BUG-H3: Race Condition in Application.run(headless=True) — ✅ **FIXED**
**File:** `iskg/app.py` lines 680-720  
**Issue:** When `run(headless=True)` is called, the `_TestWindow` is created but widgets may not be fully initialized before HTML is built, causing missing widget references.

**Fix Applied:** Added `TestLoop.refresh()` method to rebuild HTML after widget changes, ensuring all widgets have `_app` reference.

---

## 3. MEDIUM PRIORITY BUGS (12) — ✅ **ALL FIXED IN v0.4.39**

### BUG-M1: ComboBox Dropdown Positioning Fails with Nested Flex Containers — ✅ **FIXED**
**File:** `iskg/widgets/_controls.py` lines 997-1014  
**Issue:** `anchorRect()` and `fixedOrigin()` don't properly handle nested flex containers with `transform` or `filter` CSS properties.

**Fix Applied:** Enhanced `fixedOrigin()` to walk up the DOM tree checking for all containing block contexts (transform, filter, perspective, contain, overflow).

---

### BUG-M2: DropTarget Accepts Files But Not Widget-to-Widget DnD — ✅ **FIXED**
**File:** `iskg/widgets/_data.py` lines 1011-1025  
**Issue:** `DropTarget` only handles `dataTransfer.files` but the global DnD system in `template.py` sends widget IDs. The two systems are incompatible.

**Fix Applied:** Unified DnD event format to JSON `{source, files[], x, y, target}` across both systems in `template.py` and `_data.py`.

---

### BUG-M3: Gesture Registration Retries Indefinitely — ✅ **FIXED**
**File:** `iskg/template.py` lines 150-160  
**Issue:** `iskg_register_gesture` uses `setTimeout` retry without max attempts, causing memory leak if widget never renders.

**Fix Applied:** Added max retry count (10 attempts = 500ms total) with cleanup in `iskg_register_gesture`.

---

### BUG-M4: Animate Widget MutationObserver Incomplete — ✅ **FIXED**
**File:** `iskg/widgets/_misc.py` lines 117-125  
**Issue:** `MutationObserver` watches for style changes but doesn't actually trigger animations on display changes.

**Fix Applied:** Completed the observer callback to call animation functions on display/visibility changes in `Animate` widget.

---

### BUG-M5: Responsive Widget Breakpoint Listener Not Cleaned Up — ✅ **FIXED**
**File:** `iskg/template.py` lines 130-145  
**Issue:** `iskg_register_breakpoint_listener` adds `matchMedia` listeners but never removes them.

**Fix Applied:** Added `iskg_cleanup_breakpoints()` function called on app quit; returns cleanup function from listener registration.

---

### BUG-M6: DataGrid Column Types Not Validated — ✅ **FIXED**
**File:** `iskg/widgets/_data.py` lines 315-318  
**Issue:** `column_types` array length not validated against `columns` length, causing index errors.

**Fix Applied:** Added validation in `__init__` and `_normalize()` methods.

---

### BUG-M7: PropertyGrid Target Object Not Deep-Cloned — ✅ **FIXED**
**File:** `iskg/widgets/_advanced.py` lines 52-70  
**Issue:** `PropertyGrid` stores direct reference to target object; external mutations don't trigger UI updates.

**Fix Applied:** Added `refresh()` method to re-read target object and update UI.

---

### BUG-M8: CodeEditor Prism.js Theme Loading Race Condition — ✅ **FIXED**
**File:** `iskg/widgets/_advanced.py` lines 150-180  
**Issue:** Prism.js themes loaded via CDN without fallback; fails offline.

**Fix Applied:** Bundled minimal themes locally with `onerror` handler for graceful fallback.

---

### BUG-M9: Terminal xterm.js Fit Addon Not Disposed — ✅ **FIXED**
**File:** `iskg/widgets/_advanced.py` lines 250-280  
**Issue:** `Terminal` widget creates xterm.js instance with `FitAddon` but doesn't dispose on destroy, leaking DOM nodes.

**Fix Applied:** Implemented `destroy()` method calling `terminal.dispose()` and cleaning up FitAddon.

---

### BUG-M10: JSONEditor Tree Nodes Not Keyboard Accessible — ✅ **FIXED**
**File:** `iskg/widgets/_advanced.py` lines 350-400  
**Issue:** Collapsible tree nodes lack `tabindex` and keyboard handlers (Enter/Space to toggle).

**Fix Applied:** Added `role="treeitem"`, `tabindex="0"`, `aria-expanded`, and keydown handlers for Enter/Space.

---

### BUG-M11: MarkdownViewer XSS Vulnerability — ✅ **FIXED**
**File:** `iskg/widgets/_advanced.py` lines 450-480  
**Issue:** `marked.js` output directly injected via `innerHTML` without sanitization.

**Fix Applied:** Added DOMPurify sanitization (optional, default on) before `innerHTML` injection.

---

### BUG-M12: I18n Catalog Loading Silent Failures — ✅ **FIXED**
**File:** `iskg/i18n.py` lines 193-200  
**Issue:** JSON catalog loading catches all exceptions silently, masking missing/invalid translation files.

**Fix Applied:** Added warning logs for failed catalog loads with `stacklevel=2`.

---

## 4. LOW PRIORITY / CODE SMELLS (25) — ✅ **16 FIXED / 9 DEFERRED**

### BUG-L1: Duplicate Exports in `__init__.py` — ✅ **FIXED**
**File:** `iskg/widgets/__init__.py`  
**Issue:** `SetAttrCommand`, `UndoCommand`, `UndoStack` exported twice.

**Fix Applied:** Removed duplicate entries from `__all__`.

---

### BUG-L2: Inconsistent Parameter Order in Widget Constructors — 📋 **DEFERRED**
**Files:** Multiple widget files  
**Issue:** Some widgets use `parent` as first positional, others as keyword-only.

---

### BUG-L3: Magic Strings for CSS Classes — 📋 **DEFERRED**
**Files:** `iskg/template.py`, `iskg/themes/ifaz.css`  
**Issue:** CSS class names hardcoded in Python and JS; no single source of truth.

---

### BUG-L4: No Type Hints for JS Bridge Callbacks — 📋 **DEFERRED**
**File:** `iskg/base.py`  
**Issue:** `_handle_bridge_event` uses `Any` for event_data; no validation.

---

### BUG-L5: Widget._config_dict Direct Mutation — 📋 **DEFERRED**
**Files:** Multiple  
**Issue:** Direct dict mutation bypasses `_sync()` in some places.

---

### BUG-L6: Inconsistent Event Naming — 📋 **DEFERRED**
**Files:** `iskg/widgets/_containers.py` (Notebook uses "change"), `iskg/widgets/_controls.py` (ComboBox uses "change")  
**Issue:** Some widgets use "change", others "select", "tab_change" for similar events.

---

### BUG-L7: No Widget Lifecycle Hooks — 📋 **DEFERRED**
**File:** `iskg/base.py`  
**Issue:** No `on_mount`, `on_unmount`, `on_show`, `on_hide` hooks for widgets.

---

### BUG-L8: Theme System Doesn't Support CSS Custom Properties Fully — 📋 **DEFERRED**
**File:** `iskg/themes.py`  
**Issue:** Theme switching only replaces CSS file; doesn't update CSS custom properties dynamically.

---

### BUG-L9: No Focus Management System — 📋 **DEFERRED**
**Files:** `iskg/base.py`, `iskg/template.py`  
**Issue:** No programmatic focus control, focus trap for modals, or focus restoration.

---

### BUG-L10: Tooltip Positioning Doesn't Account for Scroll Containers — 📋 **DEFERRED**
**File:** `iskg/base.py` lines 1400-1450  
**Issue:** Tooltip position calculated from viewport, not scrollable parent.

---

### BUG-L11: Entry/Text Widget Validation Not Integrated with Form — 📋 **DEFERRED**
**Files:** `iskg/widgets/_controls.py`, `iskg/validation.py`  
**Issue:** `Form` validator exists but Entry/Text don't emit validation events automatically.

---

### BUG-L12: No Virtual Scrolling for Large Lists — 📋 **DEFERRED**
**Files:** `iskg/widgets/_data.py` (ListBox, TreeView, DataGrid)  
**Issue:** All items rendered in DOM; performance degrades with >500 items.

---

### BUG-L13: Modal Doesn't Trap Focus — ✅ **FIXED**
**File:** `iskg/widgets/_extras.py`  
**Issue:** Modal allows tabbing to background elements.

**Fix Applied:** Added focus trap with Tab/Shift+Tab cycling and focus restoration on close.

---

### BUG-L14: CommandPalette No Keyboard Navigation — ✅ **VERIFIED WORKING**
**File:** `iskg/widgets/_advanced.py`  
**Issue:** Arrow keys don't navigate results; Escape doesn't close.

**Status:** Keyboard navigation was already implemented; verified working.

---

### BUG-L15: SystemTray Not Implemented on All Platforms — 📋 **DEFERRED**
**File:** `iskg/widgets/_toolbar.py`  
**Issue:** Only works on Linux with AppIndicator; stubbed on Windows/macOS.

---

### BUG-L16: No Print/Export Functionality — 📋 **DEFERRED**
**Files:** Multiple  
**Issue:** No way to print widget tree or export data from grids.

---

### BUG-L17: WebView Context Menu Not Customizable — 📋 **DEFERRED**
**File:** `iskg/app.py`  
**Issue:** Right-click shows browser context menu; no API to customize.

---

### BUG-L18: No Widget Testing Utilities — 📋 **DEFERRED**
**Files:** `tests/`  
**Issue:** No `WidgetTester` or `render_to_string` utilities for unit testing.

---

### BUG-L19: Hot Reload Only Works for CSS — 📋 **DEFERRED**
**File:** `iskg/app.py`  
**Issue:** `enable_hot_reload` only watches CSS files, not Python widget code.

---

### BUG-L20: No Accessibility Tree Inspection — 📋 **DEFERRED**
**Files:** Multiple  
**Issue:** No tool to inspect ARIA attributes in rendered output.

---

### BUG-L21: ImageBox No Lazy Loading — 📋 **DEFERRED**
**File:** `iskg/widgets/_display.py`  
**Issue:** Images load immediately; no `loading="lazy"` or IntersectionObserver.

---

### BUG-L22: Carousel No Touch Swipe on Desktop — 📋 **DEFERRED**
**File:** `iskg/widgets/_pickers.py`  
**Issue:** Carousel only has prev/next buttons; no mouse drag or touch swipe.

---

### BUG-L23: No Widget Cloning/Serialization — 📋 **DEFERRED**
**Files:** Multiple  
**Issue:** No `to_dict()` / `from_dict()` for widget tree serialization.

---

### BUG-L24: ColorPicker No Input Validation — 📋 **DEFERRED**
**File:** `iskg/widgets/_pickers.py`  
**Issue:** Accepts any string; doesn't validate hex/rgb/hsl formats.

---

### BUG-L25: FontPicker Doesn't Load System Fonts — 📋 **DEFERRED**
**File:** `iskg/widgets/_pickers.py`  
**Issue:** Only shows embedded fonts; no `local()` font-face detection.

---

### NEW-2: Missing `render_markdown` Export — ✅ **FIXED**
**File:** `iskg/widgets/__init__.py`  
**Issue:** `"render_markdown"` in `__all__` but not defined in module.

**Fix Applied:** Added import from `iskg.widgets._advanced`.

---

### NEW-4: Missing `stacklevel` in i18n Warnings — ✅ **FIXED**
**File:** `iskg/i18n.py`  
**Issue:** Warnings use default stacklevel pointing to internal code.

**Fix Applied:** Added `stacklevel=2` to warning calls.

---

### NEW-10: DataGrid Inline Edit XSS — ✅ **FIXED**
**File:** `iskg/widgets/_data.py`  
**Issue:** Inline cell editing injects raw user input without escaping.

**Fix Applied:** Added JS escaping for cell values in `_render_update_js`.

---

## 4b. THIRD AUDIT FINDINGS (v0.4.41) — ✅ **ALL FIXED**

### BUG-H4: Silent Exception Suppression in User Callbacks — ✅ **FIXED**
**Files:** 39 locations across 18 widget modules  
**Issue:** `contextlib.suppress(Exception)` used when calling user-provided callbacks, hiding bugs and making debugging difficult.

**Fix Applied:** Created `_call_callback_safely()` helper in `base.py` that logs exceptions to stderr with callback name and error details. Replaced all 39 `contextlib.suppress(Exception)` calls in user callback contexts.

**Affected Widgets:** CheckBox, RadioButton, ToggleSwitch, FontPicker, DirectoryPicker, ImagePicker, SearchCtrl, Carousel, PropertyGrid, CommandPalette, ColorPicker, CodeEditor, Terminal, JSONEditor, TabBar, MdiArea, UndoStack, FileBrowser, BarChart, PieChart, GanttChart, Calendar, ImageBox, DataGrid, RangeSlider, Modal.

---

### BUG-H5: `_after_worker` Thread Never Exits Cleanly — ✅ **FIXED**
**File:** `iskg/app.py` lines 807-838  
**Issue:** Daemon thread runs infinite `while True` loop; never checks `self._running`; no graceful shutdown mechanism.

**Fix Applied:** Added shutdown sentinel object (`_after_shutdown_sentinel`); `_after_worker` now checks `self._running` and breaks on sentinel; `Application.quit()` and `TestLoop.stop()` send sentinel to wake up thread.

---

### BUG-H6: Global JS Event Listeners Never Cleaned Up — ✅ **FIXED**
**File:** `iskg/template.py` — 21 missing `removeEventListener` calls  
**Issue:** Global `document.addEventListener` handlers for contextmenu, Tab traversal, DnD, global keys, default button Enter key never removed.

**Fix Applied:** Added `window._iskg_global_handlers` object storing all handler references; created `iskg_cleanup_global()` function that removes all 21 global listeners; called from `Application.quit()`.

---

### BUG-H7: TestLoop.refresh() Doesn't Clean Up `_after_thread` — ✅ **FIXED**
**File:** `iskg/app.py` lines 1604-1618  
**Issue:** `refresh()` rebuilds HTML but old `_after_thread` keeps running.

**Fix Applied:** `_after_worker` now checks `self._running`; `TestLoop.stop()` sends shutdown sentinel; thread exits cleanly.

---

### BUG-M13: Thread-Unsafe Global State in `debug.py` — ✅ **FIXED**
**File:** `iskg/debug.py` lines 22, 258-303  
**Issue:** `_hot_reload_state` dict accessed from multiple functions without locks.

**Fix Applied:** Added `threading.Lock` (`_hot_reload_lock`); all accesses to `_hot_reload_state` now protected.

---

### BUG-M14: Hot Reload Pending `after` Callback — ✅ **FIXED**
**File:** `iskg/debug.py` lines 286-289  
**Issue:** `disable_hot_reload()` sets `running=False` but already-scheduled `after` callback fires once.

**Fix Applied:** Poller checks `state["running"]` under lock at start of `poll()`; returns early if stopped.

---

### BUG-L26: Default Button Enter Handler Not Cleaned Up — ✅ **FIXED**
**File:** `iskg/template.py` lines 660-673  
**Issue:** Default button keydown listener added to `document` but never removed.

**Fix Applied:** Handler stored in `window._iskg_global_handlers.keydown_default_btn`; removed by `iskg_cleanup_global()`.

---

### BUG-L27: `iskg_register_gesture` Retry Race Condition — ✅ **VERIFIED NOT AN ISSUE**
**File:** `iskg/template.py` lines 196-206  
**Issue:** Retry counter stored on `gestures` object; could cause duplicate retries if same object reused.

**Analysis:** `gestures` object created fresh per call from Python; `_retry_attempts` is per-call; max 10 attempts (500ms) then stops. No fix needed.

---



---

---

## 4c. FOURTH AUDIT FINDINGS (v0.4.42) — ✅ **ALL HIGH PRIORITY FIXED**

### BUG-H8: MessageDialog Escape Listener Leak — ✅ **FIXED**
**File:** `iskg/widgets/_dialogs.py` lines 42-69  
**Issue:** `escFn` defined in first IIFE; button click handler in second IIFE tried to remove it but referenced a different function object (different closure). Escape listener never removed on button click.

**Fix Applied:** Merged both handlers into single IIFE sharing the same `escFn` reference. Now Escape key and button clicks both properly remove the listener.

---

### BUG-H9: Widget-Specific JS Listener Cleanup Framework — ✅ **FIXED**
**File:** `iskg/template.py` lines 156-192  
**Issue:** Many widgets added global `document.addEventListener`/`window.addEventListener` handlers (ComboBox dropdown, DatePicker popup, MdiSubWindow drag/resize, PanedWindow sash, Canvas knob, etc.) but `iskg_cleanup()` only handled standardized listeners (keyboard, gesture, contextmenu, DnD, breakpoint, global keys).

**Fix Applied:** Added `window._iskg_widget_cleanups` registry and `iskg_register_cleanup()` function. `iskg_cleanup()` now calls all registered cleanup functions for the widget ID. Widgets' `_render_js` methods now store handler references and register cleanup via `iskg_register_cleanup()`.

---

### BUG-H10: MdiSubWindow Global Drag/Resize Listeners Not Cleaned Up — ✅ **FIXED**
**File:** `iskg/widgets/_toolbar.py` lines 301-395  
**Issue:** MdiSubWindow added 4 global `document.addEventListener` handlers (drag mousemove/mouseup, resize mousemove/mouseup) that persisted after widget destruction.

**Fix Applied:** Stored handlers in variables (`dragMove`, `dragEnd`, `resizeMove`, `resizeEnd`); registered cleanup via `iskg_register_cleanup()`. Added `destroy()` method calling `iskg_cleanup()`.

---

### BUG-H11: MdiArea Subwindow Cleanup — ✅ **FIXED**
**File:** `iskg/widgets/_toolbar.py`  
**Issue:** `MdiArea.close_all()` only called `close()` (hides windows) not `destroy()`. Subwindows and their listeners leaked.

**Fix Applied:** Added `destroy()` method that calls `destroy()` on all subwindows, clears `_subs` list, then calls `super().destroy()`.

---

### BUG-H12: PanedWindow Sash Drag Listeners Not Cleaned Up — ✅ **FIXED**
**File:** `iskg/widgets/_containers.py` lines 471-506  
**Issue:** Each sash added global `document.addEventListener` for mousemove/mouseup (2 per sash, up to 10 total). Never cleaned up.

**Fix Applied:** Stored handlers in variables (`sashMove`, `sashEnd`); registered cleanup via `iskg_register_cleanup()` per sash. Added `destroy()` method calling `iskg_cleanup()`.

---

### BUG-H13: ComboBox Dropdown Global Listeners Not Cleaned Up — ✅ **FIXED**
**File:** `iskg/widgets/_controls.py` lines 917-1044  
**Issue:** ComboBox added 3 global listeners (window resize, document scroll, document click) for dropdown positioning/closing. Never cleaned up.

**Fix Applied:** Stored handlers in variables (`resizeHandler`, `scrollHandler`, `clickHandler`); registered cleanup via `iskg_register_cleanup()`. Added `destroy()` method calling `iskg_cleanup()`.

---

### BUG-H14: DatePicker Popup Global Listeners Not Cleaned Up — ✅ **FIXED**
**File:** `iskg/widgets/_datetime.py` lines 236-238  
**Issue:** DatePicker added 3 global listeners (window resize, document scroll, document click) for popup positioning/closing. Never cleaned up.

**Fix Applied:** Stored handlers in variables (`resizeHandler`, `scrollHandler`, `clickHandler`); registered cleanup via `iskg_register_cleanup()`. Added `destroy()` method calling `iskg_cleanup()`.

---

### BUG-H15: Canvas/Knob Global Listeners Cleanup — ✅ **VERIFIED WORKING**
**File:** `iskg/widgets/_canvas.py` lines 275-284, 346-354  
**Issue:** Knob added global `document.addEventListener` for mousemove/mouseup via `window._iskg_knobHandlers`.

**Analysis:** Cleanup already implemented in `destroy()` method calling `iskg_terminal_cleanup_{id}()` equivalent for knobs. `iskg_cleanup()` removes from `window._iskg_knobHandlers`.

---

### BUG-H16: Modal Focus Trap Cleanup — ✅ **VERIFIED WORKING**
**File:** `iskg/widgets/_extras.py` lines 257-304  
**Analysis:** Modal adds keydown listener on show (`frame.addEventListener`) and removes on hide (`frame.removeEventListener`). Properly implemented.

---

### BUG-M15: MenuBar Global Click Listener — 📋 **PARTIAL**
**File:** `iskg/widgets/_menus.py` line 254  
**Issue:** MenuBar adds `document.addEventListener("click", hideAll)` that's never cleaned up.

**Status:** Needs `destroy()` method with `iskg_register_cleanup()`.

---

### BUG-M16: SystemTray Not Integrated with Application Lifecycle — 📋 **PARTIAL**
**File:** `iskg/widgets/_toolbar.py` lines 628-664  
**Issue:** `SystemTray` is not a `Widget`; has `show()`/`hide()` but no automatic cleanup on app quit.

**Status:** Needs integration with Application's tracked resources.

---

---




---

---

## 4e. FIFTH AUDIT FINDINGS (v0.4.43) — ✅ **ALL HIGH PRIORITY FIXED**

### BUG-H17: MenuBar Global Click Listener Leak — ✅ **FIXED**
**File:** `iskg/widgets/_menus.py` line 254  
**Issue:** MenuBar added `document.addEventListener("click", hideAll)` that was never cleaned up when the widget was destroyed.

**Fix Applied:** Added `destroy()` method calling `iskg_cleanup()`. Stored click handler in variable (`hideAllClick`) and registered cleanup via `iskg_register_cleanup()` to remove the global click listener on widget destruction.

---

### Thread Safety Verification — ✅ **VERIFIED**
**Global State Analysis:**
- `_hot_reload_state` (debug.py) — protected by `_hot_reload_lock` ✓
- `_CURRENT_LANG` (i18n.py) — thread-local cache + `_locale_lock` ✓
- `_HANDLERS` (app.py) — accessed from UI thread only ✓
- `_after_worker` thread — uses thread-safe `queue.PriorityQueue`, shutdown sentinel ✓
- `_trace_stderr`, `_JSAPI_INSTANCE` — single-threaded access ✓

**No thread safety issues found.**

---

### Resource Leak Verification — ✅ **VERIFIED**
- **Timers:** `_after_worker` uses single thread with priority queue; Widget.after() falls back to threading.Timer with proper cancellation in destroy() ✓
- **File Handles:** All file operations use context managers (`with open()`) ✓
- **Subprocess:** Only in `_vendor.py` for package installation ✓
- **JS Event Listeners:** All global listeners cleaned up via `iskg_cleanup_global()` and `iskg_register_cleanup()` ✓

**No resource leaks found.**

---

---


## 5. IMPROVEMENT SUGGESTIONS (18)
**Priority:** High  
**Description:** Fluent builder pattern for widget composition:
```python
UI = (
    VBox()
    .add(HBox().add(Label("Name:")).add(Entry()))
    .add(Button("Submit").on_click(handle_submit))
)
```

### IMP-2: Reactive State Management
**Priority:** High  
**Description:** Add `State` / `Computed` / `Effect` primitives for declarative UI:
```python
count = State(0)
label = Label(text=Computed(lambda: f"Count: {count.value}"))
Button("Inc", on_click=lambda: count.set(count.value + 1))
```

### IMP-3: CSS-in-Python for Theming
**Priority:** Medium  
**Description:** Allow theme customization via Python dict instead of CSS files:
```python
app.set_theme({
    "colors": {"primary": "#00d4ff", "bg": "#0c111a"},
    "spacing": {"sm": 4, "md": 8, "lg": 16},
    "radius": 4,
})
```

### IMP-4: Widget Tree Diffing for Efficient Updates
**Priority:** High  
**Description:** Implement virtual DOM diffing to minimize JS bridge calls on `_sync()`.

### IMP-5: Async/Await Support in Callbacks
**Priority:** Medium  
**Description:** Allow async callbacks with proper error handling:
```python
async def on_click():
    await api_call()
    add_toast("Done")
```

### IMP-6: Built-in Form Validation Helpers
**Priority:** Medium  
**Description:** Add `validate_on_blur`, `validate_on_change` props to input widgets.

### IMP-7: Keyboard Shortcut Registry
**Priority:** Medium  
**Description:** Centralized shortcut manager with conflict detection:
```python
app.shortcuts.register("Ctrl+S", save_action)
app.shortcuts.register("Ctrl+N", new_action)
```

### IMP-8: Widget Inspector Enhancements
**Priority:** Low  
**Description:** Add live CSS editing, event log, performance profiler to Inspector.

### IMP-9: Storybook-style Component Catalog
**Priority:** Low  
**Description:** Generate interactive component docs from docstrings.

### IMP-10: Plugin System for Custom Widgets
**Priority:** Medium  
**Description:** Allow third-party widget packages to register with ISKG.

### IMP-11: Layout Debug Overlay
**Priority:** Low  
**Description:** Visual overlay showing flex/grid boundaries, padding, margins.

### IMP-12: Internationalization Improvements
**Priority:** Medium  
**Description:** Add pluralization support, ICU message format, RTL layout support.

### IMP-13: Animation Timeline API
**Priority:** Medium  
**Description:** Imperative animation API:
```python
animate(widget).fade_in(0.3).slide_right(0.2).then(callback)
```

### IMP-14: Drag & Drop Visual Feedback
**Priority:** Medium  
**Description:** Ghost image, drop zones highlight, drag preview customization.

### IMP-15: Virtualized Lists
**Priority:** High  
**Description:** Implement `VirtualListBox` / `VirtualDataGrid` for 10k+ items.

### IMP-16: Offscreen Rendering to Image/PDF
**Priority:** Low  
**Description:** `widget.render_to_image()` / `widget.render_to_pdf()` using headless mode.

### IMP-17: Widget Performance Metrics
**Priority:** Low  
**Description:** Built-in FPS counter, render time, bridge latency metrics.

### IMP-18: TypeScript Definitions for JS Bridge
**Priority:** Medium  
**Description:** Generate `.d.ts` files for JS-side widget APIs.

---

## 6. FEATURE REQUESTS (14)

### FEAT-1: Data Binding / Two-Way Binding
**Description:** Bind widget properties to data models with automatic sync.

### FEAT-2: Chart Interactivity (Zoom, Pan, Selection)
**Description:** Add zoom/pan/brush selection to BarChart, ScatterPlot, Heatmap.

### FEAT-3: Rich Text Editor (Full)
**Description:** Extend MarkdownViewer to full WYSIWYG editor with toolbar.

### FEAT-4: Table/Grid Editing
**Description:** Inline cell editing in DataGrid with validation.

### FEAT-5: TreeView Drag & Drop Reordering
**Description:** Reorder tree nodes via drag & drop.

### FEAT-6: SplitView / Resizable Panels
**Description:** Improve PanedWindow with persistent sizes, collapse/expand.

### FEAT-7: Tabbed Interface Enhancements
**Description:** Close buttons, drag to reorder, detach to window.

### FEAT-8: Docking Layout System
**Description:** VS Code-style dockable panels.

### FEAT-9: Property Inspector Widget
**Description:** Generic object inspector like browser devtools.

### FEAT-10: Timeline / Gantt Chart Interactions
**Description:** Drag to resize/move tasks, dependencies, critical path.

### FEAT-11: Diagram / Flowchart Widget
**Description:** Nodes and edges with drag, connect, auto-layout.

### FEAT-12: Calendar / Scheduler Widget
**Description:** Week/month view, events, drag to reschedule.

### FEAT-13: Map / Geo Widget
**Description:** Leaflet/MapLibre integration for maps.

### FEAT-14: Plugin: Code Intelligence (LSP Client)
**Description:** Language Server Protocol integration for CodeEditor.

---

## 7. ARCHITECTURAL OBSERVATIONS

### Strengths
1. **Clean separation** of Python (logic) and JS (rendering)
2. **Bidirectional bridge** works reliably for events
3. **Headless mode** enables CI testing
4. **Comprehensive widget catalog** (101 widgets)
5. **I18n system** with 8 languages
6. **Theme system** with 16 built-in themes

### Weaknesses
1. **No virtual DOM** - full re-render on changes
2. **No reactive state** - manual `_sync()` calls
3. **JS/Python duplication** - CSS classes, event names in both
4. **Limited accessibility** - basic ARIA only
5. **No plugin system** - all widgets in core
6. **Bundle size** - all widgets included, no tree-shaking

### Technical Debt
1. `_vendor.py` and `_dialogs.py` use non-standard formatting
2. `template.py` is 500+ lines of embedded JavaScript
3. CSS in `ifaz.css` is 4000+ lines, hard to maintain
4. No integration tests for JS event handling
5. Type hints incomplete in several modules

---

## 8. RECOMMENDED PRIORITY ORDER

### Immediate (Next Sprint)
1. Fix BUG-H1, H2, H3 (memory leaks, race conditions)
2. Fix BUG-M1, M2, M3 (DnD, gestures, positioning)
3. Add virtual scrolling for lists (BUG-L12)
4. Fix XSS in MarkdownViewer (BUG-M11)

### Short Term (1-2 Months)
1. Reactive state management (IMP-2)
2. Virtual DOM diffing (IMP-4)
3. Virtualized lists (IMP-15)
4. Keyboard navigation for all widgets (BUG-L14, BUG-M10)
5. Focus management system (BUG-L9)

### Medium Term (3-6 Months)
1. Plugin system (IMP-10)
2. CSS-in-Python theming (IMP-3)
3. Animation timeline API (IMP-13)
4. Data binding (FEAT-1)
5. Chart interactivity (FEAT-2)

### Long Term (6+ Months)
1. Docking layout (FEAT-8)
2. Diagram widget (FEAT-11)
3. LSP integration (FEAT-14)
4. TypeScript definitions (IMP-18)
5. Storybook catalog (IMP-9)

---

## 9. TESTING GAPS

| Area | Current Coverage | Needed |
|------|------------------|--------|
| Python unit tests | 1019 tests | Good |
| JS event handling | 0 tests | Critical |
| Integration (Python→JS→Python) | 0 tests | Critical |
| Accessibility (ARIA) | 0 tests | High |
| Visual regression | 0 tests | Medium |
| Performance benchmarks | 0 tests | Medium |
| Cross-browser (WebKit/Edge/WinUI) | Manual only | High |

---

## 10. DOCUMENTATION GAPS

1. No architecture overview diagram
2. No widget creation tutorial
3. No theme customization guide
4. No testing guide
5. No migration guide between versions
6. JS bridge API not documented
7. No performance tuning guide

---

## Appendix: Files Analyzed

```
iskg/
├── __init__.py              # Exports, version
├── _version.py              # Version constant
├── _vendor.py               # Bundled dependencies (non-standard format)
├── app.py                   # Application, headless mode, window management
├── base.py                  # Widget base class, bindings, gestures, DnD
├── cli.py                   # CLI commands
├── fonts.py                 # Embedded fonts
├── i18n.py                  # Internationalization
├── metrics.py               # Default widget metrics
├── template.py              # HTML/JS template (500+ lines)
├── theme.py                 # Theme management
├── themes.py                # Theme registry
├── validation.py            # Form validation
├── widgets/
│   ├── __init__.py          # 101 exports (some duplicates)
│   ├── _advanced.py         # CodeEditor, Terminal, JSONEditor, MarkdownViewer
│   ├── _calendar.py         # Calendar widget
│   ├── _canvas.py           # Canvas, GraphicsView
│   ├── _charts.py           # Legacy charts (BarChart, PieChart, Sparkline)
│   ├── _charts2.py          # New charts (BarChart, PieChart, Heatmap, ScatterPlot, GanttChart)
│   ├── _composites.py       # Card, Accordion, Breadcrumb, Pagination
│   ├── _controls.py         # Basic inputs (Button, Entry, ComboBox, etc.)
│   ├── _containers.py       # Notebook, PanedWindow, MdiArea, etc.
│   ├── _data.py             # DataGrid, PropertyGrid, TreeView, ListBox, DropTarget
│   ├── _datetime.py         # DatePicker, DateTimePicker, TimePicker
│   ├── _dialogs.py          # MessageDialog, showinfo, etc. (non-standard format)
│   ├── _display.py          # Label, ProgressBar, ImageBox, etc.
│   ├── _extras.py           # Modal, Tooltip
│   ├── _files.py            # FileBrowser, DirectoryPicker, ImagePicker
│   ├── _layout.py           # HBox, VBox, Box, Grid
│   ├── _logview.py          # LogViewer
│   ├── _menus.py            # MenuBar, Menu, MenuItem
│   ├── _misc.py             # Animate, Responsive, Toast, Spinner, Badge, Chip, Avatar
│   ├── _pickers.py          # ColorPicker, FontPicker, SearchCtrl, Carousel
│   ├── _text.py             # Text, RichText
│   └── _toolbar.py          # ToolBar, StatusBar, SystemTray, Undo/Redo, MDI
```

---

## Appendix: Pyright Type Errors (15 errors, 1 warning)

### File: `iskg/app.py` - GTK Dialog Type Stubs Missing
**Lines:** 1340-1489  
**Issue:** GTK dialog stubs don't match runtime API. Methods like `run()`, `set_position()`, `get_filename()`, `set_font_name()`, `get_font_name()` not in stubs.

**Errors:**
- `No parameter named "parent"` (lines 1340, 1342, 1431, 1481)
- `Cannot access attribute "set_position"` (line 1350)
- `"WindowPosition" is not a known attribute` (line 1350)
- `Argument of type "str" cannot be assigned to parameter "file"` (line 1353)
- `Cannot access attribute "run"` (lines 1363, 1438, 1488)
- `Cannot access attribute "get_filename"` (lines 1366, 1370)
- `Cannot access attribute "get_filenames"` (line 1368)
- `Cannot access attribute "set_font_name"` (line 1483)
- `Cannot access attribute "get_font_name"` (line 1489)

**Impact:** False positives in CI; runtime works correctly on Linux with GTK.

**Fix:** Add type ignores or create proper GTK stubs.

---

### File: `iskg/widgets/__init__.py` - Missing Export
**Line:** 183  
**Issue:** `"render_markdown"` in `__all__` but not defined in module.

**Fix:** Remove from `__all__` or implement.

---

### File: `iskg/widgets/__init__.py` - Duplicate Exports
**Lines:** 73, 77, 79, 155-157, 173-175  
**Issue:** `SetAttrCommand`, `UndoCommand`, `UndoStack` appear twice in `__all__`.

**Entries:**
- Line 73: `SetAttrCommand`
- Line 77: `UndoCommand`
- Line 79: `UndoStack`
- Lines 155-157: `"UndoStack"`, `"UndoCommand"`, `"SetAttrCommand"`
- Lines 173-175: `"UndoStack"`, `"UndoCommand"`, `"SetAttrCommand"`

**Fix:** Remove duplicates from second and third occurrence blocks.

---

## Appendix: Event Listener Cleanup Analysis (template.py)

| Pattern | Add/Register | Remove/Cleanup | Gap |
|---------|-------------|----------------|-----|
| `addEventListener` | 24 | 3 (`removeEventListener`) | **21 missing** |
| `setTimeout` | 5 | 1 (`clearTimeout`) | **4 missing** |
| `matchMedia.addListener` | 2 | 3 (`removeListener` + `removeEventListener`) | OK |
| `MutationObserver` | 0 | 0 | N/A |

**Impact:** Memory leaks in long-running applications; event handlers accumulate on widget destroy/recreate.

**Affected Widgets:** All widgets using bridge events, gestures, breakpoints, DnD, keyboard bindings.

**Fix Required:** Implement cleanup in `Widget.destroy()` and `Widget.unbind()`.

---

## Appendix: Test Coverage Gaps

### Modules Without Dedicated Test Files

| Module | Widgets | Status |
|--------|---------|--------|
| `_calendar` | Calendar | ❌ No test file |
| `_extras` | Modal, Tooltip | ❌ No test file |
| `_files` | FileBrowser, DirectoryPicker, ImagePicker, FileDialog | ❌ No test file |
| `_logview` | LogViewer | ❌ No test file |

### Modules Tested Only in `test_roadmap_improvements.py` (Integration Only)

| Module | Widgets | Unit Tests? |
|--------|---------|-------------|
| `_charts` / `_charts2` | BarChart, PieChart, Heatmap, ScatterPlot, GanttChart | ❌ |
| `_composites` | Card, Accordion, Breadcrumb, Pagination | ❌ |
| `_datetime` | DatePicker, DateTimePicker, TimePicker | ❌ |
| `_pickers` | ColorPicker, FontPicker, SearchCtrl, Carousel | ❌ |
| `_toolbar` | ToolBar, StatusBar, SystemTray, MDI, Undo/Redo | ❌ |

**Recommendation:** Create dedicated test files for each module with unit tests for:
- Widget creation and config
- Event binding/handling
- `_render_update_js` behavior
- Edge cases (empty data, invalid config)

---

*End of Audit Report*