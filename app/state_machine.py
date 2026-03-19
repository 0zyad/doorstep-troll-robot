"""
app/state_machine.py
Full state machine for the Doorstep Troll Robot.
Controls the lifecycle from idle observation through active roasting to cooldown.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional

from app.comms.schemas import (
    make_state_change_message,
    make_suspicion_message,
    make_person_event_message,
)
from app.services.event_bus import EventBus, Event, EventType

logger = logging.getLogger(__name__)


class State(Enum):
    """All states in the troll state machine."""
    IDLE              = auto()   # No person, fully dormant
    OBSERVE           = auto()   # Person detected, gathering info
    SUSPICIOUS        = auto()   # Suspicion rising, staring intently
    TROLL_ACTIVE      = auto()   # Active roasting mode
    LISTENING         = auto()   # Brief window to hear visitor speak
    REACTIVE_COMEBACK = auto()   # Processing + delivering comeback
    EXIT_TAUNT        = auto()   # Victory taunt as person leaves
    COOLDOWN          = auto()   # Recovery before returning to IDLE


@dataclass
class StateContext:
    """
    Mutable context object passed between state evaluations.
    Contains all runtime state needed for transition decisions.
    """
    current_state: State = State.IDLE
    person_present: bool = False
    time_at_door: float = 0.0          # seconds person has been visible
    suspicion_score: int = 0
    suspicion_factors: list = field(default_factory=list)
    last_transcript: str = ""
    entry_time: float = 0.0            # epoch time person first appeared
    last_roast_time: float = 0.0       # epoch time of last roast line
    person_left_time: float = 0.0      # epoch time person disappeared
    state_entry_time: float = field(default_factory=time.time)  # when we entered current state
    cooldown_start: float = 0.0


class TrollStateMachine:
    """
    Event-driven state machine with a 100ms tick loop.

    Wires together: camera → detector → suspicion → dialogue → ws → face.
    All state transitions publish events to the event bus and WebSocket.
    """

    # How long to wait before declaring person gone
    PERSON_GONE_TIMEOUT: float = 2.5
    # How long to stay in LISTENING state
    LISTENING_WINDOW: float = 5.0
    # How long COOLDOWN lasts
    COOLDOWN_DURATION: float = 10.0
    # Seconds in OBSERVE before auto-escalating
    OBSERVE_TIMEOUT: float = 3.0

    def __init__(
        self,
        event_bus: EventBus,
        ws_manager,
        dialogue_manager,
        suspicion_engine,
        config,
    ):
        self._bus = event_bus
        self._ws = ws_manager
        self._dialogue = dialogue_manager
        self._suspicion = suspicion_engine
        self._config = config

        # Apply config overrides
        self.PERSON_GONE_TIMEOUT = config.PERSON_GONE_TIMEOUT
        self.LISTENING_WINDOW = config.LISTENING_WINDOW
        self.COOLDOWN_DURATION = config.COOLDOWN_DURATION
        self.OBSERVE_TIMEOUT = config.OBSERVE_TIMEOUT

        self.ctx = StateContext()
        self._running = False
        self._main_task: Optional[asyncio.Task] = None

        # Subscribe to relevant events
        self._bus.subscribe(EventType.PERSON_DETECTED, self._on_person_event)
        self._bus.subscribe(EventType.PERSON_GONE, self._on_person_gone_event)
        self._bus.subscribe(EventType.SUSPICION_UPDATE, self._on_suspicion_event)
        self._bus.subscribe(EventType.TRANSCRIPT_RECEIVED, self._on_transcript_event)
        self._bus.subscribe(EventType.SIM_TRIGGER, self._on_sim_event)

    # ── Main loop ─────────────────────────────────────────────────────────────

    async def run(self) -> None:
        """Start the 100ms tick loop."""
        self._running = True
        logger.info("TrollStateMachine started in state: %s", self.ctx.current_state.name)
        while self._running:
            try:
                await self._tick()
                await asyncio.sleep(0.1)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error("State machine tick error: %s", exc, exc_info=True)
                await asyncio.sleep(0.5)
        logger.info("TrollStateMachine stopped")

    def stop(self) -> None:
        self._running = False

    async def _tick(self) -> None:
        """Update timers and evaluate state transitions."""
        now = time.time()

        # Update time_at_door if person is present
        if self.ctx.person_present and self.ctx.entry_time > 0:
            self.ctx.time_at_door = now - self.ctx.entry_time

        await self._evaluate_transitions(now)

    # ── State transition logic ────────────────────────────────────────────────

    async def _evaluate_transitions(self, now: float) -> None:
        """Check all transition conditions and perform state changes as needed."""
        state = self.ctx.current_state

        # ── IDLE ──────────────────────────────────────────────────────────────
        if state == State.IDLE:
            if self.ctx.person_present:
                await self._transition_to(State.OBSERVE)

        # ── OBSERVE ───────────────────────────────────────────────────────────
        elif state == State.OBSERVE:
            if not self.ctx.person_present:
                self._check_person_gone_timeout(now, State.IDLE)
            elif (
                self.ctx.suspicion_score >= self._config.SUSPICION_WATCH_THRESHOLD
                or self.ctx.time_at_door >= self.OBSERVE_TIMEOUT
            ):
                await self._transition_to(State.SUSPICIOUS)

        # ── SUSPICIOUS ────────────────────────────────────────────────────────
        elif state == State.SUSPICIOUS:
            if not self.ctx.person_present:
                self._check_person_gone_timeout(now, State.IDLE)
            elif self.ctx.suspicion_score >= self._config.SUSPICION_ACTIVE_THRESHOLD:
                await self._transition_to(State.TROLL_ACTIVE)

        # ── TROLL_ACTIVE ──────────────────────────────────────────────────────
        elif state == State.TROLL_ACTIVE:
            if not self.ctx.person_present:
                # Person left — deliver exit taunt
                elapsed_gone = now - self.ctx.person_left_time
                if elapsed_gone >= self.PERSON_GONE_TIMEOUT:
                    await self._transition_to(State.EXIT_TAUNT)

        # ── LISTENING ────────────────────────────────────────────────────────
        elif state == State.LISTENING:
            elapsed = now - self.ctx.state_entry_time
            if elapsed >= self.LISTENING_WINDOW:
                # Timeout — back to roasting
                if self.ctx.person_present:
                    await self._transition_to(State.TROLL_ACTIVE)
                else:
                    await self._transition_to(State.EXIT_TAUNT)

        # ── REACTIVE_COMEBACK ─────────────────────────────────────────────────
        elif state == State.REACTIVE_COMEBACK:
            # Comeback delivered in on_enter; transition back automatically
            elapsed = now - self.ctx.state_entry_time
            if elapsed >= 2.0:   # short pause after comeback
                if self.ctx.person_present:
                    await self._transition_to(State.TROLL_ACTIVE)
                else:
                    await self._transition_to(State.EXIT_TAUNT)

        # ── EXIT_TAUNT ────────────────────────────────────────────────────────
        elif state == State.EXIT_TAUNT:
            elapsed = now - self.ctx.state_entry_time
            if elapsed >= 3.0:
                await self._transition_to(State.COOLDOWN)

        # ── COOLDOWN ─────────────────────────────────────────────────────────
        elif state == State.COOLDOWN:
            elapsed = now - self.ctx.cooldown_start
            if elapsed >= self.COOLDOWN_DURATION:
                await self._transition_to(State.IDLE)

    def _check_person_gone_timeout(self, now: float, target_state: State) -> None:
        """
        Set person_left_time on first observation of absence,
        then check if enough time has passed to treat them as truly gone.
        (Prevents flickering on momentary occlusions.)
        """
        if self.ctx.person_left_time == 0.0:
            self.ctx.person_left_time = now

    # ── State entry actions ───────────────────────────────────────────────────

    async def _transition_to(self, new_state: State) -> None:
        """Perform a state transition: log, publish event, call on_enter."""
        old_state = self.ctx.current_state
        if old_state == new_state:
            return

        logger.info("State: %s → %s", old_state.name, new_state.name)

        # Stop roast loop if leaving TROLL_ACTIVE
        if old_state == State.TROLL_ACTIVE:
            await self._dialogue.stop_roast_loop()

        self.ctx.current_state = new_state
        self.ctx.state_entry_time = time.time()

        # Broadcast state change to WebSocket clients
        await self._ws.broadcast(
            make_state_change_message(old_state.name, new_state.name)
        )

        # Publish to event bus
        await self._bus.publish(Event(
            type=EventType.STATE_CHANGE,
            data={"old_state": old_state.name, "new_state": new_state.name},
        ))

        await self._on_enter_state(new_state, old_state)

    async def _on_enter_state(self, new_state: State, old_state: State) -> None:
        """Actions to perform upon entering each state."""

        if new_state == State.IDLE:
            await self._dialogue.deliver_expression("idle")
            self._suspicion.reset()
            self.ctx.suspicion_score = 0
            self.ctx.suspicion_factors = []
            self.ctx.time_at_door = 0.0
            self.ctx.entry_time = 0.0
            self.ctx.person_left_time = 0.0
            self.ctx.last_transcript = ""

        elif new_state == State.OBSERVE:
            await self._dialogue.deliver_expression("wake")
            self.ctx.entry_time = time.time()
            self.ctx.person_left_time = 0.0

        elif new_state == State.SUSPICIOUS:
            await self._dialogue.deliver_expression("suspicious")

        elif new_state == State.TROLL_ACTIVE:
            # Deliver arrival line, then start autonomous roast loop
            ctx = self._build_context_dict()
            await self._dialogue.deliver_arrival_line(ctx)
            await asyncio.sleep(0.5)  # brief gap before loop starts
            await self._dialogue.start_roast_loop(self._build_context_dict)

        elif new_state == State.LISTENING:
            await self._dialogue.deliver_expression("listening")

        elif new_state == State.REACTIVE_COMEBACK:
            ctx = self._build_context_dict()
            await self._dialogue.handle_transcript(self.ctx.last_transcript, ctx)

        elif new_state == State.EXIT_TAUNT:
            await self._dialogue.stop_roast_loop()
            ctx = self._build_context_dict()
            await self._dialogue.deliver_exit_taunt(ctx)
            await self._dialogue.deliver_expression("laugh")

        elif new_state == State.COOLDOWN:
            self.ctx.cooldown_start = time.time()
            await self._dialogue.deliver_expression("smug")
            self._suspicion.reset()
            self.ctx.suspicion_score = 0
            self.ctx.person_present = False
            self.ctx.time_at_door = 0.0
            self.ctx.entry_time = 0.0

    # ── Context builder ───────────────────────────────────────────────────────

    def _build_context_dict(self) -> dict:
        """Build the context dict passed to dialogue providers."""
        from app.dialogue.personality import Mode
        state = self.ctx.current_state

        mode_map = {
            State.IDLE: Mode.WATCHFUL,
            State.OBSERVE: Mode.WATCHFUL,
            State.SUSPICIOUS: Mode.WATCHFUL,
            State.TROLL_ACTIVE: Mode.ACTIVE,
            State.LISTENING: Mode.ACTIVE,
            State.REACTIVE_COMEBACK: Mode.COMEBACK,
            State.EXIT_TAUNT: Mode.VICTORY,
            State.COOLDOWN: Mode.VICTORY,
        }
        mode = mode_map.get(state, Mode.ACTIVE)

        from app.dialogue.personality import TrollPersonality
        personality = TrollPersonality()

        return personality.get_roast_context(
            suspicion_score=self.ctx.suspicion_score,
            time_at_door=self.ctx.time_at_door,
            factors=self.ctx.suspicion_factors,
            last_transcript=self.ctx.last_transcript,
            mode=mode,
        ) | {"person_present": self.ctx.person_present}

    # ── External event handlers ───────────────────────────────────────────────

    async def on_person_detected(self, detection_data: dict) -> None:
        """Called when detector finds a person."""
        was_present = self.ctx.person_present
        self.ctx.person_present = True
        self.ctx.person_left_time = 0.0  # reset gone timer

        if not was_present:
            logger.info("Person detected")
            if self.ctx.entry_time == 0.0:
                self.ctx.entry_time = time.time()

        # Broadcast person event
        await self._ws.broadcast(make_person_event_message(
            present=True,
            score=self.ctx.suspicion_score,
            time_at_door=self.ctx.time_at_door,
            zone=detection_data.get("zone", "DOOR_ZONE"),
        ))

    async def on_person_gone(self) -> None:
        """Called when detector no longer sees a person."""
        if self.ctx.person_present:
            logger.info("Person no longer detected")
            self.ctx.person_present = False
            self.ctx.person_left_time = time.time()

            await self._ws.broadcast(make_person_event_message(
                present=False,
                score=self.ctx.suspicion_score,
                time_at_door=self.ctx.time_at_door,
                zone="none",
            ))

    async def on_transcript_received(self, text: str) -> None:
        """Called when the iPad microphone captures visitor speech."""
        logger.info("Transcript received: '%s'", text)
        self.ctx.last_transcript = text

        state = self.ctx.current_state
        if state in (State.TROLL_ACTIVE, State.LISTENING, State.SUSPICIOUS):
            await self._transition_to(State.REACTIVE_COMEBACK)

    async def on_suspicion_updated(self, score: int, factors: list) -> None:
        """Called when suspicion engine produces a new score."""
        self.ctx.suspicion_score = score
        self.ctx.suspicion_factors = factors

        # Broadcast to clients
        await self._ws.broadcast(make_suspicion_message(score, factors))

    async def on_sim_trigger(self, action: str) -> None:
        """Handle simulation control actions."""
        logger.info("Sim trigger: %s", action)

        if action == "person_enter":
            await self.on_person_detected({"zone": "DOOR_ZONE"})
        elif action == "person_leave":
            await self.on_person_gone()
        elif action == "increase_suspicion":
            new_score = min(self.ctx.suspicion_score + 2, 15)
            self.ctx.suspicion_score = new_score
            await self.on_suspicion_updated(new_score, self.ctx.suspicion_factors)
        elif action == "speak_transcript":
            await self.on_transcript_received("I'm just looking for someone")

    # ── Event bus handlers ────────────────────────────────────────────────────

    async def _on_person_event(self, event: Event) -> None:
        data = event.data
        if data.get("present"):
            await self.on_person_detected(data)
        else:
            await self.on_person_gone()

    async def _on_person_gone_event(self, event: Event) -> None:
        await self.on_person_gone()

    async def _on_suspicion_event(self, event: Event) -> None:
        await self.on_suspicion_updated(
            event.data.get("score", 0),
            event.data.get("factors", []),
        )

    async def _on_transcript_event(self, event: Event) -> None:
        await self.on_transcript_received(event.data.get("text", ""))

    async def _on_sim_event(self, event: Event) -> None:
        action = event.data.get("action", "")
        await self.on_sim_trigger(action)

    # ── Status ────────────────────────────────────────────────────────────────

    def get_status(self) -> dict:
        """Return a serialisable status dict for the /status endpoint."""
        return {
            "state": self.ctx.current_state.name,
            "person_present": self.ctx.person_present,
            "time_at_door": round(self.ctx.time_at_door, 1),
            "suspicion_score": self.ctx.suspicion_score,
            "suspicion_factors": self.ctx.suspicion_factors,
            "last_transcript": self.ctx.last_transcript,
            "roast_loop_running": self._dialogue.is_running,
        }
