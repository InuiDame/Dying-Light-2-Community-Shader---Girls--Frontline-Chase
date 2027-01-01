"""Offline host for calling the version export of the local runtime stub DLL.

This module deliberately does one thing: load the built local stub DLL and
invoke ``dl2_runtime_stub_version``. It never loads a DLL from the game tree,
starts or inspects another process, injects anything, copies files, or deploys
artifacts.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import sys
from pathlib import Path
from typing import Callable, Sequence

try:
    from .pe_diagnostic import PEFormatError, inspect_pe
except ImportError:  # direct script execution
    from pe_diagnostic import PEFormatError, inspect_pe


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DLL_PATH = (
    PROJECT_ROOT / "build_stub" / "Debug" / "dl2_player_shader_runtime_stub.dll"
)
ALLOWED_DLL_ROOT = (PROJECT_ROOT / "build_stub" / "Debug").resolve()
EXPORT_NAME = "dl2_runtime_stub_version"
EXPECTED_ARCHITECTURE = "x64"


class StubHostError(RuntimeError):
    """Raised when the requested local stub cannot be tested."""


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _resolve_local_dll(path: Path) -> Path:
    """Validate a built stub path, including location, PE format and arch."""
    candidate = Path(path).expanduser()
    if candidate.suffix.lower() != ".dll":
        raise StubHostError(f"stub path must point to a .dll file: {candidate}")
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise StubHostError(f"stub DLL does not exist: {candidate}") from exc
    if not resolved.is_file():
        raise StubHostError(f"stub path is not a file: {resolved}")
    if not _inside(resolved, ALLOWED_DLL_ROOT):
        raise StubHostError(
            f"stub DLL must be inside the local build allowlist: {ALLOWED_DLL_ROOT}"
        )
    try:
        report = inspect_pe(resolved)
    except (OSError, PEFormatError) as exc:
        raise StubHostError(f"stub DLL is not a readable PE image: {exc}") from exc
    if report["pe"]["architecture"] != EXPECTED_ARCHITECTURE:
        raise StubHostError(
            f"stub DLL architecture must be {EXPECTED_ARCHITECTURE}: "
            f"{report['pe']['architecture']}"
        )
    return resolved


def stub_sha256(dll_path: Path) -> str:
    """Return the SHA-256 of an allowlisted local stub DLL."""
    resolved = _resolve_local_dll(Path(dll_path))
    return hashlib.sha256(resolved.read_bytes()).hexdigest()


def load_stub_version(
    dll_path: Path,
    loader: Callable[[str], object] | None = None,
    expected_sha256: str | None = None,
) -> str:
    """Load the allowlisted local stub and return its exported version string."""
    resolved = _resolve_local_dll(Path(dll_path))
    actual_sha256 = hashlib.sha256(resolved.read_bytes()).hexdigest()
    if expected_sha256 is not None and actual_sha256.casefold() != expected_sha256.casefold():
        raise StubHostError("stub DLL SHA-256 does not match the expected value")
    if loader is None:
        loader = getattr(ctypes, "WinDLL", ctypes.CDLL)

    try:
        library = loader(str(resolved))
        version_export = getattr(library, EXPORT_NAME)
        version_export.argtypes = []
        version_export.restype = ctypes.c_char_p
        raw_version = version_export()
    except (AttributeError, OSError, TypeError) as exc:
        raise StubHostError(
            f"failed to load {resolved} or call {EXPORT_NAME}: {exc}"
        ) from exc

    if raw_version is None:
        raise StubHostError(f"{EXPORT_NAME} returned NULL")
    if isinstance(raw_version, bytes):
        try:
            return raw_version.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise StubHostError(f"{EXPORT_NAME} returned non-UTF-8 bytes") from exc
    if isinstance(raw_version, str):
        return raw_version
    raise StubHostError(f"{EXPORT_NAME} returned an unsupported value")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Load the allowlisted local DL2 runtime stub DLL and print its version."
    )
    parser.add_argument(
        "dll", nargs="?", type=Path, default=DEFAULT_DLL_PATH,
        help=f"local built stub DLL (default: {DEFAULT_DLL_PATH})",
    )
    parser.add_argument("--sha256", help="expected SHA-256 for the local stub DLL")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        version = load_stub_version(args.dll, expected_sha256=args.sha256)
    except StubHostError as exc:
        print(f"runtime stub host: {exc}", file=sys.stderr)
        return 2
    print(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
