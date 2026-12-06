"""Test containers - Notebook, MDI, PanedWindow - run with: python tests/test_widgets_containers_demo.py"""

from iskg import (
    Application,
    Frame,
    Label,
    MdiArea,
    MdiSubWindow,
    Notebook,
    PanedWindow,
    VBox,
)


def main() -> None:
    app = Application("Containers Test", width=800, height=600)

    # Notebook
    nb = Notebook()
    nb.add_tab("Tab 1", Label("Content of Tab 1"))
    nb.add_tab("Tab 2", Label("Content of Tab 2"))
    nb.add_tab("Tab 3", Label("Content of Tab 3"))
    nb.bind("change", lambda e: print(f"Notebook tab: {e}"))

    # MDI Area
    mdi = MdiArea()
    win1 = MdiSubWindow(title="Window 1", width=300, height=200)
    win1.add(Label("MDI Window 1 content"))
    win2 = MdiSubWindow(title="Window 2", width=300, height=200)
    win2.add(Label("MDI Window 2 content"))
    mdi.add_subwindow(win1)
    mdi.add_subwindow(win2)

    # PanedWindow
    pane_left = Frame(width=200, height=300, style="background:#1a2a3a;")
    pane_left.add(Label("Left Pane"))
    pane_right = Frame(width=200, height=300, style="background:#1a3a2a;")
    pane_right.add(Label("Right Pane"))
    paned = PanedWindow(orientation="horizontal")
    paned.add(pane_left)
    paned.add(pane_right)

    container = VBox(gap=15, padding=10)
    container.add(Label("=== Containers Test ==="))
    container.add(Label("Notebook:"))
    container.add(nb)
    container.add(Label("MDI Area:"))
    container.add(mdi)
    container.add(Label("PanedWindow:"))
    container.add(paned)

    app.add(container)
    app.run()


if __name__ == "__main__":
    main()
