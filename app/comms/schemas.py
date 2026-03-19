"""
app/comms/schemas.py
Pydantic models for all WebSocket messages exchanged between Jetson backend
and iPad frontend.
"""

import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ── Server → Client messages ──────────────────────────────────────────────────

class ServerMessage(BaseModel):
    """Generic envelope wrapping every server-to-client WebSocket message."""
    type: str                              # message type key (e.g. "speak", "state_change")
    data: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)

    def to_json(self) -> str:
        return self.model_dump_json()


class PersonEvent(BaseModel):
    """Sent when a person's presence or suspicion state changes."""
    present: bool                          # is a person currently in frame?
    suspicion_score: int = 0               # current suspicion score (0-15+)
    time_at_door: float = 0.0             # seconds person has been at door
    zone: str = "unknown"                  # which zone the person is in


class StateChangeEvent(BaseModel):
    """Sent whenever the state machine transitions."""
    old_state: str
    new_state: str


class SpeakEvent(BaseModel):
    """Tells the iPad to speak a line via TTS and show an expression."""
    text: str
    expression: str = "talking"            # face expression to show while speaking
    duration_hint: float = 3.0            # estimated seconds to speak (for animation sync)


class ExpressionEvent(BaseModel):
    """
    Tells the iPad to change the robot face expression.
    Valid expressions: idle | wake | suspicious | smug | angry | laugh | talking | listening
    """
    expression: str


class TranscriptMessage(BaseModel):
    """Client → Server: visitor speech recognised by iPad microphone."""
    text: str
    confidence: float = 1.0


class SimTriggerMessage(BaseModel):
    """
    Client → Server (or REST POST body): simulation control command.
    Actions: person_enter | person_leave | increase_suspicion | speak
    """
    action: str
    data: Dict[str, Any] = Field(default_factory=dict)


class SuspicionUpdate(BaseModel):
    """Sent when suspicion score is updated."""
    score: int
    factors: List[str] = Field(default_factory=list)   # names of active SuspicionFactor enums


# ── Client → Server messages ──────────────────────────────────────────────────

class ClientMessage(BaseModel):
    """Generic envelope for client-to-server WebSocket messages."""
    type: str                              # "transcript" | "sim_trigger" | "ping"
    data: Dict[str, Any] = Field(default_factory=dict)


# ── Helper to build ServerMessage wrappers ─────────────────────────────────────

def make_server_message(msg_type: str, payload: BaseModel) -> dict:
    """
    Convenience helper: wraps a typed payload into a ServerMessage dict
    ready for JSON serialisation.
    """
    return ServerMessage(
        type=msg_type,
        data=payload.model_dump(),
    ).model_dump()


def make_speak_message(text: str, expression: str = "talking", duration_hint: float = 3.0) -> dict:
    return make_server_message("speak", SpeakEvent(
        text=text, expression=expression, duration_hint=duration_hint
    ))


def make_expression_message(expression: str) -> dict:
    return make_server_message("expression", ExpressionEvent(expression=expression))


def make_state_change_message(old_state: str, new_state: str) -> dict:
    return make_server_message("state_change", StateChangeEvent(
        old_state=old_state, new_state=new_state
    ))


def make_suspicion_message(score: int, factors: List[str]) -> dict:
    return make_server_message("suspicion_update", SuspicionUpdate(
        score=score, factors=factors
    ))


def make_person_event_message(present: bool, score: int, time_at_door: float, zone: str) -> dict:
    return make_server_message("person_event", PersonEvent(
        present=present, suspicion_score=score,
        time_at_door=time_at_door, zone=zone
    ))
