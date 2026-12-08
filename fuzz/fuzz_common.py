"""Shared plumbing for the Atheris fuzz harnesses in ``fuzz/``.

Every harness is split in two so the same property checks run everywhere:

* ``check_<target>(data: bytes, ...) -> None`` is pure Python. It raises
  ``AssertionError`` when a security or contract invariant is violated and lets
  any unexpected exception escape. ``tests/test_fuzz_corpus.py`` drives every
  harness with committed corpus seeds and deterministic pseudo-random streams
  on every platform in CI, without requiring Atheris.
* ``TestOneInput(data)`` wraps the checks for libFuzzer, and ``main()`` hands it
  to ``atheris.Fuzz()``. Atheris ships Linux wheels only, so on Windows / macOS
  the import is guarded and ``main()`` prints a clear message instead of failing.
"""

from __future__ import annotations

import atexit
import contextlib
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, TypeVar

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
FUZZ_DIR = Path(__file__).resolve().parent

for _p in (str(SRC_DIR), str(FUZZ_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    import atheris
except ImportError:  # pragma: no cover - exercised on Windows / macOS
    atheris = None  # type: ignore[assignment]

T = TypeVar("T")


def instrument(enabled: bool) -> contextlib.AbstractContextManager[Any]:
    """Coverage-instrument ``escape_the_valley`` imports when running under Atheris."""
    if enabled and atheris is not None:
        return atheris.instrument_imports(include=["escape_the_valley"])
    return contextlib.nullcontext()


def main(test_one_input: Any) -> int:
    """Entry point shared by every harness (``sys.exit(main(TestOneInput))``)."""
    if atheris is None:
        print(
            "atheris is not installed (it ships Linux wheels only). Install "
            "atheris on Linux to run libFuzzer, or run the deterministic corpus "
            "suite via `pytest tests/test_fuzz_corpus.py`.",
            file=sys.stderr,
        )
        return 2
    logging.disable(logging.CRITICAL)

    executions = 0

    def counted(data: bytes) -> None:
        nonlocal executions
        executions += 1
        test_one_input(data)

    atexit.register(
        lambda: print(f"escape-the-valley-fuzz: executions={executions}", file=sys.stderr)
    )
    atheris.Setup(sys.argv, counted)
    atheris.Fuzz()
    return 0


class Provider:
    """Deterministic byte-stream consumer shared between Atheris and pytest."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self._pos = 0

    def remaining(self) -> int:
        return len(self._data) - self._pos

    def bytes(self, n: int) -> bytes:
        chunk = self._data[self._pos : self._pos + n]
        self._pos += len(chunk)
        return chunk

    def rest(self) -> bytes:
        return self.bytes(self.remaining())

    def int_in_range(self, lo: int, hi: int) -> int:
        span = hi - lo + 1
        nbytes = max(1, (span.bit_length() + 7) // 8)
        raw = int.from_bytes(self.bytes(nbytes), "little")
        return lo + raw % span

    def bool(self) -> bool:
        return self.int_in_range(0, 1) == 1

    def pick(self, seq: Sequence[T]) -> T:
        return seq[self.int_in_range(0, len(seq) - 1)]

    def text(self, max_len: int = 80) -> str:
        n = self.int_in_range(0, max_len)
        return self.bytes(n * 2).decode("utf-8", errors="replace")[:n]

    def rest_text(self) -> str:
        return self.rest().decode("utf-8", errors="replace")
