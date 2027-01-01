import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from model_switch_state import Mode, RuntimeInput
from runtime_adapter import ReadOnlyRuntimeAdapter


class Source:
    def __init__(self, value): self.value = value
    def read(self): return self.value


class Failing:
    def read(self): raise RuntimeError("no runtime")


def test_missing_source_fails_closed():
    a = ReadOnlyRuntimeAdapter()
    r = a.evaluate(None)
    assert r.transition.current is Mode.NATIVE_EQUIPMENT
    assert r.applied is False and r.log_only is True


def test_valid_source_only_evaluates():
    a = ReadOnlyRuntimeAdapter()
    r = a.evaluate(Source(RuntimeInput("mishty_01", None)))
    assert r.transition.current is Mode.MISHTY
    assert r.applied is False and r.log_only is True


def test_source_error_fails_closed():
    a = ReadOnlyRuntimeAdapter()
    a.evaluate(Source(RuntimeInput("mishty_01", None)))
    r = a.evaluate(Failing())
    assert r.transition.current is Mode.NATIVE_EQUIPMENT
    assert r.error == "state_source_error:RuntimeError"
