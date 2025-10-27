"""
Tidbit Protocol

A compact radio messaging protocol that runs on top of WSPR.
Uses mixed-radix encoding to efficiently pack structured data into 50-bit packets.
"""

__version__ = '0.1.0'

from .types import Enum, Integer, Float, Mode, Structure, Conditional, Text
from .codec import encode_message, decode_message, calculate_mode_size, to_binary, from_binary
from .modes import MODES
from .session import TidbitSession, ModeTransition, ControlAction, SessionState, SessionParticipant

__all__ = [
    # Types
    'Enum',
    'Integer', 
    'Float',
    'Mode',
    'Structure',
    'Conditional',
    'Text',
    # Codec functions
    'encode_message',
    'decode_message',
    'calculate_mode_size',
    'to_binary',
    'from_binary',
    # Mode library
    'MODES',
    # Session management
    'TidbitSession',
    'ModeTransition',
    'ControlAction',
    'SessionState',
    'SessionParticipant',
]
