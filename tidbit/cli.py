#!/usr/bin/env python3
"""
Tidbit Protocol - Command Line Interface

Provides commands for encoding, decoding, and inspecting Tidbit messages.
"""

import sys
import json
import argparse
from .codec import encode_message, decode_message, calculate_mode_size, to_binary, from_binary
from .modes import MODES


def cmd_list_modes(args):
    """List all available modes"""
    print("Available modes:")
    for mode_name in MODES.keys():
        mode_spec = MODES[mode_name]
        combinations, bits = calculate_mode_size(mode_spec)
        print(f"  {mode_name:20s} - {bits:2d} bits ({combinations:,} combinations)")


def cmd_inspect_mode(args):
    """Inspect a mode's field structure"""
    if args.mode not in MODES:
        print(f"Error: Mode '{args.mode}' not found")
        print(f"Available modes: {', '.join(MODES.keys())}")
        return 1
    
    mode_spec = MODES[args.mode]
    combinations, bits = calculate_mode_size(mode_spec)
    
    print(f"Mode: {args.mode}")
    print(f"Total: {bits} bits ({combinations:,} combinations)")
    print(f"\nFields:")
    
    # TODO: Recursively print field structure with indentation
    for field_name, field_type in mode_spec.items():
        print(f"  {field_name}: {field_type.__class__.__name__}")


def cmd_encode(args):
    """Encode a message from JSON"""
    if args.mode not in MODES:
        print(f"Error: Mode '{args.mode}' not found")
        return 1
    
    try:
        values = json.loads(args.json)
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON: {e}")
        return 1
    
    try:
        mode_spec = MODES[args.mode]
        encoded, total_combinations, bits = encode_message(mode_spec, values)
        
        print(f"Encoded value: {encoded}")
        print(f"Bits needed: {bits}")
        print(f"Binary: {to_binary(encoded, bits)}")
        
        if args.hex:
            print(f"Hex: {hex(encoded)}")
        
    except Exception as e:
        print(f"Error encoding message: {e}")
        return 1


def cmd_decode(args):
    """Decode a message to JSON"""
    if args.mode not in MODES:
        print(f"Error: Mode '{args.mode}' not found")
        return 1
    
    try:
        # Parse input as either decimal, hex, or binary
        if args.value.startswith('0x'):
            encoded = int(args.value, 16)
        elif args.value.startswith('0b'):
            encoded = int(args.value, 2)
        else:
            encoded = int(args.value)
        
        mode_spec = MODES[args.mode]
        decoded = decode_message(mode_spec, encoded)
        
        print(json.dumps(decoded, indent=2))
        
    except Exception as e:
        print(f"Error decoding message: {e}")
        return 1


def main():
    parser = argparse.ArgumentParser(
        description='Tidbit Protocol - Efficient radio messaging',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  tidbit list
  tidbit inspect "weather report"
  tidbit encode "weather report" '{"temperature": 22, "humidity": 65, ...}'
  tidbit decode "weather report" 123456
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # List command
    parser_list = subparsers.add_parser('list', help='List available modes')
    parser_list.set_defaults(func=cmd_list_modes)
    
    # Inspect command
    parser_inspect = subparsers.add_parser('inspect', help='Inspect a mode')
    parser_inspect.add_argument('mode', help='Mode name')
    parser_inspect.set_defaults(func=cmd_inspect_mode)
    
    # Encode command
    parser_encode = subparsers.add_parser('encode', help='Encode a message')
    parser_encode.add_argument('mode', help='Mode name')
    parser_encode.add_argument('json', help='JSON message data')
    parser_encode.add_argument('--hex', action='store_true', help='Also output hex')
    parser_encode.set_defaults(func=cmd_encode)
    
    # Decode command
    parser_decode = subparsers.add_parser('decode', help='Decode a message')
    parser_decode.add_argument('mode', help='Mode name')
    parser_decode.add_argument('value', help='Encoded value (decimal, 0x prefix for hex, 0b for binary)')
    parser_decode.set_defaults(func=cmd_decode)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
