<div align="center">  
  
  <img src="https://raw.githubusercontent.com/Iskander-mlander/ISKG/main/iskg/examples/icon.png" width="80" alt="ISKG logo"/>
  <h2><p><b>ISKG Widget Toolkit</b> — Python GUI framework for GNU/Linux and others</p></h2>
  
  [![CI](https://img.shields.io/github/actions/workflow/status/Iskander-mlander/ISKG/ci.yml?branch=main&label=CI&logo=github)](https://github.com/Iskander-mlander/ISKG/actions)
  [![License](https://img.shields.io/github/license/Iskander-mlander/ISKG?color=green)](LICENSE)
  [![Release](https://img.shields.io/github/v/release/Iskander-mlander/ISKG?logo=github)](https://github.com/Iskander-mlander/ISKG/releases)
  [![PyPI](https://img.shields.io/pypi/v/iskg?logo=pypi)](https://pypi.org/project/iskg/)
    <div align="center">
      <img src="https://raw.githubusercontent.com/Iskander-mlander/ISKG/main/docs/_static/iskg.jpg" width="400" alt="ISKG logo"/>
    </div>
  [![Python](https://img.shields.io/badge/python-3.10%20|%203.11%20|%203.12%20|%203.13%20|%203.14-blue?logo=python)](https://www.python.org)
  [![Platform](https://img.shields.io/badge/platform-linux%20|%20windows%20|%20bsd-lightgrey)](#)
</div>

---

**ISKG** renders native-looking widgets as HTML/CSS/JS inside a native window via [pywebview](https://github.com/r0x0r/pywebview).

No browser, no HTTP server — just a Python process and a lightweight WebView.

See [CHANGELOG.md](CHANGELOG.md) for what's new in each release and the full history.

## Features

- **85 widgets** across 5 families — inputs, display, charts, containers and data & infra (`iskg widgets` prints the full list).
- **16 built-in themes** switchable at runtime (`app.set_theme("dracula")`, `iskg themes`), plus a custom theme registry.
- **Runtime styles** — a second axis of theming that changes *geometry* (heights, paddings, fonts, radii) instead of colors: `app.set_style()` / `register_style()` / `current_style()`, with helpers in `iskg.styles`, JSON persistence in `iskg.styles_store` and a full editor in `examples/style_editor.py`.
- **`iskg` CLI** — scaffold, run, check and bundle a project, plus introspection commands (`iskg new|run|check|bundle`, `iskg info|widgets|themes`).
- **Form validation** — `Form` with 8 built-in validators.
- **I18n / L10n** — `tr()` / `_()` with JSON or `.mo` catalogues, plus number and date formatting.
- **Content-safe layout** — frames and the window propagate the natural minimum size of their content, so widgets are never covered when resizing.
- **Debug tools** — bridge trace, widget tree dumps, `qDebug`-style print helpers, `WidgetInspector` (Alt+I), FPS meter and CSS hot reload.
- **Cross-platform** — Linux, Windows, macOS and BSD from a single codebase, with the native config path on each.
- **Zero HTTP** — no server, no ports, no browser tabs: just a window.
- **JS bridge** — bidirectional Python ↔ JavaScript calls for real-time UI updates.
- **`.tooltip` on every widget** — set via property or `config()`.
- **`after()` timers** — cancellable timer objects with `.cancel()` and `.running`.
- **Window flags for overlays** — `on_top`, `frameless` and `easy_drag` windows with live geometry and custom HTML resize grips.
- **7 embedded fonts** (SIL OFL) — no CDN, everything bundled.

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

if __name__ == "__main__":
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
iskg --version           # print the installed version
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
