"""Pure state machine for model/equipment switching.

This module deliberately has no process memory access and no game-specific
addresses. It is the tested policy layer that a future verified runtime hook
can call.
"""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum


class Mode(str, Enum):
    MISHTY = "mishty"
    NATIVE_EQUIPMENT = "native_equipment"


@dataclass(frozen=True)
class RuntimeInput:
    selected_model: str | None
    outfit_override: str | None
    player_context: bool = True


@dataclass(frozen=True)
class Transition:
    previous: Mode
    current: Mode
    restore_native_outfit: bool
    enable_mishty_base: bool
    reason: str


def decide_mode(inp: RuntimeInput) -> Mode:
    if not inp.player_context:
        return Mode.NATIVE_EQUIPMENT
    if inp.selected_model == "mishty_01" and not inp.outfit_override:
        return Mode.MISHTY
    return Mode.NATIVE_EQUIPMENT


def transition(previous: Mode, inp: RuntimeInput) -> Transition:
    current = decide_mode(inp)
    return Transition(
        previous=previous,
        current=current,
        restore_native_outfit=current is Mode.NATIVE_EQUIPMENT,
        enable_mishty_base=current is Mode.MISHTY,
        reason=("mishty selected with no outfit override"
                if current is Mode.MISHTY else
                "native equipment selected or outfit override present"),
    )
