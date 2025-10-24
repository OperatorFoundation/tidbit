"""
Tidbit Protocol - Mode Library

Defines standard modes for the Tidbit protocol.
Each mode is an ordered dict of field definitions.
"""

from .types import Enum, Integer, Float, Mode, Structure, Conditional

# Common character sets
LETTERS = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
DIGITS = list("0123456789")
ALPHANUMERIC = LETTERS + DIGITS

# Common field definitions
PERCENTAGE = Integer(min=0, scale=1, max=100)
BYTE = Integer(min=0, scale=1, max=255)
PRIORITIES = ["routine", "priority", "urgent", "emergency"]
YESNO = ["no", "yes"]

# Session Initiation Mode
SessionInitMode = {
    "response mode": Enum([
        "ack only", "data exchange", "streaming", 
        "emergency", "file transfer", "telemetry"
    ]),
    "session id": Integer(min=0, scale=1, max=65535),
    "timestamp offset": Integer(min=0, scale=1, max=4095),
    "priority": Enum(PRIORITIES),
    "response window": Integer(min=1, scale=1, max=256),
    "retry count": Integer(min=0, scale=1, max=7),
    "fallback mode": Mode(["default", "minimal", "emergency", "none"]),
}

# Weather Report Mode
WeatherReportMode = {
    "temperature": Integer(min=-50, scale=1, max=50),
    "humidity": PERCENTAGE,
    "pressure": Integer(min=950, scale=1, max=1050),
    "wind speed": Integer(min=0, scale=1, max=127),
    "wind direction": Enum([
        "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
        "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"
    ]),
    "conditions": Enum([
        "clear", "partly cloudy", "cloudy", "overcast",
        "light rain", "rain", "heavy rain", "thunderstorm",
        "light snow", "snow", "heavy snow", "sleet",
        "fog", "mist", "haze", "smoke"
    ]),
    "visibility": Enum([
        "excellent", "good", "moderate", "poor", "very poor"
    ]),
    "trend": Enum([
        "improving", "steady", "worsening"
    ]),
}

# Rag Chew Question Mode
RagChewQuestionMode = {
    "topic": Enum([
        "weather",
        "health and wellbeing",
        "family",
        "work and occupation",
        "hobbies and interests",
        "equipment and station",
        "recent activities",
        "plans and projects",
        "local news and events",
        "propagation conditions",
        "other contacts today",
        "travel",
        "home and property",
        "food and cooking",
        "books and media",
        "general inquiry"
    ]),
    "question type": Enum([
        "how is",
        "what about",
        "any news on",
        "tell me about",
        "how was",
        "any plans for",
        "how's it going with",
        "what's new with"
    ]),
    "time frame": Enum([
        "right now",
        "today",
        "recently",
        "this week",
        "lately",
        "coming up",
        "general"
    ]),
    "detail level": Enum([
        "brief",
        "normal",
        "detailed"
    ]),
    "response mode": Mode([
        "short answer",
        "weather report",
        "detailed narrative",
        "status update"
    ]),
}

# First Message Mode (unencrypted, includes CQ)
FirstMessageMode = {
    "message type": Enum(["CQ", "directed call", "net check-in", "net control"]),
    
    "details": Conditional("message type", {
        "CQ": {
            "purpose": Enum([
                "general contact", "rag chew", "contest", "DX only",
                "emergency traffic", "health and welfare", 
                "technical discussion", "skeds and schedules"
            ]),
            "band restrictions": Enum([
                "any band", "this band only", "HF only", "VHF/UHF only"
            ]),
            "distance preference": Enum([
                "any distance", "local only", "DX preferred", "regional"
            ]),
            "session length": Enum([
                "quick contact", "short chat", "extended", "open ended"
            ]),
            "language": Structure([Enum(LETTERS), Enum(LETTERS)]),
        },
        
        "directed call": {
            "urgency": Enum(PRIORITIES),
            "purpose": Enum([
                "general contact", "health and welfare", 
                "meeting request", "emergency"
            ]),
        },
        
        "net check-in": {
            "net id": BYTE,
            "traffic": Enum(["none", "local", "relay", "emergency"]),
            "status": Enum(["monitoring", "checking in", "checking out"]),
        },
        
        "net control": {
            "net id": BYTE,
            "command": Enum([
                "net opening", "call for check-ins", "standby",
                "net closing", "emergency traffic", "directed call"
            ]),
        }
    })
}

# Mode registry
MODES = {
    "session init": SessionInitMode,
    "weather report": WeatherReportMode,
    "rag chew question": RagChewQuestionMode,
    "first message": FirstMessageMode,
}
