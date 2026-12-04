"""Test editors - run with: python test_widgets_editors.py"""

from iskg import Application, VBox, Label, CodeEditor, Terminal, JSONEditor, MarkdownViewer

app = Application("Editors Test", width=800, height=800)

code = CodeEditor(language="python", text='print("Hello World")\nfor i in range(5):\n    print(i)')
term = Terminal()
json_ed = JSONEditor(value={"name": "test", "values": [1, 2, 3]})
md = MarkdownViewer(
    markdown="# Markdown\n\n**Bold** and *italic* text\n\n- List item 1\n- List item 2"
)

container = VBox(gap=15, padding=10)
container.add(Label("=== Editors Test ==="))
container.add(Label("CodeEditor:"))
container.add(code)
container.add(Label("Terminal:"))
container.add(term)
container.add(Label("JSONEditor:"))
container.add(json_ed)
container.add(Label("MarkdownViewer:"))
container.add(md)

app.add(container)
app.run()
