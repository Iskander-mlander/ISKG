"""Test basic widgets - run with: python test_widgets_basic.py"""

from iskg import Application, VBox, Button, Label, Entry, ComboBox, CheckBox, RadioButton
from iskg import ProgressBar, Slider, SpinBox, ListBox, TreeView, Frame

app = Application("Basic Widgets Test", width=600, height=800)

btn = Button(text="Click me")
btn.bind("click", lambda e: print("Button clicked!"))

entry = Entry(text="Test", placeholder="Type here")
entry.bind("change", lambda e: print(f"Entry changed: {e}"))

combo = ComboBox(values=["Option A", "Option B", "Option C"], placeholder="Choose")
combo.bind("change", lambda e: print(f"Combo changed: {e}"))

check = CheckBox(text="Check me")
check.bind("change", lambda e: print(f"Checkbox: {e}"))

radio = RadioButton(text="Radio 1", group="g1")
radio.bind("change", lambda e: print(f"Radio: {e}"))

progress = ProgressBar(value=50)
slider = Slider(value=30, min=0, max=100)
spin = SpinBox(value=5, min=0, max=10)

listbox = ListBox(items=["Item 1", "Item 2", "Item 3"])
listbox.bind("change", lambda e: print(f"ListBox: {e}"))

tree = TreeView(items=[{"text": "Node 1", "children": [{"text": "Child 1"}]}])
tree.bind("change", lambda e: print(f"TreeView: {e}"))

frame = Frame(width=300, height=100)
frame.add(Label("Inside Frame"))

container = VBox(gap=10, padding=10)
container.add(Label("=== Basic Widgets Test ==="))
container.add(btn)
container.add(entry)
container.add(combo)
container.add(check)
container.add(radio)
container.add(progress)
container.add(slider)
container.add(spin)
container.add(listbox)
container.add(tree)
container.add(frame)

app.add(container)
app.run()
