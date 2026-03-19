"""
app/dialogue/manager.py
Dialogue manager — orchestrates roast line delivery, timing, and lifecycle.
Bridges the dialogue providers with WebSocket broadcasting and the event bus.
"""

import asyncio
import logging
import random
import time
from typing import Callable, Optional

from app.comms.schemas import make_speak_message, make_expression_message
from app.dialogue.personality import TrollPersonality, Mode
from app.services.event_bus import EventBus, Event, EventType

logger = logging.getLogger(__name__)


class DialogueManager:
    """
    Controls the lifecycle of UNIT-7's roast delivery.

    Responsibilities:
    - Running the autonomous roast loop when in TROLL_ACTIVE state
    - Delivering single lines (arrival, exit, comeback)
    - Selecting appropriate face expressions per line
    - Broadcasting speak + expression events to WebSocket clients
    """

    def __init__(self, provider, ws_manager, event_bus: EventBus):
        self._provider = provider       # DialogueProvider implementation
        self._ws = ws_manager
        self._bus = event_bus
        self._personality = TrollPersonality()

        self._running: bool = False
        self._loop_task: Optional[asyncio.Task] = None
        self._context_getter: Optional[Callable] = None

        # Timing config (seconds) — can be overridden from Config
        self.roast_interval_min: float = 4.0
        self.roast_interval_max: float = 8.0

    # ── Roast loop ────────────────────────────────────────────────────────────

    async def start_roast_loop(self, context_getter: Callable) -> None:
        """
        Begin the autonomous roast loop.

        context_getter : zero-arg callable that returns the current context dict.
                         Called before each line to get fresh state.
        """
        if self._running:
            logger.debug("Roast loop already running — ignoring start request")
            return

        self._running = True
        self._context_getter = context_getter
        self._loop_task = asyncio.create_task(self._roast_loop())
        logger.info("Roast loop started")

    async def stop_roast_loop(self) -> None:
        """Stop the autonomous roast loop gracefully."""
        self._running = False
        if self._loop_task and not self._loop_task.done():
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        self._loop_task = None
        logger.info("Roast loop stopped")

    async def _roast_loop(self) -> None:
        """
        Internal loop: pick a line, deliver it, wait a random interval, repeat.
        Stops when self._running is False.
        """
        while self._running:
            try:
                # Get fresh context
                ctx = self._context_getter() if self._context_getter else {}

                # If person is gone, stop the loop
                if not ctx.get("person_present", True):
                    logger.debug("Roast loop: person no longer present — stopping")
                    self._running = False
                    break

                # Pick and deliver a line
                line = await self._provider.get_line(ctx)
                expression = self._personality.expression_for_line(line)
                await self._deliver_line(line, expression)

                # Wait before next line
                interval = random.uniform(self.roast_interval_min, self.roast_interval_max)
                await asyncio.sleep(interval)

            except asyncio.CancelledError:
                logger.debug("Roast loop cancelled")
                break
            except Exception as exc:
                logger.error("Roast loop error: %s", exc, exc_info=True)
                await asyncio.sleep(2.0)  # Brief pause before retrying

    # ── Single-shot delivery methods ──────────────────────────────────────────

    async def deliver_arrival_line(self, context: dict) -> None:
        """Deliver the first line when a person is detected."""
        # Use the arrival pool specifically
        if hasattr(self._provider, "get_arrival_line"):
            line = self._provider.get_arrival_line()
        else:
            # Override context mode for arrival
            ctx = dict(context)
            ctx["mode"] = "ACTIVE"
            line = await self._provider.get_line(ctx)

        logger.info("Arrival line: %s", line)
        await self._deliver_line(line, "wake")

    async def deliver_exit_taunt(self, context: dict) -> None:
        """Deliver a victory line when the person leaves."""
        if hasattr(self._provider, "get_exit_line"):
            line = self._provider.get_exit_line()
        else:
            ctx = dict(context)
            ctx["mode"] = Mode.VICTORY.name
            line = await self._provider.get_line(ctx)

        logger.info("Exit taunt: %s", line)
        await self._deliver_line(line, "laugh")

    async def handle_transcript(self, transcript: str, context: dict) -> None:
        """Generate and deliver a comeback for visitor speech."""
        logger.info("Handling transcript: '%s'", transcript)
        line = await self._provider.get_comeback(transcript, context)
        expression = self._personality.expression_for_line(line)
        logger.info("Comeback line: %s", line)
        await self._deliver_line(line, expression)

    # ── Core delivery helper ──────────────────────────────────────────────────

    async def _deliver_line(self, text: str, expression: str = "talking") -> None:
        """
        Broadcast a speak event and an expression event to all WebSocket clients,
        and publish the SPEAK_LINE event on the event bus.
        """
        # Estimate TTS duration based on word count (~150 wpm for robot voice)
        word_count = len(text.split())
        duration_hint = max(1.5, word_count / 2.5)

        # Publish to event bus for any listeners (e.g., TTS service)
        await self._bus.publish(Event(
            type=EventType.SPEAK_LINE,
            data={"text": text, "expression": expression, "duration_hint": duration_hint},
        ))

        # Broadcast expression change first so face updates before speech starts
        await self._ws.broadcast(make_expression_message(expression))

        # Broadcast speak command to iPad (iPad handles TTS via Web Speech)
        await self._ws.broadcast(make_speak_message(
            text=text,
            expression=expression,
            duration_hint=duration_hint,
        ))

        logger.debug("Delivered line [%s]: %s", expression, text)

    async def deliver_expression(self, expression: str) -> None:
        """Broadcast a standalone expression change (no speech)."""
        await self._bus.publish(Event(
            type=EventType.EXPRESSION_CHANGE,
            data={"expression": expression},
        ))
        await self._ws.broadcast(make_expression_message(expression))

    @property
    def is_running(self) -> bool:
        return self._running
