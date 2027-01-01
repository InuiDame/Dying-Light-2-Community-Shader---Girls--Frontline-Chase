import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from model_switch_state import Mode, RuntimeInput, decide_mode, transition


def test_mishty_without_outfit_uses_mishty_mode():
    assert decide_mode(RuntimeInput("mishty_01", None)) is Mode.MISHTY
    t = transition(Mode.NATIVE_EQUIPMENT, RuntimeInput("mishty_01", None))
    assert t.enable_mishty_base is True
    assert t.restore_native_outfit is False


def test_other_outfit_forces_native_mode():
    assert decide_mode(RuntimeInput("mishty_01", "outfit_crane")) is Mode.NATIVE_EQUIPMENT
    t = transition(Mode.MISHTY, RuntimeInput("mishty_01", "outfit_crane"))
    assert t.restore_native_outfit is True
    assert t.enable_mishty_base is False


def test_other_model_uses_native_mode():
    assert decide_mode(RuntimeInput("native_aiden", None)) is Mode.NATIVE_EQUIPMENT


def test_non_player_context_fails_closed():
    assert decide_mode(RuntimeInput("mishty_01", None, player_context=False)) is Mode.NATIVE_EQUIPMENT


def test_clear_outfit_returns_to_mishty():
    assert decide_mode(RuntimeInput("mishty_01", None)) is Mode.MISHTY
