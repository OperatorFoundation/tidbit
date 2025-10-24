#!/usr/bin/env python3
"""
Test suite for Tidbit protocol
"""

import sys
sys.path.insert(0, '.')

from tidbit import encode_message, decode_message, MODES


def test_weather_report():
    print("Testing Weather Report Mode...")
    
    weather_data = {
        "temperature": 22,
        "humidity": 65,
        "pressure": 1013,
        "wind speed": 15,
        "wind direction": "NE",
        "conditions": "partly cloudy",
        "visibility": "good",
        "trend": "steady"
    }
    
    encoded, total_combinations, bits = encode_message(MODES["weather report"], weather_data)
    print(f"  Encoded: {encoded}")
    print(f"  Bits: {bits}")
    print(f"  Binary: {bin(encoded)}")
    
    decoded = decode_message(MODES["weather report"], encoded)
    print(f"  Decoded: {decoded}")
    
    # Verify round-trip
    assert decoded == weather_data, "Round-trip failed!"
    print("  ✓ Round-trip successful\n")


def test_cq_message():
    print("Testing CQ Message (First Message Mode)...")
    
    cq_message = {
        "message type": "CQ",
        "purpose": "rag chew",
        "band restrictions": "this band only",
        "distance preference": "any distance",
        "session length": "extended",
        "language": ["E", "N"]
    }
    
    encoded, total_combinations, bits = encode_message(MODES["first message"], cq_message)
    print(f"  Encoded: {encoded}")
    print(f"  Bits: {bits}")
    print(f"  Binary: {bin(encoded)}")
    
    decoded = decode_message(MODES["first message"], encoded)
    print(f"  Decoded: {decoded}")
    
    # Verify round-trip
    assert decoded == cq_message, "Round-trip failed!"
    print("  ✓ Round-trip successful\n")


def test_net_checkin():
    print("Testing Net Check-in Message...")
    
    checkin_message = {
        "message type": "net check-in",
        "net id": 42,
        "traffic": "local",
        "status": "checking in"
    }
    
    encoded, total_combinations, bits = encode_message(MODES["first message"], checkin_message)
    print(f"  Encoded: {encoded}")
    print(f"  Bits: {bits}")
    print(f"  Binary: {bin(encoded)}")
    
    decoded = decode_message(MODES["first message"], encoded)
    print(f"  Decoded: {decoded}")
    
    # Verify round-trip
    assert decoded == checkin_message, "Round-trip failed!"
    print("  ✓ Round-trip successful\n")


def test_session_init():
    print("Testing Session Initiation Mode...")
    
    session_data = {
        "response mode": "data exchange",
        "session id": 12345,
        "timestamp offset": 1234,
        "priority": "routine",
        "response window": 60,
        "retry count": 0,
        "fallback mode": "default"
    }
    
    encoded, total_combinations, bits = encode_message(MODES["session init"], session_data)
    print(f"  Encoded: {encoded}")
    print(f"  Bits: {bits}")
    print(f"  Binary: {bin(encoded)}")
    
    decoded = decode_message(MODES["session init"], encoded)
    print(f"  Decoded: {decoded}")
    
    # Verify round-trip
    assert decoded == session_data, "Round-trip failed!"
    print("  ✓ Round-trip successful\n")


if __name__ == '__main__':
    print("=" * 60)
    print("Tidbit Protocol Test Suite")
    print("=" * 60 + "\n")
    
    test_weather_report()
    test_cq_message()
    test_net_checkin()
    test_session_init()
    
    print("=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)
