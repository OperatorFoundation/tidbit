"""
Tidbit Protocol - Field Type Definitions

Defines the basic field types used in Tidbit mode specifications:
- Enum: Choose from a list of options
- Integer: Range-based integer with min/max/scale
- Float: Floating point with mantissa and exponent
- Mode: Mode switching field
- Structure: Nested field container
- Conditional: Conditional fields based on discriminator
"""

from math import ceil, log2


def _get_dummy_value(field_type):
    """Get a dummy value for encoding to determine base"""
    if isinstance(field_type, Enum):
        return field_type.options[0]
    elif isinstance(field_type, Integer):
        return field_type.min
    elif isinstance(field_type, Mode):
        return field_type.modes[0]
    elif isinstance(field_type, Structure):
        return {k: _get_dummy_value(v) for k, v in field_type.fields.items()}
    return None


class Enum:
    """Choose from a predefined list of options"""
    
    def __init__(self, options):
        self.options = options
        self.base = len(options)
    
    def encode(self, value):
        """Returns (encoded_int, base)"""
        if value not in self.options:
            raise ValueError(f"Value {value} not in options {self.options}")
        return (self.options.index(value), self.base)
    
    def decode(self, value):
        """Returns the option string for the given index"""
        return self.options[value]


class Integer:
    """Integer field with min/max range and scale"""
    
    def __init__(self, min, scale, max):
        self.min = min
        self.scale = scale
        self.max = max
        self.base = (max - min) // scale + 1
    
    def encode(self, value):
        """Returns (encoded_int, base)"""
        if value < self.min or value > self.max:
            raise ValueError(f"Value {value} outside range [{self.min}, {self.max}]")
        if (value - self.min) % self.scale != 0:
            raise ValueError(f"Value {value} not aligned to scale {self.scale}")
        return ((value - self.min) // self.scale, self.base)
    
    def decode(self, value):
        """Returns the actual integer value"""
        return value * self.scale + self.min


class Float:
    """Floating point with separate mantissa and exponent ranges"""
    
    def __init__(self, mantissa_range, exponent_range):
        self.mantissa_range = mantissa_range
        self.exponent_range = exponent_range
        self.mantissa_base = mantissa_range
        self.exponent_base = exponent_range
        self.base = mantissa_range * exponent_range
    
    def encode(self, value):
        """
        Returns (encoded_int, base)
        value should be a tuple: (mantissa, exponent)
        """
        mantissa, exponent = value
        if mantissa < 0 or mantissa >= self.mantissa_range:
            raise ValueError(f"Mantissa {mantissa} outside range [0, {self.mantissa_range})")
        if exponent < 0 or exponent >= self.exponent_range:
            raise ValueError(f"Exponent {exponent} outside range [0, {self.exponent_range})")
        
        encoded = mantissa + exponent * self.mantissa_base
        return (encoded, self.base)
    
    def decode(self, value):
        """Returns (mantissa, exponent) tuple"""
        mantissa = value % self.mantissa_base
        exponent = value // self.mantissa_base
        return (mantissa, exponent)


class Mode:
    """Mode switching field"""
    
    def __init__(self, modes):
        self.modes = modes
        self.base = len(modes)
    
    def encode(self, value):
        """Returns (encoded_int, base)"""
        if value not in self.modes:
            raise ValueError(f"Mode {value} not in modes {self.modes}")
        return (self.modes.index(value), self.base)
    
    def decode(self, value):
        """Returns the mode string"""
        return self.modes[value]


class Structure:
    """Container for nested fields"""
    
    def __init__(self, fields):
        self.fields = fields if isinstance(fields, dict) else {i: f for i, f in enumerate(fields)}
        # Calculate total base
        self.base = 1
        for field_type in self.fields.values():
            if hasattr(field_type, 'base'):
                self.base *= field_type.base
            else:
                dummy_val = _get_dummy_value(field_type)
                _, base = field_type.encode(dummy_val)
                self.base *= base
    
    def encode(self, values):
        """Returns (encoded_int, base)"""
        total = 0
        total_base = 1
        
        for key, field_type in self.fields.items():
            value = values[key] if isinstance(values, dict) else values[key]
            encoded_value, base = field_type.encode(value)
            total += encoded_value * total_base
            total_base *= base
        
        return (total, self.base)
    
    def decode(self, value):
        """Returns dict/list of decoded values"""
        # Check if original input was a list (numeric keys starting from 0)
        is_list = all(isinstance(k, int) for k in self.fields.keys())
        result = [] if is_list else {}
        
        for key, field_type in self.fields.items():
            # Get base for this field
            if hasattr(field_type, 'base'):
                base = field_type.base
            else:
                dummy_val = _get_dummy_value(field_type)
                _, base = field_type.encode(dummy_val)
            
            field_value = value % base
            value //= base
            
            decoded = field_type.decode(field_value)
            if is_list:
                result.append(decoded)
            else:
                result[key] = decoded
        
        return result


class Conditional:
    """Conditional fields based on a discriminator field value"""
    
    def __init__(self, discriminator_field, cases):
        """
        discriminator_field: name of the field to check (must appear earlier in mode spec)
        cases: dict mapping discriminator values to sub-mode specs (ordered dicts)
        """
        self.discriminator_field = discriminator_field
        self.cases = cases
        
        # Calculate maximum base across all cases
        self.base = max(self._calculate_case_base(case_spec) for case_spec in cases.values())
    
    def _calculate_case_base(self, case_spec):
        """Calculate the total base for a case specification"""
        total_base = 1
        for field_type in case_spec.values():
            if hasattr(field_type, 'base'):
                total_base *= field_type.base
            else:
                dummy_val = _get_dummy_value(field_type)
                _, base = field_type.encode(dummy_val)
                total_base *= base
        return total_base
    
    def encode(self, values, discriminator_value):
        """
        Returns (encoded_int, base)
        discriminator_value: the value of the discriminator field (already decoded)
        """
        if discriminator_value not in self.cases:
            raise ValueError(f"Discriminator value {discriminator_value} not in cases")
        
        case_spec = self.cases[discriminator_value]
        total = 0
        total_base = 1
        
        for field_name, field_type in case_spec.items():
            encoded_value, base = field_type.encode(values[field_name])
            total += encoded_value * total_base
            total_base *= base
        
        return (total, self.base)
    
    def decode(self, value, discriminator_value):
        """Returns dict of decoded values for the selected case"""
        if discriminator_value not in self.cases:
            raise ValueError(f"Discriminator value {discriminator_value} not in cases")
        
        case_spec = self.cases[discriminator_value]
        result = {}
        
        for field_name, field_type in case_spec.items():
            if hasattr(field_type, 'base'):
                base = field_type.base
            else:
                dummy_val = _get_dummy_value(field_type)
                _, base = field_type.encode(dummy_val)
            
            field_value = value % base
            value //= base
            
            result[field_name] = field_type.decode(field_value)
        
        return result


class Text:
    """Text field with encoding options"""
    
    def __init__(self, max_chars, encoding='unicode', codepage=None):
        self.max_chars = max_chars
        self.encoding = encoding
        self.codepage = codepage
        # TODO: Calculate base based on encoding and compression
        # For now, placeholder implementation
        self.base = 256 ** max_chars  # Simplified
    
    def encode(self, value):
        """Returns (encoded_int, base)"""
        # TODO: Implement text compression (Unishox2, delta encoding, etc.)
        raise NotImplementedError("Text encoding not yet implemented")
    
    def decode(self, value):
        """Returns the decoded text string"""
        # TODO: Implement text decompression
        raise NotImplementedError("Text decoding not yet implemented")
