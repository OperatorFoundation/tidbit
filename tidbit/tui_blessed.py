#!/usr/bin/env python3
"""
Tidbit Protocol - Blessed-based TUI

Simple, direct terminal interface using blessed.
"""

import sys
from blessed import Terminal
from tidbit.codec import encode_message, decode_message, to_binary
from tidbit.modes import MODES
from tidbit.types import Enum, Integer, Mode, Structure, Conditional
from tidbit.session import TidbitSession, ModeTransition, ControlAction


class TidbitBlessedTUI:
    def __init__(self):
        self.term = Terminal()
        self.session = TidbitSession("Local", "Remote", auto_loop=True)
        self.current_screen = "idle"
        self.field_values = {}
        self.field_specs = []
        self.selected_field = 0
        self.status_message = ""
        
    def run(self):
        with self.term.fullscreen(), self.term.cbreak(), self.term.hidden_cursor():
            while True:
                self.draw()
                key = self.term.inkey(timeout=0.1)
                
                if key.code == self.term.KEY_ESCAPE or key == 'q':
                    break
                
                if self.current_screen == "idle":
                    self.handle_idle_input(key)
                elif self.current_screen == "send":
                    self.handle_send_input(key)
                elif self.current_screen == "receive":
                    self.handle_receive_input(key)
                elif self.current_screen == "send_confirm":
                    self.handle_send_confirm_input(key)
                elif self.current_screen == "receive_confirm":
                    self.handle_receive_confirm_input(key)
    
    def draw(self):
        print(self.term.clear, end='')
        
        if self.current_screen == "idle":
            self.draw_idle()
        elif self.current_screen == "send":
            self.draw_send()
        elif self.current_screen == "receive":
            self.draw_receive()
        elif self.current_screen == "send_confirm":
            self.draw_send_confirm()
        elif self.current_screen == "receive_confirm":
            self.draw_receive_confirm()
        
        sys.stdout.flush()
    
    # ===== Idle Screen =====
    def draw_idle(self):
        header = " Tidbit Protocol - Choose Role "
        padded = (header + " " * self.term.width)[:self.term.width]
        print(self.term.move_y(0) + self.term.black_on_white(padded), end='')
        print(self.term.move(3, 2) + "1. Send First Message", end='')
        print(self.term.move(4, 2) + "2. Wait for Message", end='')
        print(self.term.move(6, 2) + "Q. Quit", end='')
    
    def handle_idle_input(self, key):
        if key == '1':
            self.session.prepare_to_send()
            self.current_screen = "send"
            self.setup_send_screen()
        elif key == '2':
            self.session.prepare_to_receive()
            self.current_screen = "receive"
            self.recv_input = ""
    
    # ===== Send Screen =====
    def setup_send_screen(self):
        mode_name = self.session.get_expected_mode()
        mode_spec = MODES.get(mode_name, {})
        
        # Initialize with defaults for discriminators first
        for field_name, field_type in mode_spec.items():
            if isinstance(field_type, Enum):
                if field_name not in self.field_values:
                    self.field_values[field_name] = field_type.options[0]
        
        # Now collect fields (conditionals will work because discriminators are set)
        self.field_specs = []
        self.selected_field = 0
        self._collect_fields(mode_spec, [])
    
    def _collect_fields(self, mode_spec, prefix):
        """Flatten mode spec into a list of (field_name, field_type, options/range)"""
        for field_name, field_type in mode_spec.items():
            full_name = ".".join(prefix + [field_name]) if prefix else field_name
            
            if isinstance(field_type, Conditional):
                # Get discriminator value to determine which case to use
                disc_field = field_type.discriminator_field
                disc_value = self.field_values.get(disc_field)
                
                if disc_value and disc_value in field_type.cases:
                    # Recursively collect fields from the selected case
                    self._collect_fields(field_type.cases[disc_value], prefix)
            elif isinstance(field_type, Enum):
                self.field_specs.append((full_name, 'enum', field_type.options))
                if full_name not in self.field_values:
                    self.field_values[full_name] = field_type.options[0]
            elif isinstance(field_type, Integer):
                self.field_specs.append((full_name, 'int', (field_type.min, field_type.max)))
                if full_name not in self.field_values:
                    self.field_values[full_name] = ""
            elif isinstance(field_type, Mode):
                self.field_specs.append((full_name, 'enum', field_type.modes))
                if full_name not in self.field_values:
                    self.field_values[full_name] = field_type.modes[0]
            elif isinstance(field_type, Structure):
                # Special case for language
                if field_name == "language" and len(field_type.fields) == 2:
                    self.field_specs.append((f"{full_name}.0", 'text', 1))
                    self.field_specs.append((f"{full_name}.1", 'text', 1))
                    if f"{full_name}.0" not in self.field_values:
                        self.field_values[f"{full_name}.0"] = "E"
                    if f"{full_name}.1" not in self.field_values:
                        self.field_values[f"{full_name}.1"] = "N"
                else:
                    for idx, sub_type in enumerate(field_type.fields.values()):
                        if isinstance(sub_type, Enum):
                            self.field_specs.append((f"{full_name}.{idx}", 'enum', sub_type.options))
                            if f"{full_name}.{idx}" not in self.field_values:
                                self.field_values[f"{full_name}.{idx}"] = sub_type.options[0]
    
    def draw_send(self):
        mode_name = self.session.get_expected_mode()
        msg_count = self.session.message_count
        
        header = f" SEND | Mode: {mode_name} | Msgs: {msg_count} | Enter=Send I=Idle "
        padded = (header + " " * self.term.width)[:self.term.width]
        print(self.term.move_y(0) + self.term.black_on_white(padded), end='')
        
        y = 2
        for idx, (field_name, field_type, extra) in enumerate(self.field_specs):
            if y >= self.term.height - 3:
                break
            
            prefix = ">" if idx == self.selected_field else " "
            value = self.field_values.get(field_name, "")
            
            if field_type == 'enum':
                options = extra
                display = f"{prefix} {field_name}: {value} (↑↓ or Space)"
            elif field_type == 'int':
                min_val, max_val = extra
                display = f"{prefix} {field_name} ({min_val}-{max_val}): {value}"
            elif field_type == 'text':
                max_len = extra
                display = f"{prefix} {field_name}: {value}"
            
            print(self.term.move(y, 0) + display[:self.term.width], end='')
            y += 1
        
        # Status line - only print if there's a message
        if self.status_message:
            print(self.term.move(self.term.height - 1, 0) + self.term.black_on_green(self.status_message[:self.term.width]), end='')
    
    def handle_send_input(self, key):
        if key.code == self.term.KEY_ENTER:
            self.try_send()
        elif key == 'I' or key == 'i':
            self.session.go_idle()
            self.current_screen = "idle"
        elif key.code == self.term.KEY_UP:
            self.selected_field = max(0, self.selected_field - 1)
        elif key.code == self.term.KEY_DOWN:
            self.selected_field = min(len(self.field_specs) - 1, self.selected_field + 1)
        elif key == ' ':
            self.cycle_enum_value()
        elif key.code == self.term.KEY_BACKSPACE:
            self.handle_backspace()
        elif len(key) == 1 and key.isprintable():
            # Only input to currently selected field
            self.handle_char_input(key)
    
    def cycle_enum_value(self):
        if self.selected_field >= len(self.field_specs):
            return
        
        field_name, field_type, options = self.field_specs[self.selected_field]
        if field_type != 'enum':
            return
        
        current = self.field_values.get(field_name, options[0])
        try:
            idx = options.index(current)
            next_idx = (idx + 1) % len(options)
            self.field_values[field_name] = options[next_idx]
            
            # Check if this is a discriminator - rebuild if so
            self._check_discriminator_change(field_name)
        except ValueError:
            self.field_values[field_name] = options[0]
    
    def _check_discriminator_change(self, field_name):
        """Check if changing this field requires rebuilding conditionals"""
        mode_name = self.session.get_expected_mode()
        mode_spec = MODES.get(mode_name, {})
        
        for cond_name, cond_type in mode_spec.items():
            if isinstance(cond_type, Conditional) and cond_type.discriminator_field == field_name:
                # Discriminator changed - rebuild
                self.setup_send_screen()
                break
    
    def handle_char_input(self, char):
        if self.selected_field >= len(self.field_specs):
            return
        
        field_name, field_type, extra = self.field_specs[self.selected_field]
        
        if field_type == 'int':
            if char.isdigit() or char == '-':
                current = self.field_values.get(field_name, "")
                self.field_values[field_name] = current + char
        elif field_type == 'text':
            max_len = extra
            if char.isalpha():
                self.field_values[field_name] = char.upper()
    
    def handle_backspace(self):
        if self.selected_field >= len(self.field_specs):
            return
        
        field_name, field_type, _ = self.field_specs[self.selected_field]
        
        if field_type in ('int', 'text'):
            current = self.field_values.get(field_name, "")
            if current:
                self.field_values[field_name] = current[:-1]
    
    def try_send(self):
        # Validate and collect values
        mode_name = self.session.get_expected_mode()
        mode_spec = MODES.get(mode_name)
        
        values = {}
        try:
            # Convert field_values to nested structure
            for field_name, value in self.field_values.items():
                if '.' in field_name:
                    # Structure field
                    parts = field_name.split('.')
                    base_name = parts[0]
                    idx = int(parts[1])
                    
                    if base_name not in values:
                        values[base_name] = []
                    
                    # Pad list if needed
                    while len(values[base_name]) <= idx:
                        values[base_name].append(None)
                    values[base_name][idx] = value
                else:
                    # Regular field - check if it needs int conversion
                    # Find the field spec
                    field_spec = None
                    for fname, ftype, fextra in self.field_specs:
                        if fname == field_name:
                            field_spec = (fname, ftype, fextra)
                            break
                    
                    if field_spec and field_spec[1] == 'int':
                        values[field_name] = int(value) if value else 0
                    else:
                        values[field_name] = value
            
            # Encode
            encoded, _, bits = encode_message(mode_spec, values)
            
            self.encoded_value = encoded
            self.encoded_bits = bits
            self.current_screen = "send_confirm"
            self.status_message = ""
        except Exception as e:
            import traceback
            self.status_message = f"Error: {e}"
            # For debugging - you can remove this later
            with open('/tmp/tidbit_error.log', 'w') as f:
                f.write(str(e) + '\n')
                traceback.print_exc(file=f)
    
    # ===== Send Confirm Screen =====
    def draw_send_confirm(self):
        header = " Message to Send "
        padded = (header + " " * self.term.width)[:self.term.width]
        print(self.term.move_y(0) + self.term.black_on_white(padded), end='')
        
        print(self.term.move(2, 2) + f"Decimal:     {self.encoded_value}", end='')
        print(self.term.move(3, 2) + f"Hexadecimal: 0x{self.encoded_value:x}", end='')
        print(self.term.move(4, 2) + f"Binary:      0b{self.encoded_value:b}", end='')
        print(self.term.move(5, 2) + f"Bits:        {self.encoded_bits}", end='')
        
        print(self.term.move(7, 2) + "Transmit this message via radio, then:", end='')
        print(self.term.move(9, 2) + "Enter: Confirm Sent", end='')
        print(self.term.move(10, 2) + "B: Back to Edit", end='')
    
    def handle_send_confirm_input(self, key):
        if key.code == self.term.KEY_ENTER:
            transition = ModeTransition(control=ControlAction.PASS_TURN)
            self.session.send_message(transition)
            self.check_screen_switch()
        elif key == 'B' or key == 'b':
            self.current_screen = "send"
    
    # ===== Receive Screen =====
    def draw_receive(self):
        mode_name = self.session.get_remote_mode()
        msg_count = self.session.message_count
        
        header = f" RECV | Expect: {mode_name} | Msgs: {msg_count} | Enter=Decode I=Idle "
        padded = (header + " " * self.term.width)[:self.term.width]
        print(self.term.move_y(0) + self.term.black_on_white(padded), end='')
        
        print(self.term.move(2, 2) + "Enter received message (dec/0xhex/0bbin):", end='')
        print(self.term.move(3, 2) + f"> {self.recv_input}_", end='')
        
        if self.status_message:
            print(self.term.move(self.term.height - 1, 0) + self.term.black_on_red(self.status_message[:self.term.width]), end='')
    
    def handle_receive_input(self, key):
        if key.code == self.term.KEY_ENTER:
            self.try_decode()
        elif key == 'I' or key == 'i':
            self.session.go_idle()
            self.current_screen = "idle"
        elif key.code == self.term.KEY_BACKSPACE:
            self.recv_input = self.recv_input[:-1] if self.recv_input else ""
        elif len(key) == 1 and key.isprintable():
            self.recv_input += key
    
    def try_decode(self):
        if not self.recv_input:
            self.status_message = "Error: Enter value"
            return
        
        try:
            value_str = self.recv_input.strip()
            if value_str.startswith('0x'):
                encoded = int(value_str, 16)
            elif value_str.startswith('0b'):
                encoded = int(value_str, 2)
            else:
                encoded = int(value_str)
            
            mode_name = self.session.get_remote_mode()
            mode_spec = MODES.get(mode_name)
            
            self.decoded = decode_message(mode_spec, encoded)
            self.current_screen = "receive_confirm"
            self.status_message = ""
        except Exception as e:
            self.status_message = f"Error: {e}"
    
    # ===== Receive Confirm Screen =====
    def draw_receive_confirm(self):
        header = " Received Message "
        padded = (header + " " * self.term.width)[:self.term.width]
        print(self.term.move_y(0) + self.term.black_on_white(padded), end='')
        
        y = 2
        print(self.term.move(y, 2) + "Decoded fields:", end='')
        y += 1
        
        for field_name, field_value in self.decoded.items():
            print(self.term.move(y, 4) + f"{field_name}: {field_value}", end='')
            y += 1
            if y >= self.term.height - 3:
                break
        
        print(self.term.move(self.term.height - 3, 2) + "Enter: Continue", end='')
        print(self.term.move(self.term.height - 2, 2) + "B: Back", end='')
    
    def handle_receive_confirm_input(self, key):
        if key.code == self.term.KEY_ENTER:
            transition = ModeTransition(control=ControlAction.PASS_TURN)
            self.session.receive_message(transition)
            self.check_screen_switch()
        elif key == 'B' or key == 'b':
            self.current_screen = "receive"
    
    # ===== Navigation =====
    def check_screen_switch(self):
        if not self.session.is_active() and not self.session.is_waiting():
            self.current_screen = "idle"
        elif self.session.is_our_turn():
            self.current_screen = "send"
            self.setup_send_screen()
        elif self.session.is_waiting_for_message():
            self.current_screen = "receive"
            self.recv_input = ""


def main():
    tui = TidbitBlessedTUI()
    tui.run()


if __name__ == "__main__":
    main()
