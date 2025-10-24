#!/usr/bin/env python3
"""
Tidbit Protocol - Terminal User Interface

Interactive TUI for encoding and decoding Tidbit messages.
"""

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import Header, Footer, Button, Select, Input, Static, Label, TabbedContent, TabPane
from textual.binding import Binding
from textual import on

from tidbit.codec import encode_message, decode_message, calculate_mode_size, to_binary
from tidbit.modes import MODES
from tidbit.types import Enum, Integer, Float, Mode, Structure, Conditional


class TidbitTUI(App):
    """Tidbit Protocol TUI Application"""
    
    CSS = """
    Screen {
        background: $surface;
    }
    
    #mode_selector {
        width: 100%;
        margin: 1;
    }
    
    .field_container {
        height: auto;
        margin: 0 1;
        padding: 1;
        border: solid $primary;
    }
    
    .field_label {
        margin-bottom: 1;
        color: $text;
        text-style: bold;
    }
    
    .field_input {
        width: 100%;
        margin-bottom: 1;
    }
    
    #output_container {
        height: auto;
        margin: 1;
        padding: 1;
        border: solid $success;
        background: $surface-darken-1;
    }
    
    .output_label {
        color: $success;
        text-style: bold;
    }
    
    .output_value {
        color: $text;
        margin-left: 2;
    }
    
    #decode_input {
        width: 100%;
        margin: 1;
    }
    
    #decode_output {
        height: auto;
        margin: 1;
        padding: 1;
        border: solid $success;
        background: $surface-darken-1;
    }
    
    Button {
        margin: 1;
    }
    """
    
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("ctrl+c", "quit", "Quit", show=False),
    ]
    
    def __init__(self):
        super().__init__()
        self.selected_mode = None
        self.field_values = {}
        self.field_widgets = {}
    
    def compose(self) -> ComposeResult:
        yield Header()
        
        with TabbedContent():
            with TabPane("Encode", id="encode_tab"):
                yield Label("Select Mode:", classes="field_label")
                yield Select(
                    [(name, name) for name in MODES.keys()],
                    id="mode_selector",
                    prompt="Choose a mode..."
                )
                yield ScrollableContainer(id="fields_container")
                yield Button("Encode Message", id="encode_button", variant="primary")
                yield Container(id="output_container")
            
            with TabPane("Decode", id="decode_tab"):
                yield Label("Select Mode:", classes="field_label")
                yield Select(
                    [(name, name) for name in MODES.keys()],
                    id="decode_mode_selector",
                    prompt="Choose a mode..."
                )
                yield Label("Enter encoded value (decimal, 0x for hex, 0b for binary):", classes="field_label")
                yield Input(placeholder="e.g., 123456 or 0x1E240 or 0b11110001001000000", id="decode_input")
                yield Button("Decode Message", id="decode_button", variant="primary")
                yield ScrollableContainer(id="decode_output")
        
        yield Footer()
    
    @on(Select.Changed, "#mode_selector")
    def mode_selected(self, event: Select.Changed) -> None:
        """Handle mode selection for encoding"""
        if event.value == Select.BLANK:
            return
        
        self.selected_mode = event.value
        self.field_values = {}
        self.field_widgets = {}
        
        # Clear and rebuild fields
        container = self.query_one("#fields_container")
        container.remove_children()
        
        mode_spec = MODES[self.selected_mode]
        self._build_fields(container, mode_spec, [])
    
    def _build_fields(self, container, mode_spec, path):
        """Recursively build input fields for a mode specification"""
        for field_name, field_type in mode_spec.items():
            field_path = path + [field_name]
            field_key = ".".join(field_path)
            # Create safe ID by replacing spaces and dots with underscores
            safe_id = field_key.replace(" ", "_").replace(".", "_")
            
            field_container = Vertical(classes="field_container")
            
            # Build the label
            label = Label(field_name, classes="field_label")
            
            if isinstance(field_type, Conditional):
                # For conditional fields, we'll rebuild them when discriminator changes
                note = Label("(conditional - select discriminator first)", classes="output_value")
                field_container.compose_add_child(label)
                field_container.compose_add_child(note)
                self.field_widgets[field_key] = ("conditional", field_container, field_type)
            
            elif isinstance(field_type, Enum):
                select = Select(
                    [(opt, opt) for opt in field_type.options],
                    prompt=f"Choose {field_name}...",
                    id=f"field_{safe_id}"
                )
                field_container.compose_add_child(label)
                field_container.compose_add_child(select)
                self.field_widgets[field_key] = ("select", select, field_type)
            
            elif isinstance(field_type, Integer):
                input_widget = Input(
                    placeholder=f"Enter {field_name} ({field_type.min} to {field_type.max})",
                    id=f"field_{safe_id}"
                )
                field_container.compose_add_child(label)
                field_container.compose_add_child(input_widget)
                self.field_widgets[field_key] = ("input", input_widget, field_type)
            
            elif isinstance(field_type, Mode):
                select = Select(
                    [(mode, mode) for mode in field_type.modes],
                    prompt=f"Choose {field_name}...",
                    id=f"field_{safe_id}"
                )
                field_container.compose_add_child(label)
                field_container.compose_add_child(select)
                self.field_widgets[field_key] = ("select", select, field_type)
            
            elif isinstance(field_type, Structure):
                field_container.compose_add_child(label)
                # For structures, create sub-fields
                if isinstance(field_type.fields, dict):
                    for sub_name, sub_type in field_type.fields.items():
                        if isinstance(sub_type, Enum):
                            sub_safe_id = f"{safe_id}_{sub_name}".replace(" ", "_")
                            select = Select(
                                [(opt, opt) for opt in sub_type.options],
                                prompt=f"Choose {sub_name}...",
                                id=f"field_{sub_safe_id}"
                            )
                            field_container.compose_add_child(select)
                            self.field_widgets[f"{field_key}.{sub_name}"] = ("select", select, sub_type)
                else:
                    # List-based structure
                    for idx, sub_type in enumerate(field_type.fields.values()):
                        if isinstance(sub_type, Enum):
                            select = Select(
                                [(opt, opt) for opt in sub_type.options],
                                prompt=f"Choose element {idx}...",
                                id=f"field_{safe_id}_{idx}"
                            )
                            field_container.compose_add_child(select)
                            self.field_widgets[f"{field_key}.{idx}"] = ("select", select, sub_type)
            
            container.mount(field_container)
    
    @on(Button.Pressed, "#encode_button")
    def encode_pressed(self) -> None:
        """Handle encode button press"""
        if not self.selected_mode:
            self._show_output("Please select a mode first")
            return
        
        # Collect field values
        values = {}
        mode_spec = MODES[self.selected_mode]
        
        try:
            for field_name, field_type in mode_spec.items():
                if isinstance(field_type, Conditional):
                    # Skip conditional fields for now - need discriminator value
                    continue
                
                widget_info = self.field_widgets.get(field_name)
                if not widget_info:
                    continue
                
                widget_type, widget, _ = widget_info
                
                if widget_type == "select":
                    if widget.value == Select.BLANK:
                        self._show_output(f"Please select a value for '{field_name}'")
                        return
                    values[field_name] = widget.value
                
                elif widget_type == "input":
                    if not widget.value:
                        self._show_output(f"Please enter a value for '{field_name}'")
                        return
                    try:
                        values[field_name] = int(widget.value)
                    except ValueError:
                        self._show_output(f"Invalid integer for '{field_name}': {widget.value}")
                        return
                
                # Handle Structure fields
                if isinstance(field_type, Structure):
                    struct_values = []
                    for idx in range(len(field_type.fields)):
                        sub_widget_info = self.field_widgets.get(f"{field_name}.{idx}")
                        if sub_widget_info:
                            _, sub_widget, _ = sub_widget_info
                            if sub_widget.value == Select.BLANK:
                                self._show_output(f"Please select all values for '{field_name}'")
                                return
                            struct_values.append(sub_widget.value)
                    values[field_name] = struct_values
            
            # Encode the message
            encoded, total_combinations, bits = encode_message(mode_spec, values)
            binary = to_binary(encoded, bits)
            
            # Display output
            output = f"""[b]Encoded Message[/b]

[b]Decimal:[/b] {encoded}
[b]Hexadecimal:[/b] {hex(encoded)}
[b]Bits needed:[/b] {bits}
[b]Binary:[/b] {binary}

[b]Total combinations:[/b] {total_combinations:,}
"""
            self._show_output(output)
        
        except Exception as e:
            self._show_output(f"[red]Error encoding message:[/red]\n{str(e)}")
    
    def _show_output(self, text: str) -> None:
        """Display output in the output container"""
        container = self.query_one("#output_container")
        container.remove_children()
        container.mount(Static(text, markup=True))
    
    @on(Button.Pressed, "#decode_button")
    def decode_pressed(self) -> None:
        """Handle decode button press"""
        mode_selector = self.query_one("#decode_mode_selector")
        input_widget = self.query_one("#decode_input")
        
        if mode_selector.value == Select.BLANK:
            self._show_decode_output("[red]Please select a mode first[/red]")
            return
        
        if not input_widget.value:
            self._show_decode_output("[red]Please enter an encoded value[/red]")
            return
        
        try:
            # Parse input
            value_str = input_widget.value.strip()
            if value_str.startswith('0x'):
                encoded = int(value_str, 16)
            elif value_str.startswith('0b'):
                encoded = int(value_str, 2)
            else:
                encoded = int(value_str)
            
            # Decode
            mode_spec = MODES[mode_selector.value]
            decoded = decode_message(mode_spec, encoded)
            
            # Format output
            output = "[b]Decoded Message[/b]\n\n"
            for field_name, field_value in decoded.items():
                output += f"[cyan]{field_name}:[/cyan] {field_value}\n"
            
            self._show_decode_output(output)
        
        except ValueError as e:
            self._show_decode_output(f"[red]Invalid input format:[/red]\n{str(e)}")
        except Exception as e:
            self._show_decode_output(f"[red]Error decoding message:[/red]\n{str(e)}")
    
    def _show_decode_output(self, text: str) -> None:
        """Display output in the decode output container"""
        container = self.query_one("#decode_output")
        container.remove_children()
        container.mount(Static(text, markup=True))


def main():
    app = TidbitTUI()
    app.run()


if __name__ == "__main__":
    main()
