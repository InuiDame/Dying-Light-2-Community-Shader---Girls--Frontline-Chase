"""Read-only runtime adapter boundary.

The adapter consumes state supplied by a future verified game hook. It does not
scan or write process memory and fails closed to native equipment mode.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol

from model_switch_state import Mode, RuntimeInput, Transition, transition


class StateSource(Protocol):
    def read(self) -> RuntimeInput: ...


@dataclass
class AdapterResult:
    transition: Transition
    applied: bool
    log_only: bool
    error: str | None = None


class ReadOnlyRuntimeAdapter:
    def __init__(self) -> None:
        self.mode = Mode.NATIVE_EQUIPMENT

    def evaluate(self, source: StateSource | None) -> AdapterResult:
        if source is None:
            t = transition(self.mode, RuntimeInput(None, None, False))
            self.mode = t.current
            return AdapterResult(t, applied=False, log_only=True, error="missing_state_source")
        try:
            state = source.read()
        except Exception as exc:
            t = transition(self.mode, RuntimeInput(None, None, False))
            self.mode = t.current
            return AdapterResult(t, applied=False, log_only=True, error=f"state_source_error:{type(exc).__name__}")
        t = transition(self.mode, state)
        self.mode = t.current
        return AdapterResult(t, applied=False, log_only=True)
