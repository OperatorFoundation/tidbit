"""
Tidbit Protocol - Encoder/Decoder

Handles encoding and decoding of messages using mixed-radix number system.
Each field contributes its value multiplied by the product of all previous bases.
"""

from math import ceil, log2
from .types import Conditional, _get_dummy_value


def encode_message(mode_spec, values):
    """
    Encodes a message according to the mode specification.
    
    Args:
        mode_spec: Ordered dict of field_name -> field_type
        values: Dict of field_name -> value
    
    Returns:
        tuple: (encoded_int, total_combinations, bits_needed)
    """
    total = 0
    total_base = 1
    decoded_so_far = {}  # Track decoded values for conditional fields
    
    for field_name, field_type in mode_spec.items():
        if isinstance(field_type, Conditional):
            # Get the discriminator value from already-processed fields
            discriminator_value = decoded_so_far[field_type.discriminator_field]
            encoded_value, base = field_type.encode(values, discriminator_value)
        else:
            encoded_value, base = field_type.encode(values[field_name])
            decoded_so_far[field_name] = values[field_name]
        
        total += encoded_value * total_base
        total_base *= base
    
    bits_needed = ceil(log2(total_base)) if total_base > 1 else 0
    
    return total, total_base, bits_needed


def decode_message(mode_spec, encoded_value):
    """
    Decodes a message according to the mode specification.
    
    Args:
        mode_spec: Ordered dict of field_name -> field_type
        encoded_value: Integer to decode
    
    Returns:
        dict: field_name -> decoded_value
    """
    result = {}
    
    for field_name, field_type in mode_spec.items():
        if isinstance(field_type, Conditional):
            # Get the discriminator value from already-decoded fields
            discriminator_value = result[field_type.discriminator_field]
            base = field_type.base
            field_value = encoded_value % base
            encoded_value //= base
            
            # Decode the conditional fields and merge into result
            conditional_result = field_type.decode(field_value, discriminator_value)
            result.update(conditional_result)
        else:
            if hasattr(field_type, 'base'):
                base = field_type.base
            else:
                dummy_val = _get_dummy_value(field_type)
                _, base = field_type.encode(dummy_val)
            
            field_value = encoded_value % base
            encoded_value //= base
            
            result[field_name] = field_type.decode(field_value)
    
    return result


def calculate_mode_size(mode_spec):
    """
    Calculate the total number of combinations and bits needed for a mode.
    
    Args:
        mode_spec: Ordered dict of field_name -> field_type
    
    Returns:
        tuple: (total_combinations, bits_needed)
    """
    total_base = 1
    
    for field_type in mode_spec.values():
        if hasattr(field_type, 'base'):
            total_base *= field_type.base
        else:
            dummy_val = _get_dummy_value(field_type)
            _, base = field_type.encode(dummy_val)
            total_base *= base
    
    bits_needed = ceil(log2(total_base)) if total_base > 1 else 0
    
    return total_base, bits_needed


def to_binary(encoded_value, bits):
    """
    Convert encoded integer to binary string of specified length.
    
    Args:
        encoded_value: Integer to convert
        bits: Number of bits in output
    
    Returns:
        str: Binary string (e.g., "10101011")
    """
    return format(encoded_value, f'0{bits}b')


def from_binary(binary_string):
    """
    Convert binary string to integer.
    
    Args:
        binary_string: Binary string (e.g., "10101011")
    
    Returns:
        int: Decoded integer
    """
    return int(binary_string, 2)
