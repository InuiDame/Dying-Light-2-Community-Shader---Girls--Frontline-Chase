import ctypes
import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path

from src.runtime_stub_host import (
    ALLOWED_DLL_ROOT,
    DEFAULT_DLL_PATH,
    StubHostError,
    load_stub_version,
    stub_sha256,
)


class _FakeExport:
    def __init__(self, value):
        self.value = value
        self.argtypes = None
        self.restype = None

    def __call__(self):
        return self.value


class _FakeLibrary:
    def __init__(self, value):
        self.dl2_runtime_stub_version = _FakeExport(value)


class RuntimeStubHostTests(unittest.TestCase):
    def test_default_path_targets_build_stub_debug(self):
        self.assertEqual(DEFAULT_DLL_PATH.name, "dl2_player_shader_runtime_stub.dll")
        self.assertEqual(DEFAULT_DLL_PATH.parent.name, "Debug")
        self.assertEqual(DEFAULT_DLL_PATH.parent.parent.name, "build_stub")

    def test_loads_only_allowlisted_local_dll_and_calls_version_export(self):
        dll_path = ALLOWED_DLL_ROOT / "test-selected.dll"
        shutil.copyfile(DEFAULT_DLL_PATH, dll_path)
        try:
            loaded = []

            def fake_loader(path):
                loaded.append(path)
                return _FakeLibrary(b"stub-test/1.2")

            self.assertEqual(load_stub_version(dll_path, fake_loader), "stub-test/1.2")
            self.assertEqual(loaded, [str(dll_path.resolve())])
        finally:
            dll_path.unlink(missing_ok=True)

    def test_rejects_outside_path_without_loading(self):
        with tempfile.TemporaryDirectory() as td:
            dll_path = Path(td) / "selected.dll"
            dll_path.write_bytes(b"x")
            with self.assertRaises(StubHostError):
                load_stub_version(dll_path, lambda _: self.fail("loader called"))

    def test_rejects_missing_or_non_dll_path_without_loading(self):
        non_dll = ALLOWED_DLL_ROOT / "stub.txt"
        non_dll.write_text("x", encoding="utf-8")
        try:
            for path in (non_dll, ALLOWED_DLL_ROOT / "missing.dll"):
                with self.subTest(path=path):
                    with self.assertRaises(StubHostError):
                        load_stub_version(path, lambda _: self.fail("loader called"))
        finally:
            non_dll.unlink(missing_ok=True)

    def test_rejects_invalid_pe_before_loading(self):
        dll_path = ALLOWED_DLL_ROOT / "invalid.dll"
        dll_path.write_bytes(b"x")
        try:
            with self.assertRaises(StubHostError):
                load_stub_version(dll_path, lambda _: self.fail("loader called"))
        finally:
            dll_path.unlink(missing_ok=True)

    def test_rejects_missing_export(self):
        with self.assertRaises(StubHostError):
            load_stub_version(DEFAULT_DLL_PATH, lambda _: object())

    def test_configures_c_string_export_signature(self):
        library = _FakeLibrary(b"ok")
        self.assertEqual(load_stub_version(DEFAULT_DLL_PATH, lambda _: library), "ok")
        self.assertEqual(library.dl2_runtime_stub_version.argtypes, [])
        self.assertIs(library.dl2_runtime_stub_version.restype, ctypes.c_char_p)

    def test_sha256_can_be_pinned(self):
        expected = hashlib.sha256(DEFAULT_DLL_PATH.read_bytes()).hexdigest()
        self.assertEqual(stub_sha256(DEFAULT_DLL_PATH), expected)
        self.assertEqual(load_stub_version(DEFAULT_DLL_PATH, lambda _: _FakeLibrary(b"ok"), expected), "ok")
        with self.assertRaises(StubHostError):
            load_stub_version(DEFAULT_DLL_PATH, lambda _: self.fail("loader called"), "0" * 64)


if __name__ == "__main__":
    unittest.main()
