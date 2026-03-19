"""
app/services/event_bus.py
Async event bus for inter-component communication.
Components publish events; subscribed handlers are called in order.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Coroutine, Dict, List

logger = logging.getLogger(__name__)


class EventType(Enum):
    """All event types in the system."""
    PERSON_DETECTED = auto()       # A person appeared in frame
    PERSON_GONE = auto()           # Person has left
    SUSPICION_UPDATE = auto()      # Suspicion score changed
    STATE_CHANGE = auto()          # State machine transition
    SPEAK_LINE = auto()            # Robot should deliver a line
    EXPRESSION_CHANGE = auto()     # Robot face expression change
    TRANSCRIPT_RECEIVED = auto()   # Visitor speech recognised
    ROAST_TRIGGER = auto()         # Manually trigger a roast line
    EXIT_DETECTED = auto()         # Person walked away
    SIM_TRIGGER = auto()           # Simulation control event


@dataclass
class Event:
    """
    A single event carrying a type and arbitrary payload data.
    """
    type: EventType
    data: Dict[str, Any] = field(default_factory=dict)

    def __repr__(self):
        return f"Event({self.type.name}, {self.data})"


# Handler type: an async callable that accepts an Event
AsyncHandler = Callable[[Event], Coroutine[Any, Any, None]]


class EventBus:
    """
    Async pub/sub event bus.

    Usage:
        event_bus.subscribe(EventType.PERSON_DETECTED, my_async_handler)
        await event_bus.publish(Event(EventType.PERSON_DETECTED, {"bbox": [...]}))
        # In the main loop:
        await event_bus.process_events()
    """

    def __init__(self):
        self._subscribers: Dict[EventType, List[AsyncHandler]] = {}
        self._queue: asyncio.Queue = asyncio.Queue()
        self._running: bool = False

    def subscribe(self, event_type: EventType, handler: AsyncHandler) -> None:
        """Register an async handler for a specific event type."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(handler)
        logger.debug("Subscribed %s to %s", handler.__qualname__, event_type.name)

    def unsubscribe(self, event_type: EventType, handler: AsyncHandler) -> None:
        """Remove a previously registered handler."""
        if event_type in self._subscribers:
            try:
                self._subscribers[event_type].remove(handler)
            except ValueError:
                pass

    async def publish(self, event: Event) -> None:
        """
        Enqueue an event for processing.
        Non-blocking — the event is dispatched in process_events().
        """
        await self._queue.put(event)
        logger.debug("Published %s", event)

    async def publish_now(self, event: Event) -> None:
        """
        Dispatch an event immediately (bypasses queue).
        Use sparingly; prefer publish() to keep ordering predictable.
        """
        await self._dispatch(event)

    async def _dispatch(self, event: Event) -> None:
        """Call all handlers registered for event.type."""
        handlers = self._subscribers.get(event.type, [])
        if not handlers:
            logger.debug("No handlers for %s", event.type.name)
            return
        for handler in handlers:
            try:
                await handler(event)
            except Exception as exc:
                logger.error(
                    "Handler %s raised on %s: %s",
                    handler.__qualname__,
                    event.type.name,
                    exc,
                    exc_info=True,
                )

    async def process_events(self) -> None:
        """
        Continuous event processing loop.
        Run this as an asyncio task from the application startup.
        Drains the queue as fast as events arrive.
        """
        self._running = True
        logger.info("EventBus processor started.")
        while self._running:
            try:
                # Block up to 0.1 s so we can check _running regularly
                event = await asyncio.wait_for(self._queue.get(), timeout=0.1)
                await self._dispatch(event)
                self._queue.task_done()
            except asyncio.TimeoutError:
                pass  # No events right now — loop back
            except asyncio.CancelledError:
                logger.info("EventBus processor cancelled.")
                break
            except Exception as exc:
                logger.error("EventBus loop error: %s", exc, exc_info=True)

    def stop(self) -> None:
        """Signal the processing loop to stop after current event."""
        self._running = False

    def clear_queue(self) -> None:
        """Drain all pending events without processing them."""
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except asyncio.QueueEmpty:
                break


# Module-level singleton — import this everywhere
event_bus = EventBus()
