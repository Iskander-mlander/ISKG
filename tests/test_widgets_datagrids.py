"""Test data grids - run with: python tests/test_widgets_datagrids.py [--auto]"""

from _demo_auto import parse_auto_argv, run_auto

from iskg import Application, DataGrid, Label, ListBox, PropertyGrid, TreeView, VBox


def main() -> None:
    args = parse_auto_argv()
    app = Application("Data Grids Test", width=800, height=600)

    # DataGrid
    dg = DataGrid(
        columns=["ID", "Name", "Active"],
        column_types=["int", "text", "bool"],
        rows=[
            ["1", "Item 1", "true"],
            ["2", "Item 2", "false"],
            ["3", "Item 3", "true"],
        ],
    )
    dg.bind("change", lambda e: print(f"DataGrid: {e}"))

    # PropertyGrid
    class Settings:
        username = "john"
        age = 30
        admin = False

    settings = Settings()
    pg = PropertyGrid(
        target=settings,
        properties=["username", "age", "admin"],
    )
    pg.bind("change", lambda e: print(f"PropertyGrid: {e}"))

    # TreeView
    tree = TreeView(
        items=[
            {
                "text": "Folder 1",
                "children": [
                    {"text": "File 1.txt"},
                    {"text": "File 2.txt"},
                ],
            },
            {
                "text": "Folder 2",
                "children": [
                    {"text": "File 3.txt"},
                ],
            },
        ]
    )
    tree.bind("change", lambda e: print(f"TreeView: {e}"))

    # ListBox
    listbox = ListBox(items=["Item 1", "Item 2", "Item 3", "Item 4"])
    listbox.bind("change", lambda e: print(f"ListBox: {e}"))

    container = VBox(gap=15, padding=10)
    container.add(Label("=== Data Grids Test ==="))
    container.add(Label("DataGrid:"))
    container.add(dg)
    container.add(Label("PropertyGrid:"))
    container.add(pg)
    container.add(Label("TreeView:"))
    container.add(tree)
    container.add(Label("ListBox:"))
    container.add(listbox)

    app.add(container)
    if args.auto:
        run_auto(app, timeout_ms=args.timeout_ms)
    else:
        app.run()


if __name__ == "__main__":
    main()
